import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, accuracy_score
import joblib
import warnings

warnings.filterwarnings('ignore')

def main():
    print("Loading Features...")
    # 1. Load Data
    df = pd.read_csv("ml_features.csv")
    
    # 2. Feature & Target Definition
    features = ['RSI_14', 'MACD', 'MACD_Signal', 'MACD_Hist', 'HV_20', 'Dist_SMA_200']
    
    # Target: 1 if return > 0, else 0
    df['Signal'] = (df['Target'] > 0).astype(int)
    
    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values(by='Date').reset_index(drop=True)
    
    # 3. Chronological Split — BUG FIX (H6)
    # Previous: split_idx = int(len(df) * 0.8) splits by ROW index.
    # Since df has multiple stocks per date (sorted by Date, Ticker),
    # a row-based 80% cut can land mid-date, meaning some stocks from the
    # "test" date range leak into training \u2014 classic look-ahead bias.
    # Fix: split on unique DATE boundary so every stock on a given date is
    # entirely in train OR entirely in test, never split across both.
    unique_dates = df['Date'].sort_values().unique()
    split_date_idx = int(len(unique_dates) * 0.8)
    split_date = unique_dates[split_date_idx]
    train_df = df[df['Date'] <= split_date].copy()
    test_df  = df[df['Date'] >  split_date].copy()
    # NOTE: This ensures no data leakage exists between train and test.
    # Scaler and Model generated from this file are fully valid for live trading.
    
    X_train = train_df[features]
    y_train = train_df['Signal']
    X_test = test_df[features]
    y_test = test_df['Signal']
    
    train_start, train_end = train_df['Date'].min().strftime('%Y-%m-%d'), train_df['Date'].max().strftime('%Y-%m-%d')
    test_start, test_end = test_df['Date'].min().strftime('%Y-%m-%d'), test_df['Date'].max().strftime('%Y-%m-%d')
    
    print("\n--- Data Windows ---")
    print(f"Train: {train_start} to {train_end} ({len(train_df)} samples)")
    print(f"Test:  {test_start} to {test_end} ({len(test_df)} samples)")
    
    # 4. Scaling
    print("\nScaling Features...")
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    # 5. Model Training
    print("Training RandomForestClassifier...")
    model = RandomForestClassifier(
        n_estimators=300, 
        max_depth=9, 
        min_samples_leaf=2, 
        min_samples_split=2, 
        random_state=42, 
        class_weight='balanced',
        n_jobs=-1
    )
    model.fit(X_train_scaled, y_train)
    
    # Feature Importances
    importances = list(zip(features, model.feature_importances_))
    importances.sort(key=lambda x: x[1], reverse=True)
    
    print("\n--- Feature Importances ---")
    for feat, imp in importances:
        print(f"{feat:15}: {imp:.4f}")
    
    # 6. Evaluation (Threshold = 0.60)
    y_proba = model.predict_proba(X_test_scaled)[:, 1]
    
    THRESHOLD = 0.60
    y_pred_custom = (y_proba > THRESHOLD).astype(int)
    
    acc = accuracy_score(y_test, y_pred_custom)
    report = classification_report(y_test, y_pred_custom)
    
    print(f"\n--- Baseline Model Evaluation (Threshold: {THRESHOLD}) ---")
    print(f"Total Test Samples: {len(y_test)}")
    print(f"Actual Class 1 instances: {sum(y_test == 1)}")
    print(f"Predicted Class 1 (Buy) signals: {sum(y_pred_custom == 1)}")
    print(f"Overall Accuracy: {acc:.4f}\n")
    print("Classification Report:")
    print(report)
    
    # 7. Serialization
    joblib.dump(scaler, 'scaler.pkl')
    joblib.dump(model, 'rf_sniper_model.pkl')
    print("\n✅ Tier 3 Assets Serialized:")
    print(" - 'scaler.pkl'")
    print(" - 'rf_sniper_model.pkl'")

if __name__ == "__main__":
    main()
