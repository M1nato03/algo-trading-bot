"""Research-only Old Pool A PIT-clean walk-forward rerun.

This script does not enable live trading, place orders, call broker or
execution code, mutate production JSON state, or modify live Pool A / Pool B /
router / scanner / executor logic.

Important reconstruction note:
- The original old Pool A replay was validated end to end from the archived OOS
  parquet and master-history parquet in prior research.
- In this local runtime, direct parquet replay is not available.
- This script therefore runs an exact event-driven rerun from 2020-01-01
  onward using:
    1. the canonical normalized OOS signal export already derived from the
       archived parquet, and
    2. the local raw OHLCV cache CSV with High/Low/Close/Volume.
- Pre-2020 full-engine rerun remains unavailable from local non-parquet inputs,
  so the report clearly labels the replay as exact for the 2020-01-01 to
  2026-04-30 slice, not the full 2017-2026 span.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import math
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research import build_pit_universe as pit


ARCHIVE = ROOT / "archive"
REPORTS = ROOT / "reports"
PIT_REPORTS = REPORTS / "pit_universe"
ADAPTER_REPORTS = REPORTS / "pool_a_champion_adapter"

SIGNALS_CSV = ADAPTER_REPORTS / "old_pool_a_champion_signals.csv"
RAW_PRICE_CSV = ARCHIVE / "raw_nifty500_cache.csv"
ORIGINAL_TRADES_CSV = ARCHIVE / "walk_forward_trades.csv"
ORIGINAL_EQUITY_CSV = ARCHIVE / "walk_forward_equity.csv"

COVERAGE_AUDIT = PIT_REPORTS / "old_pool_a_pit_coverage_audit.csv"
MISSING_MEMBERSHIP = PIT_REPORTS / "old_pool_a_pit_missing_membership.csv"
VIOLATION_LEDGER = PIT_REPORTS / "old_pool_a_pit_violation_ledger.csv"
UNRESOLVED_LEDGER = PIT_REPORTS / "old_pool_a_pit_unresolved_gap_ledger.csv"
FINAL_STATUS = PIT_REPORTS / "old_pool_a_pit_final_status_summary.csv"
PIT_MEMBERSHIP = PIT_REPORTS / "pit_index_membership.csv"
APPROX_SENSITIVITY = PIT_REPORTS / "old_pool_a_pit_clean_sensitivity_results.csv"
ACCEPTED_LEDGER = PIT_REPORTS / "old_pool_a_pit_accepted_evidence_ledger.csv"

SYMBOL_POLICY_OUT = PIT_REPORTS / "old_pool_a_pit_clean_wf_symbol_policy.csv"
TRADE_LEDGER_OUT = PIT_REPORTS / "old_pool_a_pit_clean_wf_trade_ledger.csv"
EQUITY_CURVE_OUT = PIT_REPORTS / "old_pool_a_pit_clean_wf_equity_curve.csv"
METRICS_OUT = PIT_REPORTS / "old_pool_a_pit_clean_wf_metrics.csv"
COMPARISON_OUT = PIT_REPORTS / "old_pool_a_pit_clean_wf_comparison.csv"
REJECTED_SIGNALS_OUT = PIT_REPORTS / "old_pool_a_pit_clean_wf_rejected_signals.csv"
REPORT_OUT = PIT_REPORTS / "old_pool_a_pit_clean_wf_report.md"

INITIAL_CAPITAL = 1_000_000.0
MAX_OPEN_POSITIONS = 10
RISK_PER_TRADE_PCT = 0.02
MAX_POSITION_FRACTION = 0.20
MIN_ENTRY_VOLUME = 500_000
TAKE_PROFIT_MULTIPLIER = 3.0
STOP_LOSS_MULTIPLIER = 2.0
HOLD_DAYS = 20
FRICTION_PCT = 0.0015

RAW_PRICE_START = pd.Timestamp("2020-01-01")

VARIANTS = [
    "ORIGINAL_REPLAY",
    "PIT_SAFE_ONLY",
    "PIT_SAFE_PLUS_LOW_PRIORITY_OOS",
    "PIT_SAFE_PLUS_PENDING_HIGH_PRIORITY_DIAGNOSTIC",
]

APPROX_VARIANT_MAP = {
    "ORIGINAL_REPLAY": "ORIGINAL_REPORTED",
    "PIT_SAFE_ONLY": "DROP_ALL_UNRESOLVED_AND_VIOLATION",
    "PIT_SAFE_PLUS_LOW_PRIORITY_OOS": "LOOSE_DIAGNOSTIC_KEEP_LOW_PRIORITY_OOS_ONLY",
    "PIT_SAFE_PLUS_PENDING_HIGH_PRIORITY_DIAGNOSTIC": "",
}


@dataclass
class VariantRun:
    trades: pd.DataFrame
    equity: pd.DataFrame
    rejections: pd.DataFrame
    metrics: dict[str, Any]
    carry_notes: list[str]


def read_csv_safe(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def clean_ticker(value: Any) -> str:
    return str(value).strip().upper().replace(".NS", "").replace(".BO", "")


def parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def safe_str(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def pct_return(start_value: float, end_value: float) -> float:
    if start_value <= 0:
        return math.nan
    return ((end_value / start_value) - 1.0) * 100.0


def cagr_pct(start_value: float, end_value: float, start_date: pd.Timestamp, end_date: pd.Timestamp) -> float:
    days = max(int((end_date - start_date).days), 1)
    years = days / 365.25
    if start_value <= 0 or end_value <= 0 or years <= 0:
        return math.nan
    return (((end_value / start_value) ** (1.0 / years)) - 1.0) * 100.0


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


def load_symbol_policy() -> pd.DataFrame:
    coverage = read_csv_safe(COVERAGE_AUDIT).fillna("")
    unresolved = read_csv_safe(UNRESOLVED_LEDGER).fillna("")
    violations = read_csv_safe(VIOLATION_LEDGER).fillna("")
    accepted = read_csv_safe(ACCEPTED_LEDGER).fillna("")
    membership = read_csv_safe(PIT_MEMBERSHIP).fillna("")
    original_trades = read_csv_safe(ORIGINAL_TRADES_CSV).fillna("")

    coverage["symbol"] = coverage["symbol"].map(pit.normalize_symbol)
    unresolved["symbol"] = unresolved["symbol"].map(pit.normalize_symbol)
    violations["symbol"] = violations["symbol"].map(pit.normalize_symbol)
    accepted["symbol"] = accepted["symbol"].map(pit.normalize_symbol)
    membership["symbol"] = membership["symbol"].map(pit.normalize_symbol)
    original_trades["symbol"] = original_trades.get("ticker", pd.Series(dtype=str)).map(pit.normalize_symbol)

    accepted_symbols = set(accepted["symbol"])
    unresolved_map = {row["symbol"]: row.to_dict() for _, row in unresolved.iterrows()}
    violation_map = {row["symbol"]: row.to_dict() for _, row in violations.iterrows()}
    membership_counts = membership.groupby("symbol").size().to_dict()
    trade_counts = original_trades.groupby("symbol").size().to_dict()

    symbols = sorted(set(coverage["symbol"]).union(set(original_trades["symbol"])))
    rows: list[dict[str, Any]] = []
    for symbol in symbols:
        cov = coverage.loc[coverage["symbol"] == symbol]
        cov_row = cov.iloc[0].to_dict() if not cov.empty else {}
        unresolved_row = unresolved_map.get(symbol, {})
        violation_row = violation_map.get(symbol, {})
        priority = safe_str(unresolved_row.get("priority"))

        if symbol in violation_map and safe_str(violation_row.get("status")) == "LIKELY_REAL_PIT_VIOLATION":
            policy = "KNOWN_PIT_VIOLATION"
        elif symbol in accepted_symbols:
            policy = "ACCEPTED_MANUAL_EVIDENCE"
        elif symbol in unresolved_map:
            if priority == "HIGH":
                policy = "UNRESOLVED_HIGH_PRIORITY"
            elif priority == "MEDIUM":
                policy = "UNRESOLVED_MEDIUM_PRIORITY"
            elif priority == "LOW":
                policy = "OOS_ONLY_NO_TRADES" if int(unresolved_row.get("trade_count", 0) or 0) == 0 else "UNRESOLVED_LOW_PRIORITY"
            else:
                policy = "UNRESOLVED_MEDIUM_PRIORITY"
        else:
            policy = "PIT_COVERED"

        rows.append(
            {
                "symbol": symbol,
                "pit_policy_class": policy,
                "trade_count": int(trade_counts.get(symbol, cov_row.get("trade_count", 0) or 0)),
                "coverage_status": cov_row.get("coverage_status", ""),
                "membership_interval_count": int(membership_counts.get(symbol, 0)),
                "first_old_pool_a_evidence_date": cov_row.get("first_old_pool_a_evidence_date", ""),
                "last_old_pool_a_evidence_date": cov_row.get("last_old_pool_a_evidence_date", ""),
                "likely_required_evidence": unresolved_row.get("likely_required_evidence", ""),
                "priority": priority,
                "violation_type": violation_row.get("violation_type", ""),
                "violation_status": violation_row.get("status", ""),
                "candidate_membership_start": violation_row.get("candidate_membership_start", ""),
                "policy_reason": (
                    "Covered by PIT membership intervals."
                    if policy == "PIT_COVERED"
                    else "Covered by accepted manual evidence."
                    if policy == "ACCEPTED_MANUAL_EVIDENCE"
                    else "Known likely PIT timing violation."
                    if policy == "KNOWN_PIT_VIOLATION"
                    else "Unresolved PIT evidence gap."
                ),
            }
        )
    return pd.DataFrame(rows).sort_values(["pit_policy_class", "symbol"]).reset_index(drop=True)


def load_membership_intervals() -> dict[str, list[tuple[pd.Timestamp, pd.Timestamp, str]]]:
    membership = read_csv_safe(PIT_MEMBERSHIP).fillna("")
    if membership.empty:
        return {}

    membership["symbol"] = membership["symbol"].map(pit.normalize_symbol)
    membership["membership_start"] = pd.to_datetime(membership["membership_start"], errors="coerce")
    membership["membership_end"] = pd.to_datetime(membership["membership_end"], errors="coerce")
    intervals: dict[str, list[tuple[pd.Timestamp, pd.Timestamp, str]]] = {}
    for _, row in membership.iterrows():
        symbol = row["symbol"]
        start = row["membership_start"]
        end = row["membership_end"]
        if pd.isna(start):
            continue
        if pd.isna(end):
            end = pd.Timestamp.max.normalize()
        intervals.setdefault(symbol, []).append((pd.Timestamp(start), pd.Timestamp(end), safe_str(row.get("index_name", ""))))
    return intervals


def is_member_on_date(symbol: str, date_value: pd.Timestamp, intervals: dict[str, list[tuple[pd.Timestamp, pd.Timestamp, str]]]) -> bool:
    for start, end, _ in intervals.get(symbol, []):
        if start <= date_value <= end:
            return True
    return False


def load_signals() -> pd.DataFrame:
    signals = read_csv_safe(SIGNALS_CSV)
    if signals.empty:
        raise FileNotFoundError(f"Missing canonical signal export: {SIGNALS_CSV}")

    signals = signals.copy()
    signals["date"] = pd.to_datetime(signals["date"], errors="coerce")
    signals["candidate_symbol"] = signals["candidate_symbol"].map(clean_ticker)
    signals["probability_score"] = pd.to_numeric(signals["probability_score"], errors="coerce")
    signals["threshold_used"] = pd.to_numeric(signals["threshold_used"], errors="coerce")
    signals["stop_loss"] = pd.to_numeric(signals["stop_loss"], errors="coerce")
    signals["take_profit"] = pd.to_numeric(signals["take_profit"], errors="coerce")
    signals["entry_allowed"] = signals["entry_allowed"].map(parse_bool)
    signals["volume_pass"] = signals["volume_veto_result"].astype(str).str.upper().eq("PASS_VOLUME_VETO")
    signals["atr_14"] = (signals["take_profit"] - signals["stop_loss"]) / (TAKE_PROFIT_MULTIPLIER + STOP_LOSS_MULTIPLIER)
    signals["entry_price"] = signals["stop_loss"] + (STOP_LOSS_MULTIPLIER * signals["atr_14"])
    signals["probability_gate_pass"] = signals["probability_score"].ge(signals["threshold_used"])
    signals["gate_allowed"] = (
        signals["entry_allowed"]
        & signals["probability_gate_pass"]
        & signals["volume_pass"]
        & signals["entry_price"].gt(0)
        & signals["atr_14"].gt(0)
    )
    signals = signals.dropna(subset=["date", "candidate_symbol", "probability_score", "threshold_used"])
    signals = signals.sort_values(["date", "probability_score", "candidate_symbol"], ascending=[True, False, True]).reset_index(drop=True)
    return signals


def load_prices() -> pd.DataFrame:
    prices = read_csv_safe(RAW_PRICE_CSV, usecols=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"])
    if prices.empty:
        raise FileNotFoundError(f"Missing raw OHLCV cache CSV: {RAW_PRICE_CSV}")
    prices["Date"] = pd.to_datetime(prices["Date"], errors="coerce")
    prices["Ticker"] = prices["Ticker"].map(clean_ticker)
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        prices[col] = pd.to_numeric(prices[col], errors="coerce")
    prices = prices.dropna(subset=["Date", "Ticker", "High", "Low", "Close"]).sort_values(["Ticker", "Date"]).reset_index(drop=True)
    return prices


def build_price_lookups(
    prices: pd.DataFrame,
) -> tuple[dict[str, pd.DataFrame], dict[tuple[str, pd.Timestamp], int], dict[pd.Timestamp, dict[str, dict[str, float]]]]:
    ticker_frames: dict[str, pd.DataFrame] = {}
    row_lookup: dict[tuple[str, pd.Timestamp], int] = {}
    daily_lookup: dict[pd.Timestamp, dict[str, dict[str, float]]] = {}
    for ticker, group in prices.groupby("Ticker", sort=False):
        frame = group.sort_values("Date").reset_index(drop=True)
        ticker_frames[ticker] = frame
        for idx, row in frame.iterrows():
            date_value = pd.Timestamp(row["Date"])
            row_lookup[(ticker, date_value)] = int(idx)
            daily_lookup.setdefault(date_value, {})[ticker] = {
                "Open": float(row["Open"]) if pd.notna(row["Open"]) else np.nan,
                "High": float(row["High"]),
                "Low": float(row["Low"]),
                "Close": float(row["Close"]),
                "Volume": float(row["Volume"]) if pd.notna(row["Volume"]) else np.nan,
            }
    return ticker_frames, row_lookup, daily_lookup


def load_original_context() -> tuple[pd.DataFrame, pd.DataFrame]:
    trades = read_csv_safe(ORIGINAL_TRADES_CSV)
    equity = read_csv_safe(ORIGINAL_EQUITY_CSV)
    if not trades.empty:
        trades["entry_date"] = pd.to_datetime(trades["entry_date"], errors="coerce")
        trades["exit_date"] = pd.to_datetime(trades["exit_date"], errors="coerce")
        trades["ticker"] = trades["ticker"].map(clean_ticker)
        for col in [
            "entry_probability",
            "entry_threshold",
            "dist_sma_200",
            "entry_volume",
            "risk_amount",
            "risk_per_share",
            "capital_cap",
            "shares",
            "entry_price",
            "exit_price",
            "atr_14",
            "initial_stop_loss_price",
            "stop_loss_price",
            "take_profit_price",
            "holding_days",
            "entry_value",
            "exit_value",
            "gross_pnl",
            "friction_cost",
            "net_pnl",
            "cash_after_exit",
        ]:
            if col in trades.columns:
                trades[col] = pd.to_numeric(trades[col], errors="coerce")
    if not equity.empty:
        equity["Date"] = pd.to_datetime(equity["Date"], errors="coerce")
        for col in ["Cash", "Open_Positions", "Open_Market_Value", "Total_Equity", "Running_Max", "Drawdown_Pct"]:
            if col in equity.columns:
                equity[col] = pd.to_numeric(equity[col], errors="coerce")
    return trades, equity


def pit_gate(
    *,
    symbol: str,
    date_value: pd.Timestamp,
    variant: str,
    policy_map: dict[str, dict[str, Any]],
    membership_intervals: dict[str, list[tuple[pd.Timestamp, pd.Timestamp, str]]],
) -> tuple[bool, str, str]:
    policy = policy_map.get(symbol, {})
    pit_class = safe_str(policy.get("pit_policy_class", "UNKNOWN"))
    candidate_start = pd.to_datetime(policy.get("candidate_membership_start"), errors="coerce")
    member_on_date = is_member_on_date(symbol, date_value, membership_intervals)

    if variant == "ORIGINAL_REPLAY":
        return True, "NO_PIT_FILTER_ORIGINAL_REPLAY", pit_class

    if pit_class in {"PIT_COVERED", "ACCEPTED_MANUAL_EVIDENCE"} and member_on_date:
        return True, "STRICT_PIT_INTERVAL_PASS", pit_class

    if pit_class == "KNOWN_PIT_VIOLATION":
        if pd.notna(candidate_start) and date_value < candidate_start:
            return False, "PRE_MEMBERSHIP_TRADE", pit_class
        return False, "KNOWN_PIT_VIOLATION_NOT_STRICT_SAFE", pit_class

    if variant == "PIT_SAFE_ONLY":
        return False, "STRICT_PIT_EVIDENCE_REQUIRED", pit_class

    if variant == "PIT_SAFE_PLUS_LOW_PRIORITY_OOS":
        if pit_class == "OOS_ONLY_NO_TRADES":
            return True, "LOW_PRIORITY_OOS_DIAGNOSTIC_ALLOW", pit_class
        return False, "STRICT_PIT_EVIDENCE_REQUIRED", pit_class

    if variant == "PIT_SAFE_PLUS_PENDING_HIGH_PRIORITY_DIAGNOSTIC":
        if pit_class == "OOS_ONLY_NO_TRADES":
            return True, "LOW_PRIORITY_OOS_DIAGNOSTIC_ALLOW", pit_class
        if pit_class == "UNRESOLVED_HIGH_PRIORITY":
            return True, "HIGH_PRIORITY_PENDING_DIAGNOSTIC_ALLOW", pit_class
        return False, "STRICT_PIT_EVIDENCE_REQUIRED", pit_class

    return False, "UNKNOWN_VARIANT", pit_class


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


def total_equity(cash: float, open_positions: list[dict[str, Any]], daily_prices: dict[str, dict[str, float]]) -> float:
    return cash + mark_to_market(open_positions, daily_prices)


def close_position(
    *,
    variant: str,
    position: dict[str, Any],
    exit_date: pd.Timestamp,
    exit_price: float,
    exit_reason: str,
    cash: float,
    trades: list[dict[str, Any]],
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
            "variant": variant,
            "entry_date": position["entry_date"].strftime("%Y-%m-%d"),
            "exit_date": exit_date.strftime("%Y-%m-%d"),
            "ticker": position["ticker"],
            "carry_in_position": bool(position.get("carry_in_position", False)),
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
            "initial_stop_loss_price": round(float(position["initial_stop_loss_price"]), 4),
            "stop_loss_price": round(float(position["stop_loss_price"]), 4),
            "take_profit_price": round(float(position["take_profit_price"]), 4),
            "holding_days": int(position.get("holding_days", 0)),
            "entry_value": round(entry_value, 2),
            "exit_value": round(exit_value, 2),
            "gross_pnl": round(gross_pnl, 2),
            "friction_cost": round(friction_cost, 2),
            "net_pnl": round(net_pnl, 2),
            "cash_after_exit": round(new_cash, 2),
            "pit_policy_class": position.get("pit_policy_class", ""),
            "pit_gate_status": position.get("pit_gate_status", ""),
            "signal_source": "reports/pool_a_champion_adapter/old_pool_a_champion_signals.csv",
            "price_source": "archive/raw_nifty500_cache.csv",
        }
    )
    return new_cash


def process_exits(
    *,
    variant: str,
    current_date: pd.Timestamp,
    open_positions: list[dict[str, Any]],
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    cash: float,
    trades: list[dict[str, Any]],
) -> float:
    survivors: list[dict[str, Any]] = []
    for position in open_positions:
        ticker = position["ticker"]
        anchor_exit_date = position.get("anchor_exit_date")
        if pd.notna(anchor_exit_date) and current_date >= pd.Timestamp(anchor_exit_date):
            position["holding_days"] = int(position.get("anchor_total_holding_days", position.get("holding_days", 0)))
            cash = close_position(
                variant=variant,
                position=position,
                exit_date=pd.Timestamp(anchor_exit_date),
                exit_price=float(position["anchor_exit_price"]),
                exit_reason=safe_str(position.get("anchor_exit_reason", "ANCHOR_EXIT")),
                cash=cash,
                trades=trades,
            )
            continue

        ticker_df = ticker_frames.get(ticker)
        current_idx = row_lookup.get((ticker, current_date))
        if ticker_df is None or current_idx is None:
            survivors.append(position)
            continue

        days_held = int(current_idx) - int(position["entry_index"])
        if days_held <= 0:
            survivors.append(position)
            continue

        row = ticker_df.iloc[current_idx]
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
            variant=variant,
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
    variant: str,
    current_date: pd.Timestamp,
    signal: pd.Series,
    pit_policy_class: str,
    rejection_stage: str,
    rejection_reason: str,
    detail: str,
    cash: float,
    open_positions: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "variant": variant,
        "date": current_date.strftime("%Y-%m-%d"),
        "candidate_symbol": signal.get("candidate_symbol", ""),
        "probability_score": signal.get("probability_score", np.nan),
        "threshold_used": signal.get("threshold_used", np.nan),
        "regime_state": signal.get("regime_state", "UNKNOWN"),
        "pit_policy_class": pit_policy_class,
        "rejection_stage": rejection_stage,
        "rejection_reason": rejection_reason,
        "detail": detail,
        "cash": round(float(cash), 2),
        "open_positions": len(open_positions),
        "source_reason_codes": signal.get("reason_codes", ""),
    }


def open_new_positions(
    *,
    variant: str,
    current_date: pd.Timestamp,
    day_signals: pd.DataFrame,
    cash: float,
    open_positions: list[dict[str, Any]],
    daily_prices: dict[str, dict[str, float]],
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    rejections: list[dict[str, Any]],
    policy_map: dict[str, dict[str, Any]],
    membership_intervals: dict[str, list[tuple[pd.Timestamp, pd.Timestamp, str]]],
) -> float:
    if day_signals.empty:
        return cash

    current_equity = total_equity(cash, open_positions, daily_prices)
    open_tickers = {position["ticker"] for position in open_positions}
    if "archived_signal_row_id" in day_signals.columns:
        ranked = day_signals.sort_values(
            ["probability_score", "archived_signal_row_id"],
            ascending=[False, True],
            kind="mergesort",
        )
    else:
        ranked = day_signals.sort_values(["probability_score", "candidate_symbol"], ascending=[False, True], kind="mergesort")

    for _, signal in ranked.iterrows():
        ticker = clean_ticker(signal["candidate_symbol"])
        pit_allowed, pit_gate_status, pit_policy_class = pit_gate(
            symbol=ticker,
            date_value=current_date,
            variant=variant,
            policy_map=policy_map,
            membership_intervals=membership_intervals,
        )
        if not pit_allowed:
            rejections.append(
                rejection_row(
                    variant=variant,
                    current_date=current_date,
                    signal=signal,
                    pit_policy_class=pit_policy_class,
                    rejection_stage="PIT_GATE",
                    rejection_reason=pit_gate_status,
                    detail="Signal blocked by PIT evidence eligibility rule.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            continue

        if not bool(signal.get("probability_gate_pass", False)):
            rejections.append(
                rejection_row(
                    variant=variant,
                    current_date=current_date,
                    signal=signal,
                    pit_policy_class=pit_policy_class,
                    rejection_stage="ENTRY_GATE",
                    rejection_reason="BELOW_THRESHOLD",
                    detail="Probability below dynamic threshold.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            continue

        if not bool(signal.get("volume_pass", False)):
            rejections.append(
                rejection_row(
                    variant=variant,
                    current_date=current_date,
                    signal=signal,
                    pit_policy_class=pit_policy_class,
                    rejection_stage="ENTRY_GATE",
                    rejection_reason="VOLUME_VETO",
                    detail="Volume veto failed.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            continue

        if not bool(signal.get("gate_allowed", False)):
            rejections.append(
                rejection_row(
                    variant=variant,
                    current_date=current_date,
                    signal=signal,
                    pit_policy_class=pit_policy_class,
                    rejection_stage="ENTRY_GATE",
                    rejection_reason="SIGNAL_GATE_BLOCK",
                    detail="Canonical signal export marks entry as not gate-allowed.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            continue

        if ticker in open_tickers:
            rejections.append(
                rejection_row(
                    variant=variant,
                    current_date=current_date,
                    signal=signal,
                    pit_policy_class=pit_policy_class,
                    rejection_stage="PORTFOLIO_GATE",
                    rejection_reason="DUPLICATE_TICKER",
                    detail="Ticker already open in portfolio.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            continue

        if len(open_positions) >= MAX_OPEN_POSITIONS:
            rejections.append(
                rejection_row(
                    variant=variant,
                    current_date=current_date,
                    signal=signal,
                    pit_policy_class=pit_policy_class,
                    rejection_stage="PORTFOLIO_GATE",
                    rejection_reason="MAX_POSITIONS",
                    detail=f"Max open positions reached: {MAX_OPEN_POSITIONS}.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            continue

        entry_idx = row_lookup.get((ticker, current_date))
        if entry_idx is None or ticker not in ticker_frames:
            rejections.append(
                rejection_row(
                    variant=variant,
                    current_date=current_date,
                    signal=signal,
                    pit_policy_class=pit_policy_class,
                    rejection_stage="PORTFOLIO_GATE",
                    rejection_reason="MISSING_PRICE",
                    detail="No matching OHLCV row for ticker/date in raw cache.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            continue

        entry_price = float(signal.get("entry_price", np.nan))
        atr_value = float(signal.get("atr_14", np.nan))
        if entry_price <= 0 or atr_value <= 0 or not np.isfinite(entry_price + atr_value):
            rejections.append(
                rejection_row(
                    variant=variant,
                    current_date=current_date,
                    signal=signal,
                    pit_policy_class=pit_policy_class,
                    rejection_stage="PORTFOLIO_GATE",
                    rejection_reason="INVALID_SIZE_INPUT",
                    detail="Cannot derive positive entry price and ATR for sizing.",
                    cash=cash,
                    open_positions=open_positions,
                )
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
            reason = "CASH_LIMIT" if cash_shares <= 0 else "INVALID_SIZE_INPUT"
            rejections.append(
                rejection_row(
                    variant=variant,
                    current_date=current_date,
                    signal=signal,
                    pit_policy_class=pit_policy_class,
                    rejection_stage="PORTFOLIO_GATE",
                    rejection_reason=reason,
                    detail=f"Computed shares <= 0. risk_shares={risk_shares}, cap_shares={cap_shares}, cash_shares={cash_shares}.",
                    cash=cash,
                    open_positions=open_positions,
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
                "initial_stop_loss_price": float(signal["stop_loss"]),
                "stop_loss_price": float(signal["stop_loss"]),
                "take_profit_price": float(signal["take_profit"]),
                "probability": float(signal["probability_score"]),
                "entry_threshold": float(signal["threshold_used"]),
                "entry_regime": str(signal.get("regime_state", "UNKNOWN")),
                "dist_sma_200": float(signal.get("dist_sma_200", np.nan)),
                "entry_volume": float(signal.get("entry_volume", np.nan)),
                "risk_amount": risk_amount,
                "risk_per_share": risk_per_share,
                "capital_cap": capital_cap,
                "last_close": entry_price,
                "holding_days": 0,
                "fold": int(signal["fold"]) if "fold" in signal.index and pd.notna(signal["fold"]) else None,
                "test_year": int(signal["test_year"]) if "test_year" in signal.index and pd.notna(signal["test_year"]) else None,
                "carry_in_position": False,
                "pit_policy_class": pit_policy_class,
                "pit_gate_status": pit_gate_status,
            }
        )
        open_tickers.add(ticker)

    return cash


def build_initial_state(
    *,
    variant: str,
    replay_start: pd.Timestamp,
    original_trades: pd.DataFrame,
    original_equity: pd.DataFrame,
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    policy_map: dict[str, dict[str, Any]],
    membership_intervals: dict[str, list[tuple[pd.Timestamp, pd.Timestamp, str]]],
    daily_lookup: dict[pd.Timestamp, dict[str, dict[str, float]]],
) -> tuple[float, list[dict[str, Any]], list[str], bool]:
    carry_notes: list[str] = []
    equity_row = original_equity.loc[original_equity["Date"] == replay_start]
    if equity_row.empty:
        raise ValueError(f"Original equity CSV has no row for replay start {replay_start.date()}.")

    start_cash = float(equity_row.iloc[0]["Cash"])
    overlapping = original_trades[
        (original_trades["entry_date"] < replay_start) & (original_trades["exit_date"] >= replay_start)
    ].copy()

    positions: list[dict[str, Any]] = []
    exact_start = True
    for _, row in overlapping.iterrows():
        ticker = clean_ticker(row["ticker"])
        entry_idx = row_lookup.get((ticker, pd.Timestamp(row["entry_date"])))
        carry_anchor = False
        if entry_idx is None:
            entry_idx = row_lookup.get((ticker, replay_start))
            carry_anchor = entry_idx is not None
        if entry_idx is None:
            exact_start = False
            carry_notes.append(f"Missing entry index and replay-start anchor for carry-in position {ticker} on {pd.Timestamp(row['entry_date']).date()}.")
            continue

        allowed, pit_gate_status, pit_policy_class = pit_gate(
            symbol=ticker,
            date_value=pd.Timestamp(row["entry_date"]),
            variant=variant,
            policy_map=policy_map,
            membership_intervals=membership_intervals,
        )

        if not allowed and variant != "ORIGINAL_REPLAY":
            exact_start = False
            start_price = daily_lookup.get(replay_start, {}).get(ticker, {}).get("Close", np.nan)
            if np.isfinite(start_price):
                start_cash += float(row["shares"]) * float(start_price)
                carry_notes.append(
                    f"Carry-in position {ticker} excluded for {variant}; starting cash adjusted by start-date market value only. Pre-2020 portfolio path remains unreconstructed."
                )
            else:
                carry_notes.append(
                    f"Carry-in position {ticker} excluded for {variant}; starting cash could not be fully adjusted because start-date market value was unavailable."
                )
            continue

        positions.append(
            {
                "ticker": ticker,
                "entry_date": pd.Timestamp(row["entry_date"]),
                "entry_index": int(entry_idx),
                "entry_price": float(row["entry_price"]),
                "shares": int(row["shares"]),
                "entry_value": float(row["entry_value"]),
                "atr_14": float(row["atr_14"]),
                "initial_stop_loss_price": float(row["initial_stop_loss_price"]),
                "stop_loss_price": float(row["stop_loss_price"]),
                "take_profit_price": float(row["take_profit_price"]),
                "probability": float(row["entry_probability"]),
                "entry_threshold": float(row["entry_threshold"]),
                "entry_regime": safe_str(row["entry_regime"]),
                "dist_sma_200": float(row["dist_sma_200"]) if pd.notna(row["dist_sma_200"]) else np.nan,
                "entry_volume": float(row["entry_volume"]) if pd.notna(row["entry_volume"]) else np.nan,
                "risk_amount": float(row["risk_amount"]) if pd.notna(row["risk_amount"]) else np.nan,
                "risk_per_share": float(row["risk_per_share"]) if pd.notna(row["risk_per_share"]) else np.nan,
                "capital_cap": float(row["capital_cap"]) if pd.notna(row["capital_cap"]) else np.nan,
                "last_close": float(row["entry_price"]),
                "holding_days": 0,
                "fold": int(row["fold"]) if "fold" in row.index and pd.notna(row["fold"]) else None,
                "test_year": int(row["test_year"]) if "test_year" in row.index and pd.notna(row["test_year"]) else None,
                "carry_in_position": True,
                "pit_policy_class": pit_policy_class,
                "pit_gate_status": pit_gate_status,
                "anchor_exit_date": pd.Timestamp(row["exit_date"]) if carry_anchor else pd.NaT,
                "anchor_exit_price": float(row["exit_price"]) if carry_anchor else np.nan,
                "anchor_exit_reason": safe_str(row["exit_reason"]) if carry_anchor else "",
                "anchor_total_holding_days": int(row["holding_days"]) if carry_anchor and pd.notna(row["holding_days"]) else 0,
            }
        )
        if carry_anchor:
            carry_notes.append(
                f"Carry-in position {ticker} entered before {replay_start.date()} is anchored to archived exit {pd.Timestamp(row['exit_date']).date()} because local raw OHLCV starts at {replay_start.date()}."
            )

    return start_cash, positions, carry_notes, exact_start


def compute_original_slice_metrics(
    original_trades: pd.DataFrame,
    original_equity: pd.DataFrame,
    replay_start: pd.Timestamp,
    replay_end: pd.Timestamp,
) -> dict[str, Any]:
    eq = original_equity[(original_equity["Date"] >= replay_start) & (original_equity["Date"] <= replay_end)].copy()
    if eq.empty:
        raise ValueError("Original equity slice is empty for requested replay window.")
    trade_slice = original_trades[(original_trades["exit_date"] >= replay_start) & (original_trades["entry_date"] <= replay_end)].copy()

    start_value = float(eq.iloc[0]["Total_Equity"])
    end_value = float(eq.iloc[-1]["Total_Equity"])
    return {
        "variant": "ORIGINAL_ARCHIVE_SLICE_REFERENCE",
        "start_date": replay_start.strftime("%Y-%m-%d"),
        "end_date": replay_end.strftime("%Y-%m-%d"),
        "trade_count": int(len(trade_slice)),
        "rejected_signal_count": math.nan,
        "final_equity": round(end_value, 2),
        "total_return_pct": round(pct_return(start_value, end_value), 4),
        "cagr_pct": round(cagr_pct(start_value, end_value, replay_start, replay_end), 4),
        "max_drawdown_pct": round(float(eq["Drawdown_Pct"].min()), 4),
        "win_rate_pct": round(float((trade_slice["net_pnl"] > 0).mean() * 100.0), 4) if not trade_slice.empty else math.nan,
        "turnover": round(
            float(
                trade_slice.loc[trade_slice["entry_date"] >= replay_start, "entry_value"].sum()
                + trade_slice.loc[trade_slice["exit_date"] >= replay_start, "exit_value"].sum()
            ),
            2,
        ),
        "return_delta_vs_original": 0.0,
        "drawdown_delta_vs_original": 0.0,
        "promotion_eligible": False,
        "reconstruction_status": "ARCHIVE_REFERENCE_2020_ONWARD",
        "reconstruction_scope": f"{replay_start.date()} to {replay_end.date()}",
        "notes": "Reference slice from archived original trade/equity outputs. Includes carry-in positions opened before 2020-01-01 and closed inside the replay window.",
    }


def run_variant(
    *,
    variant: str,
    signals: pd.DataFrame,
    prices: pd.DataFrame,
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    daily_lookup: dict[pd.Timestamp, dict[str, dict[str, float]]],
    replay_start: pd.Timestamp,
    policy_map: dict[str, dict[str, Any]],
    membership_intervals: dict[str, list[tuple[pd.Timestamp, pd.Timestamp, str]]],
    original_trades: pd.DataFrame,
    original_equity: pd.DataFrame,
) -> VariantRun:
    replay_signals = signals[signals["date"] >= replay_start].copy()
    if replay_signals.empty:
        raise ValueError("No replay signals available within the exact local OHLCV window.")

    final_signal_date = pd.Timestamp(replay_signals["date"].max())
    final_price_date = pd.Timestamp(prices["Date"].max())
    all_dates = sorted(date for date in daily_lookup.keys() if replay_start <= date <= final_price_date)
    signals_by_date = {
        pd.Timestamp(date): group.copy()
        for date, group in replay_signals.groupby("date", sort=True)
    }

    cash, open_positions, carry_notes, exact_start = build_initial_state(
        variant=variant,
        replay_start=replay_start,
        original_trades=original_trades,
        original_equity=original_equity,
        row_lookup=row_lookup,
        policy_map=policy_map,
        membership_intervals=membership_intervals,
        daily_lookup=daily_lookup,
    )
    trades: list[dict[str, Any]] = []
    rejections: list[dict[str, Any]] = []
    equity_rows: list[dict[str, Any]] = []

    for current_date in all_dates:
        daily_prices = daily_lookup.get(current_date, {})
        cash = process_exits(
            variant=variant,
            current_date=current_date,
            open_positions=open_positions,
            ticker_frames=ticker_frames,
            row_lookup=row_lookup,
            cash=cash,
            trades=trades,
        )

        if current_date <= final_signal_date:
            cash = open_new_positions(
                variant=variant,
                current_date=current_date,
                day_signals=signals_by_date.get(current_date, pd.DataFrame()),
                cash=cash,
                open_positions=open_positions,
                daily_prices=daily_prices,
                ticker_frames=ticker_frames,
                row_lookup=row_lookup,
                rejections=rejections,
                policy_map=policy_map,
                membership_intervals=membership_intervals,
            )

        open_market_value = mark_to_market(open_positions, daily_prices)
        total = cash + open_market_value
        equity_rows.append(
            {
                "variant": variant,
                "Date": current_date.strftime("%Y-%m-%d"),
                "Cash": round(cash, 2),
                "Open_Positions": len(open_positions),
                "Open_Market_Value": round(open_market_value, 2),
                "Total_Equity": round(total, 2),
            }
        )

    if open_positions:
        for position in list(open_positions):
            ticker = position["ticker"]
            ticker_df = ticker_frames.get(ticker)
            if ticker_df is None:
                continue
            current_idx = row_lookup.get((ticker, final_price_date), len(ticker_df) - 1)
            row = ticker_df.iloc[current_idx]
            position["holding_days"] = max(0, int(current_idx) - int(position["entry_index"]))
            cash = close_position(
                variant=variant,
                position=position,
                exit_date=pd.Timestamp(row["Date"]),
                exit_price=float(row["Close"]),
                exit_reason="FORCED_FINAL_EXIT",
                cash=cash,
                trades=trades,
            )
        open_positions.clear()
        equity_rows.append(
            {
                "variant": variant,
                "Date": final_price_date.strftime("%Y-%m-%d"),
                "Cash": round(cash, 2),
                "Open_Positions": 0,
                "Open_Market_Value": 0.0,
                "Total_Equity": round(cash, 2),
            }
        )

    equity = pd.DataFrame(equity_rows)
    equity["Date"] = pd.to_datetime(equity["Date"], errors="coerce")
    equity = equity.drop_duplicates(subset=["Date"], keep="last").sort_values("Date").reset_index(drop=True)
    equity["Running_Max"] = equity["Total_Equity"].cummax()
    equity["Drawdown_Pct"] = (equity["Total_Equity"] / equity["Running_Max"] - 1.0) * 100.0

    trades_df = pd.DataFrame(trades)
    rejections_df = pd.DataFrame(rejections)

    start_value = float(equity.iloc[0]["Total_Equity"])
    end_value = float(equity.iloc[-1]["Total_Equity"])
    reconstruction_status = (
        "EXACT_2020_ONWARD_RAW_CACHE"
        if exact_start
        else "PARTIAL_2020_ONWARD_WITH_CARRY_START_APPROXIMATION"
    )

    metrics = {
        "variant": variant,
        "start_date": replay_start.strftime("%Y-%m-%d"),
        "end_date": pd.Timestamp(equity.iloc[-1]["Date"]).strftime("%Y-%m-%d"),
        "trade_count": int(len(trades_df)),
        "rejected_signal_count": int(len(rejections_df)),
        "final_equity": round(end_value, 2),
        "total_return_pct": round(pct_return(start_value, end_value), 4),
        "cagr_pct": round(cagr_pct(start_value, end_value, replay_start, pd.Timestamp(equity.iloc[-1]["Date"])), 4),
        "max_drawdown_pct": round(float(equity["Drawdown_Pct"].min()), 4),
        "win_rate_pct": round(float((trades_df["net_pnl"] > 0).mean() * 100.0), 4) if not trades_df.empty else math.nan,
        "turnover": round(
            float(
                trades_df.loc[pd.to_datetime(trades_df["entry_date"], errors="coerce") >= replay_start, "entry_value"].sum()
                + trades_df.loc[pd.to_datetime(trades_df["exit_date"], errors="coerce") >= replay_start, "exit_value"].sum()
            ),
            2,
        ) if not trades_df.empty else 0.0,
        "promotion_eligible": False,
        "reconstruction_status": reconstruction_status,
        "reconstruction_scope": f"{replay_start.date()} to {pd.Timestamp(equity.iloc[-1]['Date']).date()}",
        "carry_start_exact": exact_start,
        "carry_notes": " | ".join(carry_notes),
    }
    return VariantRun(trades_df, equity, rejections_df, metrics, carry_notes)


def build_outputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, VariantRun], dict[str, Any]]:
    symbol_policy = load_symbol_policy()
    membership_intervals = load_membership_intervals()
    signals = load_signals()
    prices = load_prices()
    original_trades, original_equity = load_original_context()

    replay_start = max(RAW_PRICE_START, pd.Timestamp(prices["Date"].min()), pd.Timestamp(signals["date"].min()))
    replay_end = pd.Timestamp(prices["Date"].max())
    prices = prices[prices["Date"] >= replay_start].copy()

    policy_map = {
        row["symbol"]: row.to_dict()
        for _, row in symbol_policy.iterrows()
    }
    ticker_frames, row_lookup, daily_lookup = build_price_lookups(prices)
    original_slice = compute_original_slice_metrics(original_trades, original_equity, replay_start, replay_end)

    runs: dict[str, VariantRun] = {}
    for variant in VARIANTS:
        runs[variant] = run_variant(
            variant=variant,
            signals=signals,
            prices=prices,
            ticker_frames=ticker_frames,
            row_lookup=row_lookup,
            daily_lookup=daily_lookup,
            replay_start=replay_start,
            policy_map=policy_map,
            membership_intervals=membership_intervals,
            original_trades=original_trades,
            original_equity=original_equity,
        )

    metrics_rows: list[dict[str, Any]] = []
    comparison_rows: list[dict[str, Any]] = []
    trade_ledgers: list[pd.DataFrame] = []
    equity_curves: list[pd.DataFrame] = []
    rejected_ledgers: list[pd.DataFrame] = []

    baseline_metrics = runs["ORIGINAL_REPLAY"].metrics
    for variant, run in runs.items():
        metrics = run.metrics.copy()
        metrics["return_delta_vs_original"] = round(metrics["total_return_pct"] - baseline_metrics["total_return_pct"], 4)
        metrics["drawdown_delta_vs_original"] = round(metrics["max_drawdown_pct"] - baseline_metrics["max_drawdown_pct"], 4)
        metrics["raw_cache_price_start"] = replay_start.strftime("%Y-%m-%d")
        metrics["raw_cache_price_end"] = replay_end.strftime("%Y-%m-%d")
        metrics["full_span_exact"] = False
        metrics["full_span_note"] = "Local exact OHLCV replay is limited to 2020-01-01 onward because archive/nifty50_master_history.parquet is not accessible in this runtime."
        metrics_rows.append(metrics)

        approx_name = APPROX_VARIANT_MAP.get(variant, "")
        approx_df = read_csv_safe(APPROX_SENSITIVITY)
        approx_row = approx_df.loc[approx_df["variant"] == approx_name].iloc[0].to_dict() if approx_name and not approx_df.empty and (approx_df["variant"] == approx_name).any() else {}
        comparison_rows.append(
            {
                "variant": variant,
                "replay_scope": f"{replay_start.date()} to {replay_end.date()}",
                "archive_original_slice_return_pct": original_slice["total_return_pct"],
                "archive_original_slice_max_drawdown_pct": original_slice["max_drawdown_pct"],
                "variant_return_pct": metrics["total_return_pct"],
                "variant_max_drawdown_pct": metrics["max_drawdown_pct"],
                "return_delta_vs_archive_slice_pct_points": round(metrics["total_return_pct"] - original_slice["total_return_pct"], 4),
                "drawdown_delta_vs_archive_slice_pct_points": round(metrics["max_drawdown_pct"] - original_slice["max_drawdown_pct"], 4),
                "approx_reference_variant": approx_name,
                "approx_reference_return_pct": approx_row.get("total_return_pct", math.nan),
                "approx_reference_max_drawdown_pct": approx_row.get("max_drawdown_pct_approx", math.nan),
                "notes": (
                    "Approx reference is the earlier trade-ledger sensitivity study over the full span."
                    if approx_name
                    else "No direct full-span approximate counterpart."
                ),
            }
        )

        trade_ledgers.append(run.trades)
        equity_curves.append(run.equity)
        rejected_ledgers.append(run.rejections)

    metrics_df = pd.DataFrame(metrics_rows)
    comparison_df = pd.DataFrame(comparison_rows)
    trades_df = pd.concat(trade_ledgers, ignore_index=True) if trade_ledgers else pd.DataFrame()
    equity_df = pd.concat(equity_curves, ignore_index=True) if equity_curves else pd.DataFrame()
    rejected_df = pd.concat(rejected_ledgers, ignore_index=True) if rejected_ledgers else pd.DataFrame()
    return symbol_policy, trades_df, equity_df, metrics_df, runs, {
        "comparison_df": comparison_df,
        "rejected_df": rejected_df,
        "original_slice": original_slice,
        "replay_start": replay_start,
        "replay_end": replay_end,
        "final_status": read_csv_safe(FINAL_STATUS),
    }


def write_report(
    *,
    symbol_policy: pd.DataFrame,
    metrics_df: pd.DataFrame,
    comparison_df: pd.DataFrame,
    rejected_df: pd.DataFrame,
    runs: dict[str, VariantRun],
    original_slice: dict[str, Any],
    replay_start: pd.Timestamp,
    replay_end: pd.Timestamp,
    final_status: pd.DataFrame,
) -> None:
    pit_safe = metrics_df.loc[metrics_df["variant"] == "PIT_SAFE_ONLY"].iloc[0].to_dict()
    baseline = metrics_df.loc[metrics_df["variant"] == "ORIGINAL_REPLAY"].iloc[0].to_dict()
    medanta_rejections = rejected_df[
        (rejected_df["candidate_symbol"] == "MEDANTA")
        & (rejected_df["rejection_reason"].astype(str).str.contains("PRE_MEMBERSHIP_TRADE|KNOWN_PIT_VIOLATION", na=False))
    ].copy()
    dropped_summary = (
        rejected_df[rejected_df["rejection_stage"] == "PIT_GATE"]
        .groupby(["variant", "candidate_symbol", "rejection_reason"], observed=True)
        .size()
        .reset_index(name="rejected_signal_count")
        .sort_values(["variant", "rejected_signal_count", "candidate_symbol"], ascending=[True, False, True])
    )

    verdict = safe_str(final_status.iloc[0]["verdict"]) if not final_status.empty else "PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION"
    coverage = float(final_status.iloc[0]["strict_pit_coverage_after_manual_pct"]) if not final_status.empty else math.nan

    if replay_start > pd.Timestamp("2017-01-02"):
        recommendation = "NEEDS_FULL_ENGINE_RECONSTRUCTION"
    elif pit_safe["total_return_pct"] < 0:
        recommendation = "RETIRE_OLD_POOL_A_AS_PROMOTION_BASELINE"
    else:
        recommendation = "ACCEPT_AS_SHADOW_BASELINE_ONLY"

    edge_survives = bool(pit_safe["final_equity"] > original_slice["final_equity"] * 0.75)
    exactness_label = (
        "EXACT_2020_ONWARD_SLICE"
        if metrics_df["carry_start_exact"].fillna(False).all()
        else "PARTIAL_SLICE_WITH_CARRY_APPROXIMATION"
    )

    report = f"""# Old Pool A PIT-Clean Walk-Forward Report

