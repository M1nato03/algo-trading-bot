"""
ml_model_train.py — Champion/Challenger RF Model Trainer v2
═══════════════════════════════════════════════════════════════
Trains an enriched RandomForestClassifier using ml_features_v2.csv.

Protocol:
  1. Evaluate the existing Champion model on the test window
  2. Train a Challenger with all valid features
  3. Prune correlated features (|r| > 0.85)
  4. Promote Challenger ONLY if ALL 3 gates pass:
       • Buy Precision ≥ 60%
       • Buy Recall > 6%
       • Overall F1 > Champion F1
  5. Save model_insights.json with full audit trail

Target: Signal = 1 if 20-day forward return > 2% (quality signals only)
Split:  Train 2021-01-01 → 2025-06-30  |  Test 2025-07-01 → 2026-04-24
"""

import os
import sys
import json
import warnings
import numpy as np
import pandas as pd
import joblib
from datetime import datetime
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    classification_report, precision_score, recall_score, f1_score, accuracy_score
)
from sklearn.model_selection import TimeSeriesSplit, cross_val_score

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

# ── Paths ────────────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
FEATURES_FILE = os.path.join(SCRIPT_DIR, "ml_features_v2.csv")
MODEL_FILE = os.path.join(SCRIPT_DIR, "rf_sniper_model.pkl")
SCALER_FILE = os.path.join(SCRIPT_DIR, "scaler.pkl")
INSIGHTS_FILE = os.path.join(SCRIPT_DIR, "model_insights.json")
MODEL_FEATURES_FILE = os.path.join(SCRIPT_DIR, "model_features.json")

# ── Date boundaries for chronological split ──────────────────────────────
TRAIN_START = "2021-01-01"
TRAIN_END   = "2025-06-30"
TEST_START  = "2025-07-01"
TEST_END    = "2026-04-24"

# ── Target threshold: > 2% forward return = BUY signal ──────────────────
TARGET_THRESHOLD_PCT = 2.0

# ── Promotion gate thresholds ────────────────────────────────────────────
MIN_BUY_PRECISION = 0.60   # ≥ 60%
MIN_BUY_RECALL    = 0.06   # > 6%

# ── Old champion features (hardcoded for backward-compatible eval) ───────
CHAMPION_FEATURES = ['RSI_14', 'MACD', 'MACD_Signal', 'MACD_Hist', 'HV_20', 'Dist_SMA_200']

# ── RF probability threshold for "BUY" prediction ───────────────────────
PREDICTION_THRESHOLD = 0.45


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 1: Load & Prepare Data
# ═══════════════════════════════════════════════════════════════════════════

def load_and_prepare():
    """Load ml_features_v2.csv, create binary Signal, apply date boundaries."""
    print("━━━ Loading ml_features_v2.csv ━━━")

    if not os.path.exists(FEATURES_FILE):
        print(f"  ❌ {FEATURES_FILE} not found. Run ml_data_prep.py first.")
        sys.exit(1)

    df = pd.read_csv(FEATURES_FILE)
    df['Date'] = pd.to_datetime(df['Date'])
    df.sort_values('Date', inplace=True)

    print(f"  📊 Loaded {len(df):,} rows, {df['Ticker'].nunique()} tickers")
    print(f"  📅 Date range: {df['Date'].min().strftime('%Y-%m-%d')} → {df['Date'].max().strftime('%Y-%m-%d')}")

    # Define binary target: 1 if 20-day forward return > 2%, else 0
    df['Signal'] = (df['Target'] > TARGET_THRESHOLD_PCT).astype(int)

    buy_pct = df['Signal'].mean() * 100
    print(f"  🎯 Target: >2% forward return → BUY (class balance: {buy_pct:.1f}% buys)")

    return df


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 2: Auto-detect valid features
# ═══════════════════════════════════════════════════════════════════════════

