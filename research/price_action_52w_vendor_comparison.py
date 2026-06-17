"""Vendor/source comparison for Price Action 52W OHLC fallback.

Research-only layer for resolving the delayed-close end-of-sample blocker.
It inventories safe data sources, creates symbol/vendor mappings, attempts only
non-production research fetches when libraries are available, and emits a manual
CSV import contract. It does not mutate root data caches or runtime state.
"""

from __future__ import annotations

import importlib.util
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs" / "strategy_dossiers"

SNAPSHOT_CACHE = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
FILL_REALISM_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_fill_realism"
DATA_UPGRADE_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_data_upgrade"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_vendor_comparison"
VENDOR_OHLCV_DIR = OUT_DIR / "vendor_ohlcv"
MANUAL_IMPORT_DIR = OUT_DIR / "manual_import"
MANUAL_TEMPLATE_DIR = OUT_DIR / "manual_import_template"

MISSING_TRADES = FILL_REALISM_DIR / "price_action_52w_missing_delayed_close_trades.csv"
REQUIRED_SYMBOL_LIST = DATA_UPGRADE_DIR / "price_action_52w_required_symbol_list.csv"
DATA_UPGRADE_READINESS = DATA_UPGRADE_DIR / "price_action_52w_data_upgrade_readiness.csv"
DATA_UPGRADE_EXTENDED = DATA_UPGRADE_DIR / "extended_ohlcv"

SOURCE_INVENTORY_OUT = OUT_DIR / "price_action_52w_vendor_source_inventory.csv"
REQUIRED_VENDOR_MAP_OUT = OUT_DIR / "price_action_52w_required_symbol_vendor_map.csv"
AVAILABILITY_MATRIX_OUT = OUT_DIR / "price_action_52w_vendor_availability_matrix.csv"
FETCH_ATTEMPTS_OUT = OUT_DIR / "price_action_52w_vendor_fetch_attempts.csv"
MANUAL_CONTRACT_OUT = OUT_DIR / "price_action_52w_manual_csv_import_contract.csv"
READINESS_OUT = OUT_DIR / "price_action_52w_vendor_comparison_readiness.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_vendor_comparison_report.md"
DOC_OUT = DOCS / "PRICE_ACTION_52W_VENDOR_COMPARISON.md"
MANUAL_TEMPLATE_OUT = MANUAL_TEMPLATE_DIR / "price_action_52w_manual_ohlcv_template.csv"

