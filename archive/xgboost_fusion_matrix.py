"""
xgboost_fusion_matrix.py - Quant Sniper v8 XGBoost Fusion Matrix

Builds the supervised training matrix for the XGBoost sentiment meta-classifier.

Output:
    archive/xgboost_training_matrix.csv

Core rules enforced here:
    - Calculate the price/macro feature set, including Phase 7 squeeze and
      accumulation features.
    - Calculate NSE_delivery_pct, then feed only delivery_pct_Zscore to the model.
    - Merge FinBERT sentiment without look-ahead by assigning each headline to the
      next tradable session. Weekend news therefore becomes Monday-open sentiment.
    - Target_1D/3D/5D/10D/20D are forward close-to-close returns.
    - Is_Prof_* labels require horizon-specific friction-adjusted hurdle rates.
"""

from __future__ import annotations

import sys
import time
import warnings
import json
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Dict, Iterable, Optional
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
import yfinance as yf
from pandas.tseries.offsets import BDay

warnings.filterwarnings("ignore")

ARCHIVE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ARCHIVE_DIR.parent
EXTENDED_CACHE_DIR = PROJECT_ROOT / "extended_data_cache"
SENTIMENT_FILE = ARCHIVE_DIR / "scored_historical_news.csv"
OUTPUT_FILE = ARCHIVE_DIR / "xgboost_training_matrix.csv"
RAW_NIFTY500_CACHE_FILE = ARCHIVE_DIR / "raw_nifty500_cache.csv"
UNIVERSE_METADATA_FILE = ARCHIVE_DIR / "universe_metadata.json"

DOWNLOAD_START = "2020-01-01"
DATE_FILTER = "2021-01-01"
MIN_PRICE_ROWS = 260
NIFTY_CONSTITUENTS_URL = (
    "https://www.niftyindices.com/IndexConstituent/ind_nifty50list.csv"
)
YF_BATCH_SIZE = 50
YF_BATCH_SLEEP_SECONDS = 2.0
CACHE_MAX_AGE_HOURS = 24
MIN_CACHE_SYMBOL_COVERAGE_RATIO = 0.80
MIN_AVG_DAILY_VOLUME = 500_000
MIN_AVG_CLOSE_PRICE = 50.0
HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    ),
    "Accept": "text/csv,application/csv,text/plain,*/*",
}

ORTHOGONAL_FEATURES = [
    "RSI_14",
    "MACD_Hist",
    "HV_20",
    "Dist_SMA_200",
    "Dist_to_SMA200",
    "india_vix",
    "brent_crude_pct",
    "usdinr_change",
    "volume_ratio_20d",
    "price_to_52w_high",
    "sector_relative_strength",
    "Sector",
    "Log_Market_Cap",
    "Sector_Relative_RSI",
    "BBW_20",
    "OBV_ROC_5D",
]

ALPHA_FEATURES = [
    "delivery_pct_Zscore",
    "Sentiment_Score_Lag1",
]

TARGET_HORIZONS = [1, 3, 5, 10, 20]
TARGET_RETURN_HURDLES = {
    1: 0.002,
    3: 0.004,
    5: 0.006,
    10: 0.010,
    20: 0.020,
}
TARGET_COLUMNS = [f"Target_{horizon}D" for horizon in TARGET_HORIZONS]
LABEL_COLUMNS = [f"Is_Prof_{horizon}D" for horizon in TARGET_HORIZONS]

OUTPUT_COLUMNS = [
    "Date",
    "Ticker",
    "Close",
    "Low",
    "ATR_14",
    "Nifty_Regime_Bull",
    "NSE_delivery_pct",
    *ORTHOGONAL_FEATURES,
    *ALPHA_FEATURES,
    *TARGET_COLUMNS,
    *LABEL_COLUMNS,
]

SECTOR_INDEX_SYMBOLS = {
    "AUTO": "^CNXAUTO",
    "BANKING": "^NSEBANK",
    "CEMENT": "^CNXINFRA",
    "CONSUMER": "^CNXFMCG",
    "ENERGY": "^CNXENERGY",
    "FMCG": "^CNXFMCG",
    "HEALTHCARE": "^CNXPHARMA",
    "INFRA": "^CNXINFRA",
    "IT": "^CNXIT",
    "METALS": "^CNXMETAL",
    "PHARMA": "^CNXPHARMA",
    "POWER": "^CNXENERGY",
}

DATE_COLUMN_CANDIDATES = [
    "Date",
    "date",
    "Published",
    "published",
    "published_at",
    "pubDate",
    "timestamp",
    "created_at",
]

SENTIMENT_COLUMN_CANDIDATES = [
    "Net_Sentiment",
    "Sentiment_Score",
    "sentiment_score",
    "score",
    "weighted",
    "raw",
]


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def load_project_universe_fallback() -> list[str]:
    sys.path.insert(0, str(PROJECT_ROOT))
    try:
        from universe import DYNAMIC_UNIVERSE

        return [to_yfinance_symbol(t) for t in DYNAMIC_UNIVERSE]
    except Exception as exc:
        print(f"WARN: Could not import DYNAMIC_UNIVERSE from universe.py: {exc}")
        return [to_yfinance_symbol(t) for t in ["RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK"]]


