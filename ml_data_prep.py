"""
ml_data_prep.py — Enhanced Feature Pipeline for RF Sniper Model v2
═══════════════════════════════════════════════════════════════════
Builds a rich feature matrix with:
  • 6 existing stock-specific indicators (RSI, MACD suite, HV, SMA distance)
  • 3 new stock-specific features (volume_ratio_20d, price_to_52w_high, delivery_pct)
  • 4 new macro features (India VIX, S&P500 % chg, USD/INR, Brent crude % chg)

All features are lagged T-1 (yesterday's values predict today) to prevent look-ahead bias.
The Target column (20-day forward return) is NOT shifted — it already encodes the future by construction.

Output: ml_features_v2.csv
"""

import os
import sys
import warnings
import numpy as np
import pandas as pd
import yfinance as yf
from universe import DYNAMIC_UNIVERSE

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

# ── Paths ────────────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EXTENDED_CACHE_DIR = os.path.join(SCRIPT_DIR, "extended_data_cache")
OUTPUT_FILE = os.path.join(SCRIPT_DIR, "ml_features_v2.csv")

# ── Date boundaries ──────────────────────────────────────────────────────
# Download from 2020-01-01 to give ~200-day SMA warmup before the filter date
DOWNLOAD_START = "2020-01-01"
# Only keep rows from this date onward (post-warmup, post-COVID structure)
DATE_FILTER = "2021-01-01"

# ── Macro tickers ────────────────────────────────────────────────────────
MACRO_TICKERS = {
    "india_vix":           "^INDIAVIX",
    "usdinr":              "INR=X",
    "brent_crude":         "BZ=F",
}


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 1: Download Stock Data
# ═══════════════════════════════════════════════════════════════════════════

def get_stock_data(ticker: str) -> pd.DataFrame:
    """
    Download OHLCV data from yfinance.
    Handles .NS suffix and multi-level column bug.
    """
    # Append .NS only if no exchange suffix present (prevents RELIANCE.NS.NS bug)
    if not ticker.endswith('.NS') and not ticker.endswith('.BO'):
        ticker = ticker + '.NS'

    print(f"  📥 Downloading {ticker}...")
    df = yf.download(ticker, start=DOWNLOAD_START, progress=False)

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel("Ticker")
    df.dropna(inplace=True)

    # Fetch sector context
    try:
        info = yf.Ticker(ticker).info
        sector = info.get('sector', 'Unknown')
    except Exception:
        sector = 'Unknown'
    df['Sector'] = sector

    return df


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 2: Download Macro Data (Global Context)
# ═══════════════════════════════════════════════════════════════════════════

def get_macro_data() -> pd.DataFrame:
    """
    Download macro indicators and compute daily features.
    Returns a DataFrame indexed by Date with 4 macro columns.
    """
    print("\n━━━ Downloading Macro Data ━━━")
    macro_frames = {}

    for name, yf_ticker in MACRO_TICKERS.items():
        try:
            print(f"  📥 {name} ({yf_ticker})...")
            raw = yf.download(yf_ticker, start=DOWNLOAD_START, progress=False)
            if isinstance(raw.columns, pd.MultiIndex):
                raw.columns = raw.columns.droplevel("Ticker")
            raw.dropna(inplace=True)

            if name == "india_vix":
                # VIX is already a level — use Close directly
                macro_frames[name] = raw[['Close']].rename(columns={'Close': 'india_vix'})
            elif name == "usdinr":
                # USD/INR daily close
                macro_frames[name] = raw[['Close']].rename(columns={'Close': 'usdinr'})
            elif name == "brent_crude":
                # Brent crude daily % change
                raw['brent_crude_pct_chg'] = raw['Close'].pct_change() * 100
                macro_frames[name] = raw[['brent_crude_pct_chg']]

            print(f"    ✅ {name}: {len(macro_frames[name])} rows")
        except Exception as e:
            print(f"    ⚠️ Failed to download {name}: {e}")

    if not macro_frames:
        print("  ❌ No macro data downloaded — returning empty DataFrame")
        return pd.DataFrame()

    # Merge all macro frames on Date (outer join to preserve all dates)
    macro_df = macro_frames[list(macro_frames.keys())[0]]
    for name in list(macro_frames.keys())[1:]:
        macro_df = macro_df.join(macro_frames[name], how='outer')

    # Forward-fill macro data (weekends/holidays cause gaps between different exchanges)
    macro_df.ffill(inplace=True)
    macro_df.dropna(inplace=True)

    macro_df.index.name = 'Date'
    print(f"  📊 Macro DataFrame: {len(macro_df)} rows, {list(macro_df.columns)}")
    return macro_df


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 3: Create Stock-Specific Features
# ═══════════════════════════════════════════════════════════════════════════

