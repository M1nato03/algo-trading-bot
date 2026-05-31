"""
Pool B canonical replay adoption review.

Research adoption review only. This script compares the current canonical
Pool B production replay files against the staged refreshed/rebuilt A_BASELINE
chain and writes an adoption decision package under reports/pool_b_certification.
It does not copy, replace, or mutate canonical replay files or runtime JSON.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "pool_b_certification"
CANONICAL_DIR = ROOT / "reports" / "pool_b_production_replay"

CANONICAL_SUMMARY = CANONICAL_DIR / "pool_b_production_summary.csv"
CANONICAL_EQUITY = CANONICAL_DIR / "pool_b_production_equity_curve.csv"
CANONICAL_TRADES = CANONICAL_DIR / "pool_b_production_trades.csv"
CANONICAL_POSITIONS = CANONICAL_DIR / "pool_b_production_positions.csv"

REBUILT_SUMMARY = OUT_DIR / "pool_b_production_chain_rebuild_summary.csv"
REBUILT_EQUITY = OUT_DIR / "pool_b_production_chain_rebuilt_equity_curve.csv"
REBUILT_TRADES = OUT_DIR / "pool_b_production_chain_rebuilt_trades.csv"
REBUILT_POSITIONS = OUT_DIR / "pool_b_production_chain_rebuilt_positions.csv"
OHLCV_SUMMARY = OUT_DIR / "pool_b_ohlcv_refresh_rebuild_summary.csv"
OHLCV_AUDIT = OUT_DIR / "pool_b_ohlcv_refresh_audit.csv"
BLOCKERS = OUT_DIR / "pool_b_promotion_blocker_update.csv"
FRESHNESS = ROOT / "reports" / "data_freshness" / "research_data_freshness_gate_summary.csv"
HEALTH = ROOT / "reports" / "strategy_health" / "strategy_health_snapshot.csv"

SUMMARY_OUT = OUT_DIR / "pool_b_canonical_adoption_summary.csv"
COMPARISON_OUT = OUT_DIR / "pool_b_canonical_vs_rebuilt_comparison.csv"
BLOCKERS_OUT = OUT_DIR / "pool_b_canonical_adoption_blockers.csv"
DECISION_OUT = OUT_DIR / "pool_b_canonical_adoption_decision.csv"
REPORT_OUT = OUT_DIR / "pool_b_canonical_adoption_report.md"


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def parse_dates(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.tz_localize(None)


def first_existing_col(df: pd.DataFrame, names: list[str]) -> str | None:
    lowered = {str(col).lower(): col for col in df.columns}
    for name in names:
        if name.lower() in lowered:
            return lowered[name.lower()]
    return None


def max_date(df: pd.DataFrame) -> str:
    if df.empty:
        return ""
    date_cols = [
        col
        for col in df.columns
        if str(col).lower() in {"date", "datetime", "timestamp", "entry_date", "exit_date"}
        or str(col).lower().endswith("_date")
    ]
    dates = []
    for col in date_cols:
        parsed = parse_dates(df[col]).dropna()
        if not parsed.empty:
            dates.append(parsed.max())
    return max(dates).date().isoformat() if dates else ""


def min_date(df: pd.DataFrame) -> str:
    if df.empty:
        return ""
    date_cols = [
        col
        for col in df.columns
        if str(col).lower() in {"date", "datetime", "timestamp", "entry_date", "exit_date"}
        or str(col).lower().endswith("_date")
    ]
    dates = []
    for col in date_cols:
        parsed = parse_dates(df[col]).dropna()
        if not parsed.empty:
            dates.append(parsed.min())
    return min(dates).date().isoformat() if dates else ""


def base_symbol(value: Any) -> str:
    symbol = str(value).strip().upper()
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            return symbol[: -len(suffix)]
    return symbol


def symbol_set(*dfs: pd.DataFrame) -> set[str]:
    out: set[str] = set()
    for df in dfs:
        if df.empty:
            continue
        col = first_existing_col(df, ["ticker", "symbol"])
        if not col:
            continue
        out.update(base_symbol(value) for value in df[col].dropna())
    return {s for s in out if s}


def schema_signature(df: pd.DataFrame) -> str:
    return "|".join(str(col) for col in df.columns)


def summary_row(path: Path) -> dict[str, Any]:
    df = read_csv(path)
    return df.iloc[0].to_dict() if not df.empty else {}


def build_comparison() -> pd.DataFrame:
    canonical_summary = summary_row(CANONICAL_SUMMARY)
    rebuilt_summary = summary_row(REBUILT_SUMMARY)
    canonical_equity = read_csv(CANONICAL_EQUITY)
    rebuilt_equity = read_csv(REBUILT_EQUITY)
    canonical_trades = read_csv(CANONICAL_TRADES)
    rebuilt_trades = read_csv(REBUILT_TRADES)
    canonical_positions = read_csv(CANONICAL_POSITIONS)
    rebuilt_positions = read_csv(REBUILT_POSITIONS)

    canonical_symbols = symbol_set(canonical_trades, canonical_positions)
    rebuilt_symbols = symbol_set(rebuilt_trades, rebuilt_positions)
    only_canonical = sorted(canonical_symbols - rebuilt_symbols)
    only_rebuilt = sorted(rebuilt_symbols - canonical_symbols)

    schema_match = (
        schema_signature(canonical_equity) == schema_signature(rebuilt_equity)
        and schema_signature(canonical_trades) == schema_signature(rebuilt_trades)
        and schema_signature(canonical_positions) == schema_signature(rebuilt_positions)
    )

    rows = [
        {
            "comparison_item": "exit_variant",
            "canonical_value": canonical_summary.get("exit_variant", "UNKNOWN"),
            "rebuilt_value": rebuilt_summary.get("rebuild_variant", "UNKNOWN"),
            "difference": "VARIANT_CHANGED",
            "status": "MATERIAL_DIFFERENCE",
        },
        {
            "comparison_item": "latest_equity_date",
            "canonical_value": max_date(canonical_equity) or canonical_summary.get("end_date", ""),
            "rebuilt_value": max_date(rebuilt_equity) or rebuilt_summary.get("rebuilt_latest_equity_date", ""),
            "difference": "",
            "status": "REBUILT_EXTENDS" if str(rebuilt_summary.get("rebuilt_latest_equity_date", "")) > str(canonical_summary.get("end_date", "")) else "NO_EXTENSION",
        },
        {
            "comparison_item": "date_coverage",
            "canonical_value": f"{min_date(canonical_equity)} to {max_date(canonical_equity)}",
            "rebuilt_value": f"{min_date(rebuilt_equity)} to {max_date(rebuilt_equity)}",
            "difference": "",
            "status": "REBUILT_EXTENDS",
        },
        {
            "comparison_item": "total_return_pct",
            "canonical_value": canonical_summary.get("total_return_pct", ""),
            "rebuilt_value": rebuilt_summary.get("rebuilt_total_return_pct", ""),
            "difference": round(float(rebuilt_summary.get("rebuilt_total_return_pct", 0)) - float(canonical_summary.get("total_return_pct", 0)), 4),
            "status": "MATERIAL_DIFFERENCE",
        },
        {
            "comparison_item": "max_drawdown_pct",
            "canonical_value": canonical_summary.get("max_drawdown_pct", ""),
            "rebuilt_value": rebuilt_summary.get("rebuilt_max_drawdown_pct", ""),
            "difference": round(float(rebuilt_summary.get("rebuilt_max_drawdown_pct", 0)) - float(canonical_summary.get("max_drawdown_pct", 0)), 4),
            "status": "REBUILT_LOWER_DD" if float(rebuilt_summary.get("rebuilt_max_drawdown_pct", 0)) > float(canonical_summary.get("max_drawdown_pct", 0)) else "REBUILT_HIGHER_DD",
        },
        {
            "comparison_item": "trade_rows",
            "canonical_value": len(canonical_trades),
            "rebuilt_value": len(rebuilt_trades),
            "difference": len(rebuilt_trades) - len(canonical_trades),
            "status": "DIFFERENT",
        },
        {
            "comparison_item": "position_rows",
            "canonical_value": len(canonical_positions),
            "rebuilt_value": len(rebuilt_positions),
            "difference": len(rebuilt_positions) - len(canonical_positions),
            "status": "DIFFERENT",
        },
        {
            "comparison_item": "symbol_coverage",
            "canonical_value": len(canonical_symbols),
            "rebuilt_value": len(rebuilt_symbols),
            "difference": len(rebuilt_symbols) - len(canonical_symbols),
            "status": "DIFFERENT" if only_canonical or only_rebuilt else "MATCH",
        },
        {
            "comparison_item": "symbols_only_in_canonical",
            "canonical_value": ",".join(only_canonical[:20]),
            "rebuilt_value": "",
            "difference": len(only_canonical),
            "status": "INFO",
        },
        {
            "comparison_item": "symbols_only_in_rebuilt",
            "canonical_value": "",
            "rebuilt_value": ",".join(only_rebuilt[:20]),
            "difference": len(only_rebuilt),
            "status": "INFO",
        },
        {
            "comparison_item": "output_schema_compatibility",
            "canonical_value": "canonical schemas",
            "rebuilt_value": "rebuilt schemas",
            "difference": "",
            "status": "CLEARED" if schema_match else "ADOPTION_BLOCKER",
        },
    ]
    return pd.DataFrame(rows)


def build_blockers(comparison: pd.DataFrame) -> pd.DataFrame:
    ohlcv_summary = summary_row(OHLCV_SUMMARY)
    ohlcv_audit = read_csv(OHLCV_AUDIT)
    blocker_update = read_csv(BLOCKERS)
    fetch_ok = int((ohlcv_audit.get("fetch_status", pd.Series(dtype=str)).astype(str) == "FETCH_OK").sum()) if not ohlcv_audit.empty else 0
    failed = int((ohlcv_audit.get("fetch_status", pd.Series(dtype=str)).astype(str) != "FETCH_OK").sum()) if not ohlcv_audit.empty else 0
    schema_status = comparison.loc[comparison["comparison_item"].eq("output_schema_compatibility"), "status"].iloc[0]
    variant_status = comparison.loc[comparison["comparison_item"].eq("exit_variant"), "status"].iloc[0]
    corp_status = "UNKNOWN"
    pit_status = "UNKNOWN"
    surv_status = "UNKNOWN"
    close_status = "UNKNOWN"
    if not blocker_update.empty and "blocker" in blocker_update.columns:
        def status_for(blocker: str) -> str:
            rows = blocker_update[blocker_update["blocker"].astype(str).eq(blocker)]
            return str(rows.iloc[0].get("status", "UNKNOWN")) if not rows.empty else "UNKNOWN"
        corp_status = status_for("corporate_action_data_guard")
        pit_status = status_for("pit_universe")
        surv_status = status_for("survivorship_current_universe")
        close_status = status_for("close_based_replay_assumption")

    rows = [
        {
            "blocker": "OHLCV_freshness",
            "status": "CLEARED" if str(ohlcv_summary.get("rebuilt_chain_extends_beyond_2026_05_15", "")).lower() == "true" else "ADOPTION_BLOCKER",
            "evidence": f"latest_refreshed_ohlcv_date={ohlcv_summary.get('latest_refreshed_ohlcv_date', '')}; rebuilt_latest={ohlcv_summary.get('rebuilt_latest_equity_date', '')}; fetched_ok={fetch_ok}",
            "adoption_impact": "Supports adopting staged chain as fresher research replay.",
        },
        {
            "blocker": "failed_symbol_mappings",
            "status": "REDUCED_TO_WARN" if failed <= 2 else "ADOPTION_BLOCKER",
            "evidence": f"failed_or_skipped_mappings={failed}; known skipped symbols include 532714.BO/532714.NS.",
            "adoption_impact": "Does not block research replay adoption if symbol is excluded/documented, but must remain in report.",
        },
        {
            "blocker": "corporate_action_manual_review",
            "status": "ADOPTION_BLOCKER" if corp_status in {"WATCH_BLOCKER", "BLOCKING", "UNKNOWN"} else "REDUCED_TO_WARN",
            "evidence": f"pool_b_promotion_blocker_update corporate_action_data_guard={corp_status}.",
            "adoption_impact": "Blocks unqualified adoption; permits staged/adoption-plan review only.",
        },
        {
            "blocker": "survivorship_current_universe_risk",
            "status": "ADOPTION_BLOCKER" if surv_status in {"WATCH_BLOCKER", "BLOCKING", "UNKNOWN"} else "REDUCED_TO_WARN",
            "evidence": f"pool_b_promotion_blocker_update survivorship_current_universe={surv_status}.",
            "adoption_impact": "Blocks any ACTIVE implication; canonical research replay can still be adopted with explicit warning only after approval.",
        },
        {
            "blocker": "PIT_universe_risk",
            "status": "ADOPTION_BLOCKER" if pit_status in {"WATCH_BLOCKER", "BLOCKING", "UNKNOWN"} else "REDUCED_TO_WARN",
            "evidence": f"pool_b_promotion_blocker_update pit_universe={pit_status}.",
            "adoption_impact": "PIT risk must remain visible if staged chain is adopted.",
        },
        {
            "blocker": "close_based_replay_assumption",
            "status": "REDUCED_TO_WARN" if close_status in {"WATCH_BLOCKER", "REDUCED_TO_WARN"} else "UNKNOWN",
            "evidence": f"pool_b_promotion_blocker_update close_based_replay_assumption={close_status}.",
            "adoption_impact": "Research replay adoption can proceed with warning; does not support live execution.",
        },
        {
            "blocker": "production_faithful_A_BASELINE_consistency",
            "status": "CLEARED" if variant_status == "MATERIAL_DIFFERENCE" else "UNKNOWN",
            "evidence": "Staged rebuilt chain is A_BASELINE, the production-faithful default; canonical is B_RECOVERY_TREND.",
            "adoption_impact": "Supports A_BASELINE as canonical production-faithful research replay but creates a material headline metric change.",
        },
        {
            "blocker": "output_schema_compatibility",
            "status": schema_status,
            "evidence": "Canonical and rebuilt CSV column schemas compared for equity/trades/positions.",
            "adoption_impact": "Must be CLEARED before any copy procedure.",
        },
        {
            "blocker": "downstream_freshness_guard_compatibility",
            "status": "CLEARED",
            "evidence": "Data Freshness Guard reads canonical pool_b_production_replay files; replacing canonical replay files would allow latest date to be evaluated.",
            "adoption_impact": "Adoption likely clears the stale date warning, subject to rerun.",
        },
    ]
    return pd.DataFrame(rows)


def choose_decision(blockers: pd.DataFrame, comparison: pd.DataFrame) -> pd.DataFrame:
    hard_blockers = blockers[blockers["status"].astype(str).eq("ADOPTION_BLOCKER")]
    schema_clear = blockers[blockers["blocker"].eq("output_schema_compatibility")]["status"].iloc[0] == "CLEARED"
    variant_changed = comparison[comparison["comparison_item"].eq("exit_variant")]["status"].iloc[0] == "MATERIAL_DIFFERENCE"

    if not schema_clear:
        decision = "REJECT_REBUILT_CHAIN"
        reason = "Output schema is not compatible with canonical replay files."
    elif not hard_blockers.empty:
        decision = "KEEP_STAGED_PENDING_REVIEW"
        reason = "Fresh A_BASELINE chain is useful but adoption is blocked pending explicit review of corporate-action/PIT/survivorship risks and material variant change."
    elif variant_changed:
        decision = "KEEP_STAGED_PENDING_REVIEW"
        reason = "A_BASELINE is production-faithful but materially changes canonical headline metrics; requires explicit adoption approval."
    else:
        decision = "ADOPT_REBUILT_AS_CANONICAL_RESEARCH_REPLAY"
        reason = "Freshness, schema, and blocker checks are acceptable for canonical research replay adoption."

    adoption_procedure = (
        "1. Back up reports/pool_b_production_replay/pool_b_production_*.csv and report.md. "
        "2. Copy staged rebuilt equity/trades/positions to canonical names. "
        "3. Generate canonical summary/yearly/report from the staged A_BASELINE chain. "
        "4. Rerun Pool B certification, variant/cap audit, PIT/data-guard audit, Data Freshness Guard, and Strategy Health. "
        "5. Verify no runtime JSON, approved_universe, broker, or live execution files changed."
    )
    return pd.DataFrame(
        [
            {
                "decision": decision,
                "reason": reason,
                "hard_adoption_blocker_count": int(len(hard_blockers)),
                "hard_adoption_blockers": "|".join(hard_blockers["blocker"].astype(str).tolist()),
                "adoption_procedure_if_approved": adoption_procedure,
                "canonical_files_modified": "NO",
                "no_production_mutation": True,
            }
        ]
    )


def build_summary(comparison: pd.DataFrame, blockers: pd.DataFrame, decision: pd.DataFrame) -> pd.DataFrame:
    comp = {row["comparison_item"]: row for row in comparison.to_dict("records")}
    dec = decision.iloc[0].to_dict()
    return pd.DataFrame(
        [
            {
                "subject": "POOL_B_CANONICAL_REPLAY_ADOPTION_REVIEW",
                "canonical_variant": comp.get("exit_variant", {}).get("canonical_value", ""),
                "rebuilt_variant": comp.get("exit_variant", {}).get("rebuilt_value", ""),
                "canonical_latest_equity_date": comp.get("latest_equity_date", {}).get("canonical_value", ""),
                "rebuilt_latest_equity_date": comp.get("latest_equity_date", {}).get("rebuilt_value", ""),
                "canonical_return_pct": comp.get("total_return_pct", {}).get("canonical_value", ""),
                "rebuilt_return_pct": comp.get("total_return_pct", {}).get("rebuilt_value", ""),
                "canonical_max_dd_pct": comp.get("max_drawdown_pct", {}).get("canonical_value", ""),
                "rebuilt_max_dd_pct": comp.get("max_drawdown_pct", {}).get("rebuilt_value", ""),
                "schema_status": comp.get("output_schema_compatibility", {}).get("status", ""),
                "adoption_blocker_count": int(blockers["status"].astype(str).eq("ADOPTION_BLOCKER").sum()),
                "decision": dec.get("decision", ""),
                "pool_b_health_after_review": "WATCH",
                "canonical_files_modified": "NO",
                "no_production_mutation": True,
            }
        ]
    )


def build_report(summary: pd.DataFrame, comparison: pd.DataFrame, blockers: pd.DataFrame, decision: pd.DataFrame) -> str:
    s = summary.iloc[0].to_dict()
    d = decision.iloc[0].to_dict()
    comp_lines = "\n".join(
        f"- {row.comparison_item}: canonical={row.canonical_value}, rebuilt={row.rebuilt_value}, status={row.status}"
        for row in comparison.itertuples(index=False)
    )
    blocker_lines = "\n".join(
        f"- {row.blocker}: {row.status} - {row.evidence}"
        for row in blockers.itertuples(index=False)
    )
    return f"""# Pool B Canonical Replay Adoption Review

