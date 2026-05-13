"""
Pool B exit-rule experiment harness.

This script is intentionally read-only for production trading state. It reads
current Pool B open positions, replays each position from its first known entry
date, and compares:

Variant A: current production baseline from pool_b_scanner.py
Variant B: recovery trend hold with ATR trailing stop
Variant C: 50% recovery exit plus ATR trailing stop on the remainder
"""

from __future__ import annotations

import math
import os
import sys
import argparse
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pandas as pd
import yfinance as yf

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from runtime_utils import configure_utf8, safe_load_json
from pool_b_exit_robustness import (
    get_fill_price,
    net_proceeds,
    gross_cost,
    shares_for_notional,
    summarize_by_year,
    summarize_recovered_only,
    run_portfolio_sim_lite,
    portfolio_sim_lite_df,
    print_table,
)


configure_utf8()

TRADES_FILE = os.path.join(ROOT_DIR, "dip_buyer_trades.json")
APPROVED_UNIVERSE_FILE = os.path.join(ROOT_DIR, "approved_universe.json")
REPORT_DIR = os.path.join(ROOT_DIR, "reports", "pool_b_exit_experiments")
SUMMARY_CSV = os.path.join(REPORT_DIR, "pool_b_exit_experiment_summary.csv")
TRADES_CSV = os.path.join(REPORT_DIR, "pool_b_exit_experiment_trades.csv")
REPORT_MD = os.path.join(REPORT_DIR, "pool_b_exit_experiment_report.md")
HISTORICAL_SUMMARY_CSV = os.path.join(REPORT_DIR, "pool_b_exit_historical_summary.csv")
HISTORICAL_TRADES_CSV = os.path.join(REPORT_DIR, "pool_b_exit_historical_trades.csv")
HISTORICAL_REPORT_MD = os.path.join(REPORT_DIR, "pool_b_exit_historical_report.md")
BY_YEAR_CSV = os.path.join(REPORT_DIR, "pool_b_exit_historical_by_year.csv")
RECOVERED_ONLY_CSV = os.path.join(REPORT_DIR, "pool_b_exit_recovered_only_summary.csv")
PORTFOLIO_LITE_CSV = os.path.join(REPORT_DIR, "pool_b_exit_portfolio_lite_summary.csv")

# Mirrors current Pool B production constants. Do not import pool_b_scanner.py:
# that module is an execution script and should stay out of research sidecars.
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


@dataclass(frozen=True)
class Position:
    ticker: str
    name: str
    shares: int
    avg_entry: float
    total_cost: float
    entry_date: pd.Timestamp


