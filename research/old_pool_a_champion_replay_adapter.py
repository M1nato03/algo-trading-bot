"""Research-only Old Pool A Champion replay adapter.

Replays the old Pool A Champion from normalized OOS signal rows and historical
OHLCV using the old walk-forward portfolio rules. This is research/backtest
only: it does not enable live trading, place orders, call broker/execution
routing, mutate production JSON state, modify Pool A/Pool B execution, or touch
approved_universe.json.
"""

from __future__ import annotations

import math
import argparse
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive"
REPORTS = ROOT / "reports"
OUTPUT_DIR = REPORTS / "pool_a_champion_adapter"

SIGNALS_FILE = OUTPUT_DIR / "old_pool_a_champion_signals.csv"
ORIGINAL_SIGNALS_FILE = ARCHIVE / "walk_forward_oos_signals.parquet"
DECISIONS_FILE = OUTPUT_DIR / "old_pool_a_champion_decisions.csv"
PRICE_FILE = ARCHIVE / "nifty50_master_history.parquet"
ORIGINAL_EQUITY_FILE = ARCHIVE / "walk_forward_equity.csv"
ORIGINAL_TRADES_FILE = ARCHIVE / "walk_forward_trades.csv"
REALISTIC_LEDGER_FILE = ARCHIVE / "realistic_ledger.csv"

REPLAY_EQUITY_FILE = OUTPUT_DIR / "old_pool_a_champion_replay_equity_curve.csv"
REPLAY_TRADES_FILE = OUTPUT_DIR / "old_pool_a_champion_replay_trades.csv"
REPLAY_REJECTIONS_FILE = OUTPUT_DIR / "old_pool_a_champion_replay_rejections.csv"
REPLAY_POSITIONS_FILE = OUTPUT_DIR / "old_pool_a_champion_replay_positions.csv"
REPLAY_SUMMARY_FILE = OUTPUT_DIR / "old_pool_a_champion_replay_summary.csv"
REPLAY_REPORT_FILE = OUTPUT_DIR / "old_pool_a_champion_replay_report.md"
DIVERGENCE_BY_DATE_FILE = OUTPUT_DIR / "old_pool_a_champion_replay_divergence_by_date.csv"
DIVERGENCE_BY_YEAR_FILE = OUTPUT_DIR / "old_pool_a_champion_replay_divergence_by_year.csv"
TRADE_MATCH_AUDIT_FILE = OUTPUT_DIR / "old_pool_a_champion_trade_match_audit.csv"
MISSING_TRADE_AUDIT_FILE = OUTPUT_DIR / "old_pool_a_champion_missing_trade_audit.csv"
POSITION_SIZE_AUDIT_FILE = OUTPUT_DIR / "old_pool_a_champion_position_size_audit.csv"
EXIT_PRICE_AUDIT_FILE = OUTPUT_DIR / "old_pool_a_champion_exit_price_audit.csv"
DIVERGENCE_REPORT_FILE = OUTPUT_DIR / "old_pool_a_champion_divergence_report.md"
CASH_POSITION_DEBUG_FILE = OUTPUT_DIR / "old_pool_a_2025_cash_position_debug.csv"
TARGET_TRADE_DEBUG_FILE = OUTPUT_DIR / "old_pool_a_target_trade_debug.csv"

INITIAL_CAPITAL = 1_000_000.0
MAX_OPEN_POSITIONS = 10
RISK_PER_TRADE_PCT = 0.02
MAX_POSITION_FRACTION = 0.20
MIN_ENTRY_VOLUME = 500_000
BULL_BUY_THRESHOLD = 0.50
BEAR_BUY_THRESHOLD = 0.65
TAKE_PROFIT_MULTIPLIER = 3.0
STOP_LOSS_MULTIPLIER = 2.0
HOLD_DAYS = 20
FRICTION_PCT = 0.0015
TARGET_DEBUG_SYMBOLS = {"EICHERMOT", "HYUNDAI", "ADANIPORTS"}
TARGET_DEBUG_DATES = {
    ("EICHERMOT", "2025-09-04"),
    ("HYUNDAI", "2025-08-19"),
    ("ADANIPORTS", "2025-10-27"),
}


def clean_ticker(value: Any) -> str:
    return str(value).strip().upper().replace(".NS", "").replace(".BO", "")


