"""Refresh/audit the Full System v0.8 research input chain.

Research/data-refresh only. Writes reports under reports/full_system_replay and
does not touch production JSON state, execution code, or approved_universe.json.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from data_freshness_guard import (
    NOT_PROMOTABLE_DUE_TO_STALE_DATA,
    PROMOTION_BLOCKED_STALE_DATA,
    REPORT_ONLY_NOT_PROMOTABLE,
    not_promotable_label,
    standard_freshness_result,
)


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "full_system_replay"

INVENTORY_CSV = OUT_DIR / "full_system_v0_8_input_chain_inventory.csv"
AUDIT_CSV = OUT_DIR / "full_system_v0_8_input_chain_refresh_audit.csv"
REPORT_MD = OUT_DIR / "full_system_v0_8_input_chain_refresh_report.md"

TODAY = pd.Timestamp.now().normalize()
V08_START = pd.Timestamp("2021-02-01")
V08_END = pd.Timestamp("2026-04-30")

try:
    import yfinance as yf  # type: ignore
except Exception:  # pragma: no cover - dependency may be absent in some runtimes.
    yf = None


INPUTS = [
    {
        "input_name": "OLD_POOL_A_EXACT_REPLAY_EQUITY",
        "path": REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv",
        "role": "Old Pool A exact replay curve",
        "refresh_type": "HISTORICAL_REPLAY_STATIC",
        "required": True,
    },
    {
        "input_name": "HMM_3_TRAIN_EXPANDING_DAILY_POSTURE",
        "path": REPORTS / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv",
        "role": "Persisted HMM train-expanding posture used by v0.8",
        "refresh_type": "RESEARCH_DERIVED_STATIC",
        "required": True,
    },
    {
        "input_name": "HMM_3_TRAIN_EXPANDING_EQUITY",
        "path": REPORTS / "hmm_regime" / "hmm_3_train_expanding_equity_curve.csv",
        "role": "Persisted HMM train-expanding reference equity",
        "refresh_type": "RESEARCH_DERIVED_STATIC",
        "required": True,
    },
    {
        "input_name": "LOW_VOL_DAILY_EQUITY",
        "path": REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_equity_curve.csv",
        "role": "Low-Vol Sector daily MTM curve",
        "refresh_type": "RESEARCH_DERIVED_STATIC",
        "required": True,
    },
    {
        "input_name": "LOW_VOL_DAILY_REBALANCE_LOG",
        "path": REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_rebalance_log.csv",
        "role": "Low-Vol Sector rebalance evidence",
        "refresh_type": "RESEARCH_DERIVED_STATIC",
        "required": True,
    },
    {
        "input_name": "FULL_SYSTEM_V0_7_COMPONENT_CURVES",
        "path": OUT_DIR / "full_system_v0_7_equity_curve.csv",
        "role": "v0.8 component source curves and v0.7 comparator",
        "refresh_type": "RESEARCH_DERIVED_STATIC",
        "required": True,
    },
    {
        "input_name": "FULL_SYSTEM_V0_8_EQUITY",
        "path": OUT_DIR / "full_system_v0_8_equity_curve.csv",
        "role": "v0.8 replay output before rerun",
        "refresh_type": "STALE_NEEDS_REBUILD",
        "required": True,
    },
    {
        "input_name": "FULL_SYSTEM_V0_8_SUMMARY",
        "path": OUT_DIR / "full_system_v0_8_summary.csv",
        "role": "v0.8 replay summary before rerun",
        "refresh_type": "STALE_NEEDS_REBUILD",
        "required": True,
    },
    {
        "input_name": "NIFTY_BENCHMARK_CACHE",
        "path": OUT_DIR / "nifty_benchmark_cache.csv",
        "role": "NIFTY benchmark cache",
        "refresh_type": "REFRESHED_MARKET_DATA",
        "required": True,
        "yf_symbol": "^NSEI",
    },
    {
        "input_name": "GOLD_BENCHMARK_CACHE",
        "path": OUT_DIR / "gold_benchmark_cache.csv",
        "role": "Gold / GOLDBEES benchmark cache",
        "refresh_type": "REFRESHED_MARKET_DATA",
        "required": True,
        "yf_symbol": "GOLDBEES.NS",
    },
    {
        "input_name": "BHARAT_BOND_BENCHMARK_CACHE",
        "path": OUT_DIR / "bharat_bond_benchmark_cache.csv",
        "role": "Bharat Bond / EBBETF0430 benchmark cache",
        "refresh_type": "REFRESHED_MARKET_DATA",
        "required": True,
        "yf_symbol": "EBBETF0430.NS",
    },
]


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def read_table(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        if path.suffix.lower() == ".parquet":
            return pd.read_parquet(path)
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def is_date_column(column: str) -> bool:
    name = str(column).strip().lower()
    exact_names = {
        "date",
        "datetime",
        "timestamp",
        "entry_date",
        "exit_date",
        "rebalance_date",
        "price_date",
        "latest_date",
        "latest_price_date",
        "latest_ohlcv_date",
    }
    return name in exact_names or name.endswith("_date")


def parse_dates(df: pd.DataFrame) -> tuple[str, str, str]:
    if df.empty:
        return "", "", ""
    date_cols = [col for col in df.columns if is_date_column(col)]
    parsed = []
    used = []
    for col in date_cols:
        values = pd.to_datetime(df[col], errors="coerce")
        try:
            values = values.dt.tz_localize(None)
        except Exception:
            pass
        values = values.dropna()
        if not values.empty:
            parsed.append(values)
            used.append(str(col))
    if not parsed and isinstance(df.index, pd.DatetimeIndex):
        values = pd.Series(df.index).dropna()
        parsed.append(values)
        used.append("index")
    if not parsed:
        return "", "", ""
    all_dates = pd.concat(parsed, ignore_index=True)
    return ";".join(used), all_dates.min().date().isoformat(), all_dates.max().date().isoformat()


def normalize_yf(raw: pd.DataFrame) -> pd.DataFrame:
    if raw is None or raw.empty:
        return pd.DataFrame(columns=["Date", "Close"])
    df = raw.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.reset_index()
    date_col = "Date" if "Date" in df.columns else df.columns[0]
    if "Close" not in df.columns:
        return pd.DataFrame(columns=["Date", "Close"])
    out = df[[date_col, "Close"]].copy().rename(columns={date_col: "Date"})
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    out["Close"] = pd.to_numeric(out["Close"], errors="coerce")
    out = out.dropna(subset=["Date", "Close"]).sort_values("Date").drop_duplicates("Date", keep="last")
    return out


def refresh_benchmark(path: Path, yf_symbol: str) -> dict[str, Any]:
    if yf is None:
        return {"refresh_status": "REFRESH_SKIPPED_YFINANCE_UNAVAILABLE", "refresh_rows": 0, "refresh_error": "yfinance unavailable"}
    try:
        data = yf.download(yf_symbol, period="max", progress=False, auto_adjust=True, threads=False)
        prices = normalize_yf(data)
        if prices.empty:
            return {"refresh_status": "REFRESH_FAILED_EMPTY_YFINANCE", "refresh_rows": 0, "refresh_error": "empty yfinance response"}
        path.parent.mkdir(parents=True, exist_ok=True)
        prices.to_csv(path, index=False)
        return {
            "refresh_status": "REFRESHED_MARKET_DATA",
            "refresh_rows": len(prices),
            "refresh_min_date": prices["Date"].min().date().isoformat(),
            "refresh_max_date": prices["Date"].max().date().isoformat(),
            "refresh_error": "",
        }
    except Exception as exc:
        return {"refresh_status": "REFRESH_FAILED", "refresh_rows": 0, "refresh_error": f"{type(exc).__name__}: {exc}"}


def inspect_input(item: dict[str, Any], *, after_refresh: bool = False) -> dict[str, Any]:
    path = Path(item["path"])
    exists = path.exists()
    stat = path.stat() if exists else None
    df = read_table(path)
    date_cols, min_date, max_date = parse_dates(df)
    age_days = None
    if max_date:
        age_days = int((TODAY - pd.Timestamp(max_date).normalize()).days)
    modified_age_days = int((TODAY - pd.Timestamp(datetime.fromtimestamp(stat.st_mtime)).normalize()).days) if stat else None
    row_count = len(df) if not df.empty else 0

    status = item["refresh_type"]
    gate = "PASS"
    reason = "OK"
    if not exists:
        gate = "FAIL"
        reason = "MISSING_REQUIRED_INPUT" if item.get("required") else "MISSING_OPTIONAL_INPUT"
        status = "UNKNOWN"
    elif row_count == 0:
        gate = "FAIL"
        reason = "EMPTY_OR_UNREADABLE"
    elif item["refresh_type"] == "REFRESHED_MARKET_DATA":
        if age_days is None:
            gate = "WARN"
            reason = "NO_DATE_COVERAGE"
        elif age_days > 5:
            gate = "WARN"
            reason = "MARKET_DATA_STALE_GT_5_DAYS"
            if not after_refresh:
                status = "STALE_NEEDS_REBUILD"
        else:
            reason = "MARKET_DATA_FRESH"
    elif item["refresh_type"] in {"HISTORICAL_REPLAY_STATIC", "RESEARCH_DERIVED_STATIC"}:
        reason = "STATIC_RESEARCH_INPUT_NOT_MARKET_REFRESHABLE"
    elif item["refresh_type"] == "STALE_NEEDS_REBUILD":
        gate = "WARN"
        reason = "REBUILD_BY_RERUNNING_V0_8"

    schema = standard_freshness_result(
        max_date or (datetime.fromtimestamp(stat.st_mtime).date().isoformat() if stat else None),
        TODAY.date().isoformat(),
        max_allowed_lag_days=5 if item["refresh_type"] == "REFRESHED_MARKET_DATA" else 14,
        point_in_time_safe=item["refresh_type"] != "STALE_NEEDS_REBUILD",
        report_only=item["refresh_type"] in {"HISTORICAL_REPLAY_STATIC", "RESEARCH_DERIVED_STATIC"},
    )
    if gate in {"WARN", "FAIL"}:
        schema["promotable"] = False
        if PROMOTION_BLOCKED_STALE_DATA not in schema["reason_codes"]:
            schema["reason_codes"].append(PROMOTION_BLOCKED_STALE_DATA)
        if REPORT_ONLY_NOT_PROMOTABLE not in schema["reason_codes"]:
            schema["reason_codes"].append(REPORT_ONLY_NOT_PROMOTABLE)

    return {
        "input_name": item["input_name"],
        "role": item["role"],
        "file_path": rel(path),
        "exists": exists,
        "file_size": int(stat.st_size) if stat else 0,
        "row_count": row_count,
        "date_columns": date_cols,
        "min_date": min_date,
        "max_date": max_date,
        "age_days_from_max_date": age_days,
        "modified_age_days": modified_age_days,
        "classification": status,
        "gate": gate,
        "reason": reason,
        "freshness_status": schema["freshness_status"],
        "latest_data_date": schema["latest_data_date"],
        "as_of_date": schema["as_of_date"],
        "max_allowed_lag_days": schema["max_allowed_lag_days"],
        "is_trading_day_assumed": schema["is_trading_day_assumed"],
        "promotable": bool(schema["promotable"]),
        "promotion_status": not_promotable_label(schema),
        "reason_codes": "|".join(schema["reason_codes"]),
    }


def build_report(inventory: pd.DataFrame, audit: pd.DataFrame) -> str:
    fail_count = int(audit["gate"].eq("FAIL").sum()) if not audit.empty else 0
    warn_count = int(audit["gate"].eq("WARN").sum()) if not audit.empty else 0
    market_refreshed = int(audit["classification"].eq("REFRESHED_MARKET_DATA").sum()) if not audit.empty else 0

    def row_for(name: str) -> dict[str, Any]:
        rows = audit[audit["input_name"].eq(name)]
        return rows.iloc[0].to_dict() if not rows.empty else {}

    v08_summary = row_for("FULL_SYSTEM_V0_8_SUMMARY")
    low_vol = row_for("LOW_VOL_DAILY_EQUITY")
    freshness_cleared = fail_count == 0 and warn_count == 0
    promotable = bool(freshness_cleared and audit["promotable"].fillna(False).astype(bool).all()) if not audit.empty else False

    lines = [
        "# Full System v0.8 Input Chain Refresh Report",
        "",
        "## Executive verdict",
        (
            "The v0.8 input chain was inventoried and report-local benchmark market data was refreshed where possible. "
            "Historical replay and research-derived inputs were not overwritten; they are labeled static and must be rebuilt by their source research scripts if their assumptions change."
        ),
        "",
        "## Summary",
        f"- Inputs inspected: `{len(audit)}`",
        f"- Market-data inputs refreshed/current: `{market_refreshed}`",
        f"- WARN inputs: `{warn_count}`",
        f"- FAIL inputs: `{fail_count}`",
        f"- Freshness warning cleared inside this audit: `{freshness_cleared}`",
        f"- Promotion status: `{'PROMOTABLE' if promotable else NOT_PROMOTABLE_DUE_TO_STALE_DATA}`",
        "",
        "## v0.8 status",
        "- `V0_8_CORE_PLUS_LOWVOL_5` remains a research baseline only when freshness is clear; stale/unknown inputs block promotion language.",
        "- `V0_8_SIMPLE_CORE` remains the cleaner candidate structurally, but stale/unknown input freshness blocks promotion readiness.",
        f"- v0.8 summary input before rerun: `{v08_summary.get('reason', 'UNKNOWN')}`.",
        f"- Low-Vol input status: `{low_vol.get('classification', 'UNKNOWN')}`; PIT sector status remains a data-guard blocker outside freshness.",
        f"- Freshness promotion reason codes include `{PROMOTION_BLOCKED_STALE_DATA}` and `{REPORT_ONLY_NOT_PROMOTABLE}` when any input is stale, missing, report-only, or point-in-time unsafe.",
        "",
        "## Remaining blockers",
        "- Corporate-action verification incomplete.",
        "- Dividend handling not proven.",
        "- Survivorship/current-universe bias not cleared.",
        "- Point-in-time universe evidence incomplete.",
        "- Low-Vol PIT sector status remains FAIL until separately certified.",
        "",
        "## Safety",
        "Research/data-refresh only. No live trading, order placement, broker/execution-router calls, production JSON mutation, paper_trades.json mutation, master_regime.json mutation, Pool A/Pool B execution edits, or approved_universe.json edits were performed.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    inventory_rows = [inspect_input(item, after_refresh=False) for item in INPUTS]
    inventory = pd.DataFrame(inventory_rows)

    audit_rows: list[dict[str, Any]] = []
    for item in INPUTS:
        refresh_info: dict[str, Any] = {}
        if item.get("refresh_type") == "REFRESHED_MARKET_DATA" and item.get("yf_symbol"):
            refresh_info = refresh_benchmark(Path(item["path"]), str(item["yf_symbol"]))
        inspected = inspect_input(item, after_refresh=True)
        inspected.update(refresh_info)
        audit_rows.append(inspected)

    audit = pd.DataFrame(audit_rows)
    inventory.to_csv(INVENTORY_CSV, index=False)
    audit.to_csv(AUDIT_CSV, index=False)
    REPORT_MD.write_text(build_report(inventory, audit), encoding="utf-8")

    print(f"Wrote v0.8 input chain refresh outputs to {OUT_DIR}")


if __name__ == "__main__":
    main()
