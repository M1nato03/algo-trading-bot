import yfinance as yf
import pandas as pd
import sys

# Download NIFTY data
df = yf.download('^NSEI', start='2014-01-01', end='2025-01-01', progress=False)

if hasattr(df.columns, 'droplevel'):
    try:
        df.columns = df.columns.droplevel('Ticker')
    except Exception:
        df.columns = df.columns.droplevel(-1)

df.dropna(inplace=True)

# Resample to Weekly (Friday close)
df_weekly = df.resample('W-FRI').last()
df_weekly.dropna(inplace=True)

# Calculate indicators on WEEKLY data
df_weekly['SMA_200_W'] = df_weekly['Close'].rolling(window=200).mean() # 200 weeks is ~4 years
# Wait, user said "weekly EMA-50 crossover - calculate regime on weekly NIFTY close instead of daily."
# A 50-week EMA is ~1 year. A 200-week SMA is ~4 years. 
# Did they mean use the actual 50-day and 200-day values but only check once a week?
# "calculate regime on weekly NIFTY close" -> Usually means checking the Daily EMA-50 but doing the check on Friday Close.
# Let's calculate Daily EMA-50 and SMA-200, then resample to weekly to check crossovers.
df['SMA_200'] = df['Close'].rolling(window=200).mean()
df['EMA_50'] = df['Close'].ewm(span=50, adjust=False).mean()

# Now resample daily df to weekly
df_w = df.resample('W-FRI').last()
df_w = df_w.loc['2015-01-01':'2024-12-31']

# Calculate regimes
df_w['Regime_SMA200'] = (df_w['Close'] > df_w['SMA_200']).astype(int)
df_w['Regime_EMA50'] = (df_w['Close'] > df_w['EMA_50']).astype(int)

# Detect crossovers
df_w['Cross_SMA200'] = df_w['Regime_SMA200'].diff().abs()
df_w['Cross_EMA50'] = df_w['Regime_EMA50'].diff().abs()
df_w.fillna(0, inplace=True)

df_w['Year'] = df_w.index.year
yearly_cross = df_w.groupby('Year')[['Cross_SMA200', 'Cross_EMA50']].sum().astype(int)

with open('whipsaw_weekly_results.md', 'w', encoding='utf-8') as f:
    f.write("### 📅 WEEKLY Crossover Frequency Table (2015-2024)\n\n")
    f.write("| Year | SMA-200 (Weekly Check) | EMA-50 (Weekly Check) |\n")
    f.write("|------|-----------------------|-----------------------|\n")
    
    total_sma = 0
    total_ema = 0
    for year, row in yearly_cross.iterrows():
        c_sma = row['Cross_SMA200']
        c_ema = row['Cross_EMA50']
        total_sma += c_sma
        total_ema += c_ema
        f.write(f"| {year} | {c_sma} | {c_ema} |\n")
        
    f.write(f"| **Total** | **{total_sma}** | **{total_ema}** |\n\n")
    
    rt_sma = total_sma / 2.0
    rt_ema = total_ema / 2.0
    f.write(f"**Conclusion:** Checking the indicators only at the Weekly Close reduces SMA crossovers to {total_sma} and EMA-50 crossovers to {total_ema}. (compared to 93 and 163 natively).\n")
