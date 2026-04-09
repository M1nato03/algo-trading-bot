import os
import time
import pandas as pd
import yfinance as yf

CACHE_DIR = "data_cache"

def is_recent(filepath, days=7):
    """Check if file exists and is less than 'days' old."""
    if not os.path.exists(filepath):
        return False
    file_age = time.time() - os.path.getmtime(filepath)
    return file_age < (days * 24 * 3600)

def main():
    print("=" * 60)
    print("  NIFTY 500 HISTORICAL DATA PRE-FETCHER")
    print("=" * 60)
    
    os.makedirs(CACHE_DIR, exist_ok=True)
    
    print("\nFetching current NIFTY 500 list from NSE Archives...")
    try:
        url = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"
        df_list = pd.read_csv(url)
        stocks = df_list['Symbol'].tolist()
    except Exception as e:
        print(f"Failed to fetch NIFTY 500: {e}")
        return

    print(f"Total NIFTY 500 stocks to process: {len(stocks)}")
    
    # Filter out already cached recent files
    to_download = []
    for s in stocks:
        fp = os.path.join(CACHE_DIR, f"{s}.csv")
        if not is_recent(fp, 7):
            to_download.append(s)
            
    cached_count = len(stocks) - len(to_download)
    print(f"Found {cached_count} stocks already cached recently.")
    print(f"Need to download {len(to_download)} stocks.\n")

    if len(to_download) == 0:
        print("All stocks are up to date. Exiting.")
        return

    batch_size = 10
    total_batches = (len(to_download) + batch_size - 1) // batch_size
    failed = []

    for i in range(total_batches):
        batch = to_download[i*batch_size : (i+1)*batch_size]
        batch_tickers = [f"{s}.NS" for s in batch]
        
        print(f"Downloading Batch {i+1}/{total_batches} -> {batch_tickers}")
        
        try:
            # yfinance batched download. group_by="ticker" ensures columns are MultiIndex grouped by Ticker.
            data = yf.download(batch_tickers, start="2014-01-01", end="2024-01-01", group_by="ticker", progress=False)
            
            if len(batch) == 1:
                # When downloading 1 ticker, yf often doesn't group it as a MultiIndex regardless of group_by
                df = data.dropna(how='all')
                if not df.empty:
                    # Drop the 'Ticker' level if it exists in a single download
                    if isinstance(df.columns, pd.MultiIndex):
                        try:
                            df.columns = df.columns.droplevel("Ticker")
                        except KeyError:
                            df.columns = df.columns.droplevel(0)
                            
                    fp = os.path.join(CACHE_DIR, f"{batch[0]}.csv")
                    df.to_csv(fp)
                    cached_count += 1
                else:
                    failed.append(batch[0])
            else:
                for s in batch:
                    ticker = f"{s}.NS"
                    try:
                        # Extract the stock's sub-dataframe
                        # If a ticker completely failed, it won't exist in the top level columns
                        if isinstance(data.columns, pd.MultiIndex) and ticker in data.columns.get_level_values(0):
                            df = data[ticker].dropna(how='all')
                            if not df.empty:
                                fp = os.path.join(CACHE_DIR, f"{s}.csv")
                                df.to_csv(fp)
                                cached_count += 1
                            else:
                                failed.append(s)
                        else:
                            failed.append(s)
                    except Exception as e:
                        print(f"  Failed parsing {s}: {e}")
                        failed.append(s)
                        
        except Exception as e:
            print(f"  Batch {i+1} critically failed: {e}")
            failed.extend(batch)
            
        print(f"Batch {i+1}/{total_batches} complete — {cached_count} stocks cached so far")
        
        # Sleep to avoid hard rate limits
        if i < total_batches - 1:
            time.sleep(3)

    print("\n" + "="*50)
    print(f"Total stocks cached successfully: {cached_count}")
    print(f"Total failed: {len(failed)}")
    if failed:
        print(f"Failed symbols: {failed}")
    print(f"Cache saved to {CACHE_DIR}/")
    print("="*50)

if __name__ == "__main__":
    main()
