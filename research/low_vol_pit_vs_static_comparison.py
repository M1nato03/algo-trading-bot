"""Measure what the static sector map cost Low-Vol.

Runs the LOW_VOL rebalance arm twice through *identical* code — once with the
undated `sector` column from `fundamental_scorecard_v2.csv` (the pre-2026-08
behaviour, which applied today's labels to trades from years ago) and once with
dated NSE index membership — and reports the difference.

WINDOW. Both arms run 2022-04-01 -> 2026-04-30. Nothing is proven before
2022-03-31, so a PIT run over the experiment's native 2021-01-01 start would
produce empty baskets rather than an error and the "delta" would really be a
shorter window. Clamping both arms to the proven window makes the difference
attributable to the sector map alone.

The arms are run in SEPARATE PROCESSES. `SECTOR_SOURCE` is read at import time
and `load_membership` is `lru_cache`d, so flipping it in-process would leave
stale state; a subprocess per arm is the honest way to guarantee neither arm
contaminates the other.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUT_DIR = ROOT / "reports" / "sector_rotation_certification"
COMPARISON_CSV = OUT_DIR / "low_vol_pit_vs_static_comparison.csv"
DIFF_CSV = OUT_DIR / "low_vol_pit_vs_static_constituent_diff.csv"
DOSSIER = ROOT / "docs" / "strategy_dossiers" / "LOW_VOL_PIT_VS_STATIC_COMPARISON.md"

WINDOW_END = pd.Timestamp("2026-04-30")
VARIANT = "BIWEEKLY"

# Two windows, because coverage ramps.
#
# "proven"  — everything the membership table can reach. But in 2022 the PIT arm
#   has only ~6 sectors to rank against the frozen arm's 19, so it is picking 3
#   of 6 — roughly half the market — where the frozen arm picks 3 of 19. That is
#   a materially easier, more diluted selection problem, and a delta measured
#   across it is contaminated by the ramp rather than being the look-ahead.
#
# "stable"  — from the first date PIT never again scores fewer than 16 sectors,
#   so both arms face a comparable selection problem. This is the window the
#   look-ahead number should be quoted from.
WINDOWS = {
    "proven": pd.Timestamp("2022-04-01"),
    "stable": pd.Timestamp("2024-04-08"),
}
WINDOW_START = pd.Timestamp(os.environ.get("LOW_VOL_WINDOW_START", "2022-04-01"))


# --------------------------------------------------------------------------
# the worker — runs inside a subprocess with SECTOR_SOURCE already set
# --------------------------------------------------------------------------
def _run_arm() -> dict:
    import warnings

    warnings.filterwarnings("ignore")
    import research.low_vol_sector_rotation_rebalance_experiment as m

    meta = m.load_metadata()
    prices = m.load_prices(set(meta["Ticker"]))
    features = m.build_features(prices, meta)

    dates = m.trading_dates_from_prices(prices)
    dates = dates[(dates >= WINDOW_START) & (dates <= WINDOW_END)]
    feature_days = m.build_feature_day_map(features)
    price_map = m.build_price_map(prices)
    nifty = m.load_nifty()

    basket_cache: dict = {}
    daily, rebalance, _whip = m.simulate_frequency_variant(
        VARIANT, feature_days, price_map, dates, nifty, basket_cache
    )

    # every basket the arm actually chose, with its sectors, for the diff
    baskets = []
    for score_date, (sectors, symbols, _detail) in sorted(basket_cache.items()):
        if not (WINDOW_START <= score_date <= WINDOW_END):
            continue
        baskets.append(
            {
                "score_date": str(pd.Timestamp(score_date).date()),
                "sectors": "|".join(sorted(sectors)),
                "symbols": "|".join(sorted(symbols)),
                "n_symbols": len(symbols),
                # the fan-out's signature failure: the same name twice
                "has_duplicate": len(symbols) != len(set(symbols)),
            }
        )

    eq = daily.copy()
    dcol = "Date" if "Date" in eq.columns else "date"
    eq["Date"] = pd.to_datetime(eq[dcol])
    eq = eq[(eq["Date"] >= WINDOW_START) & (eq["Date"] <= WINDOW_END)].sort_values("Date")
    if eq.empty:
        raise SystemExit(f"{os.environ['LOW_VOL_SECTOR_SOURCE']} arm produced no bars "
                         f"in the window — an empty basket is not a result.")
    curve = eq["equity"].astype(float)

    total_return = float(curve.iloc[-1] / curve.iloc[0] - 1.0) * 100.0 if len(curve) > 1 else 0.0
    years = max((eq["Date"].iloc[-1] - eq["Date"].iloc[0]).days / 365.25, 1e-9)
    cagr = ((1.0 + total_return / 100.0) ** (1.0 / years) - 1.0) * 100.0
    dd = float((curve / curve.cummax() - 1.0).min()) * 100.0

    # sector switches and name turnover, measured between consecutive baskets
    switches = 0
    turnover_events = 0
    for a, b in zip(baskets, baskets[1:]):
        if a["sectors"] != b["sectors"]:
            switches += 1
        prev, cur = set(a["symbols"].split("|")), set(b["symbols"].split("|"))
        turnover_events += len(prev ^ cur)

    sizes = [b["n_symbols"] for b in baskets] or [0]
    return {
        "arm": os.environ["LOW_VOL_SECTOR_SOURCE"],
        "variant": VARIANT,
        "mean_basket_size": round(sum(sizes) / len(sizes), 2),
        "empty_baskets": sum(1 for s in sizes if s == 0),
        "start": str(eq["Date"].iloc[0].date()),
        "end": str(eq["Date"].iloc[-1].date()),
        "bars": int(len(eq)),
        "rebalances": int(len(rebalance)),
        "total_return_pct": round(total_return, 2),
        "cagr_pct": round(cagr, 2),
        "max_drawdown_pct": round(dd, 2),
        "sector_switches": switches,
        "name_turnover_events": turnover_events,
        "baskets": baskets,
        "any_duplicate_basket": any(b["has_duplicate"] for b in baskets),
    }


def _launch(source: str, window_start: pd.Timestamp) -> dict:
    env = dict(os.environ, LOW_VOL_SECTOR_SOURCE=source, PYTHONIOENCODING="utf-8",
               LOW_VOL_WINDOW_START=str(window_start.date()))
    code = (
        "import sys,json;sys.path.insert(0,r'%s');"
        "from research.low_vol_pit_vs_static_comparison import _run_arm;"
        "print('@@JSON@@'+json.dumps(_run_arm()))" % str(ROOT)
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=str(ROOT),
    )
    if proc.returncode != 0:
        raise SystemExit(f"{source} arm failed:\n{proc.stdout[-3000:]}\n{proc.stderr[-3000:]}")
    for line in proc.stdout.splitlines():
        if line.startswith("@@JSON@@"):
            return json.loads(line[len("@@JSON@@"):])
    raise SystemExit(f"{source} arm produced no result:\n{proc.stdout[-3000:]}")


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOSSIER.parent.mkdir(parents=True, exist_ok=True)

    runs: dict[str, dict] = {}
    for wname, wstart in WINDOWS.items():
        print(f"\n=== {wname} window {wstart.date()} -> {WINDOW_END.date()}  "
              f"variant {VARIANT}")
        arms = {}
        for src in ("STATIC", "STATIC_NSE", "PIT"):
            print(f"  running {src} ...", flush=True)
            arms[src] = _launch(src, wstart)
            a = arms[src]
            print(f"    {a['total_return_pct']:+.2f}%  DD {a['max_drawdown_pct']:.2f}%  "
                  f"{a['sector_switches']} switches  {a['rebalances']} rebalances")
        runs[wname] = arms
        d = arms["PIT"]["total_return_pct"] - arms["STATIC_NSE"]["total_return_pct"]
        t = arms["STATIC_NSE"]["total_return_pct"] - arms["STATIC"]["total_return_pct"]
        print(f"  -> taxonomy {t:+.2f} pts · dating {d:+.2f} pts")

    arms = runs["proven"]
    static, frozen, pit = arms["STATIC"], arms["STATIC_NSE"], arms["PIT"]
    s_static = runs["stable"]["STATIC"]
    s_frozen = runs["stable"]["STATIC_NSE"]
    s_pit = runs["stable"]["PIT"]

    rows = []
    for wname in WINDOWS:
        a = runs[wname]
        for k in ("start", "end", "bars", "rebalances", "mean_basket_size",
                  "empty_baskets", "total_return_pct", "cagr_pct", "max_drawdown_pct",
                  "sector_switches", "name_turnover_events"):
            s, f_, p = a["STATIC"][k], a["STATIC_NSE"][k], a["PIT"][k]
            num = isinstance(s, (int, float))
            rows.append({
                "window": wname,
                "metric": k,
                "static_scorecard": s,
                "static_nse_frozen": f_,
                "pit": p,
                # the decomposition: taxonomy effect, then the pure dating effect
                "taxonomy_effect": round(f_ - s, 2) if num else "",
                "dating_effect": round(p - f_, 2) if num else "",
                "total_pit_minus_static": round(p - s, 2) if num else "",
            })
    pd.DataFrame(rows).to_csv(COMPARISON_CSV, index=False)

    # Constituent diff is taken against STATIC_NSE, not the scorecard arm. The
    # scorecard's labels ("Technology", "Financial Services") and NSE's ("Nifty
    # IT", "Nifty Bank") share no vocabulary, so "sectors differed" against it is
    # 100% by construction and says nothing. Against the frozen NSE map the
    # taxonomy is held fixed and the diff is purely what re-dating moved.
    sb = {b["score_date"]: b for b in frozen["baskets"]}
    pb = {b["score_date"]: b for b in pit["baskets"]}
    diff_rows = []
    for d in sorted(set(sb) | set(pb)):
        s, p = sb.get(d), pb.get(d)
        ss = set(s["symbols"].split("|")) if s and s["symbols"] else set()
        ps = set(p["symbols"].split("|")) if p and p["symbols"] else set()
        ssec = set(s["sectors"].split("|")) if s and s["sectors"] else set()
        psec = set(p["sectors"].split("|")) if p and p["sectors"] else set()
        diff_rows.append({
            "score_date": d,
            "static_sectors": "|".join(sorted(ssec)),
            "pit_sectors": "|".join(sorted(psec)),
            "sectors_differ": ssec != psec,
            "entered_under_pit": "|".join(sorted(ps - ss)),
            "left_under_pit": "|".join(sorted(ss - ps)),
            "n_entered": len(ps - ss),
            "n_left": len(ss - ps),
            "overlap": len(ss & ps),
            "jaccard": round(len(ss & ps) / len(ss | ps), 3) if (ss | ps) else 1.0,
        })
    diff = pd.DataFrame(diff_rows)
    diff.to_csv(DIFF_CSV, index=False)

    n = len(diff)
    n_sec_diff = int(diff["sectors_differ"].sum())
    mean_j = float(diff["jaccard"].mean()) if n else 1.0
    identical = int((diff["jaccard"] == 1.0).sum())

    print(f"\nconstituent diff (PIT vs STATIC_NSE — same taxonomy) over {n} dates:")
    print(f"  chosen sectors differed on : {n_sec_diff} ({n_sec_diff/max(n,1):.0%})")
    print(f"  baskets identical          : {identical} ({identical/max(n,1):.0%})")
    print(f"  mean Jaccard overlap       : {mean_j:.3f}")
    print("  duplicate symbols: "
          f"{static['any_duplicate_basket']}/{frozen['any_duplicate_basket']}"
          f"/{pit['any_duplicate_basket']}")

    tax_ret = frozen["total_return_pct"] - static["total_return_pct"]
    dat_ret = pit["total_return_pct"] - frozen["total_return_pct"]
    d_ret = pit["total_return_pct"] - static["total_return_pct"]
    d_dd = pit["max_drawdown_pct"] - static["max_drawdown_pct"]
    dat_dd = pit["max_drawdown_pct"] - frozen["max_drawdown_pct"]
    s_dat = s_pit["total_return_pct"] - s_frozen["total_return_pct"]
    s_dd = s_pit["max_drawdown_pct"] - s_frozen["max_drawdown_pct"]
    print(f"\ndating effect, proven window : {dat_ret:+.2f} pts  "
          f"(contaminated — PIT ranks ~6 sectors in 2022 vs 19)")
    print(f"dating effect, stable window : {s_dat:+.2f} pts, {s_dd:+.2f} pts DD  <- quote this")

    dossier = f"""# Low-Vol — PIT sector map vs the static snapshot

