"""
Pool B Exit Experiment – Robustness additions (research-only module).

Adds:
  - Configurable fill model (close / next_open)
  - Transaction cost + slippage (bps)
  - Year-breakdown summary
  - Recovered-trade-only summary
  - Portfolio-sim-lite (max 8 concurrent slots, fixed notional)

This module is intentionally side-effect free. It never touches production
JSON state, dummy broker logs, or the Pool B scanner.
"""

from __future__ import annotations

import math
from collections import deque
from typing import Any

import pandas as pd

# ── Constants (mirrors pool_b_exit_experiment.py) ────────────────────────────
COMMISSION = 0.001
STOP_LOSS_PCT = 0.28
SMA_PERIOD = 200
EXIT_DAYS_ABOVE = 2
SMA_T1 = 0.95
SMA_T2 = 0.90
SMA_T3 = 0.85
RSI_T2 = 40
RSI_T3 = 35
ATR_PERIOD = 14
ATR_MULTIPLIER = 3.0
T1_NOTIONAL = 28_125.0
T2_NOTIONAL = 28_125.0
T3_NOTIONAL = 25_000.0
PORTFOLIO_LITE_SLOT_NOTIONAL = 56_250.0   # one slot ≈ two tranches
PORTFOLIO_LITE_MAX_SLOTS = 8
PORTFOLIO_LITE_INITIAL_EQUITY = 4_50_000.0  # ₹4.5 L standard capital


# ─────────────────────────────────────────────────────────────────────────────
#  Fill model
# ─────────────────────────────────────────────────────────────────────────────

def get_fill_price(
    df: pd.DataFrame,
    signal_idx: int,
    fill_model: str,
    is_exit: bool = False,
    cost_bps: float = 0.0,
    slippage_bps: float = 0.0,
) -> tuple[float, bool]:
    """
    Return (fill_price, used_fallback).

    fill_model='close'     → signal-day close (no lookahead for execution)
    fill_model='next_open' → next session open; falls back to signal close
                             if next row doesn't exist.

    slippage_bps is applied directionally:
      buys  → price worsens upward  (+slippage)
      exits → price worsens downward (-slippage)

    cost_bps is NOT applied here; it is applied on the full notional
    separately in _net_proceeds / _gross_cost helpers.
    """
    slip_factor = slippage_bps / 10_000.0
    fallback = False

    if fill_model == "next_open" and signal_idx + 1 < len(df):
        price = float(df["Open"].iloc[signal_idx + 1])
    else:
        price = float(df["Close"].iloc[signal_idx])
        if fill_model == "next_open":
            fallback = True  # next row didn't exist

    if is_exit:
        price = price * (1.0 - slip_factor)
    else:
        price = price * (1.0 + slip_factor)

    return price, fallback


def net_proceeds(shares: int, price: float, cost_bps: float) -> float:
    """Proceeds after cost (sell side)."""
    total_cost_rate = COMMISSION + cost_bps / 10_000.0
    return shares * price * (1.0 - total_cost_rate)


def gross_cost(shares: int, price: float, cost_bps: float) -> float:
    """Cost inclusive of commission + bps cost (buy side)."""
    total_cost_rate = COMMISSION + cost_bps / 10_000.0
    return shares * price * (1.0 + total_cost_rate)


def shares_for_notional(notional: float, price: float) -> int:
    if price <= 0:
        return 0
    return int(notional / price)


# ─────────────────────────────────────────────────────────────────────────────
#  Year breakdown
# ─────────────────────────────────────────────────────────────────────────────

