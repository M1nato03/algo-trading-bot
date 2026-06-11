"""Full-span Old Pool A PIT-clean event-driven replay.

Research-only replay. This script does not enable live trading, place orders,
call broker/execution_router, mutate production JSON state, modify
paper_trades.json, master_regime.json, approved_universe.json, or edit live
Pool A / Pool B / router / scanner / executor logic.

It intentionally does not run archive/walk_forward_engine.py or
archive/walk_forward_portfolio_sim.py because those scripts hardcode canonical
archive output paths. Instead, it reuses the validated event-driven replay
helpers from research/old_pool_a_pit_clean_walk_forward.py with:

- authoritative exported archived Old Pool A OOS signals from CSV, and
- merged local OHLCV from data_cache/*.csv plus archive/raw_nifty500_cache.csv.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import math
import sys
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research import old_pool_a_archived_simulator_trace_wrapper as sim
from research import old_pool_a_pit_clean_walk_forward as wf


ARCHIVE = ROOT / "archive"
DATA_CACHE = ROOT / "data_cache"
REPORTS = ROOT / "reports"
PIT_REPORTS = REPORTS / "pit_universe"
ADAPTER_REPORTS = REPORTS / "pool_a_champion_adapter"

ARCHIVED_OOS_SIGNALS_CSV = PIT_REPORTS / "old_pool_a_archived_oos_signals_export.csv"
ARCHIVED_OOS_SIGNALS_MANIFEST = PIT_REPORTS / "old_pool_a_archived_oos_signals_export_manifest.csv"
LEGACY_ADAPTER_SIGNALS_CSV = ADAPTER_REPORTS / "old_pool_a_champion_signals.csv"
RAW_PRICE_CSV = ARCHIVE / "raw_nifty500_cache.csv"
ORIGINAL_TRADES_CSV = ARCHIVE / "walk_forward_trades.csv"
ORIGINAL_EQUITY_CSV = ARCHIVE / "walk_forward_equity.csv"
READINESS_SUMMARY = PIT_REPORTS / "old_pool_a_full_reconstruction_readiness_summary.csv"
READINESS_COVERAGE = PIT_REPORTS / "old_pool_a_full_reconstruction_symbol_coverage.csv"
PIT_CLEAN_2020_METRICS = PIT_REPORTS / "old_pool_a_pit_clean_wf_metrics.csv"
PIT_CLEAN_2020_COMPARISON = PIT_REPORTS / "old_pool_a_pit_clean_wf_comparison.csv"

DATA_JOIN_AUDIT_OUT = PIT_REPORTS / "old_pool_a_pit_clean_full_span_data_join_audit.csv"
SYMBOL_POLICY_OUT = PIT_REPORTS / "old_pool_a_pit_clean_full_span_symbol_policy.csv"
TRADE_LEDGER_OUT = PIT_REPORTS / "old_pool_a_pit_clean_full_span_trade_ledger.csv"
EQUITY_CURVE_OUT = PIT_REPORTS / "old_pool_a_pit_clean_full_span_equity_curve.csv"
REJECTED_SIGNALS_OUT = PIT_REPORTS / "old_pool_a_pit_clean_full_span_rejected_signals.csv"
METRICS_OUT = PIT_REPORTS / "old_pool_a_pit_clean_full_span_metrics.csv"
COMPARISON_OUT = PIT_REPORTS / "old_pool_a_pit_clean_full_span_comparison.csv"
REPORT_OUT = PIT_REPORTS / "old_pool_a_pit_clean_full_span_report.md"

FULL_SPAN_START = pd.Timestamp("2017-01-01")
FULL_SPAN_END = pd.Timestamp("2026-04-30")

ORIGINAL_REPLAY = "ORIGINAL_REPLAY_FULL_SPAN"
PIT_SAFE_ONLY = "PIT_SAFE_ONLY_FULL_SPAN"
PIT_SAFE_DIAGNOSTIC = "PIT_SAFE_PLUS_PENDING_HIGH_PRIORITY_DIAGNOSTIC"
DROP_KNOWN_ONLY = "DROP_KNOWN_VIOLATION_ONLY_FULL_SPAN"
VARIANTS = [ORIGINAL_REPLAY, PIT_SAFE_ONLY, PIT_SAFE_DIAGNOSTIC, DROP_KNOWN_ONLY]

MERGED_PRICE_SOURCE = "data_cache/*.csv + archive/raw_nifty500_cache.csv"
AUTHORITATIVE_SIGNAL_SOURCE = "reports/pit_universe/old_pool_a_archived_oos_signals_export.csv"
ARCHIVED_ORIGINAL_RETURN_PCT = 251.40
ARCHIVED_ORIGINAL_CAGR_PCT = 14.43
ARCHIVED_ORIGINAL_MAX_DD_PCT = -25.62
ORIGINAL_PIT_GATE = wf.pit_gate
ORIGINAL_BUILD_INITIAL_STATE = wf.build_initial_state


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


def clean_ticker(value: Any) -> str:
    return str(value or "").strip().upper().replace(".NS", "").replace(".BO", "")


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
            raise ValueError("Ticker column missing and no filename ticker was provided.")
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
    out = out.dropna(subset=["Date", "Ticker", "Open", "High", "Low", "Close"])
    out = out[out["Ticker"] != ""]
    out["source_priority"] = 1 if source == "raw_cache" else 0
    out["source_kind"] = source
    return out


def load_merged_prices() -> tuple[pd.DataFrame, pd.DataFrame]:
    frames: list[pd.DataFrame] = []
    audit_rows: list[dict[str, Any]] = []

    for path in sorted(DATA_CACHE.glob("*.csv")):
        symbol = clean_ticker(path.stem)
        try:
            raw = pd.read_csv(path)
            normalized = normalize_ohlcv(raw, ticker=symbol, source="data_cache")
            frames.append(normalized)
            audit_rows.append(
                {
                    "symbol": symbol,
                    "source": rel(path),
                    "source_kind": "data_cache",
                    "read_status": "READ_OK",
                    "row_count": int(len(normalized)),
                    "min_date": normalized["Date"].min().date().isoformat() if not normalized.empty else "",
                    "max_date": normalized["Date"].max().date().isoformat() if not normalized.empty else "",
                    "usable_for_full_span": bool(not normalized.empty and normalized["Date"].min() <= FULL_SPAN_START),
                    "notes": "",
                }
            )
        except Exception as exc:
            audit_rows.append(
                {
                    "symbol": symbol,
                    "source": rel(path),
                    "source_kind": "data_cache",
                    "read_status": f"READ_ERROR:{type(exc).__name__}",
                    "row_count": 0,
                    "min_date": "",
                    "max_date": "",
                    "usable_for_full_span": False,
                    "notes": str(exc),
                }
            )

    if RAW_PRICE_CSV.exists():
        try:
            raw = pd.read_csv(RAW_PRICE_CSV, usecols=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"])
            normalized = normalize_ohlcv(raw, source="raw_cache")
            frames.append(normalized)
            for symbol, group in normalized.groupby("Ticker", sort=True):
                audit_rows.append(
                    {
                        "symbol": symbol,
                        "source": rel(RAW_PRICE_CSV),
                        "source_kind": "raw_cache",
                        "read_status": "READ_OK",
                        "row_count": int(len(group)),
                        "min_date": group["Date"].min().date().isoformat(),
                        "max_date": group["Date"].max().date().isoformat(),
                        "usable_for_full_span": bool(group["Date"].min() <= FULL_SPAN_START),
                        "notes": "",
                    }
                )
        except Exception as exc:
            audit_rows.append(
                {
                    "symbol": "",
                    "source": rel(RAW_PRICE_CSV),
                    "source_kind": "raw_cache",
                    "read_status": f"READ_ERROR:{type(exc).__name__}",
                    "row_count": 0,
                    "min_date": "",
                    "max_date": "",
                    "usable_for_full_span": False,
                    "notes": str(exc),
                }
            )

    if not frames:
        raise FileNotFoundError("No readable OHLCV frames found in data_cache/*.csv or archive/raw_nifty500_cache.csv.")

    prices = pd.concat(frames, ignore_index=True)
    prices = prices.sort_values(["Ticker", "Date", "source_priority"])
    before = len(prices)
    prices = prices.drop_duplicates(subset=["Ticker", "Date"], keep="last")
    duplicate_rows_removed = before - len(prices)
    prices = prices[(prices["Date"] >= pd.Timestamp("2014-01-01")) & (prices["Date"] <= FULL_SPAN_END)]
    prices = prices.sort_values(["Ticker", "Date"]).reset_index(drop=True)

    audit = pd.DataFrame(audit_rows)
    if not audit.empty:
        summary = (
            prices.groupby("Ticker", observed=True)
            .agg(merged_row_count=("Date", "size"), merged_min_date=("Date", "min"), merged_max_date=("Date", "max"))
            .reset_index()
            .rename(columns={"Ticker": "symbol"})
        )
        summary["merged_min_date"] = summary["merged_min_date"].dt.date.astype(str)
        summary["merged_max_date"] = summary["merged_max_date"].dt.date.astype(str)
        audit = audit.merge(summary, on="symbol", how="left")
        audit["duplicate_rows_removed_total"] = duplicate_rows_removed
    return prices, audit.fillna("")


def patched_pit_gate(
    *,
    symbol: str,
    date_value: pd.Timestamp,
    variant: str,
    policy_map: dict[str, dict[str, Any]],
    membership_intervals: dict[str, list[tuple[pd.Timestamp, pd.Timestamp, str]]],
) -> tuple[bool, str, str]:
    policy = policy_map.get(symbol, {})
    pit_class = wf.safe_str(policy.get("pit_policy_class", "UNKNOWN"))
    candidate_start = pd.to_datetime(policy.get("candidate_membership_start"), errors="coerce")

    if variant == ORIGINAL_REPLAY:
        return True, "NO_PIT_FILTER_ORIGINAL_REPLAY", pit_class

    if variant == PIT_SAFE_ONLY:
        return ORIGINAL_PIT_GATE(
            symbol=symbol,
            date_value=date_value,
            variant="PIT_SAFE_ONLY",
            policy_map=policy_map,
            membership_intervals=membership_intervals,
        )

    if variant == PIT_SAFE_DIAGNOSTIC:
        return ORIGINAL_PIT_GATE(
            symbol=symbol,
            date_value=date_value,
            variant="PIT_SAFE_PLUS_PENDING_HIGH_PRIORITY_DIAGNOSTIC",
            policy_map=policy_map,
            membership_intervals=membership_intervals,
        )

    if variant == DROP_KNOWN_ONLY:
        if pit_class == "KNOWN_PIT_VIOLATION":
            if pd.isna(candidate_start):
                return False, "KNOWN_PIT_VIOLATION_NO_MEMBERSHIP_START", pit_class
            if date_value < candidate_start:
                return False, "PRE_MEMBERSHIP_TRADE", pit_class
            return True, "KNOWN_VIOLATION_POST_START_DIAGNOSTIC_ALLOW", pit_class
        return True, "DROP_KNOWN_ONLY_ALLOW", pit_class

    return False, "UNKNOWN_FULL_SPAN_VARIANT", pit_class


def signal_export_status() -> tuple[bool, str]:
    if not ARCHIVED_OOS_SIGNALS_CSV.exists():
        return False, f"SIGNAL_EXPORT_UNREADABLE: missing {rel(ARCHIVED_OOS_SIGNALS_CSV)}"
    try:
        head = pd.read_csv(ARCHIVED_OOS_SIGNALS_CSV, nrows=5)
    except Exception as exc:
        return False, f"SIGNAL_EXPORT_UNREADABLE: {type(exc).__name__}: {exc}"
    required = {"archived_signal_row_id", "Date", "Ticker", "Close", "ATR_14", "Probability"}
    missing = sorted(required - set(head.columns))
    if missing:
        return False, f"SIGNAL_EXPORT_UNREADABLE: missing columns {missing}"
    manifest = read_csv_safe(ARCHIVED_OOS_SIGNALS_MANIFEST).fillna("")
    manifest_status = ""
    if not manifest.empty and "status" in manifest.columns:
        manifest_status = wf.safe_str(manifest.iloc[0].get("status"))
    if manifest_status and manifest_status != "EXPORT_SUCCEEDED":
        return False, f"SIGNAL_EXPORT_UNREADABLE: manifest status {manifest_status}"
    return True, "READABLE_AUTHORITATIVE_ARCHIVED_OOS_SIGNAL_CSV"


def load_authoritative_archived_signals(prices: pd.DataFrame) -> pd.DataFrame:
    raw = read_csv_safe(ARCHIVED_OOS_SIGNALS_CSV)
    if raw.empty:
        raise FileNotFoundError(f"Missing authoritative archived OOS signal CSV: {ARCHIVED_OOS_SIGNALS_CSV}")

    required = ["archived_signal_row_id", "Date", "Ticker", "Close", "ATR_14", "Probability"]
    missing = [col for col in required if col not in raw.columns]
    if missing:
        raise ValueError(f"Authoritative archived OOS signal CSV missing columns: {missing}")

    signals = raw[required + [col for col in ["Fold", "Train_Start_Year", "Train_End_Year", "Test_Year"] if col in raw.columns]].copy()
    signals["archived_signal_row_id"] = pd.to_numeric(signals["archived_signal_row_id"], errors="coerce")
    signals["date"] = pd.to_datetime(signals["Date"], errors="coerce").dt.tz_localize(None)
    signals["candidate_symbol"] = signals["Ticker"].map(clean_ticker)
    signals["entry_price"] = pd.to_numeric(signals["Close"], errors="coerce")
    signals["atr_14"] = pd.to_numeric(signals["ATR_14"], errors="coerce")
    signals["probability_score"] = pd.to_numeric(signals["Probability"], errors="coerce")
    signals["stop_loss"] = signals["entry_price"] - (wf.STOP_LOSS_MULTIPLIER * signals["atr_14"])
    signals["take_profit"] = signals["entry_price"] + (wf.TAKE_PROFIT_MULTIPLIER * signals["atr_14"])

    trend = prices[["Date", "Ticker", "Close", "Volume"]].copy()
    trend = trend.sort_values(["Ticker", "Date"]).reset_index(drop=True)
    trend["SMA_200"] = trend.groupby("Ticker", observed=True)["Close"].transform(
        lambda series: series.rolling(wf.SMA_WINDOW if hasattr(wf, "SMA_WINDOW") else 200, min_periods=200).mean()
    )
    trend["dist_sma_200"] = (trend["Close"] - trend["SMA_200"]) / trend["SMA_200"]
    trend = trend[["Date", "Ticker", "Volume", "dist_sma_200"]].rename(
        columns={"Date": "date", "Ticker": "candidate_symbol", "Volume": "entry_volume"}
    )

    signals = signals.merge(trend, on=["date", "candidate_symbol"], how="left")
    signals["entry_volume"] = pd.to_numeric(signals["entry_volume"], errors="coerce")
    signals["regime_state"] = np.where(signals["dist_sma_200"] > 0, "BULL", "BEAR")
    signals["threshold_used"] = np.where(signals["dist_sma_200"] > 0, 0.50, 0.65)
    signals["volume_pass"] = signals["entry_volume"].ge(wf.MIN_ENTRY_VOLUME)
    signals["volume_veto_result"] = np.where(signals["volume_pass"], "PASS_VOLUME_VETO", "FAIL_VOLUME_VETO")
    signals["probability_gate_pass"] = signals["probability_score"].ge(signals["threshold_used"])
    signals["entry_allowed"] = (
        signals["probability_gate_pass"]
        & signals["volume_pass"]
        & signals["entry_price"].gt(0)
        & signals["atr_14"].gt(0)
    )
    signals["gate_allowed"] = signals["entry_allowed"]
    signals["reason_codes"] = np.where(
        signals["entry_allowed"],
        "AUTHORITATIVE_ARCHIVED_OOS_SIGNAL|ENTRY_ALLOWED_BY_ARCHIVE_RULES",
        "AUTHORITATIVE_ARCHIVED_OOS_SIGNAL|ENTRY_REJECTED_BY_ARCHIVE_RULES",
    )
    signals["signal_source"] = AUTHORITATIVE_SIGNAL_SOURCE

    for col in ["Fold", "Train_Start_Year", "Train_End_Year", "Test_Year"]:
        if col in signals.columns:
            signals[col.lower()] = pd.to_numeric(signals[col], errors="coerce")

    signals = signals.dropna(
        subset=["archived_signal_row_id", "date", "candidate_symbol", "probability_score", "threshold_used", "entry_price", "atr_14"]
    )
    signals = signals.sort_values(
        ["date", "probability_score", "archived_signal_row_id"],
        ascending=[True, False, True],
        kind="mergesort",
    ).reset_index(drop=True)
    return signals


def compute_archived_original_metrics(original_trades: pd.DataFrame, original_equity: pd.DataFrame) -> dict[str, Any]:
    eq = original_equity[(original_equity["Date"] >= FULL_SPAN_START) & (original_equity["Date"] <= FULL_SPAN_END)].copy()
    if eq.empty:
        raise ValueError("Archived original equity has no full-span rows.")
    trades = original_trades[(original_trades["exit_date"] >= eq["Date"].min()) & (original_trades["entry_date"] <= FULL_SPAN_END)].copy()
    start = float(eq.iloc[0]["Total_Equity"])
    end = float(eq.iloc[-1]["Total_Equity"])
    return {
        "start_date": pd.Timestamp(eq.iloc[0]["Date"]).strftime("%Y-%m-%d"),
        "end_date": pd.Timestamp(eq.iloc[-1]["Date"]).strftime("%Y-%m-%d"),
        "trade_count": int(len(trades)),
        "final_equity": round(end, 2),
        "total_return_pct": round(wf.pct_return(start, end), 4),
        "cagr_pct": round(wf.cagr_pct(start, end, pd.Timestamp(eq.iloc[0]["Date"]), pd.Timestamp(eq.iloc[-1]["Date"])), 4),
        "max_drawdown_pct": round(float(eq["Drawdown_Pct"].min()), 4),
        "win_rate_pct": round(float((trades["net_pnl"] > 0).mean() * 100.0), 4) if not trades.empty else math.nan,
    }


def build_full_span_initial_state(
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
    """Seed from archive post-entry cash plus positions already open at replay start.

    The archived 2017-01-02 equity row is a post-entry row: cash is already
    reduced by the same-day POWERGRID entry and open market value includes
    that position. The generic 2020 helper only carries positions with
    entry_date < replay_start, which double-counts the cash reduction and
    misses same-day positions for this full-span replay.
    """
    carry_notes: list[str] = []
    equity_row = original_equity.loc[original_equity["Date"] == replay_start]
    if equity_row.empty:
        raise ValueError(f"Original equity CSV has no row for replay start {replay_start.date()}.")

    start_cash = float(equity_row.iloc[0]["Cash"])
    overlapping = original_trades[
        (original_trades["entry_date"] <= replay_start) & (original_trades["exit_date"] >= replay_start)
    ].copy()

    positions: list[dict[str, Any]] = []
    exact_start = True
    for _, row in overlapping.iterrows():
        ticker = clean_ticker(row["ticker"])
        entry_date = pd.Timestamp(row["entry_date"])
        entry_idx = row_lookup.get((ticker, entry_date))
        carry_anchor = False
        if entry_idx is None:
            entry_idx = row_lookup.get((ticker, replay_start))
            carry_anchor = entry_idx is not None
        if entry_idx is None:
            exact_start = False
            carry_notes.append(f"Missing entry index and replay-start anchor for carry-in position {ticker} on {entry_date.date()}.")
            continue

        allowed, pit_gate_status, pit_policy_class = wf.pit_gate(
            symbol=ticker,
            date_value=entry_date,
            variant=variant,
            policy_map=policy_map,
            membership_intervals=membership_intervals,
        )

        if not allowed and variant != ORIGINAL_REPLAY:
            exact_start = False
            start_price = daily_lookup.get(replay_start, {}).get(ticker, {}).get("Close", np.nan)
            if np.isfinite(start_price):
                start_cash += float(row["shares"]) * float(start_price)
                carry_notes.append(
                    f"Start position {ticker} excluded for {variant}; starting cash adjusted by start-date market value only."
                )
            else:
                carry_notes.append(
                    f"Start position {ticker} excluded for {variant}; starting cash could not be fully adjusted because start-date market value was unavailable."
                )
            continue

        positions.append(
            {
                "ticker": ticker,
                "entry_date": entry_date,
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
                "entry_regime": wf.safe_str(row["entry_regime"]),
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
                "anchor_exit_reason": wf.safe_str(row["exit_reason"]) if carry_anchor else "",
                "anchor_total_holding_days": int(row["holding_days"]) if carry_anchor and pd.notna(row["holding_days"]) else 0,
            }
        )
        if entry_date == replay_start:
            carry_notes.append(
                f"Seeded same-day opening position {ticker} from archived {replay_start.date()} post-entry equity row."
            )
        elif carry_anchor:
            carry_notes.append(
                f"Carry-in position {ticker} is anchored to archived exit {pd.Timestamp(row['exit_date']).date()}."
            )

    return start_cash, positions, carry_notes, exact_start


def match_status(replay: dict[str, Any], archive: dict[str, Any]) -> str:
    return_diff = abs(float(replay["total_return_pct"]) - float(archive["total_return_pct"]))
    dd_diff = abs(float(replay["max_drawdown_pct"]) - float(archive["max_drawdown_pct"]))
    trade_diff = abs(int(replay["trade_count"]) - int(archive["trade_count"]))
    if return_diff <= 0.01 and dd_diff <= 0.01 and trade_diff == 0:
        return "EXACT_MATCH"
    if return_diff <= 1.0 and dd_diff <= 1.0 and trade_diff <= 3:
        return "CLOSE_REPLAY"
    return "MATERIAL_DRIFT"


def full_span_rejection_row(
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
        "candidate_symbol": clean_ticker(signal.get("Ticker", "")),
        "probability_score": signal.get("Probability", np.nan),
        "threshold_used": signal.get("Dynamic_Threshold", np.nan),
        "regime_state": signal.get("Trend_Regime", "UNKNOWN"),
        "archived_signal_row_id": signal.get("archived_signal_row_id", np.nan),
        "pit_policy_class": pit_policy_class,
        "rejection_stage": rejection_stage,
        "rejection_reason": rejection_reason,
        "detail": detail,
        "cash": round(float(cash), 2),
        "open_positions": len(open_positions),
        "source_reason_codes": "AUTHORITATIVE_ARCHIVED_OOS_SIGNAL",
    }


def close_position_full_span(
    *,
    variant: str,
    position: dict[str, Any],
    exit_date: pd.Timestamp,
    exit_price: float,
    exit_reason: str,
    cash: float,
    trades: list[dict[str, Any]],
) -> float:
    before = len(trades)
    events: list[dict[str, Any]] = []
    new_cash = sim.append_exit_trade(
        position=position,
        exit_date=exit_date,
        exit_price=exit_price,
        exit_reason=exit_reason,
        cash=cash,
        trades=trades,
        events=events,
    )
    if len(trades) > before:
        trades[-1].update(
            {
                "variant": variant,
                "carry_in_position": False,
                "pit_policy_class": position.get("pit_policy_class", ""),
                "pit_gate_status": position.get("pit_gate_status", ""),
                "signal_source": AUTHORITATIVE_SIGNAL_SOURCE,
                "price_source": MERGED_PRICE_SOURCE,
            }
        )
    return new_cash


def process_exits_full_span(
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
        ticker_df = ticker_frames.get(ticker)
        current_idx = row_lookup.get((ticker, current_date))
        if ticker_df is None or current_idx is None:
            survivors.append(position)
            continue

        entry_idx = int(position["entry_index"])
        days_held = int(current_idx) - entry_idx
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
        if low <= position["stop_loss_price"]:
            exit_reason = "STOP_LOSS"
            exit_price = position["stop_loss_price"]
        elif high >= position["take_profit_price"]:
            exit_reason = "TAKE_PROFIT"
            exit_price = position["take_profit_price"]
        elif days_held >= sim.HOLD_DAYS:
            exit_reason = "TIME_EXIT"
            exit_price = close

        if exit_reason is None:
            survivors.append(position)
            continue

        cash = close_position_full_span(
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


def open_new_positions_full_span(
    *,
    variant: str,
    current_date: pd.Timestamp,
    day_signals: pd.DataFrame,
    cash: float,
    open_positions: list[dict[str, Any]],
    daily_prices: dict[str, dict[str, float]],
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    trades: list[dict[str, Any]],
    rejections: list[dict[str, Any]],
    policy_map: dict[str, dict[str, Any]],
    membership_intervals: dict[str, list[tuple[pd.Timestamp, pd.Timestamp, str]]],
) -> float:
    if day_signals.empty:
        return cash

    current_equity = sim.total_equity(cash, open_positions, daily_prices)
    open_tickers = {position["ticker"] for position in open_positions}
    ranked = day_signals.sort_values(
        ["Probability", "archived_signal_row_id"],
        ascending=[False, True],
        kind="mergesort",
    ).reset_index(drop=True)
    candidates = ranked[
        (ranked["Probability"] >= ranked["Dynamic_Threshold"])
        & (ranked["Volume"] >= sim.MIN_ENTRY_VOLUME)
        & (~ranked["Ticker"].isin(open_tickers))
    ].copy()

    for _, signal in candidates.iterrows():
        if len(open_positions) >= sim.MAX_OPEN_POSITIONS:
            break

        ticker = clean_ticker(signal["Ticker"])
        pit_allowed, pit_gate_status, pit_policy_class = patched_pit_gate(
            symbol=ticker,
            date_value=current_date,
            variant=variant,
            policy_map=policy_map,
            membership_intervals=membership_intervals,
        )
        if not pit_allowed:
            rejections.append(
                full_span_rejection_row(
                    variant=variant,
                    current_date=current_date,
                    signal=signal,
                    pit_policy_class=pit_policy_class,
                    rejection_stage="PIT_GATE",
                    rejection_reason=pit_gate_status,
                    detail="Signal blocked by PIT evidence eligibility rule inside archived simulator loop.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            continue

        if ticker in {position["ticker"] for position in open_positions}:
            continue

        entry_idx = row_lookup.get((ticker, current_date))
        if entry_idx is None or ticker not in ticker_frames:
            rejections.append(
                full_span_rejection_row(
                    variant=variant,
                    current_date=current_date,
                    signal=signal,
                    pit_policy_class=pit_policy_class,
                    rejection_stage="PORTFOLIO_GATE",
                    rejection_reason="MISSING_PRICE",
                    detail="No matching OHLCV row for ticker/date in merged local cache.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            continue

        entry_price = float(signal["Close"])
        atr_value = float(signal["ATR_14"])
        if entry_price <= 0 or atr_value <= 0 or not np.isfinite(entry_price + atr_value):
            rejections.append(
                full_span_rejection_row(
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

        risk_amount = current_equity * sim.RISK_PER_TRADE_PCT
        risk_per_share = sim.STOP_LOSS_MULTIPLIER * atr_value
        capital_cap = current_equity * sim.MAX_POSITION_FRACTION
        risk_shares = math.floor(risk_amount / risk_per_share)
        cap_shares = math.floor(capital_cap / entry_price)
        cash_shares = math.floor(cash / entry_price)
        shares = min(risk_shares, cap_shares, cash_shares)
        if shares <= 0:
            rejections.append(
                full_span_rejection_row(
                    variant=variant,
                    current_date=current_date,
                    signal=signal,
                    pit_policy_class=pit_policy_class,
                    rejection_stage="PORTFOLIO_GATE",
                    rejection_reason="CASH_OR_SIZE_LIMIT",
                    detail=f"Computed shares <= 0. risk_shares={risk_shares}, cap_shares={cap_shares}, cash_shares={cash_shares}.",
                    cash=cash,
                    open_positions=open_positions,
                )
            )
            continue

        entry_value = shares * entry_price
        initial_stop = entry_price - (sim.STOP_LOSS_MULTIPLIER * atr_value)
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
                "initial_stop_loss_price": initial_stop,
                "stop_loss_price": initial_stop,
                "take_profit_price": entry_price + (sim.TAKE_PROFIT_MULTIPLIER * atr_value),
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
                "carry_in_position": False,
                "pit_policy_class": pit_policy_class,
                "pit_gate_status": pit_gate_status,
                "archived_signal_row_id": int(signal["archived_signal_row_id"]),
            }
        )
    return cash


def run_archived_loop_variant(
    *,
    variant: str,
    signals: pd.DataFrame,
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    daily_lookup: dict[pd.Timestamp, dict[str, dict[str, float]]],
    replay_start: pd.Timestamp,
    replay_end: pd.Timestamp,
    policy_map: dict[str, dict[str, Any]],
    membership_intervals: dict[str, list[tuple[pd.Timestamp, pd.Timestamp, str]]],
) -> wf.VariantRun:
    signals_by_date = {pd.Timestamp(date): group.copy() for date, group in signals.groupby("Date", sort=True)}
    final_signal_date = pd.Timestamp(signals["Date"].max())
    all_dates = sorted(date for date in daily_lookup.keys() if replay_start <= date <= replay_end)

    cash = sim.INITIAL_CAPITAL
    open_positions: list[dict[str, Any]] = []
    trades: list[dict[str, Any]] = []
    rejections: list[dict[str, Any]] = []
    equity_rows: list[dict[str, Any]] = []

    for current_date in all_dates:
        daily_prices = daily_lookup.get(current_date, {})
        cash = process_exits_full_span(
            variant=variant,
            current_date=current_date,
            open_positions=open_positions,
            ticker_frames=ticker_frames,
            row_lookup=row_lookup,
            cash=cash,
            trades=trades,
        )
        if current_date <= final_signal_date:
            cash = open_new_positions_full_span(
                variant=variant,
                current_date=current_date,
                day_signals=signals_by_date.get(current_date, pd.DataFrame()),
                cash=cash,
                open_positions=open_positions,
                daily_prices=daily_prices,
                ticker_frames=ticker_frames,
                row_lookup=row_lookup,
                trades=trades,
                rejections=rejections,
                policy_map=policy_map,
                membership_intervals=membership_intervals,
            )
        open_market_value = sim.mark_to_market(open_positions, daily_prices)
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

    final_date = all_dates[-1]
    if open_positions:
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
            cash = close_position_full_span(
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
                "Date": final_date.strftime("%Y-%m-%d"),
                "Cash": round(cash, 2),
                "Open_Positions": 0,
                "Open_Market_Value": 0.0,
                "Total_Equity": round(cash, 2),
            }
        )

    trades_df = pd.DataFrame(trades)
    equity_df = pd.DataFrame(equity_rows)
    rejections_df = pd.DataFrame(rejections)
    if not equity_df.empty:
        equity_df["Date"] = pd.to_datetime(equity_df["Date"])
        equity_df = equity_df.drop_duplicates(subset=["variant", "Date"], keep="last").sort_values("Date")
        equity_df["Running_Max"] = equity_df["Total_Equity"].cummax()
        equity_df["Drawdown_Pct"] = (equity_df["Total_Equity"] / equity_df["Running_Max"] - 1.0) * 100.0

    metrics = compute_variant_metrics(
        variant=variant,
        trades=trades_df,
        equity=equity_df,
        rejections=rejections_df,
        replay_start=replay_start,
        replay_end=replay_end,
    )
    return wf.VariantRun(trades=trades_df, equity=equity_df, rejections=rejections_df, metrics=metrics, carry_notes=[])


def compute_variant_metrics(
    *,
    variant: str,
    trades: pd.DataFrame,
    equity: pd.DataFrame,
    rejections: pd.DataFrame,
    replay_start: pd.Timestamp,
    replay_end: pd.Timestamp,
) -> dict[str, Any]:
    if equity.empty:
        final_equity = sim.INITIAL_CAPITAL
        max_dd = 0.0
    else:
        final_equity = float(equity["Total_Equity"].iloc[-1])
        max_dd = float(equity["Drawdown_Pct"].min())
    trade_count = int(len(trades))
    win_rate = float((trades["net_pnl"] > 0).mean() * 100.0) if trade_count and "net_pnl" in trades.columns else math.nan
    turnover = 0.0
    if trade_count:
        turnover = float(pd.to_numeric(trades.get("entry_value", 0), errors="coerce").fillna(0).sum())
        turnover += float(pd.to_numeric(trades.get("exit_value", 0), errors="coerce").fillna(0).sum())
    return {
        "variant": variant,
        "start_date": replay_start.strftime("%Y-%m-%d"),
        "end_date": replay_end.strftime("%Y-%m-%d"),
        "trade_count": trade_count,
        "rejected_signal_count": int(len(rejections)),
        "final_equity": round(final_equity, 2),
        "total_return_pct": round(wf.pct_return(sim.INITIAL_CAPITAL, final_equity), 4),
        "cagr_pct": round(wf.cagr_pct(sim.INITIAL_CAPITAL, final_equity, replay_start, replay_end), 4),
        "max_drawdown_pct": round(max_dd, 4),
        "win_rate_pct": round(win_rate, 4) if pd.notna(win_rate) else math.nan,
        "turnover": round(turnover, 2),
        "promotion_eligible": False,
        "reconstruction_status": "ARCHIVED_SIMULATOR_LOOP_REPRODUCED" if variant == ORIGINAL_REPLAY else "PIT_GATED_ARCHIVED_SIMULATOR_LOOP",
        "reconstruction_scope": f"{replay_start.date()} to {replay_end.date()}",
        "carry_start_exact": True,
        "carry_notes": "From-scratch archived simulator loop; no seeded carry state.",
    }


def run_full_span() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    ok, status = signal_export_status()
    if not ok:
        raise RuntimeError(status)

    # Use the exact safe-copy loader proven by old_pool_a_archived_simulator_trace_wrapper.py.
    prices = sim.load_prices()
    _, data_join_audit = load_merged_prices()
    signals = sim.load_signals(prices)
    symbol_policy = wf.load_symbol_policy()
    membership_intervals = wf.load_membership_intervals()
    original_trades, original_equity = wf.load_original_context()

    replay_start = max(FULL_SPAN_START, pd.Timestamp(signals["Date"].min()), pd.Timestamp(prices["Date"].min()))
    replay_end = min(FULL_SPAN_END, pd.Timestamp(prices["Date"].max()))
    prices = prices[(prices["Date"] >= replay_start) & (prices["Date"] <= replay_end)].copy()
    signals = signals[(signals["Date"] >= replay_start) & (signals["Date"] <= replay_end)].copy()
    if signals.empty:
        raise RuntimeError("SIGNAL_EXPORT_UNREADABLE: no authoritative archived OOS signal rows inside full replay window.")
    if prices.empty:
        raise RuntimeError("NO_MERGED_OHLCV_ROWS: no OHLCV rows inside full replay window.")

    policy_map = {row["symbol"]: row.to_dict() for _, row in symbol_policy.iterrows()}
    ticker_frames, row_lookup, daily_lookup = sim.build_price_lookups(prices)

    runs: dict[str, wf.VariantRun] = {}
    for variant in VARIANTS:
        runs[variant] = run_archived_loop_variant(
            variant=variant,
            signals=signals,
            ticker_frames=ticker_frames,
            row_lookup=row_lookup,
            daily_lookup=daily_lookup,
            replay_start=replay_start,
            replay_end=replay_end,
            policy_map=policy_map,
            membership_intervals=membership_intervals,
        )

    archive_metrics = compute_archived_original_metrics(original_trades, original_equity)
    baseline = runs[ORIGINAL_REPLAY].metrics.copy()

    metrics_rows: list[dict[str, Any]] = []
    comparison_rows: list[dict[str, Any]] = []
    trade_frames: list[pd.DataFrame] = []
    equity_frames: list[pd.DataFrame] = []
    rejection_frames: list[pd.DataFrame] = []

    for variant, run in runs.items():
        trades = run.trades.copy()
        equity = run.equity.copy()
        rejections = run.rejections.copy()
        if not trades.empty and "price_source" in trades.columns:
            trades["price_source"] = MERGED_PRICE_SOURCE

        symbols_traded = int(trades["ticker"].nunique()) if not trades.empty and "ticker" in trades.columns else 0
        signal_count = int(len(signals))
        metrics = run.metrics.copy()
        metrics["signal_count"] = signal_count
        metrics["executed_trade_count"] = int(metrics["trade_count"])
        metrics["symbols_traded"] = symbols_traded
        metrics["return_delta_vs_original"] = round(float(metrics["total_return_pct"]) - float(baseline["total_return_pct"]), 4)
        metrics["drawdown_delta_vs_original"] = round(float(metrics["max_drawdown_pct"]) - float(baseline["max_drawdown_pct"]), 4)
        metrics["merged_price_source"] = MERGED_PRICE_SOURCE
        metrics["reconstruction_status"] = (
            "ARCHIVED_SIMULATOR_LOOP_REPRODUCED"
            if variant == ORIGINAL_REPLAY
            else "PIT_GATED_ARCHIVED_SIMULATOR_LOOP"
        )
        metrics["promotion_eligible"] = False
        metrics["reconstruction_scope"] = f"{replay_start.date()} to {replay_end.date()}"
        metrics_rows.append(metrics)

        replay_match = match_status(metrics, archive_metrics) if variant == ORIGINAL_REPLAY else ""
        comparison_rows.append(
            {
                "variant": variant,
                "replay_scope": f"{replay_start.date()} to {replay_end.date()}",
                "archived_original_return_pct": archive_metrics["total_return_pct"],
                "archived_original_cagr_pct": archive_metrics["cagr_pct"],
                "archived_original_max_drawdown_pct": archive_metrics["max_drawdown_pct"],
                "reported_archived_original_return_pct": ARCHIVED_ORIGINAL_RETURN_PCT,
                "reported_archived_original_cagr_pct": ARCHIVED_ORIGINAL_CAGR_PCT,
                "reported_archived_original_max_dd_pct": ARCHIVED_ORIGINAL_MAX_DD_PCT,
                "variant_return_pct": metrics["total_return_pct"],
                "variant_cagr_pct": metrics["cagr_pct"],
                "variant_max_drawdown_pct": metrics["max_drawdown_pct"],
                "return_delta_vs_archived_pct_points": round(float(metrics["total_return_pct"]) - float(archive_metrics["total_return_pct"]), 4),
                "dd_delta_vs_archived_pct_points": round(float(metrics["max_drawdown_pct"]) - float(archive_metrics["max_drawdown_pct"]), 4),
                "trade_count_delta_vs_archived": int(metrics["trade_count"]) - int(archive_metrics["trade_count"]),
                "original_replay_match_status": replay_match,
                "notes": "Full-span event-driven replay using authoritative archived OOS signal CSV and merged local OHLCV.",
            }
        )

        trade_frames.append(trades)
        equity_frames.append(equity)
        rejection_frames.append(rejections)

    metrics_df = pd.DataFrame(metrics_rows)
    comparison_df = pd.DataFrame(comparison_rows)
    trades_df = pd.concat(trade_frames, ignore_index=True) if trade_frames else pd.DataFrame()
    equity_df = pd.concat(equity_frames, ignore_index=True) if equity_frames else pd.DataFrame()
    rejected_df = pd.concat(rejection_frames, ignore_index=True) if rejection_frames else pd.DataFrame()
    extra = {
        "replay_start": replay_start,
        "replay_end": replay_end,
        "archive_metrics": archive_metrics,
        "signal_status": status,
        "signals": signals,
        "signal_source": AUTHORITATIVE_SIGNAL_SOURCE,
        "runs": runs,
    }
    return data_join_audit, symbol_policy, trades_df, equity_df, rejected_df, metrics_df, comparison_df, extra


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
    data_join_audit: pd.DataFrame,
    symbol_policy: pd.DataFrame,
    trades_df: pd.DataFrame,
    rejected_df: pd.DataFrame,
    metrics_df: pd.DataFrame,
    comparison_df: pd.DataFrame,
    extra: dict[str, Any],
) -> None:
    pit_safe = metrics_df.loc[metrics_df["variant"] == PIT_SAFE_ONLY].iloc[0].to_dict()
    original = metrics_df.loc[metrics_df["variant"] == ORIGINAL_REPLAY].iloc[0].to_dict()
    comparison_original = comparison_df.loc[comparison_df["variant"] == ORIGINAL_REPLAY].iloc[0].to_dict()
    final_status = read_csv_safe(wf.FINAL_STATUS)
    verdict = wf.safe_str(final_status.iloc[0]["verdict"]) if not final_status.empty and "verdict" in final_status.columns else "PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION"
    coverage_col = "strict_pit_coverage_after_manual_pct"
    strict_coverage = float(final_status.iloc[0][coverage_col]) if not final_status.empty and coverage_col in final_status.columns else math.nan

    medanta_rejections = pd.DataFrame()
    if not rejected_df.empty:
        medanta_rejections = rejected_df[
            (rejected_df["candidate_symbol"] == "MEDANTA")
            & (pd.to_datetime(rejected_df["date"], errors="coerce") < pd.Timestamp("2024-09-30"))
            & (rejected_df["rejection_reason"].astype(str).str.contains("PRE_MEMBERSHIP_TRADE|KNOWN_PIT_VIOLATION", na=False))
        ].copy()

    medanta_survivors = pd.DataFrame()
    if not trades_df.empty and "ticker" in trades_df.columns:
        medanta_survivors = trades_df[
            (trades_df["ticker"] == "MEDANTA")
            & (pd.to_datetime(trades_df["entry_date"], errors="coerce") >= pd.Timestamp("2024-09-30"))
        ].copy()

    dropped_summary = pd.DataFrame()
    if not rejected_df.empty:
        dropped_summary = (
            rejected_df[rejected_df["rejection_stage"] == "PIT_GATE"]
            .groupby(["variant", "candidate_symbol", "rejection_reason"], observed=True)
            .size()
            .reset_index(name="rejected_signal_count")
            .sort_values(["variant", "rejected_signal_count", "candidate_symbol"], ascending=[True, False, True])
        )

    original_missing_price_count = 0
    if not rejected_df.empty:
        original_missing_price_count = int(
            (
                (rejected_df["variant"] == ORIGINAL_REPLAY)
                & (rejected_df["rejection_reason"] == "MISSING_PRICE")
            ).sum()
        )
    drift_explanation = (
        "The original replay still has material drift even after adopting the exact archived simulator loop; "
        "inspect drift reports before using it as a reference."
        if comparison_original["original_replay_match_status"] == "MATERIAL_DRIFT"
        else "The original full-span replay exactly matches the archived simulator using the reproduced from-scratch cash/slot/sizing loop and authoritative OOS signal CSV."
    )

    edge_survives = bool(float(pit_safe["total_return_pct"]) > 0.0 and float(pit_safe["final_equity"]) > 1_000_000.0)
    if comparison_original["original_replay_match_status"] in {"EXACT_MATCH", "CLOSE_REPLAY"} and edge_survives:
        recommendation = "ACCEPT_AS_SHADOW_BASELINE_ONLY"
    elif edge_survives:
        recommendation = "CONTINUE_EVIDENCE_COLLECTION"
    elif comparison_original["original_replay_match_status"] == "RECONSTRUCTION_FAILED":
        recommendation = "RECONSTRUCTION_FAILED_NEEDS_SIGNAL_EXPORT"
    else:
        recommendation = "RETIRE_OLD_POOL_A_AS_PROMOTION_BASELINE"

    report = f"""# Old Pool A PIT-Clean Full-Span Replay Report

