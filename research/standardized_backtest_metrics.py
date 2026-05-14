"""
Standardized Backtest Metrics Helper
Implements P0 Paper standardizations for Cost-Adjusted Profit Factor and Turnover.

Do NOT enable live trading.
Do NOT mutate production JSON state.
This is research metrics infrastructure only.
"""

import os
import pandas as pd
import numpy as np
from datetime import datetime

def normalize_trade_log(df):
    """
    Standardize the trade log columns and fill missing fields if calculable.
    Returns the normalized DataFrame and a list of warnings.
    """
    warnings = []
    
    if df is None or df.empty:
        warnings.append("Empty DataFrame provided.")
        return df, warnings
        
    df = df.copy()
    
    # Try to standardize common column names
    col_mapping = {
        'symbol': 'ticker',
        'pnl_pct': 'return_pct',
        'notional': 'trade_value'
    }
    df.rename(columns=lambda x: col_mapping.get(x.lower(), x.lower()), inplace=True)
    
    # Check and compute holding_days
    if 'holding_days' not in df.columns:
        if 'entry_date' in df.columns and 'exit_date' in df.columns:
            try:
                entry_dates = pd.to_datetime(df['entry_date'])
                exit_dates = pd.to_datetime(df['exit_date'])
                df['holding_days'] = (exit_dates - entry_dates).dt.days
            except Exception as e:
                warnings.append(f"Could not compute holding_days from dates: {e}")
        else:
            warnings.append("Missing holding_days, entry_date, or exit_date.")
    
    # Check and compute return_pct
    if 'return_pct' not in df.columns:
        if 'entry_price' in df.columns and 'exit_price' in df.columns:
            # Assuming long positions by default if not specified
            try:
                df['return_pct'] = ((df['exit_price'] - df['entry_price']) / df['entry_price']) * 100.0
            except Exception as e:
                warnings.append(f"Could not compute return_pct from prices: {e}")
        else:
            warnings.append("Missing return_pct, entry_price, or exit_price.")
            
    # Check trade_value
    if 'trade_value' not in df.columns:
        if 'entry_price' in df.columns and 'quantity' in df.columns:
            try:
                df['trade_value'] = df['entry_price'] * df['quantity']
            except Exception as e:
                warnings.append(f"Could not compute trade_value: {e}")
        else:
            warnings.append("Missing trade_value. Turnover estimates will be unavailable.")

    # Fill default exit reason if missing
    if 'exit_reason' not in df.columns:
        df['exit_reason'] = 'UNKNOWN'
        
    # Fill default config if missing
    if 'variant' not in df.columns and 'config_id' not in df.columns:
        df['variant'] = 'DEFAULT'
        
    return df, warnings

def compute_basic_metrics(df):
    """Compute basic performance metrics."""
    if df is None or df.empty or 'return_pct' not in df.columns:
        return {}
        
    metrics = {}
    metrics['trade_count'] = len(df)
    
    if 'ticker' in df.columns:
        unique_symbols = df['ticker'].nunique()
        metrics['unique_symbols'] = unique_symbols
        metrics['trades_per_symbol'] = metrics['trade_count'] / unique_symbols if unique_symbols > 0 else 0
    else:
        metrics['unique_symbols'] = 0
        metrics['trades_per_symbol'] = 0
        
    profits = df[df['return_pct'] > 0]['return_pct']
    losses = df[df['return_pct'] <= 0]['return_pct']
    
    metrics['win_rate_pct'] = (len(profits) / len(df)) * 100.0 if len(df) > 0 else 0.0
    metrics['avg_return_pct'] = df['return_pct'].mean()
    metrics['median_return_pct'] = df['return_pct'].median()
    
    gross_profit = profits.sum()
    gross_loss = abs(losses.sum())
    metrics['gross_profit'] = gross_profit
    metrics['gross_loss'] = gross_loss
    
    metrics['profit_factor'] = (gross_profit / gross_loss) if gross_loss > 0 else float('inf') if gross_profit > 0 else 0.0
    
    if 'holding_days' in df.columns:
        valid_hd = df['holding_days'].dropna()
        if len(valid_hd) > 0:
            metrics['avg_holding_days'] = valid_hd.mean()
            metrics['median_holding_days'] = valid_hd.median()
            metrics['max_holding_days'] = valid_hd.max()
            
            profits_hd = df[df['return_pct'] > 0]['holding_days'].dropna()
            losses_hd = df[df['return_pct'] <= 0]['holding_days'].dropna()
            metrics['avg_holding_days_winners'] = profits_hd.mean() if len(profits_hd) > 0 else 0
            metrics['avg_holding_days_losers'] = losses_hd.mean() if len(losses_hd) > 0 else 0
        else:
            metrics['avg_holding_days'] = 0
            metrics['median_holding_days'] = 0
            metrics['max_holding_days'] = 0
            metrics['avg_holding_days_winners'] = 0
            metrics['avg_holding_days_losers'] = 0
    
    return metrics