def detect_symbol_column(columns: Iterable[str]) -> Optional[str]:
    for candidate in ["Symbol", "SYMBOL", "symbol", "Ticker", "ticker"]:
        if candidate in columns:
            return candidate
    lower_lookup = {str(col).lower(): col for col in columns}
    return lower_lookup.get("symbol") or lower_lookup.get("ticker")


def fetch_nifty_yfinance_symbols() -> list[str]:
    """
    Fetch current Nifty 50 constituents from the official Nifty Indices CSV.

    Returns symbols in yfinance format, e.g. RELIANCE.NS.
    """
    request = Request(NIFTY_CONSTITUENTS_URL, headers=HTTP_HEADERS)
    with urlopen(request, timeout=30) as response:
        content = response.read()

    constituents = pd.read_csv(BytesIO(content))
    symbol_col = detect_symbol_column(constituents.columns)
    if not symbol_col:
        raise ValueError(
            f"Nifty 50 CSV has no symbol column. Columns: {list(constituents.columns)}"
        )

    symbols = (
        constituents[symbol_col]
        .dropna()
        .map(normalize_ticker)
        .drop_duplicates()
        .sort_values()
        .map(to_yfinance_symbol)
        .tolist()
    )
    if len(symbols) < 45:
        raise ValueError(
            f"Nifty 50 constituent fetch returned only {len(symbols)} symbols."
        )

    return symbols


def load_universe() -> list[str]:
    try:
        symbols = fetch_nifty_yfinance_symbols()
        print(f"Loaded Nifty 50 universe: {len(symbols)} symbols")
        return symbols
    except Exception as exc:
        print(f"WARN: Could not fetch Nifty 50 universe: {exc}")
        fallback = load_project_universe_fallback()
        print(f"WARN: Falling back to local universe: {len(fallback)} symbols")
        return fallback


def load_sector_map() -> Dict[str, str]:
    sys.path.insert(0, str(PROJECT_ROOT))
    try:
        from sector_map import SECTOR_MAP

        return {normalize_ticker(k): str(v).upper() for k, v in SECTOR_MAP.items()}
    except Exception as exc:
        print(f"WARN: Could not import SECTOR_MAP from sector_map.py: {exc}")
        return {}


def normalize_ticker(ticker: str) -> str:
    return (
        str(ticker)
        .strip()
        .upper()
        .replace(".NS", "")
        .replace(".BO", "")
    )


def to_yfinance_symbol(ticker: str) -> str:
    clean = normalize_ticker(ticker)
    if clean.startswith("^") or clean.endswith("=X") or clean.endswith("=F"):
        return clean
    return f"{clean}.NS"


def load_universe_metadata() -> pd.DataFrame:
    columns = ["Ticker", "Sector", "marketCap"]
    if not UNIVERSE_METADATA_FILE.exists():
        print(
            f"WARN: {UNIVERSE_METADATA_FILE.name} not found; "
            "Sector defaults to Unknown and marketCap defaults to 0."
        )
        return pd.DataFrame(columns=columns)

    try:
        with UNIVERSE_METADATA_FILE.open("r", encoding="utf-8") as f:
            payload = json.load(f)
    except Exception as exc:
        print(f"WARN: Could not read {UNIVERSE_METADATA_FILE.name}: {exc}")
        return pd.DataFrame(columns=columns)

    if not isinstance(payload, dict):
        print(f"WARN: {UNIVERSE_METADATA_FILE.name} is not a JSON dictionary.")
        return pd.DataFrame(columns=columns)

    rows = []
    for key, value in payload.items():
        value = value if isinstance(value, dict) else {}
        ticker = normalize_ticker(value.get("ticker") or value.get("yfinance_symbol") or key)
        if not ticker:
            continue

        sector = value.get("sector") or "Unknown"
        market_cap = pd.to_numeric(value.get("marketCap", 0), errors="coerce")
        if pd.isna(market_cap):
            market_cap = 0

        rows.append(
            {
                "Ticker": ticker,
                "Sector": str(sector).strip() or "Unknown",
                "marketCap": float(market_cap),
            }
        )

    if not rows:
        return pd.DataFrame(columns=columns)

    metadata = pd.DataFrame(rows)
    metadata = metadata.drop_duplicates(subset=["Ticker"], keep="last")
    print(f"Loaded universe metadata: {len(metadata):,} tickers")
    return metadata[columns]


def add_metadata_features(matrix: pd.DataFrame, metadata: pd.DataFrame) -> pd.DataFrame:
    matrix = matrix.copy()
    matrix["Ticker"] = matrix["Ticker"].map(normalize_ticker)

    if not metadata.empty:
        matrix = matrix.merge(metadata, on="Ticker", how="left")
    else:
        matrix["Sector"] = "Unknown"
        matrix["marketCap"] = 0.0

    matrix["Sector"] = matrix["Sector"].fillna("Unknown").astype(str).str.strip()
    matrix.loc[matrix["Sector"] == "", "Sector"] = "Unknown"

    market_cap = pd.to_numeric(matrix["marketCap"], errors="coerce").fillna(0.0)
    positive_market_cap = market_cap.where(market_cap > 0)
    matrix["Log_Market_Cap"] = np.log(positive_market_cap).fillna(0.0)
    matrix = matrix.drop(columns=["marketCap"], errors="ignore")
    matrix["Sector"] = matrix["Sector"].astype("category")
    return matrix