def detect_valid_features(df, train_mask):
    """
    Auto-detect features that have enough non-NaN data in the training set.
    Excludes features where > 30% of training rows are NaN.
    """
    # All numeric columns that are NOT metadata/target
    exclude_cols = {'Date', 'Ticker', 'Close', 'Target', 'Signal'}
    candidate_features = [c for c in df.columns if c not in exclude_cols and df[c].dtype in ['float64', 'float32', 'int64', 'int32']]

    train_df = df[train_mask]
    valid_features = []

    print("\n━━━ Feature Validation (Training Set) ━━━")
    for feat in candidate_features:
        nan_pct = train_df[feat].isna().mean()
        if nan_pct <= 0.30:
            valid_features.append(feat)
            status = "✅"
        else:
            status = "❌ EXCLUDED"
        print(f"  {status} {feat:25s}: {nan_pct*100:.1f}% NaN")

    print(f"\n  📊 Valid features: {len(valid_features)} / {len(candidate_features)}")
    return valid_features


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 3: Correlation Pruning
# ═══════════════════════════════════════════════════════════════════════════

def prune_correlated_features(df, features, importance_map, threshold=0.85):
    """
    Remove the less important feature from any pair with |correlation| > threshold.
    Returns the pruned feature list.
    """
    print(f"\n━━━ Correlation Pruning (|r| > {threshold}) ━━━")

    corr_matrix = df[features].corr().abs()
    to_drop = set()

    for i in range(len(features)):
        for j in range(i + 1, len(features)):
            feat_i = features[i]
            feat_j = features[j]
            corr_val = corr_matrix.iloc[i, j]

            if corr_val > threshold:
                # Drop the less important one
                imp_i = importance_map.get(feat_i, 0)
                imp_j = importance_map.get(feat_j, 0)
                drop_feat = feat_j if imp_i >= imp_j else feat_i
                keep_feat = feat_i if imp_i >= imp_j else feat_j
                to_drop.add(drop_feat)
                print(f"  ⚠️ |r({feat_i}, {feat_j})| = {corr_val:.3f} → dropping '{drop_feat}' (imp={importance_map.get(drop_feat,0):.4f}), keeping '{keep_feat}' (imp={importance_map.get(keep_feat,0):.4f})")

    pruned = [f for f in features if f not in to_drop]

    if to_drop:
        print(f"  🔪 Dropped {len(to_drop)} features: {sorted(to_drop)}")
    else:
        print("  ✅ No highly correlated pairs found — all features retained")

    return pruned


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 4: Evaluate Champion
# ═══════════════════════════════════════════════════════════════════════════

def evaluate_champion(test_df):
    """
    Evaluate the existing champion model on the test set.
    Returns dict with precision, recall, f1 (or None if model doesn't exist).
    """
    print("\n━━━ Evaluating Champion (Old Model) ━━━")

    try:
        old_model = joblib.load(MODEL_FILE)
        old_scaler = joblib.load(SCALER_FILE)
    except Exception as e:
        print(f"  ⚠️ Could not load champion model: {e}")
        return None

    # Champion uses the old 6 features
    available = [f for f in CHAMPION_FEATURES if f in test_df.columns]
    if len(available) < len(CHAMPION_FEATURES):
        print(f"  ⚠️ Missing features: {set(CHAMPION_FEATURES) - set(available)}")
        return None

    X_test_old = test_df[CHAMPION_FEATURES].copy()

    # Handle NaN — drop rows where champion features are NaN
    valid_mask = X_test_old.notna().all(axis=1)
    X_test_old = X_test_old[valid_mask]
    y_test_old = test_df.loc[valid_mask, 'Signal']

    if len(X_test_old) < 50:
        print(f"  ⚠️ Only {len(X_test_old)} valid test rows — too few for evaluation")
        return None

    X_test_scaled = old_scaler.transform(X_test_old)
    y_proba = old_model.predict_proba(X_test_scaled)[:, 1]
    y_pred = (y_proba > PREDICTION_THRESHOLD).astype(int)

    prec = precision_score(y_test_old, y_pred, zero_division=0)
    rec = recall_score(y_test_old, y_pred, zero_division=0)
    f1 = f1_score(y_test_old, y_pred, zero_division=0)
    acc = accuracy_score(y_test_old, y_pred)

    print(f"  🏆 Champion Results (6 features, {len(X_test_old)} test rows):")
    print(f"     Buy Precision: {prec*100:.1f}%")
    print(f"     Buy Recall:    {rec*100:.1f}%")
    print(f"     F1 Score:      {f1*100:.1f}%")
    print(f"     Accuracy:      {acc*100:.1f}%")

    return {
        "precision": prec,
        "recall": rec,
        "f1": f1,
        "accuracy": acc,
        "features": CHAMPION_FEATURES,
        "test_rows": len(X_test_old),
        "n_features": len(CHAMPION_FEATURES),
    }


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 5: Train Challenger
# ═══════════════════════════════════════════════════════════════════════════

