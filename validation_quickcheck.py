"""
validation_quickcheck.py — Quant Sniper v8 | Lightweight Strategy Validator
═══════════════════════════════════════════════════════════════════════════════
Runs in <5 minutes using only cached JSON files + a short yfinance call.
Does NOT run a full backtest — instead reads actual live trade history and
applies lightweight sensitivity checks on recent 180-day price data.

Sections:
  1. Recent Performance Analysis  (last 90 days, from JSON history)
  2. Parameter Sensitivity Check  (Pool A threshold / Pool B tranche levels)
  3. Anomaly Cross-Reference      (open positions vs anomalies.json)
  4. Regime Whipsaw Analysis      (master_regime.json flip instability)
  5. Final Report                 (printed text + saved to validation_report.txt)

Usage:
    python validation_quickcheck.py

Author: Quant Sniper v8 — IITRAM Fintech Lab
"""

import sys
import json
import os
from datetime import datetime, timedelta
from typing import Optional

import numpy as np
import pandas as pd
import yfinance as yf

sys.stdout.reconfigure(encoding="utf-8")

# ─── Paths ────────────────────────────────────────────────────────────────────
BASE = os.path.dirname(os.path.abspath(__file__))
PAPER_TRADES_FILE    = os.path.join(BASE, "paper_trades.json")
DIP_BUYER_FILE       = os.path.join(BASE, "dip_buyer_trades.json")
ANOMALIES_FILE       = os.path.join(BASE, "anomalies.json")
MASTER_REGIME_FILE   = os.path.join(BASE, "master_regime.json")
UNIVERSE_FILE        = os.path.join(BASE, "approved_universe.json")
REPORT_OUT           = os.path.join(BASE, "validation_report.txt")

# ─── Strategy Constants (mirrors pool_b_scanner.py exactly) ──────────────────
POOL_B_CAPITAL   = 5_00_000.0
EMERGENCY_VAULT  =    50_000.0
STANDARD_CAPITAL =  4_50_000.0
COMMISSION       = 0.001
STOP_LOSS_PCT    = 0.28
ML_THRESHOLD     = 0.60        # Pool A production threshold
SMA_PERIOD       = 200

# ─── Sensitivity ranges to probe ─────────────────────────────────────────────
ML_THRESHOLDS    = [0.55, 0.60, 0.65]       # Pool A
TRANCHE_COMBOS   = [                         # Pool B (T1%, T2%, T3%)
    (-0.04, -0.09, -0.14),   # tighter
    (-0.05, -0.10, -0.15),   # current / production
    (-0.06, -0.11, -0.16),   # wider
]

