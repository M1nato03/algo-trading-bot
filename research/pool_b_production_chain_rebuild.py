"""
Pool B production-faithful trade/position chain rebuild.

Research/replay rebuild only. This script imports the existing Pool B
production historical simulator, runs the production-faithful A_BASELINE exit
mode, and writes rebuilt artifacts under reports/pool_b_certification without
overwriting canonical production replay files or mutating runtime JSON state.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT_DIR = ROOT / "reports" / "pool_b_certification"
PRODUCTION_REPLAY_DIR = ROOT / "reports" / "pool_b_production_replay"
RAW_CACHE = ROOT / "archive" / "raw_nifty500_cache.csv"
RESEARCH_REFRESHED_CACHE = OUT_DIR / "pool_b_ohlcv_refreshed_prices.csv"
NIFTY_BENCHMARK_CACHE = ROOT / "reports" / "full_system_replay" / "nifty_benchmark_cache.csv"

SUMMARY_OUT = OUT_DIR / "pool_b_production_chain_rebuild_summary.csv"
TRADES_OUT = OUT_DIR / "pool_b_production_chain_rebuilt_trades.csv"
POSITIONS_OUT = OUT_DIR / "pool_b_production_chain_rebuilt_positions.csv"
EQUITY_OUT = OUT_DIR / "pool_b_production_chain_rebuilt_equity_curve.csv"
AUDIT_OUT = OUT_DIR / "pool_b_production_chain_rebuild_audit.csv"
REPORT_OUT = OUT_DIR / "pool_b_production_chain_rebuild_report.md"

CANONICAL_EQUITY = PRODUCTION_REPLAY_DIR / "pool_b_production_equity_curve.csv"
CANONICAL_TRADES = PRODUCTION_REPLAY_DIR / "pool_b_production_trades.csv"
CANONICAL_POSITIONS = PRODUCTION_REPLAY_DIR / "pool_b_production_positions.csv"
CANONICAL_SUMMARY = PRODUCTION_REPLAY_DIR / "pool_b_production_summary.csv"


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def parse_date_series(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.tz_localize(None)


def max_date_from_df(df: pd.DataFrame) -> str:
    if df.empty:
        return ""
    date_cols = [
        col
        for col in df.columns
        if str(col).lower() in {"date", "datetime", "timestamp", "entry_date", "exit_date"}
        or str(col).lower().endswith("_date")
    ]
    dates: list[pd.Timestamp] = []
    for col in date_cols:
        parsed = parse_date_series(df[col]).dropna()
        if not parsed.empty:
            dates.append(parsed.max())
    if not dates:
        return ""
    return max(dates).date().isoformat()


def min_date_from_df(df: pd.DataFrame) -> str:
    if df.empty:
        return ""
    date_cols = [
        col
        for col in df.columns
        if str(col).lower() in {"date", "datetime", "timestamp", "entry_date", "exit_date"}
        or str(col).lower().endswith("_date")
    ]
    dates: list[pd.Timestamp] = []
    for col in date_cols:
        parsed = parse_date_series(df[col]).dropna()
        if not parsed.empty:
            dates.append(parsed.min())
    if not dates:
        return ""
    return min(dates).date().isoformat()


def latest_cache_date(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        df = pd.read_csv(path, usecols=["Date"])
    except Exception:
        return ""
    parsed = parse_date_series(df["Date"]).dropna()
    if parsed.empty:
        return ""
    return parsed.max().date().isoformat()


def latest_local_cache_date() -> str:
    return latest_cache_date(RAW_CACHE)


def latest_research_refresh_date() -> str:
    return latest_cache_date(RESEARCH_REFRESHED_CACHE)


def load_combined_research_cache() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for path in [RAW_CACHE, RESEARCH_REFRESHED_CACHE]:
        if not path.exists() or path.stat().st_size == 0:
            continue
        try:
            frame = pd.read_csv(path, usecols=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"])
        except Exception:
            continue
        frame["Date"] = parse_date_series(frame["Date"])
        frame["Ticker"] = frame["Ticker"].astype(str).str.upper().str.replace(".NS", "", regex=False)
        frames.append(frame)
    if not frames:
        return pd.DataFrame(columns=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"])
    combined = pd.concat(frames, ignore_index=True)
    combined = combined.dropna(subset=["Date", "Ticker"])
    combined = combined.sort_values(["Ticker", "Date"]).drop_duplicates(["Ticker", "Date"], keep="last")
    return combined[["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]]


def load_local_nifty_regime(start_year: int, end_year: int) -> tuple[pd.DataFrame, str]:
    if not NIFTY_BENCHMARK_CACHE.exists():
        return pd.DataFrame(), "missing local nifty_benchmark_cache.csv"
    try:
        df = pd.read_csv(NIFTY_BENCHMARK_CACHE)
    except Exception:
        return pd.DataFrame(), "failed local nifty_benchmark_cache.csv"
    if not {"Date", "Close"}.issubset(df.columns):
        return pd.DataFrame(), "invalid local nifty_benchmark_cache.csv"
    out = pd.DataFrame(
        {
            "Date": parse_date_series(df["Date"]),
            "Open": pd.to_numeric(df["Close"], errors="coerce"),
            "High": pd.to_numeric(df["Close"], errors="coerce"),
            "Low": pd.to_numeric(df["Close"], errors="coerce"),
            "Close": pd.to_numeric(df["Close"], errors="coerce"),
            "Volume": 0.0,
        }
    ).dropna(subset=["Date", "Close"])
    warmup_start = pd.Timestamp(start_year - 2, 1, 1)
    end_date = pd.Timestamp(end_year, 12, 31)
    out = out[(out["Date"] >= warmup_start) & (out["Date"] <= end_date)].copy()
    out = out.sort_values("Date").drop_duplicates("Date", keep="last").set_index("Date")
    out["SMA200"] = out["Close"].rolling(200).mean()
    out["is_bear"] = out["Close"] < out["SMA200"]
    out["nifty_gap_pct"] = (out["Close"] - out["SMA200"]) / out["SMA200"] * 100.0
    return out, "local full_system_replay nifty_benchmark_cache.csv"


def age_days(date_text: str) -> int | None:
    parsed = pd.to_datetime(date_text, errors="coerce")
    if pd.isna(parsed):
        return None
    return int((pd.Timestamp.today().normalize() - parsed.normalize()).days)


def equity_metrics(equity: pd.DataFrame) -> dict[str, Any]:
    if equity.empty or "total_equity" not in equity.columns:
        return {
            "total_return_pct": None,
            "max_drawdown_pct": None,
            "final_equity": None,
            "start_date": "",
            "end_date": "",
        }
    eq = pd.to_numeric(equity["total_equity"], errors="coerce").dropna()
    if eq.empty:
        return {
            "total_return_pct": None,
            "max_drawdown_pct": None,
            "final_equity": None,
            "start_date": min_date_from_df(equity),
            "end_date": max_date_from_df(equity),
        }
    running_max = eq.cummax()
    dd = eq / running_max - 1.0
    total_return = (eq.iloc[-1] / eq.iloc[0] - 1.0) * 100.0 if eq.iloc[0] else None
    return {
        "total_return_pct": round(float(total_return), 4) if total_return is not None else None,
        "max_drawdown_pct": round(float(dd.min() * 100.0), 4),
        "final_equity": round(float(eq.iloc[-1]), 2),
        "start_date": min_date_from_df(equity),
        "end_date": max_date_from_df(equity),
    }


def load_previous_context() -> dict[str, Any]:
    previous_equity = read_csv(CANONICAL_EQUITY)
    previous_trades = read_csv(CANONICAL_TRADES)
    previous_positions = read_csv(CANONICAL_POSITIONS)
    previous_summary = read_csv(CANONICAL_SUMMARY)
    previous_row = previous_summary.iloc[0].to_dict() if not previous_summary.empty else {}
    return {
        "previous_latest_equity_date": max_date_from_df(previous_equity),
        "previous_latest_trade_date": max_date_from_df(previous_trades),
        "previous_latest_position_date": max_date_from_df(previous_positions),
        "previous_exit_variant": previous_row.get("exit_variant", "UNKNOWN"),
        "previous_total_return_pct": previous_row.get("total_return_pct", ""),
        "previous_max_drawdown_pct": previous_row.get("max_drawdown_pct", ""),
        "previous_trade_rows": len(previous_trades),
        "previous_position_rows": len(previous_positions),
    }


def build_sim_args() -> argparse.Namespace:
    return argparse.Namespace(
        start_year=2021,
        end_year=2026,
        exit_variant="A_BASELINE",
        max_symbols=200,
        max_positions=8,
        initial_capital=500_000.0,
        transaction_cost_bps=20.0,
        slippage_bps=10.0,
        price_source="auto",
    )


def run_rebuild() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, list[str]]:
    simulator = importlib.import_module("research.pool_b_production_historical_simulator")
    args = build_sim_args()
    yfinance_cache = OUT_DIR / ".yfinance_cache"
    yfinance_cache.mkdir(parents=True, exist_ok=True)
    try:
        import yfinance as yf

        yf.set_tz_cache_location(str(yfinance_cache))
        yf.cache.set_cache_location(str(yfinance_cache))
    except Exception:
        pass
    simulator.load_nifty_regime = load_local_nifty_regime
    used_research_refresh = False
    if RESEARCH_REFRESHED_CACHE.exists() and RESEARCH_REFRESHED_CACHE.stat().st_size > 0:
        combined = load_combined_research_cache()
        if not combined.empty:
            def _load_research_combined_cache() -> pd.DataFrame:
                return combined.copy()

            simulator._load_raw_cache = _load_research_combined_cache
            used_research_refresh = True
    equity, trades, positions, yearly, summary, warnings = simulator.run_simulation(args)
    if used_research_refresh:
        warnings = list(warnings) + ["RESEARCH_REFRESHED_OHLCV_CACHE_USED"]
    return equity, trades, positions, yearly, summary, warnings


def build_audit(
    previous: dict[str, Any],
    equity: pd.DataFrame,
    trades: pd.DataFrame,
    positions: pd.DataFrame,
    warnings: list[str],
) -> pd.DataFrame:
    rebuilt_latest = max_date_from_df(equity)
    local_latest = latest_local_cache_date()
    research_latest = latest_research_refresh_date()
    previous_latest = str(previous.get("previous_latest_equity_date", ""))
    rebuilt_age = age_days(rebuilt_latest)

    if previous_latest and rebuilt_latest and pd.Timestamp(rebuilt_latest) > pd.Timestamp(previous_latest):
        extension_status = "EXTENDED_PAST_PREVIOUS_CANONICAL"
        extension_reason = "Rebuilt chain extends past previous canonical Pool B equity curve."
    elif rebuilt_latest == previous_latest:
        extension_status = "MATCHED_PREVIOUS_CANONICAL"
        extension_reason = "Rebuilt chain matched the previous canonical latest date."
    elif research_latest and rebuilt_latest == research_latest:
        extension_status = "RESEARCH_REFRESH_LIMITED_NOT_EXTENDED"
        extension_reason = "Research refreshed OHLCV cache was used but did not extend the rebuilt chain past previous canonical curve."
    elif local_latest and rebuilt_latest == local_latest:
        extension_status = "LOCAL_CACHE_LIMITED_NOT_EXTENDED"
        extension_reason = "Local stock OHLCV cache ends before previous canonical curve; no newer local market data was available."
    else:
        extension_status = "NOT_EXTENDED"
        extension_reason = "Rebuilt chain did not extend past previous canonical curve; see data-source warnings."

    if rebuilt_age is None:
        freshness_status = "UNKNOWN_NO_REBUILT_DATE"
    elif rebuilt_age <= 14:
        freshness_status = "FRESH_FOR_WEEKLY_RESEARCH"
    else:
        freshness_status = "WARN_STALE_AFTER_REBUILD"

    rows = [
        {
            "audit_item": "canonical_preservation",
            "status": "PASS",
            "evidence": "Canonical reports/pool_b_production_replay files were read-only inputs; rebuilt files were written under reports/pool_b_certification.",
        },
        {
            "audit_item": "production_faithful_variant",
            "status": "PASS",
            "evidence": "Rebuilt with A_BASELINE production-faithful default; B_RECOVERY_TREND remains research-only.",
        },
        {
            "audit_item": "latest_date_extension",
            "status": extension_status,
            "evidence": extension_reason,
        },
        {
            "audit_item": "rebuilt_freshness",
            "status": freshness_status,
            "evidence": f"rebuilt_latest_date={rebuilt_latest}; local_cache_latest_date={local_latest}; research_refresh_latest_date={research_latest}; age_days={rebuilt_age}",
        },
        {
            "audit_item": "trade_position_chain",
            "status": "PASS" if not trades.empty and not positions.empty else "WARN_EMPTY",
            "evidence": f"rebuilt_trade_rows={len(trades)}; rebuilt_position_rows={len(positions)}",
        },
        {
            "audit_item": "simulator_warnings",
            "status": "WARNINGS_PRESENT" if warnings else "PASS",
            "evidence": " | ".join(warnings[:8]) if warnings else "No simulator warnings.",
        },
        {
            "audit_item": "freshness_guard_expected_result",
            "status": "WILL_NOT_CLEAR_CANONICAL_WARNING" if extension_status != "EXTENDED_PAST_PREVIOUS_CANONICAL" else "MAY_CLEAR_AFTER_CANONICAL_PROMOTION",
            "evidence": "Data Freshness Guard reads canonical Pool B production replay files; this task preserves those files and writes rebuilt chain separately first.",
        },
    ]
    return pd.DataFrame(rows)


def build_summary(
    previous: dict[str, Any],
    equity: pd.DataFrame,
    trades: pd.DataFrame,
    positions: pd.DataFrame,
    summary: pd.DataFrame,
    audit: pd.DataFrame,
    warnings: list[str],
) -> pd.DataFrame:
    metrics = equity_metrics(equity)
    summary_row = summary.iloc[0].to_dict() if not summary.empty else {}
    closed_positions = 0
    open_positions = 0
    if not positions.empty and "status" in positions.columns:
        status = positions["status"].astype(str)
        closed_positions = int(status.str.contains("CLOSED", case=False, na=False).sum())
        open_positions = int(status.str.contains("OPEN", case=False, na=False).sum())
    rebuilt_latest = metrics["end_date"]
    prev_latest = str(previous.get("previous_latest_equity_date", ""))
    latest_market = latest_local_cache_date()
    research_latest = latest_research_refresh_date()
    extension_status = str(audit.loc[audit["audit_item"].eq("latest_date_extension"), "status"].iloc[0])
    freshness_status = str(audit.loc[audit["audit_item"].eq("rebuilt_freshness"), "status"].iloc[0])
    return pd.DataFrame(
        [
            {
                "subject": "POOL_B_PRODUCTION_CHAIN_REBUILD",
                "rebuild_variant": "A_BASELINE",
                "previous_canonical_variant": previous.get("previous_exit_variant", "UNKNOWN"),
                "previous_latest_equity_date": prev_latest,
                "previous_latest_trade_date": previous.get("previous_latest_trade_date", ""),
                "previous_latest_position_date": previous.get("previous_latest_position_date", ""),
                "rebuilt_latest_equity_date": rebuilt_latest,
                "latest_local_market_cache_date": latest_market,
                "latest_research_refresh_date": research_latest,
                "extension_status": extension_status,
                "freshness_status": freshness_status,
                "equity_curve_start": metrics["start_date"],
                "equity_curve_end": metrics["end_date"],
                "rebuilt_total_return_pct": summary_row.get("total_return_pct", metrics["total_return_pct"]),
                "rebuilt_cagr_pct": summary_row.get("cagr_pct", ""),
                "rebuilt_max_drawdown_pct": summary_row.get("max_drawdown_pct", metrics["max_drawdown_pct"]),
                "rebuilt_final_equity": summary_row.get("final_equity", metrics["final_equity"]),
                "rebuilt_trade_rows": len(trades),
                "rebuilt_position_rows": len(positions),
                "closed_positions": closed_positions,
                "open_mtm_positions": open_positions,
                "buy_tranches": summary_row.get("buy_tranches", ""),
                "sell_events": summary_row.get("sell_events", ""),
                "win_rate_pct": summary_row.get("win_rate_pct", ""),
                "profit_factor": summary_row.get("profit_factor", ""),
                "warning_count": len(warnings),
                "canonical_files_overwritten": "NO",
                "pool_b_should_remain_watch": "YES",
                "b_recovery_trend_still_research_only": "YES",
                "pool_b_excluded_from_v0_8_simple_core": "YES",
                "no_production_mutation": True,
            }
        ]
    )


def build_report(summary: pd.DataFrame, audit: pd.DataFrame, warnings: list[str]) -> str:
    s = summary.iloc[0].to_dict()
    audit_lines = "\n".join(f"- {row.audit_item}: {row.status} - {row.evidence}" for row in audit.itertuples(index=False))
    warning_lines = "\n".join(f"- {warning}" for warning in warnings[:20]) if warnings else "- No simulator warnings."
    freshness_cleared = "NO" if "WARN" in str(s["freshness_status"]) or "NOT_EXTENDED" in str(s["extension_status"]) or "LOCAL_CACHE" in str(s["extension_status"]) else "PENDING_CANONICAL_PROMOTION"
    return f"""# Pool B Production Chain Rebuild

