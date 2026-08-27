"""
Backfill a decision journal from what the system already recorded.

WHY
---
The requirement (handwritten, 2026-08-12) is a journal covering: why it bought
or sold, when, what the mistake was when a stop was hit, and eventually learning
from those mistakes. Nothing like it exists, and it blocks the Pool A cockpit,
dashboard v5 and any self-learning layer — opinions and rationales cannot be
back-filled the way a backtest can be re-run.

THE ARCHIVE NOBODY NOTICED
--------------------------
`archive/pool_a_daily_trade_sheet.json` is overwritten every day, so only one
snapshot exists on disk. But CI commits state back to the repo, so **git history
is the archive**:

    archive/pool_a_daily_trade_sheet.json    42 commits  2026-05-05..2026-06-04
    dip_buyer_trades.json                   164 commits  2026-04-09..2026-08-13
    master_regime.json                       97 commits

That yields ~42 days of scanner candidates that were emitted and never acted on
— the most valuable rows here, because Pool A has been frozen since 2026-04-23
with `trade_allowed=False`. Every one is a decision NOT taken, and scoring them
measures what the freeze actually cost.

Entries are evidence, not narrative: each carries the commit it came from.

Output: reports/decision_journal/decision_journal.jsonl
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "reports", "decision_journal")
OUT = os.path.join(OUT_DIR, "decision_journal.jsonl")


def git_versions(path: str) -> list[tuple[str, str, str]]:
    """(commit, iso_date, blob_text) for every commit touching path, oldest first."""
    try:
        log = subprocess.run(["git", "log", "--reverse", "--format=%H|%ad", "--date=short",
                              "--", path], cwd=ROOT, capture_output=True, text=True, timeout=120)
    except Exception:
        return []
    out = []
    for line in log.stdout.splitlines():
        if "|" not in line:
            continue
        sha, dt = line.split("|", 1)
        try:
            blob = subprocess.run(["git", "show", f"{sha}:{path}"], cwd=ROOT,
                                  capture_output=True, text=True, timeout=60)
            if blob.returncode == 0 and blob.stdout.strip():
                out.append((sha[:8], dt.strip(), blob.stdout))
        except Exception:
            continue
    return out


def entry(**kw) -> dict:
    # `meta` carries the machine-readable version of `why` — prose is for reading,
    # meta is what the counterfactual scorer needs (entry price, SL, TP, horizon).
    base = {"ts": None, "actor": None, "action": None, "symbol": None, "why": "",
            "evidence": "", "outcome": None, "post_mortem": "", "meta": {}}
    base.update(kw)
    return base


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    rows: list[dict] = []

    # ── Pool B: every tranche buy/sell, with the reason it fired ────────────
    dip = json.load(open(os.path.join(ROOT, "dip_buyer_trades.json"), encoding="utf-8"))
    for t in dip.get("trade_history", []):
        act = t.get("action")
        why = (f"tranche T{t.get('tranche')} · {t.get('dist_sma_pct')}% below SMA200 "
               f"· RSI {t.get('rsi')}") if act == "BUY" else t.get("exit_reason", "")
        rows.append(entry(ts=t.get("date"), actor="pool_b", action=act,
                          symbol=t.get("symbol"), why=why,
                          evidence="dip_buyer_trades.json:trade_history",
                          outcome=t.get("pnl")))

    # ── Pool B closed lots: outcome + post-mortem on the exit rule ──────────
    hist = json.load(open(os.path.join(ROOT, "pool_b_history.json"), encoding="utf-8"))
    for t in hist.get("trades", []):
        if not t.get("exit_date"):
            continue
        pnl_pct = t.get("pnl_pct")
        pm = ""
        if pnl_pct is not None and pnl_pct < 0:
            pm = (f"loss {pnl_pct}% closed by {t.get('exit_reason')} after "
                  f"{t.get('holding_days')}d — entry at {t.get('entry_price')} "
                  f"was above the eventual exit {t.get('exit_price')}")
        rows.append(entry(ts=t.get("exit_date"), actor="pool_b", action="EXIT",
                          symbol=t.get("symbol"),
                          why=t.get("exit_reason", ""),
                          evidence=f"pool_b_history.json:{t.get('trade_id')}",
                          outcome=t.get("pnl"), post_mortem=pm))

    # ── Pool A: the recorded trades ────────────────────────────────────────
    pa = json.load(open(os.path.join(ROOT, "paper_trades.json"), encoding="utf-8"))
    for t in pa.get("trade_history", []):
        rows.append(entry(ts=t.get("date"), actor="pool_a", action=t.get("action"),
                          symbol=t.get("symbol"),
                          why=t.get("reason", "rebalance"),
                          evidence="paper_trades.json:trade_history",
                          outcome=t.get("pnl")))

    # ── the important part: candidates emitted and never acted on ──────────
    print("walking git history for archived scanner sheets...")
    versions = git_versions("archive/pool_a_daily_trade_sheet.json")
    print(f"  {len(versions)} archived sheet versions recovered from git")
    seen = set()
    n_skipped = 0
    for sha, dt, text in versions:
        try:
            sheet = json.loads(text)
        except Exception:
            continue
        asof = sheet.get("as_of_date") or dt
        allowed = sheet.get("trade_allowed")
        for b in (sheet.get("buy_orders_for_tomorrow") or []):
            sym = b.get("ticker") or b.get("symbol")
            key = (asof, sym)
            if not sym or key in seen:
                continue
            seen.add(key)
            n_skipped += 1
            rows.append(entry(
                ts=asof, actor="scanner", action="SKIPPED", symbol=sym,
                why=(f"XGBoost p={b.get('probability')} · would size {b.get('shares')}@"
                     f"{b.get('current_price')} (Rs{b.get('position_value')}) · "
                     f"SL {b.get('stop_loss_price')} TP {b.get('take_profit_price')}"),
                evidence=f"git:{sha}:archive/pool_a_daily_trade_sheet.json",
                post_mortem=("not taken — trade_allowed=false, Pool A frozen"
                             if not allowed else ""),
                meta={"probability": b.get("probability"),
                      "entry_ref": b.get("current_price") or b.get("entry_reference_price"),
                      "shares": b.get("shares"),
                      "position_value": b.get("position_value"),
                      "stop_loss": b.get("stop_loss_price"),
                      "take_profit": b.get("take_profit_price"),
                      "hold_days": b.get("holding_period_days"),
                      "atr14": b.get("atr_14")}))

    # ── regime posture changes ─────────────────────────────────────────────
    prev = None
    for sha, dt, text in git_versions("master_regime.json"):
        try:
            r = json.loads(text)
        except Exception:
            continue
        cur = r.get("regime")
        if cur and cur != prev:
            rows.append(entry(ts=r.get("timestamp", dt)[:10], actor="regime",
                              action="REGIME_CHANGE", symbol="NIFTY",
                              why=f"{prev or 'init'} -> {cur} · "
                                  f"gap {r.get('gap_pct')}% vs SMA200",
                              evidence=f"git:{sha}:master_regime.json"))
            prev = cur

    rows = [r for r in rows if r["ts"]]
    rows.sort(key=lambda r: str(r["ts"]))
    with open(OUT, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")

    d = pd.DataFrame(rows)
    print(f"\n{len(rows)} journal entries -> {OUT}")
    print(f"  span {d.ts.min()} .. {d.ts.max()}\n")
    print(f"  {'ACTOR':<10}{'ACTION':<16}{'N':>5}")
    print("  " + "-" * 32)
    for (a, ac), g in d.groupby(["actor", "action"]):
        print(f"  {a:<10}{str(ac):<16}{len(g):>5}")
    pm = d[d.post_mortem.astype(str).str.len() > 0]
    print(f"\n  entries carrying a post-mortem: {len(pm)}")
    print(f"  candidates emitted and never acted on: {n_skipped}")


if __name__ == "__main__":
    main()
