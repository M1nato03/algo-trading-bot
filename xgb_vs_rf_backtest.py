# xgboost installation may be required: pip install xgboost rich
import pandas as pd
import numpy as np
import joblib
from xgboost import XGBClassifier
from rich.console import Console
from rich.table import Table
import warnings

warnings.filterwarnings('ignore')

def load_data_and_split():
    """Load ml_features.csv and apply strict 80/20 chronological split."""
    df = pd.read_csv("ml_features.csv")
    features = ['RSI_14', 'MACD', 'MACD_Signal', 'MACD_Hist', 'HV_20', 'Dist_SMA_200']
    
    # Target: 1 if return > 0, else 0
    df['Signal'] = (df['Target'] > 0).astype(int)
    
    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values(by='Date').reset_index(drop=True)
    
    # Chronological Split
    unique_dates = df['Date'].sort_values().unique()
    split_date_idx = int(len(unique_dates) * 0.8)
    split_date = unique_dates[split_date_idx]
    
    train_df = df[df['Date'] <= split_date].copy()
    test_df  = df[df['Date'] > split_date].copy()
    
    X_train = train_df[features]
    y_train = train_df['Signal']
    X_test  = test_df[features]
    
    return train_df, test_df, X_train, y_train, X_test, features

def main():
    console = Console()
    console.print("[bold cyan]\U0001f3af Quant Sniper: XGBoost vs Random Forest Showdown[/bold cyan]\n")
    
    # 1. Data Prep
    console.print("[yellow]Loading data and applying strict chronological split...[/yellow]")
    train_df, test_df, X_train, y_train, X_test, features = load_data_and_split()
    
    # 2. Load Existing RF & Scaler
    console.print("[yellow]Loading existing scaler and Random Forest model...[/yellow]")
    scaler = joblib.load('scaler.pkl')
    rf_model = joblib.load('rf_sniper_model.pkl')
    
    # Scale Data
    # BUG FIX (HR-8): fit_transform() re-fitted the loaded scaler on X_train,
    # producing entirely different feature scales than what RF was trained on.
    # The scaler.pkl was already fitted during ml_model_train.py; use .transform()
    # here so BOTH models receive identically scaled features for a valid comparison.
    X_train_scaled = scaler.transform(X_train)
    X_test_scaled  = scaler.transform(X_test)
    
    # 3. Train XGBoost Model
    console.print("[yellow]Training new XGBoost Classifier...[/yellow]")
    xgb_model = XGBClassifier(
        n_estimators=100, 
        max_depth=5, 
        learning_rate=0.1, 
        random_state=42, 
        eval_metric='logloss',
        # Roughly balance classes if there's any imbalance
        scale_pos_weight=(len(y_train) - y_train.sum()) / max(y_train.sum(), 1)
    )
    xgb_model.fit(X_train_scaled, y_train)
    
    # 4. Generate Predictions for both models
    console.print("[yellow]Generating Test Set Predictions...[/yellow]")
    test_df['Prob_RF'] = rf_model.predict_proba(X_test_scaled)[:, 1]
    test_df['Prob_XGB'] = xgb_model.predict_proba(X_test_scaled)[:, 1]
    
    # 5. Evaluate Thresholds
    thresholds = [0.50, 0.55, 0.60, 0.65]
    results = []
    
    # Assuming Target is raw ratio (e.g., 0.05 for 5%), apply a 100x multiplier outputting %
    multiplier = 100 if abs(test_df['Target'].mean()) < 0.5 else 1
    
    for model_name, prob_col in [("Random Forest", "Prob_RF"), ("XGBoost", "Prob_XGB")]:
        for thr in thresholds:
            signals = test_df[test_df[prob_col] >= thr]
            n_signals = len(signals)
            
            if n_signals > 0:
                win_rate = (signals['Target'] > 0).mean() * 100
                avg_ret  = signals['Target'].mean() * multiplier
                # Simple additive cumulative return (proxy for Total Return) 
                cum_ret  = signals['Target'].sum() * multiplier
            else:
                win_rate = 0.0
                avg_ret  = 0.0
                cum_ret  = 0.0
                
            results.append({
                'Model': model_name,
                'Threshold': thr,
                'Signals': n_signals,
                'Win Rate (%)': win_rate,
                'Avg Return (%)': avg_ret,
                'Cumulative Return (%)': cum_ret
            })
            
    df_res = pd.DataFrame(results)
    
    # Find the specific Model + Threshold combination with the highest Cumulative Return
    # (Preferring combinations with at least 10 signals to avoid noise)
    valid_res = df_res[df_res['Signals'] >= 10]
    if not valid_res.empty:
        best_idx = valid_res['Cumulative Return (%)'].idxmax()
    else:
        best_idx = df_res['Cumulative Return (%)'].idxmax()
        
    best_row = df_res.loc[best_idx]
    
    # 6. Format and Print Table using rich
    table = Table(title="Test Set Performance Compare (Out-of-Sample)", header_style="bold magenta")
    table.add_column("Model/Algorithm", style="cyan")
    table.add_column("Threshold", justify="center")
    table.add_column("Total Signals", justify="right")
    table.add_column("Win Rate (%)", justify="right")
    table.add_column("Avg Return (%)", justify="right")
    table.add_column("Cumulative Return (%)", justify="right", style="bold green")
    
    for idx, row in df_res.iterrows():
        is_best = (idx == best_idx)
        
        mdl = f"[bold yellow]{row['Model']}[/bold yellow] \u2b50" if is_best else row['Model']
        thr = f"{row['Threshold']:.2f}"
        sig = f"{int(row['Signals']):,}"
        wr  = f"{row['Win Rate (%)']:.1f}%"
        avg = f"{row['Avg Return (%)']:.2f}%"
        cum = f"{row['Cumulative Return (%)']:,.1f}%"
        
        if is_best:
            # Highlight entire row's logic manually in rich (basic approach)
            table.add_row(mdl, f"[bold]{thr}[/bold]", f"[bold]{sig}[/bold]", 
                          f"[bold]{wr}[/bold]", f"[bold]{avg}[/bold]", f"[bold yellow]{cum}[/bold yellow]")
        else:
            table.add_row(mdl, thr, sig, wr, avg, cum)
            
    console.print("\n")
    console.print(table)
    
    console.print(f"\n[bold green]🏆 Ultimate Winner:[/bold green] [bold yellow]{best_row['Model']} at {best_row['Threshold']:.2f} Threshold[/bold yellow]")
    console.print(f"Generated a Total Cumulative Return of {best_row['Cumulative Return (%)']:,.1f}% across {int(best_row['Signals']):,} trades.")

if __name__ == "__main__":
    main()
