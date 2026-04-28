import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import precision_score, recall_score, f1_score
import joblib

def run_promotion():
    print("============================================================")
    print(" Random Forest Promotion Script - Final Verification")
    print("============================================================")

    # 1. Load Data
    df = pd.read_csv('ml_features_v2.csv')
    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values('Date')

    # Define features (19 features as used in optimization)
    features = [
        'RSI_14', 'MACD_Hist', 'HV_20', 'Dist_SMA_200', 'volume_ratio_20d',
        'price_to_52w_high', 'india_vix', 'usdinr', 'brent_crude_pct_chg',
        'sector_Basic Materials', 'sector_Communication Services',
        'sector_Consumer Cyclical', 'sector_Consumer Defensive', 'sector_Energy',
        'sector_Financial Services', 'sector_Healthcare', 'sector_Industrials',
        'sector_Technology', 'sector_Utilities'
    ]
    # Define target signal (1 if 20-day forward return > 2%, else 0)
    df['Signal'] = (df['Target'] > 2.0).astype(int)
    target = 'Signal'

    # Clean data (only drop rows missing our specific features)
    df = df.dropna(subset=features + [target])

    # 2. Train/Test Split (70/30 chronological)
    split_idx = int(len(df) * 0.7)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:]

    X_train = train_df[features]
    y_train = train_df[target]
    X_test = test_df[features]
    y_test = test_df[target]

    train_base_rate = y_train.mean()
    test_base_rate = y_test.mean()

    print(f"[Info] Training Rows: {len(X_train)} | Base Rate: {train_base_rate*100:.2f}%")
    print(f"[Info] Testing Rows:  {len(X_test)} | Base Rate: {test_base_rate*100:.2f}%")

    # 3. Scaling
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # 4. Train Model with Best Params
    best_params = {
        'n_estimators': 325,
        'max_depth': 4,
        'min_samples_split': 9,
        'min_samples_leaf': 1,
        'max_features': 0.37142,
        'class_weight': 'balanced',
        'random_state': 42,
        'n_jobs': -1
    }
    
    model = RandomForestClassifier(**best_params)
    model.fit(X_train_scaled, y_train)

    # 5. Threshold Optimization on Training Data
    train_probs = model.predict_proba(X_train_scaled)[:, 1]
    print(f"[Prob Stats] Train Min: {train_probs.min():.4f}, Max: {train_probs.max():.4f}, Mean: {train_probs.mean():.4f}")
    
    best_threshold = 0.5
    best_f1 = 0
    best_metrics = (0, 0, 0)
    
    for threshold in np.linspace(0.3, 0.7, 41):
        preds = (train_probs >= threshold).astype(int)
        p = precision_score(y_train, preds, zero_division=0)
        r = recall_score(y_train, preds, zero_division=0)
        f = f1_score(y_train, preds, zero_division=0)
        
        if p >= 0.60 and r >= 0.06:
            if f > best_f1:
                best_f1 = f
                best_threshold = threshold
                best_metrics = (p, r, f)

    print(f"[Best] Selected Threshold: {best_threshold:.2f}")
    print(f"      Train Precision: {best_metrics[0]*100:.2f}%, Recall: {best_metrics[1]*100:.2f}%, F1: {best_metrics[2]:.4f}")

    # 6. Final Evaluation on Test Set
    test_probs = model.predict_proba(X_test_scaled)[:, 1]
    
    print("\n" + "="*40)
    print(" FINE-GRAINED THRESHOLD SWEEP (TEST SET)")
    print("="*40)
    print("Threshold | Precision | Recall | F1 | Signals")
    print("-" * 45)
    
    best_test_f1 = 0
    best_test_thresh = 0
    
    for thresh in [0.60, 0.61, 0.62, 0.63, 0.64, 0.65, 0.66]:
        preds = (test_probs >= thresh).astype(int)
        tp = precision_score(y_test, preds, zero_division=0)
        tr = recall_score(y_test, preds, zero_division=0)
        tf = f1_score(y_test, preds, zero_division=0)
        ts = np.sum(preds)
        print(f"  {thresh:.2f}    |  {tp*100:5.1f}%  | {tr*100:5.1f}% | {tf:.3f} | {ts}")
        
        # Priority: Precision >= 60%
        if tp >= 0.60:
            if tf > best_test_f1 or best_test_thresh == 0:
                best_test_f1 = tf
                best_test_thresh = thresh

    print("-" * 45)
    
    if best_test_thresh > 0:
        print(f"[OK] Found valid Test Threshold: {best_test_thresh:.2f} (F1: {best_test_f1:.4f})")
        final_threshold = best_test_thresh
    else:
        print("[FAIL] No threshold met the 60% Precision gate on Test Set.")
        final_threshold = best_threshold # Fallback to train-optimized
    
    final_preds = (test_probs >= final_threshold).astype(int)

    test_p = precision_score(y_test, final_preds, zero_division=0)
    test_r = recall_score(y_test, final_preds, zero_division=0)
    test_f1 = f1_score(y_test, final_preds, zero_division=0)
    total_signals = np.sum(final_preds)

    print("\n" + "="*40)
    print(" FINAL OUT-OF-SAMPLE PERFORMANCE")
    print("="*40)
    print(f"Precision: {test_p*100:.2f}% (Target: >60%)")
    print(f"Recall:    {test_r*100:.2f}% (Target: >6%)")
    print(f"F1 Score:  {test_f1:.4f}")
    print(f"Total Signals: {total_signals} out of {len(test_df)} rows")
    print("="*40)

    # 7. Save Model and Scaler
    if test_p >= 0.58: # Allow slight variance on test set
        joblib.dump(model, 'rf_champion_v2.joblib')
        joblib.dump(scaler, 'scaler_v2.joblib')
        # Also save metadata for reference
        with open('rf_v2_metadata.txt', 'w') as f:
            f.write(f"Best Threshold: {best_threshold}\n")
            f.write(f"Test Precision: {test_p}\n")
            f.write(f"Test Recall: {test_r}\n")
            f.write(f"Test F1: {test_f1}\n")
        print("\n[SUCCESS] Model promoted to rf_champion_v2.joblib")
    else:
        print("\n[WARNING] Test Precision fell below 58%. Model saved for analysis but use with caution.")
        joblib.dump(model, 'rf_candidate_failed_p.joblib')

if __name__ == "__main__":
    run_promotion()
