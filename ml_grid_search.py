import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
import warnings
import sys

# Fix for Windows console emoji printing
sys.stdout.reconfigure(encoding='utf-8')
warnings.filterwarnings('ignore')

def main():
    print("Loading Features...")
    # 1. Load Data
    try:
        df = pd.read_csv("ml_features.csv")
    except FileNotFoundError:
        print("Error: ml_features.csv not found.")
        return
        
    features = ['RSI_14', 'MACD', 'MACD_Signal', 'MACD_Hist', 'HV_20', 'Dist_SMA_200']
    df['Signal'] = (df['Target'] > 0).astype(int)
    
    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values(by=['Date', 'Ticker']).reset_index(drop=True)
    
    # 2. Chronological Split (Train 80%, Test 20%)
    unique_dates = df['Date'].sort_values().unique()
    split_date_idx = int(len(unique_dates) * 0.8)
    split_date = unique_dates[split_date_idx]
    
    train_df = df[df['Date'] <= split_date].copy()
    test_df  = df[df['Date'] >  split_date].copy()
    
    X_train = train_df[features]
    y_train = train_df['Signal']
    
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    
    print("\nSetting up GridSearchCV...")
    
    # 3. Define the parameter grid to search
    param_grid = {
        'n_estimators': [100, 200, 300],
        'max_depth': [3, 5, 7, 9],
        'min_samples_split': [2, 5],
        'min_samples_leaf': [1, 2, 4]
    }
    
    # 4. Use TimeSeriesSplit to prevent look-ahead bias during Cross-Validation
    tscv = TimeSeriesSplit(n_splits=3)
    
    rf = RandomForestClassifier(random_state=42, class_weight='balanced', n_jobs=-1)
    
    # Configure the Grid Search
    grid_search = GridSearchCV(
        estimator=rf, 
        param_grid=param_grid, 
        cv=tscv, 
        scoring='accuracy', 
        verbose=1,
        n_jobs=-1  # Uses all available CPU cores
    )
    
    print("Starting Grid Search... (This might take a few minutes)")
    grid_search.fit(X_train_scaled, y_train)
    
    # 5. Output Results
    print("\n" + "="*50)
    print("🎯 GRID SEARCH COMPLETE 🎯")
    print("="*50)
    print(f"Best Parameters Found:")
    for param, value in grid_search.best_params_.items():
        print(f"  - {param}: {value}")
        
    print(f"\nBest Cross-Validation Accuracy: {grid_search.best_score_:.4f}")
    print("="*50)
    
    # 6. Evaluate on the Unseen Test Set
    X_test_scaled = scaler.transform(test_df[features])
    y_test = test_df['Signal']
    
    best_model = grid_search.best_estimator_
    test_acc = best_model.score(X_test_scaled, y_test)
    
    print(f"\nAccuracy of Best Model on Unseen Test Set: {test_acc:.4f}")
    print("\nIf you like these results, you can update 'ml_model_train.py' with the Best Parameters!")

if __name__ == "__main__":
    main()