Research-only backtest. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic was modified.

## Executive Verdict
- Original PIT blocker status: `{verdict}`
- Strict PIT coverage after manual evidence: `{coverage:.2f}%`
- Replay scope with exact local OHLCV: `{replay_start.date()} to {replay_end.date()}`
- Full-span 2017-2026 exact rerun available locally: `False`
- Exactness label: `{exactness_label}`
- PIT_SAFE_ONLY total return: `{pit_safe['total_return_pct']:.4f}%`
- PIT_SAFE_ONLY CAGR: `{pit_safe['cagr_pct']:.4f}%`
- PIT_SAFE_ONLY max drawdown: `{pit_safe['max_drawdown_pct']:.4f}%`
- Final recommendation: `{recommendation}`

## Reconstruction Note
- This script performs a true event-driven walk-forward rerun from `2020-01-01` onward using the canonical normalized OOS signal export and local raw OHLCV cache.
- Pre-2020 exact rerun remains unavailable in this runtime because the original master-history parquet is not locally replayable here.
- The prior approximate sensitivity report remains the only full-span 2017-2026 PIT-clean estimate.

## Original Archive Slice Reference
| field | value |
| --- | --- |
| start_date | {original_slice['start_date']} |
| end_date | {original_slice['end_date']} |
| trade_count | {original_slice['trade_count']} |
| final_equity | {original_slice['final_equity']} |
| total_return_pct | {original_slice['total_return_pct']} |
| cagr_pct | {original_slice['cagr_pct']} |
| max_drawdown_pct | {original_slice['max_drawdown_pct']} |

