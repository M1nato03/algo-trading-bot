"""
shadow_risk_logger.py - Quant Sniper v8 NLP Risk Analyst Shadow Mode

This script observes Pool A buy candidates and logs the NLP risk analyst's
classification. It never mutates portfolio state, trade sheets, or execution
decisions. Even BLOCK_NEW_BUY is recorded as telemetry only.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


ARCHIVE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ARCHIVE_DIR.parent
TRADE_SHEET_FILE = ARCHIVE_DIR / "pool_a_daily_trade_sheet.json"
SHADOW_LOG_FILE = ARCHIVE_DIR / "shadow_risk_log.json"
NEWS_CACHE_FILE = PROJECT_ROOT / "news_cache.json"
MAX_HEADLINES_PER_TICKER = 5

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pool_a_trade_sheet_safety import diagnostic_block_reason, is_diagnostic_trade_sheet

try:
    from sentiment_engine import analyze_headline_risk, fetch_headlines
except Exception as exc:  # pragma: no cover - defensive runtime fallback
    IMPORT_ERROR = exc

    def fetch_headlines(force_refresh: bool = False) -> list[dict[str, Any]]:
        return []

    def analyze_headline_risk(
        text: str, ticker: str = "UNKNOWN", source: str = "unknown"
    ) -> dict[str, Any]:
        return {
            "ticker": ticker,
            "event_type": "engine_unavailable",
            "source_type": source,
            "is_metaphor_or_slang": False,
            "materiality": "low",
            "confidence": 0.0,
            "requires_confirmation": True,
            "action_allowed": "HUMAN_REVIEW_REQUIRED",
            "reason": f"sentiment_engine import failed: {IMPORT_ERROR}",
        }


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return default


def atomic_write_json(path: Path, payload: Any) -> None:
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    tmp_path.replace(path)


def clean_ticker(ticker: str) -> str:
    return str(ticker or "").upper().replace(".NS", "").replace(".BO", "").strip()


def headline_title(headline: Any) -> str:
    if isinstance(headline, str):
        return headline.strip()
    if isinstance(headline, dict):
        return str(
            headline.get("title")
            or headline.get("headline")
            or headline.get("text")
            or ""
        ).strip()
    return ""


def headline_source(headline: Any) -> str:
    if isinstance(headline, dict):
        return str(headline.get("source") or headline.get("source_type") or "unknown")
    return "unknown"


def ticker_in_headline(ticker: str, title: str) -> bool:
    base = clean_ticker(ticker)
    if not base or not title:
        return False

    title_upper = title.upper()
    variants = {
        base,
        base.replace("-", " "),
        base.replace("&", "AND"),
        base.replace("&", " AND "),
    }

    for variant in variants:
        variant = variant.strip()
        if not variant:
            continue
        pattern = rf"(?<![A-Z0-9]){re.escape(variant)}(?![A-Z0-9])"
        if re.search(pattern, title_upper):
            return True
    return False


def load_trade_sheet() -> dict[str, Any]:
    sheet = load_json(TRADE_SHEET_FILE, {})
    if not isinstance(sheet, dict):
        raise ValueError(f"{TRADE_SHEET_FILE} is not a JSON object.")
    return sheet


def load_latest_headlines() -> list[dict[str, Any]]:
    try:
        headlines = fetch_headlines(force_refresh=False)
        if headlines:
            return [h for h in headlines if headline_title(h)]
    except Exception as exc:
        print(f"WARN: sentiment_engine.fetch_headlines failed: {exc}")

    cache = load_json(NEWS_CACHE_FILE, {})
    cached_headlines = cache.get("headlines", []) if isinstance(cache, dict) else []
    return [h for h in cached_headlines if headline_title(h)]


def matching_headlines(ticker: str, headlines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    matches = [h for h in headlines if ticker_in_headline(ticker, headline_title(h))]
    return matches[:MAX_HEADLINES_PER_TICKER]


def no_news_record(log_date: str, order: dict[str, Any]) -> dict[str, Any]:
    ticker = clean_ticker(order.get("ticker", "UNKNOWN"))
    return {
        "date": log_date,
        "ticker": ticker,
        "headline": f"No recent ticker-specific headline found for {ticker}.",
        "source": "shadow_risk_logger",
        "risk_action": "NO_ACTION",
        "event_type": "no_recent_headline",
        "confidence": 1.0,
        "candidate_in_pool_a": True,
        "actual_trade_taken": True,
        "entry_price": float(order.get("current_price") or order.get("entry_reference_price") or 0.0),
        "t1_return": None,
        "t5_return": None,
        "t20_return": None,
    }


def build_log_record(
    log_date: str,
    order: dict[str, Any],
    headline: dict[str, Any],
) -> dict[str, Any]:
    ticker = clean_ticker(order.get("ticker", "UNKNOWN"))
    title = headline_title(headline)
    source = headline_source(headline)
    analysis = analyze_headline_risk(title, ticker=ticker, source=source)

    return {
        "date": log_date,
        "ticker": ticker,
        "headline": title,
        "source": source,
        "risk_action": str(analysis.get("action_allowed") or "HUMAN_REVIEW_REQUIRED"),
        "event_type": str(analysis.get("event_type") or "unknown"),
        "confidence": float(analysis.get("confidence") or 0.0),
        "candidate_in_pool_a": True,
        "actual_trade_taken": True,
        "entry_price": float(order.get("current_price") or order.get("entry_reference_price") or 0.0),
        "t1_return": None,
        "t5_return": None,
        "t20_return": None,
    }


def append_shadow_records(records: list[dict[str, Any]]) -> None:
    existing = load_json(SHADOW_LOG_FILE, [])
    if not isinstance(existing, list):
        existing = []
    existing.extend(records)
    atomic_write_json(SHADOW_LOG_FILE, existing)


def main() -> None:
    sheet = load_trade_sheet()
    if is_diagnostic_trade_sheet(sheet):
        print("=" * 72)
        print("Quant Sniper v8 - Shadow Risk Logger")
        print("=" * 72)
        print("Diagnostic Pool A sheet detected; no shadow risk records appended.")
        print(f"Reason: {diagnostic_block_reason(sheet)}")
        print("=" * 72)
        return

    buy_orders = sheet.get("buy_orders_for_tomorrow", [])
    if not isinstance(buy_orders, list):
        raise ValueError("pool_a_daily_trade_sheet.json buy_orders_for_tomorrow must be a list.")

    log_date = str(sheet.get("date") or sheet.get("as_of_date") or datetime.now().strftime("%Y-%m-%d"))
    headlines = load_latest_headlines()
    records: list[dict[str, Any]] = []

    for order in buy_orders:
        if not isinstance(order, dict):
            continue
        ticker = clean_ticker(order.get("ticker", "UNKNOWN"))
        matches = matching_headlines(ticker, headlines)
        if not matches:
            records.append(no_news_record(log_date, order))
            continue
        for headline in matches:
            records.append(build_log_record(log_date, order, headline))

    append_shadow_records(records)
    print("=" * 72)
    print("Quant Sniper v8 - Shadow Risk Logger")
    print("=" * 72)
    print(f"Buy orders scanned : {len(buy_orders)}")
    print(f"Headlines loaded   : {len(headlines)}")
    print(f"Records appended   : {len(records)}")
    print(f"Shadow log file    : {SHADOW_LOG_FILE}")
    print("=" * 72)


if __name__ == "__main__":
    main()