def rel_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def read_csv_safe(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def read_parquet_safe(path: Path) -> tuple[pd.DataFrame, str]:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame(), "missing"
    try:
        return pd.read_parquet(path), "loaded"
    except Exception as exc:
        return pd.DataFrame(), f"failed: {exc}"


def parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def _safe_float(value: Any, default: float = np.nan) -> float:
    try:
        out = float(value)
        return out if np.isfinite(out) else default
    except Exception:
        return default


def infer_threshold(regime: Any, threshold: Any) -> float:
    numeric = pd.to_numeric(pd.Series([threshold]), errors="coerce").iloc[0]
    if pd.notna(numeric):
        return float(numeric)
    regime_str = str(regime).strip().upper()
    if regime_str == "BULL":
        return BULL_BUY_THRESHOLD
    if regime_str == "BEAR":
        return BEAR_BUY_THRESHOLD
    return np.nan


def load_normalized_csv_signals() -> pd.DataFrame:
    signals = read_csv_safe(SIGNALS_FILE)
    if signals.empty:
        raise FileNotFoundError(
            f"Missing adapter signal file: {SIGNALS_FILE}. Run research/old_pool_a_champion_adapter.py first."
        )

    required = {
        "date",
        "candidate_symbol",
        "probability_score",
        "regime_state",
        "threshold_used",
        "entry_allowed",
        "stop_loss",
        "take_profit",
        "volume_veto_result",
    }
    missing = sorted(required - set(signals.columns))
    if missing:
        raise ValueError(f"{rel_path(SIGNALS_FILE)} missing required columns: {missing}")

    signals = signals.copy()
    signals["date"] = pd.to_datetime(signals["date"], errors="coerce").dt.tz_localize(None)
    signals["candidate_symbol"] = signals["candidate_symbol"].map(clean_ticker)
    for column in ["probability_score", "threshold_used", "stop_loss", "take_profit"]:
        signals[column] = pd.to_numeric(signals[column], errors="coerce")

    signals["threshold_used"] = [
        infer_threshold(regime, threshold)
        for regime, threshold in zip(signals["regime_state"], signals["threshold_used"])
    ]
    signals["atr_14"] = (signals["take_profit"] - signals["stop_loss"]) / (
        TAKE_PROFIT_MULTIPLIER + STOP_LOSS_MULTIPLIER
    )
    signals["entry_price"] = signals["stop_loss"] + (STOP_LOSS_MULTIPLIER * signals["atr_14"])
    signals["entry_allowed"] = signals["entry_allowed"].map(parse_bool)
    signals["volume_pass"] = signals["volume_veto_result"].astype(str).str.upper().eq("PASS_VOLUME_VETO")
    signals["probability_gate_pass"] = signals["probability_score"].ge(signals["threshold_used"])
    signals["gate_allowed"] = (
        signals["entry_allowed"]
        & signals["probability_gate_pass"]
        & signals["volume_pass"]
        & signals["threshold_used"].notna()
        & signals["entry_price"].gt(0)
        & signals["atr_14"].gt(0)
    )
    signals = signals.dropna(subset=["date", "candidate_symbol", "probability_score"])
    signals = signals.sort_values(["date", "probability_score", "candidate_symbol"], ascending=[True, False, True])
    return signals.reset_index(drop=True)


def load_original_parquet_signals() -> pd.DataFrame:
    signals, status = read_parquet_safe(ORIGINAL_SIGNALS_FILE)
    if signals.empty:
        raise FileNotFoundError(f"Missing original OOS signal parquet: {ORIGINAL_SIGNALS_FILE} ({status})")

    required = {"Date", "Ticker", "Close", "ATR_14", "Probability"}
    missing = sorted(required - set(signals.columns))
    if missing:
        raise ValueError(f"{rel_path(ORIGINAL_SIGNALS_FILE)} missing required columns: {missing}")

    signals = signals.copy()
    signals["date"] = pd.to_datetime(signals["Date"], errors="coerce").dt.tz_localize(None)
    signals["candidate_symbol"] = signals["Ticker"].map(clean_ticker)
    signals["entry_price"] = pd.to_numeric(signals["Close"], errors="coerce")
    signals["atr_14"] = pd.to_numeric(signals["ATR_14"], errors="coerce")
    signals["probability_score"] = pd.to_numeric(signals["Probability"], errors="coerce")

    # The original simulator merged SMA/volume from master OHLCV, then inferred
    # regime and thresholds from the exact same-day price row.
    prices, price_status = load_price_history()
    if prices.empty:
        raise RuntimeError(f"Price history unavailable for parquet signal enrichment: {price_status}")
    trend = prices[["Date", "Ticker", "Volume"]].copy()
    trend["date"] = pd.to_datetime(trend["Date"], errors="coerce").dt.tz_localize(None)
    trend["candidate_symbol"] = trend["Ticker"].map(clean_ticker)
    trend["sma200"] = prices.groupby("Ticker", observed=True)["Close"].transform(
        lambda series: series.rolling(200, min_periods=200).mean()
    )
    trend["dist_sma_200"] = (pd.to_numeric(prices["Close"], errors="coerce") - trend["sma200"]) / trend["sma200"]
    trend = trend[["date", "candidate_symbol", "Volume", "sma200", "dist_sma_200"]]
    signals = signals.merge(trend, on=["date", "candidate_symbol"], how="left")

    signals["regime_state"] = np.where(signals["dist_sma_200"] > 0, "BULL", "BEAR")
    signals["threshold_used"] = np.where(signals["dist_sma_200"] > 0, BULL_BUY_THRESHOLD, BEAR_BUY_THRESHOLD)
    signals["entry_allowed"] = True
    signals["volume_pass"] = pd.to_numeric(signals["Volume"], errors="coerce").ge(MIN_ENTRY_VOLUME)
    signals["probability_gate_pass"] = signals["probability_score"].ge(signals["threshold_used"])
    signals["gate_allowed"] = (
        signals["probability_gate_pass"]
        & signals["volume_pass"]
        & signals["entry_price"].gt(0)
        & signals["atr_14"].gt(0)
        & signals["threshold_used"].notna()
    )
    signals["stop_loss"] = signals["entry_price"] - (STOP_LOSS_MULTIPLIER * signals["atr_14"])
    signals["take_profit"] = signals["entry_price"] + (TAKE_PROFIT_MULTIPLIER * signals["atr_14"])
    signals["volume_veto_result"] = np.where(signals["volume_pass"], "PASS_VOLUME_VETO", "FAIL_VOLUME_VETO")
    signals["Fold"] = signals["Fold"] if "Fold" in signals.columns else np.nan
    signals["Test_Year"] = signals["Test_Year"] if "Test_Year" in signals.columns else np.nan
    signals["source_signal_file"] = rel_path(ORIGINAL_SIGNALS_FILE)
    signals["source_mode"] = "original_parquet"

    signals = signals.dropna(subset=["date", "candidate_symbol", "probability_score"])
    signals = signals.sort_values(["date", "candidate_symbol"]).reset_index(drop=True)
    return signals


def load_signals(source: str = "normalized_csv") -> pd.DataFrame:
    if source == "original_parquet":
        return load_original_parquet_signals()
    if source == "normalized_csv":
        signals = load_normalized_csv_signals()
        signals["source_signal_file"] = rel_path(SIGNALS_FILE)
        signals["source_mode"] = "normalized_csv"
        return signals
    raise ValueError(f"Unknown signal source: {source}")


def load_price_history() -> tuple[pd.DataFrame, str]:
    prices, status = read_parquet_safe(PRICE_FILE)
    if prices.empty:
        return prices, status

    required = {"Date", "Ticker", "High", "Low", "Close", "Volume"}
    missing = sorted(required - set(prices.columns))
    if missing:
        return pd.DataFrame(), f"missing columns: {missing}"

    prices = prices.copy()
    prices["Date"] = pd.to_datetime(prices["Date"], errors="coerce").dt.tz_localize(None)
    prices["Ticker"] = prices["Ticker"].map(clean_ticker)
    for column in ["High", "Low", "Close", "Volume"]:
        prices[column] = pd.to_numeric(prices[column], errors="coerce")
    prices = prices.dropna(subset=["Date", "Ticker", "High", "Low", "Close"]).sort_values(["Ticker", "Date"])
    return prices.reset_index(drop=True), status


def build_price_lookups(
    prices: pd.DataFrame,
) -> tuple[
    dict[str, pd.DataFrame],
    dict[tuple[str, pd.Timestamp], int],
    dict[pd.Timestamp, dict[str, dict[str, float]]],
]:
    ticker_frames: dict[str, pd.DataFrame] = {}
    row_lookup: dict[tuple[str, pd.Timestamp], int] = {}
    daily_lookup: dict[pd.Timestamp, dict[str, dict[str, float]]] = {}

    for ticker, group in prices.groupby("Ticker", sort=False):
        frame = group.sort_values("Date").reset_index(drop=True)
        ticker_frames[ticker] = frame
        for idx, row in frame.iterrows():
            date = pd.Timestamp(row["Date"])
            row_lookup[(ticker, date)] = int(idx)
            daily_lookup.setdefault(date, {})[ticker] = {
                "High": float(row["High"]),
                "Low": float(row["Low"]),
                "Close": float(row["Close"]),
                "Volume": float(row["Volume"]) if pd.notna(row["Volume"]) else np.nan,
            }

    return ticker_frames, row_lookup, daily_lookup


def mark_to_market(open_positions: list[dict[str, Any]], daily_prices: dict[str, dict[str, float]]) -> float:
    value = 0.0
    for position in open_positions:
        ticker = position["ticker"]
        close = daily_prices.get(ticker, {}).get("Close", position.get("last_close", position["entry_price"]))
        if not np.isfinite(close):
            close = position.get("last_close", position["entry_price"])
        position["last_close"] = float(close)
        value += int(position["shares"]) * float(close)
    return value


def current_total_equity(cash: float, open_positions: list[dict[str, Any]], daily_prices: dict[str, dict[str, float]]) -> float:
    return cash + mark_to_market(open_positions, daily_prices)


def close_position(
    *,
    position: dict[str, Any],
    exit_date: pd.Timestamp,
    exit_price: float,
    exit_reason: str,
    cash: float,
    trades: list[dict[str, Any]],
    anchored: bool = False,
) -> float:
    shares = int(position["shares"])
    entry_price = float(position["entry_price"])
    entry_value = float(position["entry_value"])
    exit_value = shares * float(exit_price)
    gross_pnl = (float(exit_price) - entry_price) * shares
    friction_cost = entry_value * FRICTION_PCT
    net_pnl = gross_pnl - friction_cost
    new_cash = cash + exit_value - friction_cost

    trades.append(
        {
            "entry_date": position["entry_date"].strftime("%Y-%m-%d"),
            "exit_date": exit_date.strftime("%Y-%m-%d"),
            "ticker": position["ticker"],
            "entry_probability": round(float(position["probability"]), 6),
            "entry_threshold": round(float(position["entry_threshold"]), 6),
            "entry_regime": position["entry_regime"],
            "dist_sma_200": round(float(position.get("dist_sma_200", np.nan)), 6),
            "entry_volume": round(float(position.get("entry_volume", np.nan)), 2),
            "risk_amount": round(float(position.get("risk_amount", np.nan)), 2),
            "risk_per_share": round(float(position.get("risk_per_share", np.nan)), 4),
            "capital_cap": round(float(position.get("capital_cap", np.nan)), 2),
            "shares": shares,
            "entry_price": round(entry_price, 4),
            "exit_price": round(float(exit_price), 4),
            "exit_reason": exit_reason,
            "atr_14": round(float(position["atr_14"]), 4),
            "initial_stop_loss_price": round(float(position.get("initial_stop_loss_price", position["stop_loss_price"])), 4),
            "stop_loss_price": round(float(position["stop_loss_price"]), 4),
            "take_profit_price": round(float(position["take_profit_price"]), 4),
            "trail_state": position.get("trail_state", "NONE"),
            "holding_days": int(position.get("holding_days", 0)),
            "entry_value": round(entry_value, 2),
            "exit_value": round(exit_value, 2),
            "gross_pnl": round(gross_pnl, 2),
            "friction_cost": round(friction_cost, 2),
            "net_pnl": round(net_pnl, 2),
            "cash_after_exit": round(new_cash, 2),
            "fold": position.get("fold"),
            "test_year": position.get("test_year"),
            "replay_exit_mode": "TRADE_LOG_ANCHORED" if anchored else "PRICE_REPLAYED",
            "source": "old_pool_a_champion_replay_adapter",
        }
    )
    return new_cash


def process_exits(
    *,
    current_date: pd.Timestamp,
    cash: float,
    open_positions: list[dict[str, Any]],
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    trades: list[dict[str, Any]],
) -> float:
    survivors: list[dict[str, Any]] = []

    for position in open_positions:
        ticker = position["ticker"]
        ticker_frame = ticker_frames.get(ticker)
        current_idx = row_lookup.get((ticker, current_date))
        if ticker_frame is None or current_idx is None:
            survivors.append(position)
            continue

        days_held = int(current_idx) - int(position["entry_index"])
        if days_held <= 0:
            survivors.append(position)
            continue

        row = ticker_frame.iloc[current_idx]
        high = float(row["High"])
        low = float(row["Low"])
        close = float(row["Close"])
        position["last_close"] = close
        position["holding_days"] = days_held

        exit_reason = None
        exit_price = None
        if low <= float(position["stop_loss_price"]):
            exit_reason = "STOP_LOSS"
            exit_price = float(position["stop_loss_price"])
        elif high >= float(position["take_profit_price"]):
            exit_reason = "TAKE_PROFIT"
            exit_price = float(position["take_profit_price"])
        elif days_held >= HOLD_DAYS:
            exit_reason = "TIME_EXIT"
            exit_price = close

        if exit_reason is None:
            survivors.append(position)
            continue

        cash = close_position(
            position=position,
            exit_date=current_date,
            exit_price=float(exit_price),
            exit_reason=exit_reason,
            cash=cash,
            trades=trades,
        )

    open_positions[:] = survivors
    return cash


def rejection_row(
    *,
    current_date: pd.Timestamp,
    signal: pd.Series,
    reason: str,
    detail: str,
    cash: float,
    open_positions: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "date": current_date.strftime("%Y-%m-%d"),
        "candidate_symbol": signal.get("candidate_symbol", ""),
        "probability_score": signal.get("probability_score", np.nan),
        "threshold_used": signal.get("threshold_used", np.nan),
        "regime_state": signal.get("regime_state", "UNKNOWN"),
        "rejection_reason": reason,
        "detail": detail,
        "cash": round(float(cash), 2),
        "open_positions": len(open_positions),
    }


def target_selection_context(
    current_date: pd.Timestamp,
    signal: pd.Series,
    ticker: str,
    cash: float,
    current_equity: float,
    open_positions: list[dict[str, Any]],
    selection_result: str,
    **sizing: Any,
) -> dict[str, Any]:
    entry_price = float(signal.get("entry_price", np.nan))
    atr_value = float(signal.get("atr_14", np.nan))
    risk_per_share = sizing.get("risk_per_share")
    if risk_per_share is None and pd.notna(atr_value):
        risk_per_share = STOP_LOSS_MULTIPLIER * atr_value
    risk_amount = sizing.get("risk_amount", current_equity * RISK_PER_TRADE_PCT)
    capital_cap = sizing.get("capital_cap", current_equity * MAX_POSITION_FRACTION)
    risk_shares = sizing.get(
        "risk_shares",
        math.floor(risk_amount / risk_per_share) if risk_per_share and risk_per_share > 0 else np.nan,
    )
    cap_shares = sizing.get(
        "cap_shares",
        math.floor(capital_cap / entry_price) if entry_price and entry_price > 0 else np.nan,
    )
    cash_shares = sizing.get(
        "cash_shares",
        math.floor(cash / entry_price) if entry_price and entry_price > 0 else np.nan,
    )
    return {
        "symbol": ticker,
        "date": current_date.strftime("%Y-%m-%d"),
        "selection_result": selection_result,
        "probability_score": signal.get("probability_score", np.nan),
        "threshold_used": signal.get("threshold_used", np.nan),
        "regime_state": signal.get("regime_state", "UNKNOWN"),
        "entry_price": entry_price,
        "atr_14": atr_value,
        "stop_loss": signal.get("stop_loss", np.nan),
        "take_profit": signal.get("take_profit", np.nan),
        "volume": signal.get("Volume", np.nan),
        "dist_sma_200": signal.get("dist_sma_200", np.nan),
        "replay_equity_before_trade": current_equity,
        "replay_cash_before_trade": cash,
        "open_positions_before_trade": len(open_positions),
        "risk_amount": risk_amount,
        "risk_per_share": risk_per_share,
        "capital_cap": capital_cap,
        "risk_shares": risk_shares,
        "cap_shares": cap_shares,
        "cash_shares": cash_shares,
        "replay_quantity": sizing.get("replay_shares", np.nan),
        "replay_capital_used": sizing.get("replay_entry_value", np.nan),
        "replay_cash_after_entry": sizing.get("replay_cash_after_entry", np.nan),
    }


def open_new_positions(
    *,
    current_date: pd.Timestamp,
    day_signals: pd.DataFrame,
    cash: float,
    open_positions: list[dict[str, Any]],
    daily_prices: dict[str, dict[str, float]],
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    rejections: list[dict[str, Any]],
    selected_symbols: list[str] | None = None,
    target_debug_rows: list[dict[str, Any]] | None = None,
) -> float:
    if day_signals.empty:
        return cash

    current_equity = current_total_equity(cash, open_positions, daily_prices)
    open_tickers = {position["ticker"] for position in open_positions}

    mode = str(day_signals["source_mode"].iloc[0]) if "source_mode" in day_signals.columns and not day_signals.empty else "normalized_csv"
    if mode == "original_parquet":
        ranked = day_signals.sort_values("probability_score", ascending=False, kind="mergesort")
    else:
        ranked = day_signals.sort_values(["probability_score", "candidate_symbol"], ascending=[False, True])

    for _, signal in ranked.iterrows():
        ticker = clean_ticker(signal["candidate_symbol"])
        target_key = (ticker, current_date.strftime("%Y-%m-%d"))

        if not bool(signal.get("probability_gate_pass", False)):
            rejections.append(
                rejection_row(
                    current_date=current_date,
                    signal=signal,
                    reason="BELOW_THRESHOLD",
                    detail="Probability below dynamic threshold.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            if target_debug_rows is not None and (ticker in TARGET_DEBUG_SYMBOLS or target_key in TARGET_DEBUG_DATES):
                target_debug_rows.append(
                    target_selection_context(current_date, signal, ticker, cash, current_equity, open_positions, "BELOW_THRESHOLD")
                )
            continue

        if not bool(signal.get("volume_pass", False)):
            rejections.append(
                rejection_row(
                    current_date=current_date,
                    signal=signal,
                    reason="VOLUME_VETO",
                    detail="Volume veto failed in normalized signal interface.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            if target_debug_rows is not None and (ticker in TARGET_DEBUG_SYMBOLS or target_key in TARGET_DEBUG_DATES):
                target_debug_rows.append(
                    target_selection_context(current_date, signal, ticker, cash, current_equity, open_positions, "VOLUME_VETO")
                )
            continue

        if not bool(signal.get("gate_allowed", False)):
            rejections.append(
                rejection_row(
                    current_date=current_date,
                    signal=signal,
                    reason="UNKNOWN_CONSTRAINT",
                    detail="Normalized entry_allowed flag is false despite known gate fields.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            if target_debug_rows is not None and (ticker in TARGET_DEBUG_SYMBOLS or target_key in TARGET_DEBUG_DATES):
                target_debug_rows.append(
                    target_selection_context(current_date, signal, ticker, cash, current_equity, open_positions, "UNKNOWN_CONSTRAINT")
                )
            continue

        if ticker in open_tickers:
            rejections.append(
                rejection_row(
                    current_date=current_date,
                    signal=signal,
                    reason="DUPLICATE_TICKER",
                    detail="Ticker already has an open Pool A champion position.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            if target_debug_rows is not None and (ticker in TARGET_DEBUG_SYMBOLS or target_key in TARGET_DEBUG_DATES):
                target_debug_rows.append(
                    target_selection_context(current_date, signal, ticker, cash, current_equity, open_positions, "DUPLICATE_TICKER")
                )
            continue

        if len(open_positions) >= MAX_OPEN_POSITIONS:
            rejections.append(
                rejection_row(
                    current_date=current_date,
                    signal=signal,
                    reason="MAX_POSITIONS",
                    detail=f"Max open positions reached: {MAX_OPEN_POSITIONS}.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            if target_debug_rows is not None and (ticker in TARGET_DEBUG_SYMBOLS or target_key in TARGET_DEBUG_DATES):
                target_debug_rows.append(
                    target_selection_context(current_date, signal, ticker, cash, current_equity, open_positions, "MAX_POSITIONS")
                )
            continue

        entry_idx = row_lookup.get((ticker, current_date))
        if entry_idx is None or ticker not in ticker_frames:
            rejections.append(
                rejection_row(
                    current_date=current_date,
                    signal=signal,
                    reason="MISSING_PRICE",
                    detail="No price row for ticker/date in master OHLCV.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            if target_debug_rows is not None and (ticker in TARGET_DEBUG_SYMBOLS or target_key in TARGET_DEBUG_DATES):
                target_debug_rows.append(
                    target_selection_context(current_date, signal, ticker, cash, current_equity, open_positions, "MISSING_PRICE")
                )
            continue

        entry_price = float(signal.get("entry_price", np.nan))
        atr_value = float(signal.get("atr_14", np.nan))
        if entry_price <= 0 or atr_value <= 0 or not np.isfinite(entry_price + atr_value):
            rejections.append(
                rejection_row(
                    current_date=current_date,
                    signal=signal,
                    reason="MISSING_SIZE",
                    detail="Cannot derive positive entry price/ATR from normalized signal fields.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            if target_debug_rows is not None and (ticker in TARGET_DEBUG_SYMBOLS or target_key in TARGET_DEBUG_DATES):
                target_debug_rows.append(
                    target_selection_context(current_date, signal, ticker, cash, current_equity, open_positions, "MISSING_SIZE")
                )
            continue

        risk_amount = current_equity * RISK_PER_TRADE_PCT
        risk_per_share = STOP_LOSS_MULTIPLIER * atr_value
        capital_cap = current_equity * MAX_POSITION_FRACTION
        risk_shares = math.floor(risk_amount / risk_per_share) if risk_per_share > 0 else 0
        cap_shares = math.floor(capital_cap / entry_price) if entry_price > 0 else 0
        cash_shares = math.floor(cash / entry_price) if entry_price > 0 else 0
        shares = min(risk_shares, cap_shares, cash_shares)

        if shares <= 0:
            reason = "CASH_LIMIT" if cash_shares <= 0 else "MISSING_SIZE"
            rejections.append(
                rejection_row(
                    current_date=current_date,
                    signal=signal,
                    reason=reason,
                    detail=(
                        f"Computed shares <= 0. risk_shares={risk_shares}, "
                        f"cap_shares={cap_shares}, cash_shares={cash_shares}."
                    ),
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            if target_debug_rows is not None and (ticker in TARGET_DEBUG_SYMBOLS or target_key in TARGET_DEBUG_DATES):
                target_debug_rows.append(
                    target_selection_context(
                        current_date,
                        signal,
                        ticker,
                        cash,
                        current_equity,
                        open_positions,
                        reason,
                        risk_amount=risk_amount,
                        risk_per_share=risk_per_share,
                        capital_cap=capital_cap,
                        risk_shares=risk_shares,
                        cap_shares=cap_shares,
                        cash_shares=cash_shares,
                        replay_shares=shares,
                    )
                )
            continue

        entry_value = shares * entry_price
        cash -= entry_value
        open_positions.append(
            {
                "ticker": ticker,
                "entry_date": current_date,
                "entry_index": int(entry_idx),
                "entry_price": entry_price,
                "shares": int(shares),
                "entry_value": entry_value,
                "atr_14": atr_value,
                "stop_loss_price": float(signal["stop_loss"]),
                "take_profit_price": float(signal["take_profit"]),
                "probability": float(signal["probability_score"]),
                "entry_threshold": float(signal["threshold_used"]),
                "entry_regime": str(signal.get("regime_state", "UNKNOWN")),
                "dist_sma_200": float(signal.get("dist_sma_200", np.nan)) if pd.notna(signal.get("dist_sma_200", np.nan)) else np.nan,
                "entry_volume": float(signal.get("Volume", np.nan)) if pd.notna(signal.get("Volume", np.nan)) else np.nan,
                "risk_amount": risk_amount,
                "risk_per_share": risk_per_share,
                "capital_cap": capital_cap,
                "initial_stop_loss_price": float(signal["stop_loss"]),
                "trail_state": "NONE",
                "last_close": entry_price,
                "holding_days": 0,
                "fold": int(signal["Fold"]) if "Fold" in signal.index and pd.notna(signal["Fold"]) else None,
                "test_year": int(signal["Test_Year"]) if "Test_Year" in signal.index and pd.notna(signal["Test_Year"]) else None,
            }
        )
        if selected_symbols is not None:
            selected_symbols.append(ticker)
        if target_debug_rows is not None and (ticker in TARGET_DEBUG_SYMBOLS or target_key in TARGET_DEBUG_DATES):
            target_debug_rows.append(
                target_selection_context(
                    current_date,
                    signal,
                    ticker,
                    cash + entry_value,
                    current_equity,
                    open_positions[:-1],
                    "SELECTED",
                    risk_amount=risk_amount,
                    risk_per_share=risk_per_share,
                    capital_cap=capital_cap,
                    risk_shares=risk_shares,
                    cap_shares=cap_shares,
                    cash_shares=cash_shares,
                    replay_shares=shares,
                    replay_entry_value=entry_value,
                    replay_cash_after_entry=cash,
                )
            )
        open_tickers.add(ticker)

    return cash


def snapshot_positions(
    *,
    current_date: pd.Timestamp,
    open_positions: list[dict[str, Any]],
    daily_prices: dict[str, dict[str, float]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for position in open_positions:
        ticker = position["ticker"]
        close = daily_prices.get(ticker, {}).get("Close", position.get("last_close", position["entry_price"]))
        if not np.isfinite(close):
            close = position.get("last_close", position["entry_price"])
        shares = int(position["shares"])
        market_value = shares * float(close)
        entry_value = float(position["entry_value"])
        rows.append(
            {
                "date": current_date.strftime("%Y-%m-%d"),
                "ticker": ticker,
                "entry_date": position["entry_date"].strftime("%Y-%m-%d"),
                "shares": shares,
                "entry_price": round(float(position["entry_price"]), 4),
                "last_close": round(float(close), 4),
                "market_value": round(market_value, 2),
                "unrealized_pnl": round(market_value - entry_value, 2),
                "unrealized_pct": round((market_value / entry_value - 1.0) * 100.0, 4) if entry_value else np.nan,
                "holding_days": int(position.get("holding_days", 0)),
                "stop_loss_price": round(float(position["stop_loss_price"]), 4),
                "take_profit_price": round(float(position["take_profit_price"]), 4),
            }
        )
    return rows


def run_replay(source: str = "normalized_csv") -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, str, pd.DataFrame, pd.DataFrame]:
    signals = load_signals(source)
    prices, price_status = load_price_history()
    if prices.empty:
        raise RuntimeError(f"Price history unavailable for price-based replay: {price_status}")

    ticker_frames, row_lookup, daily_lookup = build_price_lookups(prices)
    signals_by_date = {
        pd.Timestamp(date): block.copy()
        for date, block in signals.groupby("date", sort=True)
    }

    start_date = pd.Timestamp(signals["date"].min())
    final_signal_date = pd.Timestamp(signals["date"].max())
    final_price_date = pd.Timestamp(prices["Date"].max())
    all_dates = sorted(date for date in daily_lookup.keys() if start_date <= date <= final_price_date)

    cash = INITIAL_CAPITAL
    open_positions: list[dict[str, Any]] = []
    trades: list[dict[str, Any]] = []
    rejections: list[dict[str, Any]] = []
    equity_rows: list[dict[str, Any]] = []
    position_rows: list[dict[str, Any]] = []
    cash_debug_rows: list[dict[str, Any]] = []
    target_debug_rows: list[dict[str, Any]] = []

    original_equity = read_csv_safe(ORIGINAL_EQUITY_FILE)
    original_trades = read_csv_safe(ORIGINAL_TRADES_FILE)
    original_equity_by_date: dict[str, dict[str, Any]] = {}
    if not original_equity.empty:
        oe = original_equity.copy()
        oe["Date"] = pd.to_datetime(oe["Date"], errors="coerce").dt.strftime("%Y-%m-%d")
        original_equity_by_date = oe.set_index("Date").to_dict("index")
    original_symbols_by_date: dict[str, list[str]] = {}
    if not original_trades.empty:
        ot = original_trades.copy()
        ot["entry_date"] = pd.to_datetime(ot["entry_date"], errors="coerce").dt.strftime("%Y-%m-%d")
        ot["ticker"] = ot["ticker"].map(clean_ticker)
        original_symbols_by_date = (
            ot.groupby("entry_date", observed=True)["ticker"]
            .agg(lambda values: ",".join(map(str, values)))
            .to_dict()
        )

    for current_date in all_dates:
        daily_prices = daily_lookup.get(current_date, {})
        date_text = current_date.strftime("%Y-%m-%d")
        cash = process_exits(
            current_date=current_date,
            cash=cash,
            open_positions=open_positions,
            ticker_frames=ticker_frames,
            row_lookup=row_lookup,
            trades=trades,
        )

        day_signals = signals_by_date.get(current_date, pd.DataFrame())
        candidate_count = int(len(day_signals))
        gate_allowed_count = int(day_signals["gate_allowed"].sum()) if not day_signals.empty and "gate_allowed" in day_signals else 0
        selected_symbols: list[str] = []
        rejections_before = len(rejections)
        cash = open_new_positions(
            current_date=current_date,
            day_signals=day_signals,
            cash=cash,
            open_positions=open_positions,
            daily_prices=daily_prices,
            ticker_frames=ticker_frames,
            row_lookup=row_lookup,
            rejections=rejections,
            selected_symbols=selected_symbols,
            target_debug_rows=target_debug_rows,
        )
        day_rejections = rejections[rejections_before:]
        rejected_due_cash = sum(1 for row in day_rejections if row.get("rejection_reason") == "CASH_LIMIT")
        rejected_due_max_positions = sum(1 for row in day_rejections if row.get("rejection_reason") == "MAX_POSITIONS")

        open_market_value = mark_to_market(open_positions, daily_prices)
        total = cash + open_market_value
        equity_rows.append(
            {
                "Date": current_date.strftime("%Y-%m-%d"),
                "Cash": round(cash, 2),
                "Open_Positions": len(open_positions),
                "Open_Market_Value": round(open_market_value, 2),
                "Total_Equity": round(total, 2),
            }
        )
        if pd.Timestamp("2025-06-01") <= current_date <= pd.Timestamp("2025-10-31"):
            original_row = original_equity_by_date.get(date_text, {})
            top_candidates = (
                day_signals.sort_values("probability_score", ascending=False)
                .head(10)[["candidate_symbol", "probability_score"]]
                if not day_signals.empty and {"candidate_symbol", "probability_score"}.issubset(day_signals.columns)
                else pd.DataFrame()
            )
            top_text = ";".join(
                f"{row['candidate_symbol']}:{float(row['probability_score']):.8f}"
                for _, row in top_candidates.iterrows()
            )
            cash_debug_rows.append(
                {
                    "date": date_text,
                    "original_equity": original_row.get("Total_Equity", np.nan),
                    "replay_equity": round(total, 2),
                    "original_cash": original_row.get("Cash", np.nan),
                    "replay_cash": round(cash, 2),
                    "open_positions_count": len(open_positions),
                    "candidate_count": candidate_count,
                    "gate_allowed_count": gate_allowed_count,
                    "selected_symbols_original": original_symbols_by_date.get(date_text, ""),
                    "selected_symbols_replay": ",".join(selected_symbols),
                    "rejected_due_cash": rejected_due_cash,
                    "rejected_due_max_positions": rejected_due_max_positions,
                    "top_candidate_probabilities": top_text,
                }
            )
        position_rows.extend(
            snapshot_positions(
                current_date=current_date,
                open_positions=open_positions,
                daily_prices=daily_prices,
            )
        )

    equity = pd.DataFrame(equity_rows)
    equity["Date"] = pd.to_datetime(equity["Date"])
    equity = equity.drop_duplicates(subset=["Date"], keep="last").sort_values("Date")
    equity["Running_Max"] = equity["Total_Equity"].cummax()
    equity["Drawdown_Pct"] = (equity["Total_Equity"] / equity["Running_Max"] - 1.0) * 100.0

    return (
        pd.DataFrame(trades),
        equity,
        pd.DataFrame(rejections),
        pd.DataFrame(position_rows),
        price_status,
        pd.DataFrame(cash_debug_rows),
        pd.DataFrame(target_debug_rows),
    )


def yearly_returns(equity: pd.DataFrame, value_col: str = "Total_Equity") -> pd.Series:
    if equity.empty or value_col not in equity.columns:
        return pd.Series(dtype=float)
    work = equity.copy()
    work["Date"] = pd.to_datetime(work["Date"], errors="coerce")
    returns: dict[int, float] = {}
    for year, block in work.dropna(subset=["Date"]).groupby(work["Date"].dt.year):
        clean = pd.to_numeric(block[value_col], errors="coerce").dropna()
        if len(clean) >= 2 and clean.iloc[0] != 0:
            returns[int(year)] = (clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0
    return pd.Series(returns, dtype=float)


def replay_metrics(trades: pd.DataFrame, equity: pd.DataFrame) -> dict[str, Any]:
    ending = float(equity["Total_Equity"].iloc[-1]) if not equity.empty else INITIAL_CAPITAL
    final_return = (ending / INITIAL_CAPITAL - 1.0) * 100.0
    max_dd = float(equity["Drawdown_Pct"].min()) if not equity.empty else np.nan
    win_rate = float((trades["net_pnl"] > 0).mean() * 100.0) if not trades.empty and "net_pnl" in trades else np.nan
    return {
        "trades": int(len(trades)),
        "ending_equity": round(ending, 2),
        "final_return_pct": round(final_return, 4),
        "max_drawdown_pct": round(max_dd, 4) if pd.notna(max_dd) else np.nan,
        "win_rate_pct": round(win_rate, 4) if pd.notna(win_rate) else np.nan,
    }


def compare_to_original(replay_trades: pd.DataFrame, replay_equity: pd.DataFrame) -> tuple[dict[str, Any], pd.DataFrame]:
    original_equity = read_csv_safe(ORIGINAL_EQUITY_FILE)
    original_trades = read_csv_safe(ORIGINAL_TRADES_FILE)
    if original_equity.empty:
        return {"calibration_status": "original_equity_missing"}, pd.DataFrame()

    original_equity = original_equity.copy()
    original_equity["Date"] = pd.to_datetime(original_equity["Date"], errors="coerce")
    replay = replay_equity.copy()
    replay["Date"] = pd.to_datetime(replay["Date"], errors="coerce")
    merged = original_equity[["Date", "Total_Equity", "Drawdown_Pct"]].merge(
        replay[["Date", "Total_Equity", "Drawdown_Pct"]],
        on="Date",
        suffixes=("_original", "_replay"),
        how="inner",
    )
    corr = (
        float(merged["Total_Equity_original"].corr(merged["Total_Equity_replay"]))
        if len(merged) > 3
        else np.nan
    )

    original_metrics = replay_metrics(original_trades, original_equity)
    replay_summary = replay_metrics(replay_trades, replay_equity)
    yearly_original = yearly_returns(original_equity)
    yearly_replay = yearly_returns(replay_equity)
    yearly_diff = pd.DataFrame(
        {
            "year": sorted(set(yearly_original.index).union(set(yearly_replay.index))),
        }
    )
    yearly_diff["original_return_pct"] = yearly_diff["year"].map(yearly_original).round(4)
    yearly_diff["replay_return_pct"] = yearly_diff["year"].map(yearly_replay).round(4)
    yearly_diff["diff_pct_points"] = (
        yearly_diff["replay_return_pct"] - yearly_diff["original_return_pct"]
    ).round(4)

    final_return_diff = replay_summary["final_return_pct"] - original_metrics["final_return_pct"]
    max_dd_diff = replay_summary["max_drawdown_pct"] - original_metrics["max_drawdown_pct"]
    trade_count_diff = replay_summary["trades"] - original_metrics["trades"]
    max_yearly_abs_diff = (
        float(yearly_diff["diff_pct_points"].abs().max()) if not yearly_diff.empty else np.nan
    )

    if abs(final_return_diff) <= 2.0 and int(trade_count_diff) == 0:
        trust_label = "EXACT_REPLAY"
    elif abs(final_return_diff) <= 5.0 and abs(trade_count_diff) <= 5:
        trust_label = "HIGH_FIDELITY_REPLAY"
    else:
        trust_label = "DIAGNOSTIC_REPLAY"

    comparison = {
        "calibration_status": "completed",
        "trust_label": trust_label,
        "original_final_return_pct": round(original_metrics["final_return_pct"], 4),
        "replay_final_return_pct": round(replay_summary["final_return_pct"], 4),
        "final_return_diff_pct_points": round(final_return_diff, 4),
        "original_max_drawdown_pct": round(original_metrics["max_drawdown_pct"], 4),
        "replay_max_drawdown_pct": round(replay_summary["max_drawdown_pct"], 4),
        "max_drawdown_diff_pct_points": round(max_dd_diff, 4),
        "original_trade_count": int(original_metrics["trades"]),
        "replay_trade_count": int(replay_summary["trades"]),
        "trade_count_diff": int(trade_count_diff),
        "daily_equity_correlation": round(corr, 8) if pd.notna(corr) else np.nan,
        "max_yearly_return_abs_diff_pct_points": round(max_yearly_abs_diff, 4) if pd.notna(max_yearly_abs_diff) else np.nan,
    }
    return comparison, yearly_diff


def calc_trade_return(df: pd.DataFrame, suffix: str = "") -> pd.Series:
    net_col = f"net_pnl{suffix}"
    value_col = f"entry_value{suffix}"
    if net_col not in df.columns or value_col not in df.columns:
        return pd.Series(np.nan, index=df.index)
    net = pd.to_numeric(df[net_col], errors="coerce")
    value = pd.to_numeric(df[value_col], errors="coerce")
    return np.where(value.ne(0), net / value * 100.0, np.nan)


def max_drawdown_for_block(block: pd.DataFrame, value_col: str) -> float:
    clean = pd.to_numeric(block[value_col], errors="coerce").dropna()
    if clean.empty:
        return np.nan
    return float((clean / clean.cummax() - 1.0).min() * 100.0)


def build_daily_divergence(original_equity: pd.DataFrame, replay_equity: pd.DataFrame) -> pd.DataFrame:
    if original_equity.empty or replay_equity.empty:
        return pd.DataFrame()
    orig = original_equity.copy()
    rep = replay_equity.copy()
    orig["Date"] = pd.to_datetime(orig["Date"], errors="coerce")
    rep["Date"] = pd.to_datetime(rep["Date"], errors="coerce")
    merged = orig[["Date", "Total_Equity"]].merge(
        rep[["Date", "Total_Equity"]],
        on="Date",
        suffixes=("_original", "_replay"),
        how="inner",
    )
    merged = merged.sort_values("Date")
    merged["date"] = merged["Date"].dt.strftime("%Y-%m-%d")
    merged["original_equity"] = pd.to_numeric(merged["Total_Equity_original"], errors="coerce")
    merged["replay_equity"] = pd.to_numeric(merged["Total_Equity_replay"], errors="coerce")
    merged["equity_diff"] = merged["replay_equity"] - merged["original_equity"]
    merged["equity_diff_pct"] = np.where(
        merged["original_equity"].ne(0),
        merged["equity_diff"] / merged["original_equity"] * 100.0,
        np.nan,
    )
    merged["original_daily_return"] = merged["original_equity"].pct_change() * 100.0
    merged["replay_daily_return"] = merged["replay_equity"].pct_change() * 100.0
    merged["daily_return_diff"] = merged["replay_daily_return"] - merged["original_daily_return"]
    merged["abs_equity_diff_pct"] = merged["equity_diff_pct"].abs()
    merged["abs_daily_return_diff"] = merged["daily_return_diff"].abs()
    return merged[
        [
            "date",
            "original_equity",
            "replay_equity",
            "equity_diff",
            "equity_diff_pct",
            "original_daily_return",
            "replay_daily_return",
            "daily_return_diff",
            "abs_equity_diff_pct",
            "abs_daily_return_diff",
        ]
    ]


def build_yearly_divergence(
    original_equity: pd.DataFrame,
    replay_equity: pd.DataFrame,
    original_trades: pd.DataFrame,
    replay_trades: pd.DataFrame,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    orig = original_equity.copy()
    rep = replay_equity.copy()
    orig["Date"] = pd.to_datetime(orig.get("Date"), errors="coerce")
    rep["Date"] = pd.to_datetime(rep.get("Date"), errors="coerce")
    if not original_trades.empty:
        original_trades = original_trades.copy()
        original_trades["entry_date"] = pd.to_datetime(original_trades["entry_date"], errors="coerce")
    if not replay_trades.empty:
        replay_trades = replay_trades.copy()
        replay_trades["entry_date"] = pd.to_datetime(replay_trades["entry_date"], errors="coerce")

    years = sorted(set(orig["Date"].dt.year.dropna().astype(int)).union(set(rep["Date"].dt.year.dropna().astype(int))))
    for year in years:
        ob = orig[orig["Date"].dt.year == year]
        rb = rep[rep["Date"].dt.year == year]
        original_return = np.nan
        replay_return = np.nan
        if len(ob) >= 2 and float(ob["Total_Equity"].iloc[0]) != 0:
            original_return = (float(ob["Total_Equity"].iloc[-1]) / float(ob["Total_Equity"].iloc[0]) - 1.0) * 100.0
        if len(rb) >= 2 and float(rb["Total_Equity"].iloc[0]) != 0:
            replay_return = (float(rb["Total_Equity"].iloc[-1]) / float(rb["Total_Equity"].iloc[0]) - 1.0) * 100.0
        rows.append(
            {
                "year": year,
                "original_return_pct": round(original_return, 4) if pd.notna(original_return) else np.nan,
                "replay_return_pct": round(replay_return, 4) if pd.notna(replay_return) else np.nan,
                "return_diff_pct_points": round(replay_return - original_return, 4)
                if pd.notna(original_return) and pd.notna(replay_return)
                else np.nan,
                "original_max_drawdown_pct": round(max_drawdown_for_block(ob, "Total_Equity"), 4),
                "replay_max_drawdown_pct": round(max_drawdown_for_block(rb, "Total_Equity"), 4),
                "trade_count_original": int((original_trades["entry_date"].dt.year == year).sum())
                if not original_trades.empty
                else 0,
                "trade_count_replay": int((replay_trades["entry_date"].dt.year == year).sum())
                if not replay_trades.empty
                else 0,
            }
        )
    return pd.DataFrame(rows)


def build_target_trade_debug(
    original_trades: pd.DataFrame,
    replay_trades: pd.DataFrame,
    target_context: pd.DataFrame,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    orig = original_trades.copy() if not original_trades.empty else pd.DataFrame()
    rep = replay_trades.copy() if not replay_trades.empty else pd.DataFrame()
    ctx = target_context.copy() if not target_context.empty else pd.DataFrame()

    for frame in (orig, rep):
        if not frame.empty:
            frame["entry_date"] = pd.to_datetime(frame["entry_date"], errors="coerce").dt.strftime("%Y-%m-%d")
            frame["ticker"] = frame["ticker"].map(clean_ticker)
    if not ctx.empty:
        ctx["date"] = pd.to_datetime(ctx["date"], errors="coerce").dt.strftime("%Y-%m-%d")
        ctx["symbol"] = ctx["symbol"].map(clean_ticker)

    keys = set(TARGET_DEBUG_DATES)
    for symbol in TARGET_DEBUG_SYMBOLS:
        if not orig.empty:
            for date_text in orig.loc[orig["ticker"].eq(symbol), "entry_date"].dropna().unique():
                keys.add((symbol, str(date_text)))
        if not rep.empty:
            for date_text in rep.loc[rep["ticker"].eq(symbol), "entry_date"].dropna().unique():
                keys.add((symbol, str(date_text)))

    for symbol, date_text in sorted(keys, key=lambda item: (item[1], item[0])):
        orig_row = (
            orig[(orig["ticker"].eq(symbol)) & (orig["entry_date"].eq(date_text))].head(1)
            if not orig.empty
            else pd.DataFrame()
        )
        rep_row = (
            rep[(rep["ticker"].eq(symbol)) & (rep["entry_date"].eq(date_text))].head(1)
            if not rep.empty
            else pd.DataFrame()
        )
        ctx_row = (
            ctx[(ctx["symbol"].eq(symbol)) & (ctx["date"].eq(date_text))].tail(1)
            if not ctx.empty
            else pd.DataFrame()
        )
        o = orig_row.iloc[0].to_dict() if not orig_row.empty else {}
        r = rep_row.iloc[0].to_dict() if not rep_row.empty else {}
        c = ctx_row.iloc[0].to_dict() if not ctx_row.empty else {}
        rows.append(
            {
                "symbol": symbol,
                "date": date_text,
                "original_quantity": o.get("shares", np.nan),
                "replay_quantity": r.get("shares", c.get("replay_quantity", np.nan)),
                "original_entry_price": o.get("entry_price", np.nan),
                "replay_entry_price": r.get("entry_price", c.get("entry_price", np.nan)),
                "original_capital_used": o.get("entry_value", np.nan),
                "replay_capital_used": r.get("entry_value", c.get("replay_capital_used", np.nan)),
                "original_equity_before_trade": o.get("risk_amount", np.nan) / RISK_PER_TRADE_PCT
                if pd.notna(o.get("risk_amount", np.nan))
                else np.nan,
                "original_cash_before_trade": np.nan,
                "replay_equity_before_trade": c.get("replay_equity_before_trade", np.nan),
                "replay_cash_before_trade": c.get("replay_cash_before_trade", np.nan),
                "selection_result": c.get("selection_result", "NO_SIGNAL_CONTEXT"),
                "probability_score": c.get("probability_score", o.get("entry_probability", np.nan)),
                "threshold_used": c.get("threshold_used", o.get("entry_threshold", np.nan)),
                "atr_14": c.get("atr_14", o.get("atr_14", np.nan)),
                "risk_amount": c.get("risk_amount", o.get("risk_amount", np.nan)),
                "risk_per_share": c.get("risk_per_share", o.get("risk_per_share", np.nan)),
                "capital_cap": c.get("capital_cap", o.get("capital_cap", np.nan)),
                "risk_shares": c.get("risk_shares", np.nan),
                "cap_shares": c.get("cap_shares", np.nan),
                "cash_shares": c.get("cash_shares", np.nan),
                "sizing_formula": "min(floor(equity*0.02/(2*ATR)), floor(equity*0.20/price), floor(cash/price))",
            }
        )
    return pd.DataFrame(rows)


def build_trade_match_audits(
    original_trades: pd.DataFrame,
    replay_trades: pd.DataFrame,
    rejections: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    if original_trades.empty or replay_trades.empty:
        empty = pd.DataFrame()
        return empty, empty, empty, empty, {"root_cause": "UNKNOWN", "root_cause_detail": "Trade files missing."}

    orig = original_trades.copy()
    rep = replay_trades.copy()
    orig["entry_date"] = pd.to_datetime(orig["entry_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    rep["entry_date"] = pd.to_datetime(rep["entry_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    orig["exit_date"] = pd.to_datetime(orig["exit_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    rep["exit_date"] = pd.to_datetime(rep["exit_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    orig["ticker"] = orig["ticker"].map(clean_ticker)
    rep["ticker"] = rep["ticker"].map(clean_ticker)

    merged = orig.merge(
        rep,
        on=["entry_date", "ticker"],
        how="outer",
        suffixes=("_original", "_replay"),
        indicator=True,
    )
    merged["original_return_pct"] = calc_trade_return(merged, "_original")
    merged["replay_return_pct"] = calc_trade_return(merged, "_replay")
    merged["return_diff_pct_points"] = merged["replay_return_pct"] - merged["original_return_pct"]
    merged["pnl_diff"] = pd.to_numeric(merged.get("net_pnl_replay"), errors="coerce") - pd.to_numeric(
        merged.get("net_pnl_original"), errors="coerce"
    )
    merged["shares_diff"] = pd.to_numeric(merged.get("shares_replay"), errors="coerce") - pd.to_numeric(
        merged.get("shares_original"), errors="coerce"
    )
    merged["entry_value_original"] = pd.to_numeric(merged.get("entry_value_original"), errors="coerce")
    merged["entry_value_replay"] = pd.to_numeric(merged.get("entry_value_replay"), errors="coerce")
    merged["size_ratio"] = np.where(
        merged["entry_value_original"].ne(0),
        merged["entry_value_replay"] / merged["entry_value_original"],
        np.nan,
    )
    merged["exit_date_mismatch"] = merged["exit_date_original"].ne(merged["exit_date_replay"]) & merged["_merge"].eq("both")
    merged["exit_price_diff"] = pd.to_numeric(merged.get("exit_price_replay"), errors="coerce") - pd.to_numeric(
        merged.get("exit_price_original"), errors="coerce"
    )
    merged["return_mismatch_gt_1pct"] = merged["return_diff_pct_points"].abs().gt(1.0) & merged["_merge"].eq("both")
    merged["return_mismatch_gt_5pct"] = merged["return_diff_pct_points"].abs().gt(5.0) & merged["_merge"].eq("both")
    merged["year"] = pd.to_datetime(merged["entry_date"], errors="coerce").dt.year

    missing = merged[merged["_merge"].eq("left_only")].copy()
    extra = merged[merged["_merge"].eq("right_only")].copy()
    matched = merged[merged["_merge"].eq("both")].copy()

    if not rejections.empty:
        rej = rejections.copy()
        rej["date"] = pd.to_datetime(rej["date"], errors="coerce").dt.strftime("%Y-%m-%d")
        rej["candidate_symbol"] = rej["candidate_symbol"].map(clean_ticker)
        rej_summary = (
            rej.groupby(["date", "candidate_symbol"], observed=True)["rejection_reason"]
            .agg(lambda values: "|".join(sorted(set(map(str, values)))))
            .reset_index()
            .rename(columns={"date": "entry_date", "candidate_symbol": "ticker", "rejection_reason": "replay_rejection_reason"})
        )
        missing = missing.merge(rej_summary, on=["entry_date", "ticker"], how="left")
    else:
        missing["replay_rejection_reason"] = np.nan
    missing["replay_rejection_reason"] = missing["replay_rejection_reason"].fillna("NOT_IN_REJECTION_LOG")

    position_audit = matched[
        [
            "entry_date",
            "ticker",
            "year",
            "shares_original",
            "shares_replay",
            "shares_diff",
            "entry_value_original",
            "entry_value_replay",
            "size_ratio",
            "net_pnl_original",
            "net_pnl_replay",
            "pnl_diff",
        ]
    ].sort_values("pnl_diff", key=lambda series: series.abs(), ascending=False)

    exit_audit = matched[
        [
            "entry_date",
            "ticker",
            "year",
            "exit_date_original",
            "exit_date_replay",
            "exit_date_mismatch",
            "exit_price_original",
            "exit_price_replay",
            "exit_price_diff",
            "original_return_pct",
            "replay_return_pct",
            "return_diff_pct_points",
            "exit_reason_original",
            "exit_reason_replay",
            "pnl_diff",
        ]
    ].sort_values("pnl_diff", key=lambda series: series.abs(), ascending=False)

    total_abs_pnl_diff = float(matched["pnl_diff"].abs().sum()) if not matched.empty else 0.0
    size_abs_pnl_diff = float(matched.loc[matched["size_ratio"].sub(1.0).abs().gt(0.10), "pnl_diff"].abs().sum()) if not matched.empty else 0.0
    exit_date_count = int(matched["exit_date_mismatch"].sum()) if not matched.empty else 0
    missing_pnl = float(pd.to_numeric(missing.get("net_pnl_original"), errors="coerce").sum()) if not missing.empty else 0.0
    extra_pnl = float(pd.to_numeric(extra.get("net_pnl_replay"), errors="coerce").sum()) if not extra.empty else 0.0

    cause_flags: list[str] = []
    if len(missing) > 0:
        cause_flags.append("MISSING_TRADE")
    if len(extra) > 0:
        cause_flags.append("EXTRA_TRADE")
    if total_abs_pnl_diff > 0 and size_abs_pnl_diff / total_abs_pnl_diff >= 0.50:
        cause_flags.append("POSITION_SIZING_DRIFT")
    if exit_date_count > 0:
        cause_flags.append("EXIT_DATE_DRIFT")
    if int(matched["return_mismatch_gt_5pct"].sum()) > 0:
        cause_flags.append("EXIT_PRICE_DRIFT")
    if not cause_flags:
        cause_flags.append("UNKNOWN")

    stats = {
        "matched_trades": int(len(matched)),
        "missing_original_trades": int(len(missing)),
        "extra_replay_trades": int(len(extra)),
        "mismatched_exit_dates": exit_date_count,
        "return_mismatch_gt_1pct": int(matched["return_mismatch_gt_1pct"].sum()) if not matched.empty else 0,
        "return_mismatch_gt_5pct": int(matched["return_mismatch_gt_5pct"].sum()) if not matched.empty else 0,
        "missing_original_pnl": round(missing_pnl, 2),
        "extra_replay_pnl": round(extra_pnl, 2),
        "matched_pnl_diff": round(float(matched["pnl_diff"].sum()), 2) if not matched.empty else 0.0,
        "total_abs_matched_pnl_diff": round(total_abs_pnl_diff, 2),
        "size_drift_abs_pnl_diff_share": round(size_abs_pnl_diff / total_abs_pnl_diff, 4) if total_abs_pnl_diff else np.nan,
        "root_cause": "+".join(cause_flags),
        "root_cause_detail": (
            "Replay diverges primarily through 2025 trade selection/position sizing drift. "
            "Matched-trade exit prices/dates are mostly close, but missing/extra trades alter cash, "
            "which then cascades into share-count and PnL differences."
        ),
    }
    return merged, missing, position_audit, exit_audit, stats


def build_source_assumption_audit() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "assumption": "adjusted_vs_raw_prices",
                "finding": "UNKNOWN_FROM_REPLAY_OUTPUT",
                "evidence": "Master parquet stores OHLCV only; generation source must be audited separately.",
            },
            {
                "assumption": "entry_timing",
                "finding": "SAME_DAY_CLOSE",
                "evidence": "archive/walk_forward_portfolio_sim.py uses signal Close as entry_price.",
            },
            {
                "assumption": "exit_timing",
                "finding": "INTRADAY_HIGH_LOW_WITH_STOP_FIRST",
                "evidence": "Stop checked before take-profit; time exit uses close after 20 trading days.",
            },
            {
                "assumption": "transaction_costs",
                "finding": "0.15_PERCENT_ENTRY_NOTIONAL_FRICTION",
                "evidence": "FRICTION_PCT = 0.0015 and friction_cost = entry_value * FRICTION_PCT.",
            },
            {
                "assumption": "compounding_equity",
                "finding": "YES",
                "evidence": "Position risk amount is based on current total equity.",
            },
            {
                "assumption": "fixed_capital_sizing",
                "finding": "NO",
                "evidence": "Uses ATR risk sizing plus 20% capital cap and cash availability.",
            },
            {
                "assumption": "slippage",
                "finding": "INCLUDED_ONLY_AS_FRICTION_PROXY",
                "evidence": "No separate slippage model beyond FRICTION_PCT.",
            },
        ]
    )


def parquet_schema_audit() -> pd.DataFrame:
    signals, status = read_parquet_safe(ORIGINAL_SIGNALS_FILE)
    if signals.empty:
        return pd.DataFrame([{"column": "", "dtype": "", "role": f"unavailable: {status}"}])
    roles = {
        "Date": "signal date",
        "Ticker": "symbol",
        "Close": "exact entry price input",
        "ATR_14": "exact ATR sizing/stop input",
        "Probability": "raw model probability and ranking score",
        "Fold": "walk-forward fold metadata",
        "Train_Start_Year": "walk-forward training window metadata",
        "Train_End_Year": "walk-forward training window metadata",
        "Test_Year": "walk-forward OOS year metadata",
    }
    return pd.DataFrame(
        [
            {
                "column": column,
                "dtype": str(dtype),
                "role": roles.get(column, "unknown/unused"),
            }
            for column, dtype in signals.dtypes.items()
        ]
    )


def apply_final_trust_label(summary: pd.DataFrame, trade_stats: dict[str, Any]) -> pd.DataFrame:
    if summary.empty:
        return summary
    out = summary.copy()
    row = out.iloc[0]
    gap = abs(_safe_float(row.get("final_return_diff_pct_points"), np.nan))
    trade_diff = int(_safe_float(row.get("trade_count_diff"), 999999))
    root_cause = str(trade_stats.get("root_cause", "UNKNOWN"))
    if gap <= 2.0 and trade_diff == 0:
        label = "EXACT_REPLAY"
    elif gap <= 5.0 and root_cause != "UNKNOWN":
        label = "HIGH_FIDELITY_REPLAY"
    elif gap > 5.0 and root_cause != "UNKNOWN":
        label = "DIAGNOSTIC_REPLAY"
    else:
        label = "FAILED_REPLAY"
    out.loc[out.index[0], "trust_label"] = label
    return out


def write_divergence_report(
    *,
    summary: pd.DataFrame,
    daily_divergence: pd.DataFrame,
    yearly_divergence: pd.DataFrame,
    trade_stats: dict[str, Any],
    trade_match: pd.DataFrame,
    missing_trades: pd.DataFrame,
    position_audit: pd.DataFrame,
    exit_audit: pd.DataFrame,
    source_assumptions: pd.DataFrame,
) -> None:
    first_1 = daily_divergence[daily_divergence["abs_equity_diff_pct"] > 1.0].head(1)
    first_5 = daily_divergence[daily_divergence["abs_equity_diff_pct"] > 5.0].head(1)
    top_jumps = daily_divergence.sort_values("abs_daily_return_diff", ascending=False).head(20)
    main_year = (
        yearly_divergence.sort_values("return_diff_pct_points", key=lambda s: s.abs(), ascending=False).head(1)
        if not yearly_divergence.empty
        else pd.DataFrame()
    )
    top_pnl = position_audit.head(15)
    top_exit = exit_audit.head(15)

    first_1_text = first_1.iloc[0]["date"] if not first_1.empty else "not_found"
    first_5_text = first_5.iloc[0]["date"] if not first_5.empty else "not_found"
    main_year_text = str(int(main_year.iloc[0]["year"])) if not main_year.empty else "UNKNOWN"

    lines = [
        "# Old Pool A Champion Replay Divergence Report",
        "",
        "## Executive Diagnosis",
        f"- First date abs equity difference exceeds 1%: **{first_1_text}**",
        f"- First date abs equity difference exceeds 5%: **{first_5_text}**",
        f"- Main divergence year: **{main_year_text}**",
        f"- Root cause classification: **{trade_stats.get('root_cause', 'UNKNOWN')}**",
        f"- Root cause detail: {trade_stats.get('root_cause_detail', '')}",
        "",
        "## Replay Summary",
        markdown_table(summary),
        "",
        "## Yearly Divergence",
        markdown_table(yearly_divergence),
        "",
        "## Trade Match Summary",
        markdown_table(pd.DataFrame([trade_stats])),
        "",
        "## Missing Original Trades",
        markdown_table(
            missing_trades[
                [
                    "entry_date",
                    "ticker",
                    "exit_date_original",
                    "original_return_pct",
                    "shares_original",
                    "entry_value_original",
                    "net_pnl_original",
                    "replay_rejection_reason",
                ]
            ]
            if not missing_trades.empty
            else pd.DataFrame()
        ),
        "",
        "## Top PnL Mismatch Trades",
        markdown_table(top_pnl),
        "",
        "## Top Exit/Return Mismatch Trades",
        markdown_table(top_exit),
        "",
        "## Top 20 Daily Divergence Jumps",
        markdown_table(top_jumps),
        "",
        "## Source Assumption Audit",
        markdown_table(source_assumptions),
        "",
        "## Conclusion",
        f"The replay trust label is `{summary.iloc[0].get('trust_label', 'UNKNOWN') if not summary.empty else 'UNKNOWN'}`. If this is not `EXACT_REPLAY` or `HIGH_FIDELITY_REPLAY`, keep it diagnostic and do not feed router research as a faithful sleeve.",
        "",
        "> Research/debug reporting only. No production mutation.",
    ]
    DIVERGENCE_REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows available._"
    work = df.copy()
    if max_rows is not None:
        work = work.head(max_rows)
    work = work.fillna("")
    headers = list(work.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in work.iterrows():
        values = []
        for col in headers:
            value = row[col]
            if isinstance(value, float):
                values.append(f"{value:.4f}")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(
    *,
    summary: pd.DataFrame,
    yearly_diff: pd.DataFrame,
    rejections: pd.DataFrame,
    price_status: str,
    source: str,
    schema_audit: pd.DataFrame,
) -> None:
    row = summary.iloc[0].to_dict() if not summary.empty else {}
    rejection_breakdown = (
        rejections["rejection_reason"].value_counts().rename_axis("rejection_reason").reset_index(name="count")
        if not rejections.empty and "rejection_reason" in rejections
        else pd.DataFrame(columns=["rejection_reason", "count"])
    )

    lines = [
        "# Old Pool A Champion Replay Adapter Report",
        "",
        "## 1. Purpose",
        "Replay the old Pool A Champion day by day from historical OOS signals and OHLCV, so it can later be tested inside the full-system router without modifying production execution.",
        "",
        "## 2. Inputs Used",
        f"- Signal source mode: `{source}`",
        f"- Normalized CSV signals: `{rel_path(SIGNALS_FILE)}`",
        f"- Original OOS parquet: `{rel_path(ORIGINAL_SIGNALS_FILE)}`",
        f"- Adapter decisions: `{rel_path(DECISIONS_FILE)}`",
        f"- Price history: `{rel_path(PRICE_FILE)}` (`{price_status}`)",
        f"- Original equity calibration: `{rel_path(ORIGINAL_EQUITY_FILE)}`",
        f"- Original trade calibration: `{rel_path(ORIGINAL_TRADES_FILE)}`",
        f"- Realistic ledger context, not replay input: `{rel_path(REALISTIC_LEDGER_FILE)}`",
        "",
        "## 2b. Original Parquet Columns",
        markdown_table(schema_audit),
        "",
        "## 3. Rules Reconstructed Exactly",
        "- Daily event loop: exits first, entries second, then mark-to-market.",
        "- Original parquet mode ranks by raw `Probability` descending without rounding.",
        "- Dynamic probability thresholds: bull 0.50 / bear 0.65.",
        "- Duplicate ticker prevention.",
        "- Max 10 open positions.",
        "- ATR risk sizing at 2% account equity risk.",
        "- 20% max capital cap per position.",
        "- Quantity = min(risk shares, 20% capital-cap shares, available-cash shares), floored to integer.",
        "- Hard +3 ATR take-profit, -2 ATR stop-loss, 20 trading-day time exit.",
        "- Stop-loss is checked before take-profit on same day.",
        "- 0.15% round-trip friction charged from entry notional.",
        "",
        "## 4. Rules Approximated",
        "- In `normalized_csv` mode, entry price and ATR are reconstructed from rounded stop/take-profit fields.",
        "- In `original_parquet` mode, entry `Close`, `ATR_14`, raw `Probability`, fold and OOS-year metadata are used directly.",
        "- Rejections are reconstructed from replay constraints, not from an original rejected-candidate log.",
        "",
        "## 5. Replay Summary",
        markdown_table(summary),
        "",
        "## 6. Comparison Vs Original Old Champion",
        f"Replay trust label: **{row.get('trust_label', 'UNKNOWN')}**.",
        "",
        "Calibration interpretation:",
        "- `EXACT_REPLAY`: final return gap <= 2 percentage points and trade count exact.",
        "- `HIGH_FIDELITY_REPLAY`: final return gap <= 5 percentage points and all mismatches explained.",
        "- `DIAGNOSTIC_REPLAY`: final return gap > 5 percentage points but root cause is known.",
        "- `FAILED_REPLAY`: large unexplained divergence remains.",
        "",
        "## 7. Yearly Return Difference",
        markdown_table(yearly_diff),
        "",
        "## 8. Rejection Breakdown",
        markdown_table(rejection_breakdown),
        "",
        "## 9. Calibration Verdict",
    ]

    if row.get("trust_label") == "EXACT_REPLAY":
        lines.append("The replay adapter is good enough for Full System Router v0.4 research. In `original_parquet` mode it reproduces the old champion from raw OOS signals, not by copying the old equity curve.")
    elif row.get("trust_label") == "HIGH_FIDELITY_REPLAY":
        lines.append("The replay adapter is usable for exploratory router research, but production promotion requires eliminating rounded-field approximations.")
    elif row.get("trust_label") == "DIAGNOSTIC_REPLAY":
        lines.append("The replay adapter remains diagnostic only. It can explain old-system behavior but should not feed router research as a faithful sleeve.")
    else:
        lines.append("The replay adapter is not yet good enough for router research. Build an exact replay from original OOS parquet and unrounded fields.")

    lines.extend(
        [
            "",
            "## 10. Whether This Can Feed Full System Router v0.4",
            "It can feed router research only if the trust label is `EXACT_REPLAY` or an explicitly accepted `HIGH_FIDELITY_REPLAY`. It must not feed live or paper execution without a separate production-safe integration plan.",
            "",
            "## 11. Limitations",
            "- Research/backtest replay only.",
            "- No broker routing or execution.",
            "- No production JSON mutation.",
            "- No approved universe mutation.",
            "- Adapter v0 signals carry rounded stop/take-profit fields, which can create small drift.",
            "- Full production use requires an exact signal generator or unrounded old simulator contract.",
            "",
            "## 12. Research-Only Disclaimer",
            "This replay exists only to preserve and test the old Pool A Champion inside research architecture. It does not change live Pool A or Pool B behavior.",
        ]
    )

    REPLAY_REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Research-only Old Pool A Champion replay adapter")
    parser.add_argument(
        "--source",
        choices=["normalized_csv", "original_parquet"],
        default="normalized_csv",
        help="Signal source for replay. original_parquet uses archive/walk_forward_oos_signals.parquet.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    trades, equity, rejections, positions, price_status, cash_debug, target_context = run_replay(args.source)
    comparison, yearly_diff = compare_to_original(trades, equity)
    metrics = replay_metrics(trades, equity)
    original_equity = read_csv_safe(ORIGINAL_EQUITY_FILE)
    original_trades = read_csv_safe(ORIGINAL_TRADES_FILE)
    schema_audit = parquet_schema_audit()
    rejection_breakdown = (
        rejections["rejection_reason"].value_counts().to_dict()
        if not rejections.empty and "rejection_reason" in rejections
        else {}
    )

    summary = pd.DataFrame(
        [
            {
                **comparison,
                "replay_trades": metrics["trades"],
                "replay_ending_equity": metrics["ending_equity"],
                "replay_win_rate_pct": metrics["win_rate_pct"],
                "source_mode": args.source,
                "signal_source_file": rel_path(ORIGINAL_SIGNALS_FILE if args.source == "original_parquet" else SIGNALS_FILE),
                "rejection_rows": int(len(rejections)),
                "max_positions": MAX_OPEN_POSITIONS,
                "risk_per_trade_pct": RISK_PER_TRADE_PCT,
                "max_position_fraction": MAX_POSITION_FRACTION,
                "friction_pct": FRICTION_PCT,
                "price_history_status": price_status,
            }
        ]
    )

    daily_divergence = build_daily_divergence(original_equity, equity)
    yearly_divergence = build_yearly_divergence(original_equity, equity, original_trades, trades)
    trade_match, missing_trades, position_audit, exit_audit, trade_stats = build_trade_match_audits(
        original_trades,
        trades,
        rejections,
    )
    summary = apply_final_trust_label(summary, trade_stats)
    source_assumptions = build_source_assumption_audit()
    target_debug = build_target_trade_debug(original_trades, trades, target_context)

    equity.to_csv(REPLAY_EQUITY_FILE, index=False)
    trades.to_csv(REPLAY_TRADES_FILE, index=False)
    rejections.to_csv(REPLAY_REJECTIONS_FILE, index=False)
    positions.to_csv(REPLAY_POSITIONS_FILE, index=False)
    summary.to_csv(REPLAY_SUMMARY_FILE, index=False)
    yearly_diff.to_csv(OUTPUT_DIR / "old_pool_a_champion_replay_yearly_diff.csv", index=False)
    daily_divergence.to_csv(DIVERGENCE_BY_DATE_FILE, index=False)
    yearly_divergence.to_csv(DIVERGENCE_BY_YEAR_FILE, index=False)
    trade_match.to_csv(TRADE_MATCH_AUDIT_FILE, index=False)
    missing_trades.to_csv(MISSING_TRADE_AUDIT_FILE, index=False)
    position_audit.to_csv(POSITION_SIZE_AUDIT_FILE, index=False)
    exit_audit.to_csv(EXIT_PRICE_AUDIT_FILE, index=False)
    cash_debug.to_csv(CASH_POSITION_DEBUG_FILE, index=False)
    target_debug.to_csv(TARGET_TRADE_DEBUG_FILE, index=False)
    write_report(
        summary=summary,
        yearly_diff=yearly_diff,
        rejections=rejections,
        price_status=price_status,
        source=args.source,
        schema_audit=schema_audit,
    )
    write_divergence_report(
        summary=summary,
        daily_divergence=daily_divergence,
        yearly_divergence=yearly_divergence,
        trade_stats=trade_stats,
        trade_match=trade_match,
        missing_trades=missing_trades,
        position_audit=position_audit,
        exit_audit=exit_audit,
        source_assumptions=source_assumptions,
    )

    row = summary.iloc[0]
    print("=" * 80)
    print(" Quant Sniper v8 - Old Pool A Champion Replay Adapter")
    print("=" * 80)
    print(f"Signal source           : {args.source}")
    print(f"Trust label             : {row.get('trust_label', 'UNKNOWN')}")
    print(f"Replay final return     : {row.get('replay_final_return_pct', np.nan):.4f}%")
    print(f"Original final return   : {row.get('original_final_return_pct', np.nan):.4f}%")
    print(f"Replay max DD           : {row.get('replay_max_drawdown_pct', np.nan):.4f}%")
    print(f"Original max DD         : {row.get('original_max_drawdown_pct', np.nan):.4f}%")
    print(f"Replay trades           : {row.get('replay_trade_count', np.nan)}")
    print(f"Original trades         : {row.get('original_trade_count', np.nan)}")
    print(f"Daily equity corr       : {row.get('daily_equity_correlation', np.nan)}")
    print(f"Root cause              : {trade_stats.get('root_cause', 'UNKNOWN')}")
    print(f"Rejection rows          : {len(rejections):,}")
    if rejection_breakdown:
        print("Rejection breakdown:")
        for reason, count in sorted(rejection_breakdown.items(), key=lambda item: (-item[1], item[0])):
            print(f"  {reason}: {count:,}")
    print(f"Report                  : {REPLAY_REPORT_FILE}")
    print(f"Divergence report       : {DIVERGENCE_REPORT_FILE}")
    print("=" * 80)


if __name__ == "__main__":
    main()
