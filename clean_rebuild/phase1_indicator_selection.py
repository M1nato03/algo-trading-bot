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

def compute_atr(df, period=14):
    high_low = df['High'] - df['Low']
    high_close = np.abs(df['High'] - df['Close'].shift())
    low_close = np.abs(df['Low'] - df['Close'].shift())
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = np.max(ranges, axis=1)
    atr = true_range.ewm(alpha=1/period, adjust=False).mean()
    return atr

def compute_rsi_wilder(close, period=14):
    delta = close.diff()
    gain = delta.where(delta > 0, 0).ewm(alpha=1/period, adjust=False).mean()
    loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/period, adjust=False).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

# 1. DOWNLOAD DATA (Strictly 2014-2019 to allow 200 SMA warmup for 2015)
print("Downloading 2014-2019 data (strict limit)...")
data = yf.download(UNIVERSE_39 + ['^NSEI'], start='2014-01-01', end='2019-12-31', progress=False)

if isinstance(data.columns, pd.MultiIndex):
    nifty = data.xs('^NSEI', level=1, axis=1).copy()
else:
    nifty = data['^NSEI'].copy()

# Step 1: NIFTY Regime
nifty['SMA200'] = nifty['Close'].rolling(200).mean()
nifty['Ret20'] = nifty['Close'].pct_change(periods=20)
nifty['Regime_Bull'] = nifty['Close'] > nifty['SMA200']
nifty['Regime_Sideways'] = nifty['Ret20'].between(-0.08, 0.08)
nifty['Sideways_Market'] = nifty['Regime_Bull'] & nifty['Regime_Sideways']

nifty_eval = nifty.loc['2015-01-01':'2019-12-31']
total_days = len(nifty_eval)
sideways_days = nifty_eval['Sideways_Market'].sum()
print(f"Total sideways days identified: {sideways_days} out of {total_days}")

# Step 2: Test Indicators
results = []
indicator_stats = {
    'Bollinger Bands': {'Signals': 0, 'Successful': 0, 'Total_Return': 0.0, 'Total_Days': 0},
    'RSI Wilder': {'Signals': 0, 'Successful': 0, 'Total_Return': 0.0, 'Total_Days': 0},
    'Z-Score': {'Signals': 0, 'Successful': 0, 'Total_Return': 0.0, 'Total_Days': 0},
    'ATR Overextension': {'Signals': 0, 'Successful': 0, 'Total_Return': 0.0, 'Total_Days': 0}
}