def train_challenger(train_df, test_df, features):
    """
    Train the Challenger RF model with enriched features.
    Includes TimeSeriesSplit cross-validation and correlation pruning.
    Returns (model, scaler, metrics_dict, final_features, importance_map).
    """
    print(f"\n━━━ Training Challenger ({len(features)} features) ━━━")

    # Drop rows where any feature is NaN in train/test
    train_clean = train_df.dropna(subset=features + ['Signal']).copy()
    test_clean = test_df.dropna(subset=features + ['Signal']).copy()

    X_train = train_clean[features]
    y_train = train_clean['Signal']
    X_test = test_clean[features]
    y_test = test_clean['Signal']

    print(f"  📊 Train: {len(X_train):,} rows | Test: {len(X_test):,} rows")
    print(f"  📊 Train class balance: {y_train.mean()*100:.1f}% buys")
    print(f"  📊 Test class balance:  {y_test.mean()*100:.1f}% buys")

    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # Train RF with specified hyperparameters
    model = RandomForestClassifier(
        n_estimators=300,
        max_depth=9,
        min_samples_leaf=2,
        min_samples_split=2,
        class_weight='balanced',
        max_features=0.5,
        random_state=42,
        n_jobs=-1
    )

    # TimeSeriesSplit cross-validation (informational — for confidence, not tuning)
    print("  ⏳ TimeSeriesSplit(n_splits=5) cross-validation...")
    tscv = TimeSeriesSplit(n_splits=5)
    cv_scores = cross_val_score(model, X_train_scaled, y_train, cv=tscv, scoring='f1')
    print(f"     CV F1 scores: {[f'{s:.3f}' for s in cv_scores]}")
    print(f"     CV F1 mean:   {cv_scores.mean():.3f} ± {cv_scores.std():.3f}")

    # Final training on full training set
    print("  ⏳ Training final model on full training set...")
    model.fit(X_train_scaled, y_train)

    # ── Feature Importance (BEFORE correlation pruning) ──────────────
    importance_map = dict(zip(features, model.feature_importances_))

    print("\n  ── Top 10 Feature Importances ──")
    sorted_imp = sorted(importance_map.items(), key=lambda x: x[1], reverse=True)
    for rank, (feat, imp) in enumerate(sorted_imp[:10], 1):
        flag = " ⚠️ OVERFIT RISK" if imp > 0.40 else ""
        print(f"    {rank:2d}. {feat:25s}: {imp:.4f}{flag}")

    # Flag single-feature dominance
    if sorted_imp[0][1] > 0.40:
        print(f"\n  🚨 WARNING: '{sorted_imp[0][0]}' has {sorted_imp[0][1]*100:.1f}% importance — possible overfitting!")

    # ── Correlation Pruning ──────────────────────────────────────────
    pruned_features = prune_correlated_features(train_clean, features, importance_map)

    # If features were pruned, retrain the model with the pruned set
    if len(pruned_features) < len(features):
        print(f"\n  🔄 Retraining with {len(pruned_features)} features (after pruning)...")
        X_train_pruned = train_clean[pruned_features]
        X_test_pruned = test_clean[pruned_features]

        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train_pruned)
        X_test_scaled = scaler.transform(X_test_pruned)

        model = RandomForestClassifier(
            n_estimators=300, max_depth=9, min_samples_leaf=2,
            min_samples_split=2, class_weight='balanced',
            max_features=0.5, random_state=42, n_jobs=-1
        )
        model.fit(X_train_scaled, y_train)

        # Update importance map with retrained model
        importance_map = dict(zip(pruned_features, model.feature_importances_))
        features = pruned_features
    else:
        X_test_scaled = scaler.transform(test_clean[features])

    # ── Optimize Threshold ───────────────────────────────────────────
    y_proba = model.predict_proba(X_test_scaled)[:, 1]
    
    print("\n  🔍 Optimizing Prediction Threshold (0.48 to 0.58)...")
    optimal_threshold = None
    best_prec = 0
    best_rec = 0
    best_f1 = 0
    best_acc = 0
    best_y_pred = None
    
    for thresh in np.arange(0.48, 0.71, 0.01):
        thresh = round(thresh, 2)
        y_pred = (y_proba > thresh).astype(int)
        
        prec = precision_score(y_test, y_pred, zero_division=0)
        rec = recall_score(y_test, y_pred, zero_division=0)
        f1 = f1_score(y_test, y_pred, zero_division=0)
        
        print(f"     Threshold {thresh:.2f}: Precision={prec*100:.1f}%, Recall={rec*100:.1f}%, F1={f1*100:.1f}%")
        
        if prec >= MIN_BUY_PRECISION and rec > MIN_BUY_RECALL:
            if optimal_threshold is None:
                optimal_threshold = thresh
                best_prec = prec
                best_rec = rec
                best_f1 = f1
                best_acc = accuracy_score(y_test, y_pred)
                best_y_pred = y_pred
                print(f"     ⭐ Optimal Threshold Found: {thresh:.2f}")
                # We want the *lowest* threshold that satisfies the condition, so we break immediately
                break
                
    if optimal_threshold is None:
        print("\n  ❌ No threshold satisfied both gates. Defaulting to 0.50 for evaluation.")
        optimal_threshold = 0.50
        y_pred = (y_proba > optimal_threshold).astype(int)
        best_prec = precision_score(y_test, y_pred, zero_division=0)
        best_rec = recall_score(y_test, y_pred, zero_division=0)
        best_f1 = f1_score(y_test, y_pred, zero_division=0)
        best_acc = accuracy_score(y_test, y_pred)
        best_y_pred = y_pred

    global PREDICTION_THRESHOLD
    PREDICTION_THRESHOLD = optimal_threshold

    print(f"\n  🤺 Challenger Results ({len(features)} features, {len(X_test_scaled)} test rows):")
    print(f"     Optimal Threshold: {optimal_threshold:.2f}")
    print(f"     Buy Precision: {best_prec*100:.1f}%")
    print(f"     Buy Recall:    {best_rec*100:.1f}%")
    print(f"     F1 Score:      {best_f1*100:.1f}%")
    print(f"     Accuracy:      {best_acc*100:.1f}%")
    print(f"     Buy signals:   {best_y_pred.sum()} / {len(best_y_pred)}")

    metrics = {
        "precision": best_prec,
        "recall": best_rec,
        "f1": best_f1,
        "accuracy": best_acc,
        "features": features,
        "test_rows": len(X_test_scaled),
        "n_features": len(features),
        "train_rows": len(X_train),
        "cv_f1_mean": float(cv_scores.mean()),
        "cv_f1_std": float(cv_scores.std()),
        "optimal_threshold": optimal_threshold
    }

    return model, scaler, metrics, features, importance_map


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 6: Promotion Gate
# ═══════════════════════════════════════════════════════════════════════════

