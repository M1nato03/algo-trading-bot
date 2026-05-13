"""
xgboost_tuner.py - Quant Sniper v8 Time-Series Hyperparameter Tuner

Tunes the 5-day XGBoost meta-classifier using only the first 80% chronological
training slice. The final 20% out-of-sample window is never touched.

The cross-validation folds are date-blocked TimeSeriesSplit folds, so rows from
the same trading date cannot be split between train and validation.
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

try:
    from sklearn.model_selection import RandomizedSearchCV, TimeSeriesSplit
    from xgboost import XGBClassifier
except ModuleNotFoundError as exc:
    missing_package = exc.name
    raise SystemExit(
        f"Missing required package: {missing_package}. "
        "Install dependencies with: pip install scikit-learn xgboost"
    ) from exc

warnings.filterwarnings("ignore")

ARCHIVE_DIR = Path(__file__).resolve().parent
INPUT_FILE = ARCHIVE_DIR / "xgboost_training_matrix.csv"
OUTPUT_FILE = ARCHIVE_DIR / "xgboost_best_params.json"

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
    col for col in FEATURE_COLUMNS if col not in CATEGORICAL_FEATURES
]

TARGET_COLUMN = "Is_Prof_20D"
N_SPLITS = 5
N_ITER = 20
RANDOM_STATE = 42

PARAM_DISTRIBUTIONS = {
    "n_estimators": [100, 200, 300, 400],
    "max_depth": [3, 4, 5, 6, 7],
    "learning_rate": [0.01, 0.05, 0.1, 0.15],
    "subsample": [0.7, 0.8, 0.9, 1.0],
    "colsample_bytree": [0.7, 0.8, 0.9, 1.0],
}


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def load_matrix() -> pd.DataFrame:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Missing {INPUT_FILE}. Run archive/xgboost_fusion_matrix.py first."
        )

    df = pd.read_csv(INPUT_FILE)
    required_columns = ["Date", "Ticker", *FEATURE_COLUMNS, TARGET_COLUMN]
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(
            f"Training matrix is missing required columns: {missing}. "
            "Regenerate it with archive/xgboost_fusion_matrix.py."
        )

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Ticker"] = df["Ticker"].astype(str).str.upper().str.strip()
    df["Sector"] = df["Sector"].fillna("Unknown").astype(str).str.strip()
    df.loc[df["Sector"] == "", "Sector"] = "Unknown"
    df["Sector"] = df["Sector"].astype("category")

    for col in [*NUMERIC_FEATURE_COLUMNS, TARGET_COLUMN]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["Date", "Ticker"])
    df = df.sort_values(["Date", "Ticker"]).reset_index(drop=True)
    if df.empty:
        raise ValueError("Training matrix has no valid dated rows.")

    return df


def chronological_train_slice(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Match realistic_backtester.py: split by unique dates, then clean features.
    """
    unique_dates = np.array(sorted(df["Date"].dropna().unique()))
    if len(unique_dates) < 10:
        raise ValueError("Not enough unique dates for a meaningful 80/20 split.")

    split_idx = int(len(unique_dates) * 0.80)
    split_idx = min(max(split_idx, 1), len(unique_dates) - 1)

    train_dates = set(unique_dates[:split_idx])
    oos_dates = set(unique_dates[split_idx:])

    train_df = df[df["Date"].isin(train_dates)].copy()
    oos_df = df[df["Date"].isin(oos_dates)].copy()
    if train_df.empty or oos_df.empty:
        raise ValueError("Chronological split produced an empty train or OOS set.")

    return train_df, oos_df


def prepare_training_data(train_df: pd.DataFrame) -> pd.DataFrame:
    before = len(train_df)
    clean = train_df.dropna(subset=[*FEATURE_COLUMNS, TARGET_COLUMN]).copy()
    clean[TARGET_COLUMN] = clean[TARGET_COLUMN].astype(int)
    clean = clean.sort_values(["Date", "Ticker"]).reset_index(drop=True)

    if clean.empty:
        raise ValueError("No rows remain after dropping NaNs from train data.")
    if clean[TARGET_COLUMN].nunique() < 2:
        raise ValueError(f"{TARGET_COLUMN} must contain both classes.")

    dropped = before - len(clean)
    print(f"Train rows before NaN drop : {before:,}")
    print(f"Train rows after NaN drop  : {len(clean):,}")
    print(f"Dropped train rows         : {dropped:,}")
    return clean


