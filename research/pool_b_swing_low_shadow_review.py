"""
Read-only Pool B swing-low shadow review.

Inputs:
- dip_buyer_status.json
- dip_buyer_log.txt
- local archive OHLCV cache where available
- dip_buyer_trades.json only as read-only metadata enrichment for entry dates

Outputs:
- reports/pool_b_swing_low_shadow_review/swing_low_shadow_summary.csv
- reports/pool_b_swing_low_shadow_review/swing_low_shadow_events.csv
- reports/pool_b_swing_low_shadow_review/swing_low_shadow_review.md

This script does not place orders, import broker/execution modules, send alerts,
or mutate production trade history.
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pool_b_swing_low_guard import (  # noqa: E402
    RECOVERING,
    STRUCTURE_BROKEN,
    STRUCTURE_OK,
    STRUCTURE_WEAK,
    config_from_env,
    evaluate_swing_low_guard,
    next_add_tranche_for_position,
)

try:
    from research.data_freshness_guard import (  # noqa: E402
        format_markdown_freshness_section,
        summarize_freshness,
    )
except ModuleNotFoundError:
    from data_freshness_guard import (  # noqa: E402
        format_markdown_freshness_section,
        summarize_freshness,
    )


STATUS_FILE = ROOT_DIR / "dip_buyer_status.json"
TRADES_FILE = ROOT_DIR / "dip_buyer_trades.json"
LOG_FILE = ROOT_DIR / "dip_buyer_log.txt"
RAW_CACHE_FILE = ROOT_DIR / "archive" / "raw_nifty500_cache.csv"
MASTER_PARQUET_FILE = ROOT_DIR / "archive" / "nifty50_master_history.parquet"

OUT_DIR = ROOT_DIR / "reports" / "pool_b_swing_low_shadow_review"
SUMMARY_CSV = OUT_DIR / "swing_low_shadow_summary.csv"
EVENTS_CSV = OUT_DIR / "swing_low_shadow_events.csv"
REPORT_MD = OUT_DIR / "swing_low_shadow_review.md"

STATE_ORDER = [STRUCTURE_OK, STRUCTURE_WEAK, STRUCTURE_BROKEN, RECOVERING]


def _safe_float(value: Any, default: float = np.nan) -> float:
    try:
        out = float(value)
        return out if math.isfinite(out) else default
    except Exception:
        return default


def _base_symbol(ticker: str) -> str:
    value = str(ticker or "").strip().upper()
    for suffix in (".NS", ".BO"):
        if value.endswith(suffix):
            return value[: -len(suffix)]
    return value


def _ticker_from_symbol(symbol: str) -> str:
    value = str(symbol or "").strip().upper()
    if not value:
        return ""
    if value.endswith((".NS", ".BO")):
        return value
    return f"{value}.NS"


def _date_iso(value: Any) -> str | None:
    try:
        ts = pd.Timestamp(value).tz_localize(None)
    except Exception:
        return None
    if pd.isna(ts):
        return None
    return ts.date().isoformat()


def _load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _standardize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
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


def _add_sma200(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "SMA200" not in out.columns:
        out["SMA200"] = pd.to_numeric(out["Close"], errors="coerce").rolling(200).mean()
    return out


def load_price_cache() -> tuple[dict[str, pd.DataFrame], str]:
    raw = pd.DataFrame()
    source = "missing"
    if RAW_CACHE_FILE.exists():
        try:
            raw = pd.read_csv(RAW_CACHE_FILE, usecols=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"])
            source = "archive/raw_nifty500_cache.csv"
        except Exception:
            raw = pd.DataFrame()
    if raw.empty and MASTER_PARQUET_FILE.exists():
        try:
            raw = pd.read_parquet(MASTER_PARQUET_FILE)
            raw = raw[["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]]
            source = "archive/nifty50_master_history.parquet"
        except Exception:
            raw = pd.DataFrame()

    prices: dict[str, pd.DataFrame] = {}
    if raw.empty:
        return prices, source
    raw["Ticker"] = raw["Ticker"].astype(str).str.upper().str.replace(".NS", "", regex=False)
    for base, grp in raw.groupby("Ticker", sort=False):
        prices[str(base).upper()] = _add_sma200(_standardize_ohlcv(grp))
    return prices, source


def load_trade_entry_dates() -> dict[str, str]:
    data = _load_json(TRADES_FILE, {})
    positions = data.get("positions", {}) if isinstance(data, dict) else {}
    out: dict[str, str] = {}
    if isinstance(positions, dict):
        for ticker, pos in positions.items():
            if not isinstance(pos, dict):
                continue
            entry_date = pos.get("entry_date")
            if entry_date:
                out[str(ticker).upper()] = str(entry_date)
    return out


def enrich_status_position(pos: dict[str, Any], entry_dates: dict[str, str]) -> dict[str, Any]:
    out = dict(pos)
    ticker = str(out.get("ticker") or _ticker_from_symbol(out.get("symbol", ""))).upper()
    out["ticker"] = ticker
    out.setdefault("name", out.get("symbol") or _base_symbol(ticker))
    out.setdefault("entry_date", entry_dates.get(ticker))
    return out


def nearest_price_row(df: pd.DataFrame, date_text: str | None) -> tuple[pd.Timestamp | None, pd.Series | None]:
    if df.empty:
        return None, None
    if date_text:
        try:
            event_date = pd.Timestamp(date_text).tz_localize(None)
        except Exception:
            event_date = None
    else:
        event_date = None
    if event_date is None:
        return pd.Timestamp(df.index[-1]), df.iloc[-1]
    before = df[df.index <= event_date]
    if before.empty:
        return None, None
    return pd.Timestamp(before.index[-1]), before.iloc[-1]


def compute_forward_metrics(
    df: pd.DataFrame,
    event_date_text: str | None,
    structural_stop: float | None,
    freshness: dict[str, Any] | None,
) -> dict[str, Any]:
    freshness = freshness or {}
    latest_available_date = freshness.get("latest_available_date")
    status_date = freshness.get("status_date")
    stale_data = bool(freshness.get("stale_data", False))
    missing_data = bool(freshness.get("missing_data", latest_available_date is None))
    event_date, row = nearest_price_row(df, event_date_text)
    if event_date is None or row is None:
        return {
            "latest_available_date": latest_available_date,
            "latest_ohlcv_date": latest_available_date,
            "status_date": status_date,
            "lag_days": freshness.get("lag_days"),
            "stale_data": stale_data,
            "missing_data": missing_data,
            "forward_5d_available": bool(freshness.get("forward_5d_available", False)),
            "forward_10d_available": bool(freshness.get("forward_10d_available", False)),
            "forward_20d_available": bool(freshness.get("forward_20d_available", False)),
            "event_price_date": None,
            "event_close": np.nan,
            "return_5d_pct": np.nan,
            "return_10d_pct": np.nan,
            "return_20d_pct": np.nan,
            "max_adverse_excursion_pct": np.nan,
            "reclaimed_structural_stop": False,
            "recovered_above_sma200": False,
        }

    close0 = _safe_float(row.get("Close"))
    future = df[df.index > event_date].head(20)
    forward_5d_available = bool(freshness.get("forward_5d_available", len(future) >= 5))
    forward_10d_available = bool(freshness.get("forward_10d_available", len(future) >= 10))
    forward_20d_available = bool(freshness.get("forward_20d_available", len(future) >= 20))

    def ret_at(days: int) -> float:
        if not math.isfinite(close0) or close0 <= 0 or len(future) < days:
            return np.nan
        close_n = _safe_float(future.iloc[days - 1].get("Close"))
        return (close_n / close0 - 1.0) * 100.0 if math.isfinite(close_n) else np.nan

    if future.empty or not math.isfinite(close0) or close0 <= 0:
        mae = np.nan
        reclaimed = False
        recovered_sma = False
    else:
        min_low = _safe_float(pd.to_numeric(future["Low"], errors="coerce").min())
        mae = (min_low / close0 - 1.0) * 100.0 if math.isfinite(min_low) else np.nan
        stop = _safe_float(structural_stop)
        reclaimed = bool(math.isfinite(stop) and (pd.to_numeric(future["Close"], errors="coerce") > stop).any())
        recovered_sma = bool((pd.to_numeric(future["Close"], errors="coerce") > pd.to_numeric(future["SMA200"], errors="coerce")).any())

    return {
        "latest_available_date": latest_available_date,
        "latest_ohlcv_date": latest_available_date,
        "status_date": status_date,
        "lag_days": freshness.get("lag_days"),
        "stale_data": stale_data,
        "missing_data": missing_data,
        "forward_5d_available": forward_5d_available,
        "forward_10d_available": forward_10d_available,
        "forward_20d_available": forward_20d_available,
        "event_price_date": event_date.date().isoformat(),
        "event_close": round(close0, 4) if math.isfinite(close0) else np.nan,
        "return_5d_pct": round(ret_at(5), 4) if math.isfinite(ret_at(5)) else np.nan,
        "return_10d_pct": round(ret_at(10), 4) if math.isfinite(ret_at(10)) else np.nan,
        "return_20d_pct": round(ret_at(20), 4) if math.isfinite(ret_at(20)) else np.nan,
        "max_adverse_excursion_pct": round(mae, 4) if math.isfinite(mae) else np.nan,
        "reclaimed_structural_stop": reclaimed,
        "recovered_above_sma200": recovered_sma,
    }


def estimated_add_capital(status: dict[str, Any], tranche: int | None) -> float:
    slot_budget = _safe_float(status.get("slot_budget"), 56_250.0)
    vault_balance = _safe_float(status.get("vault_balance"), 50_000.0)
    if tranche == 2:
        return slot_budget * 0.5
    if tranche == 3:
        return min(vault_balance, 25_000.0)
    return 0.0


def parse_log_shadow_events(symbol_to_ticker: dict[str, str]) -> list[dict[str, Any]]:
    if not LOG_FILE.exists():
        return []
    events: list[dict[str, Any]] = []
    current_date = None
    header_pattern = re.compile(r"POOL B SCANNER\s+.\s+(\d{4}-\d{2}-\d{2})")
    event_pattern = re.compile(
        r"SHADOW SWING-LOW GATE:\s+(?P<symbol>[A-Z0-9_&.-]+)\s+T(?P<tranche>[23]).*?"
        r"state=(?P<state>[A-Z_]+).*?stop=(?P<stop>[^|]+).*?below_closes=(?P<below>\d+)",
        re.IGNORECASE,
    )
    for line in LOG_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
        header = header_pattern.search(line)
        if header:
            current_date = header.group(1)
        match = event_pattern.search(line)
        if not match:
            continue
        symbol = match.group("symbol").upper()
        stop_raw = re.sub(r"[^0-9.\-]", "", match.group("stop"))
        events.append(
            {
                "event_source": "dip_buyer_log",
                "event_date": current_date,
                "symbol": symbol,
                "ticker": symbol_to_ticker.get(symbol, _ticker_from_symbol(symbol)),
                "tranche_affected": int(match.group("tranche")),
                "structure_state": match.group("state").upper(),
                "structural_stop": _safe_float(stop_raw),
                "consecutive_closes_below_stop": int(match.group("below")),
                "would_block_add": True,
            }
        )
    return events


def snapshot_rows_from_status(status: dict[str, Any], prices: dict[str, pd.DataFrame], entry_dates: dict[str, str]) -> list[dict[str, Any]]:
    cfg = config_from_env()
    last_scan = status.get("last_scan")
    rows: list[dict[str, Any]] = []
    for raw_pos in status.get("positions", []):
        if not isinstance(raw_pos, dict):
            continue
        pos = enrich_status_position(raw_pos, entry_dates)
        ticker = str(pos.get("ticker", "")).upper()
        base = _base_symbol(ticker)
        df = prices.get(base, pd.DataFrame())
        if last_scan and not df.empty:
            try:
                df = df[df.index <= pd.Timestamp(last_scan)]
            except Exception:
                pass
        tranche = next_add_tranche_for_position(pos)
        embedded = pos.get("swing_low_guard") if isinstance(pos.get("swing_low_guard"), dict) else None
        guard = embedded or evaluate_swing_low_guard(df, pos, tranche, cfg)
        rows.append(
            {
                "event_source": "current_status_embedded" if embedded else "current_status_recomputed",
                "event_date": last_scan,
                "symbol": pos.get("symbol") or pos.get("name") or base,
                "ticker": ticker,
                "tranche_affected": guard.get("affected_tranche") or tranche,
                "structure_state": guard.get("structure_state", "UNKNOWN"),
                "latest_swing_low": guard.get("latest_swing_low"),
                "latest_swing_low_date": guard.get("latest_swing_low_date"),
                "structural_stop": guard.get("structural_stop"),
                "atr_buffer_used": guard.get("atr_buffer"),
                "consecutive_closes_below_stop": guard.get("consecutive_closes_below_stop", 0),
                "would_block_add": bool(guard.get("would_block_add")),
                "reason": guard.get("reason"),
                "avg_entry": pos.get("avg_entry"),
                "current_price": pos.get("current_price"),
                "dist_to_sma200_pct": pos.get("dist_to_sma200_pct"),
                "rsi": pos.get("rsi"),
            }
        )
    return rows


def status_blocked_events(status: dict[str, Any]) -> list[dict[str, Any]]:
    guard = status.get("swing_low_guard", {}) if isinstance(status, dict) else {}
    candidates = guard.get("blocked_add_candidates", []) if isinstance(guard, dict) else []
    out: list[dict[str, Any]] = []
    for item in candidates:
        if not isinstance(item, dict):
            continue
        symbol = str(item.get("symbol") or item.get("ticker") or "").upper()
        ticker = str(item.get("ticker") or _ticker_from_symbol(symbol)).upper()
        out.append(
            {
                "event_source": "status_blocked_candidate",
                "event_date": status.get("last_scan"),
                "symbol": symbol or _base_symbol(ticker),
                "ticker": ticker,
                "tranche_affected": item.get("tranche"),
                "structure_state": item.get("structure_state"),
                "latest_swing_low": item.get("latest_swing_low"),
                "structural_stop": item.get("structural_stop"),
                "consecutive_closes_below_stop": item.get("consecutive_closes_below_stop", 0),
                "would_block_add": True,
                "reason": item.get("reason"),
            }
        )
    return out


def classify_impact(row: pd.Series, add_capital: float) -> dict[str, Any]:
    mae = _safe_float(row.get("max_adverse_excursion_pct"))
    ret20 = _safe_float(row.get("return_20d_pct"))
    reclaimed = bool(row.get("reclaimed_structural_stop"))
    recovered = bool(row.get("recovered_above_sma200"))
    avoided_drawdown = bool(math.isfinite(mae) and mae <= -2.0)
    false_block = bool((math.isfinite(ret20) and ret20 > 0) or recovered)
    estimated_saved = add_capital * abs(mae) / 100.0 if avoided_drawdown and math.isfinite(mae) else 0.0
    estimated_missed = add_capital * max(ret20, 0.0) / 100.0 if math.isfinite(ret20) else 0.0
    return {
        "avoided_before_further_drawdown": avoided_drawdown,
        "false_block_candidate": false_block and not avoided_drawdown,
        "estimated_capital_saved": round(estimated_saved, 2),
        "estimated_missed_recovery": round(estimated_missed, 2),
        "reclaimed_or_recovered": reclaimed or recovered,
    }


def build_events(status: dict[str, Any], prices: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    entry_dates = load_trade_entry_dates()
    snapshot_rows = snapshot_rows_from_status(status, prices, entry_dates)
    symbol_to_ticker = {str(r.get("symbol", "")).upper(): str(r.get("ticker", "")).upper() for r in snapshot_rows}
    all_rows = snapshot_rows + status_blocked_events(status) + parse_log_shadow_events(symbol_to_ticker)
    status_date = _date_iso(status.get("last_scan"))
    symbols = sorted({_base_symbol(str(row.get("ticker") or row.get("symbol") or "")) for row in all_rows if row.get("ticker") or row.get("symbol")})
    freshness_summary = summarize_freshness(symbols, status_date, data_source=prices)
    freshness_by_symbol = freshness_summary.set_index("symbol").to_dict("index") if not freshness_summary.empty else {}

    enriched: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    for row in all_rows:
        ticker = str(row.get("ticker", "")).upper()
        base = _base_symbol(ticker)
        key = (row.get("event_source"), row.get("event_date"), ticker, row.get("tranche_affected"), row.get("would_block_add"))
        if key in seen:
            continue
        seen.add(key)
        df = prices.get(base, pd.DataFrame())
        forward = compute_forward_metrics(df, row.get("event_date"), row.get("structural_stop"), freshness_by_symbol.get(base, {}))
        tranche = int(row["tranche_affected"]) if str(row.get("tranche_affected", "")).isdigit() else None
        add_capital = estimated_add_capital(status, tranche)
        merged = {**row, **forward, "estimated_add_capital": round(add_capital, 2)}
        merged.update(classify_impact(pd.Series(merged), add_capital))
        enriched.append(merged)
    return pd.DataFrame(enriched), freshness_summary


def build_summary(status: dict[str, Any], events: pd.DataFrame, price_source: str, price_latest_date: str | None) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    positions = events[events["event_source"].astype(str).str.startswith("current_status")] if not events.empty else pd.DataFrame()
    state_counts = Counter(positions.get("structure_state", pd.Series(dtype=str)).dropna().astype(str))
    for state in STATE_ORDER:
        rows.append({"section": "open_positions_by_structure_state", "key": state, "value": int(state_counts.get(state, 0))})

    blocked = events[events.get("would_block_add", False) == True] if not events.empty else pd.DataFrame()  # noqa: E712
    rows.append({"section": "would_block_add", "key": "total", "value": int(len(blocked))})
    for tranche, count in blocked.get("tranche_affected", pd.Series(dtype=object)).value_counts(dropna=False).items():
        rows.append({"section": "would_block_add_by_tranche", "key": f"T{tranche}", "value": int(count)})
    for symbol, count in blocked.get("symbol", pd.Series(dtype=object)).value_counts(dropna=False).items():
        rows.append({"section": "would_block_add_by_symbol", "key": str(symbol), "value": int(count)})
    for state, count in blocked.get("structure_state", pd.Series(dtype=object)).value_counts(dropna=False).items():
        rows.append({"section": "would_block_add_by_structure_state", "key": str(state), "value": int(count)})

    if not blocked.empty:
        rows.extend(
            [
                {
                    "section": "impact",
                    "key": "adds_avoided_before_further_drawdown",
                    "value": int(blocked["avoided_before_further_drawdown"].sum()),
                },
                {"section": "impact", "key": "false_block_candidates", "value": int(blocked["false_block_candidate"].sum())},
                {
                    "section": "impact",
                    "key": "estimated_capital_saved",
                    "value": round(float(pd.to_numeric(blocked["estimated_capital_saved"], errors="coerce").sum()), 2),
                },
                {
                    "section": "impact",
                    "key": "estimated_missed_recovery",
                    "value": round(float(pd.to_numeric(blocked["estimated_missed_recovery"], errors="coerce").sum()), 2),
                },
            ]
        )
    else:
        rows.extend(
            [
                {"section": "impact", "key": "adds_avoided_before_further_drawdown", "value": 0},
                {"section": "impact", "key": "false_block_candidates", "value": 0},
                {"section": "impact", "key": "estimated_capital_saved", "value": 0.0},
                {"section": "impact", "key": "estimated_missed_recovery", "value": 0.0},
            ]
        )

    rows.append({"section": "metadata", "key": "last_scan", "value": status.get("last_scan")})
    rows.append({"section": "metadata", "key": "status_date", "value": _date_iso(status.get("last_scan"))})
    rows.append({"section": "metadata", "key": "price_source", "value": price_source})
    rows.append({"section": "metadata", "key": "price_cache_latest_date", "value": price_latest_date})
    rows.append({"section": "metadata", "key": "open_positions", "value": status.get("open_positions", 0)})
    stale_count = int(events.get("stale_data", pd.Series(dtype=bool)).fillna(False).astype(bool).sum()) if not events.empty else 0
    rows.append({"section": "data_freshness", "key": "stale_symbols_count", "value": stale_count})
    for col in ["forward_5d_available", "forward_10d_available", "forward_20d_available"]:
        missing = int((~events.get(col, pd.Series(dtype=bool)).fillna(False).astype(bool)).sum()) if not events.empty else 0
        rows.append({"section": "data_freshness", "key": f"missing_{col}", "value": missing})
    return pd.DataFrame(rows)


def recommendation_from_summary(summary: pd.DataFrame, events: pd.DataFrame) -> str:
    if not events.empty:
        stale = events.get("stale_data", pd.Series(dtype=bool)).fillna(False).astype(bool)
        missing_forward = ~(
            events.get("forward_5d_available", pd.Series(dtype=bool)).fillna(False).astype(bool)
            | events.get("forward_10d_available", pd.Series(dtype=bool)).fillna(False).astype(bool)
            | events.get("forward_20d_available", pd.Series(dtype=bool)).fillna(False).astype(bool)
        )
        if bool((stale & missing_forward).any()):
            return "KEEP_SHADOW_MODE_DATA_STALE"
    blocked = events[events.get("would_block_add", False) == True] if not events.empty else pd.DataFrame()  # noqa: E712
    if blocked.empty:
        return "keep shadow mode"
    total = len(blocked)
    avoided = int(blocked["avoided_before_further_drawdown"].sum())
    false_blocks = int(blocked["false_block_candidate"].sum())
    t3_count = int((blocked["tranche_affected"].astype(str) == "3").sum())
    avoided_rate = avoided / total if total else 0.0
    false_rate = false_blocks / total if total else 0.0
    if total < 10:
        return "keep shadow mode"
    if t3_count > 0 and avoided_rate >= 0.60 and false_rate <= 0.30:
        return "enable T3-only block"
    if avoided_rate >= 0.70 and false_rate <= 0.20:
        return "enable T2/T3 block"
    if false_rate >= 0.50:
        return "reject guard"
    return "keep shadow mode"


def _markdown_table(df: pd.DataFrame, max_rows: int = 20) -> str:
    if df.empty:
        return "_No rows._"
    out = df.head(max_rows).fillna("n/a")
    headers = [str(c) for c in out.columns]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for _, row in out.iterrows():
        lines.append("| " + " | ".join(str(row[c]) for c in out.columns) + " |")
    if len(df) > max_rows:
        lines.append(f"\n_Showing {max_rows} of {len(df)} rows._")
    return "\n".join(lines)


def build_report(
    status: dict[str, Any],
    summary: pd.DataFrame,
    events: pd.DataFrame,
    price_source: str,
    price_latest_date: str | None,
    freshness_summary: pd.DataFrame,
) -> str:
    recommendation = recommendation_from_summary(summary, events)
    positions = events[events["event_source"].astype(str).str.startswith("current_status")] if not events.empty else pd.DataFrame()
    blocked = events[events.get("would_block_add", False) == True] if not events.empty else pd.DataFrame()  # noqa: E712
    status_date = _date_iso(status.get("last_scan"))
    stale_symbols = (
        freshness_summary[freshness_summary["stale_data"].fillna(False).astype(bool)]
        if not freshness_summary.empty
        else pd.DataFrame()
    )

    state_table = summary[summary["section"] == "open_positions_by_structure_state"][["key", "value"]].rename(
        columns={"key": "structure_state", "value": "open_positions"}
    )
    impact_table = summary[summary["section"] == "impact"][["key", "value"]]

    lines = [
        "# Pool B Swing-Low Shadow Review",
        "",
        "Read-only review. This script does not enable blocking, change exits, place orders, call broker/execution modules, or mutate production trade history.",
        "",
        "## Inputs",
        "",
        f"- Status file: `{STATUS_FILE.name}`",
        f"- Log file: `{LOG_FILE.name}`",
        f"- Price source: `{price_source}`",
        f"- Price cache latest date: `{price_latest_date or 'n/a'}`",
        f"- Last scan: `{status.get('last_scan')}`",
        f"- Open positions in status: `{status.get('open_positions', len(positions))}`",
        "",
        format_markdown_freshness_section(freshness_summary),
        "",
        "## Open Positions By Structure",
        "",
        _markdown_table(state_table),
        "",
        "## Would-Block Add Counts",
        "",
        f"- Total would-block add events: `{len(blocked)}`",
        "",
    ]

    if not blocked.empty:
        count_cols = ["event_source", "event_date", "symbol", "tranche_affected", "structure_state", "structural_stop"]
        lines.extend([_markdown_table(blocked[count_cols]), ""])
    else:
        lines.extend(["No current or logged would-block T2/T3 add candidates were found.", ""])

    lines.extend(
        [
            "## Forward Behavior",
            "",
            _markdown_table(
                blocked[
                    [
                        "symbol",
                        "tranche_affected",
                        "latest_ohlcv_date",
                        "status_date",
                        "stale_data",
                        "forward_5d_available",
                        "forward_10d_available",
                        "forward_20d_available",
                        "return_5d_pct",
                        "return_10d_pct",
                        "return_20d_pct",
                        "max_adverse_excursion_pct",
                        "reclaimed_structural_stop",
                        "recovered_above_sma200",
                    ]
                ]
                if not blocked.empty
                else pd.DataFrame()
            ),
            "",
            "## Estimated Impact",
            "",
            _markdown_table(impact_table),
            "",
            "## Recommendation",
            "",
            f"Recommendation: **{recommendation.upper()}**.",
            "",
        ]
    )

    if recommendation == "KEEP_SHADOW_MODE_DATA_STALE":
        lines.append("Blunt read: forward evidence is unavailable because local OHLCV data is stale. Keep this guard in shadow mode until the cache is refreshed.")
    elif recommendation == "keep shadow mode":
        lines.append("Blunt read: there is not enough clean forward evidence yet to enforce this gate. Keep collecting shadow observations.")
    elif recommendation == "enable T3-only block":
        lines.append("Blunt read: only the emergency-vault T3 path has enough evidence to consider gating first.")
    elif recommendation == "enable T2/T3 block":
        lines.append("Blunt read: the signal looks strong enough in this sample, but it should still be staged behind a config flip.")
    else:
        lines.append("Blunt read: the guard is creating too many likely false blocks relative to avoided drawdown.")
    lines.append("")
    if stale_symbols.empty and price_latest_date and status_date and str(price_latest_date) < str(status_date):
        lines.append(
            f"Data caveat: local OHLCV cache ends on {price_latest_date}, before the status date {status_date}. "
            "Forward behavior for current shadow candidates will stay blank until fresher data is available."
        )
        lines.append("")
    lines.append("Full swing-low exits remain rejected by research; this review is only about stop-add gating.")
    return "\n".join(lines)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    status = _load_json(STATUS_FILE, {})
    if not isinstance(status, dict):
        status = {}
    prices, price_source = load_price_cache()
    events, freshness_summary = build_events(status, prices)
    latest_date = (
        freshness_summary["latest_available_date"].dropna().max()
        if not freshness_summary.empty and freshness_summary["latest_available_date"].notna().any()
        else None
    )
    summary = build_summary(status, events, price_source, latest_date)
    report = build_report(status, summary, events, price_source, latest_date, freshness_summary)

    summary.to_csv(SUMMARY_CSV, index=False)
    events.to_csv(EVENTS_CSV, index=False)
    REPORT_MD.write_text(report, encoding="utf-8")
    print(f"Wrote {SUMMARY_CSV}")
    print(f"Wrote {EVENTS_CSV}")
    print(f"Wrote {REPORT_MD}")
    print(f"Recommendation: {recommendation_from_summary(summary, events)}")


if __name__ == "__main__":
    main()