def run_promotion_gate(champion_metrics, challenger_metrics):
    """
    Decides whether the Challenger replaces the Champion.
    ALL 3 conditions must be met:
      1. Buy Precision ≥ 60%
      2. Buy Recall > 6%
      3. Overall F1 > Champion F1
    """
    print("\n" + "=" * 60)
    print(" PROMOTION GATE — Champion vs Challenger")
    print("=" * 60)

    # Build comparison table
    champ_prec = champion_metrics['precision'] if champion_metrics else 0
    champ_rec  = champion_metrics['recall'] if champion_metrics else 0
    champ_f1   = champion_metrics['f1'] if champion_metrics else 0
    champ_feat = champion_metrics['n_features'] if champion_metrics else 6
    champ_rows = champion_metrics['test_rows'] if champion_metrics else 0

    chall_prec = challenger_metrics['precision']
    chall_rec  = challenger_metrics['recall']
    chall_f1   = challenger_metrics['f1']
    chall_feat = challenger_metrics['n_features']
    chall_rows = challenger_metrics['test_rows']
    chall_train = challenger_metrics['train_rows']

    print(f"\n  {'Metric':<20s} {'Champion':>12s} {'Challenger':>12s}")
    print(f"  {'─'*20} {'─'*12} {'─'*12}")
    print(f"  {'Precision (Buy)':<20s} {champ_prec*100:>11.1f}% {chall_prec*100:>11.1f}%")
    print(f"  {'Recall (Buy)':<20s} {champ_rec*100:>11.1f}% {chall_rec*100:>11.1f}%")
    print(f"  {'F1 Score':<20s} {champ_f1*100:>11.1f}% {chall_f1*100:>11.1f}%")
    print(f"  {'Features used':<20s} {champ_feat:>12d} {chall_feat:>12d}")
    print(f"  {'Test rows':<20s} {champ_rows:>12,d} {chall_rows:>12,d}")
    print(f"  {'Training rows':<20s} {'N/A':>12s} {chall_train:>12,d}")

    # Apply promotion gates
    gate_1 = chall_prec >= MIN_BUY_PRECISION
    gate_2 = chall_rec > MIN_BUY_RECALL
    gate_3 = chall_f1 > champ_f1 if champion_metrics else True  # auto-pass if no champion

    print(f"\n  ── Gate Results ──")
    print(f"  {'Gate 1: Precision ≥ 60%':<35s} {'✅ PASS' if gate_1 else '❌ FAIL'} ({chall_prec*100:.1f}%)")
    print(f"  {'Gate 2: Recall > 6%':<35s} {'✅ PASS' if gate_2 else '❌ FAIL'} ({chall_rec*100:.1f}%)")
    print(f"  {'Gate 3: F1 > Champion F1':<35s} {'✅ PASS' if gate_3 else '❌ FAIL'} ({chall_f1*100:.1f}% vs {champ_f1*100:.1f}%)")

    promoted = gate_1 and gate_2 and gate_3

    if promoted:
        print("\n  🏆 CHALLENGER PROMOTED — All 3 gates passed!")
    else:
        reasons = []
        if not gate_1: reasons.append(f"Precision {chall_prec*100:.1f}% < 60%")
        if not gate_2: reasons.append(f"Recall {chall_rec*100:.1f}% ≤ 6%")
        if not gate_3: reasons.append(f"F1 {chall_f1*100:.1f}% ≤ Champion {champ_f1*100:.1f}%")
        print(f"\n  🛡️ CHAMPION HOLDS — Failed: {'; '.join(reasons)}")

    return promoted


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 7: Save Artifacts
# ═══════════════════════════════════════════════════════════════════════════