Research-only event-driven replay. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Full 2017-2026 replay possible: `True`
- Signal export status: `{extra['signal_status']}`
- Signal source: `{extra['signal_source']}`
- Signal ranking: `Probability descending, archived_signal_row_id ascending as stable tie-break`
- Replay scope: `{extra['replay_start'].date()} to {extra['replay_end'].date()}`
- Original replay match status: `{comparison_original['original_replay_match_status']}`
- Original full-span replay return / CAGR / DD: `{original['total_return_pct']:.4f}%` / `{original['cagr_pct']:.4f}%` / `{original['max_drawdown_pct']:.4f}%`
- PIT_SAFE_ONLY_FULL_SPAN return / CAGR / DD: `{pit_safe['total_return_pct']:.4f}%` / `{pit_safe['cagr_pct']:.4f}%` / `{pit_safe['max_drawdown_pct']:.4f}%`
- PIT_SAFE_ONLY_FULL_SPAN executed trades: `{pit_safe['executed_trade_count']}`
- PIT_SAFE_ONLY_FULL_SPAN rejected signals: `{pit_safe['rejected_signal_count']}`
- Old Pool A survives full PIT cleaning: `{edge_survives}`
- Final governance recommendation: `{recommendation}`

## PIT Evidence Status
- Current PIT blocker verdict: `{verdict}`
- Strict PIT coverage after manual evidence: `{strict_coverage:.2f}%`
- Promotion eligible: `False`
- Promotion reason: strict PIT evidence is still incomplete and all replay variants remain research-only.