## Variant Metrics
{markdown_table(metrics_df[['variant', 'trade_count', 'rejected_signal_count', 'final_equity', 'total_return_pct', 'cagr_pct', 'max_drawdown_pct', 'win_rate_pct', 'turnover', 'return_delta_vs_original', 'drawdown_delta_vs_original', 'reconstruction_status']], max_rows=10)}

## Comparison Vs Archive Slice
{markdown_table(comparison_df, max_rows=10)}

## PIT-Rejected Signals Summary
{markdown_table(dropped_summary, max_rows=60)}

## MEDANTA Handling
{markdown_table(medanta_rejections[['variant', 'date', 'candidate_symbol', 'rejection_reason', 'detail']], max_rows=30)}

## Difference Vs Earlier Approximate Sensitivity
- Earlier approximate study removed PIT-unsafe trades after the fact from the archived trade ledger.
- This rerun filters PIT-unsafe signals before position selection inside the event-driven portfolio replay.
- That means freed cash and freed slots can admit different later signals, which the earlier approximation could not model.
- The comparison table above shows the rerun impact against both the archive slice and the earlier approximate reference where a direct mapping exists.

## Interpretation
- `ORIGINAL_REPLAY` is the local exact 2020-onward baseline using canonical OOS signals and raw OHLCV cache.
- `PIT_SAFE_ONLY` is the strict research-only PIT-safe replay: unresolved symbols are blocked and MEDANTA is rejected as a pre-membership trade.
- `PIT_SAFE_PLUS_LOW_PRIORITY_OOS` remains diagnostic-only and allows low-priority OOS-only names to pass PIT gating.
- `PIT_SAFE_PLUS_PENDING_HIGH_PRIORITY_DIAGNOSTIC` remains diagnostic-only and allows unresolved high-priority names to measure sensitivity without changing promotion status.
- Old Pool A edge survives strict PIT cleaning on the exact local 2020-onward slice: `{edge_survives}`.
- Old Pool A still remains `RESEARCH_ONLY_NOT_PROMOTABLE` because the full 2017-2026 exact PIT-clean rerun is incomplete locally and PIT evidence blockers remain unresolved.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""
    REPORT_OUT.write_text(report, encoding="utf-8")


