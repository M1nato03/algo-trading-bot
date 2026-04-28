#!/usr/bin/env python3
"""
IPO Model Trainer — 3-Class Listing Gain Predictor
===================================================
Trains a classifier to predict IPO listing-day performance:
  Class 2 (STRONG)   : listing_gain_pct > 15%
  Class 1 (MODERATE)  : 0% < listing_gain_pct <= 15%
  Class 0 (WEAK/SKIP) : listing_gain_pct <= 0%

Data source : ipo_historical.json (scraped by ipo_scraper.py)
Output       : ipo_model.pkl, ipo_model_metrics.json, ipo_model_performance.json
"""

import sys, os, json, warnings
from datetime import datetime, date

import numpy as np
import pandas as pd
import joblib

from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import (
    classification_report, confusion_matrix,
    accuracy_score, f1_score
)
from sklearn.preprocessing import StandardScaler

# ── Suppress noisy warnings ──────────────────────────────────────────────────
warnings.filterwarnings("ignore", category=FutureWarning)
sys.stdout.reconfigure(encoding='utf-8')

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR          = os.path.dirname(os.path.abspath(__file__))
IPO_DATA_PATH     = os.path.join(BASE_DIR, "ipo_historical.json")
MODEL_PATH        = os.path.join(BASE_DIR, "ipo_model.pkl")
METRICS_PATH      = os.path.join(BASE_DIR, "ipo_model_metrics.json")
PERFORMANCE_PATH  = os.path.join(BASE_DIR, "ipo_model_performance.json")
SIGNALS_PATH      = os.path.join(BASE_DIR, "ipo_signals.json")

# ── Class labels ─────────────────────────────────────────────────────────────
CLASS_LABELS = {0: "WEAK", 1: "MODERATE", 2: "STRONG"}

# ── Full feature list (some may be missing from current data) ────────────────
ALL_FEATURES = [
    "gmp_pct",                   # Grey-market premium %
    "total_subscription",        # Overall subscription multiple (x)
    "qib_subscription",          # QIB category subscription
    "hni_subscription",          # HNI / NII category subscription
    "rii_subscription",          # Retail category subscription
    "issue_size_cr",             # Total issue size in ₹ crore
    "fresh_issue_pct",           # % of issue that is fresh (vs OFS)
    "promoter_holding_post_ipo", # Promoter stake after listing
    "company_age_years",         # Incorporation-to-IPO age
    "sector_3m_return",          # 3-month return of the relevant sector index
    "market_regime",             # 1 = Bull, 0 = Neutral, -1 = Bear
    "nifty_1m_return",           # NIFTY 50 return in last 1 month
]


# ══════════════════════════════════════════════════════════════════════════════
#  1. DATA LOADING & FEATURE ENGINEERING
# ══════════════════════════════════════════════════════════════════════════════

def load_and_prepare_data() -> pd.DataFrame:
    """Load ipo_historical.json → DataFrame, parse dates, assign target class."""
    with open(IPO_DATA_PATH, "r", encoding="utf-8") as f:
        records = json.load(f)

    df = pd.DataFrame(records)
    print(f"📦 Loaded {len(df)} IPO records from {IPO_DATA_PATH}")

    # ── Parse listing date for chronological sorting ─────────────────────────
    df["listing_dt"] = pd.to_datetime(df["listing_date"], format="%d-%b-%Y", errors="coerce")
    df.sort_values("listing_dt", inplace=True)
    df.reset_index(drop=True, inplace=True)

    # ── Drop rows without a listing gain (partial scrapes) ───────────────────
    before = len(df)
    df.dropna(subset=["listing_gain_pct"], inplace=True)
    dropped = before - len(df)
    if dropped:
        print(f"  ⚠️ Dropped {dropped} records with missing listing_gain_pct")

    # ── Assign 3-class target ────────────────────────────────────────────────
    def classify_gain(g):
        if g > 15:
            return 2   # STRONG
        elif g > 0:
            return 1   # MODERATE
        else:
            return 0   # WEAK / SKIP

    df["target"] = df["listing_gain_pct"].apply(classify_gain)

    return df


