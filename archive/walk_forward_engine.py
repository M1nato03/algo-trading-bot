"""
walk_forward_engine.py - Quant Sniper v8 multi-year walk-forward engine.

Builds Pool A-style features from archive/nifty50_master_history.parquet,
labels each row by whether a 3x ATR take-profit is hit before a 2x ATR stop
inside the next 20 trading rows, and trains fresh XGBoost models through a
3-year train / 1-year test rolling walk-forward loop.
"""

from __future__ import annotations

import json
import math
import sys
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

try:
    from xgboost import XGBClassifier
except ModuleNotFoundError as exc:
    raise SystemExit(
        "Missing required package: xgboost. Install with:\n"
        "  pip install xgboost"
    ) from exc


warnings.filterwarnings("ignore")

ARCHIVE_DIR = Path(__file__).resolve().parent
MASTER_FILE = ARCHIVE_DIR / "nifty50_master_history.parquet"
METADATA_FILE = ARCHIVE_DIR / "universe_metadata.json"
OUTPUT_FILE = ARCHIVE_DIR / "walk_forward_oos_signals.parquet"

TRAIN_YEARS = 3
TEST_YEARS = 1
HOLD_DAYS = 20
TAKE_PROFIT_MULTIPLIER = 3.0
STOP_LOSS_MULTIPLIER = 2.0
RANDOM_STATE = 42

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
CATEGORICAL_FEATURES = ["Sector"]
NUMERIC_FEATURE_COLUMNS = [
    column for column in FEATURE_COLUMNS if column not in CATEGORICAL_FEATURES
]
TARGET_COLUMN = "Is_Prof_20D"

XGB_PARAMS = {
    "objective": "binary:logistic",
    "eval_metric": "auc",
    "n_estimators": 200,
    "max_depth": 4,
    "learning_rate": 0.05,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "min_child_weight": 5,
    "gamma": 0.1,
    "reg_alpha": 0.05,
    "reg_lambda": 2.0,
    "tree_method": "hist",
    "enable_categorical": True,
    "random_state": RANDOM_STATE,
    "n_jobs": -1,
}


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def clean_ticker(value: object) -> str:
    return str(value).strip().upper().replace(".NS", "")


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if pd.isna(value):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def load_metadata() -> dict[str, dict[str, Any]]:
    if not METADATA_FILE.exists():
        return {}

    with METADATA_FILE.open("r", encoding="utf-8") as file:
        raw = json.load(file)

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