print(f"Evaluating {len(UNIVERSE_39)} stocks for 2015-2019...")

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
        
    df['SMA20'] = df['Close'].rolling(20).mean()
    df['STD20'] = df['Close'].rolling(20).std()
    
    # Bollinger Bands
    df['BB_Lower'] = df['SMA20'] - (2 * df['STD20'])
    df['BB_CrossUp'] = (df['Close'] > df['BB_Lower']) & (df['Close'].shift(1) <= df['BB_Lower'].shift(1))
    
    # RSI Wilder
    df['RSI'] = compute_rsi_wilder(df['Close'], 14)
    df['RSI_CrossUp'] = (df['RSI'] > 40) & (df['RSI'].shift(1) <= 40)
    
    # Z-Score
    df['ZScore'] = (df['Close'] - df['SMA20']) / df['STD20']
    df['Z_CrossUp'] = (df['ZScore'] > -1.5) & (df['ZScore'].shift(1) <= -1.5)
    
    # ATR Overextension
    df['ATR'] = compute_atr(df, 14)
    # Price drops > 1.5x ATR from prev close
    day_drop = (df['Close'].shift(1) - df['Close']) > (1.5 * df['ATR'].shift(1))
    # Next day closes higher than open
    green_day = df['Close'].shift(-1) > df['Open'].shift(-1)
    # Signal occurs on the green day's close
    df['ATR_Signal'] = day_drop.shift(1) & (df['Close'] > df['Open'])
    
    # Align NIFTY condition
    df['NIFTY_Sideways'] = nifty['Sideways_Market'].reindex(df.index).ffill()
    
    # Filter eval period
    eval_df = df.loc['2015-01-01':'2019-12-31']
    
    indicators = [
        ('Bollinger Bands', 'BB_CrossUp'),
        ('RSI Wilder', 'RSI_CrossUp'),
        ('Z-Score', 'Z_CrossUp'),
        ('ATR Overextension', 'ATR_Signal')
    ]
    
    # Pre-calculate future max Highs and Close points to check reversion
    # Standard array for faster lookups
    close_prices = eval_df['Close'].values
    high_prices = eval_df['High'].values
    sma20_vals = eval_df['SMA20'].values
    
    for ind_name, sig_col in indicators:
        # Get signal indices where NIFTY is sideways
        sig_indices = np.where((eval_df[sig_col] == True) & (eval_df['NIFTY_Sideways'] == True))[0]
        
        for idx in sig_indices:
            # We must not look beyond the end of the dataframe
            if idx >= len(eval_df) - 1:
                break
                
            entry_price = close_prices[idx]
            
            # Look forward up to 15 days
            max_lookforward = min(15, len(eval_df) - 1 - idx)
            if max_lookforward == 0:
                break
                
            successful = False
            days_held = max_lookforward
            exit_price = close_prices[idx + max_lookforward]
            
            for j in range(1, max_lookforward + 1):
                fwd_idx = idx + j
                # If high touches sliding SMA20, we successfully mean-reverted!
                if high_prices[fwd_idx] >= sma20_vals[fwd_idx]:
                    successful = True
                    days_held = j
                    # Exit exactly at SMA20 value (which acts as a limit order / target)
                    exit_price = sma20_vals[fwd_idx]
                    break
                    
            ret = (exit_price / entry_price) - 1.0
            
            indicator_stats[ind_name]['Signals'] += 1
            if successful:
                indicator_stats[ind_name]['Successful'] += 1
            indicator_stats[ind_name]['Total_Return'] += ret
            indicator_stats[ind_name]['Total_Days'] += days_held

# Generate Results Table
output_lines = []
output_lines.append("=== PHASE 1: INDICATOR SELECTION (2015-2019 STRICT) ===")
output_lines.append(f"Total sideways days identified: {sideways_days} out of {total_days}")
output_lines.append("")
output_lines.append(f"{'Indicator':20} | {'Total Signals':13} | {'Success Rate':12} | {'Avg Return':10} | {'Avg Days'}")
output_lines.append("-" * 75)

best_ind = None
best_success = -1
best_ret = -100

for ind, stats in indicator_stats.items():
    sigs = stats['Signals']
    if sigs > 0:
        succ_rate = (stats['Successful'] / sigs) * 100
        avg_ret = (stats['Total_Return'] / sigs) * 100
        avg_days = stats['Total_Days'] / sigs
    else:
        succ_rate = 0.0
        avg_ret = 0.0
        avg_days = 0.0
        
    output_lines.append(f"{ind:20} | {sigs:>13d} | {succ_rate:>11.2f}% | {avg_ret:>9.2f}% | {avg_days:.1f}")
    
    if sigs >= 30:
        if (succ_rate > best_success) or (succ_rate == best_success and avg_ret > best_ret):
            best_success = succ_rate
            best_ret = avg_ret
            best_ind = ind

output_lines.append("-" * 75)
output_lines.append("")

if best_ind:
    reason = f"Highest success rate ({best_success:.2f}%) with > 30 signals minimum threshold."
    output_lines.append(f"SELECTED INDICATOR: {best_ind} — Reason: {reason}")
else:
    output_lines.append("SELECTED INDICATOR: NONE — Reason: No indicator reached the 30 signal minimum threshold.")

final_text = "\n".join(output_lines)

# Output results
print(final_text)

with open('clean_rebuild/phase1_results.txt', 'w', encoding='utf-8') as f:
    f.write(final_text)