## Executive Verdict
The Pool B production-faithful chain was rebuilt as **A_BASELINE** and written to separate research outputs under `reports/pool_b_certification/`. Canonical Pool B production replay files were preserved.

Freshness warning cleared: **{freshness_cleared}**.

## Previous vs Rebuilt Dates
- Previous canonical variant: {s['previous_canonical_variant']}
- Previous canonical equity latest date: {s['previous_latest_equity_date']}
- Rebuilt variant: {s['rebuild_variant']}
- Rebuilt equity latest date: {s['rebuilt_latest_equity_date']}
- Latest local market cache date: {s['latest_local_market_cache_date']}
- Latest research refresh date: {s['latest_research_refresh_date']}
- Extension status: **{s['extension_status']}**

## Rebuilt Metrics
- Total return: {s['rebuilt_total_return_pct']}%
- CAGR: {s['rebuilt_cagr_pct']}%
- Max drawdown: {s['rebuilt_max_drawdown_pct']}%
- Final equity: {s['rebuilt_final_equity']}
- Trade rows: {s['rebuilt_trade_rows']}
- Position rows: {s['rebuilt_position_rows']}
- Closed positions: {s['closed_positions']}
- Open MTM positions: {s['open_mtm_positions']}
- Win rate: {s['win_rate_pct']}%
- Profit factor: {s['profit_factor']}