def select_features(df: pd.DataFrame) -> tuple:
    """
    From ALL_FEATURES, keep only those with ≥ 50% non-null coverage.
    Returns (feature_names_used, X, y).
    """
    available = []
    for feat in ALL_FEATURES:
        if feat in df.columns:
            coverage = df[feat].notna().mean()
            if coverage >= 0.50:
                available.append(feat)
                print(f"  ✅ {feat:35s}  coverage={coverage:.0%}")
            else:
                print(f"  ⏭️  {feat:35s}  coverage={coverage:.0%}  (skipped)")
        else:
            print(f"  ❌ {feat:35s}  NOT in dataset")

    if not available:
        print("❌ FATAL: No usable features found. Cannot train.")
        sys.exit(1)

    X = df[available].copy()
    y = df["target"].copy()

    # ── Fill remaining NaNs with column median (safe for tree models) ────────
    for col in available:
        if X[col].isna().any():
            median_val = X[col].median()
            X[col].fillna(median_val, inplace=True)
            print(f"  🔧 Filled {col} NaNs with median={median_val:.2f}")

    return available, X, y


# ══════════════════════════════════════════════════════════════════════════════
#  2. MODEL TRAINING & CROSS-VALIDATION
# ══════════════════════════════════════════════════════════════════════════════