def compute_turnover_metrics(df, initial_capital=None):
    """Compute turnover and frequency metrics."""
    metrics = {}
    if df is None or df.empty:
        return metrics
        
    metrics['total_trades'] = len(df)
    
    if 'ticker' in df.columns:
        unique_symbols = df['ticker'].nunique()
        metrics['average_trades_per_symbol'] = len(df) / unique_symbols if unique_symbols > 0 else 0
        
    if 'holding_days' in df.columns:
        metrics['average_holding_period'] = df['holding_days'].mean()
        
    if initial_capital is not None and initial_capital > 0 and 'trade_value' in df.columns:
        total_trade_value = df['trade_value'].sum()
        # Turnover ratio generally relates total value traded to average capital. 
        # Here we just use sum of trade values / initial capital
        metrics['estimated_turnover_ratio'] = total_trade_value / initial_capital
    else:
        metrics['estimated_turnover_ratio'] = None
        
    if 'entry_date' in df.columns and 'exit_date' in df.columns:
        try:
            entry_dates = pd.to_datetime(df['entry_date'])
            exit_dates = pd.to_datetime(df['exit_date'])
            min_date = entry_dates.min()
            max_date = exit_dates.max()
            days = (max_date - min_date).days
            if days > 0:
                metrics['annualized_trade_count'] = (len(df) / days) * 252
            else:
                metrics['annualized_trade_count'] = len(df)
        except Exception:
            metrics['annualized_trade_count'] = None
            
    return metrics

def compute_cost_sensitivity(df, cost_bps_list=[0, 10, 20, 50], slippage_bps_list=[0, 10, 25, 50]):
    """Compute performance decay under various transaction cost assumptions."""
    metrics = {}
    if df is None or df.empty or 'return_pct' not in df.columns:
        return metrics
        
    baseline_returns = df['return_pct']
    
    # We combine cost and slippage into a total friction bps
    # Each round trip incurs friction twice (entry and exit)
    # 1 bps = 0.01%
    
    scenarios = []
    
    for cost_bps in cost_bps_list:
        for slippage_bps in slippage_bps_list:
            total_friction_pct = (cost_bps + slippage_bps) * 2 * 0.01 # Round trip
            net_returns = baseline_returns - total_friction_pct
            
            profits = net_returns[net_returns > 0]
            losses = net_returns[net_returns <= 0]
            
            gross_profit = profits.sum()
            gross_loss = abs(losses.sum())
            profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else float('inf') if gross_profit > 0 else 0.0
            
            scenario = {
                'cost_bps': cost_bps,
                'slippage_bps': slippage_bps,
                'total_friction_pct': total_friction_pct,
                'net_avg_return_pct': net_returns.mean(),
                'net_median_return_pct': net_returns.median(),
                'net_profit_factor': profit_factor,
                'percent_trades_profitable_after_cost': (len(profits) / len(df)) * 100.0 if len(df) > 0 else 0.0,
                'estimated_fee_drag_pct': baseline_returns.mean() - net_returns.mean(),
                'return_decay_vs_zero_cost': 100.0 - (net_returns.mean() / baseline_returns.mean() * 100.0) if baseline_returns.mean() != 0 else 0
            }
            scenarios.append(scenario)
            
    metrics['scenarios'] = scenarios
    return metrics

def compute_whipsaw_metrics(df, whipsaw_days=10):
    """Compute metrics for trades that quickly reverse and hit a loss."""
    metrics = {}
    if df is None or df.empty or 'return_pct' not in df.columns or 'holding_days' not in df.columns:
        return metrics
        
    is_whipsaw = (df['return_pct'] < 0) & (df['holding_days'] <= whipsaw_days)
    whipsaw_trades = df[is_whipsaw]
    non_whipsaw_trades = df[~is_whipsaw]
    
    metrics['whipsaw_trade_count'] = len(whipsaw_trades)
    metrics['whipsaw_rate_pct'] = (len(whipsaw_trades) / len(df)) * 100.0 if len(df) > 0 else 0.0
    
    metrics['avg_return_whipsaw_trades'] = whipsaw_trades['return_pct'].mean() if len(whipsaw_trades) > 0 else 0.0
    metrics['avg_return_non_whipsaw_trades'] = non_whipsaw_trades['return_pct'].mean() if len(non_whipsaw_trades) > 0 else 0.0
    
    return metrics

