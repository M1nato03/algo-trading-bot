import pandas as pd
import numpy as np
import joblib
from rich.console import Console
from rich.table import Table

def load_test_data():
    """Load data and apply the same 80/20 chronological split as ml_model_train.py"""
    print("Loading data and recreating test split...")
    df = pd.read_csv("ml_features.csv")
    
    features = ['RSI_14', 'MACD', 'MACD_Signal', 'MACD_Hist', 'HV_20', 'Dist_SMA_200']
    
    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values(by='Date').reset_index(drop=True)
    
    # Chronological Split
    unique_dates = df['Date'].sort_values().unique()
    split_date_idx = int(len(unique_dates) * 0.8)
    split_date = unique_dates[split_date_idx]
    test_df = df[df['Date'] > split_date].copy()
    
    return test_df, features

def main():
    console = Console()
    console.print("[bold cyan]Quant Sniper \u2014 ML Threshold Optimizer[/bold cyan]\n")
    
    # 1. Load Data
    test_df, features = load_test_data()
    
    # 2. Load Models
    try:
        scaler = joblib.load('scaler.pkl')
        rf_model = joblib.load('rf_sniper_model.pkl')
    except Exception as e:
        console.print(f"[bold red]Failed to load models: {e}[/bold red]")
        return
        
    console.print(f"Loaded test set with {len(test_df)} samples from {test_df['Date'].min().date()} to {test_df['Date'].max().date()}")
    
    # 3. Generate Predictions
    X_test = test_df[features]
    X_test_scaled = scaler.transform(X_test)
    test_df['Prob'] = rf_model.predict_proba(X_test_scaled)[:, 1]
    
    # 4. Evaluate Thresholds
    thresholds = [0.40, 0.45, 0.50, 0.52, 0.55, 0.60, 0.65, 0.70]
    results = []
    
    # Note: 'Target' column contains the forward return
    # Assuming Target is a raw ratio (e.g. 0.05 for 5%), we multiply by 100 for display
    multiplier = 100 if abs(test_df['Target'].mean()) < 0.5 else 1
    
    for thr in thresholds:
        signals = test_df[test_df['Prob'] >= thr]
        n_signals = len(signals)
        
        if n_signals > 0:
            win_rate = (signals['Target'] > 0).mean() * 100
            avg_return = signals['Target'].mean() * multiplier
            ev_per_trade = avg_return  # Expected Value % per trade
            total_ev = ev_per_trade * n_signals  # Metric to find optimal threshold
        else:
            win_rate = 0.0
            avg_return = 0.0
            ev_per_trade = 0.0
            total_ev = 0.0
            
        results.append({
            'Threshold': thr,
            'Signals': n_signals,
            'Win Rate %': win_rate,
            'Avg Return %': avg_return,
            'EV per Trade': ev_per_trade,
            'Total EV': total_ev
        })
        
    df_res = pd.DataFrame(results)
    
    # Find Optimal: highest Total EV, provided there's a reasonable number of signals (e.g., > 10)
    valid_res = df_res[df_res['Signals'] >= 10]
    if not valid_res.empty:
        optimal_thr = valid_res.loc[valid_res['Total EV'].idxmax(), 'Threshold']
    else:
        optimal_thr = df_res.loc[df_res['Total EV'].idxmax(), 'Threshold']

    # 5. Format Output
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Threshold", justify="center")
    table.add_column("Total Signals", justify="right")
    table.add_column("Win Rate (%)", justify="right")
    table.add_column("Avg Return (%)", justify="right")
    table.add_column("EV / Trade", justify="right")
    table.add_column("Total EV Score", justify="right")
    table.add_column("Status", justify="center")
    
    for i, row in df_res.iterrows():
        thr = row['Threshold']
        sig = int(row['Signals'])
        wr = row['Win Rate %']
        ret = row['Avg Return %']
        ev = row['EV per Trade']
        tot_ev = row['Total EV']
        
        is_opt = (thr == optimal_thr)
        status = "[bold green]OPTIMAL[/bold green] ⭐" if is_opt else ""
        thr_str = f"[bold green]{thr:.2f}[/bold green]" if is_opt else f"{thr:.2f}"
        
        table.add_row(
            thr_str,
            f"{sig:,}",
            f"{wr:.1f}%",
            f"{ret:.2f}%",
            f"{ev:.2f}",
            f"{tot_ev:.1f}",
            status
        )
        
    console.print("\n")
    console.print(table)
    console.print(f"\n[bold green]Recommended Live Threshold: {optimal_thr:.2f}[/bold green]")
    console.print("This threshold maximizes overall strategy EV (Expected Value × Frequency) on unseen data.\n")

if __name__ == "__main__":
    main()
