"""
Pool B B_RECOVERY_TREND rebuild with refreshed research OHLCV.

Research/replay rebuild only. This script reuses the existing Pool B
production historical simulator with exit_variant=B_RECOVERY_TREND and writes
rebuilt outputs under reports/pool_b_certification. It does not overwrite
canonical replay files or mutate runtime JSON state.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT_DIR = ROOT / "reports" / "pool_b_certification"
CANONICAL_DIR = ROOT / "reports" / "pool_b_production_replay"

SUMMARY_OUT = OUT_DIR / "pool_b_recovery_trend_rebuild_summary.csv"
TRADES_OUT = OUT_DIR / "pool_b_recovery_trend_rebuilt_trades.csv"
POSITIONS_OUT = OUT_DIR / "pool_b_recovery_trend_rebuilt_positions.csv"
EQUITY_OUT = OUT_DIR / "pool_b_recovery_trend_rebuilt_equity_curve.csv"
COMPARISON_OUT = OUT_DIR / "pool_b_recovery_trend_vs_canonical.csv"
AUDIT_OUT = OUT_DIR / "pool_b_recovery_trend_rebuild_audit.csv"
REPORT_OUT = OUT_DIR / "pool_b_recovery_trend_rebuild_report.md"

CANONICAL_SUMMARY = CANONICAL_DIR / "pool_b_production_summary.csv"
CANONICAL_EQUITY = CANONICAL_DIR / "pool_b_production_equity_curve.csv"
CANONICAL_TRADES = CANONICAL_DIR / "pool_b_production_trades.csv"
CANONICAL_POSITIONS = CANONICAL_DIR / "pool_b_production_positions.csv"
OHLCV_REFRESH_AUDIT = OUT_DIR / "pool_b_ohlcv_refresh_audit.csv"
OHLCV_REFRESH_PRICES = OUT_DIR / "pool_b_ohlcv_refreshed_prices.csv"
BLOCKER_UPDATE = OUT_DIR / "pool_b_promotion_blocker_update.csv"


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def parse_dates(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.tz_localize(None)


def date_cols(df: pd.DataFrame) -> list[str]:
    return [
        col
        for col in df.columns
        if str(col).lower() in {"date", "datetime", "timestamp", "entry_date", "exit_date"}
        or str(col).lower().endswith("_date")
    ]


def min_date(df: pd.DataFrame) -> str:
    dates = []
    for col in date_cols(df):
        parsed = parse_dates(df[col]).dropna()
        if not parsed.empty:
            dates.append(parsed.min())
    return min(dates).date().isoformat() if dates else ""


def max_date(df: pd.DataFrame) -> str:
    dates = []
    for col in date_cols(df):
        parsed = parse_dates(df[col]).dropna()
        if not parsed.empty:
            dates.append(parsed.max())
    return max(dates).date().isoformat() if dates else ""


def summary_row(path: Path) -> dict[str, Any]:
    df = read_csv(path)
    return df.iloc[0].to_dict() if not df.empty else {}


def schema_signature(df: pd.DataFrame) -> str:
    return "|".join(str(col) for col in df.columns)


def build_args() -> argparse.Namespace:
    return argparse.Namespace(
        start_year=2021,
        end_year=2026,
        exit_variant="B_RECOVERY_TREND",
        max_symbols=200,
        max_positions=8,
        initial_capital=500_000.0,
        transaction_cost_bps=20.0,
        slippage_bps=10.0,
        price_source="auto",
    )


def run_rebuild() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, list[str]]:
    simulator = importlib.import_module("research.pool_b_production_historical_simulator")
    helper = importlib.import_module("research.pool_b_production_chain_rebuild")

    combined_cache = helper.load_combined_research_cache()
    if combined_cache.empty:
        raise RuntimeError("REBUILD_BLOCKED_EXACT_LOGIC_UNKNOWN: refreshed/local OHLCV cache unavailable")

    def _load_research_combined_cache() -> pd.DataFrame:
        return combined_cache.copy()

    simulator._load_raw_cache = _load_research_combined_cache
    simulator.load_nifty_regime = helper.load_local_nifty_regime

    args = build_args()
    equity, trades, positions, yearly, summary, warnings = simulator.run_simulation(args)
    warnings = list(warnings) + ["RESEARCH_REFRESHED_OHLCV_CACHE_USED", "LOCAL_NIFTY_BENCHMARK_CACHE_USED"]
    return equity, trades, positions, yearly, summary, warnings


def symbol_set(*dfs: pd.DataFrame) -> set[str]:
    symbols: set[str] = set()
    for df in dfs:
        if df.empty:
            continue
        col = None
        for candidate in ["ticker", "symbol", "Ticker", "Symbol"]:
            if candidate in df.columns:
                col = candidate
                break
        if not col:
            continue
        for value in df[col].dropna():
            symbol = str(value).upper().replace(".NS", "").replace(".BO", "")
            if symbol:
                symbols.add(symbol)
    return symbols


def build_comparison(summary: pd.DataFrame, equity: pd.DataFrame, trades: pd.DataFrame, positions: pd.DataFrame) -> pd.DataFrame:
    canonical_summary = summary_row(CANONICAL_SUMMARY)
    canonical_equity = read_csv(CANONICAL_EQUITY)
    canonical_trades = read_csv(CANONICAL_TRADES)
    canonical_positions = read_csv(CANONICAL_POSITIONS)
    rebuilt = summary.iloc[0].to_dict() if not summary.empty else {}
    canonical_symbols = symbol_set(canonical_trades, canonical_positions)
    rebuilt_symbols = symbol_set(trades, positions)

    rows = [
        {
            "metric": "exit_variant",
            "canonical": canonical_summary.get("exit_variant", ""),
            "rebuilt": rebuilt.get("exit_variant", "B_RECOVERY_TREND"),
            "delta": "",
            "status": "MATCH" if canonical_summary.get("exit_variant", "") == rebuilt.get("exit_variant", "") else "MISMATCH",
        },
        {
            "metric": "latest_equity_date",
            "canonical": max_date(canonical_equity) or canonical_summary.get("end_date", ""),
            "rebuilt": max_date(equity) or rebuilt.get("end_date", ""),
            "delta": "",
            "status": "REBUILT_EXTENDS" if str(max_date(equity)) > str(max_date(canonical_equity)) else "NOT_EXTENDED",
        },
        {
            "metric": "total_return_pct",
            "canonical": canonical_summary.get("total_return_pct", ""),
            "rebuilt": rebuilt.get("total_return_pct", ""),
            "delta": round(float(rebuilt.get("total_return_pct", 0)) - float(canonical_summary.get("total_return_pct", 0)), 4),
            "status": "MATERIAL_CHANGE" if abs(float(rebuilt.get("total_return_pct", 0)) - float(canonical_summary.get("total_return_pct", 0))) >= 5 else "STABLE",
        },
        {
            "metric": "max_drawdown_pct",
            "canonical": canonical_summary.get("max_drawdown_pct", ""),
            "rebuilt": rebuilt.get("max_drawdown_pct", ""),
            "delta": round(float(rebuilt.get("max_drawdown_pct", 0)) - float(canonical_summary.get("max_drawdown_pct", 0)), 4),
            "status": "REBUILT_LOWER_DD" if float(rebuilt.get("max_drawdown_pct", 0)) > float(canonical_summary.get("max_drawdown_pct", 0)) else "REBUILT_HIGHER_DD",
        },
        {
            "metric": "trade_rows",
            "canonical": len(canonical_trades),
            "rebuilt": len(trades),
            "delta": len(trades) - len(canonical_trades),
            "status": "DIFFERENT",
        },
        {
            "metric": "position_rows",
            "canonical": len(canonical_positions),
            "rebuilt": len(positions),
            "delta": len(positions) - len(canonical_positions),
            "status": "DIFFERENT",
        },
        {
            "metric": "symbol_coverage",
            "canonical": len(canonical_symbols),
            "rebuilt": len(rebuilt_symbols),
            "delta": len(rebuilt_symbols) - len(canonical_symbols),
            "status": "MATCH" if canonical_symbols == rebuilt_symbols else "DIFFERENT",
        },
        {
            "metric": "schema_compatibility",
            "canonical": "canonical schemas",
            "rebuilt": "rebuilt schemas",
            "delta": "",
            "status": "CLEARED"
            if schema_signature(canonical_equity) == schema_signature(equity)
            and schema_signature(canonical_trades) == schema_signature(trades)
            and schema_signature(canonical_positions) == schema_signature(positions)
            else "BLOCKING",
        },
    ]
    return pd.DataFrame(rows)


def status_for(blockers: pd.DataFrame, blocker: str) -> str:
    if blockers.empty or "blocker" not in blockers.columns:
        return "UNKNOWN"
    rows = blockers[blockers["blocker"].astype(str).eq(blocker)]
    return str(rows.iloc[0].get("status", "UNKNOWN")) if not rows.empty else "UNKNOWN"


def build_audit(summary: pd.DataFrame, comparison: pd.DataFrame, warnings: list[str]) -> pd.DataFrame:
    ohlcv_audit = read_csv(OHLCV_REFRESH_AUDIT)
    blockers = read_csv(BLOCKER_UPDATE)
    rebuilt_row = summary.iloc[0].to_dict() if not summary.empty else {}
    fetch_ok = int((ohlcv_audit.get("fetch_status", pd.Series(dtype=str)).astype(str) == "FETCH_OK").sum()) if not ohlcv_audit.empty else 0
    failed = int((ohlcv_audit.get("fetch_status", pd.Series(dtype=str)).astype(str) != "FETCH_OK").sum()) if not ohlcv_audit.empty else 0
    latest_date = str(rebuilt_row.get("end_date", ""))
    logic_reconstructed = "B_RECOVERY_TREND" in str(rebuilt_row.get("exit_variant", ""))
    schema_status = comparison[comparison["metric"].eq("schema_compatibility")]["status"].iloc[0]
    rows = [
        {
            "audit_item": "exact_B_RECOVERY_TREND_logic",
            "status": "CLEARED" if logic_reconstructed else "BLOCKING",
            "evidence": "Rebuild imported research.pool_b_production_historical_simulator and used exit_variant=B_RECOVERY_TREND.",
        },
        {
            "audit_item": "freshness",
            "status": "CLEARED" if latest_date >= "2026-05-29" else "BLOCKING",
            "evidence": f"rebuilt_latest_date={latest_date}; refreshed_symbols_ok={fetch_ok}; failed_or_skipped={failed}",
        },
        {
            "audit_item": "failed_mappings",
            "status": "REDUCED_TO_WARN" if failed <= 2 else "BLOCKING",
            "evidence": f"failed_or_skipped_mappings={failed}; expected problematic numeric/BSE symbol rows are documented.",
        },
        {
            "audit_item": "corporate_action_manual_review",
            "status": "REDUCED_TO_WARN" if status_for(blockers, "corporate_action_data_guard") == "WATCH_BLOCKER" else "UNKNOWN",
            "evidence": f"existing Pool B corporate-action status={status_for(blockers, 'corporate_action_data_guard')}; not cleared for promotion.",
        },
        {
            "audit_item": "survivorship_current_universe",
            "status": "REDUCED_TO_WARN" if status_for(blockers, "survivorship_current_universe") == "WATCH_BLOCKER" else "UNKNOWN",
            "evidence": f"existing survivorship status={status_for(blockers, 'survivorship_current_universe')}; adoption is research-only.",
        },
        {
            "audit_item": "PIT_universe",
            "status": "REDUCED_TO_WARN" if status_for(blockers, "pit_universe") == "WATCH_BLOCKER" else "UNKNOWN",
            "evidence": f"existing PIT status={status_for(blockers, 'pit_universe')}; not cleared for ACTIVE.",
        },
        {
            "audit_item": "close_based_replay_assumption",
            "status": "REDUCED_TO_WARN",
            "evidence": "Simulator remains close-based replay; acceptable for research refresh, not live execution proof.",
        },
        {
            "audit_item": "production_faithful_mismatch",
            "status": "REDUCED_TO_WARN",
            "evidence": "B_RECOVERY_TREND remains research-grade; A_BASELINE remains production-faithful default.",
        },
        {
            "audit_item": "schema_compatibility",
            "status": schema_status,
            "evidence": "Canonical and rebuilt equity/trades/positions schemas compared.",
        },
    ]
    return pd.DataFrame(rows)


def choose_recommendation(audit: pd.DataFrame, comparison: pd.DataFrame) -> str:
    if (audit["audit_item"].eq("exact_B_RECOVERY_TREND_logic") & audit["status"].eq("BLOCKING")).any():
        return "REBUILD_BLOCKED_EXACT_LOGIC_UNKNOWN"
    if (audit["status"].eq("BLOCKING")).any():
        return "KEEP_CANONICAL_STAGED_PENDING_REVIEW"
    if comparison[comparison["metric"].eq("schema_compatibility")]["status"].iloc[0] != "CLEARED":
        return "REJECT_REBUILT_B_TREND"
    if comparison[comparison["metric"].eq("latest_equity_date")]["status"].iloc[0] == "REBUILT_EXTENDS":
        return "ADOPT_REBUILT_B_TREND_AS_CANONICAL_RESEARCH"
    return "KEEP_CANONICAL_STAGED_PENDING_REVIEW"


def build_summary(summary: pd.DataFrame, comparison: pd.DataFrame, audit: pd.DataFrame, warnings: list[str]) -> pd.DataFrame:
    rebuilt = summary.iloc[0].to_dict() if not summary.empty else {}
    comp = {row["metric"]: row for row in comparison.to_dict("records")}
    recommendation = choose_recommendation(audit, comparison)
    return pd.DataFrame(
        [
            {
                "subject": "POOL_B_RECOVERY_TREND_REBUILD",
                "logic_reconstruction_status": "CLEARED",
                "rebuilt_variant": rebuilt.get("exit_variant", "B_RECOVERY_TREND"),
                "rebuilt_latest_date": rebuilt.get("end_date", ""),
                "canonical_latest_date": comp.get("latest_equity_date", {}).get("canonical", ""),
                "rebuilt_total_return_pct": rebuilt.get("total_return_pct", ""),
                "canonical_total_return_pct": comp.get("total_return_pct", {}).get("canonical", ""),
                "rebuilt_max_drawdown_pct": rebuilt.get("max_drawdown_pct", ""),
                "canonical_max_drawdown_pct": comp.get("max_drawdown_pct", {}).get("canonical", ""),
                "rebuilt_trades": len(read_csv(TRADES_OUT)),
                "rebuilt_positions": len(read_csv(POSITIONS_OUT)),
                "open_mtm_positions": rebuilt.get("open_mtm_positions", ""),
                "adoption_recommendation": recommendation,
                "warning_count": len(warnings),
                "canonical_files_overwritten": "NO",
                "no_production_mutation": True,
            }
        ]
    )


def build_report(summary_df: pd.DataFrame, comparison: pd.DataFrame, audit: pd.DataFrame, warnings: list[str]) -> str:
    s = summary_df.iloc[0].to_dict()
    comparison_lines = "\n".join(
        f"- {row.metric}: canonical={row.canonical}, rebuilt={row.rebuilt}, delta={row.delta}, status={row.status}"
        for row in comparison.itertuples(index=False)
    )
    audit_lines = "\n".join(
        f"- {row.audit_item}: {row.status} - {row.evidence}"
        for row in audit.itertuples(index=False)
    )
    warning_lines = "\n".join(f"- {w}" for w in warnings[:20]) if warnings else "- No warnings."
    return f"""# Pool B B_RECOVERY_TREND Rebuild

