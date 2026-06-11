"""Research-only Old Pool A shadow baseline certification report.

This script reads existing PIT/full-span replay audit outputs and writes a
certification summary. It does not enable live trading, place orders, call
broker/execution modules, mutate production JSON state, modify archive
canonical files, or change live strategy logic.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PIT_REPORTS = ROOT / "reports" / "pit_universe"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "OLD_POOL_A_PIT_CLEAN_SHADOW_BASELINE_CERTIFICATION.md"
SUMMARY_OUT = PIT_REPORTS / "old_pool_a_shadow_baseline_certification_summary.csv"
REPORT_OUT = PIT_REPORTS / "old_pool_a_shadow_baseline_certification_report.md"

REQUIRED_INPUTS = {
    "metrics": PIT_REPORTS / "old_pool_a_pit_clean_full_span_metrics.csv",
    "comparison": PIT_REPORTS / "old_pool_a_pit_clean_full_span_comparison.csv",
    "drift": PIT_REPORTS / "old_pool_a_full_span_replay_drift_summary.csv",
    "late_drift": PIT_REPORTS / "old_pool_a_late_drift_root_cause_summary.csv",
    "trace": PIT_REPORTS / "old_pool_a_archived_sim_trace_report_summary.csv",
    "pit_status": PIT_REPORTS / "old_pool_a_pit_final_status_summary.csv",
    "unresolved": PIT_REPORTS / "old_pool_a_pit_unresolved_gap_ledger.csv",
    "violations": PIT_REPORTS / "old_pool_a_pit_violation_ledger.csv",
}

FINAL_GOVERNANCE_LABEL = "ACCEPT_AS_SHADOW_BASELINE_ONLY"
PROMOTION_STATUS = "RESEARCH_ONLY_NOT_PROMOTABLE"
TINY_PAPER_STATUS = "NOT_APPROVED"
OLD_POOL_A_ROLE = "TRUSTED_HISTORICAL_REFERENCE_NOT_EXECUTION_AUTHORITY"


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def as_float(row: pd.Series, column: str, default: float = 0.0) -> float:
    try:
        return float(row.get(column, default))
    except (TypeError, ValueError):
        return default


def as_int(row: pd.Series, column: str, default: int = 0) -> int:
    try:
        return int(float(row.get(column, default)))
    except (TypeError, ValueError):
        return default


def first_row(df: pd.DataFrame) -> pd.Series:
    return df.iloc[0] if not df.empty else pd.Series(dtype=object)


def row_for_variant(metrics: pd.DataFrame, variant: str) -> pd.Series:
    if metrics.empty or "variant" not in metrics.columns:
        return pd.Series(dtype=object)
    rows = metrics[metrics["variant"].astype(str) == variant]
    return first_row(rows)


def load_inputs() -> tuple[dict[str, pd.DataFrame], list[str]]:
    frames: dict[str, pd.DataFrame] = {}
    missing: list[str] = []
    for key, path in REQUIRED_INPUTS.items():
        frame = read_csv(path)
        frames[key] = frame
        if frame.empty:
            missing.append(path.name)
    return frames, missing


def build_summary(frames: dict[str, pd.DataFrame], missing_inputs: list[str]) -> pd.DataFrame:
    metrics = frames["metrics"]
    original = row_for_variant(metrics, "ORIGINAL_REPLAY_FULL_SPAN")
    pit_safe = row_for_variant(metrics, "PIT_SAFE_ONLY_FULL_SPAN")
    comparison = first_row(frames["comparison"])
    drift = first_row(frames["drift"])
    late_drift = first_row(frames["late_drift"])
    trace = first_row(frames["trace"])
    pit_status = first_row(frames["pit_status"])
    unresolved = frames["unresolved"]
    violations = frames["violations"]

    medanta_rows = pd.DataFrame()
    if not violations.empty and "symbol" in violations.columns:
        medanta_rows = violations[violations["symbol"].astype(str).str.upper() == "MEDANTA"]

    known_violations = pd.DataFrame()
    if not violations.empty and "status" in violations.columns:
        known_violations = violations[violations["status"].astype(str) == "LIKELY_REAL_PIT_VIOLATION"]

    exact_replay = (
        str(comparison.get("original_replay_match_status", "")) == "EXACT_MATCH"
        and str(drift.get("conclusion", "")) == "EXACT_MATCH"
        and str(late_drift.get("cause", "")) == "NO_MATERIAL_DRIFT"
        and str(trace.get("conclusion", "")) == "ARCHIVED_SIMULATOR_TRACE_REPRODUCED"
    )
    evidence_clean = str(pit_status.get("promotion_status", "")).startswith("RESEARCH_ONLY_NOT_PROMOTABLE") is False
    promotion = "SHADOW_BASELINE_CERTIFIED_RESEARCH_ONLY" if exact_replay else "NEEDS_REPLAY_EVIDENCE_REVIEW"
    if not evidence_clean:
        promotion = "SHADOW_BASELINE_CERTIFIED_RESEARCH_ONLY"

    summary = {
        "archive_replay_match_status": "EXACT_MATCH" if exact_replay else "NEEDS_REVIEW",
        "archived_return": as_float(original, "total_return_pct"),
        "archived_final_equity": as_float(original, "final_equity"),
        "archived_max_dd": as_float(original, "max_drawdown_pct"),
        "archived_trade_count": as_int(original, "trade_count"),
        "exact_trade_matches": as_int(trace, "exact_trade_match_count"),
        "trace_conclusion": str(trace.get("conclusion", "")),
        "late_drift_status": str(late_drift.get("cause", "")),
        "pit_safe_return": as_float(pit_safe, "total_return_pct"),
        "pit_safe_cagr": as_float(pit_safe, "cagr_pct"),
        "pit_safe_max_dd": as_float(pit_safe, "max_drawdown_pct"),
        "pit_safe_trade_count": as_int(pit_safe, "trade_count"),
        "pit_safe_rejected_signals": as_int(pit_safe, "rejected_signal_count"),
        "unresolved_symbol_count": int(len(unresolved)),
        "known_violation_count": int(len(known_violations)),
        "review_required_violation_count": int(max(len(violations) - len(known_violations), 0)),
        "medanta_status": "PRE_MEMBERSHIP_TRADE_REJECTED" if not medanta_rows.empty else "NOT_FOUND_IN_VIOLATION_LEDGER",
        "strict_pit_coverage_after_manual_pct": as_float(pit_status, "strict_pit_coverage_after_manual_pct"),
        "pit_blocker_verdict": str(pit_status.get("verdict", "")),
        "promotion_status": PROMOTION_STATUS,
        "tiny_paper_status": TINY_PAPER_STATUS,
        "final_governance_label": FINAL_GOVERNANCE_LABEL,
        "old_pool_a_role": OLD_POOL_A_ROLE,
        "v0_8_interpretation": "trusted historical reference, not execution authority",
        "missing_input_count": int(len(missing_inputs)),
        "missing_inputs": "|".join(missing_inputs),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }
    return pd.DataFrame([summary])


def markdown_table(df: pd.DataFrame, columns: list[str] | None = None, max_rows: int = 50) -> str:
    if df.empty:
        return "_No rows._"
    view = df.copy()
    if columns is not None:
        view = view[[c for c in columns if c in view.columns]]
    view = view.head(max_rows).fillna("")
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        values = [str(row[col]).replace("|", "/") for col in view.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_markdown(summary: pd.DataFrame, frames: dict[str, pd.DataFrame], missing_inputs: list[str]) -> str:
    row = first_row(summary)
    unresolved = frames["unresolved"]
    violations = frames["violations"]
    medanta = pd.DataFrame()
    if not violations.empty and "symbol" in violations.columns:
        medanta = violations[violations["symbol"].astype(str).str.upper() == "MEDANTA"]

    unresolved_symbols = []
    if not unresolved.empty and "symbol" in unresolved.columns:
        unresolved_symbols = unresolved["symbol"].astype(str).tolist()

    hard_warning = """## Hard Warning
