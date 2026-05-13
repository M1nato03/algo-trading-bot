"""
build_master_dataset.py - Quant Sniper v8 master Nifty 50 history builder.

Combines legacy per-symbol CSV files from data_cache/ with the modern long-form
raw_nifty500_cache.csv, prioritizes the newer cache on duplicate rows, filters
to approved_universe.json, and exports one clean Parquet file for
walk-forward backtesting.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_DIR = Path(__file__).resolve().parent
LEGACY_CACHE_DIR = PROJECT_ROOT / "data_cache"
MODERN_CACHE_FILE = ARCHIVE_DIR / "raw_nifty500_cache.csv"
OUTPUT_FILE = ARCHIVE_DIR / "nifty50_master_history.parquet"
APPROVED_UNIVERSE_FILE = PROJECT_ROOT / "approved_universe.json"

STANDARD_COLUMNS = ["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def clean_ticker(value: object) -> str:
    ticker = str(value).strip().upper()
    for suffix in (".NS", ".BO"):
        if ticker.endswith(suffix):
            ticker = ticker[: -len(suffix)]
    return ticker


def extract_universe_ticker(entry: object) -> str:
    if isinstance(entry, str):
        return clean_ticker(entry)
    if isinstance(entry, dict):
        for key in ("yfinance_symbol", "ticker", "Ticker", "symbol", "Symbol"):
            if entry.get(key):
                return clean_ticker(entry[key])
    return ""


def load_approved_universe() -> set[str]:
    if not APPROVED_UNIVERSE_FILE.exists():
        raise FileNotFoundError(f"Missing approved universe: {APPROVED_UNIVERSE_FILE}")

    raw = pd.read_json(APPROVED_UNIVERSE_FILE, typ="series").tolist()
    tickers = {
        ticker
        for ticker in (extract_universe_ticker(entry) for entry in raw)
        if ticker
    }
    if not tickers:
        raise ValueError(f"{APPROVED_UNIVERSE_FILE.name} contained no usable tickers.")
    return tickers


def normalize_ohlcv(df: pd.DataFrame, ticker: str | None = None) -> pd.DataFrame:
    """Return a normalized OHLCV frame with standard columns."""
    df = df.copy()
    df.columns = [str(col).strip() for col in df.columns]

    if "Date" not in df.columns:
        for candidate in ("date", "Datetime", "datetime", "Unnamed: 0"):
            if candidate in df.columns:
                df = df.rename(columns={candidate: "Date"})
                break

    if "Ticker" not in df.columns:
        if ticker is None:
            raise ValueError("Ticker column missing and no filename ticker provided.")
        df["Ticker"] = ticker

    rename_map = {
        "open": "Open",
        "high": "High",
        "low": "Low",
        "close": "Close",
        "adj close": "Close",
        "adj_close": "Close",
        "volume": "Volume",
    }
    df = df.rename(columns={col: rename_map.get(col.lower(), col) for col in df.columns})

    missing = [col for col in STANDARD_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    normalized = df[STANDARD_COLUMNS].copy()
    normalized["Date"] = pd.to_datetime(normalized["Date"], errors="coerce").dt.tz_localize(None)
    normalized["Ticker"] = normalized["Ticker"].map(clean_ticker)

    numeric_columns = ["Open", "High", "Low", "Close", "Volume"]
    for column in numeric_columns:
        normalized[column] = pd.to_numeric(normalized[column], errors="coerce")

    normalized = normalized.dropna(subset=["Date", "Ticker", "Open", "High", "Low", "Close"])
    normalized = normalized[normalized["Ticker"] != ""]
    return normalized


def load_legacy_data() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    if not LEGACY_CACHE_DIR.exists():
        print(f"WARN: Legacy cache directory not found: {LEGACY_CACHE_DIR}")
        return pd.DataFrame(columns=STANDARD_COLUMNS)

    csv_files = sorted(LEGACY_CACHE_DIR.glob("*.csv"))
    print(f"Found {len(csv_files)} legacy CSV files.")

    for index, path in enumerate(csv_files, start=1):
        ticker = clean_ticker(path.stem)
        try:
            raw = pd.read_csv(path)
            normalized = normalize_ohlcv(raw, ticker=ticker)
            if not normalized.empty:
                frames.append(normalized)
        except Exception as exc:
            print(f"WARN: Skipped legacy file {path.name}: {exc}")

        if index % 50 == 0:
            print(f"  Loaded {index}/{len(csv_files)} legacy files...")

    if not frames:
        return pd.DataFrame(columns=STANDARD_COLUMNS)
    return pd.concat(frames, ignore_index=True)


def load_modern_data() -> pd.DataFrame:
    if not MODERN_CACHE_FILE.exists():
        print(f"WARN: Modern cache file not found: {MODERN_CACHE_FILE}")
        return pd.DataFrame(columns=STANDARD_COLUMNS)

    raw = pd.read_csv(MODERN_CACHE_FILE)
    return normalize_ohlcv(raw)


def build_master_dataset() -> pd.DataFrame:
    approved_tickers = load_approved_universe()
    legacy = load_legacy_data()
    modern = load_modern_data()

    print(f"Legacy rows loaded : {len(legacy):,}")
    print(f"Modern rows loaded : {len(modern):,}")

    combined = pd.concat([legacy, modern], ignore_index=True)
    if combined.empty:
        raise RuntimeError("No source rows found. Cannot build master dataset.")

    combined["Date"] = pd.to_datetime(combined["Date"], errors="coerce").dt.tz_localize(None)
    combined["Ticker"] = combined["Ticker"].map(clean_ticker)
    combined = combined.dropna(subset=["Date", "Ticker", "Open", "High", "Low", "Close"])
    combined = combined[combined["Ticker"].isin(approved_tickers)]

    rows_before_dedupe = len(combined)
    combined = combined.sort_values(["Ticker", "Date"]).drop_duplicates(
        subset=["Ticker", "Date"],
        keep="last",
    )
    combined = combined.sort_values(["Ticker", "Date"]).reset_index(drop=True)

    print(f"Approved universe size : {len(approved_tickers):,}")
    print(f"Approved filtered rows : {rows_before_dedupe:,}")
    print(f"Final rows after dedupe: {len(combined):,}")
    print(f"Final ticker count     : {combined['Ticker'].nunique():,}")
    print(
        "Date range             : "
        f"{combined['Date'].min().date()} to {combined['Date'].max().date()}"
    )

    return combined


def main() -> None:
    configure_stdout()
    print("=" * 80)
    print(" Quant Sniper v8 - Nifty 50 Master History Builder")
    print("=" * 80)

    master = build_master_dataset()
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    try:
        master.to_parquet(OUTPUT_FILE, index=False)
    except ImportError as exc:
        raise SystemExit(
            "Parquet export requires pyarrow or fastparquet. Install one with:\n"
            "  pip install pyarrow"
        ) from exc

    print("-" * 80)
    print(f"Saved: {OUTPUT_FILE}")
    print("=" * 80)


if __name__ == "__main__":
    main()