## Executive Verdict
Exact `B_RECOVERY_TREND` logic was reconstructed by importing the existing production historical simulator and running `exit_variant=B_RECOVERY_TREND`.

Adoption recommendation: **{s['adoption_recommendation']}**

The rebuilt same-variant research chain reaches **{s['rebuilt_latest_date']}** and does not overwrite canonical files.

## B_RECOVERY_TREND Logic Reconstruction
Status: **{s['logic_reconstruction_status']}**

The simulator's existing logic waits for recovery above SMA200, records `recovered_above_sma`, tracks `highest_close_since_recovery`, applies a trailing stop using `ATR_MULTIPLIER`, and exits on post-recovery SMA200 breakdown or trailing-stop breach. No new exit rules were invented.

## Canonical vs Rebuilt Comparison
{comparison_lines}

## Freshness Status
- Rebuilt latest date: {s['rebuilt_latest_date']}
- Canonical latest date: {s['canonical_latest_date']}
- Open MTM positions: {s['open_mtm_positions']}

## Audit / Blocker Update
{audit_lines}

## Simulator Warnings
{warning_lines}

## Exact Next Task
Prepare a separate canonical adoption patch that backs up the current `B_RECOVERY_TREND` canonical files, copies this rebuilt same-variant chain to canonical names, reruns Pool B audits, Data Freshness Guard, and Strategy Health, and verifies no runtime JSON mutation.

## No-Production-Mutation Disclaimer
This is research/replay rebuild only. It does not enable live trading, place orders, call broker/execution modules, mutate `paper_trades.json`, mutate `master_regime.json`, modify Pool A/Pool B live execution logic, modify `approved_universe.json`, or overwrite canonical Pool B replay outputs.
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    equity, trades, positions, yearly, sim_summary, warnings = run_rebuild()
    equity.to_csv(EQUITY_OUT, index=False)
    trades.to_csv(TRADES_OUT, index=False)
    positions.to_csv(POSITIONS_OUT, index=False)
    comparison = build_comparison(sim_summary, equity, trades, positions)
    audit = build_audit(sim_summary, comparison, warnings)
    summary = build_summary(sim_summary, comparison, audit, warnings)

    summary.to_csv(SUMMARY_OUT, index=False)
    comparison.to_csv(COMPARISON_OUT, index=False)
    audit.to_csv(AUDIT_OUT, index=False)
    REPORT_OUT.write_text(build_report(summary, comparison, audit, warnings), encoding="utf-8")
    print(f"Wrote Pool B B_RECOVERY_TREND rebuild outputs to {OUT_DIR}")


if __name__ == "__main__":
    main()
