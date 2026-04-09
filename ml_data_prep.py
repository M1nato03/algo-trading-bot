import yfinance as yf
import pandas as pd
import numpy as np
import warnings
from universe import DYNAMIC_UNIVERSE

warnings.filterwarnings('ignore')

def get_data(ticker):
    # BUG FIX (HR-10): Previously always appended `.NS`, turning a pre-mapped
    # `RELIANCE.NS` from approved_universe.json into `RELIANCE.NS.NS` — yfinance
    # returned empty DataFrames for every such ticker silently killing the pipeline.
    if not ticker.endswith('.NS') and not ticker.endswith('.BO'):
        ticker = ticker + '.NS'
    print(f"Downloading {ticker}...")
    df = yf.download(ticker, period="5y", progress=False)
    
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel("Ticker")
    df.dropna(inplace=True)
    return df

def create_features(df, ticker):
    # RSI 14 (Wilder's Smoothing)
    delta = df['Close'].diff()
    up = delta.clip(lower=0)
    down = -1 * delta.clip(upper=0)
    ema_up = up.ewm(com=13, adjust=False).mean()
    ema_down = down.ewm(com=13, adjust=False).mean()
    rs = ema_up / ema_down
    df['RSI_14'] = 100 - (100 / (1 + rs))
    
    # MACD (12, 26, 9)
    ema12 = df['Close'].ewm(span=12, adjust=False).mean()
    ema26 = df['Close'].ewm(span=26, adjust=False).mean()
    df['MACD'] = ema12 - ema26
    df['MACD_Signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
    df['MACD_Hist'] = df['MACD'] - df['MACD_Signal']
    
    df['Log_Ret'] = np.log(df['Close'] / df['Close'].shift(1))
    df['HV_20'] = df['Log_Ret'].rolling(window=20).std() * np.sqrt(252) * 100
    
    df['SMA_200'] = df['Close'].rolling(window=200).mean()
    df['Dist_SMA_200'] = ((df['Close'] - df['SMA_200']) / df['SMA_200']) * 100
    
    # Target: 20-day forward return
    df['Target'] = (df['Close'].shift(-20) - df['Close']) / df['Close'] * 100
    
    # Drop rows with NaN (which trims off the leading 200 days due to SMA_200, 
    # and the trailing 20 days due to the forward Target shift)
    df.dropna(inplace=True)
    
    df['Ticker'] = ticker
    df.reset_index(inplace=True)
    
    # Keeping it explicitly focused on exactly what we need
    return df[['Date', 'Ticker', 'Close', 'RSI_14', 'MACD', 'MACD_Signal', 'MACD_Hist', 'HV_20', 'Dist_SMA_200', 'Target']]

def main():
    print("Preparing ML Dataset from NIFTY Universe...")
    all_data = []
    
    for ticker in DYNAMIC_UNIVERSE:
        try:
            df = get_data(ticker)
            if len(df) > 250: # Make sure the stock has enough history
                feat_df = create_features(df, ticker)
                all_data.append(feat_df)
        except Exception as e:
            print(f"Error processing {ticker}: {e}")
            
    final_df = pd.concat(all_data, ignore_index=True)
    final_df.sort_values(by=['Date', 'Ticker'], inplace=True)
    
    filename = "ml_features.csv"
    final_df.to_csv(filename, index=False)
    print(f"\n✅ Pipeline Complete! Saved {len(final_df)} robust feature rows to {filename}")
    
    print("\n==== ml_features.csv Head (First 5 Rows) ====")
    print(final_df.head().to_string(index=False))
    print("=============================================")

if __name__ == "__main__":
    main()