def train_model(X: pd.DataFrame, y: pd.Series, feature_names: list) -> dict:
    """
    Train the model using TimeSeriesSplit cross-validation.
    Returns a dict with model, scaler, CV metrics, and test metrics.
    """
    n_samples = len(X)
    print(f"\n{'='*60}")
    print(f"  MODEL TRAINING  (n={n_samples}, features={len(feature_names)})")
    print(f"{'='*60}")

    # ── Choose model based on sample size ────────────────────────────────────
    if n_samples >= 150:
        model_type = "RandomForest"
        model = RandomForestClassifier(
            n_estimators=200,
            max_depth=8,
            min_samples_leaf=3,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1
        )
        use_scaler = False
        print(f"  🌳 Using RandomForestClassifier (n_samples={n_samples} >= 150)")
    else:
        model_type = "LogisticRegression"
        model = LogisticRegression(
            class_weight="balanced",
            max_iter=1000,
            random_state=42
        )
        use_scaler = True
        print(f"  📈 Using LogisticRegression (n_samples={n_samples} < 150)")

    # ── Optional: Scale features for LogisticRegression ──────────────────────
    scaler = None
    X_processed = X.values.copy()
    if use_scaler:
        scaler = StandardScaler()
        X_processed = scaler.fit_transform(X_processed)

    # ── TimeSeriesSplit cross-validation ─────────────────────────────────────
    tscv = TimeSeriesSplit(n_splits=5)
    cv_accuracies = []
    cv_f1_scores  = []

    print(f"\n  📊 TimeSeriesSplit Cross-Validation (5 folds)")
    print(f"  {'─'*50}")

    for fold_idx, (train_idx, val_idx) in enumerate(tscv.split(X_processed), 1):
        X_train_fold = X_processed[train_idx]
        X_val_fold   = X_processed[val_idx]
        y_train_fold = y.iloc[train_idx]
        y_val_fold   = y.iloc[val_idx]

        model.fit(X_train_fold, y_train_fold)
        y_pred_fold = model.predict(X_val_fold)

        fold_acc = accuracy_score(y_val_fold, y_pred_fold)
        fold_f1  = f1_score(y_val_fold, y_pred_fold, average="weighted", zero_division=0)

        cv_accuracies.append(fold_acc)
        cv_f1_scores.append(fold_f1)

        # Per-class accuracy for this fold
        per_class = {}
        for cls_id, cls_name in CLASS_LABELS.items():
            mask = y_val_fold == cls_id
            if mask.sum() > 0:
                cls_acc = accuracy_score(y_val_fold[mask], y_pred_fold[mask])
                per_class[cls_name] = f"{cls_acc:.2%}"
            else:
                per_class[cls_name] = "N/A"

        print(f"    Fold {fold_idx}: Acc={fold_acc:.2%}  F1={fold_f1:.2%}  |  "
              f"WEAK={per_class['WEAK']}  MOD={per_class['MODERATE']}  STRONG={per_class['STRONG']}")

    cv_acc_mean = np.mean(cv_accuracies)
    cv_acc_std  = np.std(cv_accuracies)
    cv_f1_mean  = np.mean(cv_f1_scores)
    print(f"\n  CV Summary: Accuracy={cv_acc_mean:.2%} ± {cv_acc_std:.2%}  |  F1={cv_f1_mean:.2%}")

    # ── Final hold-out test: last 20% (time-based) ───────────────────────────
    split_idx    = int(n_samples * 0.80)
    X_train_full = X_processed[:split_idx]
    X_test       = X_processed[split_idx:]
    y_train_full = y.iloc[:split_idx]
    y_test       = y.iloc[split_idx:]

    # Retrain on 80% for final evaluation
    model.fit(X_train_full, y_train_full)
    y_pred_test = model.predict(X_test)

    test_acc = accuracy_score(y_test, y_pred_test)
    test_f1  = f1_score(y_test, y_pred_test, average="weighted", zero_division=0)

    print(f"\n{'='*60}")
    print(f"  FINAL HOLD-OUT TEST  (last {len(y_test)} samples)")
    print(f"{'='*60}")
    print(f"  Overall Accuracy : {test_acc:.2%}")
    print(f"  Weighted F1      : {test_f1:.2%}")

    # ── Confusion Matrix ─────────────────────────────────────────────────────
    cm = confusion_matrix(y_test, y_pred_test, labels=[0, 1, 2])
    print(f"\n  Confusion Matrix:")
    print(f"  {'':>12s}  {'Pred WEAK':>10s}  {'Pred MOD':>10s}  {'Pred STRONG':>12s}")
    for i, row_label in enumerate(["Act WEAK", "Act MOD", "Act STRONG"]):
        print(f"  {row_label:>12s}  {cm[i][0]:>10d}  {cm[i][1]:>10d}  {cm[i][2]:>12d}")

    # ── Classification Report ────────────────────────────────────────────────
    target_names = ["WEAK (<=0%)", "MODERATE (0-15%)", "STRONG (>15%)"]
    report = classification_report(y_test, y_pred_test, target_names=target_names, zero_division=0)
    print(f"\n  Classification Report:\n{report}")

    # ── Feature Importance (RF only) ─────────────────────────────────────────
    feature_importance = {}
    if model_type == "RandomForest":
        importances = model.feature_importances_
        sorted_idx  = np.argsort(importances)[::-1]
        print(f"  💡 Feature Importances:")
        for idx in sorted_idx:
            feat_name = feature_names[idx]
            feat_imp  = importances[idx]
            feature_importance[feat_name] = round(float(feat_imp), 4)
            print(f"    {feat_name:35s} : {feat_imp:.4f}")
    else:
        # For LogisticRegression, show coefficient magnitudes
        print(f"  💡 Feature Coefficients (absolute magnitude):")
        for cls_idx in range(model.coef_.shape[0]):
            cls_name = CLASS_LABELS.get(cls_idx, f"Class {cls_idx}")
            coeffs = np.abs(model.coef_[cls_idx])
            sorted_idx = np.argsort(coeffs)[::-1]
            print(f"    {cls_name}:")
            for idx in sorted_idx:
                feat_name = feature_names[idx]
                coef_val  = coeffs[idx]
                feature_importance[feat_name] = round(float(coef_val), 4)
                print(f"      {feat_name:33s} : {coef_val:.4f}")

    # ── Now retrain on ALL data for production model ─────────────────────────
    print(f"\n  🔄 Retraining on full dataset ({n_samples} samples) for production model...")
    model.fit(X_processed, y)

    return {
        "model": model,
        "scaler": scaler,
        "model_type": model_type,
        "feature_names": feature_names,
        "n_samples": n_samples,
        "cv_acc_mean": round(cv_acc_mean, 4),
        "cv_acc_std": round(cv_acc_std, 4),
        "cv_f1_mean": round(cv_f1_mean, 4),
        "test_accuracy": round(test_acc, 4),
        "test_f1": round(test_f1, 4),
        "feature_importance": feature_importance,
    }


# ══════════════════════════════════════════════════════════════════════════════
#  3. SAVE MODEL & METRICS
# ══════════════════════════════════════════════════════════════════════════════

def save_model_and_metrics(result: dict, class_dist: dict):
    """Persist model.pkl and metrics.json."""

    # ── Save model (+ scaler + feature names) ────────────────────────────────
    payload = {
        "model": result["model"],
        "scaler": result["scaler"],
        "feature_names": result["feature_names"],
        "model_type": result["model_type"],
    }
    joblib.dump(payload, MODEL_PATH)
    print(f"\n  💾 Model saved to {MODEL_PATH}")

    # ── Save metrics JSON ────────────────────────────────────────────────────
    metrics = {
        "model_type": result["model_type"],
        "n_samples": result["n_samples"],
        "n_features": len(result["feature_names"]),
        "features_used": result["feature_names"],
        "cv_accuracy_mean": result["cv_acc_mean"],
        "cv_accuracy_std": result["cv_acc_std"],
        "cv_f1_mean": result["cv_f1_mean"],
        "test_accuracy": result["test_accuracy"],
        "test_f1": result["test_f1"],
        "class_distribution": class_dist,
        "feature_importance": result["feature_importance"],
        "trained_date": date.today().isoformat(),
    }
    with open(METRICS_PATH, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2, ensure_ascii=False)
    print(f"  💾 Metrics saved to {METRICS_PATH}")