def summarize_by_year(trades: pd.DataFrame) -> pd.DataFrame:
    """
    Returns one row per (year, variant) showing trade count, win rate,
    avg return, profit factor, and symbol/ticker count.
    """
    if trades.empty:
        return pd.DataFrame()

    df = trades.copy()
    df["exit_date"] = pd.to_datetime(df["exit_date"], errors="coerce")
    df["year"] = df["exit_date"].dt.year

    rows = []
    for (year, variant), grp in df.groupby(["year", "variant"], sort=True):
        pnl = grp["pnl"].astype(float)
        wins = pnl[pnl > 0]
        losses = pnl[pnl < 0]
        total_cost = grp["total_cost"].astype(float).sum()
        pf = (
            math.inf if (abs(losses.sum()) == 0 and wins.sum() > 0)
            else (wins.sum() / abs(losses.sum()) if abs(losses.sum()) > 0 else 0.0)
        )
        rows.append({
            "year": int(year),
            "variant": variant,
            "trades": len(grp),
            "symbols": grp["ticker"].nunique(),
            "win_rate_pct": round((pnl > 0).mean() * 100, 2) if len(grp) else 0.0,
            "avg_return_pct": round(grp["return_pct"].astype(float).mean() * 100, 2),
            "total_return_approx_pct": round(pnl.sum() / total_cost * 100, 2) if total_cost else 0.0,
            "profit_factor": "inf" if math.isinf(pf) else round(pf, 2),
            "avg_holding_days": round(grp["holding_days"].astype(float).mean(), 1),
        })
    return pd.DataFrame(rows)


# ─────────────────────────────────────────────────────────────────────────────
#  Recovered-trade-only summary
# ─────────────────────────────────────────────────────────────────────────────

def summarize_recovered_only(trades: pd.DataFrame) -> pd.DataFrame:
    """
    Filter to trades where recovered_above_sma is True, then compute
    metrics that are only meaningful post-recovery.
    """
    if trades.empty:
        return pd.DataFrame()

    df = trades.copy()
    # Handle both bool and string representations
    recovered_mask = df["recovered_above_sma"].astype(str).str.lower().isin(["true", "1", "yes"])
    recovered = df[recovered_mask]
    if recovered.empty:
        return pd.DataFrame()

    rows = []
    for variant, grp in recovered.groupby("variant", sort=False):
        pnl = grp["pnl"].astype(float)
        wins = pnl[pnl > 0]
        losses = pnl[pnl < 0]
        total_cost = grp["total_cost"].astype(float).sum()
        pf = (
            math.inf if (abs(losses.sum()) == 0 and wins.sum() > 0)
            else (wins.sum() / abs(losses.sum()) if abs(losses.sum()) > 0 else 0.0)
        )
        giveback_col = "giveback_after_recovery" if "giveback_after_recovery" in grp.columns else "giveback_after_recovery_pct"
        giveback_series = pd.to_numeric(grp.get(giveback_col, pd.Series(dtype=float)), errors="coerce").dropna()

        # Days after recovery (exit_date - recovered_date)
        days_after = pd.Series(dtype=float)
        if "recovered_date" in grp.columns and "exit_date" in grp.columns:
            rd = pd.to_datetime(grp["recovered_date"], errors="coerce")
            ed = pd.to_datetime(grp["exit_date"], errors="coerce")
            days_after = (ed - rd).dt.days.dropna()

        exit_reasons = grp["exit_reason"].value_counts().to_dict()

        rows.append({
            "variant": variant,
            "recovered_trades": len(grp),
            "win_rate_pct": round((pnl > 0).mean() * 100, 2),
            "avg_return_pct": round(pnl.mean() / grp["total_cost"].astype(float).mean() * 100, 2) if total_cost else 0.0,
            "median_return_pct": round(grp["return_pct"].astype(float).median() * 100, 2),
            "profit_factor": "inf" if math.isinf(pf) else round(pf, 2),
            "avg_holding_days_after_recovery": round(days_after.mean(), 1) if not days_after.empty else "",
            "avg_giveback_pct": round(giveback_series.mean() * 100, 2) if not giveback_series.empty else "",
            "max_giveback_pct": round(giveback_series.max() * 100, 2) if not giveback_series.empty else "",
            "exit_reasons": str(exit_reasons),
        })
    return pd.DataFrame(rows)


# ─────────────────────────────────────────────────────────────────────────────
#  Portfolio-sim-lite
# ─────────────────────────────────────────────────────────────────────────────

