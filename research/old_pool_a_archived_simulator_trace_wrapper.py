"""Read-only Old Pool A archived simulator trace wrapper.

This research utility reimplements the archived portfolio simulator logic with
all outputs redirected to reports/pit_universe. It does not run the archive
simulator main(), does not write archive files, and does not touch production
JSON state or live execution paths.
"""

from __future__ import annotations

from datetime import datetime
import math
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive"
DATA_CACHE = ROOT / "data_cache"
REPORTS = ROOT / "reports"
PIT_REPORTS = REPORTS / "pit_universe"

SIM_CODE = ARCHIVE / "walk_forward_portfolio_sim.py"
ENGINE_CODE = ARCHIVE / "walk_forward_engine.py"
ARCHIVE_TRADES = ARCHIVE / "walk_forward_trades.csv"
ARCHIVE_EQUITY = ARCHIVE / "walk_forward_equity.csv"
RAW_PRICE_CSV = ARCHIVE / "raw_nifty500_cache.csv"
ARCHIVED_OOS_CSV = PIT_REPORTS / "old_pool_a_archived_oos_signals_export.csv"
REPLAY_TRADES = PIT_REPORTS / "old_pool_a_pit_clean_full_span_trade_ledger.csv"
REPLAY_EQUITY = PIT_REPORTS / "old_pool_a_pit_clean_full_span_equity_curve.csv"
FIRST_DIVERGENCE = PIT_REPORTS / "old_pool_a_late_drift_first_divergence_window.csv"
POSITION_SIZE_DIFF = PIT_REPORTS / "old_pool_a_late_drift_position_size_diff.csv"
PAIRING_DETAIL = PIT_REPORTS / "old_pool_a_late_drift_trade_pairing_detail.csv"

INVENTORY_OUT = PIT_REPORTS / "old_pool_a_archived_sim_trace_inventory.csv"
EVENTS_OUT = PIT_REPORTS / "old_pool_a_archived_sim_trace_events.csv"
DAILY_STATE_OUT = PIT_REPORTS / "old_pool_a_archived_sim_trace_daily_state.csv"
SELECTED_CANDIDATES_OUT = PIT_REPORTS / "old_pool_a_archived_sim_trace_selected_candidates.csv"
SIZING_OUT = PIT_REPORTS / "old_pool_a_archived_sim_trace_sizing.csv"
MUTATION_RISK_OUT = PIT_REPORTS / "old_pool_a_archived_sim_trace_mutation_risk.csv"
SUMMARY_OUT = PIT_REPORTS / "old_pool_a_archived_sim_trace_report_summary.csv"
REPORT_OUT = PIT_REPORTS / "old_pool_a_archived_sim_trace_report.md"

INITIAL_CAPITAL = 1_000_000.0
MAX_OPEN_POSITIONS = 10
RISK_PER_TRADE_PCT = 0.02
MAX_POSITION_FRACTION = 0.20
MIN_ENTRY_VOLUME = 500_000
BULL_BUY_THRESHOLD = 0.50
BEAR_BUY_THRESHOLD = 0.65
SMA_WINDOW = 200
TAKE_PROFIT_MULTIPLIER = 3.0
STOP_LOSS_MULTIPLIER = 2.0
HOLD_DAYS = 20
FRICTION_PCT = 0.0015