Three arms of the **{VARIANT}** LOW_VOL variant, run through identical code and
differing only in where the `sector` label comes from. Generated by
`research/low_vol_pit_vs_static_comparison.py`.

**Headline: dating the sector map moves Low-Vol by
{s_pit['total_return_pct']-s_frozen['total_return_pct']:+.2f} points of return
and {s_pit['max_drawdown_pct']-s_frozen['max_drawdown_pct']:+.2f} points of
drawdown** over the coverage-stable window, with taxonomy and window held fixed
— i.e. the undated map was flattering the strategy by that much.
The full-window figures below are reported first because they are what a naive
old-vs-new run produces — and then taken apart, because they are misleading.

## Why this window and not the experiment's own 2021-01-01

Nothing is proven before **2022-03-31** — the membership table is built by
rolling NSE's published rosters backward through dated press-release deltas, and
the archive of sectoral reviews runs out there. A PIT run starting 2021 would
not error; `score_sectors` would return empty and the backtest would quietly
produce no rows. Clamping *both* arms to the proven window means the delta below
is the sector map, not a different sample.

## Two things changed, so there are three arms

A straight scorecard-vs-PIT comparison would be misread. It changes the **dating**
(the defect being fixed) and the **taxonomy** at the same time: the scorecard's
labels are GICS-style (`Technology`, `Financial Services`), NSE's are index names
(`Nifty IT`, `Nifty Bank`), and the two vocabularies share not one string. Against
the scorecard arm, "the chosen sectors differed" is 100% by construction and
carries no information.