def _fix_columns(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except (KeyError, ValueError):
            df.columns = df.columns.droplevel(-1)
    return df


def _fetch_ohlcv(ticker: str, period: str = "3y") -> pd.DataFrame:
    df = yf.download(ticker, period=period, auto_adjust=True, progress=False)
    df = _fix_columns(df)
    if df.empty:
        return df

    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    df = df.sort_index()
    needed = ["Open", "High", "Low", "Close", "Volume"]
    missing = [col for col in needed if col not in df.columns]
    if missing:
        raise ValueError(f"{ticker} missing OHLCV columns: {missing}")

    df = df[needed].dropna().copy()
    df["SMA200"] = df["Close"].rolling(SMA_PERIOD).mean()
    prev_close = df["Close"].shift(1)
    true_range = pd.concat(
        [
            df["High"] - df["Low"],
            (df["High"] - prev_close).abs(),
            (df["Low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    df["ATR14"] = true_range.rolling(ATR_PERIOD).mean()
    df["RSI14"] = _calc_rsi(df["Close"])
    return df.dropna(subset=["SMA200", "ATR14", "RSI14"])


def _calc_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    up = delta.clip(lower=0)
    down = -delta.clip(upper=0)
    ema_up = up.ewm(com=period - 1, adjust=False).mean()
    ema_down = down.ewm(com=period - 1, adjust=False).mean()
    rs = ema_up / ema_down.replace(0, float("nan"))
    return 100 - (100 / (1 + rs))


def _parse_date(value: Any) -> pd.Timestamp | None:
    if not value:
        return None
    try:
        return pd.Timestamp(datetime.strptime(str(value), "%Y-%m-%d"))
    except ValueError:
        try:
            return pd.Timestamp(value)
        except Exception:
            return None


def load_open_positions() -> tuple[list[Position], list[str]]:
    state = safe_load_json(TRADES_FILE, {}, create_if_missing=False, backup_corrupt=False)
    positions = state.get("positions", {}) if isinstance(state, dict) else {}
    history = state.get("trade_history", []) if isinstance(state, dict) else []
    warnings: list[str] = []
    loaded: list[Position] = []

    for ticker, raw in positions.items():
        shares = int(raw.get("total_shares", 0) or 0)
        avg_entry = float(raw.get("avg_entry", 0.0) or 0.0)
        if shares <= 0 or avg_entry <= 0:
            warnings.append(f"Skipped {ticker}: invalid shares/avg_entry")
            continue

        dates = []
        pos_entry = _parse_date(raw.get("entry_date"))
        if pos_entry is not None:
            dates.append(pos_entry)
        for trade in history:
            if trade.get("action") == "BUY" and trade.get("ticker") == ticker:
                trade_date = _parse_date(trade.get("date"))
                if trade_date is not None:
                    dates.append(trade_date)

        if not dates:
            warnings.append(f"Skipped {ticker}: no entry date available")
            continue

        total_cost = float(raw.get("total_cost", 0.0) or 0.0)
        if total_cost <= 0:
            total_cost = shares * avg_entry

        loaded.append(
            Position(
                ticker=ticker,
                name=str(raw.get("name") or ticker.replace(".NS", "")),
                shares=shares,
                avg_entry=avg_entry,
                total_cost=total_cost,
                entry_date=min(dates).normalize(),
            )
        )

    return loaded, warnings


def _result(
    position: Position,
    variant: str,
    status: str,
    exit_date: pd.Timestamp,
    exit_price: float,
    exit_reason: str,
    proceeds: float,
    holding_days: int,
    recovered_date: pd.Timestamp | None = None,
    partial_exit_date: pd.Timestamp | None = None,
    partial_exit_shares: int = 0,
    partial_exit_price: float | None = None,
    final_shares: int | None = None,
    peak_after_recovery: float | None = None,
) -> dict[str, Any]:
    pnl = proceeds - position.total_cost
    return_pct = pnl / position.total_cost if position.total_cost else 0.0
    giveback = None
    if peak_after_recovery and peak_after_recovery > 0:
        giveback = max((peak_after_recovery - exit_price) / peak_after_recovery, 0.0)
    return {
        "variant": variant,
        "ticker": position.ticker,
        "name": position.name,
        "entry_date": position.entry_date.date().isoformat(),
        "entry_price": round(position.avg_entry, 4),
        "shares": position.shares,
        "total_cost": round(position.total_cost, 2),
        "status": status,
        "exit_date": exit_date.date().isoformat(),
        "exit_price": round(exit_price, 4),
        "exit_reason": exit_reason,
        "proceeds": round(proceeds, 2),
        "pnl": round(pnl, 2),
        "return_pct": round(return_pct, 6),
        "holding_days": holding_days,
        "recovered_date": recovered_date.date().isoformat() if recovered_date is not None else "",
        "partial_exit_date": partial_exit_date.date().isoformat() if partial_exit_date is not None else "",
        "partial_exit_shares": partial_exit_shares,
        "partial_exit_price": round(partial_exit_price, 4) if partial_exit_price else "",
        "final_shares": final_shares if final_shares is not None else position.shares,
        "peak_after_recovery": round(peak_after_recovery, 4) if peak_after_recovery else "",
        "giveback_after_recovery_pct": round(giveback, 6) if giveback is not None else "",
    }


def _mtm_result(position: Position, variant: str, df: pd.DataFrame, reason: str, **kwargs: Any) -> dict[str, Any]:
    latest_date = df.index[-1]
    latest_close = float(df["Close"].iloc[-1])
    proceeds = position.shares * latest_close * (1 - COMMISSION)
    return _result(
        position=position,
        variant=variant,
        status="OPEN_MTM",
        exit_date=latest_date,
        exit_price=latest_close,
        exit_reason=reason,
        proceeds=proceeds,
        holding_days=max((latest_date.normalize() - position.entry_date).days, 0),
        **kwargs,
    )


def _shares_for_notional(notional: float, price: float) -> int:
    if price <= 0:
        return 0
    return int(notional / price)


def _add_historical_tranche(state: dict[str, Any], tranche: str, price: float, date_idx: pd.Timestamp) -> bool:
    notional = {"t1": T1_NOTIONAL, "t2": T2_NOTIONAL, "t3": T3_NOTIONAL}[tranche]
    shares = _shares_for_notional(notional, price)
    if shares < 1:
        return False
    state["shares"] += shares
    state["price_cost"] += shares * price
    state["total_cost"] += shares * price
    state[tranche] = True
    state[f"shares_{tranche}"] = shares
    state[f"{tranche}_date"] = date_idx
    state[f"{tranche}_price"] = price
    return True


def _historical_position_from_state(state: dict[str, Any]) -> Position:
    avg_entry = state["price_cost"] / state["shares"] if state["shares"] else 0.0
    return Position(
        ticker=state["ticker"],
        name=state["name"],
        shares=int(state["shares"]),
        avg_entry=avg_entry,
        total_cost=float(state["total_cost"]),
        entry_date=state["entry_date"].normalize(),
    )


def _historical_result(
    state: dict[str, Any],
    variant: str,
    status: str,
    exit_date: pd.Timestamp,
    exit_price: float,
    exit_reason: str,
    proceeds: float,
    realized_proceeds: float = 0.0,
) -> dict[str, Any]:
    position = _historical_position_from_state(state)
    total_proceeds = proceeds + realized_proceeds
    pnl = total_proceeds - position.total_cost
    return_pct = pnl / position.total_cost if position.total_cost else 0.0
    holding_days = max((exit_date.normalize() - position.entry_date).days, 0)
    recovered_date = state.get("recovered_date")
    highest_close = state.get("highest_close_after_recovery")
    max_return_after_recovery = ""
    giveback = ""
    if recovered_date is not None and highest_close:
        max_return_after_recovery = (highest_close - position.avg_entry) / position.avg_entry
        giveback = max((highest_close - exit_price) / highest_close, 0.0)

    return {
        "ticker": position.ticker,
        "name": position.name,
        "variant": variant,
        "entry_date": position.entry_date.date().isoformat(),
        "exit_date": exit_date.date().isoformat(),
        "entry_price": round(position.avg_entry, 4),
        "exit_price": round(exit_price, 4),
        "shares": position.shares,
        "final_shares": int(state.get("remaining_shares", position.shares)),
        "total_cost": round(position.total_cost, 2),
        "proceeds": round(total_proceeds, 2),
        "pnl": round(pnl, 2),
        "return_pct": round(return_pct, 6),
        "holding_days": holding_days,
        "status": status,
        "exit_reason": exit_reason,
        "recovered_above_sma": recovered_date is not None,
        "recovered_date": recovered_date.date().isoformat() if recovered_date is not None else "",
        "max_return_after_recovery": round(max_return_after_recovery, 6)
        if max_return_after_recovery != "" else "",
        "giveback_after_recovery": round(giveback, 6) if giveback != "" else "",
        "partial_exit_done": bool(state.get("partial_exit_done", False)),
        "partial_exit_shares": int(state.get("partial_exit_shares", 0)),
        "partial_exit_date": state.get("partial_exit_date").date().isoformat()
        if state.get("partial_exit_date") is not None else "",
        "tranches_filled": "+".join(t.upper() for t in ("t1", "t2", "t3") if state.get(t)),
    }


def simulate_variant_a(position: Position, df: pd.DataFrame) -> dict[str, Any]:
    days_above_sma = 0
    replay = df[df.index.normalize() > position.entry_date]
    if replay.empty:
        return _mtm_result(position, "A_BASELINE", df, "OPEN_NO_FORWARD_ROWS")

    for date_idx, row in replay.iterrows():
        close = float(row["Close"])
        sma200 = float(row["SMA200"])
        loss_pct = (close - position.avg_entry) / position.avg_entry
        holding_days = max((date_idx.normalize() - position.entry_date).days, 0)

        if loss_pct <= -STOP_LOSS_PCT:
            proceeds = position.shares * close * (1 - COMMISSION)
            return _result(
                position,
                "A_BASELINE",
                "CLOSED",
                date_idx,
                close,
                "STOP_LOSS",
                proceeds,
                holding_days,
            )

        if close > sma200:
            days_above_sma += 1
        else:
            days_above_sma = 0

        if days_above_sma >= EXIT_DAYS_ABOVE:
            proceeds = position.shares * close * (1 - COMMISSION)
            return _result(
                position,
                "A_BASELINE",
                "CLOSED",
                date_idx,
                close,
                "SMA200_MEAN_REVERSION",
                proceeds,
                holding_days,
            )

    return _mtm_result(position, "A_BASELINE", df, "OPEN_NO_EXIT")


def simulate_variant_b(position: Position, df: pd.DataFrame) -> dict[str, Any]:
    recovered_date = None
    highest_close = None
    trailing_stop = None
    replay = df[df.index.normalize() > position.entry_date]
    if replay.empty:
        return _mtm_result(position, "B_RECOVERY_TREND", df, "OPEN_NO_FORWARD_ROWS")

    for date_idx, row in replay.iterrows():
        close = float(row["Close"])
        low = float(row["Low"])
        sma200 = float(row["SMA200"])
        atr = float(row["ATR14"])
        holding_days = max((date_idx.normalize() - position.entry_date).days, 0)

        if (close - position.avg_entry) / position.avg_entry <= -STOP_LOSS_PCT:
            proceeds = position.shares * close * (1 - COMMISSION)
            return _result(
                position,
                "B_RECOVERY_TREND",
                "CLOSED",
                date_idx,
                close,
                "STOP_LOSS",
                proceeds,
                holding_days,
                recovered_date=recovered_date,
                peak_after_recovery=highest_close,
            )

        if recovered_date is None:
            if close > sma200:
                recovered_date = date_idx
                highest_close = close
                trailing_stop = highest_close - ATR_MULTIPLIER * atr
            continue

        highest_close = max(highest_close or close, close)
        trailing_stop = highest_close - ATR_MULTIPLIER * atr

        if low <= trailing_stop:
            proceeds = position.shares * trailing_stop * (1 - COMMISSION)
            return _result(
                position,
                "B_RECOVERY_TREND",
                "CLOSED",
                date_idx,
                trailing_stop,
                "ATR_TRAILING_STOP",
                proceeds,
                holding_days,
                recovered_date=recovered_date,
                peak_after_recovery=highest_close,
            )

        if close < sma200:
            proceeds = position.shares * close * (1 - COMMISSION)
            return _result(
                position,
                "B_RECOVERY_TREND",
                "CLOSED",
                date_idx,
                close,
                "SMA200_BREAKDOWN_AFTER_RECOVERY",
                proceeds,
                holding_days,
                recovered_date=recovered_date,
                peak_after_recovery=highest_close,
            )

    return _mtm_result(
        position,
        "B_RECOVERY_TREND",
        df,
        "OPEN_NO_EXIT",
        recovered_date=recovered_date,
        peak_after_recovery=highest_close,
    )


def simulate_variant_c(position: Position, df: pd.DataFrame) -> dict[str, Any]:
    recovered_date = None
    partial_exit_date = None
    partial_exit_price = None
    highest_close = None
    trailing_stop = None
    partial_shares = 0
    remaining_shares = position.shares
    realized_proceeds = 0.0
    replay = df[df.index.normalize() > position.entry_date]
    if replay.empty:
        return _mtm_result(position, "C_HYBRID_PARTIAL", df, "OPEN_NO_FORWARD_ROWS")

    for date_idx, row in replay.iterrows():
        close = float(row["Close"])
        low = float(row["Low"])
        sma200 = float(row["SMA200"])
        atr = float(row["ATR14"])
        holding_days = max((date_idx.normalize() - position.entry_date).days, 0)

        if (close - position.avg_entry) / position.avg_entry <= -STOP_LOSS_PCT:
            proceeds = realized_proceeds + remaining_shares * close * (1 - COMMISSION)
            return _result(
                position,
                "C_HYBRID_PARTIAL",
                "CLOSED",
                date_idx,
                close,
                "STOP_LOSS",
                proceeds,
                holding_days,
                recovered_date=recovered_date,
                partial_exit_date=partial_exit_date,
                partial_exit_shares=partial_shares,
                partial_exit_price=partial_exit_price,
                final_shares=remaining_shares,
                peak_after_recovery=highest_close,
            )

        if recovered_date is None:
            if close > sma200:
                recovered_date = date_idx
                highest_close = close
                trailing_stop = highest_close - ATR_MULTIPLIER * atr
                if position.shares >= 2:
                    partial_shares = position.shares // 2
                    remaining_shares = position.shares - partial_shares
                    partial_exit_date = date_idx
                    partial_exit_price = close
                    realized_proceeds += partial_shares * close * (1 - COMMISSION)
            continue

        highest_close = max(highest_close or close, close)
        trailing_stop = highest_close - ATR_MULTIPLIER * atr

        if low <= trailing_stop:
            proceeds = realized_proceeds + remaining_shares * trailing_stop * (1 - COMMISSION)
            return _result(
                position,
                "C_HYBRID_PARTIAL",
                "CLOSED",
                date_idx,
                trailing_stop,
                "ATR_TRAILING_STOP",
                proceeds,
                holding_days,
                recovered_date=recovered_date,
                partial_exit_date=partial_exit_date,
                partial_exit_shares=partial_shares,
                partial_exit_price=partial_exit_price,
                final_shares=remaining_shares,
                peak_after_recovery=highest_close,
            )

        if close < sma200:
            proceeds = realized_proceeds + remaining_shares * close * (1 - COMMISSION)
            return _result(
                position,
                "C_HYBRID_PARTIAL",
                "CLOSED",
                date_idx,
                close,
                "SMA200_BREAKDOWN_AFTER_RECOVERY",
                proceeds,
                holding_days,
                recovered_date=recovered_date,
                partial_exit_date=partial_exit_date,
                partial_exit_shares=partial_shares,
                partial_exit_price=partial_exit_price,
                final_shares=remaining_shares,
                peak_after_recovery=highest_close,
            )

    latest_close = float(df["Close"].iloc[-1])
    latest_date = df.index[-1]
    proceeds = realized_proceeds + remaining_shares * latest_close * (1 - COMMISSION)
    return _result(
        position=position,
        variant="C_HYBRID_PARTIAL",
        status="OPEN_MTM",
        exit_date=latest_date,
        exit_price=latest_close,
        exit_reason="OPEN_NO_EXIT",
        proceeds=proceeds,
        holding_days=max((latest_date.normalize() - position.entry_date).days, 0),
        recovered_date=recovered_date,
        partial_exit_date=partial_exit_date,
        partial_exit_shares=partial_shares,
        partial_exit_price=partial_exit_price,
        final_shares=remaining_shares,
        peak_after_recovery=highest_close,
    )


def _initial_historical_state(ticker: str, name: str, entry_date: pd.Timestamp, entry_price: float) -> dict[str, Any] | None:
    state = {
        "ticker": ticker,
        "name": name,
        "entry_date": entry_date,
        "shares": 0,
        "remaining_shares": 0,
        "price_cost": 0.0,
        "total_cost": 0.0,
        "t1": False,
        "t2": False,
        "t3": False,
        "partial_exit_done": False,
        "partial_exit_shares": 0,
        "partial_exit_date": None,
        "recovered_date": None,
        "highest_close_after_recovery": None,
    }
    if not _add_historical_tranche(state, "t1", entry_price, entry_date):
        return None
    state["remaining_shares"] = state["shares"]
    return state


def _maybe_add_historical_tranche(state: dict[str, Any], row: pd.Series, date_idx: pd.Timestamp) -> None:
    close = float(row["Close"])
    sma200 = float(row["SMA200"])
    rsi = float(row["RSI14"])

    if not state.get("t2") and close <= sma200 * SMA_T2 and rsi < RSI_T2:
        if _add_historical_tranche(state, "t2", close, date_idx):
            state["remaining_shares"] = state["shares"]
        return

    if state.get("t2") and not state.get("t3") and close <= sma200 * SMA_T3 and rsi < RSI_T3:
        if _add_historical_tranche(state, "t3", close, date_idx):
            state["remaining_shares"] = state["shares"]


def simulate_historical_variant(
    ticker: str,
    name: str,
    df: pd.DataFrame,
    signal_idx: int,
    variant: str,
    fill_model: str = "close",
    cost_bps: float = 0.0,
    slippage_bps: float = 0.0,
) -> tuple[dict[str, Any] | None, int]:
    signal_date = df.index[signal_idx]
    # Entry fill: signal day (close) or next open
    entry_price, entry_fallback = get_fill_price(
        df, signal_idx, fill_model, is_exit=False,
        cost_bps=0.0, slippage_bps=slippage_bps,
    )
    state = _initial_historical_state(ticker, name, signal_date, entry_price)
    if state is None:
        return None, signal_idx + 1

    days_above_sma = 0
    realized_proceeds = 0.0

    for i in range(signal_idx + 1, len(df)):
        date_idx = df.index[i]
        row = df.iloc[i]
        close = float(row["Close"])
        low = float(row["Low"])
        sma200 = float(row["SMA200"])
        atr = float(row["ATR14"])
        position = _historical_position_from_state(state)

        if (close - position.avg_entry) / position.avg_entry <= -STOP_LOSS_PCT:
            # Exit fill: next open (or close fallback) slipped downward for sells
            exit_i = min(i + 1, len(df) - 1) if fill_model == "next_open" else i
            exit_price, _ = get_fill_price(
                df, exit_i, fill_model, is_exit=True,
                cost_bps=0.0, slippage_bps=slippage_bps,
            )
            proceeds = net_proceeds(state["remaining_shares"], exit_price, cost_bps)
            return (
                _historical_result(
                    state, variant, "CLOSED", date_idx,
                    exit_price, "STOP_LOSS", proceeds, realized_proceeds,
                ),
                i + 1,
            )

        if variant == "A_BASELINE":
            if close > sma200:
                days_above_sma += 1
            else:
                days_above_sma = 0

            if days_above_sma >= EXIT_DAYS_ABOVE:
                exit_i = min(i + 1, len(df) - 1) if fill_model == "next_open" else i
                exit_price, _ = get_fill_price(
                    df, exit_i, fill_model, is_exit=True,
                    cost_bps=0.0, slippage_bps=slippage_bps,
                )
                proceeds = net_proceeds(state["remaining_shares"], exit_price, cost_bps)
                return (
                    _historical_result(
                        state, variant, "CLOSED", date_idx,
                        exit_price, "SMA_RECOVERY_EXIT", proceeds, realized_proceeds,
                    ),
                    i + 1,
                )

        else:
            if state["recovered_date"] is None:
                if close > sma200:
                    state["recovered_date"] = date_idx
                    state["highest_close_after_recovery"] = close
                    if variant == "C_HYBRID_PARTIAL" and state["remaining_shares"] >= 2:
                        partial_shares = state["remaining_shares"] // 2
                        state["partial_exit_done"] = True
                        state["partial_exit_shares"] = partial_shares
                        state["partial_exit_date"] = date_idx
                        state["remaining_shares"] -= partial_shares
                        # Partial exit uses current fill price
                        p_exit_price, _ = get_fill_price(
                            df, i, fill_model, is_exit=True,
                            cost_bps=0.0, slippage_bps=slippage_bps,
                        )
                        realized_proceeds += net_proceeds(partial_shares, p_exit_price, cost_bps)
            else:
                state["highest_close_after_recovery"] = max(
                    state["highest_close_after_recovery"] or close,
                    close,
                )
                trailing_stop = state["highest_close_after_recovery"] - ATR_MULTIPLIER * atr

                if low <= trailing_stop:
                    exit_price_atr = trailing_stop
                    if fill_model == "next_open" and i + 1 < len(df):
                        # ATR stop: use next open if better for seller, else keep trailing_stop
                        next_o = float(df["Open"].iloc[i + 1])
                        exit_price_atr = min(next_o, trailing_stop) if next_o < trailing_stop else trailing_stop
                    proceeds = net_proceeds(state["remaining_shares"], exit_price_atr, cost_bps) + realized_proceeds
                    return (
                        _historical_result(
                            state, variant, "CLOSED", date_idx,
                            exit_price_atr, "ATR_TRAIL", proceeds - realized_proceeds, realized_proceeds,
                        ),
                        i + 1,
                    )

                if close < sma200:
                    exit_i = min(i + 1, len(df) - 1) if fill_model == "next_open" else i
                    exit_price_bkdn, _ = get_fill_price(
                        df, exit_i, fill_model, is_exit=True,
                        cost_bps=0.0, slippage_bps=slippage_bps,
                    )
                    proceeds = net_proceeds(state["remaining_shares"], exit_price_bkdn, cost_bps)
                    return (
                        _historical_result(
                            state, variant, "CLOSED", date_idx,
                            exit_price_bkdn, "SMA_BREAKDOWN_AFTER_RECOVERY",
                            proceeds, realized_proceeds,
                        ),
                        i + 1,
                    )

        _maybe_add_historical_tranche(state, row, date_idx)

    latest_date = df.index[-1]
    latest_close = float(df["Close"].iloc[-1])
    proceeds = net_proceeds(state["remaining_shares"], latest_close, cost_bps)
    return (
        _historical_result(
            state, variant, "OPEN_MTM", latest_date,
            latest_close, "END_OF_DATA_MTM", proceeds, realized_proceeds,
        ),
        len(df),
    )


def _is_t1_signal(row: pd.Series) -> bool:
    return float(row["Close"]) <= float(row["SMA200"]) * SMA_T1


def simulate_historical_symbol(
    ticker: str,
    name: str,
    df: pd.DataFrame,
    fill_model: str = "close",
    cost_bps: float = 0.0,
    slippage_bps: float = 0.0,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    variant_next_idx = {
        "A_BASELINE": 0,
        "B_RECOVERY_TREND": 0,
        "C_HYBRID_PARTIAL": 0,
    }

    for variant in list(variant_next_idx):
        i = 0
        while i < len(df) - 1:
            if i < variant_next_idx[variant]:
                i = variant_next_idx[variant]
                continue
            row = df.iloc[i]
            if not _is_t1_signal(row):
                i += 1
                continue

            trade, next_idx = simulate_historical_variant(
                ticker, name, df, i, variant,
                fill_model=fill_model,
                cost_bps=cost_bps,
                slippage_bps=slippage_bps,
            )
            if trade is not None:
                rows.append(trade)
            i = max(next_idx, i + 1)
            variant_next_idx[variant] = i

    return rows


def summarize(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for variant, group in trades.groupby("variant", sort=False):
        pnl = group["pnl"].astype(float)
        wins = pnl[pnl > 0]
        losses = pnl[pnl < 0]
        total_cost = group["total_cost"].astype(float).sum()
        total_pnl = pnl.sum()
        profit_factor = math.inf if abs(losses.sum()) == 0 and wins.sum() > 0 else (
            wins.sum() / abs(losses.sum()) if abs(losses.sum()) > 0 else 0.0
        )
        rows.append(
            {
                "variant": variant,
                "positions_tested": len(group),
                "closed_positions": int((group["status"] == "CLOSED").sum()),
                "open_mtm_positions": int((group["status"] != "CLOSED").sum()),
                "total_return_pct": round(total_pnl / total_cost * 100, 2) if total_cost else 0.0,
                "average_return_pct": round(group["return_pct"].astype(float).mean() * 100, 2),
                "win_rate_pct": round((pnl > 0).mean() * 100, 2) if len(group) else 0.0,
                "profit_factor": "inf" if math.isinf(profit_factor) else round(profit_factor, 2),
                "average_holding_days": round(group["holding_days"].astype(float).mean(), 1),
                "max_drawdown_pct": "",
                "max_giveback_after_recovery_pct": _max_numeric(group["giveback_after_recovery_pct"]) * 100,
                "sma_exits": int(group["exit_reason"].astype(str).str.contains("SMA200").sum()),
                "atr_trailing_exits": int((group["exit_reason"] == "ATR_TRAILING_STOP").sum()),
                "stop_loss_exits": int((group["exit_reason"] == "STOP_LOSS").sum()),
                "partial_exits": int((group["partial_exit_shares"].astype(int) > 0).sum()),
            }
        )
    return pd.DataFrame(rows)


def _max_numeric(series: pd.Series) -> float:
    numeric = pd.to_numeric(series, errors="coerce").dropna()
    if numeric.empty:
        return 0.0
    return round(float(numeric.max()), 6)


def _markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows generated._"
    columns = list(df.columns)
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for _, row in df.iterrows():
        values = [str(row[col]) for col in columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def load_historical_universe(max_symbols: int) -> tuple[list[str], list[str]]:
    raw = safe_load_json(APPROVED_UNIVERSE_FILE, [], create_if_missing=False, backup_corrupt=False)
    if isinstance(raw, dict):
        raw = raw.get("tickers", raw.get("symbols", []))

    tickers: list[str] = []
    warnings: list[str] = []
    seen = set()
    for entry in raw:
        ticker = str(entry).strip().upper()
        if not ticker:
            continue
        if not (ticker.endswith(".NS") or ticker.endswith(".BO")):
            ticker = f"{ticker}.NS"
        if ticker in seen:
            continue
        seen.add(ticker)
        tickers.append(ticker)

    if not tickers:
        positions, pos_warnings = load_open_positions()
        warnings.extend(pos_warnings)
        tickers = [position.ticker for position in positions]
        warnings.append("approved_universe.json empty/unavailable; fell back to current Pool B open positions")

    return tickers[:max_symbols], warnings


def summarize_historical(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    expected_reasons = [
        "STOP_LOSS",
        "SMA_RECOVERY_EXIT",
        "SMA_BREAKDOWN_AFTER_RECOVERY",
        "ATR_TRAIL",
        "END_OF_DATA_MTM",
    ]
    for variant, group in trades.groupby("variant", sort=False):
        pnl = group["pnl"].astype(float)
        wins = pnl[pnl > 0]
        losses = pnl[pnl < 0]
        total_cost = group["total_cost"].astype(float).sum()
        profit_factor = math.inf if abs(losses.sum()) == 0 and wins.sum() > 0 else (
            wins.sum() / abs(losses.sum()) if abs(losses.sum()) > 0 else 0.0
        )
        recovered = group[group["recovered_above_sma"] == True]  # noqa: E712
        row = {
            "variant": variant,
            "trades": len(group),
            "closed_trades": int((group["status"] == "CLOSED").sum()),
            "open_mtm_trades": int((group["status"] != "CLOSED").sum()),
            "win_rate_pct": round((pnl > 0).mean() * 100, 2) if len(group) else 0.0,
            "average_return_pct": round(group["return_pct"].astype(float).mean() * 100, 2),
            "median_return_pct": round(group["return_pct"].astype(float).median() * 100, 2),
            "total_return_approx_pct": round(pnl.sum() / total_cost * 100, 2) if total_cost else 0.0,
            "profit_factor": "inf" if math.isinf(profit_factor) else round(profit_factor, 2),
            "average_holding_days": round(group["holding_days"].astype(float).mean(), 1),
            "average_return_recovered_pct": round(recovered["return_pct"].astype(float).mean() * 100, 2)
            if not recovered.empty else 0.0,
            "max_giveback_after_recovery_pct": _max_numeric(group["giveback_after_recovery"]) * 100,
            "recovered_trades": int(group["recovered_above_sma"].sum()),
            "hybrid_partial_exits": int(group["partial_exit_done"].sum()),
        }
        for reason in expected_reasons:
            row[f"exits_{reason.lower()}"] = int((group["exit_reason"] == reason).sum())
        rows.append(row)
    return pd.DataFrame(rows)


def write_report(summary: pd.DataFrame, trades: pd.DataFrame, warnings: list[str]) -> None:
    os.makedirs(REPORT_DIR, exist_ok=True)
    summary.to_csv(SUMMARY_CSV, index=False)
    trades.to_csv(TRADES_CSV, index=False)

    lines = [
        "# Pool B Exit Rule Experiment",
        "",
        "Mode implemented: Current Open Position Replay.",
        "",
        "Mode 2, a full historical sample backtest with entry simulation, is intentionally left as TODO. "
        "This pass does not rewrite Pool B entries or mutate production state.",
        "",
        "## Variants",
        "",
        "- **A_BASELINE**: Mirrors current production logic: 28% close-based stop, then "
        f"{EXIT_DAYS_ABOVE} consecutive closes above SMA200.",
        "- **B_RECOVERY_TREND**: Marks recovery on first close above SMA200, then holds until "
        "SMA200 breakdown or 3x ATR trailing stop.",
        "- **C_HYBRID_PARTIAL**: Sells 50% on first SMA200 recovery when quantity allows, then "
        "trails the remainder like Variant B.",
        "",
        "## Summary",
        "",
        _markdown_table(summary),
        "",
        "## Limitations",
        "",
        "- This is not a full portfolio simulation; max drawdown is not computed.",
        "- Open positions are marked to market at the latest available close when no exit has triggered.",
        "- Variant B/C keep the production 28% hard stop as a catastrophic safety rule.",
        "- ATR trailing stops use intraday Low against the trailing stop after recovery activation.",
        "- Recovery activates only after an end-of-day close above SMA200, so it cannot stop out on the same recovery day.",
    ]
    if warnings:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in warnings)

    with open(REPORT_MD, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def write_historical_report(
    summary: pd.DataFrame,
    trades: pd.DataFrame,
    warnings: list[str],
    max_symbols: int,
    period: str,
    stats: dict | None = None,
    portfolio_lite_df_arg: pd.DataFrame | None = None,
) -> None:
    os.makedirs(REPORT_DIR, exist_ok=True)
    summary.to_csv(HISTORICAL_SUMMARY_CSV, index=False)
    trades.to_csv(HISTORICAL_TRADES_CSV, index=False)

    # Year breakdown
    by_year = summarize_by_year(trades)
    by_year.to_csv(BY_YEAR_CSV, index=False)

    # Recovered-only
    recovered_only = summarize_recovered_only(trades)
    recovered_only.to_csv(RECOVERED_ONLY_CSV, index=False)

    # Portfolio-sim-lite (if provided)
    if portfolio_lite_df_arg is not None and not portfolio_lite_df_arg.empty:
        portfolio_lite_df_arg.to_csv(PORTFOLIO_LITE_CSV, index=False)

    fill_model = (stats or {}).get("fill_model", "close")
    cost_bps = (stats or {}).get("cost_bps", 0)
    slippage_bps = (stats or {}).get("slippage_bps", 0)

    lines = [
        "# Pool B Historical Exit Rule Experiment",
        "",
        "Mode implemented: Historical sample backtest.",
        "",
        "This is a read-only research approximation. It does not mutate `dip_buyer_trades.json`, "
        "`dip_buyer_status.json`, dashboard state, dummy broker logs, or production scanner logic.",
        "",
        "## Historical Entry Assumptions",
        "",
        f"- Universe source: `approved_universe.json`, limited to first {max_symbols} symbols.",
        f"- Price history period: `{period}` from yfinance with adjusted daily candles.",
        f"- Fill model: **{fill_model}** (signal-day close or next-session open).",
        f"- Transaction cost: {cost_bps} bps per side. Slippage: {slippage_bps} bps per fill.",
        "- T1: close <= SMA200 * 0.95.",
        "- T2: close <= SMA200 * 0.90 and RSI14 < 40, only after T1 exists.",
        "- T3: close <= SMA200 * 0.85 and RSI14 < 35, only after T2 exists.",
        f"- Approximate T1/T2/T3 notionals: INR {T1_NOTIONAL:,.0f}, INR {T2_NOTIONAL:,.0f}, INR {T3_NOTIONAL:,.0f}.",
        "- Emergency vault accounting intentionally ignored; this test compares exit rules, not capital routing.",
        "- One position lifecycle per ticker per variant at a time; overlapping positions avoided.",
        "",
        "## Exit Variants",
        "",
        "- **A_BASELINE**: 28% close-based stop-loss, then 2 consecutive closes above SMA200.",
        "- **B_RECOVERY_TREND**: after first close above SMA200, exit on SMA200 breakdown or 3x ATR trail.",
        "- **C_HYBRID_PARTIAL**: sell 50% on first SMA200 recovery when quantity allows, then trail remainder.",
        "",
        "## All-Trades Summary",
        "",
        _markdown_table(summary),
        "",
        "## Year Breakdown",
        "",
        _markdown_table(by_year) if not by_year.empty else "_No year breakdown rows._",
        "",
        "## Recovered-Trade-Only Summary",
        "",
        _markdown_table(recovered_only) if not recovered_only.empty else "_No recovered trades found._",
        "",
    ]

    if portfolio_lite_df_arg is not None and not portfolio_lite_df_arg.empty:
        lines += [
            "## Portfolio-Sim-Lite",
            "",
            _markdown_table(portfolio_lite_df_arg),
            "",
        ]

    lines += [
        "## Limitations",
        "",
        "- This is not the full production Pool B capital model.",
        f"- Fill model: {fill_model}. next_open fills may overfit to gap behaviour.",
        "- Emergency vault constraints and portfolio-level slot/cash contention are not fully modelled.",
        "- Portfolio-sim-lite is a first approximation: fixed notional, no T2/T3 staggering, no vault.",
        "- It is meant to compare exit behavior on similar entry patterns, not certify deployable PnL.",
    ]

    if warnings:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in warnings)

    with open(HISTORICAL_REPORT_MD, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def run_open_position_replay() -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    positions, warnings = load_open_positions()
    trade_rows: list[dict[str, Any]] = []
    for idx, position in enumerate(positions, start=1):
        print(f"[{idx}/{len(positions)}] Replaying {position.ticker} from {position.entry_date.date()}")
        try:
            df = _fetch_ohlcv(position.ticker)
            if df.empty:
                warnings.append(f"{position.ticker}: no OHLCV returned")
                continue
            if df.index[-1].normalize() < position.entry_date:
                warnings.append(f"{position.ticker}: latest data predates entry date")
                continue
            trade_rows.append(simulate_variant_a(position, df))
            trade_rows.append(simulate_variant_b(position, df))
            trade_rows.append(simulate_variant_c(position, df))
        except Exception as exc:
            warnings.append(f"{position.ticker}: {exc}")

    trades = pd.DataFrame(trade_rows)
    if trades.empty:
        return pd.DataFrame(), trades, warnings
    return summarize(trades), trades, warnings


def run_historical_sample(
    max_symbols: int = 50,
    period: str = "5y",
    fill_model: str = "close",
    cost_bps: float = 0.0,
    slippage_bps: float = 0.0,
) -> tuple[pd.DataFrame, pd.DataFrame, list[str], dict[str, int]]:
    universe, warnings = load_historical_universe(max_symbols)
    trade_rows: list[dict[str, Any]] = []
    skipped = 0

    for idx, ticker in enumerate(universe, start=1):
        name = ticker.replace(".NS", "").replace(".BO", "")
        print(f"[{idx}/{len(universe)}] Historical scan {ticker}")
        try:
            df = _fetch_ohlcv(ticker, period=period)
            if df.empty or len(df) < SMA_PERIOD:
                skipped += 1
                warnings.append(f"{ticker}: insufficient historical OHLCV after indicators")
                continue
            trade_rows.extend(
                simulate_historical_symbol(
                    ticker, name, df,
                    fill_model=fill_model,
                    cost_bps=cost_bps,
                    slippage_bps=slippage_bps,
                )
            )
        except Exception as exc:
            skipped += 1
            warnings.append(f"{ticker}: {exc}")

    trades = pd.DataFrame(trade_rows)
    stats = {
        "symbols_scanned": len(universe),
        "symbols_skipped": skipped,
        "trades_generated": len(trades),
        "recovered_trades": int(trades["recovered_above_sma"].sum()) if not trades.empty else 0,
        "fill_model": fill_model,
        "cost_bps": cost_bps,
        "slippage_bps": slippage_bps,
    }
    if trades.empty:
        return pd.DataFrame(), trades, warnings, stats
    return summarize_historical(trades), trades, warnings, stats


def print_summary(summary: pd.DataFrame, trades: pd.DataFrame, warnings: list[str]) -> None:
    print("\n" + "=" * 72)
    print(" Quant Sniper v8 - Pool B Exit Rule Experiment")
    print("=" * 72)
    print(f"Positions tested : {trades['ticker'].nunique() if not trades.empty else 0}")
    print(f"Variant rows     : {len(trades)}")
    print(f"Report dir       : {REPORT_DIR}")
    print("-" * 72)
    if summary.empty:
        print("No valid replay rows were generated.")
    else:
        print(summary.to_string(index=False))
    if warnings:
        print("-" * 72)
        print("Warnings:")
        for warning in warnings[:12]:
            print(f"  - {warning}")
        if len(warnings) > 12:
            print(f"  - ... +{len(warnings) - 12} more")
    print("=" * 72)


def print_historical_summary(
    summary: pd.DataFrame,
    trades: pd.DataFrame,
    warnings: list[str],
    stats: dict[str, int],
    portfolio_lite: pd.DataFrame | None = None,
) -> None:
    fill = stats.get("fill_model", "close")
    cost = stats.get("cost_bps", 0)
    slip = stats.get("slippage_bps", 0)
    print("\n" + "=" * 72)
    print(" Quant Sniper v8 - Pool B Historical Exit Experiment")
    print("=" * 72)
    print(f"Symbols scanned       : {stats.get('symbols_scanned', 0)}")
    print(f"Symbols skipped       : {stats.get('symbols_skipped', 0)}")
    print(f"Historical trade rows : {stats.get('trades_generated', len(trades))}")
    print(f"Recovered above SMA   : {stats.get('recovered_trades', 0)}")
    print(f"Fill model            : {fill}")
    print(f"Cost/Slippage         : {cost} bps cost + {slip} bps slippage per fill")
    print(f"Report dir            : {REPORT_DIR}")
    print("-" * 72)
    if summary.empty:
        print("No valid historical trades were generated.")
    else:
        print(summary.to_string(index=False))

    # Year breakdown
    by_year = summarize_by_year(trades)
    print_table("Year Breakdown", by_year)

    # Recovered-only
    recovered = summarize_recovered_only(trades)
    print_table("Recovered-Trade-Only Summary", recovered)

    # Portfolio-sim-lite
    if portfolio_lite is not None and not portfolio_lite.empty:
        print_table("Portfolio-Sim-Lite Summary", portfolio_lite)

    if warnings:
        print("-" * 72)
        print("Warnings:")
        for warning in warnings[:12]:
            print(f"  - {warning}")
        if len(warnings) > 12:
            print(f"  - ... +{len(warnings) - 12} more")
    print("=" * 72)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pool B exit-rule experiment harness")
    parser.add_argument(
        "--mode",
        choices=["open", "historical", "both"],
        default="open",
        help="Experiment mode.",
    )
    parser.add_argument(
        "--max-symbols",
        type=int,
        default=50,
        help="Max symbols to scan in historical mode.",
    )
    parser.add_argument(
        "--period",
        default="5y",
        help="yfinance historical period, e.g. 3y or 5y.",
    )
    parser.add_argument(
        "--fill",
        choices=["close", "next_open"],
        default="close",
        help="Fill model: 'close' (signal-day) or 'next_open' (next session open).",
    )
    parser.add_argument(
        "--cost-bps",
        type=float,
        default=0.0,
        help="One-way transaction cost in basis points (e.g. 20 = 0.20%%)",
    )
    parser.add_argument(
        "--slippage-bps",
        type=float,
        default=0.0,
        help="One-way slippage in basis points applied to fill price.",
    )
    parser.add_argument(
        "--portfolio-sim-lite",
        action="store_true",
        default=False,
        help="Run a simplified portfolio slot-contention simulation (max 8 concurrent positions).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.mode in {"open", "both"}:
        summary, trades, warnings = run_open_position_replay()
        write_report(summary, trades, warnings)
        print_summary(summary, trades, warnings)

    if args.mode in {"historical", "both"}:
        summary, trades, warnings, stats = run_historical_sample(
            max_symbols=max(args.max_symbols, 1),
            period=args.period,
            fill_model=args.fill,
            cost_bps=args.cost_bps,
            slippage_bps=args.slippage_bps,
        )

        lite_df: pd.DataFrame | None = None
        if args.portfolio_sim_lite and not trades.empty:
            print("\nRunning portfolio-sim-lite ...")
            lite_results = run_portfolio_sim_lite(
                trades,
                cost_bps=args.cost_bps,
            )
            lite_df = portfolio_sim_lite_df(lite_results)

        write_historical_report(
            summary, trades, warnings,
            max(args.max_symbols, 1), args.period,
            stats=stats,
            portfolio_lite_df_arg=lite_df,
        )
        print_historical_summary(summary, trades, warnings, stats, portfolio_lite=lite_df)


if __name__ == "__main__":
    main()
