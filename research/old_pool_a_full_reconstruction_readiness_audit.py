"""Old Pool A full PIT-clean reconstruction readiness audit.

Research-only audit. This script inventories local archive/cache inputs and
assesses whether a full exact 2017-2026 PIT-clean Old Pool A replay can be
reconstructed from local repo files without downloading additional data.

It does not enable live trading, place orders, call broker/execution_router,
mutate production JSON state, modify paper_trades.json, master_regime.json,
approved_universe.json, or edit live strategy logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import math
import re
import sys
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive"
DATA_DIR = ROOT / "data"
DATA_CACHE = ROOT / "data_cache"
EXTENDED_CACHE = ROOT / "extended_data_cache"
REPORTS = ROOT / "reports"
PIT_REPORTS = REPORTS / "pit_universe"
POOL_A_ADAPTER = REPORTS / "pool_a_champion_adapter"

RAW_CACHE = ARCHIVE / "raw_nifty500_cache.csv"
MASTER_PARQUET = ARCHIVE / "nifty50_master_history.parquet"
OOS_PARQUET = ARCHIVE / "walk_forward_oos_signals.parquet"
TRADES_CSV = ARCHIVE / "walk_forward_trades.csv"
EQUITY_CSV = ARCHIVE / "walk_forward_equity.csv"
TRAINING_MATRIX = ARCHIVE / "xgboost_training_matrix.csv"
UNIVERSE_METADATA = ARCHIVE / "universe_metadata.json"
SIGNAL_PROXY_CSV = POOL_A_ADAPTER / "old_pool_a_champion_signals.csv"
REPLAY_SUMMARY = POOL_A_ADAPTER / "old_pool_a_champion_replay_summary.csv"
PIT_MEMBERSHIP = PIT_REPORTS / "pit_index_membership.csv"
PIT_CLEAN_METRICS = PIT_REPORTS / "old_pool_a_pit_clean_wf_metrics.csv"
PIT_CLEAN_COMPARISON = PIT_REPORTS / "old_pool_a_pit_clean_wf_comparison.csv"
PIT_CLEAN_REPORT = PIT_REPORTS / "old_pool_a_pit_clean_wf_report.md"

DATA_INVENTORY_OUT = PIT_REPORTS / "old_pool_a_full_reconstruction_data_inventory.csv"
MISSING_DATA_OUT = PIT_REPORTS / "old_pool_a_full_reconstruction_missing_data.csv"
ARCHIVE_INVENTORY_OUT = PIT_REPORTS / "old_pool_a_full_reconstruction_archive_inventory.csv"
SYMBOL_COVERAGE_OUT = PIT_REPORTS / "old_pool_a_full_reconstruction_symbol_coverage.csv"
SUMMARY_OUT = PIT_REPORTS / "old_pool_a_full_reconstruction_readiness_summary.csv"
REPORT_OUT = PIT_REPORTS / "old_pool_a_full_reconstruction_readiness_report.md"

FULL_SPAN_START = pd.Timestamp("2017-01-01")
FULL_SPAN_END = pd.Timestamp("2026-04-30")
RAW_CACHE_START = pd.Timestamp("2020-01-01")

DATE_CANDIDATES = ["Date", "date", "Datetime", "datetime", "entry_date", "exit_date"]
SYMBOL_CANDIDATES = ["Ticker", "ticker", "symbol", "Symbol", "candidate_symbol"]
ALLOWED_COVERAGE = {
    "FULL_2017_2026_COVERED",
    "COVERED_FROM_2020_ONLY",
    "MISSING_PRE_2020",
    "MISSING_ENTIRELY",
    "READ_ERROR",
}


@dataclass
class SymbolRange:
    min_date: pd.Timestamp | None
    max_date: pd.Timestamp | None
    source: str


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def read_csv_safe(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except Exception:
        return pd.DataFrame()


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def normalize_symbol(value: Any) -> str:
    symbol = str(value or "").strip().upper()
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            symbol = symbol[: -len(suffix)]
    return symbol


def timestamp_str(value: pd.Timestamp | None) -> str:
    if value is None or pd.isna(value):
        return ""
    return pd.Timestamp(value).date().isoformat()


def parse_dates(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.tz_localize(None)


def parquet_support_status() -> dict[str, Any]:
    try:
        import pyarrow  # type: ignore  # noqa: F401

        pyarrow_available = True
    except Exception:
        pyarrow_available = False

    try:
        import fastparquet  # type: ignore  # noqa: F401

        fastparquet_available = True
    except Exception:
        fastparquet_available = False

    try:
        import xgboost  # type: ignore  # noqa: F401

        xgboost_available = True
    except Exception:
        xgboost_available = False

    return {
        "pyarrow_available": pyarrow_available,
        "fastparquet_available": fastparquet_available,
        "parquet_readable": pyarrow_available or fastparquet_available,
        "xgboost_available": xgboost_available,
    }


def inventory_csv(path: Path, symbol_override: str = "") -> dict[str, Any]:
    row: dict[str, Any] = {
        "file_path": rel(path),
        "file_type": path.suffix.lower().lstrip("."),
        "row_count": "",
        "min_date": "",
        "max_date": "",
        "symbol_count": "",
        "symbols_covered": "",
        "adjusted_close_exists": False,
        "usable_for_2017_2019": False,
        "read_status": "READ_OK",
        "notes": "",
    }
    try:
        header = pd.read_csv(path, nrows=0)
        columns = [str(col) for col in header.columns]
        row["adjusted_close_exists"] = any(str(col).strip().lower() in {"adj close", "adj_close"} for col in columns)

        date_col = next((col for col in DATE_CANDIDATES if col in columns), None)
        symbol_col = next((col for col in SYMBOL_CANDIDATES if col in columns), None)
        usecols = [col for col in [date_col, symbol_col] if col]
        if usecols:
            df = pd.read_csv(path, usecols=usecols)
        else:
            df = pd.read_csv(path)
        row["row_count"] = int(len(df))

        if date_col and date_col in df.columns:
            dates = parse_dates(df[date_col])
            if dates.notna().any():
                row["min_date"] = dates.min().date().isoformat()
                row["max_date"] = dates.max().date().isoformat()
                row["usable_for_2017_2019"] = bool(dates.min() <= FULL_SPAN_START and dates.max() >= pd.Timestamp("2019-12-31"))

        if symbol_col and symbol_col in df.columns:
            symbols = sorted({normalize_symbol(value) for value in df[symbol_col].dropna() if normalize_symbol(value)})
            row["symbol_count"] = int(len(symbols))
            row["symbols_covered"] = ",".join(symbols[:12]) + (",..." if len(symbols) > 12 else "")
        elif symbol_override:
            row["symbol_count"] = 1
            row["symbols_covered"] = symbol_override
    except Exception as exc:
        row["read_status"] = f"READ_ERROR:{type(exc).__name__}"
        row["notes"] = str(exc)
    return row


def inventory_parquet(path: Path, support: dict[str, Any], symbol_override: str = "") -> dict[str, Any]:
    row: dict[str, Any] = {
        "file_path": rel(path),
        "file_type": "parquet",
        "row_count": "",
        "min_date": "",
        "max_date": "",
        "symbol_count": "",
        "symbols_covered": symbol_override,
        "adjusted_close_exists": "",
        "usable_for_2017_2019": "",
        "read_status": "PARQUET_ENGINE_UNAVAILABLE",
        "notes": "Bundled runtime has no pyarrow/fastparquet." if not support["parquet_readable"] else "",
    }
    if not support["parquet_readable"]:
        return row
    try:
        df = pd.read_parquet(path)
        row["row_count"] = int(len(df))
        columns = [str(col) for col in df.columns]
        row["adjusted_close_exists"] = any(str(col).strip().lower() in {"adj close", "adj_close"} for col in columns)
        date_col = next((col for col in DATE_CANDIDATES if col in df.columns), None)
        symbol_col = next((col for col in SYMBOL_CANDIDATES if col in df.columns), None)
        if date_col:
            dates = parse_dates(df[date_col])
            if dates.notna().any():
                row["min_date"] = dates.min().date().isoformat()
                row["max_date"] = dates.max().date().isoformat()
                row["usable_for_2017_2019"] = bool(dates.min() <= FULL_SPAN_START and dates.max() >= pd.Timestamp("2019-12-31"))
        if symbol_col:
            symbols = sorted({normalize_symbol(value) for value in df[symbol_col].dropna() if normalize_symbol(value)})
            row["symbol_count"] = int(len(symbols))
            row["symbols_covered"] = ",".join(symbols[:12]) + (",..." if len(symbols) > 12 else "")
        row["read_status"] = "READ_OK"
    except Exception as exc:
        row["read_status"] = f"READ_ERROR:{type(exc).__name__}"
        row["notes"] = str(exc)
    return row


def inventory_json(path: Path) -> dict[str, Any]:
    row: dict[str, Any] = {
        "file_path": rel(path),
        "file_type": "json",
        "row_count": "",
        "min_date": "",
        "max_date": "",
        "symbol_count": "",
        "symbols_covered": "",
        "adjusted_close_exists": "",
        "usable_for_2017_2019": "",
        "read_status": "READ_OK",
        "notes": "",
    }
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            row["row_count"] = len(raw)
            maybe_symbols = []
            for key, value in raw.items():
                if isinstance(value, dict):
                    ticker = normalize_symbol(value.get("ticker") or value.get("symbol") or key)
                    if ticker:
                        maybe_symbols.append(ticker)
            if maybe_symbols:
                unique = sorted(set(maybe_symbols))
                row["symbol_count"] = len(unique)
                row["symbols_covered"] = ",".join(unique[:12]) + (",..." if len(unique) > 12 else "")
        elif isinstance(raw, list):
            row["row_count"] = len(raw)
    except Exception as exc:
        row["read_status"] = f"READ_ERROR:{type(exc).__name__}"
        row["notes"] = str(exc)
    return row


def load_range_from_per_symbol_csvs() -> dict[str, SymbolRange]:
    ranges: dict[str, SymbolRange] = {}
    for path in sorted(DATA_CACHE.glob("*.csv")):
        try:
            df = pd.read_csv(path, usecols=["Date"])
            dates = parse_dates(df["Date"])
            dates = dates.dropna()
            if dates.empty:
                continue
            symbol = normalize_symbol(path.stem)
            ranges[symbol] = SymbolRange(
                min_date=pd.Timestamp(dates.min()),
                max_date=pd.Timestamp(dates.max()),
                source=rel(path),
            )
        except Exception:
            ranges[normalize_symbol(path.stem)] = SymbolRange(None, None, rel(path))
    return ranges


def load_range_from_long_csv(path: Path, date_col: str, symbol_col: str) -> dict[str, SymbolRange]:
    ranges: dict[str, SymbolRange] = {}
    df = read_csv_safe(path, usecols=[date_col, symbol_col])
    if df.empty:
        return ranges
    df = df.copy()
    df[date_col] = parse_dates(df[date_col])
    df[symbol_col] = df[symbol_col].map(normalize_symbol)
    df = df.dropna(subset=[date_col])
    for symbol, group in df.groupby(symbol_col):
        if not symbol:
            continue
        ranges[symbol] = SymbolRange(
            min_date=pd.Timestamp(group[date_col].min()),
            max_date=pd.Timestamp(group[date_col].max()),
            source=rel(path),
        )
    return ranges


def combine_ranges(*range_maps: dict[str, SymbolRange]) -> dict[str, dict[str, Any]]:
    combined: dict[str, dict[str, Any]] = {}
    all_symbols = sorted({symbol for ranges in range_maps for symbol in ranges})
    for symbol in all_symbols:
        entries = [ranges[symbol] for ranges in range_maps if symbol in ranges]
        min_dates = [entry.min_date for entry in entries if entry.min_date is not None]
        max_dates = [entry.max_date for entry in entries if entry.max_date is not None]
        combined[symbol] = {
            "min_date": min(min_dates) if min_dates else None,
            "max_date": max(max_dates) if max_dates else None,
            "sources": ",".join(entry.source for entry in entries if entry.source),
            "source_count": len(entries),
        }
    return combined


def load_required_symbol_windows() -> tuple[pd.DataFrame, str]:
    trades = read_csv_safe(TRADES_CSV)
    signals_proxy = read_csv_safe(SIGNAL_PROXY_CSV)
    source_note = "trade_ledger_only"

    trade_windows: dict[str, dict[str, Any]] = {}
    if not trades.empty:
        trades = trades.copy()
        trades["ticker"] = trades["ticker"].map(normalize_symbol)
        trades["entry_date"] = parse_dates(trades["entry_date"])
        trades["exit_date"] = parse_dates(trades["exit_date"])
        for symbol, group in trades.groupby("ticker"):
            trade_windows[symbol] = {
                "first_trade_entry_date": group["entry_date"].min(),
                "last_trade_exit_date": group["exit_date"].max(),
            }

    signal_windows: dict[str, dict[str, Any]] = {}
    if not signals_proxy.empty and {"candidate_symbol", "date"}.issubset(signals_proxy.columns):
        source_note = "adapter_signal_export_proxy"
        signals_proxy = signals_proxy.copy()
        signals_proxy["candidate_symbol"] = signals_proxy["candidate_symbol"].map(normalize_symbol)
        signals_proxy["date"] = parse_dates(signals_proxy["date"])
        for symbol, group in signals_proxy.groupby("candidate_symbol"):
            signal_windows[symbol] = {
                "first_signal_date": group["date"].min(),
                "last_signal_date": group["date"].max(),
            }

    all_symbols = sorted(set(trade_windows) | set(signal_windows))
    rows: list[dict[str, Any]] = []
    for symbol in all_symbols:
        signal_info = signal_windows.get(symbol, {})
        trade_info = trade_windows.get(symbol, {})
        start_candidates = [value for value in [signal_info.get("first_signal_date"), trade_info.get("first_trade_entry_date")] if value is not None and not pd.isna(value)]
        end_candidates = [value for value in [signal_info.get("last_signal_date"), trade_info.get("last_trade_exit_date")] if value is not None and not pd.isna(value)]
        rows.append(
            {
                "symbol": symbol,
                "first_signal_date": timestamp_str(signal_info.get("first_signal_date")),
                "last_signal_date": timestamp_str(signal_info.get("last_signal_date")),
                "first_trade_entry_date": timestamp_str(trade_info.get("first_trade_entry_date")),
                "last_trade_exit_date": timestamp_str(trade_info.get("last_trade_exit_date")),
                "required_start_date": timestamp_str(min(start_candidates) if start_candidates else None),
                "required_end_date": timestamp_str(max(end_candidates) if end_candidates else None),
            }
        )
    return pd.DataFrame(rows), source_note


def build_data_inventory(support: dict[str, Any]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []

    key_files = [
        SIGNAL_PROXY_CSV,
        RAW_CACHE,
        TRADES_CSV,
        EQUITY_CSV,
        TRAINING_MATRIX,
        PIT_MEMBERSHIP,
        MASTER_PARQUET,
        OOS_PARQUET,
        UNIVERSE_METADATA,
    ]
    for path in key_files:
        if not path.exists():
            rows.append(
                {
                    "file_path": rel(path),
                    "file_type": path.suffix.lower().lstrip("."),
                    "row_count": "",
                    "min_date": "",
                    "max_date": "",
                    "symbol_count": "",
                    "symbols_covered": "",
                    "adjusted_close_exists": "",
                    "usable_for_2017_2019": "",
                    "read_status": "MISSING",
                    "notes": "",
                }
            )
            continue
        if path.suffix.lower() == ".csv":
            rows.append(inventory_csv(path))
        elif path.suffix.lower() == ".parquet":
            rows.append(inventory_parquet(path, support))
        elif path.suffix.lower() == ".json":
            rows.append(inventory_json(path))

    for path in sorted(DATA_CACHE.glob("*.csv")):
        rows.append(inventory_csv(path, symbol_override=normalize_symbol(path.stem)))

    for path in sorted(EXTENDED_CACHE.glob("*.parquet")):
        rows.append(inventory_parquet(path, support, symbol_override=normalize_symbol(path.stem)))

    return pd.DataFrame(rows)


def build_archive_inventory(support: dict[str, Any]) -> pd.DataFrame:
    build_text = read_text(ARCHIVE / "build_master_dataset.py")
    engine_text = read_text(ARCHIVE / "walk_forward_engine.py")
    sim_text = read_text(ARCHIVE / "walk_forward_portfolio_sim.py")
    replay_summary = read_csv_safe(REPLAY_SUMMARY)
    replay_status = ""
    if not replay_summary.empty and "trust_label" in replay_summary.columns:
        replay_status = str(replay_summary.iloc[0].get("trust_label", ""))

    rows = [
        {
            "artifact": rel(ARCHIVE / "build_master_dataset.py"),
            "artifact_type": "script",
            "exists": (ARCHIVE / "build_master_dataset.py").exists(),
            "read_status": "READ_OK",
            "depends_on": "data_cache/*.csv,archive/raw_nifty500_cache.csv,approved_universe.json",
            "writes_to": "archive/nifty50_master_history.parquet",
            "static_universe_filter": "combined[\"Ticker\"].isin(approved_tickers)" in build_text,
            "requires_parquet_runtime": True,
            "requires_xgboost": False,
            "safe_as_is": False,
            "research_wrapper_possible": True,
            "notes": "As-is run overwrites archive/nifty50_master_history.parquet and hardcodes approved_universe.json filtering.",
        },
        {
            "artifact": rel(ARCHIVE / "walk_forward_engine.py"),
            "artifact_type": "script",
            "exists": (ARCHIVE / "walk_forward_engine.py").exists(),
            "read_status": "READ_OK",
            "depends_on": "archive/nifty50_master_history.parquet,archive/universe_metadata.json,xgboost",
            "writes_to": "archive/walk_forward_oos_signals.parquet",
            "static_universe_filter": "MASTER_FILE" in engine_text,
            "requires_parquet_runtime": True,
            "requires_xgboost": True,
            "safe_as_is": False,
            "research_wrapper_possible": True,
            "notes": "As-is run overwrites archive/walk_forward_oos_signals.parquet and needs xgboost plus parquet support.",
        },
        {
            "artifact": rel(ARCHIVE / "walk_forward_portfolio_sim.py"),
            "artifact_type": "script",
            "exists": (ARCHIVE / "walk_forward_portfolio_sim.py").exists(),
            "read_status": "READ_OK",
            "depends_on": "archive/walk_forward_oos_signals.parquet,archive/nifty50_master_history.parquet",
            "writes_to": "archive/walk_forward_trades.csv,archive/walk_forward_equity.csv",
            "static_universe_filter": False,
            "requires_parquet_runtime": True,
            "requires_xgboost": False,
            "safe_as_is": False,
            "research_wrapper_possible": True,
            "notes": "As-is run overwrites archived reference CSVs; safe rerun needs redirected outputs.",
        },
        {
            "artifact": rel(MASTER_PARQUET),
            "artifact_type": "parquet",
            "exists": MASTER_PARQUET.exists(),
            "read_status": "READ_OK" if support["parquet_readable"] else "PARQUET_ENGINE_UNAVAILABLE",
            "depends_on": "",
            "writes_to": "",
            "static_universe_filter": True,
            "requires_parquet_runtime": True,
            "requires_xgboost": False,
            "safe_as_is": True,
            "research_wrapper_possible": True,
            "notes": "Original master-history parquet exists locally but is unreadable in the bundled runtime.",
        },
        {
            "artifact": rel(OOS_PARQUET),
            "artifact_type": "parquet",
            "exists": OOS_PARQUET.exists(),
            "read_status": "READ_OK" if support["parquet_readable"] else "PARQUET_ENGINE_UNAVAILABLE",
            "depends_on": "",
            "writes_to": "",
            "static_universe_filter": "",
            "requires_parquet_runtime": True,
            "requires_xgboost": False,
            "safe_as_is": True,
            "research_wrapper_possible": True,
            "notes": f"Canonical OOS parquet exists; prior replay summary trust label: {replay_status or 'UNKNOWN'}.",
        },
        {
            "artifact": rel(SIGNAL_PROXY_CSV),
            "artifact_type": "csv",
            "exists": SIGNAL_PROXY_CSV.exists(),
            "read_status": "READ_OK" if SIGNAL_PROXY_CSV.exists() else "MISSING",
            "depends_on": "Derived earlier from archive/walk_forward_oos_signals.parquet",
            "writes_to": "",
            "static_universe_filter": "",
            "requires_parquet_runtime": False,
            "requires_xgboost": False,
            "safe_as_is": True,
            "research_wrapper_possible": True,
            "notes": "Full-span canonical signal export is a strong local proxy when parquet is unreadable.",
        },
    ]
    return pd.DataFrame(rows)


def build_symbol_coverage() -> tuple[pd.DataFrame, dict[str, Any]]:
    required, source_note = load_required_symbol_windows()
    data_cache_ranges = load_range_from_per_symbol_csvs()
    raw_cache_ranges = load_range_from_long_csv(RAW_CACHE, "Date", "Ticker")
    combined = combine_ranges(data_cache_ranges, raw_cache_ranges)
    extended_present = {normalize_symbol(path.stem) for path in EXTENDED_CACHE.glob("*.parquet")}

    rows: list[dict[str, Any]] = []
    required_window_covered_count = 0
    for _, record in required.iterrows():
        symbol = record["symbol"]
        combo = combined.get(symbol, {})
        min_date = combo.get("min_date")
        max_date = combo.get("max_date")
        req_start = pd.to_datetime(record["required_start_date"], errors="coerce")
        req_end = pd.to_datetime(record["required_end_date"], errors="coerce")
        data_cache_range = data_cache_ranges.get(symbol)
        raw_cache_range = raw_cache_ranges.get(symbol)

        has_readable = min_date is not None and max_date is not None
        if not has_readable:
            if symbol in extended_present:
                coverage_class = "READ_ERROR"
            else:
                coverage_class = "MISSING_ENTIRELY"
        elif min_date >= RAW_CACHE_START:
            coverage_class = "COVERED_FROM_2020_ONLY"
        elif min_date <= FULL_SPAN_START and max_date >= FULL_SPAN_END:
            coverage_class = "FULL_2017_2026_COVERED"
        else:
            coverage_class = "MISSING_PRE_2020"

        required_window_covered = bool(
            has_readable
            and pd.notna(req_start)
            and pd.notna(req_end)
            and min_date <= req_start
            and max_date >= req_end
        )
        if required_window_covered:
            required_window_covered_count += 1

        notes = []
        if coverage_class == "COVERED_FROM_2020_ONLY":
            notes.append("Readable OHLCV starts in or after 2020.")
        if coverage_class == "READ_ERROR":
            notes.append("Only parquet presence found in extended_data_cache; bundled runtime cannot read parquet.")
        if required_window_covered and coverage_class != "FULL_2017_2026_COVERED":
            notes.append("Required signal/trade window is still fully covered locally despite later IPO/start date.")
        if not required_window_covered and pd.notna(req_start):
            notes.append("Required signal/trade window is not fully covered by readable local OHLCV.")

        rows.append(
            {
                "symbol": symbol,
                "coverage_class": coverage_class if coverage_class in ALLOWED_COVERAGE else "READ_ERROR",
                "required_window_covered": required_window_covered,
                "first_signal_date": record["first_signal_date"],
                "last_signal_date": record["last_signal_date"],
                "first_trade_entry_date": record["first_trade_entry_date"],
                "last_trade_exit_date": record["last_trade_exit_date"],
                "required_start_date": record["required_start_date"],
                "required_end_date": record["required_end_date"],
                "data_cache_min_date": timestamp_str(data_cache_range.min_date) if data_cache_range else "",
                "data_cache_max_date": timestamp_str(data_cache_range.max_date) if data_cache_range else "",
                "raw_cache_min_date": timestamp_str(raw_cache_range.min_date) if raw_cache_range else "",
                "raw_cache_max_date": timestamp_str(raw_cache_range.max_date) if raw_cache_range else "",
                "readable_ohlcv_min_date": timestamp_str(min_date),
                "readable_ohlcv_max_date": timestamp_str(max_date),
                "extended_data_parquet_present": symbol in extended_present,
                "available_source_paths": combo.get("sources", ""),
                "required_symbol_source": source_note,
                "notes": " ".join(notes),
            }
        )

    coverage_df = (
        pd.DataFrame(rows)
        .fillna("")
        .sort_values(["required_window_covered", "symbol"], ascending=[False, True])
        .reset_index(drop=True)
    )
    stats = {
        "required_symbol_count": int(len(coverage_df)),
        "required_window_covered_count": int(required_window_covered_count),
        "required_window_uncovered_count": int(len(coverage_df) - required_window_covered_count),
        "required_symbol_source": source_note,
    }
    return coverage_df, stats


def build_missing_data(coverage_df: pd.DataFrame, support: dict[str, Any]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for _, row in coverage_df.iterrows():
        if row["required_window_covered"]:
            continue
        rows.append(
            {
                "entity_type": "SYMBOL",
                "entity_name": row["symbol"],
                "issue_type": row["coverage_class"],
                "severity": "BLOCKER",
                "detail": row["notes"],
                "next_action": "Recover missing OHLCV history or reconcile symbol-specific local cache gaps.",
            }
        )

    if not support["parquet_readable"]:
        rows.append(
            {
                "entity_type": "RUNTIME",
                "entity_name": "parquet_support",
                "issue_type": "PARQUET_ENGINE_UNAVAILABLE",
                "severity": "LIMITATION",
                "detail": "Bundled runtime lacks pyarrow/fastparquet, so archived parquets cannot be read directly here.",
                "next_action": "Use research wrapper with readable CSV caches or switch to a parquet-capable research runtime.",
            }
        )
    if not support["xgboost_available"]:
        rows.append(
            {
                "entity_type": "RUNTIME",
                "entity_name": "xgboost",
                "issue_type": "XGBOOST_UNAVAILABLE",
                "severity": "LIMITATION",
                "detail": "Bundled runtime cannot rerun archive/walk_forward_engine.py as-is because xgboost is unavailable.",
                "next_action": "Use canonical signal export for replay or run model-generation work in a compatible research environment.",
            }
        )
    rows.append(
        {
            "entity_type": "ENGINE",
            "entity_name": "archive/walk_forward_engine.py",
            "issue_type": "AS_IS_OUTPUT_OVERWRITE_RISK",
            "severity": "SAFETY",
            "detail": "Archive engine and portfolio simulator hardcode archive output paths and would overwrite canonical reference files if run directly.",
            "next_action": "Build a research-only wrapper that redirects outputs outside archive/ before any rerun.",
        }
    )
    return pd.DataFrame(rows)


def markdown_table(df: pd.DataFrame, max_rows: int = 25) -> str:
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


def determine_reconstruction_status(coverage_stats: dict[str, Any], support: dict[str, Any]) -> tuple[str, str]:
    all_required_covered = coverage_stats["required_window_uncovered_count"] == 0 and coverage_stats["required_symbol_count"] > 0
    signal_proxy_ready = SIGNAL_PROXY_CSV.exists()

    if all_required_covered and signal_proxy_ready:
        return (
            "EXACT_FULL_RECONSTRUCTION_POSSIBLE",
            "Local exact replay appears feasible via canonical signal export plus merged readable OHLCV caches, even though the archived engine is not safely runnable as-is in this runtime.",
        )
    if signal_proxy_ready and coverage_stats["required_window_covered_count"] > 0:
        return (
            "PARTIAL_RECONSTRUCTION_ONLY",
            "Only a partial local exact replay is currently possible because some required symbol windows are not fully covered by readable OHLCV.",
        )
    if not support["parquet_readable"] and not signal_proxy_ready:
        return (
            "ENGINE_NOT_REPRODUCIBLE",
            "Neither direct parquet replay nor a canonical signal export is locally usable in this runtime.",
        )
    return (
        "NEEDS_DATA_DOWNLOAD",
        "Local files are insufficient for a full exact PIT-clean replay without recovering additional data or a better runtime.",
    )


def build_summary(coverage_stats: dict[str, Any], support: dict[str, Any], data_inventory: pd.DataFrame) -> pd.DataFrame:
    status, reason = determine_reconstruction_status(coverage_stats, support)
    file_paths = data_inventory["file_path"].astype(str)
    data_cache_rows = data_inventory[file_paths.str.startswith("data_cache\\") | file_paths.str.startswith("data_cache/")]
    raw_cache_row = data_inventory[data_inventory["file_path"] == rel(RAW_CACHE)]
    signals_row = data_inventory[data_inventory["file_path"] == rel(SIGNAL_PROXY_CSV)]

    summary = {
        "full_reconstruction_status": status,
        "status_reason": reason,
        "archive_engine_safely_reproducible_as_is": False,
        "archive_engine_research_wrapper_possible": True,
        "canonical_signal_export_available": SIGNAL_PROXY_CSV.exists(),
        "canonical_signal_export_span_start": signals_row.iloc[0]["min_date"] if not signals_row.empty else "",
        "canonical_signal_export_span_end": signals_row.iloc[0]["max_date"] if not signals_row.empty else "",
        "parquet_runtime_readable": support["parquet_readable"],
        "xgboost_available_in_runtime": support["xgboost_available"],
        "required_symbol_count": coverage_stats["required_symbol_count"],
        "required_symbol_windows_fully_covered": coverage_stats["required_window_covered_count"],
        "required_symbol_windows_missing": coverage_stats["required_window_uncovered_count"],
        "data_cache_file_count": int(len(data_cache_rows)),
        "data_cache_min_date": data_cache_rows["min_date"].replace("", pd.NA).dropna().min() if not data_cache_rows.empty else "",
        "data_cache_max_date": data_cache_rows["max_date"].replace("", pd.NA).dropna().max() if not data_cache_rows.empty else "",
        "raw_cache_min_date": raw_cache_row.iloc[0]["min_date"] if not raw_cache_row.empty else "",
        "raw_cache_max_date": raw_cache_row.iloc[0]["max_date"] if not raw_cache_row.empty else "",
        "pit_membership_present": PIT_MEMBERSHIP.exists(),
        "pit_clean_2020_slice_exact_report_present": PIT_CLEAN_REPORT.exists(),
        "exact_next_task": (
            "Extend the research-only PIT-clean replay to merge data_cache/*.csv with archive/raw_nifty500_cache.csv and rerun the full 2017-2026 canonical-signal event-driven backtest."
            if status == "EXACT_FULL_RECONSTRUCTION_POSSIBLE"
            else "Recover missing readable OHLCV or move the replay into a parquet-capable research wrapper before rerunning the full span."
        ),
    }
    return pd.DataFrame([summary])


def write_report(summary: pd.DataFrame, archive_inventory: pd.DataFrame, coverage_df: pd.DataFrame, missing_df: pd.DataFrame) -> None:
    summary_row = summary.iloc[0].to_dict()
    covered = coverage_df[coverage_df["required_window_covered"]].copy()
    uncovered = coverage_df[~coverage_df["required_window_covered"]].copy()

    lines = [
        "# Old Pool A Full Reconstruction Readiness Report",
        "",
        "Research-only audit. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic was modified.",
        "",
        "## Executive Verdict",
        f"- Full exact 2017-2026 reconstruction status: `{summary_row['full_reconstruction_status']}`",
        f"- Archive engine safely reproducible as-is: `{summary_row['archive_engine_safely_reproducible_as_is']}`",
        f"- Archive engine wrapper possible: `{summary_row['archive_engine_research_wrapper_possible']}`",
        f"- Canonical signal export available: `{summary_row['canonical_signal_export_available']}`",
        f"- Canonical signal export span: `{summary_row['canonical_signal_export_span_start']}` to `{summary_row['canonical_signal_export_span_end']}`",
        f"- Required symbol windows fully covered locally: `{summary_row['required_symbol_windows_fully_covered']}/{summary_row['required_symbol_count']}`",
        f"- Parquet readable in bundled runtime: `{summary_row['parquet_runtime_readable']}`",
        f"- XGBoost available in bundled runtime: `{summary_row['xgboost_available_in_runtime']}`",
        f"- Exact next task: `{summary_row['exact_next_task']}`",
        "",
        "## Why This Status",
        f"- {summary_row['status_reason']}",
        "- The archived engine stack is not safe to run directly because it hardcodes archive output paths and would overwrite canonical reference artifacts.",
        "- The bundled runtime does not have parquet support or xgboost, so direct archive model regeneration is blocked here.",
        "- The local repo does contain a full-span canonical signal export plus legacy per-symbol CSV caches, which may be enough for a research-only full replay wrapper.",
        "",
        "## Readiness Summary",
        markdown_table(summary),
        "",
        "## Archive Reproducibility Inventory",
        markdown_table(archive_inventory),
        "",
        "## Covered Required Windows",
        markdown_table(
            covered[
                [
                    "symbol",
                    "coverage_class",
                    "required_start_date",
                    "required_end_date",
                    "readable_ohlcv_min_date",
                    "readable_ohlcv_max_date",
                    "notes",
                ]
            ],
            max_rows=40,
        ),
        "",
        "## Uncovered Or Constrained Windows",
        markdown_table(
            uncovered[
                [
                    "symbol",
                    "coverage_class",
                    "required_start_date",
                    "required_end_date",
                    "readable_ohlcv_min_date",
                    "readable_ohlcv_max_date",
                    "notes",
                ]
            ],
            max_rows=40,
        ),
        "",
        "## Missing / Blocking Items",
        markdown_table(missing_df, max_rows=60),
        "",
        "Generated by `research/old_pool_a_full_reconstruction_readiness_audit.py`.",
    ]
    REPORT_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    configure_stdout()
    PIT_REPORTS.mkdir(parents=True, exist_ok=True)
    support = parquet_support_status()
    data_inventory = build_data_inventory(support)
    archive_inventory = build_archive_inventory(support)
    coverage_df, coverage_stats = build_symbol_coverage()
    missing_df = build_missing_data(coverage_df, support)
    summary = build_summary(coverage_stats, support, data_inventory)

    data_inventory.to_csv(DATA_INVENTORY_OUT, index=False)
    archive_inventory.to_csv(ARCHIVE_INVENTORY_OUT, index=False)
    coverage_df.to_csv(SYMBOL_COVERAGE_OUT, index=False)
    missing_df.to_csv(MISSING_DATA_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    write_report(summary, archive_inventory, coverage_df, missing_df)

    print(f"Wrote {DATA_INVENTORY_OUT}")
    print(f"Wrote {MISSING_DATA_OUT}")
    print(f"Wrote {ARCHIVE_INVENTORY_OUT}")
    print(f"Wrote {SYMBOL_COVERAGE_OUT}")
    print(f"Wrote {SUMMARY_OUT}")
    print(f"Wrote {REPORT_OUT}")


if __name__ == "__main__":
    main()