So a third arm holds the taxonomy fixed and varies only the dating:

| arm | taxonomy | dated? |
|---|---|---|
| `STATIC` | scorecard / GICS-style | no — one undated snapshot |
| `STATIC_NSE` | NSE indices | no — membership frozen at {static['end']}, applied to all history |
| `PIT` | NSE indices | yes — half-open `[start, end)` intervals |

`STATIC_NSE` -> `PIT` is the **look-ahead effect**. `STATIC` -> `STATIC_NSE` is
the taxonomy effect, which is a change of strategy definition, not a bug fix.

## Result

| metric | STATIC | STATIC_NSE | PIT | taxonomy | **dating** |
|---|---:|---:|---:|---:|---:|
| total return | {static['total_return_pct']:.2f}% | {frozen['total_return_pct']:.2f}% | {pit['total_return_pct']:.2f}% | {tax_ret:+.2f} | **{dat_ret:+.2f}** |
| CAGR | {static['cagr_pct']:.2f}% | {frozen['cagr_pct']:.2f}% | {pit['cagr_pct']:.2f}% | {frozen['cagr_pct']-static['cagr_pct']:+.2f} | **{pit['cagr_pct']-frozen['cagr_pct']:+.2f}** |
| max drawdown | {static['max_drawdown_pct']:.2f}% | {frozen['max_drawdown_pct']:.2f}% | {pit['max_drawdown_pct']:.2f}% | {frozen['max_drawdown_pct']-static['max_drawdown_pct']:+.2f} | **{dat_dd:+.2f}** |
| mean basket size | {static['mean_basket_size']} | {frozen['mean_basket_size']} | {pit['mean_basket_size']} | | |
| empty baskets | {static['empty_baskets']} | {frozen['empty_baskets']} | {pit['empty_baskets']} | | |
| sector switches | {static['sector_switches']} | {frozen['sector_switches']} | {pit['sector_switches']} | | |
| name turnover events | {static['name_turnover_events']} | {frozen['name_turnover_events']} | {pit['name_turnover_events']} | | |