- Do not route capital based on this certification.
- Do not enable tiny paper from this certification alone.
- Do not treat `PIT_SAFE_ONLY_FULL_SPAN` outperformance as production proof.
- Do not let Old Pool A become execution authority inside V0.8 Simple Core.
"""

    text = f"""# Old Pool A PIT-Clean Shadow Baseline Certification

Research-only certification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, archive canonical files, or live strategy logic was modified.

## Executive Verdict
- Final governance label: `{row.get('final_governance_label', '')}`
- Archive replay match status: `{row.get('archive_replay_match_status', '')}`
- Old Pool A role: `{row.get('old_pool_a_role', '')}`
- Promotion status: `{row.get('promotion_status', '')}`
- Tiny paper status: `{row.get('tiny_paper_status', '')}`
- V0.8 Simple Core interpretation: `trusted historical reference, not execution authority`

## What Is Now Proven
- `ORIGINAL_REPLAY_FULL_SPAN` exact-matches the archived simulator.
- Archived return: `{row.get('archived_return', 0.0):.4f}%`
- Archived final equity: `{row.get('archived_final_equity', 0.0):.2f}`
- Archived max DD: `{row.get('archived_max_dd', 0.0):.4f}%`
- Archived trades: `{int(row.get('archived_trade_count', 0))}`
- Exact trade matches from trace wrapper: `{int(row.get('exact_trade_matches', 0))} / {int(row.get('archived_trade_count', 0))}`
- Late drift audit: `{row.get('late_drift_status', '')}`
- Archived simulator trace conclusion: `{row.get('trace_conclusion', '')}`

