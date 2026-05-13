"""
promote_pending.py - Quant Sniper v8 pending universe promotion engine.

Validates staged Nifty 50 symbols from pending_universe.json with Yahoo Finance
history before promoting them into approved_universe.json.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yfinance as yf


BASE_DIR = Path(__file__).resolve().parent
PENDING_UNIVERSE_FILE = BASE_DIR / "pending_universe.json"
APPROVED_UNIVERSE_FILE = BASE_DIR / "approved_universe.json"

YAHOO_SUFFIX = ".NS"
DOWNLOAD_PERIOD = "2y"
MIN_TRADING_DAYS = 250


def normalize_base_symbol(value: Any) -> str:
    """Return an uppercase base NSE symbol without Yahoo exchange suffixes."""
    symbol = str(value or "").strip().upper()
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            symbol = symbol[: -len(suffix)]
    return symbol.strip()


def to_yahoo_symbol(base_symbol: str) -> str:
    return f"{normalize_base_symbol(base_symbol)}{YAHOO_SUFFIX}"


def load_json_list(path: Path) -> list[str]:
    if not path.exists():
        return []

    try:
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except Exception as exc:
        print(f"WARN: Could not read {path.name}: {exc}. Treating as empty.")
        return []

    if not isinstance(payload, list):
        print(f"WARN: {path.name} is not a list. Treating as empty.")
        return []

    values: list[str] = []
    for item in payload:
        if isinstance(item, str):
            cleaned = item.strip().upper()
        elif isinstance(item, dict):
            cleaned = str(
                item.get("yfinance_symbol")
                or item.get("ticker")
                or item.get("Ticker")
                or item.get("symbol")
                or item.get("Symbol")
                or ""
            ).strip().upper()
        else:
            cleaned = ""

        if cleaned:
            values.append(cleaned)

    return values


def atomic_save_json_list(path: Path, values: list[str]) -> None:
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as handle:
        json.dump(values, handle, indent=2)
        handle.write("\n")
    tmp_path.replace(path)


def unique_sorted(values: list[str]) -> list[str]:
    return sorted({str(value).strip().upper() for value in values if str(value).strip()})


def has_enough_history(yahoo_ticker: str) -> tuple[bool, str, int]:
    try:
        df = yf.download(
            yahoo_ticker,
            period=DOWNLOAD_PERIOD,
            interval="1d",
            auto_adjust=False,
            progress=False,
            threads=False,
        )
    except Exception as exc:
        return False, f"download failed: {exc}", 0

    row_count = 0 if df is None else len(df.dropna(how="all"))
    if df is None or df.empty:
        return False, "empty yfinance dataframe", row_count
    if row_count < MIN_TRADING_DAYS:
        return False, f"not enough data: {row_count} rows < {MIN_TRADING_DAYS}", row_count
    return True, "validated", row_count


def print_summary(
    evaluated: int,
    promoted: list[str],
    retained: list[tuple[str, str]],
) -> None:
    print("=" * 72)
    print(" Quant Sniper v8 - Pending Promotion Pipeline")
    print("=" * 72)
    print(f"Stocks evaluated              : {evaluated}")
    print(f"Stocks successfully promoted  : {len(promoted)}")
    print(f"Stocks failed/retained        : {len(retained)}")
    print(f"Newly promoted symbols        : {', '.join(promoted) if promoted else '(none)'}")
    if retained:
        print("-" * 72)
        print("Retained pending symbols:")
        for symbol, reason in retained:
            print(f"  {symbol:<16} {reason}")
    print(f"Approved universe file        : {APPROVED_UNIVERSE_FILE.name}")
    print(f"Pending universe file         : {PENDING_UNIVERSE_FILE.name}")
    print("=" * 72)


def main() -> None:
    pending_symbols = unique_sorted(
        [normalize_base_symbol(symbol) for symbol in load_json_list(PENDING_UNIVERSE_FILE)]
    )
    approved_symbols = unique_sorted(load_json_list(APPROVED_UNIVERSE_FILE))

    approved_set = set(approved_symbols)
    promoted: list[str] = []
    retained: list[tuple[str, str]] = []

    for base_symbol in pending_symbols:
        yahoo_ticker = to_yahoo_symbol(base_symbol)

        if yahoo_ticker in approved_set:
            promoted.append(yahoo_ticker)
            approved_set.add(yahoo_ticker)
            continue

        is_valid, reason, row_count = has_enough_history(yahoo_ticker)
        if is_valid:
            print(f"VALID: {yahoo_ticker} ({row_count} rows)")
            approved_set.add(yahoo_ticker)
            promoted.append(yahoo_ticker)
        else:
            print(f"WARN: {yahoo_ticker} retained in pending - {reason}")
            retained.append((base_symbol, reason))

    updated_approved = sorted(approved_set)
    updated_pending = sorted(symbol for symbol, _reason in retained)

    atomic_save_json_list(APPROVED_UNIVERSE_FILE, updated_approved)
    atomic_save_json_list(PENDING_UNIVERSE_FILE, updated_pending)
    print_summary(len(pending_symbols), promoted, retained)


if __name__ == "__main__":
    main()
