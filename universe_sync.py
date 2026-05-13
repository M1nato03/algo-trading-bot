"""
universe_sync.py - Quant Sniper v8 universe reconciliation.

Fetches the official live Nifty 50 constituents from NSE, compares them with
approved_universe.json, and writes missing live symbols to pending_universe.json.
Legacy approved symbols are retained for point-in-time backtesting accuracy.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pandas as pd
import requests


BASE_DIR = Path(__file__).resolve().parent
APPROVED_UNIVERSE_FILE = BASE_DIR / "approved_universe.json"
PENDING_UNIVERSE_FILE = BASE_DIR / "pending_universe.json"
NIFTY50_URL = "https://archives.nseindia.com/content/indices/ind_nifty50list.csv"

REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/csv,application/csv,text/plain,*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/",
}


def normalize_symbol(value: Any) -> str:
    """Return a base NSE-style symbol without Yahoo suffixes."""
    symbol = str(value or "").strip().upper()
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            symbol = symbol[: -len(suffix)]
    return symbol.strip()


def extract_symbol_from_entry(entry: Any) -> str:
    """Support the current string list and future dict-shaped universe entries."""
    if isinstance(entry, str):
        return normalize_symbol(entry)
    if isinstance(entry, dict):
        for key in ("Symbol", "symbol", "Ticker", "ticker", "yfinance_symbol"):
            if entry.get(key):
                return normalize_symbol(entry[key])
    return ""


def fetch_live_nifty50_symbols() -> list[str]:
    """Download and parse the official NSE Nifty 50 constituent CSV."""
    response = requests.get(NIFTY50_URL, headers=REQUEST_HEADERS, timeout=30)
    response.raise_for_status()

    df = pd.read_csv(io.StringIO(response.text))
    if "Symbol" not in df.columns:
        raise ValueError(
            f"NSE CSV did not contain a Symbol column. Available columns: {list(df.columns)}"
        )

    symbols = {
        normalize_symbol(symbol)
        for symbol in df["Symbol"].dropna().tolist()
        if normalize_symbol(symbol)
    }
    return sorted(symbols)


def load_approved_symbols() -> list[str]:
    """Load approved_universe.json; missing or invalid files fail open to []."""
    if not APPROVED_UNIVERSE_FILE.exists():
        return []

    try:
        with APPROVED_UNIVERSE_FILE.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except Exception as exc:
        print(f"WARN: Could not read {APPROVED_UNIVERSE_FILE.name}: {exc}")
        return []

    if not isinstance(raw, list):
        print(f"WARN: {APPROVED_UNIVERSE_FILE.name} is not a list; treating as empty.")
        return []

    symbols = {
        extracted
        for extracted in (extract_symbol_from_entry(entry) for entry in raw)
        if extracted
    }
    return sorted(symbols)


def save_pending_symbols(symbols: list[str]) -> None:
    """Persist pending additions as base NSE symbols."""
    with PENDING_UNIVERSE_FILE.open("w", encoding="utf-8") as handle:
        json.dump(symbols, handle, indent=2)
        handle.write("\n")


def format_symbols(symbols: list[str]) -> str:
    return ", ".join(symbols) if symbols else "(none)"


def print_summary(
    live_symbols: list[str],
    approved_symbols: list[str],
    pending_symbols: list[str],
    legacy_symbols: list[str],
) -> None:
    print("=" * 72)
    print(" Quant Sniper v8 - Universe Sync")
    print("=" * 72)
    print(f"Total Nifty 50 stocks fetched : {len(live_symbols)}")
    print(f"Approved stocks               : {len(approved_symbols)}")
    print(f"Pending additions             : {len(pending_symbols)}")
    print(f"Pending symbols               : {format_symbols(pending_symbols)}")
    print(f"Legacy stocks retained        : {len(legacy_symbols)}")
    print(f"Legacy symbols                : {format_symbols(legacy_symbols)}")
    print(f"Pending file                  : {PENDING_UNIVERSE_FILE.name}")
    print("=" * 72)


def main() -> None:
    live_symbols = fetch_live_nifty50_symbols()
    approved_symbols = load_approved_symbols()

    live_set = set(live_symbols)
    approved_set = set(approved_symbols)

    pending_symbols = sorted(live_set - approved_set)
    legacy_symbols = sorted(approved_set - live_set)

    save_pending_symbols(pending_symbols)
    print_summary(live_symbols, approved_symbols, pending_symbols, legacy_symbols)


if __name__ == "__main__":
    main()
