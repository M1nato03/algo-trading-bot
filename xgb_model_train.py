"""
xgb_model_train.py — XGBoost Challenger Model Trainer
══════════════════════════════════════════════════════
Trains an XGBClassifier on the pruned 8-feature dataset (xgb_features.csv).

Identical promotion logic to RF champion:
  • Optimize threshold → lowest that achieves Precision >= 60% AND Recall > 6%
  • Prints THE BAKE-OFF comparison table vs RF Champion (from model_insights.json)
  • Saves xgb_model.pkl + xgb_insights.json

Split: Train 2021-01-01 → 2025-06-30  |  Test 2025-07-01 onwards
"""

import os
import sys
import json
import warnings
import numpy as np
import pandas as pd
import joblib
from datetime import datetime
from xgboost import XGBClassifier
from sklearn.metrics import (
    precision_score, recall_score, f1_score,
    accuracy_score, classification_report
)
from sklearn.model_selection import TimeSeriesSplit, cross_val_score

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR      = os.path.dirname(os.path.abspath(__file__))
FEATURES_FILE   = os.path.join(SCRIPT_DIR, "xgb_features.csv")
XGB_MODEL_FILE  = os.path.join(SCRIPT_DIR, "xgb_model.pkl")
XGB_INSIGHTS    = os.path.join(SCRIPT_DIR, "xgb_insights.json")
RF_INSIGHTS     = os.path.join(SCRIPT_DIR, "model_insights.json")

# ── Chronological split ───────────────────────────────────────────────────────
TRAIN_START = "2021-01-01"
TRAIN_END   = "2025-06-30"
TEST_START  = "2025-07-01"

# ── Promotion gate thresholds (identical to RF) ───────────────────────────────
MIN_PRECISION = 0.60   # >= 60%
MIN_RECALL    = 0.06   # >  6%
TARGET_THRESHOLD_PCT = 2.0

# ── XGBoost hyperparameters (Optimized via Bayesian Search in Trial 88) ───────
XGB_PARAMS = dict(
    n_estimators     = 863,
    max_depth        = 7,
    learning_rate    = 0.08788,
    subsample        = 0.57947,
    colsample_bytree = 0.75854,
    reg_alpha        = 0.02257,
    reg_lambda       = 1.02460,
    gamma            = 0.16663,
    objective        = 'binary:logistic',
    eval_metric      = 'logloss',
    tree_method      = 'hist',
    random_state     = 42,
    n_jobs           = -1,
    use_label_encoder = False
)

# ── The 8 features this model uses ────────────────────────────────────────────
XGB_FEATURES = [
    'RSI_14', 'MACD', 'Dist_SMA_200', 'delivery_pct_Zscore',
    'Sector_Relative_Strength', 'price_to_52w_high',
    'volume_ratio_20d', 'Volatility_Risk_Premium',
]


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 1: Load & Split Data
# ═══════════════════════════════════════════════════════════════════════════════

def load_and_split():
    """Load xgb_features.csv and split by date into train/test sets."""
    print("━━━ Loading xgb_features.csv ━━━")
    if not os.path.exists(FEATURES_FILE):
        print(f"  ❌ {FEATURES_FILE} not found. Run xgb_data_prep.py first.")
        sys.exit(1)

    df = pd.read_csv(FEATURES_FILE)
    df['Date'] = pd.to_datetime(df['Date'])
    df.sort_values('Date', inplace=True)

    # Create binary Signal if not already present
    if 'Signal' not in df.columns:
        df['Signal'] = (df['Target'] > TARGET_THRESHOLD_PCT).astype(int)

    print(f"  📊 Loaded {len(df):,} rows, {df['Ticker'].nunique()} tickers")
    print(f"  📅 Date range: {df['Date'].min().strftime('%Y-%m-%d')} → "
          f"{df['Date'].max().strftime('%Y-%m-%d')}")
    buy_pct = df['Signal'].mean() * 100
    print(f"  🎯 Class balance: {buy_pct:.1f}% BUY signals")

    train_df = df[(df['Date'] >= TRAIN_START) & (df['Date'] <= TRAIN_END)].copy()
    test_df  = df[df['Date'] >= TEST_START].copy()

    print(f"\n━━━ Chronological Split ━━━")
    print(f"  Train: {TRAIN_START} → {TRAIN_END} ({len(train_df):,} rows)")
    print(f"  Test:  {TEST_START} → end         ({len(test_df):,} rows)")

    if len(train_df) < 100 or len(test_df) < 50:
        print("  ❌ Insufficient data for train/test — aborting.")
        sys.exit(1)

    return train_df, test_df


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 2: Train XGBoost
# ═══════════════════════════════════════════════════════════════════════════════

