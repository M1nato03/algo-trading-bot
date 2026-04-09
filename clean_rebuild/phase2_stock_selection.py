import yfinance as yf
import pandas as pd
import numpy as np
import warnings

warnings.filterwarnings('ignore')

UNIVERSE_39 = [
    'HDFCBANK.NS', 'ICICIBANK.NS', 'AXISBANK.NS', 'KOTAKBANK.NS',
    'HINDUNILVR.NS', 'ASIANPAINT.NS', 'NESTLEIND.NS', 'TITAN.NS',
    'BRITANNIA.NS', 'PIDILITIND.NS', 'RELIANCE.NS', 'TCS.NS',
    'INFY.NS', 'WIPRO.NS', 'HCLTECH.NS', 'TECHM.NS', 'LTIM.NS',
    'BAJFINANCE.NS', 'BAJAJFINSV.NS', 'SBIN.NS', 'INDUSINDBK.NS',
    'MARUTI.NS', 'M&M.NS', 'HEROMOTOCO.NS', 'BAJAJ-AUTO.NS',
    'EICHERMOT.NS', 'SUNPHARMA.NS', 'DRREDDY.NS', 'CIPLA.NS',
    'DIVISLAB.NS', 'ULTRACEMCO.NS', 'LT.NS', 'POWERGRID.NS',
    'NTPC.NS', 'ONGC.NS', 'COALINDIA.NS', 'JSWSTEEL.NS', 'TATASTEEL.NS'
]

def compute_rsi_wilder(close, period=14):
    delta = close.diff()
    gain = delta.where(delta > 0, 0).ewm(alpha=1/period, adjust=False).mean()
    loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/period, adjust=False).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

print("Downloading 2014-2019 data (strict limit)...")
data = yf.download(UNIVERSE_39 + ['^NSEI'], start='2014-01-01', end='2019-12-31', progress=False)

if isinstance(data.columns, pd.MultiIndex):
    nifty = data.xs('^NSEI', level=1, axis=1).copy()
else:
    nifty = data['^NSEI'].copy()

# NIFTY Regime
nifty['SMA200'] = nifty['Close'].rolling(200).mean()
nifty['Ret20'] = nifty['Close'].pct_change(periods=20)
nifty['Regime_Bull'] = nifty['Close'] > nifty['SMA200']
nifty['Regime_Sideways'] = nifty['Ret20'].between(-0.08, 0.08)
nifty['Sideways_Market'] = nifty['Regime_Bull'] & nifty['Regime_Sideways']

stock_results = []

for stock in UNIVERSE_39:
    try:
        if isinstance(data.columns, pd.MultiIndex):
            df = data.xs(stock, level=1, axis=1).copy()
        else:
            df = data[stock].copy()
    except KeyError:
        continue
        
    df.dropna(subset=['Close'], inplace=True)
    if len(df) < 200:
        continue
        
    # Strictly 2015-2019 for Hurst and Autocorr
    eval_df = df.loc['2015-01-01':'2019-12-31'].copy()
    if len(eval_df) < 100:
        continue
        
    # --- Step 1 & 2: Hurst & Autocorrelation ---
    returns_1 = eval_df['Close'].pct_change().dropna()
    returns_10 = eval_df['Close'].pct_change(periods=10).dropna()
    
    std_1 = returns_1.std()
    std_10 = returns_10.std()
    
    # Hurst Exponent (Variance ratio method)
    if std_1 > 0 and std_10 > 0:
        hurst = np.log(std_10 / std_1) / np.log(10)
    else:
        hurst = 1.0 # Invalid
        
    # Lag-1 Autocorrelation
    autocorr = returns_1.autocorr(lag=1)
    
    # --- Step 3: RSI Signal Quality ---
    # We use full df (from 2014) to compute indicators so they're warm by Jan 1, 2015
    df['SMA20'] = df['Close'].rolling(20).mean()
    df['RSI'] = compute_rsi_wilder(df['Close'], 14)
    # Signal: RSI across up through 40
    df['RSI_CrossUp'] = (df['RSI'] >= 40) & (df['RSI'].shift(1) < 40)
    df['NIFTY_Sideways'] = nifty['Sideways_Market'].reindex(df.index).ffill()
    
    signal_eval = df.loc['2015-01-01':'2019-12-31']
    
    # Pre-calc to check success efficiently
    close_prices = signal_eval['Close'].values
    high_prices = signal_eval['High'].values
    sma20_vals = signal_eval['SMA20'].values
    
    sig_indices = np.where((signal_eval['RSI_CrossUp'] == True) & (signal_eval['NIFTY_Sideways'] == True))[0]
    
    num_signals = 0
    num_success = 0
    
    for idx in sig_indices:
        if idx >= len(signal_eval) - 1:
            continue
            
        max_lookforward = min(15, len(signal_eval) - 1 - idx)
        if max_lookforward == 0:
            continue
            
        num_signals += 1
        successful = False
        
        for j in range(1, max_lookforward + 1):
            fwd_idx = idx + j
            if high_prices[fwd_idx] >= sma20_vals[fwd_idx]:
                successful = True
                break
                
        if successful:
            num_success += 1
            
    success_rate = (num_success / num_signals * 100) if num_signals > 0 else 0.0
    
    # --- Step 4: Scoring ---
    hurst_score = (0.5 - hurst) * 100
    if hurst_score < 0:
        hurst_score = 0 # trending
        
    score = (0.5 * hurst_score) + (0.5 * success_rate)
    
    # Collect results
    stock_results.append({
        'Stock': stock,
        'Hurst': hurst,
        'AutoCorr': autocorr,
        'Signals': num_signals,
        'Success Rate': success_rate,
        'Score': score
    })

res_df = pd.DataFrame(stock_results)

# Filter Criteria
# - H < 0.50 (mean-reverting)
# - Negative autocorrelation
# - Minimum 3 RSI signals
# - RSI success rate > 80%

filtered_df = res_df[
    (res_df['Hurst'] < 0.50) & 
    (res_df['AutoCorr'] < 0) & 
    (res_df['Signals'] >= 3) & 
    (res_df['Success Rate'] > 80.0)
].copy()

# Sort by Score descending
filtered_df.sort_values(by='Score', ascending=False, inplace=True)
filtered_df.reset_index(drop=True, inplace=True)

# Select top 10
top_10 = filtered_df.head(10)

output_lines = []
output_lines.append("=== PHASE 2: STOCK SELECTION (2015-2019 STRICT) ===")
output_lines.append("")
output_lines.append(f"{'Rank':4} | {'Stock':15} | {'Hurst':6} | {'AutoCorr':8} | {'Signals':8} | {'Success%':8} | {'Score':6}")
output_lines.append("-" * 75)

for idx, row in filtered_df.iterrows():
    if idx < 10:
        output_lines.append(f"{(idx+1):<4d} | {row['Stock']:15} | {row['Hurst']:.4f} | {row['AutoCorr']:>8.4f} | {row['Signals']:>8d} | {row['Success Rate']:>7.2f}% | {row['Score']:>6.2f}")
    
output_lines.append("-" * 75)

selected_stocks = top_10['Stock'].tolist()
output_lines.append(f"\nSELECTED UNIVERSE: {selected_stocks}")

final_text = "\n".join(output_lines)
print(final_text)

with open('clean_rebuild/phase2_results.txt', 'w', encoding='utf-8') as f:
    f.write(final_text)