def run_portfolio_sim_lite(
    trades_df: pd.DataFrame,
    max_slots: int = PORTFOLIO_LITE_MAX_SLOTS,
    slot_notional: float = PORTFOLIO_LITE_SLOT_NOTIONAL,
    initial_equity: float = PORTFOLIO_LITE_INITIAL_EQUITY,
    cost_bps: float = 0.0,
) -> dict[str, Any]:
    """
    Simplified portfolio simulation per variant.

    Rules:
    - Chronological ordering by entry_date then exit_date.
    - At most `max_slots` concurrent open positions.
    - Each position gets a fixed `slot_notional` of capital.
    - When slots full, new entries are skipped and counted.
    - Equity grows/shrinks by actual PnL of each closed trade.
    - Max drawdown computed on equity curve.
    - No emergency vault, no T2/T3 modelling here.
    """
    if trades_df.empty:
        return {}

    df = trades_df.copy()
    df["entry_date"] = pd.to_datetime(df["entry_date"], errors="coerce")
    df["exit_date"] = pd.to_datetime(df["exit_date"], errors="coerce")
    df = df.sort_values(["entry_date", "exit_date"]).reset_index(drop=True)

    results = {}
    for variant, grp in df.groupby("variant", sort=False):
        grp = grp.sort_values("entry_date").reset_index(drop=True)
        equity = initial_equity
        peak_equity = equity
        max_dd = 0.0
        equity_curve = [equity]
        open_exits: deque = deque()   # heap-like: stores exit_date of open slots
        skipped = 0
        total_in_market_days = 0
        entries_taken = 0

        for _, row in grp.iterrows():
            entry_dt = row["entry_date"]
            exit_dt = row["exit_date"]
            pnl = float(row["pnl"])
            holding_days = int(row["holding_days"]) if row["holding_days"] else 0

            # Free slots whose exit_date <= this entry_date
            freed = [d for d in open_exits if d <= entry_dt]
            for d in freed:
                open_exits.remove(d)

            if len(open_exits) >= max_slots:
                skipped += 1
                continue

            # Take the trade
            entries_taken += 1
            open_exits.append(exit_dt)
            total_in_market_days += holding_days

            # Scale PnL to slot_notional (original trade may use different notional)
            orig_cost = float(row["total_cost"]) if float(row["total_cost"]) > 0 else slot_notional
            scale = slot_notional / orig_cost
            scaled_pnl = pnl * scale
            # Apply extra cost_bps drag on round-trip
            cost_drag = slot_notional * (cost_bps / 10_000.0) * 2
            net_pnl = scaled_pnl - cost_drag

            equity += net_pnl
            equity_curve.append(equity)
            peak_equity = max(peak_equity, equity)
            dd = (peak_equity - equity) / peak_equity if peak_equity > 0 else 0.0
            max_dd = max(max_dd, dd)

        # Time in market: rough estimate
        total_calendar_days = max(
            (grp["exit_date"].max() - grp["entry_date"].min()).days, 1
        ) if not grp.empty else 1
        time_in_market_pct = round(
            min(total_in_market_days / (total_calendar_days * max_slots) * 100, 100.0), 1
        )
        avg_concurrent = round(
            total_in_market_days / total_calendar_days, 1
        ) if total_calendar_days else 0.0

        results[variant] = {
            "variant": variant,
            "entries_taken": entries_taken,
            "entries_skipped_slots_full": skipped,
            "final_equity": round(equity, 2),
            "approx_total_return_pct": round((equity - initial_equity) / initial_equity * 100, 2),
            "max_drawdown_pct": round(max_dd * 100, 2),
            "avg_concurrent_positions": avg_concurrent,
            "time_in_market_pct": time_in_market_pct,
        }

    return results


def portfolio_sim_lite_df(results: dict[str, Any]) -> pd.DataFrame:
    if not results:
        return pd.DataFrame()
    return pd.DataFrame(list(results.values()))


# ─────────────────────────────────────────────────────────────────────────────
#  Console print helpers
# ─────────────────────────────────────────────────────────────────────────────

def print_table(title: str, df: pd.DataFrame, max_cols: int = 14) -> None:
    if df.empty:
        print(f"\n{title}\n  (no rows)\n")
        return
    cols = list(df.columns)[:max_cols]
    print(f"\n{'─' * 72}")
    print(f" {title}")
    print(f"{'─' * 72}")
    print(df[cols].to_string(index=False))
    print()