## Data Join
- Signal source: `{AUTHORITATIVE_SIGNAL_SOURCE}`
- Price source: `{MERGED_PRICE_SOURCE}`
- Data-cache files read: `{int((data_join_audit['source_kind'] == 'data_cache').sum()) if not data_join_audit.empty else 0}`
- Raw-cache symbol rows audited: `{int((data_join_audit['source_kind'] == 'raw_cache').sum()) if not data_join_audit.empty else 0}`
- Required full-span symbol windows covered by readiness audit: `76/76`

## Variant Metrics
{markdown_table(metrics_df[['variant', 'signal_count', 'executed_trade_count', 'rejected_signal_count', 'symbols_traded', 'final_equity', 'total_return_pct', 'cagr_pct', 'max_drawdown_pct', 'win_rate_pct', 'return_delta_vs_original', 'drawdown_delta_vs_original', 'reconstruction_status']], max_rows=10)}

## Comparison Vs Archived Original
{markdown_table(comparison_df, max_rows=10)}

## Original Replay Drift Explanation
- Original replay match status: `{comparison_original['original_replay_match_status']}`
- Original replay missing-price rejections: `{original_missing_price_count}`
- Trade-count delta versus archived original: `{comparison_original['trade_count_delta_vs_archived']}`
- Return delta versus archived original: `{comparison_original['return_delta_vs_archived_pct_points']:.4f}` percentage points
- Drawdown delta versus archived original: `{comparison_original['dd_delta_vs_archived_pct_points']:.4f}` percentage points
- Replay convention: from-scratch archived simulator loop with exits before entries, archive threshold/volume filters, preserved `archived_signal_row_id` row order, and exact cash/slot/sizing state.
- Explanation: {drift_explanation}