def load_master_history() -> pd.DataFrame:
    if not MASTER_FILE.exists():
        raise FileNotFoundError(
            f"Missing master dataset: {MASTER_FILE}. "
            "Run archive/build_master_dataset.py first."
        )

    df = pd.read_parquet(MASTER_FILE)
    required = ["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise ValueError(f"Master dataset is missing required columns: {missing}")

    df = df[required].copy()
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.tz_localize(None)
    df["Ticker"] = df["Ticker"].map(clean_ticker)
    for column in ["Open", "High", "Low", "Close", "Volume"]:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.dropna(subset=["Date", "Ticker", "Open", "High", "Low", "Close"])
    df = df.sort_values(["Ticker", "Date"]).reset_index(drop=True)
    if df.empty:
        raise ValueError("Master dataset has no valid OHLCV rows after cleaning.")
    return df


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
    obv_step = np.select(
        [close_delta > 0, close_delta < 0],
        [df["Volume"], -df["Volume"]],
        default=0,
    )
    df["OBV"] = pd.Series(obv_step, index=df.index).cumsum()
    obv_shift_5 = df["OBV"].shift(5)
    df["OBV_ROC_5D"] = (
        (df["OBV"] - obv_shift_5) / obv_shift_5.abs().replace(0, np.nan)
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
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

            # Conservative tie-breaker: if both levels print on the same daily
            # candle, we cannot prove TP happened first, so classify as failed.
            if stop_hit:
                label = 0.0
                break
            if target_hit:
                label = 1.0
                break

        labels[idx] = label

    return pd.Series(labels, index=group.index)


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
        [
            df["High"] - df["Low"],
            (df["High"] - previous_close).abs(),
            (df["Low"] - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    df["ATR_14"] = true_range.rolling(14, min_periods=14).mean()
    df[TARGET_COLUMN] = label_atr_target(df)
    return df


def add_cross_sectional_features(df: pd.DataFrame, metadata: dict[str, dict[str, Any]]) -> pd.DataFrame:
    matrix = df.copy()
    matrix["Sector"] = matrix["Ticker"].map(
        lambda ticker: metadata.get(ticker, {}).get("sector", "Unknown")
    )
    matrix["Market_Cap"] = matrix["Ticker"].map(
        lambda ticker: metadata.get(ticker, {}).get("marketCap", 0.0)
    )
    matrix["Sector"] = matrix["Sector"].fillna("Unknown").astype(str).str.strip()
    matrix.loc[matrix["Sector"] == "", "Sector"] = "Unknown"
    matrix["Log_Market_Cap"] = np.log(
        pd.to_numeric(matrix["Market_Cap"], errors="coerce").clip(lower=1.0)
    )

    grouped_rsi = matrix.groupby(["Date", "Sector"], observed=True)["RSI_14"]
    sector_mean = grouped_rsi.transform("mean")
    sector_std = grouped_rsi.transform("std").replace(0, np.nan)
    matrix["Sector_Relative_RSI"] = (
        ((matrix["RSI_14"] - sector_mean) / sector_std)
        .replace([np.inf, -np.inf], np.nan)
        .fillna(0.0)
    )

    market_return = matrix.groupby("Date", observed=True)["Return_20D"].transform("mean")
    matrix["sector_relative_strength"] = (
        matrix["Return_20D"] - market_return
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)

    # This master OHLCV parquet has no macro or news payload. Keep the columns
    # in the model contract but neutral so walk-forward predictions remain local.
    matrix["india_vix"] = 0.0
    matrix["brent_crude_pct"] = 0.0
    matrix["usdinr_change"] = 0.0
    matrix["Sentiment_Score_Lag1"] = 0.0

    for column in NUMERIC_FEATURE_COLUMNS:
        matrix[column] = pd.to_numeric(matrix[column], errors="coerce")

    sector_categories = sorted(matrix["Sector"].dropna().astype(str).unique().tolist())
    if "Unknown" not in sector_categories:
        sector_categories.append("Unknown")
    matrix["Sector"] = pd.Categorical(matrix["Sector"], categories=sector_categories)
    return matrix


def build_feature_matrix() -> pd.DataFrame:
    raw = load_master_history()
    metadata = load_metadata()

    print(f"Loaded master rows : {len(raw):,}")
    print(f"Loaded tickers     : {raw['Ticker'].nunique():,}")
    print(
        "Raw date range     : "
        f"{raw['Date'].min().date()} to {raw['Date'].max().date()}"
    )
    print("Engineering ticker features...")

    frames: list[pd.DataFrame] = []
    for index, (ticker, group) in enumerate(raw.groupby("Ticker", sort=True), start=1):
        try:
            frames.append(engineer_ticker_features(group))
        except Exception as exc:
            print(f"WARN: Skipped {ticker}: {exc}")
        if index % 10 == 0:
            print(f"  Engineered {index}/{raw['Ticker'].nunique()} tickers")

    if not frames:
        raise RuntimeError("No ticker features were generated.")

    matrix = pd.concat(frames, ignore_index=True)
    matrix = add_cross_sectional_features(matrix, metadata)
    matrix = matrix.sort_values(["Date", "Ticker"]).reset_index(drop=True)

    rows_before = len(matrix)
    matrix = matrix.dropna(subset=[*FEATURE_COLUMNS, "ATR_14", TARGET_COLUMN]).copy()
    matrix[TARGET_COLUMN] = matrix[TARGET_COLUMN].astype(int)

    print(f"Rows before feature/target drop: {rows_before:,}")
    print(f"Rows after feature/target drop : {len(matrix):,}")
    print(
        f"Target positive rate           : {matrix[TARGET_COLUMN].mean() * 100:.2f}%"
    )
    return matrix


def build_model() -> XGBClassifier:
    return XGBClassifier(**XGB_PARAMS)


def walk_forward_predict(matrix: pd.DataFrame) -> pd.DataFrame:
    min_year = int(matrix["Date"].dt.year.min())
    max_year = int(matrix["Date"].dt.year.max())
    prediction_frames: list[pd.DataFrame] = []
    fold = 1

    print("\nStarting walk-forward loop...")
    for train_start_year in range(min_year, max_year - TRAIN_YEARS + 1):
        train_end_year = train_start_year + TRAIN_YEARS - 1
        test_start_year = train_end_year + 1
        test_end_year = test_start_year + TEST_YEARS - 1
        if test_start_year > max_year:
            break

        train_start = pd.Timestamp(f"{train_start_year}-01-01")
        train_end = pd.Timestamp(f"{train_end_year}-12-31")
        test_start = pd.Timestamp(f"{test_start_year}-01-01")
        test_end = min(pd.Timestamp(f"{test_end_year}-12-31"), matrix["Date"].max())

        train = matrix[(matrix["Date"] >= train_start) & (matrix["Date"] <= train_end)].copy()
        test = matrix[(matrix["Date"] >= test_start) & (matrix["Date"] <= test_end)].copy()

        train = train.dropna(subset=[*FEATURE_COLUMNS, TARGET_COLUMN]).copy()
        test = test.dropna(subset=FEATURE_COLUMNS).copy()
        if train.empty or test.empty:
            print(
                f"Fold {fold}: SKIP train {train_start_year}-{train_end_year}, "
                f"test {test_start_year}: empty train/test."
            )
            fold += 1
            continue
        if train[TARGET_COLUMN].nunique() < 2:
            print(
                f"Fold {fold}: SKIP train {train_start_year}-{train_end_year}, "
                "target has one class."
            )
            fold += 1
            continue

        print("-" * 80)
        print(
            f"Fold {fold}: Train {train_start_year}-{train_end_year} "
            f"({len(train):,} rows) -> Test {test_start_year} "
            f"({len(test):,} rows)"
        )
        print(
            f"  Train target positive rate: {train[TARGET_COLUMN].mean() * 100:.2f}%"
        )

        model = build_model()
        model.fit(train[FEATURE_COLUMNS], train[TARGET_COLUMN])

        probabilities = model.predict_proba(test[FEATURE_COLUMNS])[:, 1]
        fold_predictions = test[["Date", "Ticker", "Close", "ATR_14"]].copy()
        fold_predictions["Probability"] = probabilities
        fold_predictions["Fold"] = fold
        fold_predictions["Train_Start_Year"] = train_start_year
        fold_predictions["Train_End_Year"] = train_end_year
        fold_predictions["Test_Year"] = test_start_year
        prediction_frames.append(fold_predictions)

        print(
            f"  Saved fold predictions: {len(fold_predictions):,} rows | "
            f"Mean probability: {fold_predictions['Probability'].mean():.4f}"
        )
        fold += 1

    if not prediction_frames:
        raise RuntimeError("No walk-forward folds produced predictions.")

    signals = pd.concat(prediction_frames, ignore_index=True)
    return signals.sort_values(["Date", "Ticker"]).reset_index(drop=True)


def main() -> None:
    configure_stdout()
    print("=" * 80)
    print(" Quant Sniper v8 - Multi-Year Walk-Forward Engine")
    print("=" * 80)

    matrix = build_feature_matrix()
    signals = walk_forward_predict(matrix)
    signals.to_parquet(OUTPUT_FILE, index=False)

    print("-" * 80)
    print(f"OOS signal rows : {len(signals):,}")
    print(f"OOS date range  : {signals['Date'].min().date()} to {signals['Date'].max().date()}")
    print(f"Saved           : {OUTPUT_FILE}")
    print("=" * 80)


if __name__ == "__main__":
    main()