# ══════════════════════════════════════════════════════════════════════════════
#  4. ACCURACY TRACKING (Live Signal Verification)
# ══════════════════════════════════════════════════════════════════════════════

def track_signal_accuracy():
    """
    Scan ipo_signals.json for past predictions whose listing_date < today.
    Fetch actual listing price via yfinance, compare to predicted class,
    and update the signal record + save ipo_model_performance.json.
    """
    print(f"\n{'='*60}")
    print(f"  ACCURACY TRACKING (Live Signals)")
    print(f"{'='*60}")

    # ── Load existing signals ────────────────────────────────────────────────
    if not os.path.exists(SIGNALS_PATH):
        print("  ℹ️  No ipo_signals.json found yet. Creating empty performance file.")
        _save_empty_performance()
        return

    with open(SIGNALS_PATH, "r", encoding="utf-8") as f:
        signals = json.load(f)

    if not signals:
        print("  ℹ️  ipo_signals.json is empty. No signals to track.")
        _save_empty_performance()
        return

    today = date.today()
    trackable = []
    updated   = False

    for sig in signals:
        # Skip signals already verified
        if sig.get("prediction_correct") is not None:
            trackable.append(sig)
            continue

        # Check if listing date has passed
        listing_str = sig.get("listing_date")
        if not listing_str:
            continue

        try:
            listing_dt = datetime.strptime(listing_str, "%d-%b-%Y").date()
        except ValueError:
            try:
                listing_dt = datetime.strptime(listing_str, "%Y-%m-%d").date()
            except ValueError:
                continue

        if listing_dt >= today:
            continue  # Future IPO, can't verify yet

        # ── Fetch actual listing price via yfinance ──────────────────────────
        symbol = sig.get("symbol", "")
        issue_price = sig.get("issue_price")
        predicted_class = sig.get("predicted_class")

        if not symbol or not issue_price or predicted_class is None:
            continue

        try:
            import yfinance as yf
            # Try .NS first, then .BO
            actual_gain = None
            for suffix in [".NS", ".BO"]:
                ticker_str = f"{symbol}{suffix}"
                start = listing_dt
                end   = listing_dt + pd.Timedelta(days=5)
                hist  = yf.download(ticker_str, start=start.isoformat(),
                                    end=end.isoformat(), progress=False)
                if hist is not None and len(hist) > 0:
                    first_close = hist["Close"].iloc[0]
                    # Handle multi-level columns from yfinance v0.2+
                    if hasattr(first_close, '__iter__'):
                        first_close = float(list(first_close)[0])
                    else:
                        first_close = float(first_close)
                    actual_gain = ((first_close - issue_price) / issue_price) * 100
                    break

            if actual_gain is not None:
                # Determine actual class
                if actual_gain > 15:
                    actual_class = 2
                elif actual_gain > 0:
                    actual_class = 1
                else:
                    actual_class = 0

                sig["actual_listing_gain_pct"] = round(actual_gain, 2)
                sig["actual_class"] = actual_class
                sig["prediction_correct"] = (predicted_class == actual_class)
                updated = True
                status = "✅" if sig["prediction_correct"] else "❌"
                print(f"    {status} {sig.get('company_name', symbol)}: "
                      f"Predicted={CLASS_LABELS.get(predicted_class, '?')}, "
                      f"Actual={CLASS_LABELS.get(actual_class, '?')} "
                      f"(gain={actual_gain:+.1f}%)")

        except Exception as e:
            print(f"    ⚠️ Could not fetch {symbol}: {e}")

        trackable.append(sig)

    # ── Save updated signals ─────────────────────────────────────────────────
    if updated:
        with open(SIGNALS_PATH, "w", encoding="utf-8") as f:
            json.dump(signals, f, indent=2, ensure_ascii=False)
        print(f"  💾 Updated {SIGNALS_PATH}")

    # ── Calculate and save performance metrics ───────────────────────────────
    verified = [s for s in signals if s.get("prediction_correct") is not None]

    if not verified:
        print("  ℹ️  No verified signals yet.")
        _save_empty_performance()
        return

    total = len(verified)
    correct = sum(1 for s in verified if s["prediction_correct"])

    # Per-class accuracy
    def class_accuracy(cls_id):
        cls_signals = [s for s in verified if s.get("predicted_class") == cls_id]
        if not cls_signals:
            return None
        return round(sum(1 for s in cls_signals if s["prediction_correct"]) / len(cls_signals), 4)

    # Average actual gain for signals where we recommended allotment (class >= 1)
    allotted = [s for s in verified if s.get("predicted_class", 0) >= 1
                and s.get("actual_listing_gain_pct") is not None]
    avg_actual_gain = round(np.mean([s["actual_listing_gain_pct"] for s in allotted]), 2) if allotted else None

    # Expected value: predicted gain * probability
    all_actual_gains = [s.get("actual_listing_gain_pct", 0) for s in verified
                        if s.get("actual_listing_gain_pct") is not None]
    avg_ev = round(np.mean(all_actual_gains), 2) if all_actual_gains else None

    performance = {
        "total_signals": total,
        "overall_accuracy": round(correct / total, 4) if total else None,
        "strong_accuracy": class_accuracy(2),
        "moderate_accuracy": class_accuracy(1),
        "skip_accuracy": class_accuracy(0),
        "avg_expected_value": avg_ev,
        "avg_actual_gain_allotted": avg_actual_gain,
        "last_updated": date.today().isoformat(),
    }

    with open(PERFORMANCE_PATH, "w", encoding="utf-8") as f:
        json.dump(performance, f, indent=2, ensure_ascii=False)
    print(f"  💾 Performance saved to {PERFORMANCE_PATH}")
    print(f"    Overall accuracy: {performance['overall_accuracy']:.2%}" if performance['overall_accuracy'] else "")


