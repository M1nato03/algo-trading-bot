import yfinance as yf
import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

UNIVERSE = [
    'HDFCBANK.NS', 'ICICIBANK.NS', 'AXISBANK.NS', 'KOTAKBANK.NS',
    'HINDUNILVR.NS', 'ASIANPAINT.NS', 'NESTLEIND.NS', 'TITAN.NS',
    'BRITANNIA.NS', 'PIDILITIND.NS', 'RELIANCE.NS', 'TCS.NS', 'INFY.NS',
    'WIPRO.NS', 'HCLTECH.NS', 'TECHM.NS', 'LTIM.NS', 'BAJFINANCE.NS',
    'BAJAJFINSV.NS', 'SBIN.NS', 'INDUSINDBK.NS', 'MARUTI.NS', 'M&M.NS',
    'HEROMOTOCO.NS', 'BAJAJ-AUTO.NS', 'EICHERMOT.NS', 'TATAMOTORS.NS',
    'SUNPHARMA.NS', 'DRREDDY.NS', 'CIPLA.NS', 'DIVISLAB.NS', 'ULTRACEMCO.NS',
    'LT.NS', 'POWERGRID.NS', 'NTPC.NS', 'ONGC.NS', 'COALINDIA.NS',
    'JSWSTEEL.NS', 'TATASTEEL.NS'
]

START_DATE = '2018-01-01'
END_DATE = '2024-01-01'

print("Downloading data...")
# Filter out TATAMOTORS.NS if it causes issues, but we'll try to download all
data = yf.download(UNIVERSE, start=START_DATE, end=END_DATE, progress=False)

results = []

print("Analyzing stocks...")
for stock in UNIVERSE:
    try:
        if isinstance(data.columns, pd.MultiIndex):
            df = data.xs(stock, level=1, axis=1).copy()
        else:
            df = data[[stock]].copy()
            df.columns = ['Close'] # Hack if single column
            
        df.dropna(subset=['Close'], inplace=True)
        if len(df) < 500:
            continue
            
        close = df['Close']
        
        # 1. Hurst Exponent Approx (Variance Ratio)
        # H = log(std(ret10) / std(ret1)) / log(10)
        ret1 = close.pct_change(1).dropna()
        ret10 = close.pct_change(10).dropna()
        
        std1 = ret1.std()
        std10 = ret10.std()
        
        if std1 > 0:
            hurst = np.log10(std10 / std1) / np.log10(10)
        else:
            hurst = np.nan
            
        # 2. Autocorrelation (lag=1)
        autocorr = ret1.autocorr(lag=1)
        
        # Classification
        if hurst < 0.48 and autocorr < 0:
            classification = "Strong Mean Reverting"
        elif hurst < 0.50:
            classification = "Mean Reverting"
        elif hurst > 0.55 and autocorr > 0:
            classification = "Strong Trending"
        elif hurst > 0.50:
            classification = "Trending"
        else:
            classification = "Random Walk"
            
        results.append({
            'Stock': stock,
            'Hurst': round(hurst, 4),
            'Autocorrelation': round(autocorr, 4),
            'Classification': classification
        })
    except Exception as e:
        print(f"Skipping {stock} due to error: {e}")

df_res = pd.DataFrame(results)
# Sort by most mean-reverting (lowest Hurst)
df_res = df_res.sort_values(by=['Hurst', 'Autocorrelation'], ascending=[True, True])

top_15 = df_res.head(15)['Stock'].tolist()

output = []
output.append("=== RANGE-BOUND vs TRENDING STOCK ANALYSIS ===")
output.append(f"Period: {START_DATE} to {END_DATE}")
output.append("Metrics:")
output.append("1. Hurst Exponent (H < 0.5 = Mean Reverting, H > 0.5 = Trending)")
output.append("2. Autocorrelation lag-1 (Negative = Mean Reverting)")
output.append("-" * 80)

# Format the table nicely
# Convert dataframe to string with left alignment
table_str = df_res.to_string(index=False, justify='right')
output.append(table_str)

output.append("-" * 80)
output.append("\nRECOMMENDATION:")
output.append("The TOP 15 most mean-reverting stocks based on Hurst Exponent and Autocorrelation are:")
for i, s in enumerate(top_15, 1):
    row = df_res[df_res['Stock'] == s].iloc[0]
    output.append(f"{i:2d}. {s:15} (Hurst: {row['Hurst']:.4f}, AutoCorr: {row['Autocorrelation']:.4f})")
output.append("\nWe should build mean_reversion_v3.py using ONLY these 15 highly mean-reverting stocks.")

final_text = "\n".join(output)
print(final_text)

with open('mean_reversion_stock_selection.txt', 'w', encoding='utf-8') as f:
    f.write(final_text)
