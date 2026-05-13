"""
Quant Sniper v8 - Universe Metadata Cache Builder

Builds a static ticker metadata cache for the Phase 8 Nifty 500 universe.

Primary source:
    archive/xgboost_training_matrix.csv

Fallback source:
    archive/raw_nifty500_cache.csv

Output:
    archive/universe_metadata.json
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pandas as pd
import yfinance as yf


ARCHIVE_DIR = Path(__file__).resolve().parent
MATRIX_FILE = ARCHIVE_DIR / "xgboost_training_matrix.csv"
RAW_CACHE_FILE = ARCHIVE_DIR / "raw_nifty500_cache.csv"
OUTPUT_FILE = ARCHIVE_DIR / "universe_metadata.json"

REQUEST_SLEEP_SECONDS = 0.5
SAVE_EVERY = 25


def normalize_symbol(symbol: Any) -> str:
    clean = str(symbol).strip().upper()
    clean = clean.replace(".NS", "").replace(".BO", "")
    return clean


def to_yfinance_symbol(symbol: str) -> str:
    clean = normalize_symbol(symbol)
    return clean if clean.endswith(".NS") else f"{clean}.NS"


def load_universe() -> list[str]:
    if MATRIX_FILE.exists():
        try:
            tickers = pd.read_csv(MATRIX_FILE, usecols=["Ticker"])
            symbols = sorted(
                {
                    normalize_symbol(ticker)
                    for ticker in tickers["Ticker"].dropna().unique()
                    if normalize_symbol(ticker)
                }
            )
            if symbols:
                print(f"Loaded {len(symbols)} tickers from {MATRIX_FILE.name}")
                return symbols
        except Exception as exc:
            print(f"WARN: Could not read {MATRIX_FILE.name}: {exc}")

    if RAW_CACHE_FILE.exists():
        try:
            tickers = pd.read_csv(RAW_CACHE_FILE, usecols=["Ticker"])
            symbols = sorted(
                {
                    normalize_symbol(ticker)
                    for ticker in tickers["Ticker"].dropna().unique()
                    if normalize_symbol(ticker)
                }
            )
            if symbols:
                print(f"Loaded {len(symbols)} tickers from {RAW_CACHE_FILE.name}")
                return symbols
        except Exception as exc:
            print(f"WARN: Could not read {RAW_CACHE_FILE.name}: {exc}")

    raise FileNotFoundError(
        "No ticker universe found. Expected archive/xgboost_training_matrix.csv "
        "or archive/raw_nifty500_cache.csv."
    )


def load_existing_metadata() -> dict[str, dict[str, Any]]:
    if not OUTPUT_FILE.exists():
        return {}

    try:
        with OUTPUT_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except Exception as exc:
        print(f"WARN: Could not read existing {OUTPUT_FILE.name}: {exc}")

    return {}


def fetch_metadata(yf_symbol: str) -> dict[str, Any]:
    try:
        info = yf.Ticker(yf_symbol).info or {}
        sector = info.get("sector") or "Unknown"
        market_cap = info.get("marketCap") or 0

        try:
            market_cap = int(market_cap)
        except (TypeError, ValueError):
            market_cap = 0

        return {
            "sector": str(sector),
            "marketCap": market_cap,
            "source": "yfinance.info",
            "status": "ok",
        }
    except Exception as exc:
        return {
            "sector": "Unknown",
            "marketCap": 0,
            "source": "yfinance.info",
            "status": "failed",
            "error": str(exc),
        }


def save_metadata(metadata: dict[str, dict[str, Any]]) -> None:
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, sort_keys=True)


def main() -> None:
    print("=" * 72)
    print(" Quant Sniper v8 - Universe Metadata Builder")
    print("=" * 72)

    symbols = load_universe()
    metadata = load_existing_metadata()

    total = len(symbols)
    for index, clean_symbol in enumerate(symbols, start=1):
        yf_symbol = to_yfinance_symbol(clean_symbol)

        if yf_symbol in metadata and metadata[yf_symbol].get("status") == "ok":
            sector = metadata[yf_symbol].get("sector", "Unknown")
            market_cap = metadata[yf_symbol].get("marketCap", 0)
            print(f"[{index}/{total}] Cached {yf_symbol}: {sector}, marketCap={market_cap}")
            continue

        result = fetch_metadata(yf_symbol)
        result["ticker"] = clean_symbol
        result["yfinance_symbol"] = yf_symbol
        metadata[yf_symbol] = result

        print(
            f"[{index}/{total}] Fetched {yf_symbol}: "
            f"{result['sector']}, marketCap={result['marketCap']}"
        )

        if index % SAVE_EVERY == 0:
            save_metadata(metadata)
            print(f"  Saved checkpoint to {OUTPUT_FILE}")

        time.sleep(REQUEST_SLEEP_SECONDS)

    save_metadata(metadata)

    ok_count = sum(1 for row in metadata.values() if row.get("status") == "ok")
    failed_count = sum(1 for row in metadata.values() if row.get("status") == "failed")

    print("\n" + "=" * 72)
    print(" Metadata cache complete")
    print("=" * 72)
    print(f"Output: {OUTPUT_FILE}")
    print(f"Tickers requested: {total}")
    print(f"Successful: {ok_count}")
    print(f"Failed/defaulted: {failed_count}")


if __name__ == "__main__":
    main()