TRACE_START_MINIMUM = pd.Timestamp("2025-06-01")
TRACE_END = pd.Timestamp("2026-04-30")


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def read_csv_safe(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except Exception:
        return pd.DataFrame()


def read_csv_required(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        raise FileNotFoundError(f"Missing required input: {rel(path)}")
    return pd.read_csv(path, **kwargs)


def clean_ticker(value: Any) -> str:
    symbol = str(value or "").strip().upper()
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            symbol = symbol[: -len(suffix)]
    return symbol


def normalize_ohlcv(df: pd.DataFrame, ticker: str | None = None, source: str = "") -> pd.DataFrame:
    frame = df.copy()
    frame.columns = [str(col).strip() for col in frame.columns]
    if "Date" not in frame.columns:
        for candidate in ("date", "Datetime", "datetime", "Unnamed: 0"):
            if candidate in frame.columns:
                frame = frame.rename(columns={candidate: "Date"})
                break
    if "Ticker" not in frame.columns:
        if ticker is None:
            raise ValueError("Ticker column missing and filename ticker unavailable.")
        frame["Ticker"] = ticker
    rename_map = {
        "open": "Open",
        "high": "High",
        "low": "Low",
        "close": "Close",
        "adj close": "Close",
        "adj_close": "Close",
        "volume": "Volume",
    }
    frame = frame.rename(columns={col: rename_map.get(col.lower(), col) for col in frame.columns})
    required = ["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]
    missing = [col for col in required if col not in frame.columns]
    if missing:
        raise ValueError(f"Missing OHLCV columns {missing}")
    out = frame[required].copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    out["Ticker"] = out["Ticker"].map(clean_ticker)
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=["Date", "Ticker", "High", "Low", "Close"])
    out = out[out["Ticker"] != ""]
    out["source_priority"] = 1 if source == "raw_cache" else 0
    out["source_kind"] = source
    return out


def file_inventory_row(path: Path, role: str) -> dict[str, Any]:
    row: dict[str, Any] = {
        "role": role,
        "path": rel(path),
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() else 0,
        "read_status": "MISSING",
        "row_count": 0,
        "min_date": "",
        "max_date": "",
        "columns": "",
    }
    if not path.exists():
        return row
    if path.suffix.lower() == ".py":
        text = path.read_text(encoding="utf-8", errors="replace")
        row.update(
            {
                "read_status": "READ_OK_CODE_TEXT",
                "row_count": len(text.splitlines()),
                "columns": "code_text",
            }
        )
        return row
    if path.suffix.lower() == ".csv":
        try:
            df = pd.read_csv(path)
            row["read_status"] = "READ_OK"
            row["row_count"] = len(df)
            row["columns"] = "|".join(map(str, df.columns))
            date_col = next((col for col in df.columns if str(col).lower() in {"date", "entry_date", "exit_date"}), None)
            if date_col:
                dates = pd.to_datetime(df[date_col], errors="coerce")
                if dates.notna().any():
                    row["min_date"] = dates.min().date().isoformat()
                    row["max_date"] = dates.max().date().isoformat()
        except Exception as exc:
            row["read_status"] = f"READ_ERROR:{type(exc).__name__}"
        return row
    row["read_status"] = "EXISTS_NOT_READ"
    return row


def build_inventory() -> pd.DataFrame:
    rows = [
        file_inventory_row(SIM_CODE, "archived_simulator_code"),
        file_inventory_row(ENGINE_CODE, "archived_engine_code"),
        file_inventory_row(ARCHIVE_TRADES, "archived_trade_ledger"),
        file_inventory_row(ARCHIVE_EQUITY, "archived_equity_curve"),
        file_inventory_row(ARCHIVED_OOS_CSV, "authoritative_oos_signal_csv"),
        file_inventory_row(REPLAY_TRADES, "current_full_span_replay_trades"),
        file_inventory_row(REPLAY_EQUITY, "current_full_span_replay_equity"),
        file_inventory_row(FIRST_DIVERGENCE, "late_drift_first_divergence"),
        file_inventory_row(POSITION_SIZE_DIFF, "late_drift_position_size"),
        file_inventory_row(PAIRING_DETAIL, "late_drift_pairing_detail"),
        file_inventory_row(RAW_PRICE_CSV, "raw_price_cache"),
    ]
    for path in sorted(DATA_CACHE.glob("*.csv")):
        rows.append(file_inventory_row(path, "data_cache_ohlcv"))
    return pd.DataFrame(rows)


def build_mutation_risk() -> pd.DataFrame:
    rows = [
        {
            "file": rel(SIM_CODE),
            "function_or_section": "main",
            "write_target": "archive/walk_forward_trades.csv",
            "would_write_if_executed": True,
            "risk": "ARCHIVE_CANONICAL_OVERWRITE",
            "mitigation": "Do not run archive main(); safe-copy logic is reimplemented here and writes only reports/pit_universe.",
        },
        {
            "file": rel(SIM_CODE),
            "function_or_section": "main",
            "write_target": "archive/walk_forward_equity.csv",
            "would_write_if_executed": True,
            "risk": "ARCHIVE_CANONICAL_OVERWRITE",
            "mitigation": "Do not run archive main(); safe-copy logic is reimplemented here and writes only reports/pit_universe.",
        },
        {
            "file": rel(SIM_CODE),
            "function_or_section": "load_inputs",
            "write_target": "",
            "would_write_if_executed": False,
            "risk": "READ_ONLY_BUT_PARQUET_DEPENDENCY",
            "mitigation": "Use exported authoritative CSV instead of reading archive/walk_forward_oos_signals.parquet.",
        },
        {
            "file": rel(ENGINE_CODE),
            "function_or_section": "module import/main",
            "write_target": "archive/walk_forward_oos_signals.parquet",
            "would_write_if_executed": True,
            "risk": "ARCHIVE_SIGNAL_PARQUET_OVERWRITE_AND_XGBOOST_IMPORT",
            "mitigation": "Do not import or execute archive engine; inspect code text only.",
        },
        {
            "file": rel(ARCHIVED_OOS_CSV),
            "function_or_section": "trace_wrapper input",
            "write_target": "",
            "would_write_if_executed": False,
            "risk": "NONE_READ_ONLY_INPUT",
            "mitigation": "Read-only CSV input; output path is reports/pit_universe.",
        },
    ]
    return pd.DataFrame(rows)


def load_prices() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for path in sorted(DATA_CACHE.glob("*.csv")):
        try:
            frames.append(normalize_ohlcv(pd.read_csv(path), ticker=path.stem, source="data_cache"))
        except Exception:
            continue
    if RAW_PRICE_CSV.exists():
        raw = pd.read_csv(RAW_PRICE_CSV, usecols=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"])
        frames.append(normalize_ohlcv(raw, source="raw_cache"))
    if not frames:
        raise FileNotFoundError("No readable OHLCV files found.")
    prices = pd.concat(frames, ignore_index=True)
    prices = prices.sort_values(["Ticker", "Date", "source_priority"])
    prices = prices.drop_duplicates(subset=["Ticker", "Date"], keep="last")
    prices = prices.sort_values(["Ticker", "Date"]).reset_index(drop=True)
    prices["SMA_200"] = prices.groupby("Ticker", observed=True)["Close"].transform(
        lambda series: series.rolling(SMA_WINDOW, min_periods=SMA_WINDOW).mean()
    )
    prices["Dist_SMA_200"] = (prices["Close"] - prices["SMA_200"]) / prices["SMA_200"]
    return prices


def load_signals(prices: pd.DataFrame) -> pd.DataFrame:
    signals = read_csv_required(ARCHIVED_OOS_CSV)
    required = ["archived_signal_row_id", "Date", "Ticker", "Close", "ATR_14", "Probability"]
    missing = [col for col in required if col not in signals.columns]
    if missing:
        raise ValueError(f"Signal export missing columns: {missing}")

    out = signals.copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    out["Ticker"] = out["Ticker"].map(clean_ticker)
    for col in ["archived_signal_row_id", "Close", "ATR_14", "Probability", "Fold", "Test_Year"]:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=required)

    trend = prices[["Date", "Ticker", "Dist_SMA_200", "Volume"]].copy()
    out = out.merge(trend, on=["Date", "Ticker"], how="left")
    out["Volume"] = pd.to_numeric(out["Volume"], errors="coerce")
    out["Trend_Regime"] = np.where(out["Dist_SMA_200"] > 0, "BULL", "BEAR")
    out["Dynamic_Threshold"] = np.where(out["Dist_SMA_200"] > 0, BULL_BUY_THRESHOLD, BEAR_BUY_THRESHOLD)
    return out.sort_values(["Date", "archived_signal_row_id"]).reset_index(drop=True)


def build_price_lookups(
    prices: pd.DataFrame,
) -> tuple[dict[str, pd.DataFrame], dict[tuple[str, pd.Timestamp], int], dict[pd.Timestamp, dict[str, dict[str, float]]]]:
    ticker_frames: dict[str, pd.DataFrame] = {}
    row_lookup: dict[tuple[str, pd.Timestamp], int] = {}
    daily_price_lookup: dict[pd.Timestamp, dict[str, dict[str, float]]] = {}
    for ticker, group in prices.groupby("Ticker", sort=False):
        ticker_df = group.sort_values("Date").reset_index(drop=True)
        ticker_frames[ticker] = ticker_df
        for row_index, row in ticker_df.iterrows():
            date = pd.Timestamp(row["Date"])
            row_lookup[(ticker, date)] = int(row_index)
            daily_price_lookup.setdefault(date, {})[ticker] = {
                "High": float(row["High"]),
                "Low": float(row["Low"]),
                "Close": float(row["Close"]),
                "Volume": float(row["Volume"]) if pd.notna(row["Volume"]) else np.nan,
            }
    return ticker_frames, row_lookup, daily_price_lookup


def mark_to_market(open_positions: list[dict[str, Any]], daily_prices: dict[str, dict[str, float]]) -> float:
    market_value = 0.0
    for position in open_positions:
        ticker = position["ticker"]
        close = daily_prices.get(ticker, {}).get("Close")
        if close is None or not np.isfinite(close):
            close = position.get("last_close", position["entry_price"])
        position["last_close"] = float(close)
        market_value += int(position["shares"]) * float(close)
    return market_value


def total_equity(cash: float, open_positions: list[dict[str, Any]], daily_prices: dict[str, dict[str, float]]) -> float:
    return cash + mark_to_market(open_positions, daily_prices)


def append_exit_trade(
    *,
    position: dict[str, Any],
    exit_date: pd.Timestamp,
    exit_price: float,
    exit_reason: str,
    cash: float,
    trades: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> float:
    shares = int(position["shares"])
    entry_price = float(position["entry_price"])
    entry_value = float(position["entry_value"])
    exit_value = shares * float(exit_price)
    gross_pnl = (float(exit_price) - entry_price) * shares
    friction_cost = entry_value * FRICTION_PCT
    net_pnl = gross_pnl - friction_cost
    new_cash = cash + exit_value - friction_cost
    trade = {
        "entry_date": position["entry_date"].strftime("%Y-%m-%d"),
        "exit_date": exit_date.strftime("%Y-%m-%d"),
        "ticker": position["ticker"],
        "entry_probability": round(float(position["probability"]), 6),
        "entry_threshold": round(float(position.get("entry_threshold", np.nan)), 6),
        "entry_regime": position.get("entry_regime"),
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
    }
    trades.append(trade)
    events.append(
        {
            "date": exit_date.strftime("%Y-%m-%d"),
            "event_type": "EXIT",
            "symbol": position["ticker"],
            "entry_date": position["entry_date"].strftime("%Y-%m-%d"),
            "exit_price": round(float(exit_price), 4),
            "quantity": shares,
            "pnl": round(net_pnl, 2),
            "exit_reason": exit_reason,
            "cash_after_exit": round(new_cash, 2),
        }
    )
    return new_cash


def process_exits(
    *,
    current_date: pd.Timestamp,
    open_positions: list[dict[str, Any]],
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    cash: float,
    trades: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> float:
    survivors: list[dict[str, Any]] = []
    for position in open_positions:
        ticker = position["ticker"]
        ticker_df = ticker_frames.get(ticker)
        current_idx = row_lookup.get((ticker, current_date))
        if ticker_df is None or current_idx is None:
            survivors.append(position)
            continue

        entry_idx = int(position["entry_index"])
        days_held = current_idx - entry_idx
        if days_held <= 0:
            survivors.append(position)
            continue

        row = ticker_df.iloc[current_idx]
        high = float(row["High"])
        low = float(row["Low"])
        close = float(row["Close"])
        position["last_close"] = close
        position["holding_days"] = int(days_held)

        exit_reason = None
        exit_price = None
        if low <= position["stop_loss_price"]:
            exit_reason = "STOP_LOSS"
            exit_price = position["stop_loss_price"]
        elif high >= position["take_profit_price"]:
            exit_reason = "TAKE_PROFIT"
            exit_price = position["take_profit_price"]
        elif days_held >= HOLD_DAYS:
            exit_reason = "TIME_EXIT"
            exit_price = close

        if exit_reason is None:
            survivors.append(position)
            continue

        cash = append_exit_trade(
            position=position,
            exit_date=current_date,
            exit_price=float(exit_price),
            exit_reason=exit_reason,
            cash=cash,
            trades=trades,
            events=events,
        )
    open_positions[:] = survivors
    return cash


def candidate_row(
    *,
    date: pd.Timestamp,
    signal: pd.Series,
    rank: int,
    eligible_rank: int | None,
    decision: str,
    reason: str,
    cash_before: float,
    cash_after: float | None,
    open_before: int,
    open_after: int,
    current_equity: float,
    sizing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    sizing = sizing or {}
    return {
        "date": date.strftime("%Y-%m-%d"),
        "symbol": clean_ticker(signal.get("Ticker")),
        "candidate_rank": rank,
        "eligible_rank": eligible_rank if eligible_rank is not None else "",
        "probability": signal.get("Probability", np.nan),
        "archived_signal_row_id": signal.get("archived_signal_row_id", np.nan),
        "threshold": signal.get("Dynamic_Threshold", np.nan),
        "volume": signal.get("Volume", np.nan),
        "trend_regime": signal.get("Trend_Regime", ""),
        "decision": decision,
        "reason": reason,
        "cash_before_entry": round(float(cash_before), 2),
        "cash_after_entry": round(float(cash_after), 2) if cash_after is not None else "",
        "open_positions_before_entry": open_before,
        "open_positions_after_entry": open_after,
        "available_slots_before_entry": MAX_OPEN_POSITIONS - open_before,
        "current_equity_for_sizing": round(float(current_equity), 2),
        "slot_budget": round(float(sizing.get("capital_cap", np.nan)), 2) if sizing else "",
        "risk_amount": round(float(sizing.get("risk_amount", np.nan)), 2) if sizing else "",
        "risk_per_share": round(float(sizing.get("risk_per_share", np.nan)), 4) if sizing else "",
        "risk_shares": sizing.get("risk_shares", ""),
        "cap_shares": sizing.get("cap_shares", ""),
        "cash_shares": sizing.get("cash_shares", ""),
        "entry_price": round(float(sizing.get("entry_price", np.nan)), 4) if sizing else "",
        "quantity": sizing.get("shares", ""),
        "invested_value": round(float(sizing.get("entry_value", np.nan)), 2) if sizing else "",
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
    events: list[dict[str, Any]],
    candidate_rows: list[dict[str, Any]],
    sizing_rows: list[dict[str, Any]],
) -> float:
    if day_signals.empty:
        return cash

    current_equity = total_equity(cash, open_positions, daily_prices)
    open_tickers = {position["ticker"] for position in open_positions}
    ranked_all = day_signals.sort_values(
        ["Probability", "archived_signal_row_id"],
        ascending=[False, True],
        kind="mergesort",
    ).reset_index(drop=True)
    ranked_all["candidate_rank"] = np.arange(1, len(ranked_all) + 1)

    eligible_mask = (
        ranked_all["Probability"].ge(ranked_all["Dynamic_Threshold"])
        & ranked_all["Volume"].ge(MIN_ENTRY_VOLUME)
        & (~ranked_all["Ticker"].isin(open_tickers))
    )
    candidates = ranked_all[eligible_mask].copy()
    candidates["eligible_rank"] = np.arange(1, len(candidates) + 1)

    eligible_ids = set(candidates["archived_signal_row_id"].tolist())
    for _, signal in ranked_all[~ranked_all["archived_signal_row_id"].isin(eligible_ids)].iterrows():
        ticker = clean_ticker(signal["Ticker"])
        if ticker in open_tickers:
            reason = "DUPLICATE_TICKER_OPEN_AT_DAY_START"
        elif not bool(signal["Probability"] >= signal["Dynamic_Threshold"]):
            reason = "BELOW_DYNAMIC_THRESHOLD"
        elif not bool(signal["Volume"] >= MIN_ENTRY_VOLUME):
            reason = "VOLUME_BELOW_MINIMUM"
        else:
            reason = "PRE_FILTER_REJECTED"
        candidate_rows.append(
            candidate_row(
                date=current_date,
                signal=signal,
                rank=int(signal["candidate_rank"]),
                eligible_rank=None,
                decision="REJECTED_PREFILTER",
                reason=reason,
                cash_before=cash,
                cash_after=None,
                open_before=len(open_positions),
                open_after=len(open_positions),
                current_equity=current_equity,
            )
        )

    for _, signal in candidates.iterrows():
        ticker = clean_ticker(signal["Ticker"])
        rank = int(signal["candidate_rank"])
        eligible_rank = int(signal["eligible_rank"])
        open_before = len(open_positions)
        cash_before = cash
        if len(open_positions) >= MAX_OPEN_POSITIONS:
            candidate_rows.append(
                candidate_row(
                    date=current_date,
                    signal=signal,
                    rank=rank,
                    eligible_rank=eligible_rank,
                    decision="NOT_EVALUATED",
                    reason="MAX_OPEN_POSITIONS_REACHED_BREAK",
                    cash_before=cash,
                    cash_after=None,
                    open_before=open_before,
                    open_after=open_before,
                    current_equity=current_equity,
                )
            )
            break
        if ticker in {position["ticker"] for position in open_positions}:
            candidate_rows.append(
                candidate_row(
                    date=current_date,
                    signal=signal,
                    rank=rank,
                    eligible_rank=eligible_rank,
                    decision="REJECTED_PORTFOLIO_GATE",
                    reason="DUPLICATE_TICKER",
                    cash_before=cash,
                    cash_after=None,
                    open_before=open_before,
                    open_after=open_before,
                    current_equity=current_equity,
                )
            )
            continue
        entry_idx = row_lookup.get((ticker, current_date))
        if entry_idx is None or ticker not in ticker_frames:
            candidate_rows.append(
                candidate_row(
                    date=current_date,
                    signal=signal,
                    rank=rank,
                    eligible_rank=eligible_rank,
                    decision="REJECTED_PORTFOLIO_GATE",
                    reason="MISSING_PRICE",
                    cash_before=cash,
                    cash_after=None,
                    open_before=open_before,
                    open_after=open_before,
                    current_equity=current_equity,
                )
            )
            continue
        entry_price = float(signal["Close"])
        atr_value = float(signal["ATR_14"])
        if entry_price <= 0 or atr_value <= 0 or not np.isfinite(entry_price + atr_value):
            candidate_rows.append(
                candidate_row(
                    date=current_date,
                    signal=signal,
                    rank=rank,
                    eligible_rank=eligible_rank,
                    decision="REJECTED_SIZING",
                    reason="INVALID_PRICE_OR_ATR",
                    cash_before=cash,
                    cash_after=None,
                    open_before=open_before,
                    open_after=open_before,
                    current_equity=current_equity,
                )
            )
            continue

        risk_amount = current_equity * RISK_PER_TRADE_PCT
        risk_per_share = STOP_LOSS_MULTIPLIER * atr_value
        capital_cap = current_equity * MAX_POSITION_FRACTION
        risk_shares = math.floor(risk_amount / risk_per_share)
        cap_shares = math.floor(capital_cap / entry_price)
        cash_shares = math.floor(cash / entry_price)
        shares = min(risk_shares, cap_shares, cash_shares)
        sizing = {
            "risk_amount": risk_amount,
            "risk_per_share": risk_per_share,
            "capital_cap": capital_cap,
            "risk_shares": risk_shares,
            "cap_shares": cap_shares,
            "cash_shares": cash_shares,
            "shares": shares,
            "entry_price": entry_price,
            "entry_value": shares * entry_price if shares > 0 else 0.0,
        }
        if shares <= 0:
            candidate_rows.append(
                candidate_row(
                    date=current_date,
                    signal=signal,
                    rank=rank,
                    eligible_rank=eligible_rank,
                    decision="REJECTED_SIZING",
                    reason="ZERO_SHARES_AFTER_RISK_CAP_CASH_RULE",
                    cash_before=cash,
                    cash_after=None,
                    open_before=open_before,
                    open_after=open_before,
                    current_equity=current_equity,
                    sizing=sizing,
                )
            )
            continue

        entry_value = shares * entry_price
        initial_stop = entry_price - (STOP_LOSS_MULTIPLIER * atr_value)
        cash -= entry_value
        position = {
            "ticker": ticker,
            "entry_date": current_date,
            "entry_index": int(entry_idx),
            "entry_price": entry_price,
            "shares": int(shares),
            "entry_value": entry_value,
            "atr_14": atr_value,
            "initial_stop_loss_price": initial_stop,
            "stop_loss_price": initial_stop,
            "take_profit_price": entry_price + (TAKE_PROFIT_MULTIPLIER * atr_value),
            "probability": float(signal["Probability"]),
            "entry_threshold": float(signal["Dynamic_Threshold"]),
            "entry_regime": str(signal["Trend_Regime"]),
            "dist_sma_200": float(signal["Dist_SMA_200"]) if pd.notna(signal["Dist_SMA_200"]) else np.nan,
            "entry_volume": float(signal["Volume"]),
            "risk_amount": risk_amount,
            "risk_per_share": risk_per_share,
            "capital_cap": capital_cap,
            "trail_state": "NONE",
            "last_close": entry_price,
            "holding_days": 0,
            "fold": int(signal["Fold"]) if "Fold" in signal.index and pd.notna(signal["Fold"]) else None,
            "test_year": int(signal["Test_Year"]) if "Test_Year" in signal.index and pd.notna(signal["Test_Year"]) else None,
            "archived_signal_row_id": int(signal["archived_signal_row_id"]),
        }
        open_positions.append(position)
        sizing_row = candidate_row(
            date=current_date,
            signal=signal,
            rank=rank,
            eligible_rank=eligible_rank,
            decision="SELECTED",
            reason="SELECTED_BY_ARCHIVED_RULE_COPY",
            cash_before=cash_before,
            cash_after=cash,
            open_before=open_before,
            open_after=len(open_positions),
            current_equity=current_equity,
            sizing=sizing,
        )
        candidate_rows.append(sizing_row)
        sizing_rows.append(sizing_row.copy())
        events.append(
            {
                "date": current_date.strftime("%Y-%m-%d"),
                "event_type": "ENTRY",
                "symbol": ticker,
                "entry_date": current_date.strftime("%Y-%m-%d"),
                "exit_price": "",
                "quantity": int(shares),
                "pnl": "",
                "exit_reason": "",
                "cash_after_exit": "",
                "cash_before_entry": round(cash_before, 2),
                "cash_after_entry": round(cash, 2),
                "open_positions_before_entry": open_before,
                "open_positions_after_entry": len(open_positions),
                "archived_signal_row_id": int(signal["archived_signal_row_id"]),
                "candidate_rank": rank,
                "eligible_rank": eligible_rank,
            }
        )
    return cash


def force_close_remaining(
    *,
    final_date: pd.Timestamp,
    open_positions: list[dict[str, Any]],
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    cash: float,
    trades: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> float:
    for position in list(open_positions):
        ticker = position["ticker"]
        ticker_df = ticker_frames.get(ticker)
        if ticker_df is None:
            continue
        current_idx = row_lookup.get((ticker, final_date))
        if current_idx is None:
            current_idx = len(ticker_df) - 1
        row = ticker_df.iloc[current_idx]
        position["holding_days"] = max(0, int(current_idx) - int(position["entry_index"]))
        cash = append_exit_trade(
            position=position,
            exit_date=pd.Timestamp(row["Date"]),
            exit_price=float(row["Close"]),
            exit_reason="FORCED_FINAL_EXIT",
            cash=cash,
            trades=trades,
            events=events,
        )
    open_positions.clear()
    return cash


def run_trace() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    prices = load_prices()
    signals = load_signals(prices)
    ticker_frames, row_lookup, daily_price_lookup = build_price_lookups(prices)
    signals_by_date = {pd.Timestamp(date): group.copy() for date, group in signals.groupby("Date", sort=True)}

    start_date = pd.Timestamp(signals["Date"].min())
    final_signal_date = pd.Timestamp(signals["Date"].max())
    final_price_date = min(pd.Timestamp(prices["Date"].max()), TRACE_END)
    all_dates = sorted(date for date in daily_price_lookup.keys() if start_date <= date <= final_price_date)

    cash = INITIAL_CAPITAL
    open_positions: list[dict[str, Any]] = []
    trades: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    candidate_rows: list[dict[str, Any]] = []
    sizing_rows: list[dict[str, Any]] = []
    daily_rows: list[dict[str, Any]] = []

    for current_date in all_dates:
        daily_prices = daily_price_lookup.get(current_date, {})
        cash_after_exits = process_exits(
            current_date=current_date,
            open_positions=open_positions,
            ticker_frames=ticker_frames,
            row_lookup=row_lookup,
            cash=cash,
            trades=trades,
            events=events,
        )
        cash = cash_after_exits
        open_after_exits = len(open_positions)
        if current_date <= final_signal_date:
            cash = open_new_positions(
                current_date=current_date,
                day_signals=signals_by_date.get(current_date, pd.DataFrame()),
                cash=cash,
                open_positions=open_positions,
                daily_prices=daily_prices,
                ticker_frames=ticker_frames,
                row_lookup=row_lookup,
                events=events,
                candidate_rows=candidate_rows,
                sizing_rows=sizing_rows,
            )

        open_market_value = mark_to_market(open_positions, daily_prices)
        total = cash + open_market_value
        daily_rows.append(
            {
                "Date": current_date.strftime("%Y-%m-%d"),
                "Cash": round(cash, 2),
                "Open_Positions": len(open_positions),
                "Open_Positions_After_Exits": open_after_exits,
                "Open_Market_Value": round(open_market_value, 2),
                "Total_Equity": round(total, 2),
                "available_slots_eod": MAX_OPEN_POSITIONS - len(open_positions),
                "open_symbols_eod": ",".join(sorted(position["ticker"] for position in open_positions)),
            }
        )

    if open_positions:
        cash = force_close_remaining(
            final_date=final_price_date,
            open_positions=open_positions,
            ticker_frames=ticker_frames,
            row_lookup=row_lookup,
            cash=cash,
            trades=trades,
            events=events,
        )
        daily_rows.append(
            {
                "Date": final_price_date.strftime("%Y-%m-%d"),
                "Cash": round(cash, 2),
                "Open_Positions": 0,
                "Open_Positions_After_Exits": 0,
                "Open_Market_Value": 0.0,
                "Total_Equity": round(cash, 2),
                "available_slots_eod": MAX_OPEN_POSITIONS,
                "open_symbols_eod": "",
            }
        )

    daily = pd.DataFrame(daily_rows)
    daily["Date"] = pd.to_datetime(daily["Date"])
    daily = daily.drop_duplicates(subset=["Date"], keep="last").sort_values("Date")
    daily["Running_Max"] = daily["Total_Equity"].cummax()
    daily["Drawdown_Pct"] = (daily["Total_Equity"] / daily["Running_Max"] - 1.0) * 100.0

    return (
        pd.DataFrame(trades),
        daily,
        pd.DataFrame(events),
        pd.DataFrame(candidate_rows),
        pd.DataFrame(sizing_rows),
    )


def add_match_key(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["entry_date"] = pd.to_datetime(out["entry_date"], errors="coerce")
    out["exit_date"] = pd.to_datetime(out["exit_date"], errors="coerce")
    out["ticker"] = out["ticker"].map(clean_ticker)
    out["entry_date_key"] = out["entry_date"].dt.strftime("%Y-%m-%d")
    out["exit_date_key"] = out["exit_date"].dt.strftime("%Y-%m-%d")
    out["match_seq"] = out.groupby(["ticker", "entry_date_key", "exit_date_key"], dropna=False).cumcount()
    return out


def compare_to_archive(trace_trades: pd.DataFrame, trace_daily: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    archive = read_csv_required(ARCHIVE_TRADES)
    for frame in (archive, trace_trades):
        for col in ["shares", "entry_price", "exit_price", "net_pnl", "cash_after_exit"]:
            if col in frame.columns:
                frame[col] = pd.to_numeric(frame[col], errors="coerce")
    a = add_match_key(archive)
    t = add_match_key(trace_trades)
    keys = ["ticker", "entry_date_key", "exit_date_key", "match_seq"]
    cols = ["shares", "entry_price", "exit_price", "net_pnl", "cash_after_exit", "exit_reason"]
    merged = a[keys + [col for col in cols if col in a.columns]].merge(
        t[keys + [col for col in cols if col in t.columns]],
        on=keys,
        how="outer",
        suffixes=("_archive", "_trace"),
        indicator=True,
    )
    merged["match_status"] = merged["_merge"].map(
        {"both": "EXACT_KEY_MATCH", "left_only": "MISSING_ARCHIVE_TRADE_IN_TRACE", "right_only": "EXTRA_TRACE_TRADE"}
    )
    merged["shares_diff"] = merged.get("shares_trace", np.nan) - merged.get("shares_archive", np.nan)
    merged["net_pnl_diff"] = merged.get("net_pnl_trace", np.nan) - merged.get("net_pnl_archive", np.nan)
    merged["cash_after_exit_diff"] = merged.get("cash_after_exit_trace", np.nan) - merged.get("cash_after_exit_archive", np.nan)
    matched = merged[merged["match_status"].eq("EXACT_KEY_MATCH")].copy()
    quantity_mismatches = int((matched["shares_diff"].fillna(0).abs() > 0).sum())
    pnl_diff_sum = float(matched["net_pnl_diff"].fillna(0).sum())
    missing = int((merged["match_status"] == "MISSING_ARCHIVE_TRADE_IN_TRACE").sum())
    extra = int((merged["match_status"] == "EXTRA_TRACE_TRADE").sum())
    first_mismatch = ""
    mismatch_rows = merged[(merged["match_status"] != "EXACT_KEY_MATCH") | (merged["shares_diff"].fillna(0).abs() > 0)].copy()
    if not mismatch_rows.empty:
        dates = pd.to_datetime(mismatch_rows["entry_date_key"], errors="coerce")
        if dates.notna().any():
            first_mismatch = dates.min().date().isoformat()
    archive_equity = read_csv_required(ARCHIVE_EQUITY)
    archive_final = float(pd.to_numeric(archive_equity["Total_Equity"], errors="coerce").dropna().iloc[-1])
    trace_final = float(trace_daily["Total_Equity"].iloc[-1]) if not trace_daily.empty else math.nan
    summary = {
        "archived_trade_count": len(archive),
        "trace_trade_count": len(trace_trades),
        "exact_trade_match_count": int((merged["match_status"] == "EXACT_KEY_MATCH").sum()),
        "missing_archived_trades": missing,
        "extra_trace_trades": extra,
        "quantity_mismatch_count": quantity_mismatches,
        "first_mismatch_date": first_mismatch,
        "matched_trade_pnl_diff": round(pnl_diff_sum, 2),
        "archive_final_equity": round(archive_final, 2),
        "trace_final_equity": round(trace_final, 2),
        "final_equity_diff": round(trace_final - archive_final, 2),
        "trace_return_pct": round(((trace_final / INITIAL_CAPITAL) - 1.0) * 100.0, 4) if np.isfinite(trace_final) else math.nan,
    }
    return merged, summary


def select_trace_window(df: pd.DataFrame, date_columns: list[str]) -> pd.DataFrame:
    if df.empty:
        return df
    mask = pd.Series(False, index=df.index)
    for col in date_columns:
        if col in df.columns:
            dates = pd.to_datetime(df[col], errors="coerce")
            mask |= dates.between(TRACE_START_MINIMUM, TRACE_END)
    return df[mask].copy()


def determine_conclusion(summary: dict[str, Any]) -> str:
    if (
        summary["missing_archived_trades"] == 0
        and summary["extra_trace_trades"] == 0
        and summary["quantity_mismatch_count"] == 0
        and abs(float(summary["final_equity_diff"])) <= 100.0
    ):
        return "ARCHIVED_SIMULATOR_TRACE_REPRODUCED"
    if summary["missing_archived_trades"] == 0 and summary["extra_trace_trades"] == 0 and summary["quantity_mismatch_count"] > 0:
        return "CLEAR_PATCH_AVAILABLE_SIZING_RULE"
    if summary["missing_archived_trades"] or summary["extra_trace_trades"]:
        return "CLEAR_PATCH_AVAILABLE_SELECTION_RULE"
    return "LOCAL_FIELDS_STILL_INSUFFICIENT"


def markdown_table(df: pd.DataFrame, max_rows: int = 30) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("")
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        values = [str(row[col]).replace("|", "/") for col in view.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(
    *,
    summary_df: pd.DataFrame,
    mutation_risk: pd.DataFrame,
    sizing_window: pd.DataFrame,
    selected_window: pd.DataFrame,
    conclusion: str,
) -> None:
    summary = summary_df.iloc[0].to_dict()
    report = f"""# Old Pool A Archived Simulator Trace Wrapper

Research-only trace extraction. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, archive canonical files, `archive/walk_forward_trades.csv`, `archive/walk_forward_equity.csv`, or `archive/walk_forward_oos_signals.parquet` was modified.

## Executive Verdict
- Conclusion: `{conclusion}`
- Archived simulator trace reproduced: `{conclusion == 'ARCHIVED_SIMULATOR_TRACE_REPRODUCED'}`
- First mismatch date: `{summary.get('first_mismatch_date', '')}`
- Archived trades / trace trades: `{summary.get('archived_trade_count')}` / `{summary.get('trace_trade_count')}`
- Exact trade match count: `{summary.get('exact_trade_match_count')}`
- Missing archived trades: `{summary.get('missing_archived_trades')}`
- Extra trace trades: `{summary.get('extra_trace_trades')}`
- Quantity mismatches: `{summary.get('quantity_mismatch_count')}`
- Archive final equity / trace final equity: `{summary.get('archive_final_equity')}` / `{summary.get('trace_final_equity')}`
- Final equity diff: `{summary.get('final_equity_diff')}`

## Archived Rule Copy
- Capital initialization: `{INITIAL_CAPITAL:,.2f}`
- Slot rule: `MAX_OPEN_POSITIONS = {MAX_OPEN_POSITIONS}`
- Ranking: `Probability descending; archived_signal_row_id ascending in this safe copy to preserve exported row order`
- Filter: `Probability >= Dynamic_Threshold`, `Volume >= {MIN_ENTRY_VOLUME}`, ticker not already open at day start
- Sizing: `shares = min(floor(risk_amount/risk_per_share), floor(capital_cap/entry_price), floor(cash/entry_price))`
- Risk amount: `{RISK_PER_TRADE_PCT:.2%}` of current equity before same-day entries
- Capital cap: `{MAX_POSITION_FRACTION:.2%}` of current equity before same-day entries
- Exit order: exits are processed before new entries on each trading day
- Exit rules: stop loss, take profit, then `{HOLD_DAYS}`-day time exit
- Friction: `{FRICTION_PCT:.2%}` of entry value charged at exit, matching archived simulator code

## Mutation Risk
{markdown_table(mutation_risk, max_rows=20)}

## Late-Window Sizing Trace Preview
{markdown_table(sizing_window, max_rows=40)}

## Late-Window Candidate Decision Preview
{markdown_table(selected_window, max_rows=40)}

## Recommendation
- If conclusion is `ARCHIVED_SIMULATOR_TRACE_REPRODUCED`, patch the full-span replay to use this simulator copy's from-scratch cash/slot loop instead of start-state seeded replay state.
- If mismatches remain, use `old_pool_a_archived_sim_trace_sizing.csv` to compare exact `cash_before_entry`, slot count, and share sizing against the full-span replay.
- Keep all outputs research-only until central PIT/data-integrity blockers are resolved.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""
    REPORT_OUT.write_text(report, encoding="utf-8")


def main() -> None:
    configure_stdout()
    PIT_REPORTS.mkdir(parents=True, exist_ok=True)

    inventory = build_inventory()
    mutation_risk = build_mutation_risk()
    trace_trades, trace_daily, events, candidates, sizing = run_trace()
    diff, summary = compare_to_archive(trace_trades, trace_daily)
    conclusion = determine_conclusion(summary)
    summary["conclusion"] = conclusion
    summary["trace_start_minimum_output_window"] = TRACE_START_MINIMUM.date().isoformat()
    summary["trace_end"] = TRACE_END.date().isoformat()
    summary["input_signal_source"] = rel(ARCHIVED_OOS_CSV)
    summary_df = pd.DataFrame([summary])

    events_window = select_trace_window(events, ["date", "entry_date"])
    daily_window = select_trace_window(trace_daily, ["Date"])
    candidates_window = select_trace_window(candidates, ["date"])
    sizing_window = select_trace_window(sizing, ["date"])

    inventory.to_csv(INVENTORY_OUT, index=False)
    mutation_risk.to_csv(MUTATION_RISK_OUT, index=False)
    events_window.to_csv(EVENTS_OUT, index=False)
    daily_window.to_csv(DAILY_STATE_OUT, index=False)
    candidates_window.to_csv(SELECTED_CANDIDATES_OUT, index=False)
    sizing_window.to_csv(SIZING_OUT, index=False)
    summary_df.to_csv(SUMMARY_OUT, index=False)
    write_report(
        summary_df=summary_df,
        mutation_risk=mutation_risk,
        sizing_window=sizing_window.head(40),
        selected_window=candidates_window.head(40),
        conclusion=conclusion,
    )
    print(f"Wrote archived simulator trace wrapper outputs to {rel(PIT_REPORTS)}")


if __name__ == "__main__":
    main()
