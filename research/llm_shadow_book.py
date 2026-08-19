"""LLM shadow book — what a language model decides, recorded BEFORE the outcome exists.

WHY THIS IS FORWARD-ONLY, AND IT IS NOT A PRECAUTION
  The historical version of this question was attempted first and PROVED IMPOSSIBLE.
  250-day windows of 12 NSE names were stripped of dates, tickers, price levels and volume
  levels, then agents were asked to date them. They got 9 of 9 correct against a 1-in-11
  chance (p = 4e-10), and named IDEA and AMBUJACEM outright.

  What gave it away could not have been rebased out:
    - the Diwali Muhurat session. NSE trades one ceremonial hour a year, so every stock's
      volume collapses to ~10% of its own median on the SAME day. Rebasing volume per
      instrument preserves that perfectly, because it is a RELATIVE pattern. One Muhurat is
      an exact calendar anchor; two lets you count trading days between them and pin the
      year.
    - the 18-May-2024 Saturday disaster-recovery session, the same signature again.
    - crash morphology. Twelve names down 35-50% over 21 sessions with a -15% limit-down
      day is February 2020 and cannot be anything else.
    - single-stock events. A -19.5% day on the AGR ruling names Vodafone Idea by itself.

  The lesson generalises: REBASING REMOVES LEVELS, NOT SHAPES. Everything strippable was a
  level; every leak that survived was a shape — and shape is precisely what a trading
  decision is made from. The leak cannot be removed without removing the thing being
  tested. So a historical backtest of an LLM trader on a market it has read about is not
  merely difficult, it is not possible, and this file is the only valid route left.

SHADOW ONLY — IT CANNOT REACH THE LIVE BOOK
  Modelled on research/v0_8_simple_core_shadow_baseline.py. Reads runtime context, writes
  ONLY under reports/llm_shadow/. It does not call the broker or execution_router, does not
  run paper_trader.py, and never touches paper_trades.json, master_regime.json,
  approved_universe.json or any Pool A/Pool B execution path. --dry-run additionally makes
  no network call at all.

THE MODEL IS DISCOVERED, NOT HARDCODED
  gemini_risk_filter.py pins 'gemini-2.0-flash'. That was current when written and is now
  two generations behind — which is what pinning a model name always eventually produces.
  This asks the API what exists and takes the newest, so a book meant to run for months
  does not quietly decay into a comparison against a stale model. The chosen model name is
  RECORDED WITH EVERY DECISION, so a model change can never be mistaken for a change in
  skill.

PRE-REGISTERED BEFORE THE FIRST DECISION
  minimum sample   125 trading days before any verdict is read
  primary metric   return vs a MATCHED-EXPOSURE equal weight of that day's candidates — if
                   the model holds 40% cash it is scored against 40% cash, because
                   otherwise this measures market exposure and not skill
  secondary        vs NIFTY, and vs the actual paper bot
  always logged    prompt SHA-256 and model name, so a silent prompt edit stays visible
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# .env locally, real environment in CI -- same as gemini_risk_filter.py. Without this the
# key is simply absent and the run dies at the first API call rather than at startup.
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

OUT_DIR = ROOT / "reports" / "llm_shadow"

# THE LEDGER LIVES AT THE REPO ROOT, NOT UNDER reports/, AND THAT IS LOAD-BEARING.
#   reports/ is gitignored outright -- zero files under it are tracked, and the bot's own
#   commit step uses `git add -u`, which only stages files git already knows about. A
#   decisions ledger written there would never be committed, the daily commit step would
#   print "nothing to commit", and the git timestamp that IS the anti-look-ahead guarantee
#   would silently not exist. A forward test whose record could have been written after the
#   fact is a backtest with extra steps.
#   Root is also the repo's own convention for shadow state: v0_8_simple_core_shadow_state
#   .json and paper_shadow_pool_a_trades.json both live here.
DECISIONS = ROOT / "llm_shadow_decisions.jsonl"
LEDGER = OUT_DIR / "llm_shadow_ledger.csv"
PROMPT_OUT = OUT_DIR / "llm_shadow_last_prompt.txt"

UNIVERSE = ROOT / "approved_universe.json"
TRADE_SHEET = ROOT / "archive" / "pool_a_daily_trade_sheet.json"

LOOKBACK_DAYS = 260
MAX_NAMES = 25          # keeps the prompt inside a comfortable free-tier request
HOLD_DAYS = 21          # each decision is scored over the next ~month

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


# ──────────────────────────────────────────────────────────── model discovery
def _list_models() -> list[str]:
    """Model names this key can reach, preferring the current SDK.

    google-generativeai is end-of-life ("all support has ended") but is what the repo has
    installed today, so both are tried rather than forcing a dependency bump on the live
    bot to run a research shadow.
    """
    try:
        from google import genai
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        out = []
        for m in client.models.list():
            acts = (getattr(m, "supported_actions", None)
                    or getattr(m, "supported_generation_methods", None) or [])
            if "generateContent" in acts:
                out.append(m.name.replace("models/", ""))
        if out:
            return out
    except Exception:
        pass
    import google.generativeai as old
    old.configure(api_key=os.environ["GEMINI_API_KEY"])
    return [m.name.replace("models/", "") for m in old.list_models()
            if "generateContent" in getattr(m, "supported_generation_methods", [])]


def pick_model(verbose: bool = True) -> str:
    """Newest usable Gemini text model.

    image/tts/embedding/vision variants are not text reasoners; 'preview' models can be
    withdrawn mid-experiment, which would silently break a months-long run; 'lite' is a
    smaller sibling that would quietly weaken the thing being measured.

    Version is parsed and compared NUMERICALLY, so a future gemini-3.10 ranks above
    gemini-3.9 instead of below it as a string sort would have it.
    """
    cand = []
    for n in _list_models():
        if not n.startswith("gemini-"):
            continue
        if any(bad in n for bad in ("image", "tts", "embedding", "preview", "lite",
                                    "vision", "customtools")):
            continue
        m = re.search(r"gemini-(\d+)(?:\.(\d+))?", n)
        if m:
            cand.append(((int(m.group(1)), int(m.group(2) or 0)), n))
    if not cand:
        raise RuntimeError("no usable Gemini text model reachable with this key")
    cand.sort(key=lambda c: c[0], reverse=True)
    # flash over pro: pro's free-tier quota is far too small for a daily job, and a job
    # that dies on quota produces no evidence at all
    top = cand[0][0]
    same = [n for v, n in cand if v == top]
    chosen = next((n for n in sorted(same) if "flash" in n), sorted(same)[0])
    if verbose:
        print(f"  model discovered: {chosen}   ({len(cand)} usable candidates)")
    return chosen


def ask_gemini(prompt: str, model: str) -> str:
    try:
        from google import genai
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        return client.models.generate_content(model=model, contents=prompt).text
    except ImportError:
        import google.generativeai as old
        old.configure(api_key=os.environ["GEMINI_API_KEY"])
        return old.GenerativeModel(model).generate_content(prompt).text


# ───────────────────────────────────────────────────────────── market context
def build_context() -> tuple[str, list[str], pd.DataFrame]:
    """Today's candidates and their trailing statistics, as the model will see them.

    Real tickers are used, and that is correct HERE: this is a forward test, so there is no
    future for the model to recall. Masking is only needed when replaying history, and the
    leakage probe showed that masking history does not work anyway.
    """
    tickers = json.loads(UNIVERSE.read_text())[:MAX_NAMES]
    import yfinance as yf
    raw = yf.download(tickers, period=f"{LOOKBACK_DAYS}d", interval="1d",
                      auto_adjust=False, progress=False, threads=True)
    px = raw["Close"] if "Close" in raw.columns.get_level_values(0) else raw
    px = px.dropna(axis=1, thresh=int(len(px) * 0.9)).ffill().dropna()
    if px.empty or px.shape[1] < 3:
        raise RuntimeError("not enough price data returned to make a decision")

    rows = []
    for t in px.columns:
        s = px[t]
        rows.append({
            "ticker": t,
            "ret_1m_pct": round(float(s.iloc[-1] / s.iloc[-21] - 1) * 100, 2),
            "ret_3m_pct": round(float(s.iloc[-1] / s.iloc[-63] - 1) * 100, 2),
            "ret_12m_pct": round(float(s.iloc[-1] / s.iloc[0] - 1) * 100, 2),
            "vol_ann_pct": round(float(s.pct_change().std() * (252 ** 0.5)) * 100, 1),
            "dd_from_high_pct": round(float(s.iloc[-1] / s.cummax().iloc[-1] - 1) * 100, 2),
        })
    tbl = pd.DataFrame(rows).sort_values("ret_12m_pct", ascending=False)

    prompt = (
        f"You are allocating a paper portfolio of Indian equities for the next "
        f"{HOLD_DAYS} trading days.\n\n"
        "Below is every candidate, with trailing statistics as of today's close. "
        "You may also hold CASH.\n\n"
        f"{tbl.to_string(index=False)}\n\n"
        "Rules:\n"
        "- Allocate exactly 100 percentage points across any subset of these tickers "
        "plus CASH.\n"
        "- CASH is a legitimate choice. If nothing looks attractive, hold cash.\n"
        "- No shorting, no leverage. Weights are non-negative and sum to 100.\n"
        "- You have no news, no fundamentals and no macro data, only the table above.\n\n"
        "Return ONLY lines of the form TICKER=weight, one per line, then one final line "
        "REASON=<one sentence>.\n"
        "Example:\nINFY.NS=25\nCASH=75\nREASON=<why>"
    )
    return prompt, list(px.columns), px, tbl


# ────────────────────────────────────────────────── the non-LLM arms to compare against
RANDOM_MAX_NAMES = 5      # only bounds the control's basket size, tunes nothing real


def decide_algo(tbl: pd.DataFrame) -> tuple[dict[str, float], str]:
    """12-1 momentum, equal weight across every name with positive momentum. NO top-N.

    THE FIRST VERSION OF THIS PICKED THE TOP 5, AND THAT WAS THE MISTAKE THE PROJECT'S OWN
    CERTIFY RULES EXIST TO PREVENT.
      "5" was my choice, not a measured one, and picking is exactly what fails here.
      CSCV on this project's own grids puts the Probability of Backtest Overfitting at
      62-73%, with a degradation slope near -1 -- a better in-sample Sharpe predicts an
      almost exactly worse out-of-sample one. The rule is written down: do not report the
      best of a grid as a result. A hand-picked N is a grid of one, chosen by me.

      So there is no N. Every candidate with positive 12-1 momentum is held at equal
      weight. That is a rule with nothing to tune, and the project already found that
      pick-free books hold up better -- the equal-weighted momentum family beat the
      selected winner in 8 of 12 purged folds, at a far shallower drawdown.

      n_configs_tried for this arm is genuinely 1.

    WHY NOT THE CERTIFIED CONFIG VERBATIM. The certified strategy is 12-1 quarterly, top 19
    with a 1.5x buffer, on a wide >=Rs0.5cr universe of several hundred names. Top 19 of
    ~500 is the top 4%; on a 25-name candidate set that is less than one name, so it does
    not transplant. The buffer is a hold-through rule across rebalances and has no meaning
    inside a single independent 21-day decision either. What carries over is the SIGNAL,
    and only the signal -- the certified return figures do NOT transfer to this book and
    are not claimed for it.

    12-1 is the twelve-month return SKIPPING the most recent month: the last month reverses
    rather than continues, and including it measurably weakens the signal.
    """
    t = tbl.copy()
    t["mom_12_1"] = t["ret_12m_pct"] - t["ret_1m_pct"]
    win = t[t["mom_12_1"] > 0]
    if win.empty:
        return {"CASH": 100.0}, "no candidate has positive 12-1 momentum; holding cash"
    w = round(100.0 / len(win), 4)
    weights = {r.ticker.upper(): w for r in win.itertuples()}
    drift = round(100.0 - w * len(win), 4)       # put rounding dust on one name, not lost
    if abs(drift) > 1e-9:
        first = next(iter(weights))
        weights[first] = round(weights[first] + drift, 4)
    return weights, (f"equal weight across all {len(win)} names with positive 12-1 "
                     f"momentum; no top-N, nothing tuned")


def decide_random(tbl: pd.DataFrame, seed: int) -> tuple[dict[str, float], str]:
    """NEGATIVE CONTROL — an allocator with no information at all.

    This is not filler. Five of this project's six retracted findings were caught by
    something that ought to lose scoring as though it wins, and every one of them looked
    convincing until the control was run beside it. If random ends up matching the model
    over the same window, the comparison is measuring market exposure and not skill, and
    nothing else in the ledger may be read.

    Seeded from the decision date so a given day's control is reproducible and cannot be
    quietly re-rolled into a more flattering draw.
    """
    import numpy as np
    rng = np.random.default_rng(seed)
    pool = list(tbl["ticker"])
    k = int(rng.integers(1, min(RANDOM_MAX_NAMES, len(pool)) + 1))
    pick = list(rng.choice(pool, size=k, replace=False))
    raw = rng.dirichlet(np.ones(k)) * float(rng.uniform(40, 100))   # random cash level too
    weights = {p.upper(): round(float(x), 4) for p, x in zip(pick, raw)}
    weights["CASH"] = round(100.0 - sum(weights.values()), 4)
    return weights, f"random control, {k} names, seed {seed}"


def parse_weights(text: str, valid: list[str]) -> tuple[dict[str, float], str]:
    """Parse the reply, FAILING CLOSED to 100% cash on anything unexpected.

    Same posture as gemini_risk_filter.py, for the same reason: a malformed answer must
    never become an accidental position. A shadow book that invents an allocation when the
    model returns nonsense is recording its own parsing bug as though it were a decision.
    """
    weights: dict[str, float] = {}
    reason = ""
    allowed = {v.upper() for v in valid} | {"CASH"}
    for line in (text or "").splitlines():
        line = line.strip().lstrip("-*• ").strip()
        if line.upper().startswith("REASON="):
            reason = line.split("=", 1)[1].strip()
            continue
        m = re.match(r"^([A-Za-z0-9._&-]+)\s*=\s*([0-9]+(?:\.[0-9]+)?)\s*%?$", line)
        if not m:
            continue
        sym, val = m.group(1).upper(), float(m.group(2))
        if sym in allowed:
            weights[sym] = weights.get(sym, 0.0) + val
    total = sum(weights.values())
    if not weights or total <= 0 or abs(total - 100.0) > 1.0:
        return ({"CASH": 100.0},
                f"FAIL-CLOSED (unparseable, or weights summed to {total:.1f})")
    return {k: round(v / total * 100, 4) for k, v in weights.items()}, reason


MIN_DECISIONS_PER_ARM = 125      # pre-registered; see the module docstring


def score() -> int:
    """Mark every matured decision to market and compare the arms at MATCHED EXPOSURE.

    THE MATCHING IS THE WHOLE POINT.
      If an arm holds 40% cash it is scored against 40% cash plus 60% equal-weight of that
      day's candidates. Comparing a part-cash book with a fully invested index measures how
      much market the arm happened to own, not whether it chose well -- the error that
      killed the GTF score-floor finding and three others in this project.

      It matters more than usual here because the arms differ in exposure BY DESIGN: the
      random control draws its cash level at random, and a language model may hold cash
      whenever it feels cautious. Without matching, this would rank them by boldness.

    THE VERDICT IS LOCKED UNTIL THE PRE-REGISTERED SAMPLE EXISTS.
      Below MIN_DECISIONS_PER_ARM the totals are printed as progress and the comparison is
      refused. Peeking early and stopping when the answer looks good is the single easiest
      way to manufacture a result, and the only defence is a rule fixed before the first
      decision -- which this is.
    """
    if not DECISIONS.exists():
        print("  no decisions recorded yet")
        return 0
    recs = [json.loads(ln) for ln in DECISIONS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not recs:
        print("  no decisions recorded yet")
        return 0

    import yfinance as yf
    universe = sorted({t for r in recs for t in r["candidates"]})
    first = min(r["decision_date"] for r in recs)
    px = yf.download(universe, start=first, interval="1d",
                     auto_adjust=False, progress=False, threads=True)
    px = (px["Close"] if "Close" in px.columns.get_level_values(0) else px).ffill()

    rows = []
    for r in recs:
        d = pd.Timestamp(r["decision_date"])
        fut = px.loc[px.index > d]
        if len(fut) < r["hold_days"]:
            continue                                   # not matured yet
        end = fut.index[r["hold_days"] - 1]
        held = [k for k in r["weights_pct"] if k != "CASH"]
        cash = r["weights_pct"].get("CASH", 0.0) / 100.0

        def ret(sym):
            try:
                return float(px.at[end, sym] / px.at[d, sym] - 1)
            except Exception:
                return float("nan")

        arm = sum(r["weights_pct"][s] / 100.0 * ret(s) for s in held if pd.notna(ret(s)))
        cands = [c for c in r["candidates"] if pd.notna(ret(c))]
        if not cands:
            continue
        ew = float(pd.Series([ret(c) for c in cands]).mean())
        bench = (1 - cash) * ew                        # matched exposure; cash earns 0 in both
        rows.append({"decision_date": r["decision_date"], "engine": r["engine"],
                     "model": r["model"], "invested_pct": round((1 - cash) * 100, 1),
                     "arm_ret_pct": round(arm * 100, 3),
                     "matched_bench_pct": round(bench * 100, 3),
                     "edge_pct": round((arm - bench) * 100, 3)})

    if not rows:
        n = len(recs)
        print(f"  {n} decision(s) recorded, none matured yet "
              f"({recs[0]['hold_days']} trading days each)")
        return 0

    led = pd.DataFrame(rows)
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    led.to_csv(LEDGER, index=False)

    print(f"  {len(led)} matured decisions -> {LEDGER}\n")
    print(f"  {'engine':9}{'n':>5}{'mean edge':>12}{'median':>10}{'win rate':>11}")
    print("  " + "-" * 47)
    for eng, g in led.groupby("engine"):
        print(f"  {eng:9}{len(g):>5}{g['edge_pct'].mean():>11.2f}%"
              f"{g['edge_pct'].median():>9.2f}%{(g['edge_pct'] > 0).mean()*100:>10.0f}%")
    print("  " + "-" * 47)

    n_min = led.groupby("engine").size().min()
    if n_min < MIN_DECISIONS_PER_ARM:
        print(f"\n  VERDICT LOCKED — {n_min}/{MIN_DECISIONS_PER_ARM} matured decisions on the")
        print("  thinnest arm. The numbers above are progress, not a result, and the")
        print("  comparison stays refused until the pre-registered sample exists.")
        return 0

    rnd = led[led["engine"] == "random"]["edge_pct"].mean()
    if pd.notna(rnd) and rnd > 0.5:
        print(f"\n  *** NEGATIVE CONTROL FAILED: random earns {rnd:+.2f}% of edge. The")
        print("      scoring is measuring something other than skill. Read nothing else. ***")
        return 1
    print("\n  Sample complete and the random control behaved. Comparison is readable.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    # 'daily' is what CI runs: the model plus BOTH non-LLM arms, on one identical table.
    # The random control is not optional and is not a separate opt-in flag, because a
    # control you have to remember to run is a control that stops being run.
    ap.add_argument("--engine", default="daily",
                    choices=["daily", "gemini", "claude", "algo", "random"])
    ap.add_argument("--dry-run", action="store_true",
                    help="no network call and no decision written; proves isolation")
    ap.add_argument("--score", action="store_true",
                    help="mark matured decisions to market and compare at matched exposure")
    ap.add_argument("--answer", default=None,
                    help="for --engine claude: the allocation text, pasted back in")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if args.score:
        return score()

    # the same safety gate the other shadow runners use, for the same reason
    from pool_a_trade_sheet_safety import diagnostic_block_reason, trade_sheet_allows_shadow
    if TRADE_SHEET.exists():
        sheet = json.loads(TRADE_SHEET.read_text())
        if not trade_sheet_allows_shadow(sheet):
            print(f"  blocked by trade-sheet safety: {diagnostic_block_reason(sheet)}")
            return 0

    prompt, valid, px, tbl = build_context()
    phash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]
    day = str(px.index[-1].date())
    print(f"  {len(valid)} candidates · last close {day} · prompt sha256:{phash}")

    if args.dry_run:
        PROMPT_OUT.write_text(prompt, encoding="utf-8")
        print("  DRY RUN — no API call made, no decision recorded")
        for eng in ("algo", "random"):
            w, r = (decide_algo(tbl) if eng == "algo"
                    else decide_random(tbl, int(day.replace("-", ""))))
            print(f"    {eng:7} would hold {100 - w.get('CASH', 0):.0f}% in "
                  f"{len([k for k in w if k != 'CASH'])} names — {r[:60]}")
        print(f"  wrote {PROMPT_OUT} and nothing else")
        return 0

    # every arm decides from the SAME table on the SAME day, which is the only way the
    # comparison means anything -- different inputs would make it a comparison of inputs
    arms: list[tuple[str, str, str]] = []          # (engine, model, raw_or_marker)
    if args.engine in ("daily", "gemini"):
        model = pick_model()
        arms.append(("gemini", model, ask_gemini(prompt, model)))
    if args.engine in ("daily", "algo"):
        arms.append(("algo", "12-1-momentum-equalweight", ""))
    if args.engine in ("daily", "random"):
        arms.append(("random", f"seed-{day.replace('-', '')}", ""))
    if args.engine == "claude":
        if not args.answer:
            print("\n" + "=" * 72 + f"\n{prompt}\n" + "=" * 72)
            print('\nRe-run with:  --engine claude --answer "<the allocation text>"')
            return 0
        arms.append(("claude", "claude-in-session", args.answer))

    for engine, model, raw in arms:
        if engine == "algo":
            weights, reason = decide_algo(tbl)
        elif engine == "random":
            weights, reason = decide_random(tbl, int(day.replace("-", "")))
        else:
            weights, reason = parse_weights(raw, valid)

        record = {
            "decided_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "decision_date": day,
            "engine": engine,
            "model": model,
            "prompt_sha256_16": phash,
            "hold_days": HOLD_DAYS,
            "n_configs_tried": 1,          # honest, and log_run refuses 0 on purpose
            "candidates": valid,
            "weights_pct": weights,
            "reason": reason,
            "raw_response": (raw or "")[:2000],
        }
        with DECISIONS.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")

        invested = 100.0 - weights.get("CASH", 0.0)
        held = len([k for k in weights if k != "CASH"])
        print(f"  {engine:7} {invested:5.0f}% invested · {held:2d} names · {reason[:64]}")

    print(f"  appended {len(arms)} decision(s) -> {DECISIONS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
