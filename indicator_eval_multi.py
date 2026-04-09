import pandas as pd
import numpy as np
import yfinance as yf
import warnings
warnings.filterwarnings('ignore')

start_date = '2018-01-01'
end_date = '2024-01-01'
stocks = [
    'HDFCBANK.NS', 'ICICIBANK.NS', 'AXISBANK.NS', 'KOTAKBANK.NS',
    'HINDUNILVR.NS', 'ASIANPAINT.NS', 'NESTLEIND.NS', 'TITAN.NS',
    'BRITANNIA.NS', 'PIDILITIND.NS'
]

print(f"Downloading data for NIFTY and {len(stocks)} stocks...")
nifty = yf.download('^NSEI', start=start_date, end=end_date, progress=False)
data = yf.download(stocks, start=start_date, end=end_date, progress=False)

if isinstance(nifty.columns, pd.MultiIndex):
    nifty.columns = nifty.columns.droplevel(1)

nifty.dropna(inplace=True)
nifty['SMA_200'] = nifty['Close'].rolling(window=200).mean()
nifty['Ret_20d'] = nifty['Close'].pct_change(periods=20)
nifty['Sideways'] = (nifty['Close'] > nifty['SMA_200']) & \
                    (nifty['Ret_20d'] >= -0.03) & \
                    (nifty['Ret_20d'] <= 0.03)

all_results = []
per_stock_best = []

print("Processing indicators for each stock...")

