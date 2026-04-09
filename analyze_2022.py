import yfinance as yf
import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

UNIVERSE_V3 = [
    'POWERGRID.NS', 'KOTAKBANK.NS', 'HEROMOTOCO.NS', 'MARUTI.NS',
    'NESTLEIND.NS', 'HINDUNILVR.NS', 'ICICIBANK.NS', 'ONGC.NS',
    'HDFCBANK.NS', 'TECHM.NS', 'HCLTECH.NS', 'INFY.NS', 'TCS.NS',
    'ASIANPAINT.NS', 'ULTRACEMCO.NS'
]

print("Downloading data...")
# Fetch from 2021 to compute 200-day SMA for NIFTY
data = yf.download(UNIVERSE_V3 + ['^NSEI'], start='2021-01-01', end='2023-01-31', progress=False)

if isinstance(data.columns, pd.MultiIndex):
    nifty_df = data.xs('^NSEI', level=1, axis=1).copy()
else:
    nifty_df = data['^NSEI'].copy()

nifty_df.dropna(inplace=True)
nifty_df['SMA200'] = nifty_df['Close'].rolling(200).mean()

results = []

for stock in UNIVERSE_V3:
    if isinstance(data.columns, pd.MultiIndex):
        df = data.xs(stock, level=1, axis=1).copy()
    else:
        df = data[stock].copy()
    
    df.dropna(subset=['Close'], inplace=True)
    if len(df) < 50:
        continue
        
    close = df['Close']
    
    # Calculate Wilder's RSI (14)
    delta = close.diff()
    gain = delta.where(delta > 0, 0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    
    # Forward 15-day return
    # shift(-15) brings the future price back to the current day
    fwd_ret_print = (close.shift(-15) / close) - 1
    
    df_eval = pd.DataFrame({
        'Close': close,
        'RSI': rsi,
        'Fwd15_Ret': fwd_ret_print
    })
    
    # Align NIFTY regime
    # Reindex NIFTY SMA to match stock dates
    nifty_aligned = nifty_df.reindex(df_eval.index)
    df_eval['NIFTY_Close'] = nifty_aligned['Close']
    df_eval['NIFTY_SMA200'] = nifty_aligned['SMA200']
    df_eval['Regime_Bull'] = df_eval['NIFTY_Close'] > df_eval['NIFTY_SMA200']
    
    # Filter only 2022 dates
    df_2022 = df_eval.loc['2022-01-01':'2022-12-31'].copy()
    
    # Signal: RSI drops below 40
    # To avoid counting the same multi-day dip multiple times, we just take the exact crossover day
    cross_down = (df_2022['RSI'] < 40) & (df_2022['RSI'].shift(1) >= 40)
    
    signals = df_2022[cross_down]
    
    if len(signals) > 0:
        avg_ret = signals['Fwd15_Ret'].mean()
        bull_count = signals['Regime_Bull'].sum()
        bear_count = len(signals) - bull_count
        regime_str = f"{int(bull_count)} Above / {int(bear_count)} Below"
        
        results.append({
            'Stock': stock,
            'Signals': len(signals),
            'Avg15D_Return': avg_ret * 100,
            'NIFTY_Regime': regime_str
        })
    else:
        results.append({
            'Stock': stock,
            'Signals': 0,
            'Avg15D_Return': 0.0,
            'NIFTY_Regime': "N/A"
        })

df_res = pd.DataFrame(results)

output_lines = []
output_lines.append("\n=== 2022 MEAN REVERSION DIAGNOSTIC ===")
output_lines.append("Event: RSI(14) crosses below 40")
output_lines.append("Period: 2022-01-01 to 2022-12-31")
output_lines.append(f"{'Stock':15} | {'Signals(RSI<40)':15} | {'Avg 15D Return':15} | {'NIFTY Regime (At Signal)'}")
output_lines.append("-" * 75)

for idx, row in df_res.iterrows():
    if row['Signals'] > 0:
        output_lines.append(f"{row['Stock']:15} | {row['Signals']:>15d} | {row['Avg15D_Return']:>13.2f}% | {row['NIFTY_Regime']}")
    else:
        output_lines.append(f"{row['Stock']:15} | {row['Signals']:>15d} | {'N/A':>14} | {row['NIFTY_Regime']}")

tot_signals = df_res['Signals'].sum()
avg_return_all = df_res.loc[df_res['Signals'] > 0, 'Avg15D_Return'].mean()

output_lines.append("-" * 75)
output_lines.append(f"TOTAL SIGNALS : {tot_signals}")
output_lines.append(f"AVG FWD RETURN: {avg_return_all:.2f}% (Average across all signal events)")

final_text = "\n".join(output_lines)

# Print to console
print(final_text)

# Save to file
with open('2022_diagnostic.txt', 'w', encoding='utf-8') as f:
    f.write(final_text)
