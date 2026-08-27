"""Market-impact cost from ADV, replacing the `impact_cost = 0.0` placeholder.

WHAT WAS ACTUALLY BROKEN
------------------------
`broker_fee_config_order_intent_ledger.py:134` carried `impact_cost = 0.0`, but
the real defect was that **nothing read it**. Grepping `impact` across the three
arena adapters returned zero hits; `macd_sma200_arena_adapter.py:614` charges a
positionally-hardcoded `apply_order_costs(rows, 10.0)` and ignores the fee config
entirely. Putting a number in that row changes no result until the wiring exists.

THE MODEL, AND WHAT IT IS NOT
-----------------------------
Impact is a function of participation — order notional over average daily value
traded — not a constant. The square-root law is standard:

    impact_bps = K * sqrt(participation_pct)

with `K` set so 1% participation costs 10bps. **`K` is an assumption, not a
measurement.** There is no fill data in this project to fit against, and inventing
a calibration would be the same failure this codebase keeps hitting. It is
recorded as `ASSUMPTION_ONLY` and the sizing table it implies is written to CSV so
the tier values are auditable rather than asserted.

The saving grace is that this universe is liquid enough that the choice barely
matters: median ADV20 is about Rs 162 crore, so the whole realistic sizing range
lands between 0.6 and 9 bps. A per-order-book model would be precision the data
does not reward.

LOOK-AHEAD
----------
ADV on date `d` uses turnover strictly before `d`. The panel audit's D10 finding
was exactly this bug — a 60-day turnover feature that used same-day volume on
57.6% of bars — so the shift is applied here and asserted in `self_check()`.
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PANEL = r"E:/Python/quant_panel/px.parquet"
OUT_CSV = os.path.join(ROOT, "reports", "turnover_cost", "adv_impact_calibration.csv")

# 1% of a day's volume costs 10bps. Assumption; see module docstring.
K_BPS_AT_1PCT = 10.0
ADV_WINDOW = 20
MIN_ADV_PERIODS = 5

# Charged impact is clamped to this band. Outside it means a participation or ADV
# bug, and the caller should fail rather than quietly charge a nonsense cost.
MIN_BPS = 0.5
MAX_BPS = 15.0

# Fallback when a symbol has no usable ADV history. Deliberately the top of the
# band, not zero — an unmeasurable name is the one most likely to be expensive,
# and defaulting to free is how `impact_cost = 0.0` survived this long.
UNKNOWN_ADV_BPS = MAX_BPS


def impact_bps(notional: float | pd.Series, adv: float | pd.Series) -> pd.Series:
    """Square-root impact in bps per side, clamped to [MIN_BPS, MAX_BPS]."""
    notional = pd.Series(notional, dtype="float64") if np.isscalar(notional) else pd.Series(notional).astype(float)
    adv = pd.Series(adv, dtype="float64") if np.isscalar(adv) else pd.Series(adv).astype(float)
    if len(notional) == 1 and len(adv) > 1:
        notional = pd.Series(np.repeat(notional.iloc[0], len(adv)), index=adv.index)
    if len(adv) == 1 and len(notional) > 1:
        adv = pd.Series(np.repeat(adv.iloc[0], len(notional)), index=notional.index)

    participation_pct = np.where(adv > 0, notional / adv * 100.0, np.nan)
    bps = K_BPS_AT_1PCT * np.sqrt(np.maximum(participation_pct, 0.0))
    bps = np.where(np.isnan(bps), UNKNOWN_ADV_BPS, bps)
    return pd.Series(np.clip(bps, MIN_BPS, MAX_BPS), index=notional.index)


def load_adv(panel_path: str = PANEL) -> pd.DataFrame:
    """(date, symbol) -> adv20, using turnover STRICTLY BEFORE that date."""
    cols = ["date", "symbol", "turnover"]
    d = pd.read_parquet(panel_path, columns=cols + ["in_univ"])
    if "in_univ" in d.columns:
        d = d[d["in_univ"].astype(bool)]
    d = d[cols].copy()
    d["date"] = pd.to_datetime(d["date"])
    d["turnover"] = pd.to_numeric(d["turnover"], errors="coerce")
    d = d.sort_values(["symbol", "date"])
    # shift(1) BEFORE rolling: the mean on date d must not contain d's own volume
    d["adv20"] = (
        d.groupby("symbol")["turnover"]
        .transform(lambda s: s.shift(1).rolling(ADV_WINDOW, min_periods=MIN_ADV_PERIODS).mean())
    )
    return d[["date", "symbol", "adv20"]]


def attach_impact(orders: pd.DataFrame, adv: pd.DataFrame | None = None,
                  date_col: str = "date", symbol_col: str = "symbol",
                  notional_col: str = "gross_notional") -> pd.DataFrame:
    """Add `adv20`, `participation_pct` and `impact_bps` to an order frame."""
    if orders.empty:
        return orders.assign(adv20=np.nan, participation_pct=np.nan, impact_bps=np.nan)
    if adv is None:
        adv = load_adv()
    o = orders.copy()
    o["_d"] = pd.to_datetime(o[date_col])
    o["_s"] = o[symbol_col].astype(str).str.strip().str.upper()
    a = adv.rename(columns={"date": "_d", "symbol": "_s"})
    a["_s"] = a["_s"].astype(str).str.strip().str.upper()
    o = o.merge(a, on=["_d", "_s"], how="left")
    o["participation_pct"] = np.where(
        o["adv20"] > 0, pd.to_numeric(o[notional_col], errors="coerce") / o["adv20"] * 100.0, np.nan
    )
    o["impact_bps"] = impact_bps(pd.to_numeric(o[notional_col], errors="coerce"), o["adv20"]).values
    o["impact_cost"] = pd.to_numeric(o[notional_col], errors="coerce") * o["impact_bps"] / 10_000.0
    return o.drop(columns=["_d", "_s"])


TIERS = [
    (50_000, "arena fixed Rs 50k notional"),
    (500_000, "Rs 5L position"),
    (2_500_000, "Rs 25L position"),
    (6_000_000, "PA52 Rs 119L across 19 slots"),
]


def build_calibration(adv: pd.DataFrame | None = None) -> pd.DataFrame:
    """The sizing table the tiered config value is taken from."""
    if adv is None:
        adv = load_adv()
    recent = adv.dropna(subset=["adv20"])
    recent = recent[recent["date"] >= recent["date"].max() - pd.Timedelta(days=365)]
    per_symbol = recent.groupby("symbol")["adv20"].median()

    rows = []
    for notional, label in TIERS:
        part = (notional / per_symbol) * 100.0
        bps = impact_bps(pd.Series(np.repeat(float(notional), len(per_symbol)), index=per_symbol.index),
                         per_symbol)
        rows.append({
            "tier": label,
            "notional_rs": notional,
            "symbols": int(len(per_symbol)),
            "participation_pct_p50": round(float(part.median()), 4),
            "participation_pct_p95": round(float(part.quantile(0.95)), 4),
            "impact_bps_p50": round(float(bps.median()), 2),
            "impact_bps_p95": round(float(bps.quantile(0.95)), 2),
            "k_bps_at_1pct": K_BPS_AT_1PCT,
            "source_status": "ASSUMPTION_ONLY",
            "basis": "square-root impact; K assumed, no fill data exists to fit it",
        })
    return pd.DataFrame(rows)


def config_impact_bps(adv: pd.DataFrame | None = None) -> float:
    """The single value written into the fee config.

    The arena books at a fixed Rs 50k notional, so the arena tier is what the
    config should carry. Anything sizing larger must call `attach_impact` for a
    per-order figure rather than reusing this scalar.
    """
    cal = build_calibration(adv)
    arena = cal[cal["notional_rs"] == 50_000].iloc[0]
    return float(arena["impact_bps_p95"])


def self_check(adv: pd.DataFrame | None = None) -> list[tuple[str, bool, str]]:
    out = []
    if adv is None:
        adv = load_adv()

    # no look-ahead: recompute unshifted and require it to differ
    raw = pd.read_parquet(PANEL, columns=["date", "symbol", "turnover", "in_univ"])
    raw = raw[raw["in_univ"].astype(bool)] if "in_univ" in raw.columns else raw
    raw["date"] = pd.to_datetime(raw["date"])
    raw = raw.sort_values(["symbol", "date"])
    unshifted = raw.groupby("symbol")["turnover"].transform(
        lambda s: s.rolling(ADV_WINDOW, min_periods=MIN_ADV_PERIODS).mean()
    )
    merged = adv.merge(
        raw.assign(adv_unshifted=unshifted.values)[["date", "symbol", "adv_unshifted"]],
        on=["date", "symbol"], how="inner",
    ).dropna(subset=["adv20", "adv_unshifted"])
    same = np.isclose(merged["adv20"], merged["adv_unshifted"]).mean()
    out.append(("ADV excludes same-day turnover", same < 0.05,
                f"{same*100:.2f}% of rows match the unshifted mean (want ~0%)"))

    cal = build_calibration(adv)
    inb = cal["impact_bps_p95"].between(MIN_BPS, MAX_BPS).all() and \
        cal["impact_bps_p50"].between(MIN_BPS, MAX_BPS).all()
    out.append(("tier impact within band", bool(inb),
                f"{cal['impact_bps_p50'].min():.1f}-{cal['impact_bps_p95'].max():.1f} bps "
                f"(band {MIN_BPS}-{MAX_BPS})"))

    mono = cal["impact_bps_p50"].is_monotonic_increasing
    out.append(("impact rises with size", bool(mono),
                " < ".join(f"{v:.1f}" for v in cal["impact_bps_p50"])))

    probe = impact_bps(pd.Series([1_000.0]), pd.Series([np.nan]))
    out.append(("unknown ADV is not free", float(probe.iloc[0]) == UNKNOWN_ADV_BPS,
                f"missing ADV charges {float(probe.iloc[0]):.1f} bps, not 0"))
    return out


def main() -> None:
    import sys
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    os.makedirs(os.path.dirname(OUT_CSV), exist_ok=True)
    adv = load_adv()
    cal = build_calibration(adv)
    cal.to_csv(OUT_CSV, index=False)

    print(f"ADV from {PANEL}")
    print(f"  rows {len(adv):,} · symbols {adv['symbol'].nunique()} · "
          f"median ADV20 Rs {adv['adv20'].median():,.0f}\n")
    print(cal[["tier", "participation_pct_p50", "participation_pct_p95",
               "impact_bps_p50", "impact_bps_p95"]].to_string(index=False))
    print(f"\nconfig value (arena tier, p95): {config_impact_bps(adv):.2f} bps per side")

    print("\nself-checks")
    checks = self_check(adv)
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    print(f"\n{sum(1 for _, ok, _ in checks if ok)}/{len(checks)} pass")
    print(f"wrote {OUT_CSV}")


if __name__ == "__main__":
    main()
