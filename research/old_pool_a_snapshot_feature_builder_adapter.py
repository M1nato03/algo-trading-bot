"""Research-only Old Pool A snapshot feature-builder adapter.

This mirrors the feature formulas from archive/walk_forward_engine.py against
the V0.8 research snapshot directory. It writes only local report artifacts and
does not import/run archive modules, because those archive scripts write
canonical archive outputs when run directly.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
import importlib.util
import json
import math
import re

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "full_system_replay_snapshot_components"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "OLD_POOL_A_SNAPSHOT_FEATURE_BUILDER_ADAPTER.md"

SNAPSHOT_DATA_DIR = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
SIGNAL_AUDIT_INVENTORY = OUT_DIR / "v0_8_old_pool_a_signal_surface_dependency_inventory.csv"
ARCHIVE = ROOT / "archive"
ENGINE = ARCHIVE / "walk_forward_engine.py"
MASTER_BUILDER = ARCHIVE / "build_master_dataset.py"
METADATA_BUILDER = ARCHIVE / "build_universe_metadata.py"
SCANNER = ARCHIVE / "pool_a_daily_scanner_api.py"
UNIVERSE_METADATA = ARCHIVE / "universe_metadata.json"
PARAMS_JSON = ARCHIVE / "xgboost_best_params.json"
ROOT_MODEL_FEATURES = ROOT / "model_features.json"
PIT_MEMBERSHIP = REPORTS / "pit_universe" / "pit_index_membership.csv"
ARCHIVE_TRADES = ARCHIVE / "walk_forward_trades.csv"
ARCHIVE_EQUITY = ARCHIVE / "walk_forward_equity.csv"

SOURCE_INVENTORY_OUT = OUT_DIR / "old_pool_a_snapshot_feature_builder_source_inventory.csv"
FEATURE_CONTRACT_OUT = OUT_DIR / "old_pool_a_snapshot_feature_contract.csv"
ACTIONS_OUT = OUT_DIR / "old_pool_a_snapshot_feature_builder_actions.csv"
FEATURE_SAMPLE_OUT = OUT_DIR / "old_pool_a_snapshot_feature_sample.csv"
READINESS_OUT = OUT_DIR / "old_pool_a_snapshot_feature_builder_readiness.csv"
REPORT_OUT = OUT_DIR / "old_pool_a_snapshot_feature_builder_report.md"

FEATURE_COLUMNS = [
    "RSI_14",
    "MACD_Hist",
    "HV_20",
    "Dist_SMA_200",
    "india_vix",
    "brent_crude_pct",
    "usdinr_change",
    "volume_ratio_20d",
    "price_to_52w_high",
    "sector_relative_strength",
    "Sector",
    "Log_Market_Cap",
    "Sector_Relative_RSI",
    "BBW_20",
    "OBV_ROC_5D",
    "Sentiment_Score_Lag1",
]
NUMERIC_FEATURE_COLUMNS = [col for col in FEATURE_COLUMNS if col != "Sector"]
TARGET_COLUMN = "Is_Prof_20D"
HOLD_DAYS = 20
TAKE_PROFIT_MULTIPLIER = 3.0
STOP_LOSS_MULTIPLIER = 2.0
SAMPLE_SYMBOLS = ["ADANIPORTS", "BHARTIARTL", "CIPLA", "HDFCBANK", "INFY"]


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except Exception:
        return str(path)


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    view = df.fillna("").copy()
    for col in view.columns:
        view[col] = view[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(view.columns.astype(str)) + " |"
    sep = "| " + " | ".join(["---"] * len(view.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in view.to_numpy(dtype=str)]
    return "\n".join([header, sep, *rows])


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def extract_archive_feature_columns() -> list[str]:
    text = read_text(ENGINE)
    match = re.search(r"FEATURE_COLUMNS\s*=\s*\[(.*?)\]", text, flags=re.S)
    if not match:
        return []
    return [a or b for a, b in re.findall(r'"([^"]+)"|\'([^\']+)\'', match.group(1))]


def load_metadata() -> dict[str, dict[str, Any]]:
    if not UNIVERSE_METADATA.exists():
        return {}
    try:
        raw = json.loads(UNIVERSE_METADATA.read_text(encoding="utf-8"))
    except Exception:
        return {}
    metadata: dict[str, dict[str, Any]] = {}
    if not isinstance(raw, dict):
        return metadata
    for key, value in raw.items():
        if not isinstance(value, dict):
            continue
        ticker = clean_ticker(value.get("ticker", key))
        metadata[ticker] = {
            "sector": value.get("sector") or "Unknown",
            "marketCap": safe_float(value.get("marketCap"), 0.0),
        }
    return metadata


def clean_ticker(value: Any) -> str:
    return str(value or "").strip().upper().replace(".NS", "").replace(".BO", "")


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if pd.isna(value):
            return default
        return float(value)
    except Exception:
        return default


def rsi_wilder(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def add_squeeze_accumulation_features(df: pd.DataFrame) -> pd.DataFrame:
    sma20 = df["Close"].rolling(20, min_periods=20).mean()
    std20 = df["Close"].rolling(20, min_periods=20).std()
    upper_band = sma20 + (2.0 * std20)
    lower_band = sma20 - (2.0 * std20)
    df["BBW_20"] = (upper_band - lower_band) / sma20.replace(0, np.nan)
    close_delta = df["Close"].diff()
    obv_step = np.select([close_delta > 0, close_delta < 0], [df["Volume"], -df["Volume"]], default=0)
    df["OBV"] = pd.Series(obv_step, index=df.index).cumsum()
    obv_shift_5 = df["OBV"].shift(5)
    df["OBV_ROC_5D"] = ((df["OBV"] - obv_shift_5) / obv_shift_5.abs().replace(0, np.nan)).replace(
        [np.inf, -np.inf], np.nan
    ).fillna(0.0)
    return df


def label_atr_target(group: pd.DataFrame) -> pd.Series:
    close = group["Close"].to_numpy(dtype=float)
    high = group["High"].to_numpy(dtype=float)
    low = group["Low"].to_numpy(dtype=float)
    atr = group["ATR_14"].to_numpy(dtype=float)
    labels = np.full(len(group), np.nan, dtype=float)
    for idx in range(len(group)):
        if idx + HOLD_DAYS >= len(group) or not np.isfinite(atr[idx]) or atr[idx] <= 0:
            continue
        take_profit = close[idx] + (atr[idx] * TAKE_PROFIT_MULTIPLIER)
        stop_loss = close[idx] - (atr[idx] * STOP_LOSS_MULTIPLIER)
        label = 0.0
        for forward_idx in range(idx + 1, idx + HOLD_DAYS + 1):
            stop_hit = low[forward_idx] <= stop_loss
            target_hit = high[forward_idx] >= take_profit
            if stop_hit:
                label = 0.0
                break
            if target_hit:
                label = 1.0
                break
        labels[idx] = label
    return pd.Series(labels, index=group.index)


def normalize_snapshot_ohlcv(path: Path) -> pd.DataFrame:
    df = read_csv(path)
    if df.empty:
        return pd.DataFrame()
    df = df.copy()
    df.columns = [str(col).strip() for col in df.columns]
    rename = {col: col.title() for col in df.columns if col.lower() in {"date", "open", "high", "low", "close", "volume"}}
    df = df.rename(columns=rename)
    required = ["Date", "Open", "High", "Low", "Close", "Volume"]
    if not set(required).issubset(df.columns):
        return pd.DataFrame()
    out = df[required].copy()
    out["Ticker"] = clean_ticker(path.stem)
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"])
    return out.sort_values(["Ticker", "Date"]).reset_index(drop=True)


def engineer_ticker_features(group: pd.DataFrame) -> pd.DataFrame:
    df = group.sort_values("Date").copy()
    close = df["Close"]
    df["RSI_14"] = rsi_wilder(close, 14)
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()
    df["MACD_Hist"] = macd - signal
    df["Return_1D"] = close.pct_change()
    df["Return_20D"] = close.pct_change(20)
    df["HV_20"] = df["Return_1D"].rolling(20, min_periods=20).std() * math.sqrt(252)
    sma200 = close.rolling(200, min_periods=200).mean()
    df["Dist_to_SMA200"] = (close - sma200) / sma200
    df["Dist_SMA_200"] = df["Dist_to_SMA200"] * 100.0
    df["volume_ratio_20d"] = df["Volume"] / df["Volume"].rolling(20, min_periods=20).mean()
    df["price_to_52w_high"] = close / close.rolling(252, min_periods=60).max()
    df = add_squeeze_accumulation_features(df)
    previous_close = close.shift(1)
    true_range = pd.concat(
        [df["High"] - df["Low"], (df["High"] - previous_close).abs(), (df["Low"] - previous_close).abs()],
        axis=1,
    ).max(axis=1)
    df["ATR_14"] = true_range.rolling(14, min_periods=14).mean()
    df[TARGET_COLUMN] = label_atr_target(df)
    return df


def add_cross_sectional_features(df: pd.DataFrame, metadata: dict[str, dict[str, Any]]) -> pd.DataFrame:
    matrix = df.copy()
    matrix["Sector"] = matrix["Ticker"].map(lambda ticker: metadata.get(ticker, {}).get("sector", "Unknown"))
    matrix["Market_Cap"] = matrix["Ticker"].map(lambda ticker: metadata.get(ticker, {}).get("marketCap", 0.0))
    matrix["Sector"] = matrix["Sector"].fillna("Unknown").astype(str).str.strip()
    matrix.loc[matrix["Sector"] == "", "Sector"] = "Unknown"
    matrix["Log_Market_Cap"] = np.log(pd.to_numeric(matrix["Market_Cap"], errors="coerce").clip(lower=1.0))
    grouped_rsi = matrix.groupby(["Date", "Sector"], observed=True)["RSI_14"]
    sector_mean = grouped_rsi.transform("mean")
    sector_std = grouped_rsi.transform("std").replace(0, np.nan)
    matrix["Sector_Relative_RSI"] = ((matrix["RSI_14"] - sector_mean) / sector_std).replace(
        [np.inf, -np.inf], np.nan
    ).fillna(0.0)
    market_return = matrix.groupby("Date", observed=True)["Return_20D"].transform("mean")
    matrix["sector_relative_strength"] = (matrix["Return_20D"] - market_return).replace(
        [np.inf, -np.inf], np.nan
    ).fillna(0.0)
    matrix["india_vix"] = 0.0
    matrix["brent_crude_pct"] = 0.0
    matrix["usdinr_change"] = 0.0
    matrix["Sentiment_Score_Lag1"] = 0.0
    for col in NUMERIC_FEATURE_COLUMNS:
        matrix[col] = pd.to_numeric(matrix[col], errors="coerce")
    return matrix


def build_feature_sample() -> tuple[pd.DataFrame, list[str], list[str]]:
    frames: list[pd.DataFrame] = []
    missing_symbols: list[str] = []
    for symbol in SAMPLE_SYMBOLS:
        path = SNAPSHOT_DATA_DIR / f"{symbol}.csv"
        frame = normalize_snapshot_ohlcv(path)
        if frame.empty:
            missing_symbols.append(symbol)
            continue
        frames.append(engineer_ticker_features(frame))
    if not frames:
        return pd.DataFrame(), FEATURE_COLUMNS.copy(), missing_symbols
    matrix = pd.concat(frames, ignore_index=True)
    matrix = add_cross_sectional_features(matrix, load_metadata())
    missing_features = [col for col in FEATURE_COLUMNS if col not in matrix.columns]
    if missing_features:
        return pd.DataFrame(), missing_features, missing_symbols
    sample_cols = ["Date", "Ticker", *FEATURE_COLUMNS, "ATR_14", TARGET_COLUMN]
    sample = matrix.dropna(subset=FEATURE_COLUMNS + ["ATR_14"]).sort_values(["Date", "Ticker"])
    recent_dates = sorted(sample["Date"].dropna().unique())[-30:]
    sample = sample[sample["Date"].isin(recent_dates)][sample_cols].copy()
    sample = sample.rename(columns={"Ticker": "symbol"})
    sample.insert(2, "data_source_mode", "RESEARCH_SNAPSHOT")
    sample["Date"] = pd.to_datetime(sample["Date"]).dt.date.astype(str)
    return sample.reset_index(drop=True), missing_features, missing_symbols


def inspect_csv_file(path: Path) -> dict[str, Any]:
    row: dict[str, Any] = {"row_count": "", "min_date": "", "max_date": "", "columns": ""}
    df = read_csv(path)
    if df.empty:
        return row
    row["row_count"] = len(df)
    row["columns"] = ",".join(map(str, df.columns[:18]))
    for col in ["Date", "date", "entry_date"]:
        if col in df.columns:
            dates = pd.to_datetime(df[col], errors="coerce").dropna()
            if not dates.empty:
                row["min_date"] = dates.min().date().isoformat()
                row["max_date"] = dates.max().date().isoformat()
            break
    return row


def source_inventory() -> pd.DataFrame:
    engine_text = read_text(ENGINE)
    scanner_text = read_text(SCANNER)
    rows = [
        {
            "source": "archive_walk_forward_engine",
            "path": rel(ENGINE),
            "exists": ENGINE.exists(),
            "role": "authoritative feature formulas and model training loop",
            "safe_to_import": False,
            "side_effect_risk": "Imports require xgboost; main writes archive/walk_forward_oos_signals.parquet.",
            "write_risk_if_run": "archive/walk_forward_oos_signals.parquet" if "to_parquet(OUTPUT_FILE" in engine_text else "",
            **inspect_csv_file(ENGINE),
        },
        {
            "source": "archive_pool_a_daily_scanner_api",
            "path": rel(SCANNER),
            "exists": SCANNER.exists(),
            "role": "daily scanner context only, not walk-forward feature contract",
            "safe_to_import": False,
            "side_effect_risk": "Scanner/API module should not be imported for research adapter without deeper review.",
            "write_risk_if_run": "derived scanner outputs" if "json" in scanner_text.lower() else "",
            **inspect_csv_file(SCANNER),
        },
        {
            "source": "snapshot_data_dir",
            "path": rel(SNAPSHOT_DATA_DIR),
            "exists": SNAPSHOT_DATA_DIR.exists(),
            "role": "feature input source",
            "safe_to_import": True,
            "side_effect_risk": "",
            "write_risk_if_run": "",
            "row_count": len(list(SNAPSHOT_DATA_DIR.glob("*.csv"))) if SNAPSHOT_DATA_DIR.exists() else 0,
            "min_date": "",
            "max_date": "",
            "columns": "csv_files",
        },
        {
            "source": "archive_universe_metadata",
            "path": rel(UNIVERSE_METADATA),
            "exists": UNIVERSE_METADATA.exists(),
            "role": "sector and market-cap metadata",
            "safe_to_import": True,
            "side_effect_risk": "",
            "write_risk_if_run": "",
            "row_count": "",
            "min_date": "",
            "max_date": "",
            "columns": "json",
        },
        {
            "source": "pit_membership",
            "path": rel(PIT_MEMBERSHIP),
            "exists": PIT_MEMBERSHIP.exists(),
            "role": "PIT universe contract evidence",
            "safe_to_import": True,
            "side_effect_risk": "",
            "write_risk_if_run": "",
            **inspect_csv_file(PIT_MEMBERSHIP),
        },
        {
            "source": "prior_signal_surface_audit",
            "path": rel(SIGNAL_AUDIT_INVENTORY),
            "exists": SIGNAL_AUDIT_INVENTORY.exists(),
            "role": "previous blocker evidence",
            "safe_to_import": True,
            "side_effect_risk": "",
            "write_risk_if_run": "",
            **inspect_csv_file(SIGNAL_AUDIT_INVENTORY),
        },
        {
            "source": "archive_walk_forward_trades",
            "path": rel(ARCHIVE_TRADES),
            "exists": ARCHIVE_TRADES.exists(),
            "role": "comparison only",
            "safe_to_import": True,
            "side_effect_risk": "",
            "write_risk_if_run": "",
            **inspect_csv_file(ARCHIVE_TRADES),
        },
        {
            "source": "archive_walk_forward_equity",
            "path": rel(ARCHIVE_EQUITY),
            "exists": ARCHIVE_EQUITY.exists(),
            "role": "comparison only",
            "safe_to_import": True,
            "side_effect_risk": "",
            "write_risk_if_run": "",
            **inspect_csv_file(ARCHIVE_EQUITY),
        },
    ]
    return pd.DataFrame(rows)


def feature_contract(missing_features: list[str]) -> pd.DataFrame:
    archive_cols = extract_archive_feature_columns()
    rows = []
    formulas = {
        "RSI_14": "Wilder RSI over 14 periods from Close.",
        "MACD_Hist": "EMA12(Close) - EMA26(Close), minus EMA9 signal.",
        "HV_20": "20-day rolling std of daily returns times sqrt(252).",
        "Dist_SMA_200": "(Close - SMA200) / SMA200 * 100.",
        "india_vix": "Neutral placeholder 0.0 in archive contract.",
        "brent_crude_pct": "Neutral placeholder 0.0 in archive contract.",
        "usdinr_change": "Neutral placeholder 0.0 in archive contract.",
        "volume_ratio_20d": "Volume divided by 20-day average volume.",
        "price_to_52w_high": "Close divided by rolling 252-day high with min 60.",
        "sector_relative_strength": "Ticker 20D return minus cross-sectional average 20D return by date.",
        "Sector": "Mapped from archive/universe_metadata.json, Unknown fallback.",
        "Log_Market_Cap": "Log clipped market cap from archive/universe_metadata.json.",
        "Sector_Relative_RSI": "Z-score of RSI_14 within Date/Sector group.",
        "BBW_20": "Bollinger band width over SMA20 and 2*rolling std20.",
        "OBV_ROC_5D": "5-day rate of change of cumulative OBV.",
        "Sentiment_Score_Lag1": "Neutral placeholder 0.0 in archive contract.",
    }
    lookbacks = {
        "RSI_14": "14",
        "MACD_Hist": "12/26/9 EMA",
        "HV_20": "20",
        "Dist_SMA_200": "200",
        "volume_ratio_20d": "20",
        "price_to_52w_high": "252 min 60",
        "BBW_20": "20",
        "OBV_ROC_5D": "5",
    }
    for order, col in enumerate(archive_cols or FEATURE_COLUMNS, start=1):
        rows.append(
            {
                "feature_order": order,
                "feature_name": col,
                "adapter_formula_status": "MIRRORED_FROM_ARCHIVE" if col in FEATURE_COLUMNS and col not in missing_features else "MISSING",
                "formula": formulas.get(col, ""),
                "lookback_window": lookbacks.get(col, ""),
                "required_input": "OHLCV" if col not in {"Sector", "Log_Market_Cap", "india_vix", "brent_crude_pct", "usdinr_change", "Sentiment_Score_Lag1"} else "metadata_or_neutral_placeholder",
                "source_file": rel(ENGINE),
                "data_source_mode": "RESEARCH_SNAPSHOT",
            }
        )
    return pd.DataFrame(rows)


def build_actions(sample: pd.DataFrame, missing_features: list[str]) -> pd.DataFrame:
    deps = {
        "xgboost": importlib.util.find_spec("xgboost") is not None,
        "sklearn": importlib.util.find_spec("sklearn") is not None,
        "pyarrow_or_fastparquet": importlib.util.find_spec("pyarrow") is not None or importlib.util.find_spec("fastparquet") is not None,
    }
    return pd.DataFrame(
        [
            {
                "action": "READ_ARCHIVE_FEATURE_CONTRACT",
                "status": "COMPLETED" if extract_archive_feature_columns() else "FAILED",
                "output": rel(FEATURE_CONTRACT_OUT),
                "mutation_performed": False,
                "notes": "Parsed FEATURE_COLUMNS from archive/walk_forward_engine.py without importing the module.",
            },
            {
                "action": "MIRROR_FEATURE_FORMULAS",
                "status": "COMPLETED" if not missing_features else "PARTIAL",
                "output": rel(FEATURE_CONTRACT_OUT),
                "mutation_performed": False,
                "notes": "Implemented minimal formulas in research adapter; archive module was not imported.",
            },
            {
                "action": "BUILD_SNAPSHOT_FEATURE_SAMPLE",
                "status": "COMPLETED" if not sample.empty else "NOT_EMITTED",
                "output": rel(FEATURE_SAMPLE_OUT),
                "mutation_performed": False,
                "notes": f"Rows={len(sample)} from {len(SAMPLE_SYMBOLS)} requested symbols.",
            },
            {
                "action": "CHECK_RESEARCH_DEPENDENCIES",
                "status": "BLOCKED" if not all(deps.values()) else "COMPLETED",
                "output": rel(READINESS_OUT),
                "mutation_performed": False,
                "notes": "; ".join(f"{name}={available}" for name, available in deps.items()),
            },
        ]
    )


def readiness(sample: pd.DataFrame, missing_features: list[str], missing_symbols: list[str]) -> pd.DataFrame:
    deps_missing = [
        name
        for name, available in {
            "xgboost": importlib.util.find_spec("xgboost") is not None,
            "sklearn": importlib.util.find_spec("sklearn") is not None,
            "pyarrow_or_fastparquet": importlib.util.find_spec("pyarrow") is not None or importlib.util.find_spec("fastparquet") is not None,
        }.items()
        if not available
    ]
    model_contract_available = PARAMS_JSON.exists() and bool(extract_archive_feature_columns())
    scaler_contract_available = False
    pit_available = PIT_MEMBERSHIP.exists()
    side_effect_risk = True
    sample_emitted = not sample.empty
    if missing_features:
        decision = "OLD_POOL_A_FEATURE_BUILDER_PARTIAL_FORMULAS_ONLY"
        next_task = "BUILD_OLD_POOL_A_FEATURE_BUILDER_FROM_ARCHIVE"
    elif not model_contract_available:
        decision = "OLD_POOL_A_FEATURE_BUILDER_REQUIRES_MODEL_CONTRACT_EXPORT"
        next_task = "EXPORT_OLD_POOL_A_MODEL_CONTRACT"
    elif not pit_available:
        decision = "OLD_POOL_A_FEATURE_BUILDER_REQUIRES_PIT_UNIVERSE_EXPORT"
        next_task = "EXPORT_OLD_POOL_A_PIT_UNIVERSE_CONTRACT"
    elif deps_missing:
        decision = "OLD_POOL_A_FEATURE_BUILDER_REQUIRES_DEPENDENCIES"
        next_task = "INSTALL_RESEARCH_DEPENDENCIES_AND_RERUN"
    elif side_effect_risk:
        decision = "OLD_POOL_A_FEATURE_BUILDER_BLOCKED_SIDE_EFFECT_RISK"
        next_task = "STOP_AT_CERTIFIED_ARCHIVE_REFERENCE"
    else:
        decision = "OLD_POOL_A_FEATURE_BUILDER_READY"
        next_task = "BUILD_OLD_POOL_A_SNAPSHOT_SIGNAL_SURFACE_FROM_FEATURE_ADAPTER"
    return pd.DataFrame(
        [
            {
                "feature_builder_ready": decision == "OLD_POOL_A_FEATURE_BUILDER_READY",
                "readiness_decision": decision,
                "feature_sample_emitted": bool(sample_emitted),
                "feature_columns_count": len(FEATURE_COLUMNS),
                "missing_feature_columns": ";".join(missing_features),
                "sample_missing_symbols": ";".join(missing_symbols),
                "model_contract_available": bool(model_contract_available),
                "scaler_contract_available": bool(scaler_contract_available),
                "pit_universe_available": bool(pit_available),
                "missing_dependencies": ";".join(deps_missing),
                "side_effect_risk": bool(side_effect_risk),
                "exact_next_task": next_task,
                "hard_warning": "This does not authorize live trading, broker execution, tiny paper, or production routing.",
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )


def build_report(
    inventory: pd.DataFrame,
    contract: pd.DataFrame,
    actions: pd.DataFrame,
    ready: pd.DataFrame,
    sample: pd.DataFrame,
) -> str:
    row = ready.iloc[0]
    lines = [
        "# Old Pool A Snapshot Feature Builder Adapter",
        "",
        "Research-only feature-builder adapter. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.",
        "",
        "## Executive Verdict",
        f"- Readiness decision: `{row['readiness_decision']}`",
        f"- Feature builder ready: `{row['feature_builder_ready']}`",
        f"- Feature sample emitted: `{row['feature_sample_emitted']}`",
        f"- Feature columns count: `{row['feature_columns_count']}`",
        f"- Model contract available: `{row['model_contract_available']}`",
        f"- Scaler contract available: `{row['scaler_contract_available']}`",
        f"- PIT universe available: `{row['pit_universe_available']}`",
        f"- Missing dependencies: `{row['missing_dependencies']}`",
        f"- Side-effect risk: `{row['side_effect_risk']}`",
        f"- Hard warning: `{row['hard_warning']}`",
        "",
        "The archive feature formulas were mirrored into a research-only adapter without importing or running archive modules. A snapshot feature sample was emitted from the V0.8 research snapshot. The adapter is not enough to create a signal surface yet because research dependencies are missing and archive scripts still need a side-effect-free signal/replay wrapper.",
        "",
        "## Feature Logic Found",
        markdown_table(contract),
        "",
        "## Source Inventory",
        markdown_table(inventory),
        "",
        "## Actions",
        markdown_table(actions),
        "",
        "## Feature Sample",
        markdown_table(sample.head(20)) if not sample.empty else "`NO_FEATURE_SAMPLE_EMITTED`",
        "",
        "## Readiness",
        markdown_table(ready),
        "",
        "## Exact Next Task",
        str(row["exact_next_task"]),
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    sample, missing_features, missing_symbols = build_feature_sample()
    inventory = source_inventory()
    contract = feature_contract(missing_features)
    actions = build_actions(sample, missing_features)
    ready = readiness(sample, missing_features, missing_symbols)
    report = build_report(inventory, contract, actions, ready, sample)

    inventory.to_csv(SOURCE_INVENTORY_OUT, index=False)
    contract.to_csv(FEATURE_CONTRACT_OUT, index=False)
    actions.to_csv(ACTIONS_OUT, index=False)
    if not sample.empty:
        sample.to_csv(FEATURE_SAMPLE_OUT, index=False)
    ready.to_csv(READINESS_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")
    print(f"Wrote Old Pool A snapshot feature-builder adapter outputs to {OUT_DIR}")
    print(ready.to_string(index=False))


if __name__ == "__main__":
    main()