## Audit Checks
{audit_lines}

## Simulator Warnings
{warning_lines}

## Pool B Health Impact
Pool B remains **WATCH**. `B_RECOVERY_TREND` remains the best raw-return research candidate, but this rebuild used `A_BASELINE` because it is the production-faithful default. Pool B remains excluded from V0.8 Simple Core.

## Remaining Blockers
- Canonical Pool B production trades/positions remain stale until the rebuilt chain is reviewed and explicitly promoted into canonical research outputs.
- PIT universe remains current-universe-derived.
- Survivorship/current-universe bias is not cleared.
- Corporate-action manual review remains open.
- Close-based replay assumptions remain.
- Swing-low guard remains shadow/review-only.

## Exact Next Task
Refresh the underlying Pool B OHLCV cache or enable a controlled research-only yfinance rebuild through the latest market date, then review whether the rebuilt A_BASELINE chain should replace the canonical Pool B production replay reports.

## No-Production-Mutation Disclaimer
This script is research/replay rebuild only. It does not enable live trading, place orders, call broker or execution modules, run `paper_trader.py`, mutate `paper_trades.json`, mutate `master_regime.json`, modify Pool A/Pool B live execution logic, or modify `approved_universe.json`.
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    previous = load_previous_context()
    equity, trades, positions, yearly, sim_summary, warnings = run_rebuild()
    audit = build_audit(previous, equity, trades, positions, warnings)
    summary = build_summary(previous, equity, trades, positions, sim_summary, audit, warnings)
    report = build_report(summary, audit, warnings)

    equity.to_csv(EQUITY_OUT, index=False)
    trades.to_csv(TRADES_OUT, index=False)
    positions.to_csv(POSITIONS_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    audit.to_csv(AUDIT_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    print(f"Wrote Pool B production chain rebuild outputs to {OUT_DIR}")


if __name__ == "__main__":
    main()