def create_features(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """
    Compute all stock-specific technical features for a single ticker.
    Does NOT apply T-1 lag here — that happens after macro merge.
    """
    # ── Existing features ──────────────────────────────────────────────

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

    # Historical Volatility (20-day, annualized)
    df['Log_Ret'] = np.log(df['Close'] / df['Close'].shift(1))
    df['HV_20'] = df['Log_Ret'].rolling(window=20).std() * np.sqrt(252) * 100

    # Distance from 200-SMA (%)
    df['SMA_200'] = df['Close'].rolling(window=200).mean()
    df['Dist_SMA_200'] = ((df['Close'] - df['SMA_200']) / df['SMA_200']) * 100

    # ── New stock-specific features ────────────────────────────────────

    # Volume ratio: today's volume vs 20-day average (measures unusual activity)
    df['volume_ratio_20d'] = df['Volume'] / df['Volume'].rolling(window=20, min_periods=1).mean()

    # Price relative to 52-week high (how far from peak — lower = deeper dip)
    df['price_to_52w_high'] = df['Close'] / df['Close'].rolling(window=252, min_periods=1).max()

    # Delivery percentage: from Bhavcopy parquet (NOT yfinance — yfinance doesn't have this)
    df['delivery_pct'] = np.nan  # Default to NaN
    clean_ticker = ticker.replace('.NS', '').replace('.BO', '')
    pq_path = os.path.join(EXTENDED_CACHE_DIR, f"{clean_ticker}.parquet")
    if os.path.exists(pq_path):
        try:
            bhav = pd.read_parquet(pq_path)
            if 'delivery_pct' in bhav.columns and 'date' in bhav.columns:
                bhav['date'] = pd.to_datetime(bhav['date'])
                bhav = bhav[['date', 'delivery_pct']].dropna()
                bhav.set_index('date', inplace=True)
                bhav.rename(columns={'delivery_pct': 'delivery_pct_bhav'}, inplace=True)
                df = df.join(bhav, how='left')
                df['delivery_pct'] = df['delivery_pct_bhav']
                df.drop(columns=['delivery_pct_bhav'], inplace=True, errors='ignore')
                non_null = df['delivery_pct'].notna().sum()
                if non_null > 0:
                    print(f"    📦 Delivery data merged: {non_null} rows")
                else:
                    print(f"    ⚠️ Delivery data all NaN for {clean_ticker}")
            else:
                print(f"    ⚠️ Parquet missing delivery_pct column for {clean_ticker}")
        except Exception as e:
            print(f"    ⚠️ Could not load Bhavcopy for {clean_ticker}: {e}")
    else:
        pass  # Silently skip — delivery_pct stays NaN

    # ── Target: 20-day forward return (%) ──────────────────────────────
    # This is a FORWARD-LOOKING value — do NOT shift it with T-1 lag later
    df['Target'] = (df['Close'].shift(-20) - df['Close']) / df['Close'] * 100

    df['Ticker'] = ticker

    # Drop helper columns, keep only what we need
    df.drop(columns=['Log_Ret', 'SMA_200'], inplace=True, errors='ignore')

    df.reset_index(inplace=True)

    return df


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 4: Main Pipeline
# ═══════════════════════════════════════════════════════════════════════════

# Columns that are features (will be lagged T-1)
STOCK_FEATURE_COLS = [
    'RSI_14', 'MACD_Hist', 'HV_20', 'Dist_SMA_200',
    'volume_ratio_20d', 'price_to_52w_high', 'delivery_pct'
]

MACRO_FEATURE_COLS = [
    'india_vix', 'usdinr', 'brent_crude_pct_chg'
]

ALL_FEATURE_COLS = STOCK_FEATURE_COLS + MACRO_FEATURE_COLS


def main():
    print("=" * 60)
    print(" ML DATA PREP v2 — Enhanced Feature Pipeline")
    print("=" * 60)

    # ── Step 1: Download macro data ──────────────────────────────────
    macro_df = get_macro_data()

    # ── Step 2: Process each stock ───────────────────────────────────
    print("\n━━━ Processing Stock Universe ━━━")
    all_data = []
    failed = []

    for i, ticker in enumerate(DYNAMIC_UNIVERSE):
        try:
            df = get_stock_data(ticker)

            # Need enough history for 200-SMA warmup
            if len(df) < 250:
                print(f"    ⚠️ {ticker}: only {len(df)} rows — skipping (need 250+)")
                failed.append(ticker)
                continue

            # Compute stock features
            feat_df = create_features(df, ticker if '.NS' in ticker or '.BO' in ticker else ticker + '.NS')

            # Merge macro features by Date
            if not macro_df.empty:
                feat_df['Date'] = pd.to_datetime(feat_df['Date'])
                feat_df = feat_df.merge(macro_df, left_on='Date', right_index=True, how='left')

            all_data.append(feat_df)
            print(f"  [{i+1}/{len(DYNAMIC_UNIVERSE)}] ✅ {ticker}: {len(feat_df)} rows")

        except Exception as e:
            print(f"  [{i+1}/{len(DYNAMIC_UNIVERSE)}] ❌ {ticker}: {e}")
            failed.append(ticker)

    if not all_data:
        print("\n❌ No data processed — aborting")
        return

    # ── Step 3: Concatenate all stocks ───────────────────────────────
    final_df = pd.concat(all_data, ignore_index=True)
    final_df['Date'] = pd.to_datetime(final_df['Date'])
    final_df.sort_values(by=['Ticker', 'Date'], inplace=True)

    print(f"\n  📊 Raw combined: {len(final_df)} rows")

    # ── Step 3.5: One-Hot Encode Sector ──────────────────────────────
    print("  🌐 One-Hot Encoding Sector...")
    final_df = pd.get_dummies(final_df, columns=['Sector'], prefix='sector')
    sector_cols = [c for c in final_df.columns if c.startswith('sector_')]
    for c in sector_cols:
        final_df[c] = final_df[c].astype(int)

    # ── Step 4: Apply T-1 lag to FEATURES ONLY (not Target) ─────────
    # CRITICAL: Shift features per-ticker so yesterday's data predicts today
    # Target is already forward-looking (shift(-20) at construction) — leave it alone
    print("  ⏳ Applying T-1 feature lag (per ticker)...")

    # Include sector_cols in features to lag (constant so it doesn't matter, but keeps them in output)
    global ALL_FEATURE_COLS
    ALL_FEATURE_COLS = ALL_FEATURE_COLS + sector_cols
    
    feature_cols_present = [c for c in ALL_FEATURE_COLS if c in final_df.columns]

    for col in feature_cols_present:
        final_df[col] = final_df.groupby('Ticker')[col].shift(1)

    # ── Step 5: Forward-fill minor gaps (max 2 days) ─────────────────
    for col in feature_cols_present:
        final_df[col] = final_df.groupby('Ticker')[col].ffill(limit=2)

    # ── Step 6: Date filter — only keep 2021-01-01 onward ────────────
    pre_filter = len(final_df)
    final_df = final_df[final_df['Date'] >= DATE_FILTER].copy()
    print(f"  📅 Date filter ({DATE_FILTER}+): {pre_filter} → {len(final_df)} rows")

    # ── Step 7: Drop rows where > 30% features are NaN ───────────────
    nan_threshold = 0.30
    feature_nan_count = final_df[feature_cols_present].isna().sum(axis=1)
    total_features = len(feature_cols_present)
    nan_pct = feature_nan_count / total_features

    pre_drop = len(final_df)
    final_df = final_df[nan_pct <= nan_threshold].copy()
    print(f"  🧹 NaN filter (>30%): {pre_drop} → {len(final_df)} rows dropped {pre_drop - len(final_df)}")

    # Also drop rows where Target is NaN (last 20 rows per ticker)
    final_df.dropna(subset=['Target'], inplace=True)

    # ── Step 8: Select output columns ────────────────────────────────
    output_cols = ['Date', 'Ticker', 'Close'] + feature_cols_present + ['Target']
    final_df = final_df[output_cols].copy()

    final_df.sort_values(by=['Date', 'Ticker'], inplace=True)
    final_df.reset_index(drop=True, inplace=True)

    # ── Step 9: Save ─────────────────────────────────────────────────
    final_df.to_csv(OUTPUT_FILE, index=False)

    # ── Summary ──────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print(" ✅ ML DATA PREP v2 COMPLETE")
    print("=" * 60)
    print(f"  📁 Output: {OUTPUT_FILE}")
    print(f"  📊 Total rows: {len(final_df):,}")
    print(f"  📊 Tickers: {final_df['Ticker'].nunique()}")
    print(f"  📅 Date range: {final_df['Date'].min().strftime('%Y-%m-%d')} → {final_df['Date'].max().strftime('%Y-%m-%d')}")
    print(f"  🔢 Features: {len(feature_cols_present)} ({', '.join(feature_cols_present)})")

    # NaN report per feature
    print("\n  ── Feature NaN Report ──")
    for col in feature_cols_present:
        nan_pct_col = final_df[col].isna().mean() * 100
        status = "✅" if nan_pct_col < 5 else "⚠️" if nan_pct_col < 30 else "❌"
        print(f"    {status} {col:25s}: {nan_pct_col:.1f}% NaN")

    if failed:
        print(f"\n  ⚠️ Failed tickers ({len(failed)}): {', '.join(failed)}")

    print("\n  First 5 rows:")
    print(final_df.head().to_string(index=False))


if __name__ == "__main__":
    main()