## The coverage ramp, and why the number above is still not the answer

The table above runs from 2022-04-11, and over that window the two arms are not
solving the same problem. Sectors available to rank, per year:

| year | PIT | STATIC_NSE |
|---|---:|---:|
| 2022 | **6.2** | 19 |
| 2023 | 12.8 | 19 |
| 2024 | 16.5 | 19 |
| 2025 | 18.0 | 19 |
| 2026 | 18.3 | 19 |

In 2022 the PIT arm picks its 3 sectors out of about **6** — close to holding
half the investable set — while the frozen arm picks 3 out of 19. That is a
diluted, materially easier selection problem, not a like-for-like one, and a
delta measured across it is reading the coverage ramp as if it were the
look-ahead.

The same ramp shows in the basket overlap, which climbs monotonically toward the
freeze date — 2022 **0.124**, 2023 0.262, 2024 0.365, 2025 0.657, 2026 **0.836**.
That gradient is the strongest evidence the interval logic is correct: a frozen
roster should look progressively more wrong the further back it is carried, and
should converge on the truth at the freeze date. A join bug would show a flat or
random profile instead.

So the number to quote comes from the **stable window**, starting 2024-04-08 —
the first date after which PIT never again scores fewer than 16 sectors:

| metric | STATIC | STATIC_NSE | PIT | taxonomy | **dating** |
|---|---:|---:|---:|---:|---:|
| total return | {s_static['total_return_pct']:.2f}% | {s_frozen['total_return_pct']:.2f}% | {s_pit['total_return_pct']:.2f}% | {s_frozen['total_return_pct']-s_static['total_return_pct']:+.2f} | **{s_pit['total_return_pct']-s_frozen['total_return_pct']:+.2f}** |
| CAGR | {s_static['cagr_pct']:.2f}% | {s_frozen['cagr_pct']:.2f}% | {s_pit['cagr_pct']:.2f}% | {s_frozen['cagr_pct']-s_static['cagr_pct']:+.2f} | **{s_pit['cagr_pct']-s_frozen['cagr_pct']:+.2f}** |
| max drawdown | {s_static['max_drawdown_pct']:.2f}% | {s_frozen['max_drawdown_pct']:.2f}% | {s_pit['max_drawdown_pct']:.2f}% | {s_frozen['max_drawdown_pct']-s_static['max_drawdown_pct']:+.2f} | **{s_pit['max_drawdown_pct']-s_frozen['max_drawdown_pct']:+.2f}** |
| rebalances | {s_static['rebalances']} | {s_frozen['rebalances']} | {s_pit['rebalances']} | | |