def main() -> None:
    symbol_policy, trades_df, equity_df, metrics_df, runs, extra = build_outputs()
    comparison_df = extra["comparison_df"]
    rejected_df = extra["rejected_df"]
    original_slice = extra["original_slice"]
    replay_start = extra["replay_start"]
    replay_end = extra["replay_end"]
    final_status = extra["final_status"]

    SYMBOL_POLICY_OUT.parent.mkdir(parents=True, exist_ok=True)
    symbol_policy.to_csv(SYMBOL_POLICY_OUT, index=False)
    trades_df.to_csv(TRADE_LEDGER_OUT, index=False)
    equity_df.to_csv(EQUITY_CURVE_OUT, index=False)
    metrics_df.to_csv(METRICS_OUT, index=False)
    comparison_df.to_csv(COMPARISON_OUT, index=False)
    rejected_df.to_csv(REJECTED_SIGNALS_OUT, index=False)
    write_report(
        symbol_policy=symbol_policy,
        metrics_df=metrics_df,
        comparison_df=comparison_df,
        rejected_df=rejected_df,
        runs=runs,
        original_slice=original_slice,
        replay_start=replay_start,
        replay_end=replay_end,
        final_status=final_status,
    )
    print(f"Wrote PIT-clean walk-forward rerun outputs to {pit.rel(PIT_REPORTS)}")


if __name__ == "__main__":
    main()