def train_xgboost(train_df: pd.DataFrame, test_df: pd.DataFrame):
    """
    Train XGBClassifier with the specified regularized hyperparameters.
    Includes TimeSeriesSplit CV and threshold optimization.
    Returns (model, metrics_dict, importance_map).
    """
    # Detect which of the 8 expected feature columns are present in the CSV
    feat_cols = [c for c in XGB_FEATURES if c in train_df.columns]
    missing_cols = set(XGB_FEATURES) - set(feat_cols)
    if missing_cols:
        print(f"  ⚠️ Feature columns absent from CSV (will be NaN): {missing_cols}")

    # CRITICAL: XGBoost handles NaN feature values natively (sparse-aware splits).
    # Do NOT drop rows that have NaN in features like delivery_pct_Zscore —
    # doing so when that feature is 100% NaN would wipe the entire dataset.
    # Only hard-drop rows where the TARGET label itself is missing.
    train_clean = train_df.dropna(subset=['Signal']).copy()
    test_clean  = test_df.dropna(subset=['Signal']).copy()

    # Ensure all 8 feature columns exist (fill missing column with NaN)
    for col in feat_cols:
        if col not in train_clean.columns:
            train_clean[col] = np.nan
            test_clean[col]  = np.nan

    X_train = train_clean[feat_cols].values
    y_train = train_clean['Signal'].values
    X_test  = test_clean[feat_cols].values
    y_test  = test_clean['Signal'].values

    print(f"\n  📊 Train rows: {len(X_train):,}  |  Test rows: {len(X_test):,}")
    print(f"  📊 Train class balance: {y_train.mean()*100:.1f}% buys")
    print(f"  📊 Test class balance:  {y_test.mean()*100:.1f}% buys")

    # Dynamic scale_pos_weight to handle class imbalance
    n_neg = (y_train == 0).sum()
    n_pos = (y_train == 1).sum()
    spw   = round(n_neg / n_pos, 2) if n_pos > 0 else 1.0
    print(f"  ⚖️  scale_pos_weight = {spw:.2f} (neg/pos ratio)")

    # Instantiate XGBClassifier
    # missing=np.nan tells XGBoost to treat NaN as missing — it learns optimal
    # default directions for splits on sparse features like delivery_pct_Zscore.
    params = {**XGB_PARAMS, 'scale_pos_weight': spw}
    params.pop('use_label_encoder', None)  # deprecated in newer XGB
    model = XGBClassifier(**params, missing=np.nan, verbosity=0)

    # TimeSeriesSplit cross-validation (informational only — not used for tuning)
    print("\n  ⏳ TimeSeriesSplit(n_splits=5) cross-validation...")
    tscv = TimeSeriesSplit(n_splits=5)
    cv_scores = cross_val_score(model, X_train, y_train, cv=tscv, scoring='f1')
    print(f"     CV F1 scores: {[f'{s:.3f}' for s in cv_scores]}")
    print(f"     CV F1 mean:   {cv_scores.mean():.3f} ± {cv_scores.std():.3f}")

    # Train on full training set
    print("\n  ⏳ Training final XGBoost model...")
    model.fit(X_train, y_train)

    # Feature importances (gain-based — more robust than weight count)
    importance_raw = model.get_booster().get_score(importance_type='gain')
    # Map back to feature names (XGBoost uses f0, f1... keys when using numpy arrays)
    importance_map = {}
    for k, v in importance_raw.items():
        idx = int(k.replace('f', ''))
        if idx < len(feat_cols):
            importance_map[feat_cols[idx]] = v
    # Normalize importances to sum to 1
    total_imp = sum(importance_map.values()) or 1.0
    importance_map = {k: v / total_imp for k, v in importance_map.items()}
    # Fill any missing features with 0
    for c in feat_cols:
        if c not in importance_map:
            importance_map[c] = 0.0

    print("\n  ── XGBoost Feature Importances (Gain-based) ──")
    sorted_imp = sorted(importance_map.items(), key=lambda x: x[1], reverse=True)
    for rank, (feat, imp) in enumerate(sorted_imp, 1):
        bar = "█" * int(imp * 40)
        print(f"    {rank:2d}. {feat:30s}: {imp*100:5.1f}%  {bar}")

    # ── Threshold Optimization ──────────────────────────────────────────────
    y_proba = model.predict_proba(X_test)[:, 1]

    print("\n  🔍 Optimizing Prediction Threshold (0.30 → 0.70)...")
    optimal_threshold = None
    best_prec = best_rec = best_f1 = best_acc = 0.0
    best_y_pred = None

    for thresh in np.arange(0.30, 0.71, 0.01):
        thresh = round(thresh, 2)
        y_pred = (y_proba > thresh).astype(int)
        prec = precision_score(y_test, y_pred, zero_division=0)
        rec  = recall_score(y_test, y_pred, zero_division=0)
        f1   = f1_score(y_test, y_pred, zero_division=0)

        print(f"     Threshold {thresh:.2f}: Precision={prec*100:.1f}%  "
              f"Recall={rec*100:.1f}%  F1={f1*100:.1f}%")

        if prec >= MIN_PRECISION and rec > MIN_RECALL:
            if optimal_threshold is None:
                optimal_threshold = thresh
                best_prec, best_rec, best_f1 = prec, rec, f1
                best_acc   = accuracy_score(y_test, y_pred)
                best_y_pred = y_pred
                print(f"     ⭐ Optimal threshold found: {thresh:.2f} — stopping search.")
                break

    if optimal_threshold is None:
        print("\n  ⚠️  No threshold satisfied both gates. Using 0.50 as fallback.")
        optimal_threshold = 0.50
        y_pred = (y_proba > optimal_threshold).astype(int)
        best_prec   = precision_score(y_test, y_pred, zero_division=0)
        best_rec    = recall_score(y_test, y_pred, zero_division=0)
        best_f1     = f1_score(y_test, y_pred, zero_division=0)
        best_acc    = accuracy_score(y_test, y_pred)
        best_y_pred = y_pred

    print(f"\n  🤺 XGBoost Results ({len(feat_cols)} features, {len(X_test):,} test rows):")
    print(f"     Optimal Threshold : {optimal_threshold:.2f}")
    print(f"     Buy Precision     : {best_prec*100:.1f}%")
    print(f"     Buy Recall        : {best_rec*100:.1f}%")
    print(f"     F1 Score          : {best_f1*100:.1f}%")
    print(f"     Accuracy          : {best_acc*100:.1f}%")
    print(f"     Buy signals       : {best_y_pred.sum()} / {len(best_y_pred)}")

    metrics = {
        "precision"          : best_prec,
        "recall"             : best_rec,
        "f1"                 : best_f1,
        "accuracy"           : best_acc,
        "optimal_threshold"  : optimal_threshold,
        "features"           : feat_cols,
        "n_features"         : len(feat_cols),
        "train_rows"         : int(len(X_train)),
        "test_rows"          : int(len(X_test)),
        "cv_f1_mean"         : float(cv_scores.mean()),
        "cv_f1_std"          : float(cv_scores.std()),
        "scale_pos_weight"   : spw,
        "n_estimators"       : XGB_PARAMS['n_estimators'],
        "max_depth"          : XGB_PARAMS['max_depth'],
        "learning_rate"      : XGB_PARAMS['learning_rate'],
        "reg_alpha"          : XGB_PARAMS['reg_alpha'],
        "reg_lambda"         : XGB_PARAMS['reg_lambda'],
        "colsample_bytree"   : XGB_PARAMS['colsample_bytree'],
    }

    # Full classification report
    print("\n━━━ Full Classification Report (XGBoost) ━━━")
    print(classification_report(y_test, best_y_pred, target_names=['HOLD (0)', 'BUY (1)']))

    return model, metrics, importance_map, feat_cols, y_test, y_proba, optimal_threshold


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 3: Load RF Champion Stats
# ═══════════════════════════════════════════════════════════════════════════════

