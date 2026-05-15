"""
Post-close runtime price refresh for dashboard mark-to-market data.

Safety contract:
- Does not place orders.
- Does not import broker/execution modules.
- Does not create trades.
- Does not change buy/sell strategy decisions.
- Writes runtime JSON only when --write is passed.
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover - Python < 3.9 fallback
    ZoneInfo = None

try:
    import yfinance as yf
except Exception:  # pragma: no cover - handled at runtime
    yf = None

try:
    from runtime_utils import configure_utf8, get_logger, safe_load_json, safe_write_json
except Exception:  # pragma: no cover - fallback keeps tool standalone
    def configure_utf8() -> None:
        return None

    def safe_load_json(path: str | Path, default: Any, **_: Any) -> Any:
        json_path = Path(path)
        if not json_path.exists():
            return copy.deepcopy(default)
        with json_path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def safe_write_json(path: str | Path, data: Any, **_: Any) -> None:
        json_path = Path(path)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = json_path.with_name(f"{json_path.name}.tmp")
        with tmp_path.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
        tmp_path.replace(json_path)

    def get_logger(name: str, log_file: str | Path | None = None) -> logging.Logger:
        logger = logging.getLogger(name)
        logger.setLevel(logging.INFO)
        if logger.handlers:
            return logger
        formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        stream = logging.StreamHandler()
        stream.setFormatter(formatter)
        logger.addHandler(stream)
        if log_file is not None:
            log_path = Path(log_file)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_path, encoding="utf-8")
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        return logger


LOG_FILE = ROOT / "logs" / "runtime_price_refresh.log"
REPORT_FILE = ROOT / "reports" / "runtime_refresh" / "runtime_price_refresh_report.md"

POOL_B_STATUS_FILE = ROOT / "dip_buyer_status.json"
POOL_B_TRADES_FILE = ROOT / "dip_buyer_trades.json"
POOL_A_TRADES_FILE = ROOT / "paper_trades.json"
POOL_A_SHEET_FILE = ROOT / "archive" / "pool_a_daily_trade_sheet.json"

PRICE_EPSILON = 0.01


@dataclass
class Quote:
    ticker: str
    price: float = 0.0
    quote_date: str = ""
    source: str = ""
    error: str = ""


@dataclass
class RefreshRow:
    pool: str
    file_label: str
    symbol: str
    ticker: str
    old_price: float
    new_price: float
    shares: int
    market_value: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    quote_date: str
    source: str
    changed: bool
    error: str = ""


def now_ist() -> datetime:
    if ZoneInfo is None:
        return datetime.now()
    return datetime.now(ZoneInfo("Asia/Kolkata"))


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def normalize_ticker(symbol: str = "", ticker: str = "") -> str:
    raw = str(ticker or symbol or "").strip().upper()
    if not raw:
        return ""
    return raw if "." in raw else f"{raw}.NS"


def display_symbol(symbol: str = "", ticker: str = "") -> str:
    raw = str(symbol or ticker or "").strip().upper()
    return raw.replace(".NS", "").replace(".BO", "")


def first_close_from_history(df: Any) -> tuple[float, str]:
    if df is None or getattr(df, "empty", True) or "Close" not in df:
        return 0.0, ""

    close = df["Close"]
    if hasattr(close, "columns"):
        close = close.iloc[:, 0]
    close = close.dropna()
    if close.empty:
        return 0.0, ""

    price = safe_float(close.iloc[-1])
    idx = close.index[-1]
    quote_date = ""
    try:
        quote_date = idx.date().isoformat()
    except Exception:
        quote_date = str(idx)
    return price, quote_date


def fetch_quote(ticker: str) -> Quote:
    if yf is None:
        return Quote(ticker=ticker, error="yfinance is not installed")
    if not ticker:
        return Quote(ticker=ticker, error="missing ticker")

    errors: list[str] = []

    try:
        hist = yf.Ticker(ticker).history(period="7d", interval="1d", auto_adjust=True)
        price, quote_date = first_close_from_history(hist)
        if price > 0:
            return Quote(
                ticker=ticker,
                price=round(price, 4),
                quote_date=quote_date,
                source="yfinance_history_1d_close",
            )
    except Exception as exc:
        errors.append(f"history: {exc}")

    try:
        hist = yf.download(ticker, period="7d", interval="1d", auto_adjust=True, progress=False)
        price, quote_date = first_close_from_history(hist)
        if price > 0:
            return Quote(
                ticker=ticker,
                price=round(price, 4),
                quote_date=quote_date,
                source="yfinance_download_1d_close",
            )
    except Exception as exc:
        errors.append(f"download: {exc}")

    try:
        fast_info = getattr(yf.Ticker(ticker), "fast_info", {}) or {}
        for key in ("lastPrice", "last_price", "regularMarketPrice", "regular_market_price"):
            price = safe_float(fast_info.get(key))
            if price > 0:
                return Quote(
                    ticker=ticker,
                    price=round(price, 4),
                    quote_date=now_ist().date().isoformat(),
                    source=f"yfinance_fast_info_{key}",
                )
    except Exception as exc:
        errors.append(f"fast_info: {exc}")

    return Quote(ticker=ticker, error="; ".join(errors) or "no quote returned")


def quote_for(ticker: str, cache: dict[str, Quote]) -> Quote:
    if ticker not in cache:
        cache[ticker] = fetch_quote(ticker)
    return cache[ticker]


def position_shares(position: dict[str, Any]) -> int:
    return int(safe_float(position.get("total_shares", position.get("shares", 0))))


def position_entry(position: dict[str, Any]) -> float:
    return safe_float(position.get("avg_entry", position.get("entry_price", 0)))


def invested_value(position: dict[str, Any], shares: int, entry: float) -> float:
    total_cost = safe_float(position.get("total_cost"))
    if total_cost > 0:
        return total_cost
    return shares * entry


def update_price_fields(
    position: dict[str, Any],
    quote: Quote,
    sync_ts: str,
    *,
    symbol_override: str = "",
    ticker_override: str = "",
) -> RefreshRow:
    symbol = display_symbol(
        symbol_override or position.get("symbol") or position.get("name"),
        ticker_override or position.get("ticker"),
    )
    ticker = normalize_ticker(symbol, ticker_override or position.get("ticker"))
    old_price = safe_float(position.get("current_price"))
    shares = position_shares(position)
    entry = position_entry(position)

    if quote.error:
        return RefreshRow(
            pool="",
            file_label="",
            symbol=symbol,
            ticker=ticker,
            old_price=old_price,
            new_price=0.0,
            shares=shares,
            market_value=0.0,
            unrealized_pnl=0.0,
            unrealized_pnl_pct=0.0,
            quote_date=quote.quote_date,
            source=quote.source,
            changed=False,
            error=quote.error,
        )

    market_value = shares * quote.price
    invested = invested_value(position, shares, entry)
    pnl = market_value - invested
    pnl_pct = (pnl / invested * 100.0) if invested > 0 else 0.0
    changed = abs(old_price - quote.price) >= PRICE_EPSILON

    position["current_price"] = round(quote.price, 2)
    position["market_value"] = round(market_value, 2)
    position["unrealized_pnl"] = round(pnl, 2)
    position["unrealized_pnl_pct"] = round(pnl_pct, 2)
    position["last_price_sync"] = sync_ts

    return RefreshRow(
        pool="",
        file_label="",
        symbol=symbol,
        ticker=ticker,
        old_price=round(old_price, 2),
        new_price=round(quote.price, 2),
        shares=shares,
        market_value=round(market_value, 2),
        unrealized_pnl=round(pnl, 2),
        unrealized_pnl_pct=round(pnl_pct, 2),
        quote_date=quote.quote_date,
        source=quote.source,
        changed=changed,
    )


def label_row(row: RefreshRow, pool: str, file_label: str) -> RefreshRow:
    row.pool = pool
    row.file_label = file_label
    return row


def set_slot_current_price(slot: dict[str, Any], price: float) -> None:
    for key in list(slot.keys()):
        if str(key).startswith("Current"):
            slot[key] = round(price, 2)
            return


def refresh_pool_b_status(status: dict[str, Any], cache: dict[str, Quote], sync_ts: str) -> list[RefreshRow]:
    rows: list[RefreshRow] = []
    positions = status.get("positions", [])
    if not isinstance(positions, list):
        return rows

    symbol_to_price: dict[str, float] = {}
    mtm_value = 0.0
    for position in positions:
        if not isinstance(position, dict):
            continue
        ticker = normalize_ticker(position.get("symbol"), position.get("ticker"))
        quote = quote_for(ticker, cache)
        row = update_price_fields(position, quote, sync_ts)
        rows.append(label_row(row, "Pool B", "dip_buyer_status.json"))
        if not row.error:
            symbol_to_price[row.symbol] = row.new_price
            mtm_value += row.market_value

    for slot in status.get("slots", []):
        if not isinstance(slot, dict):
            continue
        symbol = display_symbol(slot.get("Symbol"))
        if symbol in symbol_to_price:
            set_slot_current_price(slot, symbol_to_price[symbol])

    if rows:
        cash = safe_float(status.get("cash"))
        start = safe_float(status.get("starting_capital"), 500000.0)
        status["current_equity"] = round(cash + mtm_value, 2)
        status["total_return_pct"] = (
            round((status["current_equity"] - start) / start * 100.0, 2) if start else 0.0
        )
        status["last_price_sync"] = sync_ts
    return rows


def refresh_pool_b_trades(trades_state: dict[str, Any], cache: dict[str, Quote], sync_ts: str) -> list[RefreshRow]:
    rows: list[RefreshRow] = []
    positions = trades_state.get("positions", {})
    if not isinstance(positions, dict):
        return rows

    mtm_value = 0.0
    for key, position in positions.items():
        if not isinstance(position, dict):
            continue
        ticker = normalize_ticker(key, position.get("ticker"))
        quote = quote_for(ticker, cache)
        row = update_price_fields(
            position,
            quote,
            sync_ts,
            symbol_override=key,
            ticker_override=ticker,
        )
        rows.append(label_row(row, "Pool B", "dip_buyer_trades.json"))
        if not row.error:
            mtm_value += row.market_value

    if rows:
        cash = safe_float(trades_state.get("cash"))
        trades_state["current_equity"] = round(cash + mtm_value, 2)
        trades_state["last_price_sync"] = sync_ts
    return rows


def refresh_pool_a_paper(paper_state: dict[str, Any], cache: dict[str, Quote], sync_ts: str) -> list[RefreshRow]:
    rows: list[RefreshRow] = []
    positions = paper_state.get("positions", {})
    if not isinstance(positions, dict):
        return rows

    for symbol, position in positions.items():
        if not isinstance(position, dict):
            continue
        ticker = normalize_ticker(symbol, position.get("ticker"))
        quote = quote_for(ticker, cache)
        row = update_price_fields(
            position,
            quote,
            sync_ts,
            symbol_override=symbol,
            ticker_override=ticker,
        )
        rows.append(label_row(row, "Pool A", "paper_trades.json"))

    if rows:
        paper_state["last_price_sync"] = sync_ts
    return rows


def refresh_pool_a_sheet(
    sheet_state: dict[str, Any],
    paper_state: dict[str, Any],
    cache: dict[str, Quote],
    sync_ts: str,
) -> list[RefreshRow]:
    rows: list[RefreshRow] = []
    positions = sheet_state.get("open_positions", [])
    if not isinstance(positions, list):
        return rows

    mtm_value = 0.0
    for position in positions:
        if not isinstance(position, dict):
            continue
        ticker = normalize_ticker(position.get("ticker"), position.get("ticker"))
        quote = quote_for(ticker, cache)
        row = update_price_fields(
            position,
            quote,
            sync_ts,
            symbol_override=position.get("ticker", ""),
            ticker_override=ticker,
        )
        rows.append(label_row(row, "Pool A", "archive/pool_a_daily_trade_sheet.json"))
        if not row.error:
            mtm_value += row.market_value

    if rows:
        cash = safe_float(paper_state.get("cash"))
        if cash > 0 or mtm_value > 0:
            sheet_state["portfolio_equity"] = round(cash + mtm_value, 2)
        sheet_state["last_price_sync"] = sync_ts
    return rows


def unique_changed_symbols(rows: list[RefreshRow]) -> list[str]:
    symbols = sorted({row.symbol for row in rows if row.changed and not row.error})
    return symbols


def write_report(
    mode: str,
    sync_ts: str,
    rows: list[RefreshRow],
    quote_cache: dict[str, Quote],
    files_written: list[str],
    errors: list[str],
) -> None:
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    stale_symbols = unique_changed_symbols(rows)
    refreshed_symbols = sorted({row.symbol for row in rows if not row.error})
    failed_symbols = sorted({row.symbol for row in rows if row.error})

    lines = [
        "# Runtime Price Refresh Report",
        "",
        f"- Run timestamp: `{sync_ts}`",
        f"- Mode: `{mode}`",
        f"- Runtime JSON writes: `{'enabled' if mode == 'write' else 'disabled'}`",
        f"- Report/log writes: `enabled`",
        "",
        "## Safety Confirmation",
        "",
        "- No orders placed.",
        "- No broker/execution_router calls made.",
        "- No new trades created.",
        "- No buy/sell logic modified.",
        "- Only dashboard/runtime price and mark-to-market fields are touched in write mode.",
        "",
        "## Files",
        "",
    ]
    if files_written:
        lines.extend(f"- Written: `{item}`" for item in files_written)
    else:
        lines.append("- Runtime JSON written: none")

    lines.extend([
        f"- Log: `{LOG_FILE.relative_to(ROOT)}`",
        f"- Report: `{REPORT_FILE.relative_to(ROOT)}`",
        "",
        "## Symbols Refreshed",
        "",
    ])
    if refreshed_symbols:
        lines.extend(f"- {symbol}" for symbol in refreshed_symbols)
    else:
        lines.append("- None")

    lines.extend([
        "",
        "## Stale Runtime Symbols Found",
        "",
    ])
    if stale_symbols:
        lines.extend(f"- {symbol}" for symbol in stale_symbols)
    else:
        lines.append("- None")

    lines.extend([
        "",
        "## Failed Symbols",
        "",
    ])
    if failed_symbols:
        lines.extend(f"- {symbol}" for symbol in failed_symbols)
    else:
        lines.append("- None")

    lines.extend([
        "",
        "## Price Details",
        "",
        "| Pool | File | Symbol | Old | New | Shares | Market Value | Unrealized PnL | PnL % | Quote Date | Source | Status |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|",
    ])
    for row in rows:
        status = f"ERROR: {row.error}" if row.error else ("STALE_UPDATED" if row.changed else "OK")
        lines.append(
            f"| {row.pool} | {row.file_label} | {row.symbol} | "
            f"{row.old_price:.2f} | {row.new_price:.2f} | {row.shares} | "
            f"{row.market_value:.2f} | {row.unrealized_pnl:.2f} | "
            f"{row.unrealized_pnl_pct:.2f}% | {row.quote_date} | {row.source} | {status} |"
        )

    if errors:
        lines.extend(["", "## Tool Errors", ""])
        lines.extend(f"- {item}" for item in errors)

    lines.extend([
        "",
        "## Quote Cache",
        "",
    ])
    for ticker, quote in sorted(quote_cache.items()):
        if quote.error:
            lines.append(f"- `{ticker}`: ERROR - {quote.error}")
        else:
            lines.append(f"- `{ticker}`: {quote.price:.2f} on {quote.quote_date} via {quote.source}")

    REPORT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Refresh runtime dashboard prices after market close without placing trades."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview updates without writing runtime JSON.")
    mode.add_argument("--write", action="store_true", help="Write refreshed price/MTM fields to runtime JSON.")
    return parser.parse_args()


def main() -> int:
    configure_utf8()
    args = parse_args()
    write_mode = bool(args.write)
    mode = "write" if write_mode else "dry-run"
    sync_ts = now_ist().strftime("%Y-%m-%d %H:%M:%S")

    logger = get_logger("runtime_price_refresh", LOG_FILE)
    logger.info("Starting runtime price refresh in %s mode", mode)

    quote_cache: dict[str, Quote] = {}
    files_written: list[str] = []
    errors: list[str] = []

    pool_b_status = safe_load_json(POOL_B_STATUS_FILE, {}, create_if_missing=False)
    pool_b_trades = safe_load_json(POOL_B_TRADES_FILE, {}, create_if_missing=False)
    pool_a_paper = safe_load_json(POOL_A_TRADES_FILE, {}, create_if_missing=False)
    pool_a_sheet = safe_load_json(POOL_A_SHEET_FILE, {}, create_if_missing=False)

    rows: list[RefreshRow] = []
    rows.extend(refresh_pool_b_status(pool_b_status, quote_cache, sync_ts))
    rows.extend(refresh_pool_b_trades(pool_b_trades, quote_cache, sync_ts))
    rows.extend(refresh_pool_a_paper(pool_a_paper, quote_cache, sync_ts))
    rows.extend(refresh_pool_a_sheet(pool_a_sheet, pool_a_paper, quote_cache, sync_ts))

    if write_mode:
        try:
            safe_write_json(POOL_B_STATUS_FILE, pool_b_status)
            files_written.append(str(POOL_B_STATUS_FILE.relative_to(ROOT)))
        except Exception as exc:
            errors.append(f"write {POOL_B_STATUS_FILE.name}: {exc}")
        try:
            safe_write_json(POOL_B_TRADES_FILE, pool_b_trades)
            files_written.append(str(POOL_B_TRADES_FILE.relative_to(ROOT)))
        except Exception as exc:
            errors.append(f"write {POOL_B_TRADES_FILE.name}: {exc}")
        try:
            safe_write_json(POOL_A_TRADES_FILE, pool_a_paper)
            files_written.append(str(POOL_A_TRADES_FILE.relative_to(ROOT)))
        except Exception as exc:
            errors.append(f"write {POOL_A_TRADES_FILE.name}: {exc}")
        try:
            safe_write_json(POOL_A_SHEET_FILE, pool_a_sheet)
            files_written.append(str(POOL_A_SHEET_FILE.relative_to(ROOT)))
        except Exception as exc:
            errors.append(f"write {POOL_A_SHEET_FILE.name}: {exc}")

    write_report(mode, sync_ts, rows, quote_cache, files_written, errors)

    stale = unique_changed_symbols(rows)
    logger.info("Symbols refreshed: %s", len({row.symbol for row in rows if not row.error}))
    logger.info("Stale runtime symbols found: %s", ", ".join(stale) if stale else "none")
    if errors:
        for item in errors:
            logger.error(item)

    print(f"Runtime price refresh mode: {mode}")
    print(f"Symbols refreshed: {len({row.symbol for row in rows if not row.error})}")
    print(f"Stale runtime symbols found: {', '.join(stale) if stale else 'none'}")
    print(f"Runtime JSON written: {', '.join(files_written) if files_written else 'none'}")
    print(f"Report: {REPORT_FILE}")
    print("Safety: no orders, no broker calls, no trade decisions changed.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
