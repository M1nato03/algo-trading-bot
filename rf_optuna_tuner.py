import os
import time
import warnings
import numpy as np
import pandas as pd
import optuna
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import precision_score, recall_score, f1_score

warnings.filterwarnings('ignore')
optuna.logging.set_verbosity(optuna.logging.INFO)

# ── Paths ────────────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
FEATURES_FILE = os.path.join(SCRIPT_DIR, "ml_features_v2.csv")

# ── Date boundaries (Identical to Champion split) ────────────────────────
TRAIN_START = "2021-01-01"
TRAIN_END   = "2025-06-30"

# ── Promotion gate thresholds ────────────────────────────────────────────
MIN_BUY_PRECISION = 0.60   # ≥ 60%
MIN_BUY_RECALL    = 0.06   # > 6%

def load_and_prep_data():
    """Load ml_features_v2.csv, detect features, and prepare training set."""
    if not os.path.exists(FEATURES_FILE):
        raise FileNotFoundError(f"'{FEATURES_FILE}' not found. Run ml_data_prep.py first.")
        
    df = pd.read_csv(FEATURES_FILE)
    df['Date'] = pd.to_datetime(df['Date'])
    df.sort_values('Date', inplace=True)
    
    # Define binary target: 1 if 20-day forward return > 2%, else 0
    df['Signal'] = (df['Target'] > 2.0).astype(int)
    
    # Split into training set only for optimization
    train_df = df[(df['Date'] >= TRAIN_START) & (df['Date'] <= TRAIN_END)].copy()
    
    # Auto-detect numeric features (excluding meta/target)
    exclude_cols = {'Date', 'Ticker', 'Close', 'Target', 'Signal'}
    feat_cols = [c for c in train_df.columns if c not in exclude_cols and train_df[c].dtype in ['float64', 'float32', 'int64', 'int32']]
    
    # Drop features with > 30% NaNs (matching ml_model_train logic)
    valid_features = []
    for feat in feat_cols:
        if train_df[feat].isna().mean() <= 0.30:
            valid_features.append(feat)
            
    # Drop rows with NaNs in final feature set (RF requirement)
    train_clean = train_df.dropna(subset=valid_features + ['Signal']).copy()
    
    X = train_clean[valid_features]
    y = train_clean['Signal']
    
    return X, y, valid_features

def objective(trial, X, y):
    """Optuna objective function for Random Forest with strict gates."""
    # 1. Define Search Space
    params = {
        'n_estimators': trial.suggest_int('n_estimators', 100, 500),
        'max_depth': trial.suggest_int('max_depth', 4, 15),
        'min_samples_split': trial.suggest_int('min_samples_split', 2, 10),
        'min_samples_leaf': trial.suggest_int('min_samples_leaf', 1, 10),
        'max_features': trial.suggest_float('max_features', 0.3, 0.8),
        'class_weight': trial.suggest_categorical('class_weight', ['balanced', 'balanced_subsample']),
        'n_jobs': -1,
        'random_state': 42
    }
    
    # 2. TimeSeriesSplit Cross-Validation
    tscv = TimeSeriesSplit(n_splits=5)
    fold_scores = []
    
    for train_index, val_index in tscv.split(X):
        X_tr, X_val = X.iloc[train_index], X.iloc[val_index]
        y_tr, y_val = y.iloc[train_index], y.iloc[val_index]
        
        model = RandomForestClassifier(**params)
        model.fit(X_tr, y_tr)
        
        y_proba = model.predict_proba(X_val)[:, 1]
        
        # 3. Optimize Threshold for this fold
        best_f1_in_fold = 0.0
        # Search from 0.30 to 0.70 in 0.01 increments
        for thresh in np.arange(0.30, 0.71, 0.01):
            y_pred = (y_proba >= thresh).astype(int)
            
            p = precision_score(y_val, y_pred, zero_division=0)
            r = recall_score(y_val, y_pred, zero_division=0)
            f = f1_score(y_val, y_pred, zero_division=0)
            
            # GATE CHECK: Precision >= 60% and Recall > 6%
            if p >= MIN_BUY_PRECISION and r > MIN_BUY_RECALL:
                if f > best_f1_in_fold:
                    best_f1_in_fold = f
        
        fold_scores.append(best_f1_in_fold)
        
    # Return mean F1 across folds. If no fold met gates, mean will be 0.0.
    return np.mean(fold_scores)

def main():
    print("="*60)
    print(" Random Forest Optuna Tuner - Bayesian Optimization Engine")
    print("="*60)
    
    try:
        X_train, y_train, feat_cols = load_and_prep_data()
        print(f"[OK] Loaded Training Data: {X_train.shape[0]:,} rows, {len(feat_cols)} features")
        print(f"[Info] Features: {feat_cols}")
    except Exception as e:
        print(f"[Error] Initialization Failed: {e}")
        return
        
    # Initialize the Optuna Study
    study = optuna.create_study(
        direction='maximize', 
        study_name="RF_Champion_Tuning",
        sampler=optuna.samplers.TPESampler(seed=42)
    )
    
    print("\n[Start] Commencing 50-Trial Bayesian Search...")
    print("[Wait] This utilizes 5-Fold TimeSeriesSplit + Threshold Optimization. Please wait.\n")
    start_time = time.time()
    
    try:
        study.optimize(lambda trial: objective(trial, X_train, y_train), n_trials=50, n_jobs=1)
    except KeyboardInterrupt:
        print("\n[Warning] Optimization manually interrupted. Returning best found so far...")
    except Exception as e:
        print(f"\n[Error] Optimization Crashed: {e}")
        return
        
    elapsed = (time.time() - start_time) / 60.0
    
    print("\n" + "="*60)
    print(f" [OK] OPTIMIZATION COMPLETE ({elapsed:.1f} minutes)")
    print("="*60)
    
    if len(study.trials) == 0 or study.best_value == 0:
        print("\n[Warning] No trial satisfied the Precision >= 60% and Recall > 6% gates.")
        return

    best_trial = study.best_trial
    print(f"\n[Best] Peak CV F1 Score (Meeting Gates): {best_trial.value:.4f}")
    
    print("\n[Result] Best Hyperparameters Dictionary:\n")
    print("rf_params = {")
    for key, value in best_trial.params.items():
        if isinstance(value, float):
            print(f"    '{key}': {value:.5f},")
        elif isinstance(value, str):
            print(f"    '{key}': '{value}',")
        else:
            print(f"    '{key}': {value},")
            
    print("    'random_state': 42,")
    print("    'n_jobs': -1")
    print("}")

if __name__ == "__main__":
    main()