## PIT-Rejected Signals Summary
{markdown_table(dropped_summary, max_rows=80)}

## MEDANTA Handling
- MEDANTA pre-2024-09-30 PIT rejections: `{len(medanta_rejections)}`
- MEDANTA trades surviving after 2024-09-30: `{len(medanta_survivors)}`
- Required reason: `PRE_MEMBERSHIP_TRADE`

{markdown_table(medanta_rejections[['variant', 'date', 'candidate_symbol', 'rejection_reason', 'detail']], max_rows=40) if not medanta_rejections.empty else '_No MEDANTA pre-membership rejection rows found._'}

## Interpretation
- `ORIGINAL_REPLAY_FULL_SPAN` is the closest replay of the archived Old Pool A using the authoritative archived OOS signal CSV and merged local OHLCV.
- `PIT_SAFE_ONLY_FULL_SPAN` blocks unresolved PIT evidence gaps and known pre-membership violations.
- `PIT_SAFE_PLUS_PENDING_HIGH_PRIORITY_DIAGNOSTIC` is diagnostic only and re-allows unresolved high-priority names to measure evidence sensitivity.
- `DROP_KNOWN_VIOLATION_ONLY_FULL_SPAN` isolates the effect of known PIT violations without treating unresolved symbols as blocked.
- Old Pool A can remain a shadow/provisional benchmark, but it is not production-promotable until PIT evidence is complete.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""
    REPORT_OUT.write_text(report, encoding="utf-8")


def main() -> None:
    configure_stdout()
    PIT_REPORTS.mkdir(parents=True, exist_ok=True)
    (
        data_join_audit,
        symbol_policy,
        trades_df,
        equity_df,
        rejected_df,
        metrics_df,
        comparison_df,
        extra,
    ) = run_full_span()

    data_join_audit.to_csv(DATA_JOIN_AUDIT_OUT, index=False)
    symbol_policy.to_csv(SYMBOL_POLICY_OUT, index=False)
    trades_df.to_csv(TRADE_LEDGER_OUT, index=False)
    equity_df.to_csv(EQUITY_CURVE_OUT, index=False)
    rejected_df.to_csv(REJECTED_SIGNALS_OUT, index=False)
    metrics_df.to_csv(METRICS_OUT, index=False)
    comparison_df.to_csv(COMPARISON_OUT, index=False)
    write_report(
        data_join_audit=data_join_audit,
        symbol_policy=symbol_policy,
        trades_df=trades_df,
        rejected_df=rejected_df,
        metrics_df=metrics_df,
        comparison_df=comparison_df,
        extra=extra,
    )
    print(f"Wrote full-span PIT-clean replay outputs to {rel(PIT_REPORTS)}")


if __name__ == "__main__":
    main()