def _save_empty_performance():
    """Save a blank performance file when no signals exist yet."""
    performance = {
        "total_signals": 0,
        "overall_accuracy": None,
        "strong_accuracy": None,
        "moderate_accuracy": None,
        "skip_accuracy": None,
        "avg_expected_value": None,
        "avg_actual_gain_allotted": None,
        "last_updated": date.today().isoformat(),
    }
    with open(PERFORMANCE_PATH, "w", encoding="utf-8") as f:
        json.dump(performance, f, indent=2, ensure_ascii=False)
    print(f"  💾 Empty performance file saved to {PERFORMANCE_PATH}")


# ══════════════════════════════════════════════════════════════════════════════
#  5. MAIN ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

def main():
    print("=" * 60)
    print("  🎯 IPO MODEL TRAINER — 3-Class Listing Gain Predictor")
    print("=" * 60)

    # ── Step 1: Load data ────────────────────────────────────────────────────
    df = load_and_prepare_data()

    # ── Step 2: Show class distribution ──────────────────────────────────────
    class_dist = {}
    for cls_id, cls_name in CLASS_LABELS.items():
        count = (df["target"] == cls_id).sum()
        class_dist[cls_name] = int(count)
        print(f"  Class {cls_id} ({cls_name:8s}): {count:4d} samples")

    # ── Step 3: Select features ──────────────────────────────────────────────
    print(f"\n  🔍 Feature Selection (minimum 50% coverage required):")
    feature_names, X, y = select_features(df)
    print(f"\n  → Using {len(feature_names)} features: {feature_names}")

    # ── Step 4: Train model ──────────────────────────────────────────────────
    result = train_model(X, y, feature_names)

    # ── Step 5: Save model & metrics ─────────────────────────────────────────
    save_model_and_metrics(result, class_dist)

    # ── Step 6: Track live signal accuracy ───────────────────────────────────
    track_signal_accuracy()

    # ── Final summary ────────────────────────────────────────────────────────
    print(f"\n{'='*60}")
    print(f"  ✅ IPO Model trained on {result['n_samples']} samples")
    print(f"     Features used    : {len(feature_names)}")
    print(f"     CV Accuracy      : {result['cv_acc_mean']:.2%} ± {result['cv_acc_std']:.2%}")
    print(f"     Test Accuracy    : {result['test_accuracy']:.2%}")
    print(f"     Test F1 (wt)     : {result['test_f1']:.2%}")
    print(f"     Model saved to   : {MODEL_PATH}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
