import os
import time
import warnings
import numpy as np
import pandas as pd
import optuna
import xgboost as xgb
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import f1_score

warnings.filterwarnings('ignore')
optuna.logging.set_verbosity(optuna.logging.INFO)

XGB_FEATURES = [
    'RSI_14',
    'MACD',
    'Dist_SMA_200',
    'delivery_pct_Zscore',
    'Sector_Relative_Strength',
    'price_to_52w_high',
    'volume_ratio_20d',
    'Volatility_Risk_Premium'
]

def load_and_prep_data():
    """Loads feature dataset, performs chronological split, and isolates train set."""
    csv_path = 'xgb_features.csv'
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"'{csv_path}' not found. Run xgb_data_prep.py first.")
        
    df = pd.read_csv(csv_path)
    df['Date'] = pd.to_datetime(df['Date'])
    df.sort_values('Date', inplace=True)
    df.reset_index(drop=True, inplace=True)
    
    # Target parsing
    if 'Signal' not in df.columns:
        df['Signal'] = (df['Target'] > 0).astype(int)
        
    # Chronological Split (80/20)
    unique_dates = df['Date'].unique()
    split_idx = int(len(unique_dates) * 0.8)
    split_date = unique_dates[split_idx]
    
    train_df = df[df['Date'] <= split_date].copy()
    
    # Hard drop NaNs in target only (XGB handles feature NaNs natively)
    train_clean = train_df.dropna(subset=['Signal']).copy()
    
    # Select available feature columns
    feat_cols = [c for c in XGB_FEATURES if c in train_clean.columns]
    
    X_train = train_clean[feat_cols]
    y_train = train_clean['Signal']
    
    return X_train, y_train, feat_cols

def objective(trial, X, y):
    """Optuna objective function for XGBoost."""
    # 1. Define Search Space
    params = {
        'n_estimators': trial.suggest_int('n_estimators', 100, 1000),
        'max_depth': trial.suggest_int('max_depth', 2, 7),
        'learning_rate': trial.suggest_float('learning_rate', 1e-3, 1e-1, log=True),
        'subsample': trial.suggest_float('subsample', 0.4, 0.9),
        'colsample_bytree': trial.suggest_float('colsample_bytree', 0.4, 0.9),
        'reg_alpha': trial.suggest_float('reg_alpha', 1e-3, 10.0, log=True),
        'reg_lambda': trial.suggest_float('reg_lambda', 1e-3, 10.0, log=True),
        'gamma': trial.suggest_float('gamma', 0.0, 5.0),
        
        # Fixed parameters
        'objective': 'binary:logistic',
        'eval_metric': 'logloss',
        'tree_method': 'hist', # Faster histogram-based building
        'n_jobs': -1,
        'random_state': 42
    }
    
    # 2. TimeSeriesSplit Cross-Validation
    tscv = TimeSeriesSplit(n_splits=5)
    f1_scores = []
    
    # Using np.nan handling ensures missing values like delivery_pct route optimally
    for train_index, val_index in tscv.split(X):
        X_tr, X_val = X.iloc[train_index], X.iloc[val_index]
        y_tr, y_val = y.iloc[train_index], y.iloc[val_index]
        
        model = xgb.XGBClassifier(**params, missing=np.nan)
        model.fit(X_tr, y_tr)
        
        # Default 0.5 threshold for CV comparison
        preds = model.predict(X_val)
        score = f1_score(y_val, preds, zero_division=0)
        f1_scores.append(score)
        
    return np.mean(f1_scores)

def main():
    print("="*60)
    print(" XGBoost Optuna Tuner - Bayesian Optimization Engine")
    print("="*60)
    
    try:
        X_train, y_train, feat_cols = load_and_prep_data()
        print(f"[OK] Loaded Training Data: {X_train.shape[0]:,} rows, {X_train.shape[1]} features")
        print(f"[Info] Features: {feat_cols}")
    except Exception as e:
        print(f"[Error] Initialization Failed: {e}")
        return
        
    # Initialize the Optuna Study
    study = optuna.create_study(
        direction='maximize', 
        study_name="XGB_Challenger_Tuning",
        sampler=optuna.samplers.TPESampler(seed=42) # Tree-structured Parzen Estimator
    )
    
    print("\n[Start] Commencing 100-Trial Bayesian Search...")
    print("[Wait] This utilizes 5-Fold TimeSeriesSplit (500 total model fits). Please wait.\n")
    start_time = time.time()
    
    try:
        # Wrap the objective to pass the dataset
        study.optimize(lambda trial: objective(trial, X_train, y_train), n_trials=100, n_jobs=1)
    except KeyboardInterrupt:
        print("\n[Warning] Optimization manually interrupted. Returning best found so far...")
    except Exception as e:
        print(f"\n[Error] Optimization Crashed: {e}")
        return
        
    elapsed = (time.time() - start_time) / 60.0
    
    print("\n" + "="*60)
    print(f" [OK] OPTIMIZATION COMPLETE ({elapsed:.1f} minutes)")
    print("="*60)
    
    best_trial = study.best_trial
    print(f"\n[Best] Peak CV F1 Score: {best_trial.value:.4f}")
    
    # Output the exact Python dictionary for easy copy-pasting
    print("\n[Result] Best Hyperparameters Dictionary:\n")
    print("xgb_params = {")
    for key, value in best_trial.params.items():
        if isinstance(value, float):
            print(f"    '{key}': {value:.5f},")
        else:
            print(f"    '{key}': {value},")
            
    print("    # Immutable settings")
    print("    'objective': 'binary:logistic',")
    print("    'eval_metric': 'logloss',")
    print("    'tree_method': 'hist',")
    print("    'missing': np.nan,")
    print("    'n_jobs': -1,")
    print("    'random_state': 42")
    print("}")

if __name__ == "__main__":
    main()
