"""
Reusable data freshness guard for research/reporting scripts.

Read-only utility. It does not place orders, call broker/execution modules, or
write production state. Reports should use this before making strategy
promotion recommendations from cached OHLCV/data.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CACHE_PATH = ROOT_DIR / "archive" / "raw_nifty500_cache.csv"
FALLBACK_PARQUET_PATH = ROOT_DIR / "archive" / "nifty50_master_history.parquet"

FRESH = "FRESH"
STALE = "STALE"
MISSING = "MISSING"
NEEDS_MARKET_CALENDAR = "NEEDS_MARKET_CALENDAR"
UNKNOWN = "UNKNOWN"

DATA_FRESH = "DATA_FRESH"
DATA_STALE = "DATA_STALE"
DATA_MISSING = "DATA_MISSING"
WEEKEND_OR_HOLIDAY_AMBIGUOUS = "WEEKEND_OR_HOLIDAY_AMBIGUOUS"
POINT_IN_TIME_UNSAFE = "POINT_IN_TIME_UNSAFE"
PROMOTION_BLOCKED_STALE_DATA = "PROMOTION_BLOCKED_STALE_DATA"
REPORT_ONLY_NOT_PROMOTABLE = "REPORT_ONLY_NOT_PROMOTABLE"
NOT_PROMOTABLE_DUE_TO_STALE_DATA = "NOT_PROMOTABLE_DUE_TO_STALE_DATA"


def _base_symbol(symbol: Any) -> str:
    value = str(symbol or "").strip().upper()
    for suffix in (".NS", ".BO"):
        if value.endswith(suffix):
            return value[: -len(suffix)]
    return value


def _date_iso(value: Any) -> str | None:
    try:
        ts = pd.Timestamp(value).tz_localize(None)
    except Exception:
        return None
    if pd.isna(ts):
        return None
    return ts.date().isoformat()


def _standardize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "Date" not in out.columns:
        return pd.DataFrame()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    out = out.dropna(subset=["Date"])
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        if col not in out.columns:
            out[col] = np.nan
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=["Open", "High", "Low", "Close"])
    out = out.sort_values("Date").drop_duplicates("Date", keep="last")
    out = out.set_index("Date")
    return out[["Open", "High", "Low", "Close", "Volume"]]


@lru_cache(maxsize=4)
def _load_cache_from_path(path_text: str) -> dict[str, pd.DataFrame]:
    path = Path(path_text)
    raw = pd.DataFrame()
    if path.exists() and path.suffix.lower() == ".csv":
        try:
            raw = pd.read_csv(path, usecols=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"])
        except Exception:
            raw = pd.DataFrame()
    elif path.exists() and path.suffix.lower() in {".parquet", ".pq"}:
        try:
            raw = pd.read_parquet(path)
            raw = raw[["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]]
        except Exception:
            raw = pd.DataFrame()
    if raw.empty:
        return {}
    raw["Ticker"] = raw["Ticker"].astype(str).str.upper().str.replace(".NS", "", regex=False)
    frames: dict[str, pd.DataFrame] = {}
    for base, group in raw.groupby("Ticker", sort=False):
        frames[str(base).upper()] = _standardize_ohlcv(group)
    return frames


def _resolve_data_source(
    data_source: dict[str, pd.DataFrame] | pd.DataFrame | None = None,
    cache_path: str | Path | None = None,
) -> dict[str, pd.DataFrame]:
    if isinstance(data_source, dict):
        return {_base_symbol(key): value for key, value in data_source.items() if isinstance(value, pd.DataFrame)}
    if isinstance(data_source, pd.DataFrame):
        if "Ticker" not in data_source.columns:
            return {"": _standardize_ohlcv(data_source.reset_index() if "Date" not in data_source.columns else data_source)}
        frames: dict[str, pd.DataFrame] = {}
        for base, group in data_source.groupby(data_source["Ticker"].astype(str).map(_base_symbol), sort=False):
            frames[str(base).upper()] = _standardize_ohlcv(group)
        return frames
    path = Path(cache_path) if cache_path else DEFAULT_CACHE_PATH
    if not path.exists() and path == DEFAULT_CACHE_PATH:
        path = FALLBACK_PARQUET_PATH
    return _load_cache_from_path(str(path))


def get_latest_available_date(
    symbol: str,
    data_source: dict[str, pd.DataFrame] | pd.DataFrame | None = None,
    cache_path: str | Path | None = None,
) -> str | None:
    """Return the latest available OHLCV date for one symbol."""
    frames = _resolve_data_source(data_source, cache_path)
    frame = frames.get(_base_symbol(symbol), pd.DataFrame())
    if frame.empty and "" in frames:
        frame = frames[""]
    if frame.empty:
        return None
    try:
        return pd.Timestamp(frame.index.max()).date().isoformat()
    except Exception:
        return None


def _trading_lag_days(latest_date: str | None, status_date: str | None) -> int | None:
    if not latest_date or not status_date:
        return None
    try:
        start = np.datetime64(pd.Timestamp(latest_date).date(), "D")
        end = np.datetime64(pd.Timestamp(status_date).date(), "D")
    except Exception:
        return None
    if end <= start:
        return 0
    return int(np.busday_count(start, end))


def _is_trading_day_assumed(value: str | None) -> bool:
    """Weekend-only trading-day assumption until a full NSE holiday calendar exists."""
    if not value:
        return False
    try:
        return pd.Timestamp(value).weekday() < 5
    except Exception:
        return False


def standard_freshness_result(
    latest_data_date: str | pd.Timestamp | None,
    as_of_date: str | pd.Timestamp | None,
    *,
    max_allowed_lag_days: int = 1,
    point_in_time_safe: bool = True,
    report_only: bool = False,
) -> dict[str, Any]:
    """Return the project-wide freshness schema used by research/promotion gates.

    The result is intentionally conservative. Weekend or holiday ambiguity is not
    treated as a pass because the project does not yet have a full NSE holiday
    calendar wired into the guard.
    """
    latest_iso = _date_iso(latest_data_date)
    as_of_iso = _date_iso(as_of_date)
    is_trading_day_assumed = _is_trading_day_assumed(as_of_iso)
    reason_codes: list[str] = []
    lag = _trading_lag_days(latest_iso, as_of_iso)
    status = UNKNOWN
    promotable = False

    if latest_iso is None:
        status = MISSING
        reason_codes.append(DATA_MISSING)
    elif as_of_iso is None:
        status = UNKNOWN
        reason_codes.append(DATA_MISSING)
    elif not is_trading_day_assumed:
        status = NEEDS_MARKET_CALENDAR
        reason_codes.extend([NEEDS_MARKET_CALENDAR, WEEKEND_OR_HOLIDAY_AMBIGUOUS])
    elif lag is None:
        status = UNKNOWN
        reason_codes.append(DATA_MISSING)
    elif lag > max_allowed_lag_days:
        status = STALE
        reason_codes.append(DATA_STALE)
    else:
        status = FRESH
        reason_codes.append(DATA_FRESH)
        promotable = True

    if not point_in_time_safe:
        reason_codes.append(POINT_IN_TIME_UNSAFE)
        promotable = False
    if report_only:
        reason_codes.append(REPORT_ONLY_NOT_PROMOTABLE)
        promotable = False
    if not promotable:
        reason_codes.append(PROMOTION_BLOCKED_STALE_DATA)
        reason_codes.append(REPORT_ONLY_NOT_PROMOTABLE)

    return {
        "freshness_status": status,
        "latest_data_date": latest_iso,
        "as_of_date": as_of_iso,
        "max_allowed_lag_days": int(max_allowed_lag_days),
        "is_trading_day_assumed": bool(is_trading_day_assumed),
        "promotable": bool(promotable),
        "reason_codes": list(dict.fromkeys(reason_codes)),
        "lag_days": lag,
        "point_in_time_safe": bool(point_in_time_safe),
    }


def not_promotable_label(result: dict[str, Any]) -> str:
    """Return a stable label for reports that cannot support promotion."""
    if result.get("promotable"):
        return "PROMOTABLE"
    return NOT_PROMOTABLE_DUE_TO_STALE_DATA


def compare_to_status_date(
    latest_date: str | None,
    status_date: str | None,
    max_allowed_lag_trading_days: int = 1,
) -> dict[str, Any]:
    """Compare a latest data date with a report/status date."""
    latest_iso = _date_iso(latest_date)
    status_iso = _date_iso(status_date)
    missing = latest_iso is None
    lag = _trading_lag_days(latest_iso, status_iso)
    stale = bool(missing or (lag is not None and lag > max_allowed_lag_trading_days))
    standard = standard_freshness_result(
        latest_iso,
        status_iso,
        max_allowed_lag_days=max_allowed_lag_trading_days,
    )
    return {
        "status_date": status_iso,
        "latest_available_date": latest_iso,
        "lag_days": lag,
        "stale_data": stale,
        "missing_data": missing,
        "freshness_status": standard["freshness_status"],
        "promotable": standard["promotable"],
        "reason_codes": "|".join(standard["reason_codes"]),
    }


def _forward_available(
    symbol: str,
    status_date: str | None,
    days: int,
    frames: dict[str, pd.DataFrame],
) -> bool:
    status_iso = _date_iso(status_date)
    if not status_iso:
        return False
    frame = frames.get(_base_symbol(symbol), pd.DataFrame())
    if frame.empty:
        return False
    try:
        anchor = pd.Timestamp(status_iso)
    except Exception:
        return False
    return len(frame[frame.index > anchor].head(days)) >= days


def summarize_freshness(
    symbols: list[str] | tuple[str, ...] | set[str],
    status_date: str | pd.Timestamp | None,
    data_source: dict[str, pd.DataFrame] | pd.DataFrame | None = None,
    cache_path: str | Path | None = None,
    max_allowed_lag_trading_days: int = 1,
) -> pd.DataFrame:
    """Build a freshness table with stale/missing/forward-window fields."""
    frames = _resolve_data_source(data_source, cache_path)
    rows: list[dict[str, Any]] = []
    for symbol in symbols:
        clean = _base_symbol(symbol)
        latest = get_latest_available_date(clean, data_source=frames)
        comparison = compare_to_status_date(latest, status_date, max_allowed_lag_trading_days)
        rows.append(
            {
                "symbol": clean,
                **comparison,
                "forward_5d_available": _forward_available(clean, comparison["status_date"], 5, frames),
                "forward_10d_available": _forward_available(clean, comparison["status_date"], 10, frames),
                "forward_20d_available": _forward_available(clean, comparison["status_date"], 20, frames),
            }
        )
    return pd.DataFrame(
        rows,
        columns=[
            "symbol",
            "status_date",
            "latest_available_date",
            "lag_days",
            "stale_data",
            "missing_data",
            "freshness_status",
            "promotable",
            "reason_codes",
            "forward_5d_available",
            "forward_10d_available",
            "forward_20d_available",
        ],
    )


def _markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    out = df.fillna("n/a")
    headers = [str(col) for col in out.columns]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for _, row in out.iterrows():
        lines.append("| " + " | ".join(str(row[col]) for col in out.columns) + " |")
    return "\n".join(lines)


def format_markdown_freshness_section(summary: pd.DataFrame) -> str:
    """Format a conservative freshness section for markdown reports."""
    if summary.empty:
        return "## Data Freshness\n\n_No symbols were available for freshness checks._"
    stale = summary[summary["stale_data"].fillna(False).astype(bool)]
    missing_forward = summary[
        ~(
            summary["forward_5d_available"].fillna(False).astype(bool)
            | summary["forward_10d_available"].fillna(False).astype(bool)
            | summary["forward_20d_available"].fillna(False).astype(bool)
        )
    ]
    latest_global = summary["latest_available_date"].dropna().max() if summary["latest_available_date"].notna().any() else "n/a"
    status = summary["status_date"].dropna().iloc[0] if summary["status_date"].notna().any() else "n/a"
    rows = [
        "## Data Freshness",
        "",
        f"- Status date: `{status}`",
        f"- Latest available data date: `{latest_global}`",
        f"- Stale symbols count: `{len(stale)}`",
        f"- Symbols missing all forward windows: `{len(missing_forward)}`",
        "- Promotion rule: stale, missing, unknown, weekend/holiday ambiguous, or point-in-time unsafe data is `NOT_PROMOTABLE_DUE_TO_STALE_DATA`.",
        "",
        _markdown_table(stale if not stale.empty else summary.head(0)),
    ]
    return "\n".join(rows)