def compute_exit_reason_breakdown(df):
    """Breakdown performance by exit reason."""
    metrics = {}
    if df is None or df.empty or 'exit_reason' not in df.columns or 'return_pct' not in df.columns:
        return metrics
        
    grouped = df.groupby('exit_reason')
    
    breakdown = {}
    for name, group in grouped:
        breakdown[name] = {
            'count': len(group),
            'avg_return_pct': group['return_pct'].mean(),
            'median_holding_days': group['holding_days'].median() if 'holding_days' in group.columns else None
        }
        
    metrics['exit_reason_breakdown'] = breakdown
    return metrics

def summarize_backtest_metrics(df, initial_capital=None):
    """Orchestrate all metric computations and return a nested dict."""
    norm_df, warnings = normalize_trade_log(df)
    
    summary = {
        'warnings': warnings,
        'basic': compute_basic_metrics(norm_df),
        'turnover': compute_turnover_metrics(norm_df, initial_capital),
        'cost_sensitivity': compute_cost_sensitivity(norm_df),
        'whipsaw': compute_whipsaw_metrics(norm_df),
        'exit_reasons': compute_exit_reason_breakdown(norm_df)
    }
    return summary

def write_metrics_report(metrics, output_path):
    """Format and write the metrics summary to a markdown report."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("# Standardized Backtest Metrics Report\n")
        f.write(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        if metrics.get('warnings'):
            f.write("## Warnings\n")
            for w in metrics['warnings']:
                f.write(f"- {w}\n")
            f.write("\n")
            
        b = metrics.get('basic', {})
        f.write("## Basic Performance\n")
        f.write(f"- **Trade Count:** {b.get('trade_count', 0)}\n")
        f.write(f"- **Unique Symbols:** {b.get('unique_symbols', 0)}\n")
        f.write(f"- **Win Rate:** {b.get('win_rate_pct', 0):.2f}%\n")
        f.write(f"- **Avg Return:** {b.get('avg_return_pct', 0):.2f}%\n")
        f.write(f"- **Median Return:** {b.get('median_return_pct', 0):.2f}%\n")
        f.write(f"- **Gross Profit:** {b.get('gross_profit', 0):.2f}%\n")
        f.write(f"- **Gross Loss:** {b.get('gross_loss', 0):.2f}%\n")
        f.write(f"- **Profit Factor:** {b.get('profit_factor', 0):.2f}\n")
        f.write(f"- **Avg Holding Days:** {b.get('avg_holding_days', 0):.1f}\n")
        f.write(f"- **Median Holding Days:** {b.get('median_holding_days', 0):.1f}\n")
        f.write(f"- **Max Holding Days:** {b.get('max_holding_days', 0)}\n")
        f.write(f"- **Avg Holding Days (Winners):** {b.get('avg_holding_days_winners', 0):.1f}\n")
        f.write(f"- **Avg Holding Days (Losers):** {b.get('avg_holding_days_losers', 0):.1f}\n\n")

        t = metrics.get('turnover', {})
        f.write("## Turnover & Frequency\n")
        f.write(f"- **Avg Trades Per Symbol:** {t.get('average_trades_per_symbol', 0):.2f}\n")
        f.write(f"- **Estimated Turnover Ratio:** {t.get('estimated_turnover_ratio') or 'N/A'}\n")
        f.write(f"- **Annualized Trade Count:** {t.get('annualized_trade_count') or 'N/A'}\n\n")
        
        w = metrics.get('whipsaw', {})
        f.write("## Whipsaw Analysis (<= 10 days holding & loss)\n")
        f.write(f"- **Whipsaw Trade Count:** {w.get('whipsaw_trade_count', 0)}\n")
        f.write(f"- **Whipsaw Rate:** {w.get('whipsaw_rate_pct', 0):.2f}%\n")
        f.write(f"- **Avg Return (Whipsaw):** {w.get('avg_return_whipsaw_trades', 0):.2f}%\n")
        f.write(f"- **Avg Return (Non-Whipsaw):** {w.get('avg_return_non_whipsaw_trades', 0):.2f}%\n\n")
        
        er = metrics.get('exit_reasons', {}).get('exit_reason_breakdown', {})
        f.write("## Exit Reason Breakdown\n")
        if er:
            f.write("| Exit Reason | Count | Avg Return % | Median Holding Days |\n")
            f.write("|---|---|---|---|\n")
            for reason, data in er.items():
                f.write(f"| {reason} | {data['count']} | {data['avg_return_pct']:.2f}% | {data['median_holding_days']} |\n")
        else:
            f.write("No exit reason data available.\n")
        f.write("\n")
            
        cs = metrics.get('cost_sensitivity', {}).get('scenarios', [])
        f.write("## Cost Sensitivity Scenarios (Round Trip)\n")
        if cs:
            f.write("| Cost (bps) | Slippage (bps) | Net Avg Return % | Net Profit Factor | Profitable Trades % | Return Decay % |\n")
            f.write("|---|---|---|---|---|---|\n")
            for s in cs:
                f.write(f"| {s['cost_bps']} | {s['slippage_bps']} | {s['net_avg_return_pct']:.2f}% | {s['net_profit_factor']:.2f} | {s['percent_trades_profitable_after_cost']:.2f}% | {s['return_decay_vs_zero_cost']:.2f}% |\n")
        else:
            f.write("No cost sensitivity data available.\n")
            
        f.write("\n---\n")
        f.write("*Note: This report is for research and diagnostics only. It does not reflect live execution results.*\n")

if __name__ == "__main__":
    # Demo/Self-test execution
    print("Running standardized backtest metrics demo...")
    
    # Create synthetic trades
    data = {
        'ticker': ['RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'RELIANCE', 'TCS', 'ITC', 'INFY', 'HDFCBANK', 'SBI'],
        'entry_date': ['2026-01-01', '2026-01-05', '2026-01-10', '2026-01-15', '2026-02-01', '2026-02-10', '2026-02-20', '2026-03-01', '2026-03-15', '2026-04-01'],
        'exit_date': ['2026-01-10', '2026-01-08', '2026-02-15', '2026-01-20', '2026-02-05', '2026-03-10', '2026-02-25', '2026-03-05', '2026-04-15', '2026-04-03'],
        'entry_price': [2500, 3500, 1500, 1600, 2600, 3400, 400, 1550, 1650, 600],
        'exit_price': [2600, 3450, 1700, 1550, 2550, 3600, 420, 1500, 1750, 580],
        'quantity': [100, 50, 200, 150, 100, 50, 500, 200, 150, 400],
        'exit_reason': ['TrailingStop', 'HardStop', 'TakeProfit', 'HardStop', 'TrailingStop', 'TakeProfit', 'TakeProfit', 'HardStop', 'TakeProfit', 'HardStop'],
        'variant': ['baseline', 'baseline', 'baseline', 'baseline', 'baseline', 'baseline', 'baseline', 'baseline', 'baseline', 'baseline']
    }
    
    df = pd.DataFrame(data)
    
    # Save dummy trade log
    os.makedirs('reports/research_metrics', exist_ok=True)
    csv_path = 'reports/research_metrics/standardized_metrics_demo.csv'
    df.to_csv(csv_path, index=False)
    print(f"Saved synthetic trades to {csv_path}")
    
    # Run metrics
    summary = summarize_backtest_metrics(df, initial_capital=1000000)
    
    # Save report
    report_path = 'reports/research_metrics/standardized_metrics_demo_report.md'
    write_metrics_report(summary, report_path)
    print(f"Saved metrics report to {report_path}")
    
    if summary['warnings']:
        print("Warnings during processing:")
        for w in summary['warnings']:
            print(f"- {w}")
    else:
        print("Completed successfully with no warnings.")
        
    print(f"Profit Factor: {summary['basic']['profit_factor']:.2f}")
    
    # Safely extract specific scenario for print
    scenarios = summary.get('cost_sensitivity', {}).get('scenarios', [])
    specific_scenario = [s for s in scenarios if s['cost_bps'] == 20 and s['slippage_bps'] == 10]
    if specific_scenario:
        print(f"Cost Adjusted Net Profit Factor (20bps cost, 10bps slip): {specific_scenario[0]['net_profit_factor']:.2f}")