def build_date_blocked_cv(clean: pd.DataFrame) -> list[tuple[np.ndarray, np.ndarray]]:
    unique_dates = np.array(sorted(clean["Date"].dropna().unique()))
    if len(unique_dates) <= N_SPLITS:
        raise ValueError(
            f"Need more than {N_SPLITS} unique dates for TimeSeriesSplit."
        )

    time_split = TimeSeriesSplit(n_splits=N_SPLITS)
    splits: list[tuple[np.ndarray, np.ndarray]] = []

    for fold, (train_date_idx, val_date_idx) in enumerate(
        time_split.split(unique_dates),
        start=1,
    ):
        train_dates = set(unique_dates[train_date_idx])
        val_dates = set(unique_dates[val_date_idx])

        train_mask = clean["Date"].isin(train_dates).to_numpy()
        val_mask = clean["Date"].isin(val_dates).to_numpy()
        train_idx = np.flatnonzero(train_mask)
        val_idx = np.flatnonzero(val_mask)

        train_end = clean.iloc[train_idx]["Date"].max()
        val_start = clean.iloc[val_idx]["Date"].min()
        if train_end >= val_start:
            raise ValueError(
                f"Fold {fold} is not strictly chronological: "
                f"train_end={train_end}, val_start={val_start}"
            )

        if clean.iloc[train_idx][TARGET_COLUMN].nunique() < 2:
            raise ValueError(f"Fold {fold} train split has only one class.")
        if clean.iloc[val_idx][TARGET_COLUMN].nunique() < 2:
            raise ValueError(f"Fold {fold} validation split has only one class.")

        print(
            f"Fold {fold}: train {len(train_idx):>7,} rows "
            f"({clean.iloc[train_idx]['Date'].min().date()} to {train_end.date()}), "
            f"valid {len(val_idx):>7,} rows "
            f"({val_start.date()} to {clean.iloc[val_idx]['Date'].max().date()})"
        )
        splits.append((train_idx, val_idx))

    return splits


def build_search(cv_splits: list[tuple[np.ndarray, np.ndarray]]) -> RandomizedSearchCV:
    estimator = XGBClassifier(
        objective="binary:logistic",
        eval_metric="auc",
        tree_method="hist",
        enable_categorical=True,
        random_state=RANDOM_STATE,
        n_jobs=1,
    )

    return RandomizedSearchCV(
        estimator=estimator,
        param_distributions=PARAM_DISTRIBUTIONS,
        n_iter=N_ITER,
        scoring="roc_auc",
        cv=cv_splits,
        random_state=RANDOM_STATE,
        n_jobs=-1,
        verbose=2,
        refit=True,
        error_score="raise",
    )


def to_builtin(value: Any) -> Any:
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: to_builtin(val) for key, val in value.items()}
    if isinstance(value, list):
        return [to_builtin(item) for item in value]
    return value


def save_results(search: RandomizedSearchCV, clean: pd.DataFrame, oos_df: pd.DataFrame) -> None:
    payload = {
        "best_params": to_builtin(search.best_params_),
        "best_score_roc_auc": float(search.best_score_),
        "target_column": TARGET_COLUMN,
        "feature_columns": FEATURE_COLUMNS,
        "n_iter": N_ITER,
        "n_splits": N_SPLITS,
        "train_rows": int(len(clean)),
        "train_start": clean["Date"].min().date().isoformat(),
        "train_end": clean["Date"].max().date().isoformat(),
        "oos_rows_reserved": int(len(oos_df)),
        "oos_start": oos_df["Date"].min().date().isoformat(),
        "oos_end": oos_df["Date"].max().date().isoformat(),
    }

    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def main() -> None:
    configure_stdout()
    print("=" * 76)
    print(" Quant Sniper v8 - XGBoost Time-Series Randomized Tuner")
    print("=" * 76)

    df = load_matrix()
    train_df, oos_df = chronological_train_slice(df)
    clean = prepare_training_data(train_df)
    cv_splits = build_date_blocked_cv(clean)

    print("-" * 76)
    print(f"Features                 : {len(FEATURE_COLUMNS)}")
    print(f"Target                   : {TARGET_COLUMN}")
    print(
        "Reserved OOS Window      : "
        f"{oos_df['Date'].min().date()} to {oos_df['Date'].max().date()} "
        f"({len(oos_df):,} rows, not used)"
    )
    print(f"RandomizedSearchCV n_iter: {N_ITER}")
    print("-" * 76)

    x = clean[FEATURE_COLUMNS]
    y = clean[TARGET_COLUMN]
    search = build_search(cv_splits)
    search.fit(x, y)

    save_results(search, clean, oos_df)

    print("\n" + "=" * 76)
    print(" Tuning Complete")
    print("=" * 76)
    print(f"Best ROC-AUC : {search.best_score_:.6f}")
    print("Best Params  :")
    for key, value in sorted(search.best_params_.items()):
        print(f"  {key:<18}: {value}")
    print(f"Saved JSON   : {OUTPUT_FILE}")
    print("=" * 76)


if __name__ == "__main__":
    main()