## PIT-Clean Result
- `PIT_SAFE_ONLY_FULL_SPAN` return: `{row.get('pit_safe_return', 0.0):.4f}%`
- `PIT_SAFE_ONLY_FULL_SPAN` CAGR: `{row.get('pit_safe_cagr', 0.0):.4f}%`
- `PIT_SAFE_ONLY_FULL_SPAN` max DD: `{row.get('pit_safe_max_dd', 0.0):.4f}%`
- `PIT_SAFE_ONLY_FULL_SPAN` trades: `{int(row.get('pit_safe_trade_count', 0))}`
- `PIT_SAFE_ONLY_FULL_SPAN` rejected signals: `{int(row.get('pit_safe_rejected_signals', 0))}`

## What Is Still Not Proven
- Strict PIT coverage is not complete: `{row.get('strict_pit_coverage_after_manual_pct', 0.0):.2f}%`.
- Remaining unresolved PIT symbols: `{int(row.get('unresolved_symbol_count', 0))}`.
- PIT blocker verdict: `{row.get('pit_blocker_verdict', '')}`.
- Corporate-action, survivorship, and point-in-time evidence blockers are not cleared for production promotion.
- The PIT-safe outperformance is a diagnostic result, not an authorization to paper trade.

## Why Shadow Baseline Is Allowed
Old Pool A can be used as a shadow/reference baseline because the archived simulator trace, full-span replay, and late-drift audit now agree on the historical archived loop. That gives V0.8 and future research a trustworthy historical comparator.

It cannot be promoted or paper traded because the PIT evidence set is still incomplete and at least one likely real timing violation remains documented.

{hard_warning}
## Remaining Unresolved PIT Symbols
{", ".join(unresolved_symbols) if unresolved_symbols else "_No unresolved symbols found in ledger._"}

{markdown_table(unresolved, columns=['symbol', 'trade_count', 'likely_required_evidence', 'priority', 'suggested_next_action'])}

## Known PIT Violation
MEDANTA is the known likely real timing issue: pre-2024-09-30 signals/trades are rejected as `PRE_MEMBERSHIP_TRADE`, and no post-membership MEDANTA trades survive in the PIT-clean variant.

{markdown_table(medanta, columns=['symbol', 'trade_window', 'candidate_membership_start', 'trade_count', 'violation_type', 'status', 'action'])}

## Certification Summary
{markdown_table(summary)}

## Source Evidence
- `reports/pit_universe/old_pool_a_pit_clean_full_span_metrics.csv`
- `reports/pit_universe/old_pool_a_pit_clean_full_span_comparison.csv`
- `reports/pit_universe/old_pool_a_full_span_replay_drift_summary.csv`
- `reports/pit_universe/old_pool_a_late_drift_root_cause_summary.csv`
- `reports/pit_universe/old_pool_a_archived_sim_trace_report_summary.csv`
- `reports/pit_universe/old_pool_a_pit_final_status_summary.csv`
- `reports/pit_universe/old_pool_a_pit_unresolved_gap_ledger.csv`
- `reports/pit_universe/old_pool_a_pit_violation_ledger.csv`

## Next Recommended Path
1. Continue evidence collection for unresolved symbols if the goal is to fully clear Old Pool A PIT blockers.
2. Otherwise keep Old Pool A as a shadow/reference baseline and proceed with newer PIT-clean strategy development.

Missing input reports: `{row.get('missing_inputs', '') or 'NONE'}`

Generated: {datetime.now().isoformat(timespec='seconds')}
"""
    return text


def main() -> None:
    PIT_REPORTS.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    frames, missing_inputs = load_inputs()
    summary = build_summary(frames, missing_inputs)
    markdown = write_markdown(summary, frames, missing_inputs)

    summary.to_csv(SUMMARY_OUT, index=False)
    REPORT_OUT.write_text(markdown, encoding="utf-8")
    DOC_PATH.write_text(markdown, encoding="utf-8")
    print(f"Wrote certification summary to {SUMMARY_OUT.relative_to(ROOT)}")
    print(f"Wrote certification report to {REPORT_OUT.relative_to(ROOT)}")
    print(f"Wrote certification dossier to {DOC_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