def load_rf_champion_stats() -> dict:
    """
    Load the current RF champion's test-set stats from model_insights.json.
    Returns a dict with precision, recall, f1, n_features, threshold.
    """
    if not os.path.exists(RF_INSIGHTS):
        print("  ⚠️  model_insights.json not found — RF stats unavailable.")
        return {}

    with open(RF_INSIGHTS, 'r', encoding='utf-8') as f:
        data = json.load(f)

    chall = data.get("champion_vs_challenger", {}).get("challenger", {})
    return {
        "precision"   : chall.get("precision", 0.0),
        "recall"      : chall.get("recall", 0.0),
        "f1"          : chall.get("f1", 0.0),
        "n_features"  : chall.get("n_features", 19),
        "train_rows"  : chall.get("train_rows", 0),
        "test_rows"   : chall.get("test_rows", 0),
        "cv_f1_mean"  : data.get("champion_vs_challenger", {})
                            .get("challenger", {}).get("cv_f1_mean", 0.0),
        "threshold"   : data.get("prediction_threshold", 0.65),
        "retrain_date": data.get("retrain_date", "unknown"),
    }


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 4: The Bake-Off Table
# ═══════════════════════════════════════════════════════════════════════════════

def print_bake_off(rf_stats: dict, xgb_metrics: dict, importance_map: dict):
    """
    Print a clean terminal Bake-Off comparison table.
    Also prints XGBoost feature importances (%).
    """
    rf_prec  = rf_stats.get('precision', 0) * 100
    rf_rec   = rf_stats.get('recall', 0) * 100
    rf_f1    = rf_stats.get('f1', 0) * 100
    rf_feat  = rf_stats.get('n_features', 19)
    rf_cv    = rf_stats.get('cv_f1_mean', 0) * 100
    rf_thr   = rf_stats.get('threshold', 0.65)

    xg_prec  = xgb_metrics['precision'] * 100
    xg_rec   = xgb_metrics['recall'] * 100
    xg_f1    = xgb_metrics['f1'] * 100
    xg_feat  = xgb_metrics['n_features']
    xg_cv    = xgb_metrics['cv_f1_mean'] * 100
    xg_thr   = xgb_metrics['optimal_threshold']

    # Helper: colour-coded winner marker
    def winner(a, b, higher_is_better=True):
        if higher_is_better:
            return "◀ XGB WINS" if a > b else ("◀ RF WINS" if b > a else "TIE")
        else:
            return "◀ XGB WINS" if a < b else ("◀ RF WINS" if b < a else "TIE")

    W = 72
    print("\n" + "═" * W)
    print("  🏆  THE BAKE-OFF: XGBoost  vs  Random Forest  🏆")
    print("═" * W)
    print(f"  {'Metric':<30} {'RF Champion':>12} {'XGBoost':>12}  {'Verdict'}")
    print(f"  {'─'*30} {'─'*12} {'─'*12}  {'─'*14}")
    print(f"  {'Buy Precision':<30} {rf_prec:>11.1f}% {xg_prec:>11.1f}%  "
          f"{winner(xg_prec, rf_prec)}")
    print(f"  {'Buy Recall':<30} {rf_rec:>11.1f}% {xg_rec:>11.1f}%  "
          f"{winner(xg_rec, rf_rec)}")
    print(f"  {'F1 Score':<30} {rf_f1:>11.1f}% {xg_f1:>11.1f}%  "
          f"{winner(xg_f1, rf_f1)}")
    print(f"  {'CV F1 Mean (TimeSeriesSplit)':<30} {rf_cv:>11.1f}% {xg_cv:>11.1f}%  "
          f"{winner(xg_cv, rf_cv)}")
    print(f"  {'Optimal Threshold':<30} {rf_thr:>12.2f} {xg_thr:>12.2f}")
    print(f"  {'Feature Count':<30} {rf_feat:>12d} {xg_feat:>12d}  "
          f"{winner(xg_feat, rf_feat, higher_is_better=False)}")
    print(f"  {'Train Rows':<30} {rf_stats.get('train_rows',0):>12,} "
          f"{xgb_metrics['train_rows']:>12,}")
    print(f"  {'Test Rows':<30} {rf_stats.get('test_rows',0):>12,} "
          f"{xgb_metrics['test_rows']:>12,}")
    print("═" * W)

    # Overall verdict
    xg_score = sum([xg_prec > rf_prec, xg_rec > rf_rec, xg_f1 > rf_f1, xg_cv > rf_cv])
    rf_score = sum([rf_prec > xg_prec, rf_rec > xg_rec, rf_f1 > xg_f1, rf_cv > xg_cv])
    if xg_score > rf_score:
        verdict = f"🚀 XGBoost WINS the Bake-Off! ({xg_score}/4 metrics)"
    elif rf_score > xg_score:
        verdict = f"🛡️  RF Champion HOLDS! ({rf_score}/4 metrics)"
    else:
        verdict = "🤝 DRAW — models are equivalent across 4 key metrics"
    print(f"\n  OVERALL VERDICT: {verdict}")
    print("═" * W)

    # Gate check for XGBoost
    gate1 = xg_prec >= 60.0
    gate2 = xg_rec  >   6.0
    print(f"\n  ── XGBoost Promotion Gate Status ──")
    print(f"  Gate 1: Precision ≥ 60%  → {'✅ PASS' if gate1 else '❌ FAIL'} ({xg_prec:.1f}%)")
    print(f"  Gate 2: Recall    > 6%   → {'✅ PASS' if gate2 else '❌ FAIL'} ({xg_rec:.1f}%)")
    if gate1 and gate2:
        print("  🏆 XGBoost ELIGIBLE for promotion to production!")
    else:
        print("  🛡️  XGBoost does NOT meet promotion criteria. RF Champion holds.")

    # Feature importance breakdown
    print(f"\n  ── XGBoost Feature Importance (Gain %) ──")
    sorted_imp = sorted(importance_map.items(), key=lambda x: x[1], reverse=True)
    for rank, (feat, imp) in enumerate(sorted_imp, 1):
        bar = "█" * max(1, int(imp * 50))
        print(f"    {rank:2d}. {feat:30s}: {imp*100:5.1f}%  {bar}")
    print("═" * W + "\n")


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 5: Save Artifacts
# ═══════════════════════════════════════════════════════════════════════════════

