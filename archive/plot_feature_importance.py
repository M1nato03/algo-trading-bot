"""
plot_feature_importance.py - Model-brain visualizer for Quant Sniper.

Creates a two-panel feature importance chart for:
  1. Pool A live Random Forest engine
  2. 20-Day Walk-Forward XGBoost engine

Output:
  archive/model_brains.png
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Iterable, List, Tuple


BASE_DIR = Path(__file__).resolve().parents[1]
ARCHIVE_DIR = Path(__file__).resolve().parent

RF_MODEL_CANDIDATES = [
    BASE_DIR / "rf_champion_v2.joblib",  # Active in paper_trader.py
    BASE_DIR / "rf_sniper_model.pkl",    # Training pipeline champion artifact
]
RF_FEATURES_FILE = BASE_DIR / "model_features.json"
RF_INSIGHTS_FILE = BASE_DIR / "model_insights.json"

XGB_MODEL_FILE = ARCHIVE_DIR / "xgboost_meta_classifier.json"
XGB_PARAMS_FILE = ARCHIVE_DIR / "xgboost_best_params.json"

OUTPUT_FILE = ARCHIVE_DIR / "model_brains.png"


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def normalize_importance(items: Iterable[Tuple[str, float]]) -> List[Tuple[str, float]]:
    cleaned = [(name, max(float(value), 0.0)) for name, value in items if name]
    total = sum(value for _, value in cleaned)
    if total <= 0:
        return cleaned
    return [(name, value / total) for name, value in cleaned]


def top_n(items: Iterable[Tuple[str, float]], n: int = 10) -> List[Tuple[str, float]]:
    return sorted(items, key=lambda item: item[1], reverse=True)[:n]


def feature_names_from_model(model, fallback_features: List[str]) -> List[str]:
    names = getattr(model, "feature_names_in_", None)
    if names is not None:
        return [str(name) for name in names]
    return fallback_features


def load_pool_a_random_forest() -> Tuple[List[Tuple[str, float]], str, str]:
    """
    Load the Pool A Random Forest artifact and return normalized importances.

    Falls back to model_insights.json only if local sklearn/joblib loading is
    unavailable. The preferred path still loads the trained binary.
    """
    features = load_json(RF_FEATURES_FILE).get("features", [])

    load_errors = []
    for model_path in RF_MODEL_CANDIDATES:
        if not model_path.exists():
            continue
        try:
            import joblib
            from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor

            model = joblib.load(model_path)
            if not isinstance(model, (RandomForestClassifier, RandomForestRegressor)):
                raise TypeError(f"{model_path.name} is {type(model).__name__}, not RandomForest")

            importances = getattr(model, "feature_importances_", None)
            if importances is None:
                raise AttributeError(f"{model_path.name} has no feature_importances_")

            names = feature_names_from_model(model, features)
            if len(names) != len(importances):
                raise ValueError(
                    f"{model_path.name}: {len(importances)} importances but "
                    f"{len(names)} feature names"
                )

            ranked = normalize_importance(zip(names, importances))
            return top_n(ranked), model_path.name, type(model).__name__
        except Exception as exc:  # pragma: no cover - diagnostic fallback path
            load_errors.append(f"{model_path.name}: {exc}")

    insights = load_json(RF_INSIGHTS_FILE)
    ranked_from_insights = insights.get("features_ranked", [])
    if ranked_from_insights:
        ranked = normalize_importance(
            (item["name"], item.get("importance", item.get("importance_pct", 0.0)))
            for item in ranked_from_insights
        )
        return top_n(ranked), RF_INSIGHTS_FILE.name, "RandomForestClassifier (metadata fallback)"

    raise RuntimeError("Could not load Pool A Random Forest importances: " + " | ".join(load_errors))


def xgb_feature_names_from_json(model_json: dict) -> List[str]:
    return (
        model_json
        .get("learner", {})
        .get("feature_names", [])
    )


def xgb_importance_from_raw_json(model_path: Path) -> List[Tuple[str, float]]:
    """
    Dependency-free XGBoost gain extraction.

    XGBoost's JSON stores each tree's split feature index and loss_changes.
    Summing loss_changes over internal split nodes approximates gain-based
    feature importance and keeps this script usable even when xgboost is not
    installed in the review environment.
    """
    model_json = load_json(model_path)
    feature_names = xgb_feature_names_from_json(model_json)
    if not feature_names:
        feature_names = load_json(XGB_PARAMS_FILE).get("feature_columns", [])
    if not feature_names:
        raise RuntimeError("Could not resolve XGBoost feature names")

    trees = (
        model_json
        .get("learner", {})
        .get("gradient_booster", {})
        .get("model", {})
        .get("trees", [])
    )
    if not trees:
        raise RuntimeError("Could not find XGBoost trees in model JSON")

    gains: Dict[str, float] = {name: 0.0 for name in feature_names}
    for tree in trees:
        split_indices = tree.get("split_indices", [])
        loss_changes = tree.get("loss_changes", [])
        left_children = tree.get("left_children", [])
        right_children = tree.get("right_children", [])

        for idx, feature_index in enumerate(split_indices):
            is_internal_node = (
                idx < len(left_children)
                and idx < len(right_children)
                and (left_children[idx] != -1 or right_children[idx] != -1)
            )
            if not is_internal_node:
                continue
            if feature_index < 0 or feature_index >= len(feature_names):
                continue
            gain = loss_changes[idx] if idx < len(loss_changes) else 0.0
            gains[feature_names[feature_index]] += max(float(gain), 0.0)

    return normalize_importance(gains.items())


def load_xgboost_20day() -> Tuple[List[Tuple[str, float]], str, str]:
    if not XGB_MODEL_FILE.exists():
        raise FileNotFoundError(f"Missing XGBoost model: {XGB_MODEL_FILE}")

    try:
        from xgboost import XGBClassifier

        model = XGBClassifier(enable_categorical=True)
        model.load_model(XGB_MODEL_FILE)
        if not isinstance(model, XGBClassifier):
            raise TypeError(f"{XGB_MODEL_FILE.name} did not load as XGBClassifier")

        booster = model.get_booster()
        feature_names = booster.feature_names or load_json(XGB_PARAMS_FILE).get("feature_columns", [])
        score = booster.get_score(importance_type="gain")

        mapped = []
        for key, value in score.items():
            if key.startswith("f") and key[1:].isdigit() and feature_names:
                index = int(key[1:])
                name = feature_names[index] if index < len(feature_names) else key
            else:
                name = key
            mapped.append((name, float(value)))

        ranked = normalize_importance(mapped)
        return top_n(ranked), XGB_MODEL_FILE.name, type(model).__name__
    except Exception:
        ranked = xgb_importance_from_raw_json(XGB_MODEL_FILE)
        return top_n(ranked), XGB_MODEL_FILE.name, "XGBClassifier (raw JSON gain fallback)"


def prettify_feature(name: str) -> str:
    replacements = {
        "Dist_SMA_200": "Distance from SMA 200",
        "HV_20": "20D Historical Vol",
        "MACD_Hist": "MACD Histogram",
        "RSI_14": "RSI 14",
        "india_vix": "India VIX",
        "usdinr": "USD/INR",
        "usdinr_change": "USD/INR Change",
        "brent_crude_pct": "Brent Crude %",
        "brent_crude_pct_chg": "Brent Crude % Chg",
        "volume_ratio_20d": "20D Volume Ratio",
        "price_to_52w_high": "Price / 52W High",
        "sector_relative_strength": "Sector Rel Strength",
        "Sector_Relative_RSI": "Sector Relative RSI",
        "Log_Market_Cap": "Log Market Cap",
        "Sentiment_Score_Lag1": "T-1 Sentiment Score",
        "BBW_20": "Bollinger Band Width",
        "OBV_ROC_5D": "OBV ROC 5D",
        "Sector": "Sector Category",
    }
    return replacements.get(name, name.replace("sector_", "Sector: ").replace("_", " "))


def plot_panel(ax, data: List[Tuple[str, float]], title: str, color: str) -> None:
    labels = [prettify_feature(name) for name, _ in data][::-1]
    values = [value * 100.0 for _, value in data][::-1]

    bars = ax.barh(labels, values, color=color, edgecolor="#1f2937", linewidth=0.6)
    ax.set_title(title, fontsize=13, fontweight="bold", color="#111827", pad=14)
    ax.set_xlabel("Normalized Importance (%)", fontsize=10, color="#374151")
    ax.grid(axis="x", linestyle="-", alpha=0.22)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", labelsize=9)
    ax.tick_params(axis="x", labelsize=9)

    max_value = max(values) if values else 0.0
    ax.set_xlim(0, max_value * 1.22 if max_value > 0 else 1)
    for bar, value in zip(bars, values):
        ax.text(
            bar.get_width() + max_value * 0.015,
            bar.get_y() + bar.get_height() / 2,
            f"{value:.1f}%",
            va="center",
            fontsize=8.5,
            color="#374151",
        )

    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.spines["left"].set_color("#d1d5db")
    ax.spines["bottom"].set_color("#d1d5db")


def main() -> None:
    import matplotlib.pyplot as plt

    pool_a_top, pool_a_file, pool_a_type = load_pool_a_random_forest()
    xgb_top, xgb_file, xgb_type = load_xgboost_20day()

    print("Architecture verification")
    print(f"Pool A model:      {pool_a_file} -> {pool_a_type}")
    print(f"20-Day model:      {xgb_file} -> {xgb_type}")
    print(f"Output chart:      {OUTPUT_FILE}")

    try:
        plt.style.use("seaborn-v0_8-whitegrid")
    except Exception:
        pass

    fig, axes = plt.subplots(1, 2, figsize=(17, 8), dpi=160)
    fig.patch.set_facecolor("#f8fafc")
    for ax in axes:
        ax.set_facecolor("#ffffff")

    plot_panel(
        axes[0],
        pool_a_top,
        "Pool A (Random Forest) Top 10 Drivers",
        "#3b6f97",
    )
    plot_panel(
        axes[1],
        xgb_top,
        "20-Day Walk-Forward (XGBoost) Top 10 Drivers",
        "#475569",
    )

    fig.suptitle(
        "Quant Sniper Model Brains: Feature Importance",
        fontsize=17,
        fontweight="bold",
        color="#0f172a",
        y=0.98,
    )
    fig.text(
        0.5,
        0.025,
        "Importance is normalized within each model; values compare drivers inside a model, not across models.",
        ha="center",
        fontsize=9,
        color="#64748b",
    )
    fig.tight_layout(rect=[0.02, 0.06, 0.98, 0.94], w_pad=4.5)
    fig.savefig(OUTPUT_FILE, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.show(block=False)


if __name__ == "__main__":
    main()
