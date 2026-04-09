import pandas as pd
import numpy as np
import yfinance as yf
import warnings
warnings.filterwarnings('ignore')

# 1. Download Data
start_date = '2018-01-01'
end_date = '2024-01-01'

print("Downloading data...")
nifty = yf.download('^NSEI', start=start_date, end=end_date, progress=False)
hdfc = yf.download('HDFCBANK.NS', start=start_date, end=end_date, progress=False)

# Fix multi-level columns if present (yfinance v0.2+)
if isinstance(nifty.columns, pd.MultiIndex):
    nifty.columns = nifty.columns.droplevel(1)
if isinstance(hdfc.columns, pd.MultiIndex):
    hdfc.columns = hdfc.columns.droplevel(1)

nifty.dropna(inplace=True)
hdfc.dropna(inplace=True)

# 2. Calculate NIFTY conditions (Sideways Market)
nifty['SMA_200'] = nifty['Close'].rolling(window=200).mean()
nifty['Ret_20d'] = nifty['Close'].pct_change(periods=20)

nifty['Sideways'] = (nifty['Close'] > nifty['SMA_200']) & \
                    (nifty['Ret_20d'] >= -0.03) & \
                    (nifty['Ret_20d'] <= 0.03)

# 3. Calculate HDFC Indicators
close = hdfc['Close']
high = hdfc['High']
low = hdfc['Low']

# A: Bollinger Bands
hdfc['SMA_20'] = close.rolling(20).mean()
hdfc['STD_20'] = close.rolling(20).std()
hdfc['BB_Lower'] = hdfc['SMA_20'] - 2 * hdfc['STD_20']
# Crosses below lower band
hdfc['Sig_BB'] = (close < hdfc['BB_Lower']) & (close.shift(1) >= hdfc['BB_Lower'].shift(1))

# B: RSI (Pure Pandas)
delta = close.diff()
gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
# Use exponential moving average for Wilder's style RSI
gain = delta.where(delta > 0, 0).ewm(alpha=1/14, adjust=False).mean()
loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/14, adjust=False).mean()
rs = gain / loss
hdfc['RSI_14'] = 100 - (100 / (1 + rs))
hdfc['Sig_RSI'] = (hdfc['RSI_14'] < 35) & (hdfc['RSI_14'].shift(1) >= 35)

# C: Z-Score
hdfc['Z_Score'] = (close - hdfc['SMA_20']) / hdfc['STD_20']
hdfc['Sig_Z'] = (hdfc['Z_Score'] < -1.5) & (hdfc['Z_Score'].shift(1) >= -1.5)

# D: ATR Overextension (Pure Pandas)
high_low = high - low
high_close = np.abs(high - close.shift())
low_close = np.abs(low - close.shift())
ranges = pd.concat([high_low, high_close, low_close], axis=1)
true_range = np.max(ranges, axis=1)
hdfc['ATR_14'] = true_range.ewm(alpha=1/14, adjust=False).mean()
hdfc['Drop'] = close.shift(1) - close
hdfc['Sig_ATR'] = hdfc['Drop'] > (1.5 * hdfc['ATR_14'].shift(1))

# Align HDFC with NIFTY sideways days
hdfc = hdfc.join(nifty[['Sideways']], how='inner')

# Only keep signals on Sideways days
for col in ['Sig_BB', 'Sig_RSI', 'Sig_Z', 'Sig_ATR']:
    hdfc[col] = hdfc[col] & hdfc['Sideways']

# 4. Evaluate Signals
def evaluate_signal(signal_col, max_days=10):
    signals = hdfc[hdfc[signal_col]].index
    
    success_count = 0
    total_signals = len(signals)
    days_to_recover = []
    returns = []
    
    for sig_date in signals:
        idx = hdfc.index.get_loc(sig_date)
        
        # Look ahead up to max_days
        end_idx = min(idx + max_days + 1, len(hdfc))
        lookahead_high = hdfc['High'].iloc[idx+1:end_idx]
        lookahead_sma = hdfc['SMA_20'].iloc[idx+1:end_idx]
        lookahead_close = hdfc['Close'].iloc[idx+1:end_idx]
        
        entry_price = hdfc['Close'].iloc[idx]
        
        recovered = False
        for i in range(len(lookahead_high)):
            if lookahead_high.iloc[i] >= lookahead_sma.iloc[i]:
                recovery_price = lookahead_sma.iloc[i]
                ret = (recovery_price / entry_price) - 1
                returns.append(ret)
                days_to_recover.append(i + 1)
                success_count += 1
                recovered = True
                break
        
        if not recovered:
            if len(lookahead_close) > 0:
                ret = (lookahead_close.iloc[-1] / entry_price) - 1
                returns.append(ret)
                # For non-recovered, we don't skew the 'avg days' to recover, 
                # so we don't append to days_to_recover
            
    success_rate = (success_count / total_signals * 100) if total_signals > 0 else 0
    avg_days = np.mean(days_to_recover) if len(days_to_recover) > 0 else 0
    avg_ret = (np.mean(returns) * 100) if len(returns) > 0 else 0
    
    return total_signals, success_rate, avg_days, avg_ret

results = []
indicators = [
    ('Bollinger Bands', 'Sig_BB'),
    ('RSI < 35', 'Sig_RSI'),
    ('Z-Score < -1.5', 'Sig_Z'),
    ('ATR Overextension', 'Sig_ATR')
]

for name, col in indicators:
    signals, success_rate, avg_days, avg_ret = evaluate_signal(col)
    results.append({
        'Indicator': name, 
        'Signals': signals, 
        'Success Rate (%)': round(success_rate, 2), 
        'Avg Days': round(avg_days, 2), 
        'Avg Return (%)': round(avg_ret, 2)
    })

res_df = pd.DataFrame(results)

# 5. Determine best indicator based on Success Rate and Return
best = res_df.sort_values(by=['Success Rate (%)', 'Avg Return (%)'], ascending=False).iloc[0]

output = []
output.append("=== MEAN REVERSION INDICATOR ANALYSIS ===")
output.append("Stock: HDFCBANK.NS")
output.append("Period: 2018-01-01 to 2024-01-01 (Sideways Markets Only)")
output.append(f"Total Sideways Days Identified: {hdfc['Sideways'].sum()}")
output.append("-" * 70)
output.append(res_df.to_string(index=False))
output.append("-" * 70)
output.append("\nRECOMMENDATION:")
output.append(f"The best indicator for predicting short-term mean reversion on HDFCBANK during sideways markets is {best['Indicator']}.")
output.append("Reasoning:")
output.append(f"- Generated {best['Signals']} signals.")
output.append(f"- Highest Success Rate: {best['Success Rate (%)']}% of trades successfully reverted to the 20-day SMA within 10 days.")
output.append(f"- Fast Recovery: On average, winning trades hit the target in {best['Avg Days']} days.")
output.append(f"- Profitability: The average return per signal was {best['Avg Return (%)']}% (including both wins and losses).")

final_text = "\n".join(output)
print(final_text)

with open('indicator_analysis.txt', 'w') as f:
    f.write(final_text)

print("\nOutput saved to indicator_analysis.txt")
