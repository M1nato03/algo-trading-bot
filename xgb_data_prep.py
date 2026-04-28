"""
xgb_data_prep.py — XGBoost Challenger Feature Pipeline
═══════════════════════════════════════════════════════
Builds a STRICTLY PRUNED 8-feature matrix to fight the Curse of Dimensionality.

Compared to ml_data_prep.py (19 features with macro + sector dummies), this
pipeline uses only 8 carefully chosen, orthogonal signals.

Key architectural decisions:
  • Drops: USD/INR, Brent, S&P500, all one-hot sector dummies, MACD_Signal, MACD_Hist
  • Adds:  Volatility_Risk_Premium = india_vix - HV_20  (institutional fear gauge)
  • Keeps: delivery_pct_Zscore (20-day rolling Z-score of T-1 bhav data)
  • MACD: base line only (EMA12 - EMA26), no signal or histogram

All features are lagged T-1 (yesterday predicts today).
Target: 1 if 20-day forward return > 2%, else 0.
Output: xgb_features.csv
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

# ── Paths ────────────────────────────────────────────────────────────────────
SCRIPT_DIR        = os.path.dirname(os.path.abspath(__file__))
EXTENDED_CACHE_DIR = os.path.join(SCRIPT_DIR, "extended_data_cache")
OUTPUT_FILE       = os.path.join(SCRIPT_DIR, "xgb_features.csv")

# ── Date boundaries ───────────────────────────────────────────────────────────
# Start from 2020-01-01 to give 200-day SMA + 252-day 52w high warmup room
DOWNLOAD_START = "2020-01-01"
DATE_FILTER    = "2021-01-01"   # Drop rows before this (post-warmup only)

# ── Target threshold (identical to RF champion) ───────────────────────────────
TARGET_THRESHOLD_PCT = 2.0      # 1 if 20-day forward return > 2%

# ── The 8 Final XGBoost Feature Names ─────────────────────────────────────────
XGB_FEATURES = [
    'RSI_14',
    'MACD',                    # Base MACD line only (EMA12 - EMA26)
    'Dist_SMA_200',
    'delivery_pct_Zscore',     # 20-day rolling Z-score of bhav delivery %
    'Sector_Relative_Strength',# Stock's 20-day return vs NIFTY 50's 20-day return
    'price_to_52w_high',
    'volume_ratio_20d',
    'Volatility_Risk_Premium', # india_vix - HV_20 (fear premium over realized vol)
]


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 1: Macro — fetch india_vix only (we need it for VRP calculation)
# ═══════════════════════════════════════════════════════════════════════════════

def get_india_vix() -> pd.Series:
    """
    Download India VIX (^INDIAVIX) and return as a pandas Series indexed by Date.
    India VIX represents the market's implied 30-day expected volatility (annualized %).
    """
    print("━━━ Downloading India VIX (^INDIAVIX) ━━━")
    try:
        raw = yf.download("^INDIAVIX", start=DOWNLOAD_START, progress=False)
        if isinstance(raw.columns, pd.MultiIndex):
            raw.columns = raw.columns.droplevel("Ticker")
        raw.dropna(inplace=True)
        vix = raw['Close'].rename('india_vix')
        print(f"  ✅ India VIX: {len(vix)} rows")
        return vix
    except Exception as e:
        print(f"  ❌ Failed to download India VIX: {e}")
        return pd.Series(dtype=float, name='india_vix')


def get_nifty_50() -> pd.Series:
    """
    Download NIFTY 50 (^NSEI) to compute Sector Relative Strength.
    Returns a Series of Close prices indexed by Date.
    """
    print("━━━ Downloading NIFTY 50 (^NSEI) for Sector Relative Strength ━━━")
    try:
        raw = yf.download("^NSEI", start=DOWNLOAD_START, progress=False)
        if isinstance(raw.columns, pd.MultiIndex):
            raw.columns = raw.columns.droplevel("Ticker")
        raw.dropna(inplace=True)
        nifty = raw['Close'].rename('nifty_close')
        print(f"  ✅ NIFTY 50: {len(nifty)} rows")
        return nifty
    except Exception as e:
        print(f"  ❌ Failed to download NIFTY 50: {e}")
        return pd.Series(dtype=float, name='nifty_close')


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 2: Stock data download
# ═══════════════════════════════════════════════════════════════════════════════

def get_stock_data(ticker: str) -> pd.DataFrame:
    """
    Download OHLCV data from yfinance for a single ticker.
    Handles .NS suffix and yfinance v0.2+ multi-level column bug.
    """
    if not ticker.endswith('.NS') and not ticker.endswith('.BO'):
        ticker = ticker + '.NS'

    raw = yf.download(ticker, start=DOWNLOAD_START, progress=False, auto_adjust=True)

    # Fix yfinance v0.2+ MultiIndex column bug
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.droplevel("Ticker")

    raw.dropna(inplace=True)
    return raw


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 3: Feature Engineering (the pruned 8-feature set)
# ═══════════════════════════════════════════════════════════════════════════════

def create_xgb_features(
    df: pd.DataFrame,
    ticker: str,
    india_vix: pd.Series,
    nifty_close: pd.Series
) -> pd.DataFrame:
    """
    Engineer all 8 XGBoost features for a single ticker.

    Parameters
    ----------
    df          : OHLCV DataFrame from yfinance (index = Date)
    ticker      : Full ticker string e.g. 'RELIANCE.NS'
    india_vix   : India VIX daily close series indexed by Date
    nifty_close : NIFTY 50 daily close series indexed by Date

    Returns
    -------
    DataFrame with Date, Ticker, Close, all 8 features, and Target columns.
    """
    df = df.copy()
    # CRITICAL: Normalize the DatetimeIndex to pure calendar dates (00:00:00).
    # yfinance NSE data arrives with a time offset (e.g. 05:30:00 IST or 00:00:00 UTC),
    # while the Bhavcopy parquet stores plain dates at 00:00:00.
    # .tz_localize(None) strips timezone; .normalize() strips the time component.
    # Without normalize(), '2024-01-15 05:30:00' != '2024-01-15 00:00:00' and
    # reindex() returns 100% NaN — the root cause of the delivery merge failure.
    df.index = pd.to_datetime(df.index).tz_localize(None).normalize()

    # ── 1. RSI-14 (Wilder's smoothing) ─────────────────────────────────────
    delta    = df['Close'].diff()
    up       = delta.clip(lower=0)
    down     = -1 * delta.clip(upper=0)
    ema_up   = up.ewm(com=13, adjust=False).mean()
    ema_down = down.ewm(com=13, adjust=False).mean()
    rs       = ema_up / ema_down
    df['RSI_14'] = 100 - (100 / (1 + rs))

    # ── 2. MACD base line ONLY (EMA12 - EMA26, no signal/histogram) ────────
    # Dropping MACD_Signal and MACD_Hist eliminates autocorrelation between
    # the three MACD variants that inflated RF feature importance artificially.
    ema12      = df['Close'].ewm(span=12, adjust=False).mean()
    ema26      = df['Close'].ewm(span=26, adjust=False).mean()
    df['MACD'] = ema12 - ema26

    # ── 3. HV_20 — 20-day Historical Volatility (annualized %) ─────────────
    # Used in the VRP calculation below; NOT included as a standalone feature.
    log_ret    = np.log(df['Close'] / df['Close'].shift(1))
    df['HV_20_raw'] = log_ret.rolling(window=20).std() * np.sqrt(252) * 100

    # ── 4. Dist_SMA_200 — % distance from 200-day SMA ─────────────────────
    sma200         = df['Close'].rolling(window=200).mean()
    df['Dist_SMA_200'] = ((df['Close'] - sma200) / sma200) * 100

    # ── 5. price_to_52w_high — how far from 52-week peak ──────────────────
    df['price_to_52w_high'] = df['Close'] / df['Close'].rolling(window=252, min_periods=1).max()

    # ── 6. volume_ratio_20d — today's volume vs 20-day average ────────────
    df['volume_ratio_20d'] = (
        df['Volume'] / df['Volume'].rolling(window=20, min_periods=1).mean()
    )

    # ── 7. Volatility Risk Premium (VRP) ────────────────────────────────────
    # VRP = India VIX (implied vol) minus HV_20 (realized vol).
    # Positive VRP: market fears MORE than what has been realized →
    #   historically a MEAN-REVERSION opportunity (fear premium unwind).
    # Negative VRP: realized vol exceeds implied → potential breakout regime.
    # Normalize VIX index to date-only (00:00:00) before reindex
    vix_idx = india_vix.copy()
    vix_idx.index = pd.to_datetime(vix_idx.index).tz_localize(None).normalize()
    vix_aligned = vix_idx.reindex(df.index, method='ffill')
    df['Volatility_Risk_Premium'] = vix_aligned - df['HV_20_raw']

    # ── 8. Sector Relative Strength ─────────────────────────────────────────
    # Stock's 20-day return vs NIFTY 50's 20-day return.
    # Measures whether this stock is outperforming or underperforming the index.
    # Normalize NIFTY index to date-only (00:00:00) before reindex
    nifty_idx = nifty_close.copy()
    nifty_idx.index = pd.to_datetime(nifty_idx.index).tz_localize(None).normalize()
    nifty_aligned = nifty_idx.reindex(df.index, method='ffill')
    stock_ret20   = df['Close'].pct_change(20) * 100
    nifty_ret20   = nifty_aligned.pct_change(20) * 100
    df['Sector_Relative_Strength'] = stock_ret20 - nifty_ret20

    # ── 9. delivery_pct_Zscore — 20-day rolling Z-score of bhav data ───────
    # CRITICAL: Fetch raw delivery_pct from local Bhavcopy parquet cache.
    # Calculate rolling 20-day Z-score to match the model expectation exactly.
    # We use raw delivery_pct from T-1 parquet; the actual T-1 lag is applied
    # globally in the main pipeline below.
    df['delivery_pct_Zscore'] = np.nan
    clean_ticker = ticker.replace('.NS', '').replace('.BO', '')
    pq_path = os.path.join(EXTENDED_CACHE_DIR, f"{clean_ticker}.parquet")
    if os.path.exists(pq_path):
        try:
            bhav = pd.read_parquet(pq_path)
            if 'delivery_pct' in bhav.columns and 'date' in bhav.columns:
                # Normalize bhav dates to 00:00:00 — must match df.index which
                # was also normalized above. This is the critical alignment step.
                bhav['date'] = pd.to_datetime(bhav['date']).dt.tz_localize(None).dt.normalize()
                bhav = bhav[['date', 'delivery_pct']].dropna()
                bhav.set_index('date', inplace=True)
                bhav.sort_index(inplace=True)

                # Compute rolling 20-day Z-score on the raw delivery_pct
                roll_mean = bhav['delivery_pct'].rolling(window=20, min_periods=5).mean()
                roll_std  = bhav['delivery_pct'].rolling(window=20, min_periods=5).std()
                bhav['delivery_pct_Zscore'] = (bhav['delivery_pct'] - roll_mean) / roll_std.replace(0, np.nan)

                # Both bhav index and df.index are now tz-naive — reindex matches correctly
                zscore_series = bhav['delivery_pct_Zscore'].reindex(df.index, method='ffill')
                df['delivery_pct_Zscore'] = zscore_series

                non_null = df['delivery_pct_Zscore'].notna().sum()
                print(f"    📦 delivery_pct_Zscore merged: {non_null} rows for {clean_ticker}")
            else:
                print(f"    ⚠️ Parquet missing delivery_pct for {clean_ticker}")
        except Exception as e:
            print(f"    ⚠️ Could not load Bhavcopy for {clean_ticker}: {e}")
    # If parquet doesn't exist, delivery_pct_Zscore stays NaN (handled downstream)

    # ── 10. Target: 20-day forward return (NOT shifted — already forward-looking) ──
    df['Target'] = (df['Close'].shift(-20) - df['Close']) / df['Close'] * 100

    df['Ticker'] = ticker

    # Drop intermediate helper columns
    df.drop(columns=['HV_20_raw'], inplace=True, errors='ignore')

    df.reset_index(inplace=True)
    df.rename(columns={'index': 'Date'}, inplace=True)
    if 'Date' not in df.columns and df.index.name == 'Date':
        df.reset_index(inplace=True)

    return df


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 4: Main Pipeline
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    print("=" * 65)
    print(" XGB DATA PREP — Pruned 8-Feature Pipeline (XGBoost Challenger)")
    print("=" * 65)

    # ── Step 1: Download shared macro data ───────────────────────────────
    india_vix    = get_india_vix()
    nifty_close  = get_nifty_50()

    if india_vix.empty:
        print("  ❌ India VIX download failed — cannot compute VRP. Aborting.")
        sys.exit(1)

    # ── Step 2: Process each stock ───────────────────────────────────────
    print("\n━━━ Processing Stock Universe ━━━")
    all_data = []
    failed   = []

    for i, ticker in enumerate(DYNAMIC_UNIVERSE):
        # Ensure .NS suffix
        full_ticker = ticker if (ticker.endswith('.NS') or ticker.endswith('.BO')) else ticker + '.NS'
        try:
            print(f"  [{i+1}/{len(DYNAMIC_UNIVERSE)}] 📥 {full_ticker}...")
            raw_df = get_stock_data(full_ticker)

            # Need enough history for 200-SMA + 52w high warmup
            if len(raw_df) < 250:
                print(f"    ⚠️ Only {len(raw_df)} rows — skipping (need 250+)")
                failed.append(full_ticker)
                continue

            feat_df = create_xgb_features(raw_df, full_ticker, india_vix, nifty_close)
            all_data.append(feat_df)
            print(f"    ✅ {full_ticker}: {len(feat_df)} rows engineered")

        except Exception as e:
            print(f"  [{i+1}/{len(DYNAMIC_UNIVERSE)}] ❌ {full_ticker}: {e}")
            failed.append(full_ticker)

    if not all_data:
        print("\n❌ No data processed — aborting")
        sys.exit(1)

    # ── Step 3: Concatenate ───────────────────────────────────────────────
    final_df = pd.concat(all_data, ignore_index=True)
    final_df['Date'] = pd.to_datetime(final_df['Date'])
    final_df.sort_values(by=['Ticker', 'Date'], inplace=True)
    print(f"\n  📊 Raw combined rows: {len(final_df):,}")

    # ── Step 4: Apply T-1 feature lag (per ticker, prevents look-ahead) ──
    # CRITICAL: Shift ALL feature columns by 1 day per ticker.
    # This ensures yesterday's indicators predict today's forward return.
    print("  ⏳ Applying T-1 feature lag (per ticker)...")
    feature_cols_present = [c for c in XGB_FEATURES if c in final_df.columns]

    for col in feature_cols_present:
        final_df[col] = final_df.groupby('Ticker')[col].shift(1)

    # ── Step 5: Forward-fill minor gaps (max 2 days) ─────────────────────
    for col in feature_cols_present:
        final_df[col] = final_df.groupby('Ticker')[col].ffill(limit=2)

    # ── Step 6: Date filter — keep only 2021-01-01 onward ─────────────────
    pre_filter = len(final_df)
    final_df = final_df[final_df['Date'] >= DATE_FILTER].copy()
    print(f"  📅 Date filter ({DATE_FILTER}+): {pre_filter} → {len(final_df)} rows")

    # ── Step 7: Create binary Signal column ──────────────────────────────
    final_df['Signal'] = (final_df['Target'] > TARGET_THRESHOLD_PCT).astype(int)
    buy_pct = final_df['Signal'].mean() * 100
    print(f"  🎯 Signal balance: {buy_pct:.1f}% BUY (1), {100-buy_pct:.1f}% HOLD (0)")

    # ── Step 8: Drop rows where Target is NaN (last 20 bars per ticker) ──
    pre_target = len(final_df)
    final_df.dropna(subset=['Target'], inplace=True)
    print(f"  🧹 Dropped {pre_target - len(final_df)} rows with NaN Target")

    # ── Step 9: NaN Report (NO row deletion on features) ─────────────────
    # XGBoost handles missing feature values natively via its built-in
    # sparse-aware split logic. We do NOT drop rows with NaN features.
    # delivery_pct_Zscore may be NaN for many tickers — that is expected and safe.
    # Only rows where the TARGET is NaN are deleted (done in Step 8 above).
    nan_count_per_row = final_df[feature_cols_present].isna().sum(axis=1)
    rows_with_any_nan = (nan_count_per_row > 0).sum()
    print(f"  ℹ️  Rows with ≥1 NaN feature: {rows_with_any_nan:,} "
          f"(kept — XGBoost handles NaNs natively)")

    # ── Step 10: Select and order output columns ──────────────────────────
    output_cols = ['Date', 'Ticker', 'Close'] + feature_cols_present + ['Target', 'Signal']
    output_cols = [c for c in output_cols if c in final_df.columns]
    final_df = final_df[output_cols].copy()

    final_df.sort_values(by=['Date', 'Ticker'], inplace=True)
    final_df.reset_index(drop=True, inplace=True)

    # ── Step 11: Save ─────────────────────────────────────────────────────
    final_df.to_csv(OUTPUT_FILE, index=False)

    # ── Summary ──────────────────────────────────────────────────────────
    print("\n" + "=" * 65)
    print(" ✅ XGB DATA PREP COMPLETE")
    print("=" * 65)
    print(f"  📁 Output:     {OUTPUT_FILE}")
    print(f"  📊 Total rows: {len(final_df):,}")
    print(f"  📊 Tickers:    {final_df['Ticker'].nunique()}")
    print(f"  📅 Date range: {final_df['Date'].min().strftime('%Y-%m-%d')} → "
          f"{final_df['Date'].max().strftime('%Y-%m-%d')}")
    print(f"  🔢 Features:   {len(feature_cols_present)} ({', '.join(feature_cols_present)})")

    # NaN report per feature
    print("\n  ── Feature NaN Report ──")
    for col in feature_cols_present:
        nan_pct_col = final_df[col].isna().mean() * 100
        status = "✅" if nan_pct_col < 5 else "⚠️" if nan_pct_col < 30 else "❌"
        print(f"    {status} {col:30s}: {nan_pct_col:.1f}% NaN")

    if failed:
        print(f"\n  ⚠️ Failed tickers ({len(failed)}): {', '.join(failed)}")

    print("\n  First 5 rows:")
    print(final_df.head().to_string(index=False))


if __name__ == "__main__":
    main()