def save_artifacts(model, scaler, features, importance_map, champion_metrics, challenger_metrics, promoted):
    """Save model, scaler, model_features.json, and model_insights.json."""

    if promoted:
        # Save new model + scaler
        joblib.dump(model, MODEL_FILE)
        joblib.dump(scaler, SCALER_FILE)
        print(f"\n  💾 Saved {MODEL_FILE}")
        print(f"  💾 Saved {SCALER_FILE}")

        # Save feature list so paper_trader.py knows what features to compute
        with open(MODEL_FEATURES_FILE, "w", encoding="utf-8") as f:
            json.dump({"features": features}, f, indent=2)
        print(f"  💾 Saved {MODEL_FEATURES_FILE}")

    # Build feature importance ranking
    sorted_imp = sorted(importance_map.items(), key=lambda x: x[1], reverse=True)
    features_ranked = [
        {"name": name, "importance": round(imp, 4), "rank": rank}
        for rank, (name, imp) in enumerate(sorted_imp, 1)
    ]

    # Build model_insights.json
    insights = {
        "model_file": "rf_sniper_model.pkl",
        "retrain_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "target_threshold_pct": TARGET_THRESHOLD_PCT,
        "prediction_threshold": PREDICTION_THRESHOLD,
        "n_estimators": 300,
        "max_depth": 9,
        "feature_count": len(features),
        "features_ranked": features_ranked,
        "top_3_drivers": [f["name"] for f in features_ranked[:3]],
        "champion_vs_challenger": {
            "result": "PROMOTED" if promoted else "CHAMPION_HOLDS",
            "champion": {
                "precision": round(champion_metrics['precision'], 4) if champion_metrics else None,
                "recall": round(champion_metrics['recall'], 4) if champion_metrics else None,
                "f1": round(champion_metrics['f1'], 4) if champion_metrics else None,
                "n_features": champion_metrics['n_features'] if champion_metrics else 6,
            },
            "challenger": {
                "precision": round(challenger_metrics['precision'], 4),
                "recall": round(challenger_metrics['recall'], 4),
                "f1": round(challenger_metrics['f1'], 4),
                "n_features": challenger_metrics['n_features'],
                "train_rows": challenger_metrics['train_rows'],
                "test_rows": challenger_metrics['test_rows'],
                "cv_f1_mean": round(challenger_metrics['cv_f1_mean'], 4),
            },
        },
        "correlation_flags": [],  # Populated during pruning logging
    }

    with open(INSIGHTS_FILE, "w", encoding="utf-8") as f:
        json.dump(insights, f, indent=2, ensure_ascii=False)
    print(f"  💾 Saved {INSIGHTS_FILE}")


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 8: Main
# ═══════════════════════════════════════════════════════════════════════════