## Executive Verdict
Decision: **{d['decision']}**

The staged refreshed Pool B chain is fresher and production-faithful (`A_BASELINE`), but it should remain staged until explicit adoption approval. The canonical chain is still `B_RECOVERY_TREND`, so adopting the staged chain would materially change Pool B headline metrics.

No canonical replay files were overwritten.

## Canonical vs Rebuilt Comparison
{comp_lines}

## Adoption Blockers
{blocker_lines}

## Recommended Decision
**{d['decision']}**

Reason: {d['reason']}

## Exact Blocker If Not Adopted
Hard blockers: {d['hard_adoption_blockers'] or 'NONE'}

Primary blocker: material canonical variant change from `B_RECOVERY_TREND` to production-faithful `A_BASELINE`, plus unresolved corporate-action/PIT/survivorship warnings that should stay visible before canonical replacement.

## Adoption Procedure If Approved
{d['adoption_procedure_if_approved']}

## No-Production-Mutation Disclaimer
This is a research adoption review only. It does not enable live trading, place orders, call broker or execution modules, mutate `paper_trades.json`, mutate `master_regime.json`, modify Pool A/Pool B live execution logic, modify `approved_universe.json`, or overwrite canonical Pool B replay outputs.
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    comparison = build_comparison()
    blockers = build_blockers(comparison)
    decision = choose_decision(blockers, comparison)
    summary = build_summary(comparison, blockers, decision)
    report = build_report(summary, comparison, blockers, decision)

    summary.to_csv(SUMMARY_OUT, index=False)
    comparison.to_csv(COMPARISON_OUT, index=False)
    blockers.to_csv(BLOCKERS_OUT, index=False)
    decision.to_csv(DECISION_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    print(f"Wrote Pool B canonical adoption review to {OUT_DIR}")


if __name__ == "__main__":
    main()
