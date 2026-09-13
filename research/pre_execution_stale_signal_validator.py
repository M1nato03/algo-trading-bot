"""Pre-execution stale-signal validator for Pool A scanner sheets.

Research/safety validation only. This module reads scanner candidates, checks
signal freshness and symbol-level technical state, and writes reports under
reports/pre_execution. It never places orders, calls broker/execution modules,
or mutates production portfolio state.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

import pandas as pd

from pool_a_trade_sheet_safety import is_diagnostic_trade_sheet

try:
    from research.data_freshness_guard import (
        DATA_FRESH,
        FRESH,
        NOT_PROMOTABLE_DUE_TO_STALE_DATA,
        PROMOTION_BLOCKED_STALE_DATA,
        REPORT_ONLY_NOT_PROMOTABLE,
        standard_freshness_result,
    )
except ImportError:  # pragma: no cover - supports direct script execution from research/.
    from data_freshness_guard import (
        DATA_FRESH,
        FRESH,
        NOT_PROMOTABLE_DUE_TO_STALE_DATA,
        PROMOTION_BLOCKED_STALE_DATA,
        REPORT_ONLY_NOT_PROMOTABLE,
        standard_freshness_result,
    )


ROOT = Path(__file__).resolve().parents[1]
TRADE_SHEET = ROOT / "archive" / "pool_a_daily_trade_sheet.json"
OUT_DIR = ROOT / "reports" / "pre_execution"
OUT_JSON = OUT_DIR / "pre_execution_validation.json"
OUT_CSV = OUT_DIR / "pre_execution_validation.csv"
OUT_REPORT = OUT_DIR / "pre_execution_validation_report.md"
IST = ZoneInfo("Asia/Kolkata")

ALLOW = "ALLOW"
WATCH = "WATCH"
BLOCK = "BLOCK"

BUY_ACTIONS = {"BUY", "ADD", "ENTER"}
SELL_ACTIONS = {"SELL", "EXIT", "REDUCE"}
VALID_EXTERNAL_STATES = {"STRONG_SELL", "SELL", "NEUTRAL", "BUY", "STRONG_BUY", "UNKNOWN"}


@dataclass(frozen=True)
class ValidationConfig:
    max_allowed_lag_trading_days: int = 0
    stale_signal_blocks_buy: bool = True
    severe_ret20_threshold: float = -0.05
    severe_ret60_threshold: float = -0.08
    volume_confirmation_ratio: float = 0.80
    override_test_mode: bool = False


def today_ist() -> date:
    return datetime.now(IST).date()


def parse_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    try:
        return pd.to_datetime(value).date()
    except Exception:
        return None


def normalize_symbol(symbol: Any) -> str:
    return str(symbol or "").strip().upper().replace(".NS", "")


def yfinance_symbol(symbol: str) -> str:
    clean = normalize_symbol(symbol)
    if not clean:
        return ""
    if clean.endswith(".BO") or clean.endswith(".NS"):
        return clean
    return f"{clean}.NS"


def is_weekend(day: date) -> bool:
    return day.weekday() >= 5


def is_trading_day(day: date, market_holidays: set[date] | None = None) -> bool:
    if is_weekend(day):
        return False
    return day not in (market_holidays or set())


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def default_ohlcv_provider(symbol: str, lookback_days: int = 320) -> pd.DataFrame:
    """Fetch daily OHLCV. Import yfinance lazily so tests do not need it."""
    try:
        import yfinance as yf  # type: ignore
    except Exception:
        return pd.DataFrame()

    yf_symbol = yfinance_symbol(symbol)
    if not yf_symbol:
        return pd.DataFrame()
    try:
        df = yf.download(
            yf_symbol,
            period=f"{lookback_days}d",
            interval="1d",
            auto_adjust=False,
            progress=False,
            threads=False,
            timeout=20,
        )
    except Exception:
        return pd.DataFrame()
    if df is None or df.empty:
        return pd.DataFrame()
    df = df.reset_index()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [str(col[0]) for col in df.columns]
    return df


def standardize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    out = df.copy()
    rename = {col: str(col).strip().title() for col in out.columns}
    out = out.rename(columns=rename)
    if "Date" not in out.columns:
        for candidate in ["Datetime", "Timestamp"]:
            if candidate in out.columns:
                out = out.rename(columns={candidate: "Date"})
                break
    required = {"Date", "Close"}
    if not required.issubset(out.columns):
        return pd.DataFrame()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce")
    out["Close"] = pd.to_numeric(out["Close"], errors="coerce")
    if "Volume" in out.columns:
        out["Volume"] = pd.to_numeric(out["Volume"], errors="coerce")
    out = out.dropna(subset=["Date", "Close"]).sort_values("Date").reset_index(drop=True)
    return out


def trading_day_lag(latest_date: date, current_date: date) -> int:
    if latest_date >= current_date:
        return 0
    days = 0
    cursor = latest_date
    while cursor < current_date:
        cursor = cursor + timedelta(days=1)
        if cursor.weekday() < 5:
            days += 1
    return days


def technical_snapshot(ohlcv: pd.DataFrame, config: ValidationConfig | None = None) -> dict[str, Any]:
    cfg = config or ValidationConfig()
    df = standardize_ohlcv(ohlcv)
    if df.empty:
        return {"data_missing": True}

    close = df["Close"]
    latest = df.iloc[-1]
    latest_close = float(latest["Close"])
    prev_close = float(close.iloc[-2]) if len(close) >= 2 else math.nan
    sma20 = float(close.tail(20).mean()) if len(close) >= 20 else math.nan
    sma50 = float(close.tail(50).mean()) if len(close) >= 50 else math.nan
    sma200 = float(close.tail(200).mean()) if len(close) >= 200 else math.nan
    ret20 = (latest_close / float(close.iloc[-21]) - 1.0) if len(close) >= 21 and close.iloc[-21] else math.nan
    ret60 = (latest_close / float(close.iloc[-61]) - 1.0) if len(close) >= 61 and close.iloc[-61] else math.nan
    latest_volume = float(latest.get("Volume", math.nan)) if "Volume" in df.columns else math.nan
    avg20_volume = float(df["Volume"].tail(20).mean()) if "Volume" in df.columns and len(df) >= 20 else math.nan
    volume_ratio = latest_volume / avg20_volume if avg20_volume and not math.isnan(avg20_volume) else math.nan

    below_sma20 = not math.isnan(sma20) and latest_close < sma20
    below_sma50 = not math.isnan(sma50) and latest_close < sma50
    below_sma200 = not math.isnan(sma200) and latest_close < sma200
    short_medium_weak = (
        (not math.isnan(ret20) and ret20 <= cfg.severe_ret20_threshold)
        and (not math.isnan(ret60) and ret60 <= cfg.severe_ret60_threshold)
    )
    daily_weak = not math.isnan(prev_close) and latest_close < prev_close
    severe_downtrend = below_sma200 or (below_sma20 and below_sma50 and daily_weak) or short_medium_weak

    return {
        "data_missing": False,
        "latest_ohlcv_date": latest["Date"].date().isoformat(),
        "latest_close": round(latest_close, 4),
        "previous_close": round(prev_close, 4) if not math.isnan(prev_close) else None,
        "sma20": round(sma20, 4) if not math.isnan(sma20) else None,
        "sma50": round(sma50, 4) if not math.isnan(sma50) else None,
        "sma200": round(sma200, 4) if not math.isnan(sma200) else None,
        "ret20": round(ret20, 6) if not math.isnan(ret20) else None,
        "ret60": round(ret60, 6) if not math.isnan(ret60) else None,
        "volume_ratio": round(volume_ratio, 4) if not math.isnan(volume_ratio) else None,
        "below_sma20": below_sma20,
        "below_sma50": below_sma50,
        "below_sma200": below_sma200,
        "daily_weak": daily_weak,
        "severe_downtrend": severe_downtrend,
    }


def extract_candidates(sheet: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for source_key, candidate_type in [
        ("buy_orders_for_tomorrow", "BUY_CANDIDATE"),
        ("exit_orders_for_tomorrow", "EXIT_REVIEW"),
    ]:
        values = sheet.get(source_key, []) if isinstance(sheet, dict) else []
        if not isinstance(values, list):
            continue
        for idx, item in enumerate(values, start=1):
            if not isinstance(item, dict):
                continue
            row = dict(item)
            row["_source_key"] = source_key
            row["_candidate_type"] = candidate_type
            row["_source_rank"] = idx
            rows.append(row)
    return rows


def external_state_for(symbol: str, external_technical_states: dict[str, str] | None) -> str:
    states = external_technical_states or {}
    value = states.get(normalize_symbol(symbol), states.get(str(symbol).upper(), "UNKNOWN"))
    value = str(value or "UNKNOWN").upper()
    return value if value in VALID_EXTERNAL_STATES else "UNKNOWN"


def classify_candidate(
    candidate: dict[str, Any],
    sheet: dict[str, Any],
    *,
    current_date: date,
    ohlcv_provider: Callable[[str], pd.DataFrame],
    external_technical_states: dict[str, str] | None = None,
    broad_regime: str = "UNKNOWN",
    market_holidays: set[date] | None = None,
    config: ValidationConfig | None = None,
) -> dict[str, Any]:
    cfg = config or ValidationConfig()
    symbol = normalize_symbol(candidate.get("ticker") or candidate.get("symbol"))
    action = str(candidate.get("action") or ("BUY" if candidate.get("_candidate_type") == "BUY_CANDIDATE" else "SELL")).upper()
    candidate_type = str(candidate.get("_candidate_type", "UNKNOWN"))
    signal_date = parse_date(sheet.get("as_of_date") or sheet.get("date"))
    external_state = external_state_for(symbol, external_technical_states)
    broad_is_bull = str(broad_regime or "").upper() in {"BULL", "BULLISH", "RISK_ON"}
    reason_codes: list[str] = []
    classification = ALLOW
    freshness_status = "UNKNOWN"
    freshness_schema: dict[str, Any] = {}

    if is_diagnostic_trade_sheet(sheet):
        reason_codes.append("DIAGNOSTIC_SHEET_NON_TRADABLE")
        classification = BLOCK

    if not symbol:
        reason_codes.append("DATA_MISSING")
        classification = BLOCK

    if signal_date is None:
        reason_codes.append("STALE_SIGNAL")
        classification = BLOCK
    elif signal_date < current_date:
        reason_codes.append("STALE_SIGNAL")
        if cfg.stale_signal_blocks_buy or action in BUY_ACTIONS:
            classification = BLOCK
        else:
            classification = max_decision(classification, WATCH)
    else:
        reason_codes.append("FRESH_SIGNAL")

    if action in SELL_ACTIONS or candidate_type == "EXIT_REVIEW":
        reason_codes.append("EXIT_ORDER_REPORTED_ONLY")
        classification = max_decision(classification, WATCH)

    if symbol:
        try:
            raw_ohlcv = ohlcv_provider(symbol)
        except Exception:
            raw_ohlcv = pd.DataFrame()
        df = standardize_ohlcv(raw_ohlcv)
    else:
        df = pd.DataFrame()
    tech = technical_snapshot(df, cfg)
    if tech.get("data_missing"):
        reason_codes.append("DATA_MISSING")
        classification = BLOCK
    else:
        latest_ohlcv_date = parse_date(tech.get("latest_ohlcv_date"))
        if latest_ohlcv_date is None:
            reason_codes.append("DATA_MISSING")
            classification = BLOCK
        else:
            lag = trading_day_lag(latest_ohlcv_date, current_date)
            tech["ohlcv_lag_trading_days"] = lag
            freshness_schema = standard_freshness_result(
                latest_ohlcv_date.isoformat(),
                current_date.isoformat(),
                max_allowed_lag_days=cfg.max_allowed_lag_trading_days,
            )
            freshness_status = str(freshness_schema.get("freshness_status", "UNKNOWN"))
            for reason in freshness_schema.get("reason_codes", []):
                reason_codes.append(reason)
            if not is_trading_day(current_date, market_holidays):
                classification = max_decision(classification, WATCH)
            elif lag > cfg.max_allowed_lag_trading_days:
                classification = BLOCK

    if action in BUY_ACTIONS and external_state == "STRONG_SELL" and not cfg.override_test_mode:
        reason_codes.append("EXTERNAL_STRONG_SELL_VETO")
        classification = BLOCK
    elif action in BUY_ACTIONS and external_state == "SELL":
        reason_codes.append("EXTERNAL_SELL_CAUTION")
        classification = max_decision(classification, WATCH)

    if action in BUY_ACTIONS and tech.get("severe_downtrend"):
        reason_codes.append("SYMBOL_DOWNTREND_VETO")
        classification = BLOCK

    volume_ratio = tech.get("volume_ratio")
    if action in BUY_ACTIONS and volume_ratio is not None and volume_ratio < cfg.volume_confirmation_ratio:
        reason_codes.append("VOLUME_NOT_CONFIRMED")
        classification = max_decision(classification, WATCH)

    non_overridable = {
        "STALE_SIGNAL",
        "DATA_STALE",
        "DATA_MISSING",
        "DIAGNOSTIC_SHEET_NON_TRADABLE",
        "EXTERNAL_STRONG_SELL_VETO",
        "SYMBOL_DOWNTREND_VETO",
    }
    if broad_is_bull and non_overridable.intersection(reason_codes):
        reason_codes.append("BULL_REGIME_NOT_SYMBOL_OVERRIDE")

    reason_codes.append(f"VALIDATION_{classification}")
    candidate_promotable = bool(classification == ALLOW and freshness_status == FRESH)
    if not candidate_promotable:
        reason_codes.append(REPORT_ONLY_NOT_PROMOTABLE)
        if freshness_status != FRESH:
            reason_codes.append(PROMOTION_BLOCKED_STALE_DATA)

    return {
        "symbol": symbol,
        "candidate_type": candidate_type,
        "source_key": candidate.get("_source_key", ""),
        "source_rank": candidate.get("_source_rank", ""),
        "sheet_date": signal_date.isoformat() if signal_date else "",
        "current_date": current_date.isoformat(),
        "action": action,
        "classification": classification,
        "freshness_status": freshness_status,
        "promotable": candidate_promotable,
        "promotion_status": "PROMOTABLE" if candidate_promotable else NOT_PROMOTABLE_DUE_TO_STALE_DATA,
        "freshness_reason_codes": "|".join(freshness_schema.get("reason_codes", [])),
        "external_technical_state": external_state,
        "broad_regime": broad_regime,
        "not_converted_to_order": True,
        "reason_codes": "|".join(dict.fromkeys(reason_codes)),
        **tech,
    }


def max_decision(current: str, proposed: str) -> str:
    rank = {ALLOW: 0, WATCH: 1, BLOCK: 2}
    return proposed if rank[proposed] > rank[current] else current


def validate_trade_sheet(
    sheet: dict[str, Any],
    *,
    current_date: date | None = None,
    ohlcv_provider: Callable[[str], pd.DataFrame] | None = None,
    external_technical_states: dict[str, str] | None = None,
    broad_regime: str = "UNKNOWN",
    market_holidays: set[date] | None = None,
    config: ValidationConfig | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    current = current_date or today_ist()
    provider = ohlcv_provider or default_ohlcv_provider
    candidates = extract_candidates(sheet)
    rows = [
        classify_candidate(
            candidate,
            sheet,
            current_date=current,
            ohlcv_provider=provider,
            external_technical_states=external_technical_states,
            broad_regime=broad_regime,
            market_holidays=market_holidays,
            config=config,
        )
        for candidate in candidates
    ]
    summary = summarize(rows, sheet, current)
    return rows, summary


def summarize(rows: list[dict[str, Any]], sheet: dict[str, Any], current_date: date) -> dict[str, Any]:
    counts = {ALLOW: 0, WATCH: 0, BLOCK: 0}
    for row in rows:
        counts[row["classification"]] = counts.get(row["classification"], 0) + 1
    non_promotable = [row for row in rows if not bool(row.get("promotable", False))]
    return {
        "generated_at": datetime.now(IST).isoformat(timespec="seconds"),
        "current_date": current_date.isoformat(),
        "sheet_date": str(sheet.get("as_of_date") or sheet.get("date") or ""),
        "sheet_status": str(sheet.get("status", "UNKNOWN")),
        "trade_sheet_type": str(sheet.get("trade_sheet_type", "UNKNOWN")),
        "diagnostic_only": bool(sheet.get("diagnostic_only", False)),
        "candidate_count": len(rows),
        "allow_count": counts.get(ALLOW, 0),
        "watch_count": counts.get(WATCH, 0),
        "block_count": counts.get(BLOCK, 0),
        "non_promotable_count": len(non_promotable),
        "non_promotable_due_to_freshness_count": sum(
            1
            for row in non_promotable
            if PROMOTION_BLOCKED_STALE_DATA in str(row.get("reason_codes", ""))
        ),
        # DECLINED vs FAILED. The count above is a JUDGEMENT: the validator ran,
        # looked at the bar, and refused to promote it. The count below is the
        # check NOT RUNNING - no usable OHLCV came back at all. They are not
        # interchangeable, and the CI wrapper's critical FAIL depends on exactly
        # this distinction, so it is measured here rather than inferred there.
        "data_missing_count": sum(
            1 for row in rows if bool(row.get("data_missing"))
        ),
        "report_only": True,
        "orders_created": 0,
        "production_state_mutated": False,
    }


def markdown_report(rows: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    lines = [
        "# Pre-Execution Stale Signal Validation",
        "",
        "Research/safety validation only. No live trading, broker calls, order placement, or production JSON mutation.",
        "",
        "## Summary",
        "",
        f"- Generated: `{summary['generated_at']}`",
        f"- Current date: `{summary['current_date']}`",
        f"- Sheet date: `{summary['sheet_date']}`",
        f"- Sheet status: `{summary['sheet_status']}`",
        f"- Trade sheet type: `{summary['trade_sheet_type']}`",
        f"- Candidates: `{summary['candidate_count']}`",
        f"- ALLOW/WATCH/BLOCK: `{summary['allow_count']}/{summary['watch_count']}/{summary['block_count']}`",
        "",
        "## Candidate Decisions",
        "",
    ]
    if not rows:
        lines.append("No scanner candidates were found.")
    else:
        columns = [
            "symbol",
            "action",
            "candidate_type",
            "classification",
            "freshness_status",
            "external_technical_state",
            "latest_ohlcv_date",
            "latest_close",
            "reason_codes",
        ]
        lines.append("| " + " | ".join(columns) + " |")
        lines.append("| " + " | ".join(["---"] * len(columns)) + " |")
        for row in rows:
            values = [str(row.get(col, "")).replace("|", "\\|").replace("\n", " ") for col in columns]
            lines.append("| " + " | ".join(values) + " |")
    lines.extend([
        "",
        "## Safety Notes",
        "",
        "- `BLOCK` and `WATCH` are report classifications only; this module does not create or route orders.",
        "- Broad bull regime is never allowed to override stale data, diagnostic sheets, strong sell external state, or severe symbol downtrend.",
        "- Weekend/holiday freshness uncertainty is marked with `NEEDS_MARKET_CALENDAR` instead of a fake pass.",
    ])
    return "\n".join(lines) + "\n"


def write_reports(rows: list[dict[str, Any]], summary: dict[str, Any]) -> dict[str, str]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"summary": summary, "candidates": rows}
    write_json(OUT_JSON, payload)
    pd.DataFrame(rows).to_csv(OUT_CSV, index=False)
    OUT_REPORT.write_text(markdown_report(rows, summary), encoding="utf-8")
    return {
        "json": str(OUT_JSON),
        "csv": str(OUT_CSV),
        "markdown": str(OUT_REPORT),
    }


def run_validation(
    *,
    trade_sheet_path: Path = TRADE_SHEET,
    current_date: date | None = None,
    external_technical_states: dict[str, str] | None = None,
    broad_regime: str = "UNKNOWN",
    config: ValidationConfig | None = None,
) -> dict[str, Any]:
    sheet = load_json(trade_sheet_path, {})
    rows, summary = validate_trade_sheet(
        sheet,
        current_date=current_date,
        external_technical_states=external_technical_states,
        broad_regime=broad_regime,
        config=config,
    )
    outputs = write_reports(rows, summary)
    return {"summary": summary, "candidates": rows, "outputs": outputs}


def parse_external_states(values: list[str]) -> dict[str, str]:
    states: dict[str, str] = {}
    for value in values:
        if "=" not in value:
            continue
        symbol, state = value.split("=", 1)
        states[normalize_symbol(symbol)] = state.strip().upper()
    return states


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Pool A scanner candidates before execution.")
    parser.add_argument("--trade-sheet", default=str(TRADE_SHEET))
    parser.add_argument("--current-date", default="")
    parser.add_argument("--broad-regime", default="UNKNOWN")
    parser.add_argument("--external-technical-state", action="append", default=[])
    parser.add_argument("--override-test-mode", action="store_true")
    args = parser.parse_args()

    current = parse_date(args.current_date) if args.current_date else None
    config = ValidationConfig(override_test_mode=bool(args.override_test_mode))
    result = run_validation(
        trade_sheet_path=Path(args.trade_sheet),
        current_date=current,
        external_technical_states=parse_external_states(args.external_technical_state),
        broad_regime=args.broad_regime,
        config=config,
    )
    summary = result["summary"]
    print(
        "Pre-execution validation complete: "
        f"ALLOW={summary['allow_count']} WATCH={summary['watch_count']} BLOCK={summary['block_count']}"
    )
    print(f"Report: {OUT_REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