def add_sector_relative_rsi(matrix: pd.DataFrame) -> pd.DataFrame:
    matrix = matrix.copy()

    if isinstance(matrix["Sector"].dtype, pd.CategoricalDtype):
        if "Unknown" not in matrix["Sector"].cat.categories:
            matrix["Sector"] = matrix["Sector"].cat.add_categories(["Unknown"])
        matrix["Sector"] = matrix["Sector"].fillna("Unknown")
    else:
        matrix["Sector"] = matrix["Sector"].fillna("Unknown")

    matrix["Sector"] = matrix["Sector"].astype(str).str.strip()
    matrix.loc[matrix["Sector"] == "", "Sector"] = "Unknown"
    matrix["Sector"] = matrix["Sector"].astype("category")

    grouped_rsi = matrix.groupby(["Date", "Sector"], observed=True)["RSI_14"]
    sector_mean = grouped_rsi.transform("mean")
    sector_std = grouped_rsi.transform("std").replace(0, np.nan)
    zscore = (matrix["RSI_14"] - sector_mean) / sector_std

    matrix["Sector_Relative_RSI"] = (
        zscore.replace([np.inf, -np.inf], np.nan).fillna(0.0)
    )
    return matrix


def normalize_index(index: pd.Index) -> pd.DatetimeIndex:
    return pd.to_datetime(index).tz_localize(None).normalize()


