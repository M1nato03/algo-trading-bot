import os
import sys
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
import hashlib
import json
import time
import random
import zipfile
import io
import warnings
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta

import requests
import pandas as pd
import numpy as np
import yfinance as yf
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, accuracy_score, mean_absolute_error
import joblib

# Suppress warnings
warnings.filterwarnings('ignore')

# ─── Constants ──────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EXTENDED_CACHE_DIR = os.path.join(SCRIPT_DIR, "extended_data_cache")
MACRO_FILE = os.path.join(EXTENDED_CACHE_DIR, "macro_data.parquet")
SECTOR_FILE = os.path.join(EXTENDED_CACHE_DIR, "sector_strength.parquet")
XGBOOST_MATRIX_FILE = os.path.join(SCRIPT_DIR, "archive", "xgboost_training_matrix.csv")
RAW_NIFTY500_CACHE_FILE = os.path.join(SCRIPT_DIR, "archive", "raw_nifty500_cache.csv")
REGIME_FEATURES_FILE = os.path.join(SCRIPT_DIR, "regime_features.json")
REGIME_SIGNAL_FILE = os.path.join(SCRIPT_DIR, "regime_signal.json")
BHAV_PROGRESS_FILE = os.path.join(SCRIPT_DIR, "bhavcopy_download_progress.json")
RETRAINING_LOG = os.path.join(SCRIPT_DIR, "retraining_log.json")
ML_FEATURES_EXTENDED = os.path.join(SCRIPT_DIR, "ml_features_extended.parquet")

os.makedirs(EXTENDED_CACHE_DIR, exist_ok=True)

MIN_AVG_DAILY_VOLUME = 500_000
MIN_AVG_CLOSE_PRICE = 50.0
BHAVCOPY_MAX_RETRIES = 5
BHAVCOPY_SAVE_EVERY_DAYS = 20
BHAVCOPY_SESSION_REFRESH_DAYS = 40
BHAVCOPY_REQUEST_SLEEP_RANGE = (3.0, 6.5)
BHAVCOPY_BAN_SLEEP_SECONDS = 30 * 60

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 Edg/121.0.0.0"
]

SECTOR_MAP = {
    '^CNXAUTO': '^CNXAUTO',
    '^CNXBANK': '^NSEBANK',
    '^CNXIT': '^CNXIT',
    '^CNXFMCG': '^CNXFMCG',
    '^CNXPHARMA': '^CNXPHARMA',
    '^CNXMETAL': '^CNXMETAL',
    '^CNXREALTY': '^CNXREALTY',
    '^CNXENERGY': '^CNXENERGY',
    '^CNXINFRA': '^CNXINFRA',
    '^CNXMEDIA': '^CNXMEDIA'
}

# Load Universe from universe.py to match XGBoost pipeline exactly
try:
    from universe import DYNAMIC_UNIVERSE
    FALLBACK_BHAVCOPY_UNIVERSE = [s.replace('.NS', '').replace('.BO', '') for s in DYNAMIC_UNIVERSE]
except Exception as e:
    print(f"⚠️ Failed to load DYNAMIC_UNIVERSE from universe.py: {e}")
    FALLBACK_BHAVCOPY_UNIVERSE = ["RELIANCE", "TCS", "HDFCBANK", "INFY"]

# ─── Utility Functions ──────────────────────────────────────

def get_nse_session():
    """Create a requests session with headers and cookies from NSE homepage."""
    session = requests.Session()
    session.headers.update({
        'User-Agent': random.choice(USER_AGENTS),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        # Avoid br: this environment may not have brotli support, which makes
        # NSE return compressed bytes that resp.json() cannot decode.
        'Accept-Encoding': 'gzip, deflate',
        'Connection': 'keep-alive',
        'Referer': 'https://www.nseindia.com/all-reports',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
    })
    try:
        # Visit homepage to get cookies
        session.get("https://www.nseindia.com", timeout=10)
    except Exception as e:
        print(f"⚠️ Error initializing NSE session: {e}")
    return session


def parse_number(value, default=0.0):
    """Parse NSE numeric fields that arrive as comma-formatted strings."""
    try:
        if value is None or value == "":
            return default
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return default