SEP  = "=" * 72
SEP2 = "-" * 72


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def _load_json(path: str) -> Optional[dict | list]:
    """Safe JSON loader — returns None on missing/corrupt file."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _fmt_inr(v: float) -> str:
    """Indian-style currency formatter."""
    try:
        v = float(v)
        if abs(v) >= 1e5:
            return f"₹{v/1e5:.2f}L"
        return f"₹{v:,.2f}"
    except Exception:
        return str(v)


def _sharpe(returns: pd.Series, periods: int = 252) -> float:
    """Annualised Sharpe ratio (0% risk-free for simplicity)."""
    if returns.empty or returns.std() == 0:
        return 0.0
    return float((returns.mean() / returns.std()) * (periods ** 0.5))


def _cutoff_date(days: int) -> str:
    """Return ISO date string N days ago."""
    return (datetime.today() - timedelta(days=days)).strftime("%Y-%m-%d")


def _fetch_price_data(tickers: list, period: str = "200d") -> pd.DataFrame:
    """Download adjusted close prices for a list of tickers.
    Handles yfinance v0.2+ MultiIndex where column order is (Ticker, Field).
    """
    print(f"  ⬇  Downloading price data for {len(tickers)} tickers "
          f"(period={period})…")
    raw = yf.download(tickers, period=period, progress=False,
                      auto_adjust=True, group_by="ticker")
    if raw.empty:
        return pd.DataFrame()

    if isinstance(raw.columns, pd.MultiIndex):
        # yfinance v0.2+ MultiIndex: levels are (Ticker, Field)
        # Check which level contains 'Close'
        level_0_vals = set(raw.columns.get_level_values(0))
        level_1_vals = set(raw.columns.get_level_values(1))

        if "Close" in level_1_vals:
            # Structure: (Ticker, Field) — use level=1 for cross-section
            close = raw.xs("Close", axis=1, level=1)
        elif "Close" in level_0_vals:
            # Structure: (Field, Ticker) — use level=0
            close = raw.xs("Close", axis=1, level=0)
        else:
            # Fallback: try droplevel then grab Close column
            try:
                flat = raw.copy()
                flat.columns = ["_".join(c).strip() for c in flat.columns]
                close_cols = [c for c in flat.columns if "Close" in c]
                if not close_cols:
                    return pd.DataFrame()
                close = flat[close_cols].copy()
                close.columns = [c.replace("_Close", "").replace("Close_", "") for c in close_cols]
            except Exception:
                return pd.DataFrame()
    else:
        # Single ticker — raw has flat columns
        if "Close" not in raw.columns:
            return pd.DataFrame()
        close = raw[["Close"]].copy()
        close.columns = tickers[:1]

    return close.dropna(how="all")



# ─────────────────────────────────────────────────────────────────────────────
# SECTION 1 — RECENT PERFORMANCE ANALYSIS (90-day window)
# ─────────────────────────────────────────────────────────────────────────────
def analyse_pool_a_performance(cutoff_90: str) -> dict:
    """
    Read paper_trades.json trade_history and compute realised metrics
    for trades closed (SELL) within the last 90 days.
    Pool A trades do NOT have the full 'ticker'/'tranche' fields — they
    use the older simpler format, so we tolerate missing fields.
    """
    data = _load_json(PAPER_TRADES_FILE)
    if not data:
        return {"error": "paper_trades.json not found"}

    history    = data.get("trade_history", [])
    cash       = float(data.get("cash", 5_00_000))
    positions  = data.get("positions", {})

    # Filter: SELL trades within last 90 days
    sells = [
        t for t in history
        if t.get("action") == "SELL"
        and t.get("date", "") >= cutoff_90
    ]

    if not sells:
        # Widen to all-time if recent window has no data
        sells_all = [t for t in history if t.get("action") == "SELL"]
        note = "⚠  No sells in last 90 days — showing ALL-TIME metrics"
        sells = sells_all
    else:
        note = f"Covering {len(sells)} closed trade(s) since {cutoff_90}"

    pnls    = [float(t.get("pnl", 0)) for t in sells]
    winners = [p for p in pnls if p > 0]
    losers  = [p for p in pnls if p <= 0]

    # Holding period — only possible if both entry and exit dates present
    holding_days = []
    for t in sells:
        try:
            entry = next(
                b for b in history
                if b.get("action") == "BUY"
                and b.get("symbol") == t.get("symbol")
                and b.get("date", "") <= t.get("date", "")
            )
            delta = (
                datetime.strptime(t["date"], "%Y-%m-%d") -
                datetime.strptime(entry["date"], "%Y-%m-%d")
            ).days
            if delta >= 0:
                holding_days.append(delta)
        except (StopIteration, Exception):
            pass

    # Strategy-wise split (momentum vs bear-ETF)
    etf_sells = [t for t in sells if t.get("strategy") == "BEAR_ETF"
                 or t.get("reason", "").startswith("BEAR")]
    mom_sells  = [t for t in sells if t not in etf_sells]

    return {
        "note":              note,
        "total_closed":      len(sells),
        "total_pnl":         round(sum(pnls), 2),
        "win_rate_pct":      round(len(winners) / len(pnls) * 100, 1) if pnls else 0.0,
        "avg_trade_pnl":     round(sum(pnls) / len(pnls), 2) if pnls else 0.0,
        "best_trade":        round(max(pnls), 2) if pnls else 0.0,
        "worst_trade":       round(min(pnls), 2) if pnls else 0.0,
        "avg_hold_days":     round(sum(holding_days) / len(holding_days), 1) if holding_days else "n/a",
        "active_positions":  len(positions),
        "available_cash":    round(cash, 2),
        "momentum_trades":   len(mom_sells),
        "bear_etf_trades":   len(etf_sells),
    }


def analyse_pool_b_performance(cutoff_90: str) -> dict:
    """
    Read dip_buyer_trades.json and compute Pool B metrics.
    Pool B trades have full 'tranche', 'ticker', 'dist_sma_pct' fields.
    """
    data = _load_json(DIP_BUYER_FILE)
    if not data:
        return {"error": "dip_buyer_trades.json not found"}

    history   = data.get("trade_history", [])
    cash      = float(data.get("cash", POOL_B_CAPITAL))
    vault     = float(data.get("vault_balance", EMERGENCY_VAULT))
    positions = data.get("positions", {})

    # Match BUY-SELL pairs for realised P&L
    sells = [
        t for t in history
        if t.get("action") == "SELL"
    ]
    sells_90 = [t for t in sells if t.get("date", "") >= cutoff_90]
    note = (f"Covering {len(sells_90)} closed trade(s) since {cutoff_90}"
            if sells_90 else
            "⚠  No Pool B sells yet — all positions still open")

    pnls_90 = [float(t.get("pnl", 0)) for t in sells_90]

    # Tranche breakdown from ALL buy history
    buys = [t for t in history if t.get("action") == "BUY"]
    t1_buys = [b for b in buys if b.get("tranche") == 1]
    t2_buys = [b for b in buys if b.get("tranche") == 2]
    t3_buys = [b for b in buys if b.get("tranche") == 3]

    # Open position mark-to-market (entry price based, no live fetch here)
    open_cost = sum(
        pos.get("total_cost", 0) for pos in positions.values()
    )
    open_count = sum(
        1 for pos in positions.values() if pos.get("total_shares", 0) > 0
    )

    # Average dist_sma_pct at which T1/T2/T3 triggered
    def _avg_dist(lst):
        vals = [b.get("dist_sma_pct", None) for b in lst if b.get("dist_sma_pct") is not None]
        return round(sum(vals) / len(vals), 2) if vals else "n/a"

    winners_90 = [p for p in pnls_90 if p > 0]

    return {
        "note":              note,
        "total_closed":      len(sells_90),
        "total_pnl":         round(sum(pnls_90), 2),
        "win_rate_pct":      round(len(winners_90) / len(pnls_90) * 100, 1) if pnls_90 else 0.0,
        "avg_trade_pnl":     round(sum(pnls_90) / len(pnls_90), 2) if pnls_90 else 0.0,
        "open_positions":    open_count,
        "open_cost":         round(open_cost, 2),
        "available_cash":    round(cash, 2),
        "vault_balance":     round(vault, 2),
        "vault_pct":         round(vault / EMERGENCY_VAULT * 100, 1),
        "t1_count":          len(t1_buys),
        "t2_count":          len(t2_buys),
        "t3_count":          len(t3_buys),
        "t1_avg_dist_sma":   _avg_dist(t1_buys),
        "t2_avg_dist_sma":   _avg_dist(t2_buys),
        "t3_avg_dist_sma":   _avg_dist(t3_buys),
    }


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 2 — PARAMETER SENSITIVITY CHECK (lightweight, 180-day data)
# ─────────────────────────────────────────────────────────────────────────────
def _simulate_pool_b_tranches(prices: pd.DataFrame, sma_t1: float,
                               sma_t2: float, sma_t3: float) -> pd.Series:
    """
    Simulate Pool B entry/exit returns for a single parameter combo
    on historical close prices.  Vectorised — no per-bar loop overhead.

    Strategy logic (simplified for sensitivity):
      - BUY when price drops to SMA_Tx threshold (T1/T2/T3 in cascade).
      - EXIT when price recovers above SMA200 for 2 consecutive days.
      - Returns are computed as (exit_price - avg_entry) / avg_entry.
    """
    returns = []

    for ticker in prices.columns:
        col = prices[ticker].dropna()
        if len(col) < SMA_PERIOD + 10:
            continue

        sma = col.rolling(SMA_PERIOD).mean()
        in_position = False
        avg_entry = 0.0
        shares_weight = 0
        above_streak = 0

        for i in range(SMA_PERIOD, len(col)):
            close = col.iloc[i]
            sma_v = sma.iloc[i]
            if sma_v == 0 or np.isnan(sma_v):
                continue

            if not in_position:
                # Entry: check T1 gate
                if close <= sma_v * (1 + sma_t1):
                    avg_entry = close
                    shares_weight = 1
                    in_position = True
                    above_streak = 0
            else:
                # Average-down on T2 / T3 touches (cost-weight)
                if close <= sma_v * (1 + sma_t2) and shares_weight == 1:
                    avg_entry = (avg_entry + close) / 2
                    shares_weight = 2
                elif close <= sma_v * (1 + sma_t3) and shares_weight == 2:
                    avg_entry = (avg_entry * 2 + close) / 3
                    shares_weight = 3

                # Stop-loss exit
                if close < avg_entry * (1 - STOP_LOSS_PCT):
                    returns.append((close - avg_entry) / avg_entry)
                    in_position = False
                    shares_weight = 0
                    continue

                # 2-day above SMA exit
                if close > sma_v:
                    above_streak += 1
                else:
                    above_streak = 0
                if above_streak >= 2:
                    returns.append((close - avg_entry) / avg_entry)
                    in_position = False
                    shares_weight = 0
                    above_streak = 0

    return pd.Series(returns) if returns else pd.Series(dtype=float)


def _simulate_pool_a_threshold(prices: pd.DataFrame,
                                threshold: float) -> pd.Series:
    """
    Proxy for Pool A ML threshold sensitivity test.
    We can't rerun the ML model, so we proxy confidence with relative
    momentum: trades are 'approved' when the 5-day return of a stock
    exceeds the top-N percentile (mapped from the ML threshold).

    threshold 0.55 → looser (bottom 45% filtered out)
    threshold 0.60 → current production
    threshold 0.65 → stricter (bottom 35% filtered out)

    Returns series of trade returns for the simulated period.
    """
    returns = []
    # Map ML threshold [0.55..0.65] → top-% retained [45..35]
    top_pct = 1.0 - threshold  # 0.45, 0.40, 0.35

    for ticker in prices.columns:
        col = prices[ticker].dropna()
        if len(col) < 30:
            continue

        ret5 = col.pct_change(5)
        cutoff = ret5.quantile(top_pct)  # only trade top-tier momentum

        in_position = False
        entry = 0.0

        for i in range(10, len(col) - 5):
            if not in_position and ret5.iloc[i] >= cutoff:
                entry = col.iloc[i]
                in_position = True
            elif in_position:
                # Fixed 10-day holding period for the proxy
                exit_price = col.iloc[min(i + 10, len(col) - 1)]
                returns.append((exit_price - entry) / entry)
                in_position = False

    return pd.Series(returns) if returns else pd.Series(dtype=float)


def run_sensitivity_checks(universe: list) -> dict:
    """
    Download 180-day data for up to 20 tickers and probe parameter combos.
    Returns result dict with Sharpe ratios per parameter set.
    """
    # Limit to top-20 tickers by index order (approved_universe already ranked)
    tickers = [t for t in universe if t.endswith(".NS")][:20]
    if not tickers:
        return {"error": "No .NS tickers found in approved_universe.json"}

    prices = _fetch_price_data(tickers, period="200d")
    if prices.empty:
        return {"error": "Price download failed"}

    results = {
        "pool_a": {},
        "pool_b": {},
        "data_range": f"{prices.index[0].date()} → {prices.index[-1].date()}",
        "tickers_used": len(prices.columns),
    }

    # ── Pool A: ML threshold sensitivity ─────────────────────────────────────
    print("  🔬 Pool A: probing ML threshold sensitivity…")
    for thr in ML_THRESHOLDS:
        rets = _simulate_pool_a_threshold(prices, thr)
        sh   = _sharpe(rets)
        results["pool_a"][f"threshold_{thr}"] = {
            "sharpe":      round(sh, 3),
            "trade_count": len(rets),
            "avg_ret_pct": round(float(rets.mean()) * 100, 2) if not rets.empty else 0.0,
            "win_rate_pct": round((rets > 0).mean() * 100, 1) if not rets.empty else 0.0,
        }
        prod = "← PRODUCTION" if thr == ML_THRESHOLD else ""
        print(f"    threshold={thr}: Sharpe={sh:.3f}  "
              f"trades={len(rets)}  {prod}")

    # ── Pool B: tranche distance sensitivity ─────────────────────────────────
    print("  🔬 Pool B: probing tranche distance sensitivity…")
    for (t1, t2, t3) in TRANCHE_COMBOS:
        rets = _simulate_pool_b_tranches(prices, t1, t2, t3)
        sh   = _sharpe(rets)
        key  = f"T1={t1*100:.0f}%_T2={t2*100:.0f}%_T3={t3*100:.0f}%"
        prod = "← PRODUCTION" if (t1, t2, t3) == (-0.05, -0.10, -0.15) else ""
        results["pool_b"][key] = {
            "sharpe":      round(sh, 3),
            "trade_count": len(rets),
            "avg_ret_pct": round(float(rets.mean()) * 100, 2) if not rets.empty else 0.0,
            "win_rate_pct": round((rets > 0).mean() * 100, 1) if not rets.empty else 0.0,
        }
        print(f"    {key}: Sharpe={sh:.3f}  trades={len(rets)}  {prod}")

    return results


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 3 — ANOMALY CROSS-REFERENCE
# ─────────────────────────────────────────────────────────────────────────────
def cross_reference_anomalies() -> dict:
    """
    Compare open Pool B positions against anomalies.json.
    Flags any position where the stock triggered a HIGH or CRITICAL
    anomaly AFTER the entry date (which means our ML filter missed it
    post-entry — expected, but worth monitoring).
    """
    anomalies = _load_json(ANOMALIES_FILE) or []
    dip_data  = _load_json(DIP_BUYER_FILE) or {}
    positions = dip_data.get("positions", {})

    # Build quick-lookup: symbol → list of anomaly dicts
    anom_map = {}
    for a in anomalies:
        sym = a.get("stock", "").upper()
        anom_map.setdefault(sym, []).append(a)

    flags = []
    clean = []

    for ticker, pos in positions.items():
        if pos.get("total_shares", 0) <= 0:
            continue

        sym        = pos.get("name", ticker.replace(".NS", "")).upper()
        entry_date = pos.get("entry_date", "1900-01-01")

        # Check this symbol's anomalies
        for a in anom_map.get(sym, []):
            anom_date = a.get("date", "1900-01-01")
            severity  = a.get("severity", "").upper()

            # Flag only if anomaly appeared AFTER entry (post-entry risk)
            if anom_date >= entry_date and severity in ("HIGH", "CRITICAL"):
                flags.append({
                    "ticker":     ticker,
                    "symbol":     sym,
                    "entry_date": entry_date,
                    "anom_date":  anom_date,
                    "severity":   severity,
                    "reasons":    a.get("reasons", ""),
                    "z_score":    a.get("z_score", "n/a"),
                })

        if sym not in {f["symbol"] for f in flags}:
            clean.append(sym)

    return {
        "total_open_positions": len(positions),
        "flagged_count":        len(flags),
        "clean_count":          len(clean),
        "flags":                flags,
        "anomaly_file_total":   len(anomalies),
    }


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 4 — REGIME WHIPSAW ANALYSIS
# ─────────────────────────────────────────────────────────────────────────────
def analyse_regime_whipsaw(days: int = 180) -> dict:
    """
    Read master_regime.json.  Since the file stores only the CURRENT
    regime state (no history log), we also read dip_buyer_trades.json
    scan metadata and paper_trades for rebalance dates to reconstruct
    an approximate regime-change timeline.

    Whipsaw definition: a regime flip that reverses within 5 trading days.
    """
    regime_data = _load_json(MASTER_REGIME_FILE) or {}
    paper_data  = _load_json(PAPER_TRADES_FILE)  or {}
    dip_data    = _load_json(DIP_BUYER_FILE)     or {}

    # The master_regime.json is a single-record file (current state only).
    # We reconstruct flip events from trade_history timestamps where
    # strategy changes hint at a regime transition.
    history = paper_data.get("trade_history", [])

    cutoff = _cutoff_date(days)
    history = [t for t in history if t.get("date", "") >= cutoff]

    # Detect strategy-switch dates as regime-flip proxies
    flip_dates = []
    prev_strategy = None
    for t in sorted(history, key=lambda x: x.get("date", "")):
        strat = t.get("strategy", t.get("reason", ""))
        # Regime flip signals
        is_bear_signal = "BEAR" in str(strat).upper()
        is_bull_signal = not is_bear_signal and t.get("action") == "BUY"

        current = "BEAR" if is_bear_signal else "BULL"
        if prev_strategy is not None and current != prev_strategy:
            flip_dates.append(t.get("date", ""))
        prev_strategy = current

    # Count whipsaws: flips followed by another flip within 5 trading days
    whipsaws = 0
    for i in range(len(flip_dates) - 1):
        try:
            d1 = datetime.strptime(flip_dates[i],     "%Y-%m-%d")
            d2 = datetime.strptime(flip_dates[i + 1], "%Y-%m-%d")
            gap_days = (d2 - d1).days
            if gap_days <= 7:   # ≈5 trading days ≈ 7 calendar days
                whipsaws += 1
        except Exception:
            pass

    total_flips   = len(flip_dates)
    whipsaw_rate  = round(whipsaws / total_flips * 100, 1) if total_flips > 0 else 0.0
    confirmation_count = regime_data.get("confirmation_count", "n/a")

    return {
        "current_regime":      regime_data.get("regime", "UNKNOWN"),
        "nifty_close":         regime_data.get("nifty", 0),
        "sma200":              regime_data.get("sma200", 0),
        "gap_pct":             regime_data.get("gap_pct", 0),
        "confirmation_count":  confirmation_count,
        "regime_changed":      regime_data.get("regime_changed", False),
        "pending_regime":      regime_data.get("pending_regime"),
        "warning":             regime_data.get("warning"),
        "last_updated":        regime_data.get("timestamp", "n/a"),
        "flip_count":          total_flips,
        "whipsaw_count":       whipsaws,
        "whipsaw_rate_pct":    whipsaw_rate,
        "analysis_days":       days,
        "flip_dates":          flip_dates,
    }


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 5 — PARAMETER RECOMMENDATION ENGINE
# ─────────────────────────────────────────────────────────────────────────────
def generate_recommendations(pool_a: dict, pool_b: dict,
                              sensitivity: dict, regime: dict) -> list:
    """
    Rule-based recommendation engine.  Compares live metrics against
    design targets and outputs actionable suggestions.
    """
    recs = []

    # ── Pool A recommendations ────────────────────────────────────────────────
    if "error" not in pool_a:
        wr = pool_a.get("win_rate_pct", 0)
        if wr < 50 and pool_a["total_closed"] >= 5:
            recs.append(f"⚠  Pool A win rate {wr}% is below 50%. "
                        "Consider raising ML threshold to 0.65 to filter weak signals.")
        elif wr >= 60:
            recs.append(f"✅ Pool A win rate {wr}% is strong. "
                        "Current threshold 0.60 is performing well.")

        avg = pool_a.get("avg_trade_pnl", 0)
        if avg < -500:
            recs.append(f"⚠  Pool A avg trade P&L {_fmt_inr(avg)} is negative. "
                        "Recheck SMA filter and position sizing (PercentSizer 95%).")

    # ── Pool B recommendations ────────────────────────────────────────────────
    if "error" not in pool_b:
        vault_pct = pool_b.get("vault_pct", 100)
        if vault_pct < 50:
            recs.append(f"🔴 Emergency Vault is {vault_pct:.0f}% remaining. "
                        "T3 deployments are consuming crash reserves — monitor closely.")
        elif vault_pct == 100:
            recs.append("✅ Emergency Vault is fully intact (no T3 rescues deployed).")

        open_pos = pool_b.get("open_positions", 0)
        if open_pos == 8:
            recs.append("⚠  Pool B is at max capacity (8/8 slots). "
                        "No new T1 entries possible until exits occur.")

    # ── Sensitivity recommendations ───────────────────────────────────────────
    if "error" not in sensitivity:
        pa = sensitivity.get("pool_a", {})
        sharpes = {k: v["sharpe"] for k, v in pa.items()}
        best_a = max(sharpes, key=sharpes.get) if sharpes else None
        if best_a and best_a != f"threshold_{ML_THRESHOLD}":
            best_val = best_a.split("_")[-1]
            recs.append(f"💡 Sensitivity: ML threshold {best_val} shows higher Sharpe "
                        f"({sharpes[best_a]:.3f}) than current {ML_THRESHOLD}. "
                        "Run a 3-year walk-forward before changing production.")

        pb = sensitivity.get("pool_b", {})
        if pb:
            best_b = max(pb, key=lambda k: pb[k]["sharpe"])
            prod_key = "T1=-5%_T2=-10%_T3=-15%"
            if best_b != prod_key:
                recs.append(f"💡 Sensitivity: Pool B '{best_b}' shows higher Sharpe "
                            f"({pb[best_b]['sharpe']:.3f}) than production levels. "
                            "Validate over 3 years before updating SMA_T1/T2/T3 constants.")

    # ── Regime whipsaw recommendations ────────────────────────────────────────
    wsr = regime.get("whipsaw_rate_pct", 0)
    if wsr > 10:
        recs.append(f"⚠  Whipsaw rate {wsr}% exceeds 10% target. "
                    "The 2-day confirmation logic may need to be extended to 3 days "
                    "to reduce false regime flips.")
    elif regime.get("flip_count", 0) == 0:
        recs.append("ℹ  Not enough regime-flip data in trade history to compute whipsaw rate. "
                    "Implement regime_history.json for longitudinal tracking.")

    if not recs:
        recs.append("✅ All parameters within acceptable ranges. No immediate action needed.")

    return recs


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 6 — REPORT RENDERER
# ─────────────────────────────────────────────────────────────────────────────
def render_report(pool_a: dict, pool_b: dict, sensitivity: dict,
                  anomaly: dict, regime: dict, recs: list) -> str:
    """Build the final text report and return as a string."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        SEP,
        "  QUANT SNIPER v8 — STRATEGY VALIDATION QUICK-CHECK",
        f"  Generated: {now} IST",
        SEP,
        "",

        # ── POOL A ────────────────────────────────────────────────────────────
        "┌─ POOL A: MOMENTUM / BEAR-ETF ROTATION ─────────────────────────────┐",
        "",
    ]

    if "error" in pool_a:
        lines.append(f"  ERROR: {pool_a['error']}")
    else:
        lines += [
            f"  Note          : {pool_a['note']}",
            f"  Closed Trades : {pool_a['total_closed']}  "
            f"(Momentum: {pool_a['momentum_trades']}  |  Bear-ETF: {pool_a['bear_etf_trades']})",
            f"  Win Rate      : {pool_a['win_rate_pct']}%",
            f"  Total P&L     : {_fmt_inr(pool_a['total_pnl'])}",
            f"  Avg Trade P&L : {_fmt_inr(pool_a['avg_trade_pnl'])}",
            f"  Best Trade    : {_fmt_inr(pool_a['best_trade'])}",
            f"  Worst Trade   : {_fmt_inr(pool_a['worst_trade'])}",
            f"  Avg Hold      : {pool_a['avg_hold_days']} days",
            f"  Active Pos    : {pool_a['active_positions']}",
            f"  Available Cash: {_fmt_inr(pool_a['available_cash'])}",
        ]

    lines += ["", "└─────────────────────────────────────────────────────────────────────┘", ""]

    # ── POOL B ────────────────────────────────────────────────────────────────
    lines += [
        "┌─ POOL B: MEAN REVERSION / DIP BUYER ───────────────────────────────┐",
        "",
    ]

    if "error" in pool_b:
        lines.append(f"  ERROR: {pool_b['error']}")
    else:
        vault_pct = pool_b.get("vault_pct", 100)
        vault_icon = "🟢" if vault_pct > 80 else ("🟡" if vault_pct > 40 else "🔴")
        lines += [
            f"  Note          : {pool_b['note']}",
            f"  Closed Trades : {pool_b['total_closed']}",
            f"  Win Rate      : {pool_b['win_rate_pct']}%",
            f"  Total P&L     : {_fmt_inr(pool_b['total_pnl'])}",
            f"  Avg Trade P&L : {_fmt_inr(pool_b['avg_trade_pnl'])}",
            f"  Open Positions: {pool_b['open_positions']} / 8  "
            f"(deployed {_fmt_inr(pool_b['open_cost'])})",
            f"  Available Cash: {_fmt_inr(pool_b['available_cash'])}",
            f"  Emergency Vault: {vault_icon} {_fmt_inr(pool_b['vault_balance'])} "
            f"({vault_pct}% intact)",
            "",
            "  Tranche Breakdown (all buys ever):",
            f"    T1 ({pool_b['t1_avg_dist_sma']}% avg dist): {pool_b['t1_count']} entries",
            f"    T2 ({pool_b['t2_avg_dist_sma']}% avg dist): {pool_b['t2_count']} entries",
            f"    T3 ({pool_b['t3_avg_dist_sma']}% avg dist): {pool_b['t3_count']} entries",
        ]

    lines += ["", "└─────────────────────────────────────────────────────────────────────┘", ""]

    # ── SENSITIVITY ───────────────────────────────────────────────────────────
    lines += [
        "┌─ PARAMETER SENSITIVITY (180-day proxy simulation) ─────────────────┐",
        "",
        f"  Data: {sensitivity.get('data_range', 'n/a')} | "
        f"Tickers used: {sensitivity.get('tickers_used', 0)}",
        "",
        "  Pool A — ML Threshold Sensitivity:",
    ]

    for key, v in sensitivity.get("pool_a", {}).items():
        prod = " ← PRODUCTION" if key == f"threshold_{ML_THRESHOLD}" else ""
        lines.append(
            f"    {key:20s}: Sharpe={v['sharpe']:+.3f}  "
            f"WinRate={v['win_rate_pct']:.1f}%  avgRet={v['avg_ret_pct']:+.2f}%{prod}"
        )

    lines += ["", "  Pool B — Tranche Distance Sensitivity:"]
    for key, v in sensitivity.get("pool_b", {}).items():
        prod = " ← PRODUCTION" if "T1=-5%" in key else ""
        lines.append(
            f"    {key:30s}: Sharpe={v['sharpe']:+.3f}  "
            f"WinRate={v['win_rate_pct']:.1f}%  avgRet={v['avg_ret_pct']:+.2f}%{prod}"
        )

    lines += ["", "└─────────────────────────────────────────────────────────────────────┘", ""]

    # ── ANOMALY CROSS-REFERENCE ───────────────────────────────────────────────
    lines += [
        "┌─ ANOMALY CROSS-REFERENCE ───────────────────────────────────────────┐",
        "",
        f"  Open Positions: {anomaly.get('total_open_positions', 0)}  |  "
        f"Anomaly DB size: {anomaly.get('anomaly_file_total', 0)} entries",
    ]

    flagged = anomaly.get("flags", [])
    if flagged:
        lines.append(f"\n  ⚠  {len(flagged)} FLAGGED POSITION(S):")
        for f in flagged:
            lines.append(
                f"    [{f['severity']}] {f['symbol']} — entered {f['entry_date']}  "
                f"anomaly={f['anom_date']}  z={f['z_score']}  {f['reasons']}"
            )
    else:
        lines.append("  ✅ No open positions overlap with HIGH/CRITICAL anomalies.")

    lines += ["", "└─────────────────────────────────────────────────────────────────────┘", ""]

    # ── REGIME WHIPSAW ────────────────────────────────────────────────────────
    wsr = regime.get("whipsaw_rate_pct", 0)
    wsr_icon = "✅" if wsr <= 10 else "⚠ "
    lines += [
        "┌─ REGIME TRANSITION ANALYSIS ───────────────────────────────────────┐",
        "",
        f"  Current Regime: {regime.get('current_regime', 'UNKNOWN')}  |  "
        f"NIFTY: {regime.get('nifty_close', 0):,.0f}  "
        f"SMA200: {regime.get('sma200', 0):,.0f}  "
        f"Gap: {regime.get('gap_pct', 0):+.2f}%",
        f"  Confirmation  : {regime.get('confirmation_count', 'n/a')} days  |  "
        f"Last updated: {regime.get('last_updated', 'n/a')[:19]}",
        f"  Pending Regime: {regime.get('pending_regime') or 'None'}  |  "
        f"Warning: {regime.get('warning') or 'None'}",
        "",
        f"  Flip Analysis ({regime.get('analysis_days', 180)}-day window):",
        f"    Total Flips   : {regime.get('flip_count', 0)}",
        f"    Whipsaws      : {regime.get('whipsaw_count', 0)}",
        f"    Whipsaw Rate  : {wsr_icon} {wsr}%  (target <10%)",
    ]

    if regime.get("flip_dates"):
        lines.append(f"    Flip Dates    : {', '.join(regime['flip_dates'])}")

    lines += ["", "└─────────────────────────────────────────────────────────────────────┘", ""]

    # ── RECOMMENDATIONS ───────────────────────────────────────────────────────
    lines += [
        "┌─ PARAMETER RECOMMENDATIONS ─────────────────────────────────────────┐",
        "",
    ]
    for r in recs:
        lines.append(f"  {r}")

    lines += [
        "",
        "└─────────────────────────────────────────────────────────────────────┘",
        "",
        SEP,
        "  END OF REPORT",
        SEP,
    ]

    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────────────────
