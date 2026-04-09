# ensemble_backtest.py
# ─────────────────────────────────────────────────────────────────────────────
# Quant Sniper — "Two-Key" Ensemble Backtest
# RF + XGBoost must BOTH agree before a trade fires.
# pip install xgboost rich  (if not already installed)
# ─────────────────────────────────────────────────────────────────────────────

import pandas as pd
import numpy as np
import joblib
from xgboost import XGBClassifier
from sklearn.preprocessing import StandardScaler
from rich.console import Console
from rich.table import Table
import warnings

warnings.filterwarnings('ignore')

# ── Constants ────────────────────────────────────────────────────────────────
FRICTION = 0.002          # 0.2% slippage + taxes per trade (deducted from return)
FEATURES = ['RSI_14', 'MACD', 'MACD_Signal', 'MACD_Hist', 'HV_20', 'Dist_SMA_200']
THRESHOLD = 0.60          # Locked sniper threshold for both models


def load_and_split():
    """Load ml_features.csv, apply strict 80/20 chronological date-boundary split."""
    df = pd.read_csv("ml_features.csv")

    # Binary classification target
    df['Signal'] = (df['Target'] > 0).astype(int)

    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values(by='Date').reset_index(drop=True)

    # Date-boundary split (no look-ahead bias)
    unique_dates = df['Date'].sort_values().unique()
    split_idx    = int(len(unique_dates) * 0.8)
    split_date   = unique_dates[split_idx]

    train_df = df[df['Date'] <= split_date].copy()
    test_df  = df[df['Date'] >  split_date].copy()

    return train_df, test_df


def evaluate(test_df, mask, label):
    """Given a boolean mask over test_df, compute net metrics after friction."""
    signals = test_df[mask]
    n = len(signals)

    if n == 0:
        return {'Strategy': label, 'Signals': 0, 'Win Rate (%)': 0.0,
                'Avg Net Ret (%)': 0.0, 'Cum Net Ret (%)': 0.0}

    # Determine multiplier: if Target is a ratio (e.g. 0.05 = 5%), scale to %
    multiplier = 100 if abs(test_df['Target'].mean()) < 0.5 else 1

    # Net return per trade = raw return − friction
    net_returns = signals['Target'] * multiplier - (FRICTION * 100)
    win_rate    = (net_returns > 0).mean() * 100
    avg_net     = net_returns.mean()
    cum_net     = net_returns.sum()

    return {
        'Strategy':        label,
        'Signals':         n,
        'Win Rate (%)':    round(win_rate, 1),
        'Avg Net Ret (%)': round(avg_net, 2),
        'Cum Net Ret (%)': round(cum_net, 1),
    }


def main():
    console = Console()
    console.print("\n[bold cyan]Quant Sniper — Two-Key Ensemble Backtest[/bold cyan]")
    console.print(f"Friction per trade: {FRICTION*100:.1f}% | Threshold: {THRESHOLD}\n")

    # ── 1. Data ──────────────────────────────────────────────────────────────
    train_df, test_df = load_and_split()
    console.print(f"[dim]Train: {train_df['Date'].min().date()} → {train_df['Date'].max().date()}  "
                  f"({len(train_df):,} rows)[/dim]")
    console.print(f"[dim]Test : {test_df['Date'].min().date()} → {test_df['Date'].max().date()}  "
                  f"({len(test_df):,} rows)[/dim]\n")

    X_train = train_df[FEATURES]
    y_train = train_df['Signal']
    X_test  = test_df[FEATURES]

    # ── 2. Scale ─────────────────────────────────────────────────────────────
    scaler = joblib.load('scaler.pkl')
    X_train_scaled = scaler.transform(X_train)
    X_test_scaled  = scaler.transform(X_test)

    # ── 3. Models ────────────────────────────────────────────────────────────
    # Existing Random Forest
    rf_model = joblib.load('rf_sniper_model.pkl')
    console.print("[green]Loaded[/green] rf_sniper_model.pkl")

    # Fresh XGBoost trained on same data
    xgb_model = XGBClassifier(
        n_estimators=100,
        max_depth=5,
        learning_rate=0.1,
        random_state=42,
        eval_metric='logloss',
        scale_pos_weight=(len(y_train) - y_train.sum()) / max(y_train.sum(), 1),
    )
    xgb_model.fit(X_train_scaled, y_train)
    console.print("[green]Trained[/green] XGBClassifier (100 trees, depth 5)\n")

    # ── 4. Predictions ──────────────────────────────────────────────────────
    test_df['Prob_RF']  = rf_model.predict_proba(X_test_scaled)[:, 1]
    test_df['Prob_XGB'] = xgb_model.predict_proba(X_test_scaled)[:, 1]

    # ── 5. Strategy masks ────────────────────────────────────────────────────
    mask_rf_only   = test_df['Prob_RF']  >= THRESHOLD
    mask_xgb_only  = test_df['Prob_XGB'] >= THRESHOLD
    mask_ensemble  = mask_rf_only & mask_xgb_only   # Two-Key: BOTH must agree

    results = [
        evaluate(test_df, mask_rf_only,  f"RF Standalone  (>= {THRESHOLD})"),
        evaluate(test_df, mask_xgb_only, f"XGB Standalone (>= {THRESHOLD})"),
        evaluate(test_df, mask_ensemble,  f"Ensemble RF+XGB (Both >= {THRESHOLD})"),
    ]

    # ── 6. Rich table ────────────────────────────────────────────────────────
    # Determine best row by Cumulative Net Return (min 5 signals)
    best_idx = max(
        (i for i, r in enumerate(results) if r['Signals'] >= 5),
        key=lambda i: results[i]['Cum Net Ret (%)'],
        default=0,
    )

    table = Table(
        title="Ensemble Showdown — Out-of-Sample Performance (after 0.2% friction)",
        header_style="bold magenta",
    )
    table.add_column("Strategy",            style="cyan")
    table.add_column("Total Signals",       justify="right")
    table.add_column("Win Rate (%)",        justify="right")
    table.add_column("Avg Net Ret (%)",     justify="right")
    table.add_column("Cum Net Ret (%)",     justify="right", style="bold green")
    table.add_column("",                    justify="center")

    for i, r in enumerate(results):
        is_best = (i == best_idx)
        tag = "[bold yellow]WINNER[/bold yellow]" if is_best else ""

        if is_best:
            table.add_row(
                f"[bold yellow]{r['Strategy']}[/bold yellow]",
                f"[bold]{r['Signals']:,}[/bold]",
                f"[bold]{r['Win Rate (%)']:.1f}%[/bold]",
                f"[bold]{r['Avg Net Ret (%)']:.2f}%[/bold]",
                f"[bold yellow]{r['Cum Net Ret (%)']:,.1f}%[/bold yellow]",
                tag,
            )
        else:
            table.add_row(
                r['Strategy'],
                f"{r['Signals']:,}",
                f"{r['Win Rate (%)']:.1f}%",
                f"{r['Avg Net Ret (%)']:.2f}%",
                f"{r['Cum Net Ret (%)']:,.1f}%",
                tag,
            )

    console.print(table)

    # ── 7. Verdict ───────────────────────────────────────────────────────────
    w = results[best_idx]
    console.print(f"\n[bold green]Winner:[/bold green] [bold]{w['Strategy']}[/bold]")
    console.print(f"  Cumulative Net Return: {w['Cum Net Ret (%)']:,.1f}%  |  "
                  f"Win Rate: {w['Win Rate (%)']:.1f}%  |  "
                  f"Signals: {w['Signals']:,}\n")


if __name__ == "__main__":
    main()