def parse_fii_dii_rows(payload):
    """
    NSE fiidiiTradeReact returns separate category rows:
    category/date/buyValue/sellValue/netValue. Group them into one row per date.
    """
    if isinstance(payload, dict):
        rows = payload.get("data") or payload.get("records") or payload.get("rows") or []
    else:
        rows = payload
    if not isinstance(rows, list):
        return []

    by_date = {}
    for item in rows:
        if not isinstance(item, dict):
            continue

        raw_date = item.get("date") or item.get("Date")
        parsed_date = pd.to_datetime(raw_date, errors="coerce")
        if pd.isna(parsed_date):
            continue
        date_key = parsed_date.strftime("%Y-%m-%d")
        record = by_date.setdefault(date_key, {"date": date_key, "fii_net": np.nan, "dii_net": np.nan})

        category = str(item.get("category", item.get("Category", ""))).upper()
        net_value = item.get("netValue", item.get("net_value"))
        if net_value is None:
            net_value = parse_number(item.get("buyValue")) - parse_number(item.get("sellValue"))
        net_value = parse_number(net_value, np.nan)

        if "FII" in category or "FPI" in category:
            record["fii_net"] = net_value
        elif "DII" in category:
            record["dii_net"] = net_value
        elif "fii_net" in item or "dii_net" in item:
            record["fii_net"] = parse_number(item.get("fii_net"), record["fii_net"])
            record["dii_net"] = parse_number(item.get("dii_net"), record["dii_net"])

    return list(by_date.values())


def normalize_bhavcopy_symbol(symbol):
    """Normalize NSE/yfinance symbols to the plain NSE bhavcopy symbol."""
    clean = str(symbol).strip().upper()
    clean = clean.replace(".NS", "").replace(".BO", "")
    return clean


def load_bhavcopy_universe():
    """
    Load the Phase 8 surviving universe for NSE delivery backfill.

    Priority:
      1. archive/xgboost_training_matrix.csv surviving feature-matrix tickers.
      2. archive/raw_nifty500_cache.csv with the same liquidity shield thresholds.
      3. universe.py fallback, only if the Phase 8 files are unavailable.
    """
    if os.path.exists(XGBOOST_MATRIX_FILE):
        try:
            matrix_tickers = pd.read_csv(XGBOOST_MATRIX_FILE, usecols=["Ticker"])
            symbols = sorted({
                normalize_bhavcopy_symbol(symbol)
                for symbol in matrix_tickers["Ticker"].dropna().unique()
                if normalize_bhavcopy_symbol(symbol)
            })
            if symbols:
                print(f"  Universe source: xgboost_training_matrix.csv ({len(symbols)} symbols)")
                return symbols
        except Exception as exc:
            print(f"  WARN: Could not read matrix universe: {exc}")

    if os.path.exists(RAW_NIFTY500_CACHE_FILE):
        try:
            raw = pd.read_csv(
                RAW_NIFTY500_CACHE_FILE,
                usecols=["Ticker", "Volume", "Close"],
            )
            raw["Ticker"] = raw["Ticker"].map(normalize_bhavcopy_symbol)
            liquidity = raw.groupby("Ticker").agg(
                Average_Daily_Volume=("Volume", "mean"),
                Average_Close_Price=("Close", "mean"),
            )
            liquidity = liquidity[
                (liquidity["Average_Daily_Volume"] >= MIN_AVG_DAILY_VOLUME)
                & (liquidity["Average_Close_Price"] >= MIN_AVG_CLOSE_PRICE)
            ]
            symbols = sorted(liquidity.index.dropna().tolist())
            if symbols:
                print(f"  Universe source: raw_nifty500_cache.csv liquidity shield ({len(symbols)} symbols)")
                return symbols
        except Exception as exc:
            print(f"  WARN: Could not read raw cache universe: {exc}")

    symbols = sorted({
        normalize_bhavcopy_symbol(symbol)
        for symbol in FALLBACK_BHAVCOPY_UNIVERSE
        if normalize_bhavcopy_symbol(symbol)
    })
    print(f"  Universe source: universe.py fallback ({len(symbols)} symbols)")
    return symbols


def bhavcopy_universe_hash(symbols):
    joined = ",".join(sorted(symbols))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]


def get_bhavcopy_resume_date(start_date, symbols):
    """
    Resume only when the stored progress belongs to the exact same universe.
    Legacy Nifty 50 progress is intentionally invalidated so a new Nifty 500
    backfill does not skip historical dates for newly added tickers.
    """
    universe_hash = bhavcopy_universe_hash(symbols)

    if not os.path.exists(BHAV_PROGRESS_FILE):
        return start_date

    try:
        with open(BHAV_PROGRESS_FILE, "r") as f:
            progress = json.load(f)
    except Exception as exc:
        print(f"  WARN: Could not read bhavcopy progress; restarting backfill: {exc}")
        return start_date

    if progress.get("universe_hash") != universe_hash:
        print("  Universe changed or legacy progress detected; restarting historical backfill.")
        return start_date

    last_successful = progress.get("last_successful_date")
    if not last_successful:
        return start_date

    try:
        resume_date = datetime.strptime(last_successful, "%Y-%m-%d").date() + timedelta(days=1)
        return max(resume_date, start_date)
    except ValueError:
        return start_date