SNAPSHOT_FINAL_DATE = pd.Timestamp("2026-06-12")
REQUIRED_NEXT_DATE = pd.Timestamp("2026-06-15")
HARD_WARNING = "This does not authorize live trading, broker execution, tiny paper, or production routing."


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except Exception:
        return str(path)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def write_csv(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def markdown_table(df: pd.DataFrame, max_rows: int = 80) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy().fillna("")
    for col in view.columns:
        view[col] = view[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(view.columns.astype(str)) + " |"
    sep = "| " + " | ".join(["---"] * len(view.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in view.to_numpy(dtype=str)]
    suffix = "" if len(df) <= max_rows else f"\n\n_Showing {max_rows} of {len(df)} rows._"
    return "\n".join([header, sep, *rows]) + suffix


def module_available(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def normalize_ohlcv(path: Path) -> pd.DataFrame:
    df = read_csv(path)
    if df.empty:
        return pd.DataFrame()
    rename = {}
    for col in df.columns:
        low = str(col).strip().lower()
        if low in {"date", "datetime"}:
            rename[col] = "Date"
        elif low == "open":
            rename[col] = "Open"
        elif low == "high":
            rename[col] = "High"
        elif low == "low":
            rename[col] = "Low"
        elif low in {"close", "adj close", "adj_close"}:
            rename[col] = "Close"
        elif low in {"volume", "vol"}:
            rename[col] = "Volume"
        elif low in {"symbol", "ticker"}:
            rename[col] = "Symbol"
    df = df.rename(columns=rename)
    if "Date" not in df.columns:
        return pd.DataFrame()
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df = df.dropna(subset=["Date"]).sort_values("Date")
    return df


def symbol_path(source_name: str, symbol: str) -> Path:
    if source_name == "validated_snapshot_cache":
        return SNAPSHOT_CACHE / f"{symbol}.csv"
    if source_name == "data_upgrade_extended_ohlcv":
        return DATA_UPGRADE_EXTENDED / f"{symbol}.csv"
    if source_name == "vendor_ohlcv":
        return VENDOR_OHLCV_DIR / f"{symbol}.csv"
    if source_name == "manual_import":
        return MANUAL_IMPORT_DIR / f"{symbol}.csv"
    return Path()


def required_symbols() -> pd.DataFrame:
    required = read_csv(REQUIRED_SYMBOL_LIST)
    if required.empty:
        missing = read_csv(MISSING_TRADES)
        if missing.empty:
            return pd.DataFrame()
        rows = []
        for symbol, group in missing.groupby("symbol"):
            rows.append(
                {
                    "symbol": symbol,
                    "missing_fill_count": int(len(group)),
                    "required_next_close_date_estimate": REQUIRED_NEXT_DATE.date().isoformat(),
                    "caveat": "Built from missing delayed-close trades because required symbol list was unavailable.",
                }
            )
        required = pd.DataFrame(rows)
    if "symbol" not in required.columns:
        return pd.DataFrame()
    required = required.copy()
    required["symbol"] = required["symbol"].astype(str).str.strip()
    required = required[required["symbol"] != ""].drop_duplicates("symbol")
    if "missing_fill_count" not in required.columns:
        required["missing_fill_count"] = 1
    if "required_next_close_date_estimate" not in required.columns:
        required["required_next_close_date_estimate"] = REQUIRED_NEXT_DATE.date().isoformat()
    return required.sort_values("symbol").reset_index(drop=True)


def required_symbol_vendor_map(required: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for row in required.to_dict("records"):
        symbol = str(row["symbol"])
        rows.append(
            {
                "internal_symbol": symbol,
                "yahoo_ticker": f"{symbol}.NS",
                "nse_symbol": symbol,
                "possible_csv_filename": f"{symbol}.csv",
                "required_after_date": SNAPSHOT_FINAL_DATE.date().isoformat(),
                "minimum_required_date": str(row.get("required_next_close_date_estimate") or REQUIRED_NEXT_DATE.date().isoformat()),
                "missing_fill_count": int(row.get("missing_fill_count", 1) or 1),
                "caveat": "Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12.",
            }
        )
    return pd.DataFrame(rows)


def source_inventory() -> pd.DataFrame:
    yfinance_available = module_available("yfinance")
    pdr_available = module_available("pandas_datareader")
    project_yf_script = ROOT / "research" / "v0_8_research_market_data_snapshot_refresh.py"
    runtime_price_script = ROOT / "scripts" / "refresh_runtime_prices.py"
    angel_engine = ROOT / "archive" / "angel_one_engine.py"
    rows = [
        {
            "source_name": "validated_snapshot_cache",
            "available": SNAPSHOT_CACHE.exists(),
            "access_method": "local_csv_read_only",
            "requires_internet": False,
            "supports_open_high_low_close_volume": True,
            "supports_dates_after_2026_06_12": False,
            "mutation_risk": "NONE_READ_ONLY",
            "caveat": "Current validated snapshot ends at 2026-06-12; root data_cache not used.",
        },
        {
            "source_name": "data_upgrade_extended_ohlcv",
            "available": DATA_UPGRADE_EXTENDED.exists() and any(DATA_UPGRADE_EXTENDED.glob("*.csv")),
            "access_method": "report_local_csv_read_only",
            "requires_internet": False,
            "supports_open_high_low_close_volume": True,
            "supports_dates_after_2026_06_12": False,
            "mutation_risk": "NONE_READ_ONLY",
            "caveat": "Prior data upgrade folder exists but no fetched OHLCV rows were available.",
        },
        {
            "source_name": "vendor_ohlcv",
            "available": VENDOR_OHLCV_DIR.exists() and any(VENDOR_OHLCV_DIR.glob("*.csv")),
            "access_method": "report_local_vendor_csv",
            "requires_internet": False,
            "supports_open_high_low_close_volume": True,
            "supports_dates_after_2026_06_12": VENDOR_OHLCV_DIR.exists() and any(VENDOR_OHLCV_DIR.glob("*.csv")),
            "mutation_risk": "LOW_REPORT_FOLDER_ONLY",
            "caveat": "Safe report-local target for fetched vendor OHLCV.",
        },
        {
            "source_name": "manual_import",
            "available": MANUAL_IMPORT_DIR.exists() and any(MANUAL_IMPORT_DIR.glob("*.csv")),
            "access_method": "manual_report_local_csv",
            "requires_internet": False,
            "supports_open_high_low_close_volume": True,
            "supports_dates_after_2026_06_12": MANUAL_IMPORT_DIR.exists() and any(MANUAL_IMPORT_DIR.glob("*.csv")),
            "mutation_risk": "LOW_REPORT_FOLDER_ONLY",
            "caveat": "Preferred no-network fallback; place files in report-local manual_import folder.",
        },
        {
            "source_name": "yfinance",
            "available": yfinance_available,
            "access_method": "python_package_download",
            "requires_internet": True,
            "supports_open_high_low_close_volume": True,
            "supports_dates_after_2026_06_12": yfinance_available,
            "mutation_risk": "LOW_IF_OUTPUT_REPORT_LOCAL",
            "caveat": "Unavailable in current bundled runtime." if not yfinance_available else "Use only report-local output.",
        },
        {
            "source_name": "pandas_datareader",
            "available": pdr_available,
            "access_method": "python_package_download",
            "requires_internet": True,
            "supports_open_high_low_close_volume": True,
            "supports_dates_after_2026_06_12": pdr_available,
            "mutation_risk": "LOW_IF_OUTPUT_REPORT_LOCAL",
            "caveat": "Unavailable in current bundled runtime." if not pdr_available else "Provider support must be verified.",
        },
        {
            "source_name": "v0_8_snapshot_refresh_wrapper",
            "available": project_yf_script.exists(),
            "access_method": rel(project_yf_script),
            "requires_internet": True,
            "supports_open_high_low_close_volume": True,
            "supports_dates_after_2026_06_12": yfinance_available,
            "mutation_risk": "LOW_IF_DATA_DIR_REPORT_LOCAL",
            "caveat": "Reusable pattern exists but depends on yfinance availability.",
        },
        {
            "source_name": "runtime_price_refresh_script",
            "available": runtime_price_script.exists(),
            "access_method": rel(runtime_price_script),
            "requires_internet": True,
            "supports_open_high_low_close_volume": False,
            "supports_dates_after_2026_06_12": False,
            "mutation_risk": "RUNTIME_STATE_RISK_DO_NOT_USE",
            "caveat": "Quote/runtime script, not OHLCV vendor history source for this research task.",
        },
        {
            "source_name": "angel_one_candle_engine",
            "available": angel_engine.exists(),
            "access_method": rel(angel_engine),
            "requires_internet": True,
            "supports_open_high_low_close_volume": True,
            "supports_dates_after_2026_06_12": False,
            "mutation_risk": "BROKER_API_FORBIDDEN_DO_NOT_USE",
            "caveat": "Broker-facing archive engine is explicitly forbidden for this task.",
        },
    ]
    return pd.DataFrame(rows)


def local_source_availability(source_name: str, symbol: str) -> dict[str, Any]:
    path = symbol_path(source_name, symbol)
    df = normalize_ohlcv(path)
    if df.empty:
        return {
            "source_name": source_name,
            "symbol": symbol,
            "fetch_or_load_success": False,
            "rows_after_2026_06_12": 0,
            "first_available_date": "",
            "last_available_date": "",
            "has_open": False,
            "has_high": False,
            "has_low": False,
            "has_close": False,
            "has_volume": False,
            "caveat": "No local OHLCV file found or file is not readable.",
        }
    rows_after = int((df["Date"] > SNAPSHOT_FINAL_DATE).sum())
    return {
        "source_name": source_name,
        "symbol": symbol,
        "fetch_or_load_success": True,
        "rows_after_2026_06_12": rows_after,
        "first_available_date": df["Date"].min().date().isoformat(),
        "last_available_date": df["Date"].max().date().isoformat(),
        "has_open": "Open" in df.columns,
        "has_high": "High" in df.columns,
        "has_low": "Low" in df.columns,
        "has_close": "Close" in df.columns,
        "has_volume": "Volume" in df.columns,
        "caveat": "" if rows_after > 0 else "No rows after 2026-06-12.",
    }


def vendor_availability_matrix(required: pd.DataFrame, inventory: pd.DataFrame) -> pd.DataFrame:
    rows = []
    local_sources = ["validated_snapshot_cache", "data_upgrade_extended_ohlcv", "vendor_ohlcv", "manual_import"]
    for symbol in required["symbol"].astype(str).tolist() if not required.empty else []:
        for source in local_sources:
            rows.append(local_source_availability(source, symbol))
        for source in ["yfinance", "pandas_datareader"]:
            available = bool(inventory.loc[inventory["source_name"] == source, "available"].iloc[0])
            rows.append(
                {
                    "source_name": source,
                    "symbol": symbol,
                    "fetch_or_load_success": False,
                    "rows_after_2026_06_12": 0,
                    "first_available_date": "",
                    "last_available_date": "",
                    "has_open": bool(available),
                    "has_high": bool(available),
                    "has_low": bool(available),
                    "has_close": bool(available),
                    "has_volume": bool(available),
                    "caveat": "Package available; fetch handled separately." if available else "External package unavailable; no fetch attempted.",
                }
            )
    return pd.DataFrame(rows)


def normalize_download_frame(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(col[0]) for col in out.columns]
    out = out.reset_index()
    rename = {}
    for col in out.columns:
        low = str(col).strip().lower()
        if low in {"date", "datetime"}:
            rename[col] = "Date"
        elif low == "open":
            rename[col] = "Open"
        elif low == "high":
            rename[col] = "High"
        elif low == "low":
            rename[col] = "Low"
        elif low == "close":
            rename[col] = "Close"
        elif low == "volume":
            rename[col] = "Volume"
    out = out.rename(columns=rename)
    required = ["Date", "Open", "High", "Low", "Close", "Volume"]
    if not set(required).issubset(out.columns):
        return pd.DataFrame()
    out = out[required].copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    return out.dropna(subset=["Date", "Close"]).sort_values("Date").drop_duplicates("Date")


def fetch_attempts(required: pd.DataFrame, inventory: pd.DataFrame) -> pd.DataFrame:
    yfinance_available = bool(inventory.loc[inventory["source_name"] == "yfinance", "available"].iloc[0])
    rows = []
    if not yfinance_available:
        for symbol in required["symbol"].astype(str).tolist() if not required.empty else []:
            rows.append(
                {
                    "source_name": "yfinance",
                    "symbol": symbol,
                    "ticker": f"{symbol}.NS",
                    "fetch_attempted": False,
                    "fetch_success": False,
                    "rows_fetched": 0,
                    "first_fetched_date": "",
                    "last_fetched_date": "",
                    "output_path": "",
                    "failure_reason": "DATA_VENDOR_FETCH_UNAVAILABLE",
                    "caveat": "yfinance unavailable in bundled runtime; no synthetic data written.",
                }
            )
        return pd.DataFrame(rows)

    import yfinance as yf  # type: ignore

    VENDOR_OHLCV_DIR.mkdir(parents=True, exist_ok=True)
    for symbol in required["symbol"].astype(str).tolist() if not required.empty else []:
        ticker = f"{symbol}.NS"
        try:
            raw = yf.download(ticker, start="2026-06-13", progress=False, auto_adjust=False, actions=False)
            df = normalize_download_frame(raw)
            if df.empty:
                raise ValueError("FETCH_RETURNED_NO_USABLE_OHLCV")
            out_path = VENDOR_OHLCV_DIR / f"{symbol}.csv"
            write_csv(out_path, df)
            rows.append(
                {
                    "source_name": "yfinance",
                    "symbol": symbol,
                    "ticker": ticker,
                    "fetch_attempted": True,
                    "fetch_success": True,
                    "rows_fetched": int(len(df)),
                    "first_fetched_date": df["Date"].min().date().isoformat(),
                    "last_fetched_date": df["Date"].max().date().isoformat(),
                    "output_path": rel(out_path),
                    "failure_reason": "",
                    "caveat": "Research-only vendor OHLCV written under reports.",
                }
            )
        except Exception as exc:
            rows.append(
                {
                    "source_name": "yfinance",
                    "symbol": symbol,
                    "ticker": ticker,
                    "fetch_attempted": True,
                    "fetch_success": False,
                    "rows_fetched": 0,
                    "first_fetched_date": "",
                    "last_fetched_date": "",
                    "output_path": "",
                    "failure_reason": type(exc).__name__,
                    "caveat": str(exc)[:240],
                }
            )
    return pd.DataFrame(rows)


def manual_import_contract(required: pd.DataFrame) -> pd.DataFrame:
    MANUAL_TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
    MANUAL_IMPORT_DIR.mkdir(parents=True, exist_ok=True)
    template_rows = []
    contract_rows = []
    for row in required.to_dict("records"):
        symbol = str(row["symbol"])
        contract_rows.append(
            {
                "symbol": symbol,
                "required_columns": "Date,Open,High,Low,Close,Volume,Symbol",
                "minimum_required_date_range": "2026-06-15 onward until at least one valid next close after 2026-06-12",
                "expected_filename_pattern": f"{symbol}.csv",
                "place_files_under": rel(MANUAL_IMPORT_DIR),
                "validation_rules": "Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes.",
                "caveat": "Manual import remains research-only and must be vendor/source documented before fill recertification.",
            }
        )
        template_rows.append(
            {
                "Date": REQUIRED_NEXT_DATE.date().isoformat(),
                "Open": "",
                "High": "",
                "Low": "",
                "Close": "",
                "Volume": "",
                "Symbol": symbol,
            }
        )
    write_csv(MANUAL_TEMPLATE_OUT, pd.DataFrame(template_rows))
    return pd.DataFrame(contract_rows)


def readiness(
    required: pd.DataFrame,
    inventory: pd.DataFrame,
    matrix: pd.DataFrame,
    attempts: pd.DataFrame,
    manual_contract: pd.DataFrame,
) -> pd.DataFrame:
    required_count = int(required["symbol"].nunique()) if "symbol" in required.columns else 0
    external_available = bool(inventory[(inventory["source_name"].isin(["yfinance", "pandas_datareader"])) & (inventory["available"].astype(bool))].shape[0])
    successful = int(attempts["fetch_success"].sum()) if "fetch_success" in attempts.columns else 0
    next_close = 0
    if not matrix.empty and "rows_after_2026_06_12" in matrix.columns:
        local_rows = matrix[matrix["source_name"].isin(["data_upgrade_extended_ohlcv", "vendor_ohlcv", "manual_import"])]
        if not local_rows.empty:
            next_close = int(local_rows.groupby("symbol")["rows_after_2026_06_12"].max().gt(0).sum())
    manual_created = bool(not manual_contract.empty and MANUAL_TEMPLATE_OUT.exists())

    if next_close == required_count and required_count > 0:
        recommended = "USE_EXISTING_VENDOR_OHLC"
        blocker = "READY_TO_RERUN_FILL_REALISM"
        next_task = "RERUN_PRICE_ACTION_52W_DATA_UPGRADE_WITH_VENDOR_DATA"
    elif successful > 0:
        recommended = "USE_EXISTING_VENDOR_OHLC"
        blocker = "PARTIAL_VENDOR_DATA_AVAILABLE"
        next_task = "RERUN_PRICE_ACTION_52W_DATA_UPGRADE_WITH_VENDOR_DATA"
    elif external_available:
        recommended = "RERUN_DATA_UPGRADE_WITH_YFINANCE"
        blocker = "DATA_VENDOR_FETCH_UNAVAILABLE"
        next_task = "RERUN_PRICE_ACTION_52W_DATA_UPGRADE_WITH_VENDOR_DATA"
    elif manual_created:
        recommended = "USE_MANUAL_OHLC_IMPORT"
        blocker = "WAITING_FOR_MANUAL_OHLC_IMPORT"
        next_task = "IMPORT_MANUAL_PRICE_ACTION_52W_OHLC"
    else:
        recommended = "DATA_VENDOR_UNAVAILABLE"
        blocker = "DATA_VENDOR_FETCH_UNAVAILABLE"
        next_task = "KEEP_PRICE_ACTION_52W_FILL_REALISM_BLOCKED"

    if not external_available and manual_created:
        recommended = "INSTALL_YFINANCE_IN_BUNDLED_RUNTIME_OR_USE_MANUAL_OHLC_IMPORT"
        next_task = "INSTALL_YFINANCE_AND_RERUN_OR_IMPORT_MANUAL_PRICE_ACTION_52W_OHLC"

    return pd.DataFrame(
        [
            {
                "vendor_comparison_created": True,
                "external_fetch_source_available": external_available,
                "successful_symbol_count": successful,
                "required_symbol_count": required_count,
                "symbols_with_next_close_after_snapshot": next_close,
                "manual_import_template_created": manual_created,
                "recommended_path": recommended,
                "fill_realism_blocker_status": blocker,
                "exact_next_task": next_task,
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )


def report_text(
    ready: pd.DataFrame,
    inventory: pd.DataFrame,
    vendor_map: pd.DataFrame,
    matrix: pd.DataFrame,
    attempts: pd.DataFrame,
    manual_contract: pd.DataFrame,
) -> str:
    row = ready.iloc[0].to_dict()
    return f"""# Price Action 52W Vendor Comparison

Research-only vendor/data-source fallback layer for the `VOL_TOP25_SKIP` delayed-close fill blocker. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Vendor comparison created: `{row['vendor_comparison_created']}`
- External fetch source available: `{row['external_fetch_source_available']}`
- Required symbols: `{row['required_symbol_count']}`
- Successful fetched symbols: `{row['successful_symbol_count']}`
- Symbols with next close after snapshot: `{row['symbols_with_next_close_after_snapshot']}`
- Manual import template created: `{row['manual_import_template_created']}`
- Recommended path: `{row['recommended_path']}`
- Fill-realism blocker status: `{row['fill_realism_blocker_status']}`
- Exact next task: `{row['exact_next_task']}`

## Why The Previous Data Extension Failed
The prior OHLC horizon extension failed closed because `yfinance` was unavailable in the bundled runtime. No synthetic next-close data was fabricated, so the delayed-close missing count stayed at `52`.

## Vendor / Source Inventory
{markdown_table(inventory)}

## Required Symbol Vendor Map
{markdown_table(vendor_map)}

## Vendor Availability Matrix
{markdown_table(matrix)}

## Fetch Attempts
{markdown_table(attempts)}

## Manual CSV Import Contract
{markdown_table(manual_contract)}

## Manual Import Instructions
Place one CSV per symbol under `{rel(MANUAL_IMPORT_DIR)}` using the filename pattern `<SYMBOL>.csv`, or use the generated template `{rel(MANUAL_TEMPLATE_OUT)}`. Required columns are `Date`, `Open`, `High`, `Low`, `Close`, `Volume`, and `Symbol`. The minimum useful row is the first valid trading day after `2026-06-12`, expected around `2026-06-15`, but a wider vendor extract is preferred.

## Interpretation
If an approved package such as `yfinance` is installed in the bundled runtime, rerun this script and then rerun the data-upgrade/fill-realism test. If package installation is not desired, use the manual CSV import folder with source-documented OHLCV for the 52 required symbols.

## Hard Warning
{HARD_WARNING}

Generated: {row['generated_at']}
"""


def update_reference_docs(ready: pd.DataFrame) -> None:
    row = ready.iloc[0]
    snippet = (
        "\n\n## Price Action 52W Vendor Comparison\n"
        f"- External fetch source available: `{row['external_fetch_source_available']}`\n"
        f"- Required/successful symbols: `{row['required_symbol_count']}` / `{row['successful_symbol_count']}`\n"
        f"- Symbols with next close after snapshot: `{row['symbols_with_next_close_after_snapshot']}`\n"
        f"- Manual import template created: `{row['manual_import_template_created']}`\n"
        f"- Recommended path: `{row['recommended_path']}`\n"
        f"- Fill-realism blocker status: `{row['fill_realism_blocker_status']}`\n"
        f"- Next task: `{row['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE.md",
        DOCS / "PRICE_ACTION_52W_FILL_MISSING_FORENSICS.md",
        DOCS / "PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE.md",
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Price Action 52W Vendor Comparison"
        if marker in text:
            text = text.split(marker)[0].rstrip() + snippet
        else:
            text = text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    VENDOR_OHLCV_DIR.mkdir(parents=True, exist_ok=True)
    MANUAL_IMPORT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    required = required_symbols()
    inventory = source_inventory()
    vendor_map = required_symbol_vendor_map(required)
    matrix = vendor_availability_matrix(required, inventory)
    attempts = fetch_attempts(required, inventory)
    if not attempts.empty and "fetch_success" in attempts.columns and attempts["fetch_success"].any():
        matrix = vendor_availability_matrix(required, inventory)
    manual_contract = manual_import_contract(required)
    ready = readiness(required, inventory, matrix, attempts, manual_contract)
    report = report_text(ready, inventory, vendor_map, matrix, attempts, manual_contract)

    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(REQUIRED_VENDOR_MAP_OUT, vendor_map)
    write_csv(AVAILABILITY_MATRIX_OUT, matrix)
    write_csv(FETCH_ATTEMPTS_OUT, attempts)
    write_csv(MANUAL_CONTRACT_OUT, manual_contract)
    write_csv(READINESS_OUT, ready)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(ready)

    for path in [
        SOURCE_INVENTORY_OUT,
        REQUIRED_VENDOR_MAP_OUT,
        AVAILABILITY_MATRIX_OUT,
        FETCH_ATTEMPTS_OUT,
        MANUAL_CONTRACT_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_OUT,
        MANUAL_TEMPLATE_OUT,
    ]:
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
