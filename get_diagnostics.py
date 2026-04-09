import pandas as pd
import numpy as np
import yfinance as yf
import datetime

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
OOS_START_DATE = datetime.date(2022, 3, 15)

# Download NIFTY
nifty = yf.download('^NSEI', start='2018-01-01', end='2024-01-01', progress=False)
if isinstance(nifty.columns, pd.MultiIndex):
    nifty.columns = nifty.columns.droplevel(1)
nifty.dropna(inplace=True)

n_sma200 = nifty['Close'].rolling(200).mean()
n_ret20 = nifty['Close'].pct_change(20)

oos_mask = pd.Series([d >= OOS_START_DATE for d in nifty.index.date], index=nifty.index)
sideways_mask = (nifty['Close'] > n_sma200) & (n_ret20 >= -0.08) & (n_ret20 <= 0.08)

total_days = int(oos_mask.sum())
total_sideways = int((sideways_mask & oos_mask).sum())
print(f"Total days classified as sideways (in OOS): {total_sideways} out of {total_days} total days")

total_rsi_signals = 0
for stock in UNIVERSE:
    df = yf.download(stock, start='2018-01-01', end='2024-01-01', progress=False)
    if df.empty: continue
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel(1)
    df.dropna(inplace=True)
    
    delta = df['Close'].diff()
    gain = delta.where(delta > 0, 0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    
    s_mask = pd.Series([d >= OOS_START_DATE for d in df.index.date], index=df.index)
    total_rsi_signals += ((rsi < 40) & s_mask).sum()

print(f"Total RSI < 40 signals found in universe (in OOS): {total_rsi_signals}")