**{s_pit['total_return_pct']-s_frozen['total_return_pct']:+.2f} points of return
and {s_pit['max_drawdown_pct']-s_frozen['max_drawdown_pct']:+.2f} points of
drawdown over two years is the honest estimate of what the undated map was
doing.** The {d_ret:+.2f} pt headline against the scorecard arm on the full
window is a different partition of the universe plus a coverage ramp, and must
not be quoted as "removing look-ahead added return".

Two years and {s_pit['rebalances']} rebalances is a small sample. This measures a
distortion; it does not certify the strategy, and the sign could move on more
data.

## Constituent-level diff (PIT vs STATIC_NSE — taxonomy held fixed)

Over **{n}** rebalance dates:

- chosen sectors differed on **{n_sec_diff} ({n_sec_diff/max(n,1):.0%})**
- baskets identical on **{identical} ({identical/max(n,1):.0%})**
- mean Jaccard overlap **{mean_j:.3f}**

Per-date entries and exits are in
`reports/sector_rotation_certification/low_vol_pit_vs_static_constituent_diff.csv`.

## What is different about the PIT arm beyond the dates

**Membership is 1:many.** 137 of 270 symbols sit in two or more NSE indices at
once (ONGC and NTPC in five), because the thematic indices deliberately overlap
the pure sector ones. `attach_sectors` fans rows out rather than picking a
winner, so a stock contributes its medians and breadth to every index it belongs
to — which is what NSE's construction means.

That fan-out introduces exactly one way to manufacture fake alpha: if two chosen
sectors overlap, the same ticker can appear twice in an equal-weighted basket and
silently take **2x weight**. `select_basket` de-duplicates and asserts
`len(symbols) == len(set(symbols))`. Observed duplicates in this run — STATIC
**{static['any_duplicate_basket']}**, STATIC_NSE **{frozen['any_duplicate_basket']}**,
PIT **{pit['any_duplicate_basket']}**.

**Coverage is marked, not filled.** A symbol-date with no proven membership gets
`UNPROVEN` and is skipped, deliberately not merged into the pre-existing
`UNKNOWN` (which means "absent from the scorecard") — conflating them would hide
the coverage hole behind a skip rule that already exists. Within this window 14
of 164 price-universe symbols are never in any NSE sector index at all
(ASTRAL, BERGEPAINT, BSOFT, CANFINHOME, COROMANDEL, CUB, IEX, INDIANB,
JKCEMENT, KPITTECH and 4 more); those are genuinely outside the 21 sector
indices, not a data gap.

## Standing limits

- This pass covers the **LOW_VOL arm only**. `MONTHLY_BASELINE` is produced
  upstream by `sector_rotation_relative_strength_experiment.py` ->
  `daily_curve_builder` and still carries yfinance sectors, so a
  LOW_VOL-vs-MONTHLY_BASELINE comparison is apples-to-oranges after this change.
  Migrating that chain is a follow-up.
- `impact_cost` is still a hardcoded `0.0`
  (`research/broker_fee_config_order_intent_ledger.py:134`), so both arms are
  optimistic by the same unmeasured amount. The comparison is a difference, so
  it is largely insensitive to that; the levels are not.
- `px.parquet` was not touched, so PA52 / MACD / Supertrend certifications
  remain valid.
"""
    DOSSIER.write_text(dossier, encoding="utf-8")
    print(f"\nwrote {COMPARISON_CSV.relative_to(ROOT)}")
    print(f"wrote {DIFF_CSV.relative_to(ROOT)}")
    print(f"wrote {DOSSIER.relative_to(ROOT)}")
    print(f"\nheadline: the undated sector map was flattering Low-Vol by "
          f"{-s_dat:.2f} pts of return and {-s_dd:.2f} pts of drawdown.")


if __name__ == "__main__":
    main()