def write_bhavcopy_progress(current_date, symbols):
    progress = {
        "last_successful_date": current_date.strftime("%Y-%m-%d"),
        "universe_hash": bhavcopy_universe_hash(symbols),
        "symbol_count": len(symbols),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(BHAV_PROGRESS_FILE, "w") as f:
        json.dump(progress, f, indent=2)

# ─── PART A: NSE BHAVCOPY DOWNLOADER ────────────────────────

def download_bhavcopies(years=5):
    print("\n" + "="*60)
    print(" PART A: NSE BHAVCOPY DOWNLOADER")
    print("="*60)
    
    end_date = datetime.now().date()
    start_date = end_date - relativedelta(years=years)
    
    bhavcopy_symbols = load_bhavcopy_universe()
    bhavcopy_symbol_set = set(bhavcopy_symbols)
    print(f"  Bhavcopy target universe: {len(bhavcopy_symbols)} symbols")

    current_date = get_bhavcopy_resume_date(start_date, bhavcopy_symbols)
    
    if current_date > end_date:
        print("✅ Bhavcopy data is up to date.")
        return

    session = get_nse_session()
    consecutive_403s = 0
    
    # Pre-load existing parquet files to append in memory before writing to disk
    symbol_data_cache = {}
    
    def save_cache_to_parquet():
        if not symbol_data_cache: return
        print("    💾 Saving batch to parquet...")
        for sym, rows in symbol_data_cache.items():
            if not rows: continue
            new_df = pd.DataFrame(rows)
            pq_path = os.path.join(EXTENDED_CACHE_DIR, f"{sym}.parquet")
            if os.path.exists(pq_path):
                existing_df = pd.read_parquet(pq_path)
                combined_df = pd.concat([existing_df, new_df], ignore_index=True)
                combined_df.drop_duplicates(subset=['date'], keep='last', inplace=True)
                combined_df.sort_values('date', inplace=True)
                combined_df.to_parquet(pq_path, compression='snappy')
            else:
                new_df.drop_duplicates(subset=['date'], keep='last', inplace=True)
                new_df.sort_values('date', inplace=True)
                new_df.to_parquet(pq_path, compression='snappy')
        symbol_data_cache.clear()

    total_days = (end_date - current_date).days
    days_processed = 0

    while current_date <= end_date:
        if current_date.weekday() >= 5: # Skip weekends
            current_date += timedelta(days=1)
            continue
            
        # Use sec_bhavdata_full which contains the actual delivery data
        # Format: DDMMYYYY
        date_str = current_date.strftime("%d%m%Y")
        url = f"https://archives.nseindia.com/products/content/sec_bhavdata_full_{date_str}.csv"
        
        success = False
        for attempt in range(BHAVCOPY_MAX_RETRIES):
            try:
                # Rotate UA
                session.headers.update({'User-Agent': random.choice(USER_AGENTS)})
                
                # Sleep
                time.sleep(random.uniform(*BHAVCOPY_REQUEST_SLEEP_RANGE))
                
                response = session.get(url, timeout=15)
                
                if response.status_code == 200:
                    consecutive_403s = 0
                    
                    # sec_bhavdata_full is a plain CSV, not a zip
                    df = pd.read_csv(io.StringIO(response.text))
                            
                    # Filter and format - strip whitespace from columns
                    df.columns = df.columns.str.strip()
                    matched_count = 0
                    if 'SYMBOL' in df.columns:
                        # Sometimes series has leading whitespace too
                        if 'SERIES' in df.columns:
                            df['SERIES'] = df['SERIES'].astype(str).str.strip()
                        else:
                            df['SERIES'] = 'EQ'
                        df['SYMBOL'] = df['SYMBOL'].astype(str).str.strip().str.upper()
                        df = df[df['SERIES'].isin(['EQ', 'BE', 'SM'])]
                        df = df[df['SYMBOL'].isin(bhavcopy_symbol_set)]
                        matched_count = df['SYMBOL'].nunique()
                        
                        # Data Type Coercion - crucial to remove '-' and ',' 
                        cols_to_coerce = ['TTL_TRD_QNTY', 'DELIV_QTY', 'DELIV_PER', 'NO_OF_TRADES', 'OPEN_PRICE', 'HIGH_PRICE', 'LOW_PRICE', 'CLOSE_PRICE']
                        for col in cols_to_coerce:
                            if col in df.columns:
                                # Replace dashes with NaN, remove commas, convert to float
                                df[col] = df[col].astype(str).str.replace(',', '', regex=False).str.replace('-', 'NaN', regex=False)
                                df[col] = pd.to_numeric(df[col], errors='coerce')
                        
                        # Standardize columns
                        for sym in df['SYMBOL'].unique():
                            sym_data = df[df['SYMBOL'] == sym].copy()
                            
                            row = {
                                'date': current_date.strftime("%Y-%m-%d"),
                                'open': sym_data['OPEN_PRICE'].iloc[0] if 'OPEN_PRICE' in sym_data.columns else np.nan,
                                'high': sym_data['HIGH_PRICE'].iloc[0] if 'HIGH_PRICE' in sym_data.columns else np.nan,
                                'low': sym_data['LOW_PRICE'].iloc[0] if 'LOW_PRICE' in sym_data.columns else np.nan,
                                'close': sym_data['CLOSE_PRICE'].iloc[0] if 'CLOSE_PRICE' in sym_data.columns else np.nan,
                                'volume': sym_data['TTL_TRD_QNTY'].iloc[0] if 'TTL_TRD_QNTY' in sym_data.columns else np.nan,
                                'trades': sym_data['NO_OF_TRADES'].iloc[0] if 'NO_OF_TRADES' in sym_data.columns else np.nan,
                                'delivery_qty': sym_data['DELIV_QTY'].iloc[0] if 'DELIV_QTY' in sym_data.columns else np.nan,
                                'delivery_pct': sym_data['DELIV_PER'].iloc[0] if 'DELIV_PER' in sym_data.columns else np.nan
                            }
                            
                            symbol_data_cache.setdefault(sym, []).append(row)
                            
                    print(f"  OK [{current_date}] Downloaded and cached {matched_count} symbols")
                    write_bhavcopy_progress(current_date, bhavcopy_symbols)
                    success = True
                    break
                    
                elif response.status_code in [403, 429]:
                    consecutive_403s += 1
                    wait_time = (2 ** attempt) * random.uniform(1, 3)
                    print(f"  ⚠️ [{current_date}] HTTP {response.status_code} Forbidden/RateLimit. Retrying in {wait_time:.1f}s... URL: {url}")
                    time.sleep(wait_time)
                    
                    if consecutive_403s >= 3:
                        print(f"  🛑 BANNED! 3 consecutive {response.status_code}s. Pausing for 30 minutes...")
                        save_cache_to_parquet()
                        time.sleep(BHAVCOPY_BAN_SLEEP_SECONDS)
                        session = get_nse_session() # Refresh session
                        consecutive_403s = 0
                elif response.status_code == 404:
                    write_bhavcopy_progress(current_date, bhavcopy_symbols)
                    print(f"  ℹ️ [{current_date}] HTTP 404 Not Found - likely a trading holiday. URL: {url}")
                    success = True
                    break
                else:
                    print(f"  ❌ [{current_date}] HTTP Error {response.status_code} encountered! URL: {url}")
                    break
                    
            except Exception as e:
                wait_time = (2 ** attempt) * random.uniform(1, 3)
                print(f"  ⚠️ [{current_date}] Error: {e}. Retrying in {wait_time:.1f}s...")
                time.sleep(wait_time)
                
        days_processed += 1
        if days_processed % BHAVCOPY_SAVE_EVERY_DAYS == 0:
            save_cache_to_parquet()
        if days_processed % BHAVCOPY_SESSION_REFRESH_DAYS == 0:
            session = get_nse_session()
            
        if not success:
            print(f"  ⏭️ Skipping {current_date} after {BHAVCOPY_MAX_RETRIES} failed attempts.")
            
        current_date += timedelta(days=1)
        
    save_cache_to_parquet()
    print("✅ Part A Complete.")

# ─── PART B: MACRO DATA FETCHER ─────────────────────────────

def fetch_macro_data():
    print("\n" + "="*60)
    print(" PART B: MACRO DATA FETCHER")
    print("="*60)
    
    macro_records = []
    
    # 1. FII / DII Data
    print("  📊 Fetching FII/DII data...")
    session = get_nse_session()
    try:
        session.headers.update({'User-Agent': random.choice(USER_AGENTS)})
        url = "https://www.nseindia.com/api/fiidiiTradeReact"
        resp = session.get(url, timeout=10)
        
        if resp.status_code == 200:
            macro_records.extend(parse_fii_dii_rows(resp.json()))
            if macro_records:
                latest_flow = sorted(macro_records, key=lambda row: row["date"])[-1]
                print(
                    f"  ✅ FII/DII latest {latest_flow['date']}: "
                    f"FII {latest_flow.get('fii_net', 0):,.2f} Cr | "
                    f"DII {latest_flow.get('dii_net', 0):,.2f} Cr"
                )
            else:
                print("  ⚠️ FII/DII API returned no parseable net flow rows.")
        else:
            print(f"  ⚠️ FII/DII Fetch Failed: HTTP {resp.status_code}")
    except Exception as e:
        print(f"  ⚠️ FII/DII Fetch Failed: {e}")
        
    macro_df = pd.DataFrame(macro_records)
    if not macro_df.empty:
        macro_df.drop_duplicates(subset=['date'], inplace=True)
    
    # 2. India VIX & NIFTY
    print("  📊 Fetching India VIX & NIFTY 50...")
    end_date = datetime.now() + timedelta(days=1)
    start_date = datetime.now() - timedelta(days=90)
    
    vix_df = yf.download("^INDIAVIX", start=start_date, end=end_date, progress=False)
    if isinstance(vix_df.columns, pd.MultiIndex):
        vix_df.columns = vix_df.columns.droplevel("Ticker")
    
    nifty_df = yf.download("^NSEI", start=start_date, end=end_date, progress=False)
    if isinstance(nifty_df.columns, pd.MultiIndex):
        nifty_df.columns = nifty_df.columns.droplevel("Ticker")
        
    vix_df.reset_index(inplace=True)
    nifty_df.reset_index(inplace=True)
    
    vix_df['date'] = vix_df['Date'].dt.strftime("%Y-%m-%d")
    nifty_df['date'] = nifty_df['Date'].dt.strftime("%Y-%m-%d")
    
    vix_df = vix_df[['date', 'Close']].rename(columns={'Close': 'india_vix'})
    nifty_df = nifty_df[['date', 'Close']].rename(columns={'Close': 'nifty_close'})
    
    if macro_df.empty:
        macro_df = vix_df.copy()
    else:
        macro_df = pd.merge(macro_df, vix_df, on='date', how='outer')
        
    macro_df = pd.merge(macro_df, nifty_df, on='date', how='outer')
    macro_df.sort_values('date', inplace=True)
    
    # Fill missing values
    if 'fii_net' not in macro_df.columns:
        macro_df['fii_net'] = np.nan
    if 'dii_net' not in macro_df.columns:
        macro_df['dii_net'] = np.nan
    macro_df['fii_net'] = macro_df['fii_net'].ffill().fillna(0.0)
    macro_df['dii_net'] = macro_df['dii_net'].ffill().fillna(0.0)
    macro_df['india_vix'] = macro_df['india_vix'].ffill()
    
    # Calculate 1M NIFTY return
    macro_df['nifty_1m_return'] = macro_df['nifty_close'].pct_change(periods=20) * 100
    
    # Save macro data
    if os.path.exists(MACRO_FILE):
        existing_macro = pd.read_parquet(MACRO_FILE)
        macro_df = pd.concat([existing_macro, macro_df], ignore_index=True)
        macro_df.sort_values('date', inplace=True)
        macro_df.drop_duplicates(subset=['date'], keep='last', inplace=True)
        macro_df['fii_net'] = macro_df['fii_net'].replace(0.0, np.nan).ffill().fillna(0.0)
        macro_df['dii_net'] = macro_df['dii_net'].replace(0.0, np.nan).ffill().fillna(0.0)
        
    macro_df.to_parquet(MACRO_FILE, compression='snappy')
    print(f"  ✅ Saved {len(macro_df)} macro records to {MACRO_FILE}")
    
    # 3. Sectoral Indices
    print("  📊 Fetching Sectoral Indices...")
    sector_records = []
    
    for sect_name, ticker in SECTOR_MAP.items():
        try:
            df = yf.download(ticker, start=start_date, end=end_date, progress=False)
            if df.empty: continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.droplevel("Ticker")
                
            df.reset_index(inplace=True)
            df['date'] = df['Date'].dt.strftime("%Y-%m-%d")
            
            # Calculate 3M return (approx 63 trading days)
            # If we don't have 63 days, we use the max available
            period = min(63, len(df)-1)
            if period > 0:
                ret_3m = (df['Close'].iloc[-1] / df['Close'].iloc[-1 - period] - 1) * 100
                sector_records.append({
                    'sector': sect_name,
                    'return_3m': ret_3m
                })
        except Exception as e:
            print(f"  ⚠️ Failed to fetch {ticker}: {e}")
            
    sect_df = pd.DataFrame(sector_records)
    
    if not sect_df.empty:
        # Calculate NIFTY 3M return
        nifty_period = min(63, len(nifty_df)-1)
        nifty_ret_3m = (nifty_df['nifty_close'].iloc[-1] / nifty_df['nifty_close'].iloc[-1 - nifty_period] - 1) * 100 if nifty_period > 0 else 0
        
        sect_df['relative_strength'] = sect_df['return_3m'] - nifty_ret_3m
        sect_df['date'] = datetime.now().strftime("%Y-%m-%d")
        
        if os.path.exists(SECTOR_FILE):
            existing_sect = pd.read_parquet(SECTOR_FILE)
            sect_df = pd.concat([existing_sect, sect_df], ignore_index=True)
            sect_df.drop_duplicates(subset=['date', 'sector'], keep='last', inplace=True)
            
        sect_df.to_parquet(SECTOR_FILE, compression='snappy')
        print(f"  ✅ Saved sector strength to {SECTOR_FILE}")
    
    print("✅ Part B Complete.")

# ─── PART C: FEATURE ENGINEERING ────────────────────────────

def engineer_features():
    print("\n" + "="*60)
    print(" PART C: FEATURE ENGINEERING")
    print("="*60)
    
    # 1. Regime Features (Macro - NOT for RF)
    print("  📊 Processing regime features...")
    if os.path.exists(MACRO_FILE):
        macro_df = pd.read_parquet(MACRO_FILE)
        if not macro_df.empty:
            # We need the most recent valid row
            latest_macro = macro_df.iloc[-1]
            
            # Feature lags: We use the latest available data (which represents T-1 relative to today's trading decision)
            regime_features = {
                "date": latest_macro['date'],
                "india_vix_lag1": float(latest_macro.get('india_vix', 0)),
                "fii_net_flow_lag1": float(latest_macro.get('fii_net', 0)),
                "dii_net_flow_lag1": float(latest_macro.get('dii_net', 0)),
                "nifty_1m_return_lag1": float(latest_macro.get('nifty_1m_return', 0))
            }
            
            with open(REGIME_FEATURES_FILE, "w") as f:
                json.dump(regime_features, f, indent=2)
                
            # Determine position sizing multiplier
            multiplier = 1.0
            if regime_features['india_vix_lag1'] > 20 and regime_features['fii_net_flow_lag1'] < 0:
                multiplier = 0.5
            elif regime_features['india_vix_lag1'] > 25:
                multiplier = 0.3
                
            with open(REGIME_SIGNAL_FILE, "w") as f:
                json.dump({
                    "date": latest_macro['date'],
                    "position_size_multiplier": multiplier,
                    "rationale": f"VIX: {regime_features['india_vix_lag1']:.1f}, FII: {regime_features['fii_net_flow_lag1']:.1f}"
                }, f, indent=2)
                
            print(f"  ✅ Saved regime multiplier: {multiplier} to {REGIME_SIGNAL_FILE}")
    else:
        print("  ⚠️ Macro data not found. Skipping regime features.")

    # 2. Alpha Features (Stock-specific - FOR RF)
    print("  📊 Processing alpha features (merging with ml_features.csv)...")
    
    old_features_path = os.path.join(SCRIPT_DIR, "ml_features.csv")
    if not os.path.exists(old_features_path):
        print("  ⚠️ ml_features.csv not found! Run ml_data_prep.py first.")
        return
        
    df_base = pd.read_csv(old_features_path)
    
    # Process sector strength
    sector_strength_dict = {}
    if os.path.exists(SECTOR_FILE):
        sect_df = pd.read_parquet(SECTOR_FILE)
        if not sect_df.empty:
            # Get latest for each sector
            latest_sect = sect_df.sort_values('date').groupby('sector').last().reset_index()
            sector_strength_dict = dict(zip(latest_sect['sector'], latest_sect['relative_strength']))
    
    # For this script, we'll iterate through the base dataframe and engineer the new features
    # Since we need to merge parquet data, we'll do it symbol by symbol
    
    extended_dfs = []
    
    symbols_processed = 0
    features_added = 0
    
    grouped = df_base.groupby('Ticker')
    for sym, group in grouped:
        sym_df = group.copy()
        sym_df['Date'] = pd.to_datetime(sym_df['Date'])
        sym_df.sort_values('Date', inplace=True)
        
        # Add price_to_52w_high
        sym_df['price_to_52w_high'] = sym_df['Close'] / sym_df['Close'].rolling(252, min_periods=1).max()
        
        # Add momentum_12m
        sym_df['momentum_12m'] = sym_df['Close'].pct_change(periods=252) * 100
        
        # Load Bhavcopy data for this symbol
        pq_path = os.path.join(EXTENDED_CACHE_DIR, f"{sym.replace('.NS', '')}.parquet")
        if os.path.exists(pq_path):
            bhav_df = pd.read_parquet(pq_path)
            bhav_df['date'] = pd.to_datetime(bhav_df['date'])
            bhav_df.sort_values('date', inplace=True)
            
            # Calculate volume ratio
            bhav_df['vol_20d_avg'] = bhav_df['volume'].rolling(20, min_periods=1).mean()
            bhav_df['volume_ratio_20d'] = bhav_df['volume'] / bhav_df['vol_20d_avg']
            
            # Select relevant columns and merge
            bhav_features = bhav_df[['date', 'delivery_pct', 'volume_ratio_20d']].copy()
            bhav_features.rename(columns={'date': 'Date'}, inplace=True)
            
            # Merge with sym_df
            sym_df = pd.merge(sym_df, bhav_features, on='Date', how='left')
        else:
            sym_df['delivery_pct'] = np.nan
            sym_df['volume_ratio_20d'] = np.nan
            
        # Add sector strength (Simplified: assigning 0 if sector mapping isn't perfect per day)
        sym_df['sector_relative_strength'] = 0.0 # Placeholder
        
        # Shift the new features (T-1)
        new_feature_cols = ['delivery_pct', 'volume_ratio_20d', 'price_to_52w_high', 'sector_relative_strength', 'momentum_12m']
        for col in new_feature_cols:
            sym_df[col + "_lag1"] = sym_df[col].shift(1)
            
        sym_df.drop(columns=new_feature_cols, inplace=True)
        
        extended_dfs.append(sym_df)
        symbols_processed += 1
        
    final_extended_df = pd.concat(extended_dfs, ignore_index=True)
    
    # Drop rows where lag features are NaN (due to shift)
    # Only drop based on price/momentum features. Bhavcopy features (like delivery_pct) might be completely NaN.
    final_extended_df.dropna(subset=['price_to_52w_high_lag1', 'momentum_12m_lag1'], inplace=True)
    
    # Save to parquet
    final_extended_df.to_parquet(ML_FEATURES_EXTENDED, compression='snappy')
    
    print(f"  ✅ Saved extended features to {ML_FEATURES_EXTENDED}")
    print(f"  📊 Processed {symbols_processed} symbols, {len(final_extended_df)} rows")
    print("✅ Part C Complete.")


# ─── PART D: MODEL RETRAINING ───────────────────────────────

def retrain_model():
    print("\n" + "="*60)
    print(" PART D: MODEL RETRAINING (Champion vs Challenger)")
    print("="*60)
    
    if not os.path.exists(ML_FEATURES_EXTENDED):
        print("  ⚠️ ml_features_extended.parquet not found. Run Part C first.")
        return None, None, None
        
    df = pd.read_parquet(ML_FEATURES_EXTENDED)
    
    # Features Definition (Old + New Alpha features)
    base_features = ['RSI_14', 'MACD', 'MACD_Signal', 'MACD_Hist', 'HV_20', 'Dist_SMA_200']
    new_features = ['delivery_pct_lag1', 'volume_ratio_20d_lag1', 'price_to_52w_high_lag1', 'sector_relative_strength_lag1', 'momentum_12m_lag1']
    
    # Check what features actually have data (in case bhavcopy is missing)
    valid_new_features = [f for f in new_features if f in df.columns and df[f].notna().sum() > len(df)*0.5]
    all_features = base_features + valid_new_features
    
    # Drop any remaining NaNs in the selected features
    df.dropna(subset=all_features + ['Target'], inplace=True)
    
    if len(df) < 50:
        print(f"  ⚠️ Not enough data to retrain (rows={len(df)}). Need to download more history.")
        return None, None, None
        
    df['Signal'] = (df['Target'] > 0).astype(int)
    df['Date'] = pd.to_datetime(df['Date'])
    df.sort_values('Date', inplace=True)
    
    # Split
    unique_dates = df['Date'].sort_values().unique()
    split_date_idx = int(len(unique_dates) * 0.8)
    split_date = unique_dates[split_date_idx]
    
    train_df = df[df['Date'] <= split_date].copy()
    test_df  = df[df['Date'] >  split_date].copy()
    
    # 1. Evaluate Old Model (Champion)
    print("  🥊 Evaluating Old Model (Champion)...")
    old_acc = 0.0
    try:
        old_model = joblib.load(os.path.join(SCRIPT_DIR, 'rf_sniper_model.pkl'))
        old_scaler = joblib.load(os.path.join(SCRIPT_DIR, 'scaler.pkl'))
        
        X_test_old = test_df[base_features]
        X_test_scaled_old = old_scaler.transform(X_test_old)
        
        y_pred_old = (old_model.predict_proba(X_test_scaled_old)[:, 1] > 0.60).astype(int)
        old_acc = accuracy_score(test_df['Signal'], y_pred_old)
        print(f"     Old Model Accuracy: {old_acc:.4f}")
    except Exception as e:
        print(f"     ⚠️ Could not evaluate old model: {e}")
        
    # 2. Train New Model (Challenger)
    print(f"  🤺 Training New Model (Challenger) with {len(all_features)} features...")
    
    X_train_new = train_df[all_features]
    y_train = train_df['Signal']
    X_test_new = test_df[all_features]
    y_test = test_df['Signal']
    
    new_scaler = StandardScaler()
    X_train_scaled_new = new_scaler.fit_transform(X_train_new)
    X_test_scaled_new = new_scaler.transform(X_test_new)
    
    new_model = RandomForestClassifier(
        n_estimators=300, 
        max_depth=9, 
        min_samples_leaf=2, 
        min_samples_split=2, 
        random_state=42, 
        class_weight='balanced',
        n_jobs=-1
    )
    new_model.fit(X_train_scaled_new, y_train)
    
    y_pred_new = (new_model.predict_proba(X_test_scaled_new)[:, 1] > 0.60).astype(int)
    new_acc = accuracy_score(y_test, y_pred_new)
    
    print(f"     New Model Accuracy: {new_acc:.4f}")
    
    # 3. Champion vs Challenger Gate
    model_updated = False
    
    if new_acc > old_acc + 0.02: # > 2% improvement
        print(f"  🏆 Challenger wins! Improvement: {(new_acc - old_acc)*100:.2f}%")
        joblib.dump(new_scaler, os.path.join(SCRIPT_DIR, 'scaler.pkl'))
        joblib.dump(new_model, os.path.join(SCRIPT_DIR, 'rf_sniper_model.pkl'))
        
        # Save feature list so paper_trader knows what features to pass
        with open(os.path.join(SCRIPT_DIR, "model_features.json"), "w") as f:
            json.dump({"features": all_features}, f)
            
        model_updated = True
        print("  ✅ Saved new model and scaler.")
    else:
        print(f"  🛡️ Champion holds. Improvement {(new_acc - old_acc)*100:.2f}% does not beat 2.0% threshold.")
        print("  ⚠️ Old model kept. No changes made.")
        
    # Log results
    log_entry = {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "old_accuracy": old_acc,
        "new_accuracy": new_acc,
        "new_features_added": valid_new_features,
        "model_updated": model_updated
    }
    
    with open(RETRAINING_LOG, "w") as f:
        json.dump(log_entry, f, indent=2)
        
    print("✅ Part D Complete.")
    return df, all_features, new_model

# ─── PART E: VALIDATION ─────────────────────────────────────

def validate_pipeline(df=None, features=None, model=None):
    print("\n" + "="*60)
    print(" PART E: VALIDATION")
    print("="*60)
    
    if df is None:
        if os.path.exists(ML_FEATURES_EXTENDED):
            df = pd.read_parquet(ML_FEATURES_EXTENDED)
        else:
            print("  ⚠️ ml_features_extended.parquet not found.")
            return

    if features is None:
        try:
            with open(os.path.join(SCRIPT_DIR, "model_features.json"), "r") as f:
                features = json.load(f)["features"]
        except Exception:
            features = ['RSI_14', 'MACD', 'MACD_Signal', 'MACD_Hist', 'HV_20', 'Dist_SMA_200']
            
    # 1. Feature Correlation
    print("  🔍 Checking feature correlations...")
    corr_matrix = df[features].corr()
    
    high_corr_found = False
    for i in range(len(corr_matrix.columns)):
        for j in range(i):
            if abs(corr_matrix.iloc[i, j]) > 0.85:
                print(f"    ⚠️ High Correlation: {corr_matrix.columns[i]} & {corr_matrix.columns[j]} ({corr_matrix.iloc[i, j]:.2f})")
                high_corr_found = True
                
    if not high_corr_found:
        print("    ✅ No feature pairs > 0.85 correlation.")

    # 2. Feature Importances
    print("\n  💡 Feature Importances:")
    if model is None:
        try:
            model = joblib.load(os.path.join(SCRIPT_DIR, 'rf_sniper_model.pkl'))
        except Exception:
            pass
            
    if model is not None and hasattr(model, 'feature_importances_'):
        # Just in case length mismatch
        if len(features) == len(model.feature_importances_):
            importances = list(zip(features, model.feature_importances_))
            importances.sort(key=lambda x: x[1], reverse=True)
            for feat, imp in importances:
                print(f"    {feat:30}: {imp:.4f}")
        else:
            print("    ⚠️ Feature length mismatch with model. Skipping importance print.")
    else:
        print("    ⚠️ Model not available.")
        
    print("\n  📈 Pipeline Summary:")
    print(f"    Total rows in feature matrix: {len(df)}")
    print(f"    Total features used: {len(features)}")
    if 'Signal' in df.columns:
        print(f"    Target classes: {df['Signal'].value_counts().to_dict()}")
    elif 'Target' in df.columns:
        print(f"    Target classes: {(df['Target'] > 0).astype(int).value_counts().to_dict()}")
    else:
        print("    Target classes: Target column not found.")
    print("="*60)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Extended Data Pipeline")
    parser.add_argument("--years", type=int, default=5, help="Years of Bhavcopy data to download")
    parser.add_argument("--validate-only", action="store_true", help="Only run validation step")
    parser.add_argument("--bhavcopy-only", action="store_true", help="Only run NSE Bhavcopy delivery backfill")
    args = parser.parse_args()
    
    if args.validate_only:
        validate_pipeline()
    elif args.bhavcopy_only:
        download_bhavcopies(years=args.years)
    else:
        # Full run
        download_bhavcopies(years=args.years)
        fetch_macro_data()
        engineer_features()
        df, feats, model = retrain_model()
        validate_pipeline(df, feats, model)