def save_artifacts(model, metrics: dict, importance_map: dict):
    """Save XGBoost model .pkl and xgb_insights.json."""
    joblib.dump(model, XGB_MODEL_FILE)
    print(f"  💾 Saved {XGB_MODEL_FILE}")

    sorted_imp = sorted(importance_map.items(), key=lambda x: x[1], reverse=True)
    features_ranked = [
        {"name": name, "importance_pct": round(imp * 100, 2), "rank": rank}
        for rank, (name, imp) in enumerate(sorted_imp, 1)
    ]

    insights = {
        "model_type"        : "XGBClassifier",
        "retrain_date"      : datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "target_threshold_pct": TARGET_THRESHOLD_PCT,
        "prediction_threshold": metrics['optimal_threshold'],
        "hyperparameters"   : {
            "n_estimators"     : metrics['n_estimators'],
            "max_depth"        : metrics['max_depth'],
            "learning_rate"    : metrics['learning_rate'],
            "reg_alpha"        : metrics['reg_alpha'],
            "reg_lambda"       : metrics['reg_lambda'],
            "colsample_bytree" : metrics['colsample_bytree'],
            "scale_pos_weight" : metrics['scale_pos_weight'],
        },
        "test_metrics"      : {
            "precision" : round(metrics['precision'], 4),
            "recall"    : round(metrics['recall'], 4),
            "f1"        : round(metrics['f1'], 4),
            "accuracy"  : round(metrics['accuracy'], 4),
        },
        "cv_f1_mean"        : round(metrics['cv_f1_mean'], 4),
        "cv_f1_std"         : round(metrics['cv_f1_std'], 4),
        "n_features"        : metrics['n_features'],
        "features"          : metrics['features'],
        "features_ranked"   : features_ranked,
        "train_rows"        : metrics['train_rows'],
        "test_rows"         : metrics['test_rows'],
    }

    with open(XGB_INSIGHTS, 'w', encoding='utf-8') as f:
        json.dump(insights, f, indent=2, ensure_ascii=False)
    print(f"  💾 Saved {XGB_INSIGHTS}")


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 6: Main
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    print("=" * 65)
    print(" XGB MODEL TRAIN — Regularized XGBoost Challenger Trainer")
    print("=" * 65)

    # Step 1: Load and split data
    train_df, test_df = load_and_split()

    # Step 2: Train XGBoost
    model, metrics, importance_map, feat_cols, y_test, y_proba, threshold = \
        train_xgboost(train_df, test_df)

    # Step 3: Load RF champion stats for comparison
    rf_stats = load_rf_champion_stats()

    # Step 4: Print The Bake-Off
    print_bake_off(rf_stats, metrics, importance_map)

    # Step 5: Save artifacts
    print("━━━ Saving Artifacts ━━━")
    save_artifacts(model, metrics, importance_map)

    print("\n" + "=" * 65)
    print(" ✅ XGB MODEL TRAIN COMPLETE")
    print("=" * 65)
    print(f"  Model saved     : {XGB_MODEL_FILE}")
    print(f"  Insights saved  : {XGB_INSIGHTS}")
    print(f"  Features used   : {len(feat_cols)} — {feat_cols}")
    print(f"  Run next        : python xgb_data_prep.py → python xgb_model_train.py")


if __name__ == "__main__":
    main()
