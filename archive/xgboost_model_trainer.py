"""
xgboost_model_trainer.py - Quant Sniper v8 Alpha Horizon Scanner

Scans multiple forward-return horizons to identify where the feature
XGBoost meta-classifier has actual out-of-sample signal.

Hard contract:
    - Use the current model feature contract:
      market features + Phase 7 squeeze/accumulation features +
      T-1 lagged FinBERT sentiment.
    - Evaluate each target with 5-fold TimeSeriesSplit over unique trading dates.
    - For each horizon, report mean OOS ROC-AUC, sentiment feature weight, and
      the #1 XGBoost feature after fitting on the full horizon-specific dataset.
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import TimeSeriesSplit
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
SCAN_OUTPUT_FILE = ARCHIVE_DIR / "xgboost_horizon_scan.csv"
BEST_PARAMS_FILE = ARCHIVE_DIR / "xgboost_best_params.json"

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

TARGET_COLUMNS = [
    "Is_Prof_20D",
]

N_SPLITS = 5
RANDOM_STATE = 42

XGB_FALLBACK_PARAMS = {
    "n_estimators": 100,
    "max_depth": 4,
    "learning_rate": 0.05,
    "subsample": 0.8,
    "colsample_bytree": 0.5,
}

XGB_FIXED_PARAMS = {
    "objective": "binary:logistic",
    "eval_metric": "auc",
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


def load_best_params() -> dict[str, float | int]:
    try:
        with BEST_PARAMS_FILE.open("r", encoding="utf-8") as f:
            payload = json.load(f)

        best_params = payload.get("best_params", payload)
        if not isinstance(best_params, dict):
            raise ValueError("best_params is not a dictionary.")

        tuned_target = payload.get("target_column") if isinstance(payload, dict) else None
        if tuned_target and tuned_target not in TARGET_COLUMNS:
            raise ValueError(
                f"best params were tuned for {tuned_target}, not {TARGET_COLUMNS}."
            )

        params = XGB_FALLBACK_PARAMS.copy()
        for key in XGB_FALLBACK_PARAMS:
            if key in best_params:
                params[key] = best_params[key]

        print(f"Loaded tuned XGBoost params: {BEST_PARAMS_FILE}")
        return params
    except FileNotFoundError:
        print(f"WARN: {BEST_PARAMS_FILE.name} not found; using baseline XGBoost params.")
        return XGB_FALLBACK_PARAMS.copy()
    except Exception as exc:
        print(
            f"WARN: Could not load {BEST_PARAMS_FILE.name}: {exc}. "
            "Using baseline XGBoost params."
        )
        return XGB_FALLBACK_PARAMS.copy()


def build_model(best_params: dict[str, float | int]) -> XGBClassifier:
    return XGBClassifier(**best_params, **XGB_FIXED_PARAMS)


def load_matrix() -> pd.DataFrame:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Missing {INPUT_FILE}. Run archive/xgboost_fusion_matrix.py first."
        )

    df = pd.read_csv(INPUT_FILE)
    required_columns = ["Date", "Ticker", *FEATURE_COLUMNS, *TARGET_COLUMNS]
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(
            f"Training matrix is missing required columns: {missing}. "
            "Regenerate it with archive/xgboost_fusion_matrix.py."
        )

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Sector"] = df["Sector"].fillna("Unknown").astype(str).str.strip()
    df.loc[df["Sector"] == "", "Sector"] = "Unknown"
    df["Sector"] = df["Sector"].astype("category")

    for col in [*NUMERIC_FEATURE_COLUMNS, *TARGET_COLUMNS]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["Date"]).sort_values(["Date", "Ticker"]).reset_index(drop=True)
    if df.empty:
        raise ValueError("Training matrix has no valid dated rows.")

    print(f"Loaded matrix: {INPUT_FILE}")
    print(f"Rows:          {len(df):,}")
    print(f"Tickers:       {df['Ticker'].nunique():,}")
    print(f"Date range:    {df['Date'].min().date()} to {df['Date'].max().date()}")
    print(f"Features:      {len(FEATURE_COLUMNS)}")
    return df


def prepare_horizon_data(df: pd.DataFrame, target_col: str) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    before = len(df)
    clean = df.dropna(subset=[target_col, *FEATURE_COLUMNS]).copy()
    clean[target_col] = clean[target_col].astype(int)

    if clean.empty:
        raise ValueError(f"{target_col}: no rows remain after dropping NaNs.")
    if clean[target_col].nunique() < 2:
        raise ValueError(f"{target_col}: only one target class remains after cleaning.")

    dropped = before - len(clean)
    print(
        f"  {target_col}: rows={len(clean):,}, dropped={dropped:,}, "
        f"positive={clean[target_col].mean() * 100.0:.2f}%"
    )

    return clean[FEATURE_COLUMNS].copy(), clean[target_col].copy(), clean["Date"].copy()


def time_series_auc(
    X: pd.DataFrame,
    y: pd.Series,
    dates: pd.Series,
    best_params: dict[str, float | int],
) -> float:
    unique_dates = pd.Series(pd.to_datetime(dates).sort_values().unique())
    if len(unique_dates) <= N_SPLITS:
        raise ValueError(f"Need more than {N_SPLITS} unique dates for TimeSeriesSplit.")

    splitter = TimeSeriesSplit(n_splits=N_SPLITS)
    auc_scores = []

    for train_date_idx, test_date_idx in splitter.split(unique_dates):
        train_dates = set(unique_dates.iloc[train_date_idx])
        test_dates = set(unique_dates.iloc[test_date_idx])

        train_mask = dates.isin(train_dates).to_numpy()
        test_mask = dates.isin(test_dates).to_numpy()
        X_train, X_test = X.loc[train_mask], X.loc[test_mask]
        y_train, y_test = y.loc[train_mask], y.loc[test_mask]

        if y_train.nunique() < 2 or y_test.nunique() < 2:
            continue

        model = build_model(best_params)
        model.fit(X_train, y_train)
        probabilities = model.predict_proba(X_test)[:, 1]
        auc_scores.append(roc_auc_score(y_test, probabilities))

    if not auc_scores:
        raise ValueError("All TimeSeriesSplit folds were skipped due to single-class folds.")

    return float(np.mean(auc_scores))


def full_fit_feature_importance(
    X: pd.DataFrame,
    y: pd.Series,
    best_params: dict[str, float | int],
) -> tuple[float, str]:
    model = build_model(best_params)
    model.fit(X, y)

    importance = pd.Series(model.feature_importances_, index=FEATURE_COLUMNS)
    sentiment_weight_pct = float(importance["Sentiment_Score_Lag1"] * 100.0)
    top_feature = str(importance.sort_values(ascending=False).index[0])
    return sentiment_weight_pct, top_feature


def horizon_label(target_col: str) -> str:
    return target_col.replace("Is_Prof_", "")


def print_summary_table(summary: pd.DataFrame) -> None:
    print("\nAlpha Horizon Scanner Summary")
    print("+----------+--------------+--------------------+----------------------------+")
    print("| Horizon  | Mean ROC-AUC | Sentiment Weight % | Top Feature                |")
    print("+----------+--------------+--------------------+----------------------------+")
    for row in summary.itertuples(index=False):
        print(
            f"| {row.Horizon:<8} | {row.Mean_ROC_AUC:>12.4f} | "
            f"{row.Sentiment_Weight_Pct:>18.2f} | {row.Top_Feature:<26} |"
        )
    print("+----------+--------------+--------------------+----------------------------+")


def run_horizon_scan(df: pd.DataFrame, best_params: dict[str, float | int]) -> pd.DataFrame:
    rows = []
    print("\nScanning target horizons")
    print("-" * 78)

    for target_col in TARGET_COLUMNS:
        try:
            X, y, dates = prepare_horizon_data(df, target_col)
            mean_auc = time_series_auc(X, y, dates, best_params)
            sentiment_weight_pct, top_feature = full_fit_feature_importance(
                X,
                y,
                best_params,
            )
            rows.append(
                {
                    "Horizon": horizon_label(target_col),
                    "Target": target_col,
                    "Rows": len(X),
                    "Mean_ROC_AUC": mean_auc,
                    "Sentiment_Weight_Pct": sentiment_weight_pct,
                    "Top_Feature": top_feature,
                }
            )
        except Exception as exc:
            print(f"  WARN: {target_col} skipped: {exc}")
            rows.append(
                {
                    "Horizon": horizon_label(target_col),
                    "Target": target_col,
                    "Rows": 0,
                    "Mean_ROC_AUC": np.nan,
                    "Sentiment_Weight_Pct": np.nan,
                    "Top_Feature": f"SKIPPED: {exc}",
                }
            )

    summary = pd.DataFrame(rows)
    summary.to_csv(SCAN_OUTPUT_FILE, index=False)
    return summary


def main() -> None:
    configure_stdout()
    print("=" * 78)
    print(" Quant Sniper v8 - Alpha Horizon Scanner")
    print("=" * 78)

    best_params = load_best_params()
    df = load_matrix()
    summary = run_horizon_scan(df, best_params)
    print_summary_table(summary)
    print(f"\nSaved scan summary: {SCAN_OUTPUT_FILE}")


if __name__ == "__main__":
    main()