def flatten_yfinance_columns(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        if "Ticker" in df.columns.names:
            df.columns = df.columns.droplevel("Ticker")
        else:
            df.columns = df.columns.get_level_values(0)
    return df


def download_ohlcv(symbol: str) -> pd.DataFrame:
    raw = yf.download(
        symbol,
        start=DOWNLOAD_START,
        auto_adjust=True,
        progress=False,
        threads=False,
    )
    raw = flatten_yfinance_columns(raw)
    if raw.empty:
        return raw

    raw.index = normalize_index(raw.index)
    raw = raw[~raw.index.duplicated(keep="last")].sort_index()
    needed = ["Open", "High", "Low", "Close", "Volume"]
    missing = [col for col in needed if col not in raw.columns]
    if missing:
        raise ValueError(f"{symbol} missing OHLCV columns: {missing}")
    return raw[needed].dropna(subset=["Close"])


def chunked(items: list[str], size: int) -> Iterable[list[str]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def is_cache_fresh(path: Path, max_age_hours: int = CACHE_MAX_AGE_HOURS) -> bool:
    if not path.exists():
        return False
    modified_at = datetime.fromtimestamp(path.stat().st_mtime)
    return datetime.now() - modified_at < timedelta(hours=max_age_hours)


def standardize_ohlcv_frame(frame: pd.DataFrame, symbol: str) -> pd.DataFrame:
    needed = ["Open", "High", "Low", "Close", "Volume"]
    clean = normalize_ticker(symbol)

    if frame.empty:
        return pd.DataFrame(columns=["Date", "Ticker", *needed])

    frame = frame.copy()
    frame.columns = [str(col) for col in frame.columns]
    missing = [col for col in needed if col not in frame.columns]
    if missing:
        print(f"    WARN: {symbol} missing OHLCV columns in batch: {missing}")
        return pd.DataFrame(columns=["Date", "Ticker", *needed])

    frame.index = normalize_index(frame.index)
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    out = frame[needed].dropna(subset=["Close"]).copy()
    out.insert(0, "Ticker", clean)
    out = out.reset_index().rename(columns={"index": "Date"})
    return out


def extract_symbol_frame(raw: pd.DataFrame, symbol: str, batch_symbols: list[str]) -> pd.DataFrame:
    if raw.empty:
        return pd.DataFrame()

    if not isinstance(raw.columns, pd.MultiIndex):
        if len(batch_symbols) == 1:
            return raw.copy()
        return pd.DataFrame()

    level0 = set(map(str, raw.columns.get_level_values(0)))
    level1 = set(map(str, raw.columns.get_level_values(1)))

    if symbol in level0:
        return raw[symbol].copy()
    if symbol in level1:
        return raw.xs(symbol, axis=1, level=1).copy()
    return pd.DataFrame()


def yfinance_batch_to_long(raw: pd.DataFrame, batch_symbols: list[str]) -> pd.DataFrame:
    frames = []
    for symbol in batch_symbols:
        symbol_frame = extract_symbol_frame(raw, symbol, batch_symbols)
        standardized = standardize_ohlcv_frame(symbol_frame, symbol)
        if not standardized.empty:
            frames.append(standardized)

    if not frames:
        return pd.DataFrame(columns=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"])
    return pd.concat(frames, ignore_index=True)


def load_raw_price_cache(expected_symbols: list[str]) -> Optional[pd.DataFrame]:
    if not is_cache_fresh(RAW_NIFTY500_CACHE_FILE):
        return None

    try:
        cached = pd.read_csv(RAW_NIFTY500_CACHE_FILE)
    except Exception as exc:
        print(f"WARN: Could not read {RAW_NIFTY500_CACHE_FILE.name}: {exc}")
        return None

    required = ["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]
    missing_cols = [col for col in required if col not in cached.columns]
    if missing_cols:
        print(f"WARN: Raw cache missing columns {missing_cols}; refreshing.")
        return None

    cached["Date"] = pd.to_datetime(cached["Date"], errors="coerce")
    cached["Ticker"] = cached["Ticker"].map(normalize_ticker)
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        cached[col] = pd.to_numeric(cached[col], errors="coerce")

    cached = cached.dropna(subset=["Date", "Ticker", "Close"])
    cached["Date"] = cached["Date"].dt.normalize()

    expected_clean = {normalize_ticker(symbol) for symbol in expected_symbols}
    cached_clean = set(cached["Ticker"].dropna().unique())
    missing_tickers = sorted(expected_clean - cached_clean)
    if missing_tickers:
        coverage_ratio = (len(expected_clean) - len(missing_tickers)) / max(len(expected_clean), 1)
        print(
            f"WARN: Raw cache is fresh but missing {len(missing_tickers)} "
            f"expected tickers ({coverage_ratio:.1%} coverage)."
        )
        if coverage_ratio < MIN_CACHE_SYMBOL_COVERAGE_RATIO:
            print("WARN: Cache coverage is too low; refreshing raw yfinance cache.")
            return None

    cached = cached[cached["Ticker"].isin(expected_clean)].copy()
    if cached.empty:
        print("WARN: Raw cache has no rows for the requested universe; refreshing.")
        return None

    print(
        f"Loaded fresh raw price cache for requested universe: "
        f"{RAW_NIFTY500_CACHE_FILE} ({len(cached):,} rows, "
        f"{cached['Ticker'].nunique():,} tickers)"
    )
    return cached.sort_values(["Ticker", "Date"]).reset_index(drop=True)


def download_price_panel(symbols: list[str]) -> pd.DataFrame:
    cached = load_raw_price_cache(symbols)
    if cached is not None:
        return cached

    print(
        f"Downloading OHLCV for {len(symbols)} symbols from yfinance "
        f"in batches of {YF_BATCH_SIZE}..."
    )
    frames = []
    batches = list(chunked(symbols, YF_BATCH_SIZE))
    for batch_no, batch_symbols in enumerate(batches, start=1):
        print(f"  Batch {batch_no}/{len(batches)}: {len(batch_symbols)} symbols")
        try:
            raw = yf.download(
                tickers=batch_symbols,
                start=DOWNLOAD_START,
                auto_adjust=True,
                progress=False,
                threads=True,
                group_by="ticker",
            )
            batch_long = yfinance_batch_to_long(raw, batch_symbols)
            if not batch_long.empty:
                frames.append(batch_long)
        except Exception as exc:
            print(f"    WARN: Batch {batch_no} failed: {exc}")

        if batch_no < len(batches):
            time.sleep(YF_BATCH_SLEEP_SECONDS)

    if not frames:
        raise RuntimeError("No yfinance OHLCV data was downloaded.")

    panel = pd.concat(frames, ignore_index=True)
    panel["Date"] = pd.to_datetime(panel["Date"]).dt.normalize()
    panel["Ticker"] = panel["Ticker"].map(normalize_ticker)
    panel = panel.drop_duplicates(subset=["Date", "Ticker"], keep="last")
    panel = panel.sort_values(["Ticker", "Date"]).reset_index(drop=True)
    panel.to_csv(RAW_NIFTY500_CACHE_FILE, index=False)
    print(f"Saved raw price cache: {RAW_NIFTY500_CACHE_FILE} ({len(panel):,} rows)")
    return panel


def apply_liquidity_shield(price_panel: pd.DataFrame) -> pd.DataFrame:
    if price_panel.empty:
        return price_panel

    liquidity = (
        price_panel.groupby("Ticker", as_index=False)
        .agg(
            Average_Daily_Volume=("Volume", "mean"),
            Average_Close_Price=("Close", "mean"),
        )
    )

    survivors = liquidity[
        (liquidity["Average_Daily_Volume"] >= MIN_AVG_DAILY_VOLUME)
        & (liquidity["Average_Close_Price"] >= MIN_AVG_CLOSE_PRICE)
    ]["Ticker"]

    survived_count = int(survivors.nunique())
    total_count = int(liquidity["Ticker"].nunique())
    dropped_count = total_count - survived_count

    print(
        "Liquidity Shield: "
        f"{survived_count} tickers survived, {dropped_count} tickers dropped."
    )

    return (
        price_panel[price_panel["Ticker"].isin(set(survivors))]
        .copy()
        .reset_index(drop=True)
    )


def download_close(symbol: str, name: str) -> pd.Series:
    try:
        raw = yf.download(
            symbol,
            start=DOWNLOAD_START,
            auto_adjust=True,
            progress=False,
            threads=False,
        )
        raw = flatten_yfinance_columns(raw)
        if raw.empty or "Close" not in raw.columns:
            print(f"WARN: No Close data for {symbol}; {name} will be NaN.")
            return pd.Series(dtype=float, name=name)

        close = raw["Close"].copy()
        close.index = normalize_index(close.index)
        close = close[~close.index.duplicated(keep="last")].sort_index()
        close.name = name
        return close
    except Exception as exc:
        print(f"WARN: Failed to download {symbol} for {name}: {exc}")
        return pd.Series(dtype=float, name=name)


def build_macro_frame() -> pd.DataFrame:
    print("Downloading macro proxies from yfinance...")
    india_vix = download_close("^INDIAVIX", "india_vix")
    brent_close = download_close("BZ=F", "brent_close")
    usdinr_close = download_close("INR=X", "usdinr_close")

    macro = pd.concat([india_vix, brent_close, usdinr_close], axis=1).sort_index()
    macro["india_vix"] = macro["india_vix"].ffill()
    macro["brent_crude_pct"] = macro["brent_close"].ffill().pct_change() * 100.0
    macro["usdinr_change"] = macro["usdinr_close"].ffill().pct_change() * 100.0
    return macro[["india_vix", "brent_crude_pct", "usdinr_change"]]


def build_nifty_regime_frame() -> pd.DataFrame:
    print("Downloading Nifty 50 regime from yfinance...")
    nifty_close = download_close("^NSEI", "Nifty_Close")
    if nifty_close.empty:
        raise RuntimeError("Could not download ^NSEI data for Nifty_Regime_Bull.")

    regime = nifty_close.to_frame()
    regime["Nifty_SMA_50"] = regime["Nifty_Close"].rolling(50, min_periods=50).mean()
    regime["Nifty_Regime_Bull"] = np.where(
        regime["Nifty_Close"] > regime["Nifty_SMA_50"],
        1,
        0,
    )

    return (
        regime[["Nifty_Regime_Bull"]]
        .reset_index()
        .rename(columns={"index": "Date"})
    )


def build_sector_closes(universe: Iterable[str], sector_map: Dict[str, str]) -> Dict[str, pd.Series]:
    needed_sectors = {sector_map.get(normalize_ticker(t), "DEFAULT") for t in universe}
    needed_symbols = {"DEFAULT": "^NSEI"}
    for sector in needed_sectors:
        needed_symbols[sector] = SECTOR_INDEX_SYMBOLS.get(sector, "^NSEI")

    print("Downloading sector benchmark closes...")
    sector_closes: Dict[str, pd.Series] = {}
    default_close = download_close("^NSEI", "DEFAULT")
    sector_closes["DEFAULT"] = default_close

    for sector, symbol in sorted(needed_symbols.items()):
        if sector == "DEFAULT":
            continue
        close = download_close(symbol, sector)
        if close.empty:
            close = default_close.copy()
            close.name = sector
        sector_closes[sector] = close

    return sector_closes


def rsi_wilder(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def _add_squeeze_accumulation_for_group(group: pd.DataFrame) -> pd.DataFrame:
    group = group.sort_index().copy()

    sma20 = group["Close"].rolling(20, min_periods=20).mean()
    std20 = group["Close"].rolling(20, min_periods=20).std()
    upper_band = sma20 + (2.0 * std20)
    lower_band = sma20 - (2.0 * std20)
    group["BBW_20"] = (upper_band - lower_band) / sma20.replace(0, np.nan)

    close_delta = group["Close"].diff()
    obv_direction = np.select(
        [close_delta > 0, close_delta < 0],
        [1.0, -1.0],
        default=0.0,
    )
    obv = pd.Series(obv_direction, index=group.index) * group["Volume"].fillna(0.0)
    group["OBV"] = obv.cumsum()

    obv_shift_5 = group["OBV"].shift(5)
    obv_denominator = obv_shift_5.abs().replace(0, np.nan)
    group["OBV_ROC_5D"] = (
        (group["OBV"] - obv_shift_5) / obv_denominator
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)

    return group


def add_squeeze_accumulation_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add volatility squeeze and accumulation features with ticker-local windows.
    """
    if "Ticker" not in df.columns:
        return _add_squeeze_accumulation_for_group(df)

    groups = [
        _add_squeeze_accumulation_for_group(group)
        for _, group in df.groupby("Ticker", sort=False)
    ]
    df = pd.concat(groups).sort_index()
    return df


def load_delivery_features(ticker: str, target_index: pd.DatetimeIndex) -> pd.DataFrame:
    clean = normalize_ticker(ticker)
    path = EXTENDED_CACHE_DIR / f"{clean}.parquet"
    out = pd.DataFrame(index=target_index)
    out["NSE_delivery_pct"] = np.nan
    out["delivery_pct_Zscore"] = np.nan

    if not path.exists():
        print(f"    WARN: No bhavcopy parquet for {clean}; delivery features set to NaN.")
        return out

    try:
        bhav = pd.read_parquet(path)
    except Exception as exc:
        print(f"    WARN: Could not read {path.name}: {exc}")
        return out

    date_col = "date" if "date" in bhav.columns else "Date" if "Date" in bhav.columns else None
    delivery_col = None
    for candidate in ["delivery_pct", "DELIV_PER", "deliv_per", "Delivery_Pct"]:
        if candidate in bhav.columns:
            delivery_col = candidate
            break

    if not date_col or not delivery_col:
        print(f"    WARN: {path.name} missing date or delivery percentage column.")
        return out

    bhav = bhav[[date_col, delivery_col]].copy()
    bhav[date_col] = pd.to_datetime(bhav[date_col]).dt.tz_localize(None).dt.normalize()
    bhav[delivery_col] = pd.to_numeric(bhav[delivery_col], errors="coerce")
    bhav = bhav.dropna().drop_duplicates(subset=[date_col], keep="last")
    bhav = bhav.set_index(date_col).sort_index()
    bhav = bhav.rename(columns={delivery_col: "NSE_delivery_pct"})

    roll_mean = bhav["NSE_delivery_pct"].rolling(20, min_periods=5).mean()
    roll_std = bhav["NSE_delivery_pct"].rolling(20, min_periods=5).std()
    bhav["delivery_pct_Zscore"] = (
        (bhav["NSE_delivery_pct"] - roll_mean) / roll_std.replace(0, np.nan)
    )

    aligned = bhav[["NSE_delivery_pct", "delivery_pct_Zscore"]].reindex(
        target_index,
        method="ffill",
    )
    out.update(aligned)
    return out


def get_next_business_day(date_value: pd.Timestamp) -> pd.Timestamp:
    date_value = pd.Timestamp(date_value).tz_localize(None).normalize()
    if date_value.weekday() >= 5:
        return date_value + BDay(1)
    return date_value + BDay(1)


def detect_column(columns: Iterable[str], candidates: Iterable[str]) -> Optional[str]:
    columns = list(columns)
    lower_lookup = {str(col).lower(): col for col in columns}
    for candidate in candidates:
        if candidate in columns:
            return candidate
        if candidate.lower() in lower_lookup:
            return lower_lookup[candidate.lower()]
    return None


def build_sentiment_frame() -> pd.DataFrame:
    if not SENTIMENT_FILE.exists():
        raise FileNotFoundError(
            f"Missing {SENTIMENT_FILE}. Run archive/finbert_historical_scorer.py first."
        )

    sentiment = pd.read_csv(SENTIMENT_FILE)
    if sentiment.empty:
        raise ValueError(f"{SENTIMENT_FILE} is empty.")

    date_col = detect_column(sentiment.columns, DATE_COLUMN_CANDIDATES)
    ticker_col = detect_column(sentiment.columns, ["Ticker", "ticker", "symbol", "Symbol"])
    score_col = detect_column(sentiment.columns, SENTIMENT_COLUMN_CANDIDATES)

    if not date_col:
        raise ValueError(
            f"{SENTIMENT_FILE.name} has no publication date column. "
            "Keep Date/published_at in the FinBERT scoring output to prevent look-ahead bias."
        )
    if not ticker_col:
        raise ValueError(f"{SENTIMENT_FILE.name} has no Ticker column.")
    if not score_col:
        raise ValueError(
            f"{SENTIMENT_FILE.name} has no sentiment score column. "
            f"Expected one of: {SENTIMENT_COLUMN_CANDIDATES}"
        )

    sentiment = sentiment[[date_col, ticker_col, score_col]].copy()
    sentiment[date_col] = pd.to_datetime(sentiment[date_col], errors="coerce")
    sentiment[score_col] = pd.to_numeric(sentiment[score_col], errors="coerce")
    sentiment["Ticker"] = sentiment[ticker_col].map(normalize_ticker)
    sentiment = sentiment.dropna(subset=[date_col, score_col, "Ticker"])

    # No look-ahead: use today's news only on the next business session.
    # Weekend articles naturally become Monday-open sentiment.
    sentiment["Date"] = sentiment[date_col].map(get_next_business_day)

    daily = (
        sentiment.groupby(["Date", "Ticker"], as_index=False)[score_col]
        .mean()
        .rename(columns={score_col: "Sentiment_Score_Lag1"})
    )
    daily["Date"] = pd.to_datetime(daily["Date"]).dt.normalize()
    return daily


def engineer_features_for_ticker(
    ticker: str,
    macro: pd.DataFrame,
    sector_close: pd.Series,
    raw_ohlcv: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    clean = normalize_ticker(ticker)
    if raw_ohlcv is None:
        raw = download_ohlcv(to_yfinance_symbol(ticker))
    else:
        raw = raw_ohlcv.copy()
        if "Date" in raw.columns:
            raw["Date"] = pd.to_datetime(raw["Date"], errors="coerce")
            raw = raw.dropna(subset=["Date"]).set_index("Date")
        if "Ticker" in raw.columns:
            raw = raw.drop(columns=["Ticker"])
        raw.index = normalize_index(raw.index)
        raw = raw[~raw.index.duplicated(keep="last")].sort_index()

    if raw.empty or len(raw) < MIN_PRICE_ROWS:
        raise ValueError(f"{clean}: insufficient yfinance history ({len(raw)} rows).")

    needed = ["Open", "High", "Low", "Close", "Volume"]
    missing = [col for col in needed if col not in raw.columns]
    if missing:
        raise ValueError(f"{clean}: missing OHLCV columns {missing}.")

    df = raw.copy()
    df["Ticker"] = clean
    df["RSI_14"] = rsi_wilder(df["Close"], 14)

    ema12 = df["Close"].ewm(span=12, adjust=False).mean()
    ema26 = df["Close"].ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    macd_signal = macd_line.ewm(span=9, adjust=False).mean()
    df["MACD_Hist"] = macd_line - macd_signal

    log_return = np.log(df["Close"] / df["Close"].shift(1))
    df["HV_20"] = log_return.rolling(20, min_periods=20).std() * np.sqrt(252.0) * 100.0

    sma200 = df["Close"].rolling(window=200, min_periods=200).mean()
    df["SMA_200"] = sma200
    df["Dist_to_SMA200"] = (df["Close"] - df["SMA_200"]) / df["SMA_200"]
    df["Dist_SMA_200"] = df["Dist_to_SMA200"] * 100.0
    df["volume_ratio_20d"] = df["Volume"] / df["Volume"].rolling(20, min_periods=20).mean()
    df["price_to_52w_high"] = df["Close"] / df["Close"].rolling(252, min_periods=60).max()
    df = add_squeeze_accumulation_features(df)

    prev_close = df["Close"].shift(1)
    true_range = pd.concat(
        [
            df["High"] - df["Low"],
            (df["High"] - prev_close).abs(),
            (df["Low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    df["ATR_14"] = true_range.rolling(14, min_periods=14).mean()

    aligned_macro = macro.reindex(df.index, method="ffill")
    df["india_vix"] = aligned_macro["india_vix"]
    df["brent_crude_pct"] = aligned_macro["brent_crude_pct"]
    df["usdinr_change"] = aligned_macro["usdinr_change"]

    if sector_close.empty:
        df["sector_relative_strength"] = np.nan
    else:
        sector_aligned = sector_close.reindex(df.index, method="ffill")
        stock_return_20d = df["Close"].pct_change(20) * 100.0
        sector_return_20d = sector_aligned.pct_change(20) * 100.0
        df["sector_relative_strength"] = stock_return_20d - sector_return_20d

    delivery = load_delivery_features(clean, df.index)
    df["NSE_delivery_pct"] = delivery["NSE_delivery_pct"]
    df["delivery_pct_Zscore"] = delivery["delivery_pct_Zscore"]

    for horizon in TARGET_HORIZONS:
        target_col = f"Target_{horizon}D"
        label_col = f"Is_Prof_{horizon}D"
        hurdle = TARGET_RETURN_HURDLES[horizon]
        df[target_col] = (df["Close"].shift(-horizon) - df["Close"]) / df["Close"]
        df[label_col] = np.where(
            df[target_col].isna(),
            np.nan,
            (df[target_col] > hurdle).astype(int),
        )

    df = df.reset_index().rename(columns={"index": "Date"})
    return df


def validate_feature_space(df: pd.DataFrame) -> None:
    missing = [feature for feature in ORTHOGONAL_FEATURES if feature not in df.columns]
    if missing:
        raise ValueError(f"Missing required orthogonal features: {missing}")

    extras_inside_orthogonal = [c for c in ORTHOGONAL_FEATURES if c not in OUTPUT_COLUMNS]
    if extras_inside_orthogonal:
        raise ValueError(f"Unexpected feature contract error: {extras_inside_orthogonal}")


def print_correlation_summary(df: pd.DataFrame) -> None:
    print("\nCorrelation summary: Sentiment_Score_Lag1 vs forward returns")
    for target_col in TARGET_COLUMNS:
        subset = df[["Sentiment_Score_Lag1", target_col]].dropna()
        if len(subset) < 3:
            print(f"  {target_col:<10} insufficient paired observations")
            continue

        pearson = subset["Sentiment_Score_Lag1"].corr(subset[target_col], method="pearson")
        spearman = subset["Sentiment_Score_Lag1"].corr(subset[target_col], method="spearman")
        print(
            f"  {target_col:<10} n={len(subset):>7,} "
            f"Pearson={pearson:>9.6f} Spearman={spearman:>9.6f}"
        )


def main() -> None:
    configure_stdout()
    print("=" * 72)
    print(" Quant Sniper v8 - XGBoost Fusion Matrix Builder")
    print("=" * 72)

    yfinance_symbols = load_universe()
    universe = [normalize_ticker(symbol) for symbol in yfinance_symbols]
    sector_map = load_sector_map()
    universe_metadata = load_universe_metadata()
    sentiment_daily = build_sentiment_frame()
    macro = build_macro_frame()
    nifty_regime = build_nifty_regime_frame()
    sector_closes = build_sector_closes(universe, sector_map)
    price_panel = download_price_panel(yfinance_symbols)
    price_panel = apply_liquidity_shield(price_panel)
    universe = sorted(price_panel["Ticker"].dropna().unique())
    if not universe:
        raise RuntimeError("Liquidity Shield removed every ticker from the universe.")

    price_groups = {
        ticker: group
        for ticker, group in price_panel.groupby("Ticker", sort=True)
    }

    all_frames = []
    failed = []

    print("\nEngineering ticker-level matrices...")
    for i, ticker in enumerate(universe, start=1):
        clean = normalize_ticker(ticker)
        raw_group = price_groups.get(clean)
        if raw_group is None or raw_group.empty:
            print(f"    WARN: Skipped {clean}: no cached yfinance OHLCV data.")
            failed.append(clean)
            continue

        sector = sector_map.get(clean, "DEFAULT")
        sector_close = sector_closes.get(sector, sector_closes.get("DEFAULT", pd.Series(dtype=float)))
        try:
            print(f"  [{i}/{len(universe)}] {clean}")
            features = engineer_features_for_ticker(clean, macro, sector_close, raw_group)
            all_frames.append(features)
        except Exception as exc:
            print(f"    WARN: Skipped {clean}: {exc}")
            failed.append(clean)

    if not all_frames:
        raise RuntimeError("No ticker data was successfully processed.")

    matrix = pd.concat(all_frames, ignore_index=True)
    matrix["Date"] = (
        pd.to_datetime(matrix["Date"], errors="coerce")
        .dt.normalize()
        .astype("datetime64[ns]")
    )
    matrix = matrix[matrix["Date"] >= pd.Timestamp(DATE_FILTER)].copy()
    matrix = add_metadata_features(matrix, universe_metadata)
    matrix = add_sector_relative_rsi(matrix)

    sentiment_daily["Date"] = (
        pd.to_datetime(sentiment_daily["Date"], errors="coerce")
        .dt.normalize()
        .astype("datetime64[ns]")
    )
    matrix = matrix.merge(sentiment_daily, on=["Date", "Ticker"], how="left")
    matrix["Sentiment_Score_Lag1"] = matrix["Sentiment_Score_Lag1"].fillna(0.0)

    nifty_regime["Date"] = (
        pd.to_datetime(nifty_regime["Date"], errors="coerce")
        .dt.normalize()
        .astype("datetime64[ns]")
    )
    matrix = pd.merge_asof(
        matrix.sort_values("Date"),
        nifty_regime.sort_values("Date"),
        on="Date",
        direction="backward",
    )
    matrix["Nifty_Regime_Bull"] = matrix["Nifty_Regime_Bull"].fillna(0).astype(int)

    validate_feature_space(matrix)

    for col in OUTPUT_COLUMNS:
        if col not in matrix.columns:
            matrix[col] = np.nan

    required_non_null = [
        *ORTHOGONAL_FEATURES,
        *ALPHA_FEATURES,
        *TARGET_COLUMNS,
        *LABEL_COLUMNS,
    ]
    rows_before_drop = len(matrix)
    matrix = matrix.dropna(subset=required_non_null).copy()
    rows_dropped = rows_before_drop - len(matrix)
    if matrix.empty:
        raise RuntimeError(
            "Final matrix is empty after dropping rows with missing "
            "features/targets. Check feature availability and cache coverage."
        )

    matrix = matrix[OUTPUT_COLUMNS].sort_values(["Date", "Ticker"]).reset_index(drop=True)
    matrix.to_csv(OUTPUT_FILE, index=False)

    print("\n" + "=" * 72)
    print(" Fusion matrix complete")
    print("=" * 72)
    print(f"  Output: {OUTPUT_FILE}")
    print(f"  Rows: {len(matrix):,}")
    print(f"  Rows dropped for feature/target NaNs: {rows_dropped:,}")
    print(f"  Tickers: {matrix['Ticker'].nunique():,}")
    print(f"  Date range: {matrix['Date'].min().date()} to {matrix['Date'].max().date()}")
    print(f"  Orthogonal features: {len(ORTHOGONAL_FEATURES)}")
    print(f"  Alpha features: {', '.join(ALPHA_FEATURES)}")
    print(f"  Target horizons: {', '.join(str(h) + 'D' for h in TARGET_HORIZONS)}")

    print("\n  Friction-adjusted horizon label balance")
    for horizon, label_col in zip(TARGET_HORIZONS, LABEL_COLUMNS):
        valid = matrix[label_col].dropna()
        hurdle = TARGET_RETURN_HURDLES[horizon]
        if valid.empty:
            print(f"    {label_col:<12} hurdle>{hurdle:>6.2%}: no valid labels")
        else:
            print(
                f"    {label_col:<12} hurdle>{hurdle:>6.2%}: "
                f"{valid.mean() * 100.0:>6.2f}% positive "
                f"({len(valid):,} rows)"
            )

    if failed:
        print(f"  Failed tickers ({len(failed)}): {', '.join(failed)}")

    print_correlation_summary(matrix)


if __name__ == "__main__":
    main()