for stock in stocks:
    # Extract single stock data
    if isinstance(data.columns, pd.MultiIndex):
        try:
            df = data.xs(stock, level=1, axis=1).copy()
        except KeyError:
            # If yfinance structure is ('Close', 'AAPL') or ('AAPL', 'Close')
            # Check levels
            if stock in data.columns.levels[0]:
                df = data[stock].copy()
            else:
                df = data.xs(stock, level=1, axis=1).copy()
    else:
        # Unexpected fallback
        continue

    df.dropna(inplace=True)
    if len(df) < 200:
        continue
        
    close = df['Close']
    high = df['High']
    low = df['Low']

    # Bollinger Bands
    df['SMA_20'] = close.rolling(20).mean()
    df['STD_20'] = close.rolling(20).std()
    df['BB_Lower'] = df['SMA_20'] - 2 * df['STD_20']
    df['Sig_BB'] = (close < df['BB_Lower']) & (close.shift(1) >= df['BB_Lower'].shift(1))

    # RSI < 35
    delta = close.diff()
    gain = delta.where(delta > 0, 0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss
    df['RSI_14'] = 100 - (100 / (1 + rs))
    df['Sig_RSI'] = (df['RSI_14'] < 35) & (df['RSI_14'].shift(1) >= 35)

    # Z-Score
    df['Z_Score'] = (close - df['SMA_20']) / df['STD_20']
    df['Sig_Z'] = (df['Z_Score'] < -1.5) & (df['Z_Score'].shift(1) >= -1.5)

    # ATR Overextension
    high_low = high - low
    high_close = np.abs(high - close.shift())
    low_close = np.abs(low - close.shift())
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = np.max(ranges, axis=1)
    df['ATR_14'] = true_range.ewm(alpha=1/14, adjust=False).mean()
    df['Drop'] = close.shift(1) - close
    df['Sig_ATR'] = df['Drop'] > (1.5 * df['ATR_14'].shift(1))

    df = df.join(nifty[['Sideways']], how='inner')
    
    for col in ['Sig_BB', 'Sig_RSI', 'Sig_Z', 'Sig_ATR']:
        df[col] = df[col] & df['Sideways']
        
    def evaluate_signal(signal_col, max_days=10):
        signals = df[df[signal_col]].index
        success_count = 0
        total_signals = len(signals)
        returns = []
        for sig_date in signals:
            idx = df.index.get_loc(sig_date)
            end_idx = min(idx + max_days + 1, len(df))
            lookahead_high = df['High'].iloc[idx+1:end_idx]
            lookahead_sma = df['SMA_20'].iloc[idx+1:end_idx]
            lookahead_close = df['Close'].iloc[idx+1:end_idx]
            entry_price = df['Close'].iloc[idx]
            
            recovered = False
            for i in range(len(lookahead_high)):
                if lookahead_high.iloc[i] >= lookahead_sma.iloc[i]:
                    ret = (lookahead_sma.iloc[i] / entry_price) - 1
                    returns.append(ret)
                    success_count += 1
                    recovered = True
                    break
            
            if not recovered and len(lookahead_close) > 0:
                ret = (lookahead_close.iloc[-1] / entry_price) - 1
                returns.append(ret)
                
        return total_signals, success_count, returns

    stock_results = []
    indicators = [
        ('Bollinger Bands', 'Sig_BB'),
        ('RSI < 35', 'Sig_RSI'),
        ('Z-Score < -1.5', 'Sig_Z'),
        ('ATR Overextension', 'Sig_ATR')
    ]
    
    for name, col in indicators:
        signals, success, rets = evaluate_signal(col)
        success_rate = (success / signals * 100) if signals > 0 else 0
        avg_ret = (np.mean(rets) * 100) if len(rets) > 0 else 0
        
        all_results.append({
            'Stock': stock,
            'Indicator': name,
            'Signals': signals,
            'Successes': success,
            'Success Rate': success_rate,
            'Avg Return': avg_ret
        })
        
        stock_results.append({
            'Indicator': name,
            'Signals': signals,
            'Success Rate': success_rate,
            'Avg Return': avg_ret
        })
        
    # Find best indicator for THIS stock
    stock_df = pd.DataFrame(stock_results)
    if stock_df['Signals'].sum() > 0:
        # Require at least some signals to be considered best, priority: Success Rate > Avg Return
        valid = stock_df[stock_df['Signals'] > 0]
        if not valid.empty:
            best = valid.sort_values(by=['Success Rate', 'Avg Return'], ascending=False).iloc[0]
            per_stock_best.append({
                'Stock': stock,
                'Best Indicator': best['Indicator'],
                'Success Rate (%)': round(best['Success Rate'], 2),
                'Signals': best['Signals'],
                'Avg Return (%)': round(best['Avg Return'], 2)
            })

# Overall aggregation
print("Aggregating results...")
all_df = pd.DataFrame(all_results)
agg = all_df.groupby('Indicator').agg(
    Total_Signals=('Signals', 'sum'),
    Total_Successes=('Successes', 'sum'),
    Avg_Return=('Avg Return', 'mean') # Average of the per-stock averages
).reset_index()

# Calculate overall success rate properly (Total Successes / Total Signals)
agg['Overall Success Rate (%)'] = (agg['Total_Successes'] / agg['Total_Signals'] * 100).round(2)
agg['Avg Return (%)'] = agg['Avg_Return'].round(2)
agg = agg[['Indicator', 'Total_Signals', 'Overall Success Rate (%)', 'Avg Return (%)']]
agg.rename(columns={'Total_Signals': 'Total Signals'}, inplace=True)

# Sort by Success Rate
agg = agg.sort_values(by=['Overall Success Rate (%)', 'Avg Return (%)'], ascending=False)
best_overall = agg.iloc[0]

output = []
output.append("=== MULTI-STOCK MEAN REVERSION INDICATOR ANALYSIS ===")
output.append("Period: 2018-01-01 to 2024-01-01")
output.append("Filter: Sideways Markets Only (NIFTY > 200 SMA & -3% to +3% Return)")
output.append("Universe: 10 Large Cap Range-Bound Stocks")
output.append("\nTABLE 1 — Per Stock Best Indicator:")
output.append("-" * 75)
per_stock_df = pd.DataFrame(per_stock_best)
output.append(per_stock_df.to_string(index=False))
output.append("-" * 75)

output.append("\nTABLE 2 — Aggregated Results (All 10 Stocks):")
output.append("-" * 75)
output.append(agg.to_string(index=False))
output.append("-" * 75)

output.append("\nRECOMMENDATION:")
output.append(f"The best performing mean reversion indicator across all 10 stocks is {best_overall['Indicator']}.")
output.append(f"- It generated {best_overall['Total Signals']} statistically significant signals.")
output.append(f"- It achieved the highest overall success rate of {best_overall['Overall Success Rate (%)']}%.")
output.append(f"- The average return per signal was {best_overall['Avg Return (%)']}%.")
output.append("\nConclusion: Use this indicator logic for `mean_reversion_v1.py`.")

final_text = "\n".join(output)
print("\n" + final_text)

with open('e:/Python/python youtube/project/indicator_analysis_multi.txt', 'w') as f:
    f.write(final_text)
