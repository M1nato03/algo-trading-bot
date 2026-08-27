"""
Score the scanner candidates that were emitted and never acted on.

Pool A has been frozen in GOLDBEES/EBBETF0430 since 2026-04-23 with
`trade_allowed=false`, while the XGBoost scanner kept emitting daily candidates
that nothing consumed. Git history preserved 40 of those sheets, giving 181
decisions NOT taken.

This replays each one under the sheet's OWN rules — the stop, target and holding
period it published at the time — and reports what the freeze actually cost or
saved. That number has never been measured; the freeze was justified on a
regime call, not on outcomes.

Rules replayed exactly as published:
    exit at stop_loss_price if the low ever touches it
    else exit at take_profit_price if the high ever touches it
    else exit at the close after holding_period_days
Stop is checked first on any bar where both are touched — the conservative
reading, since intrabar order is unknowable from daily data.

Output: reports/decision_journal/skipped_candidate_outcomes.csv
"""
from __future__ import annotations

import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JOURNAL = os.path.join(ROOT, "reports", "decision_journal", "decision_journal.jsonl")
OUT = os.path.join(ROOT, "reports", "decision_journal", "skipped_candidate_outcomes.csv")
PRICES = os.path.join(ROOT, "reports", "decision_journal", "_candidate_prices.parquet")


def load_prices(symbols, start, end):
    if os.path.exists(PRICES):
        d = pd.read_parquet(PRICES)
        if set(symbols) <= set(d["symbol"].unique()):
            print(f"  reusing cached prices ({d['symbol'].nunique()} symbols)")
            return d
    import yfinance as yf
    print(f"  downloading {len(symbols)} symbols {start}..{end}")
    raw = yf.download([f"{s}.NS" for s in symbols], start=start, end=end,
                      interval="1d", auto_adjust=False, progress=False, threads=True)
    frames = []
    for field in ("High", "Low", "Close"):
        if field not in raw.columns.get_level_values(0):
            continue
        f = raw[field].stack().reset_index()
        f.columns = ["date", "tk", field.lower()]
        frames.append(f.set_index(["date", "tk"]))
    d = pd.concat(frames, axis=1).reset_index()
    d["symbol"] = d["tk"].str.replace(".NS", "", regex=False)
    d = d.drop(columns=["tk"]).dropna()
    d.to_parquet(PRICES, index=False)
    return d


def main() -> None:
    rows = [json.loads(l) for l in open(JOURNAL, encoding="utf-8") if l.strip()]
    sk = [r for r in rows if r["action"] == "SKIPPED" and r.get("meta", {}).get("entry_ref")]
    if not sk:
        raise SystemExit("no scored-able skipped candidates — re-run build_decision_journal.py")

    syms = sorted({r["symbol"] for r in sk})
    lo = min(r["ts"] for r in sk)
    hi = (pd.Timestamp(max(r["ts"] for r in sk)) + pd.Timedelta(days=90)).date().isoformat()
    print(f"scoring {len(sk)} skipped candidates · {len(syms)} symbols · {lo}..{hi}")
    px = load_prices(syms, lo, hi)
    px["date"] = pd.to_datetime(px["date"])

    out = []
    for r in sk:
        m = r["meta"]
        s, d0 = r["symbol"], pd.Timestamp(r["ts"])
        hold = int(m.get("hold_days") or 20)
        w = px[(px["symbol"] == s) & (px["date"] > d0)].sort_values("date").head(hold + 1)
        if len(w) < 2:
            continue
        entry_px = float(m["entry_ref"])
        sl, tp = m.get("stop_loss"), m.get("take_profit")
        exit_px, reason, bars = float(w.iloc[-1]["close"]), "TIME_STOP", len(w)
        for i, b in enumerate(w.itertuples(), 1):
            if sl and b.low <= float(sl):          # stop first — conservative
                exit_px, reason, bars = float(sl), "STOP_LOSS", i
                break
            if tp and b.high >= float(tp):
                exit_px, reason, bars = float(tp), "TAKE_PROFIT", i
                break
        shares = float(m.get("shares") or 0)
        pnl = (exit_px - entry_px) * shares
        out.append({"date": r["ts"], "symbol": s, "probability": m.get("probability"),
                    "entry": entry_px, "exit": exit_px, "exit_reason": reason,
                    "bars_held": bars, "shares": shares,
                    "position_value": m.get("position_value"),
                    "pnl": round(pnl, 2),
                    "pnl_pct": round((exit_px / entry_px - 1) * 100, 2)})

    d = pd.DataFrame(out)
    d.to_csv(OUT, index=False)
    tot = d["pnl"].sum()
    wins = (d["pnl"] > 0).sum()
    print(f"\n{len(d)} scored ({len(sk)-len(d)} lacked forward prices)")
    print(f"  {'exit reason':<14}{'n':>5}{'avg %':>9}{'total P&L':>14}")
    print("  " + "-" * 43)
    for k, g in d.groupby("exit_reason"):
        print(f"  {k:<14}{len(g):>5}{g.pnl_pct.mean():>8.2f}%{g.pnl.sum():>14,.0f}")
    print("  " + "-" * 43)
    print(f"  {'ALL':<14}{len(d):>5}{d.pnl_pct.mean():>8.2f}%{tot:>14,.0f}")
    print(f"\n  win rate {wins}/{len(d)} = {wins/len(d)*100:.0f}%")
    print(f"  NOTE: these are OVERLAPPING single-position outcomes, not a portfolio."
          f"\n  Pool A could not have held all {len(d)} at once — the honest reading is"
          f"\n  the average per-trade edge, not the summed rupees.")
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