# MAIN ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
def main():
    t_start = datetime.now()

    print(SEP)
    print("  QUANT SNIPER v8 — STRATEGY VALIDATION QUICK-CHECK")
    print(SEP)
    print(f"  Started: {t_start.strftime('%Y-%m-%d %H:%M:%S')} IST\n")

    cutoff_90  = _cutoff_date(90)
    cutoff_180 = _cutoff_date(180)

    # 1. Recent performance
    print("📊 [1/4] Analysing recent performance (last 90 days)…")
    pool_a = analyse_pool_a_performance(cutoff_90)
    pool_b = analyse_pool_b_performance(cutoff_90)

    # 2. Load universe for sensitivity check
    print("\n🔬 [2/4] Running parameter sensitivity checks (180-day proxy)…")
    universe = _load_json(UNIVERSE_FILE) or []
    if isinstance(universe, dict):
        universe = universe.get("tickers", [])
    sensitivity = run_sensitivity_checks(universe)

    # 3. Anomaly cross-reference
    print("\n🚨 [3/4] Cross-referencing open positions with anomaly detector…")
    anomaly = cross_reference_anomalies()
    print(f"  Flagged: {anomaly['flagged_count']} / {anomaly['total_open_positions']} open positions")

    # 4. Regime whipsaw
    print("\n🌊 [4/4] Analysing regime transition stability…")
    regime = analyse_regime_whipsaw(180)

    # 5. Recommendations
    recs = generate_recommendations(pool_a, pool_b, sensitivity, regime)

    # 6. Render and save report
    report = render_report(pool_a, pool_b, sensitivity, anomaly, regime, recs)

    print("\n" + report)

    with open(REPORT_OUT, "w", encoding="utf-8") as f:
        f.write(report)

    elapsed = (datetime.now() - t_start).total_seconds()
    print(f"\n✅ Report saved → {REPORT_OUT}")
    print(f"⏱  Total runtime: {elapsed:.1f}s")


if __name__ == "__main__":
    main()