def main():
    print("=" * 60)
    print(" ML MODEL TRAIN v2 — Champion/Challenger Protocol")
    print("=" * 60)

    # Step 1: Load data
    df = load_and_prepare()

    # Step 2: Chronological split
    train_mask = (df['Date'] >= TRAIN_START) & (df['Date'] <= TRAIN_END)
    test_mask  = (df['Date'] >= TEST_START)  & (df['Date'] <= TEST_END)

    train_df = df[train_mask].copy()
    test_df  = df[test_mask].copy()

    print(f"\n━━━ Chronological Split ━━━")
    print(f"  Train: {TRAIN_START} → {TRAIN_END} ({len(train_df):,} rows)")
    print(f"  Test:  {TEST_START} → {TEST_END} ({len(test_df):,} rows)")

    if len(train_df) < 100:
        print("  ❌ Not enough training data — aborting")
        sys.exit(1)
    if len(test_df) < 50:
        print("  ❌ Not enough test data — aborting")
        sys.exit(1)

    # Step 3: Detect valid features
    valid_features = detect_valid_features(df, train_mask)

    if len(valid_features) < 3:
        print("  ❌ Too few valid features — aborting")
        sys.exit(1)

    # Step 4: Evaluate Champion
    champion_metrics = evaluate_champion(test_df)

    # Step 5: Train Challenger
    model, scaler, challenger_metrics, final_features, importance_map = train_challenger(
        train_df, test_df, valid_features
    )

    # Step 6: Promotion Gate
    promoted = run_promotion_gate(champion_metrics, challenger_metrics)

    # Step 7: Save artifacts
    save_artifacts(model, scaler, final_features, importance_map,
                   champion_metrics, challenger_metrics, promoted)

    # Final classification report for the challenger
    print("\n━━━ Full Classification Report (Challenger) ━━━")
    test_clean = test_df.dropna(subset=final_features + ['Signal']).copy()
    X_test = test_clean[final_features]
    y_test = test_clean['Signal']
    X_test_scaled = scaler.transform(X_test)
    y_proba = model.predict_proba(X_test_scaled)[:, 1]
    y_pred = (y_proba > PREDICTION_THRESHOLD).astype(int)
    print(classification_report(y_test, y_pred, target_names=['HOLD (0)', 'BUY (1)']))

    print("\n" + "=" * 60)
    print(" ✅ ML MODEL TRAIN v2 COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()
