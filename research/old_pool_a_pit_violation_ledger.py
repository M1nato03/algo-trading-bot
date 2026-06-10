"""Build Old Pool A PIT accepted-evidence, violation, and unresolved-gap ledgers.

Research/data-integrity only. This script does not place orders, call broker or
execution modules, mutate runtime/production JSON state, or modify live
strategy logic.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research import build_pit_universe as pit


OUT_DIR = pit.OUT_DIR
MANUAL_DIR = pit.MANUAL_EVIDENCE_DIR

LOADER_SUMMARY = OUT_DIR / "old_pool_a_pit_loader_summary.csv"
MANUAL_VALIDATION = OUT_DIR / "manual_pit_evidence_validation.csv"
MANUAL_IMPACT = OUT_DIR / "manual_pit_evidence_coverage_impact.csv"
MISSING_MEMBERSHIP = OUT_DIR / "old_pool_a_pit_missing_membership.csv"
COVERAGE_AUDIT = OUT_DIR / "old_pool_a_pit_coverage_audit.csv"
GAP_AUDIT = OUT_DIR / "old_pool_a_pit_gap_symbol_audit.csv"
SAFE_PLAN = OUT_DIR / "old_pool_a_pit_safe_copy_forward_plan.csv"
SAFE_BLOCKED = OUT_DIR / "old_pool_a_pit_safe_copy_forward_blocked.csv"
OVERLAP_AUDIT = OUT_DIR / "old_pool_a_pit_trade_date_overlap_audit.csv"
MANUAL_TEMPLATE = MANUAL_DIR / "manual_pit_membership_evidence_template.csv"
MANUAL_PROPOSED = MANUAL_DIR / "manual_pit_membership_evidence_proposed.csv"

ACCEPTED_LEDGER_OUT = OUT_DIR / "old_pool_a_pit_accepted_evidence_ledger.csv"
BLOCKED_LEDGER_OUT = OUT_DIR / "old_pool_a_pit_blocked_evidence_ledger.csv"
VIOLATION_LEDGER_OUT = OUT_DIR / "old_pool_a_pit_violation_ledger.csv"
UNRESOLVED_LEDGER_OUT = OUT_DIR / "old_pool_a_pit_unresolved_gap_ledger.csv"
FINAL_STATUS_OUT = OUT_DIR / "old_pool_a_pit_final_status_summary.csv"
REPORT_OUT = OUT_DIR / "old_pool_a_pit_violation_ledger_report.md"


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    return pd.read_csv(path)


def safe_str(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def markdown_table(df: pd.DataFrame, max_rows: int = 40) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("")
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        vals = [str(row[c]).replace("|", "/") for c in view.columns]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def build_accepted_evidence_ledger() -> pd.DataFrame:
    validation = read_csv(MANUAL_VALIDATION).fillna("")
    plan = read_csv(SAFE_PLAN).fillna("")
    proposed = read_csv(MANUAL_PROPOSED).fillna("")

    accepted = validation[validation["accepted_for_membership"] == True].copy()  # noqa: E712
    if accepted.empty:
        return pd.DataFrame()

    accepted = accepted.merge(
        plan[
            [
                "symbol",
                "index_name_normalized",
                "membership_start",
                "copy_forward_bucket",
                "trade_count",
                "first_trade_date",
                "last_trade_date",
            ]
        ],
        left_on=["symbol", "index_name_normalized", "membership_start"],
        right_on=["symbol", "index_name_normalized", "membership_start"],
        how="left",
    )
    accepted["accepted_evidence_scope"] = accepted["copy_forward_bucket"].replace(
        {
            "TRADE_MATERIAL_SAFE_COPY_FORWARD": "SAFE_TRADE_MATERIAL",
            "ACCEPTABLE_CANDIDATE_OOS_ONLY": "SAFE_OOS_ONLY",
            "": "ACCEPTED_BUT_NOT_IN_SAFE_PLAN",
        }
    )
    cols = [
        "symbol",
        "index_name_normalized",
        "membership_start",
        "membership_end",
        "evidence_type",
        "source_name",
        "source_url_or_file",
        "source_date",
        "source_confidence",
        "accepted_evidence_scope",
        "trade_count",
        "first_trade_date",
        "last_trade_date",
        "notes",
    ]
    return accepted[cols].sort_values(["symbol", "membership_start", "index_name_normalized"]).reset_index(drop=True)


def build_blocked_evidence_ledger() -> pd.DataFrame:
    blocked = read_csv(SAFE_BLOCKED).fillna("")
    overlap = read_csv(OVERLAP_AUDIT).fillna("")
    missing = read_csv(MISSING_MEMBERSHIP).fillna("")

    blocked_rows = []
    for _, row in blocked.iterrows():
        blocked_rows.append(
            {
                "ledger_source": "SAFE_COPY_FORWARD_BLOCKED",
                "symbol": row["symbol"],
                "index_name_normalized": row["index_name_normalized"],
                "membership_start": row["membership_start"],
                "membership_end": row["membership_end"],
                "source_url_or_file": row["source_url_or_file"],
                "trade_count": row["trade_count"],
                "violation_status": row["violation_status"],
                "blocked_reason": row["blocked_reason"],
                "notes": row["notes"],
            }
        )

    unresolved_symbols = set(blocked["symbol"]) if not blocked.empty else set()
    all_missing = set(missing["symbol"]) if not missing.empty else set()
    no_source_symbols = sorted(all_missing - unresolved_symbols)
    for symbol in no_source_symbols:
        miss_row = missing[missing["symbol"] == symbol].iloc[0]
        blocked_rows.append(
            {
                "ledger_source": "UNRESOLVED_SOURCE_OR_GAP",
                "symbol": symbol,
                "index_name_normalized": "",
                "membership_start": "",
                "membership_end": "",
                "source_url_or_file": "NEEDS_EXACT_SOURCE",
                "trade_count": int(miss_row.get("trade_count", 0) or 0),
                "violation_status": "",
                "blocked_reason": "UNRESOLVED_SOURCE_OR_MISSING_MEMBERSHIP_EVIDENCE",
                "notes": "",
            }
        )

    return pd.DataFrame(blocked_rows).sort_values(["symbol", "ledger_source", "membership_start"]).reset_index(drop=True)


def build_violation_ledger() -> pd.DataFrame:
    overlap = read_csv(OVERLAP_AUDIT).fillna("")
    if overlap.empty:
        return pd.DataFrame()

    flagged = overlap[
        overlap["violation_status"].isin(
            ["POSSIBLE_PRE_MEMBERSHIP_VIOLATION", "POSSIBLE_POST_MEMBERSHIP_VIOLATION"]
        )
    ].copy()

    rows = []
    for _, row in flagged.iterrows():
        violation_type = (
            "PRE_MEMBERSHIP_TRADE"
            if row["violation_status"] == "POSSIBLE_PRE_MEMBERSHIP_VIOLATION"
            else "POST_MEMBERSHIP_TRADE"
        )
        symbol = row["symbol"]
        if symbol == "MEDANTA":
            status = "LIKELY_REAL_PIT_VIOLATION"
            action = "QUARANTINE_OR_RERUN_PIT_CLEAN_VARIANT_WITHOUT_INVALID_MEDANTA_TRADES"
        else:
            status = "REVIEW_REQUIRED"
            action = "MANUAL_TIMING_REVIEW_BEFORE_PROMOTION_OR_COPY_FORWARD"
        rows.append(
            {
                "symbol": symbol,
                "index_name_normalized": row["index_name_normalized"],
                "trade_window": f"{safe_str(row['first_trade_date'])} to {safe_str(row['last_trade_date'])}",
                "candidate_membership_start": row["membership_start"],
                "candidate_membership_end": row["membership_end"],
                "trade_count": int(row.get("trade_count", 0) or 0),
                "violation_type": violation_type,
                "status": status,
                "action": action,
                "first_violation_date": row["first_violation_date"],
                "notes": (
                    "Candidate membership starts after actual Old Pool A trade window."
                    if symbol == "MEDANTA"
                    else "Candidate row overlaps Old Pool A trades outside proposed PIT membership window."
                ),
            }
        )
    return pd.DataFrame(rows).sort_values(["status", "symbol", "candidate_membership_start"]).reset_index(drop=True)


def build_unresolved_gap_ledger() -> pd.DataFrame:
    missing = read_csv(MISSING_MEMBERSHIP).fillna("")
    template = read_csv(MANUAL_TEMPLATE).fillna("")
    gap_audit = read_csv(GAP_AUDIT).fillna("")
    if missing.empty:
        return pd.DataFrame()

    template["symbol"] = template["symbol"].map(pit.normalize_symbol)
    grouped_requirements = (
        template.groupby("symbol")["evidence_type"]
        .apply(lambda s: "|".join(sorted({x for x in s if safe_str(x)})))
        .to_dict()
    )
    gap_required = {}
    if not gap_audit.empty:
        gap_audit["symbol"] = gap_audit["symbol"].map(pit.normalize_symbol)
        gap_required = (
            gap_audit.groupby("symbol")["required_evidence_type"]
            .apply(lambda s: "|".join(sorted({x for x in s if safe_str(x)})))
            .to_dict()
        )

    rows = []
    for _, row in missing.iterrows():
        symbol = pit.normalize_symbol(row["symbol"])
        trade_count = int(row.get("trade_count", 0) or 0)
        if trade_count >= 10:
            priority = "HIGH"
        elif trade_count >= 1:
            priority = "MEDIUM"
        else:
            priority = "LOW"

        required = gap_required.get(symbol) or grouped_requirements.get(symbol, "INDEX_MEMBERSHIP_INTERVAL")
        first_date = safe_str(row["first_old_pool_a_evidence_date"])

        if symbol == "MEDANTA":
            next_action = "DESIGN_PIT_CLEAN_RERUN_EXCLUDING_INVALID_MEDANTA_TRADE_OR_FIND_EARLIER_OFFICIAL_MEMBERSHIP_PROOF"
        elif required == "IPO_OR_NEW_LISTING_MEMBERSHIP":
            next_action = "COLLECT_EXACT_OFFICIAL_INDEX_ENTRY_EVIDENCE_AND_VALIDATE_TIMING"
        elif required == "SYMBOL_LINEAGE_RESOLUTION":
            next_action = "RESOLVE_LINEAGE_THEN_RECHECK_MEMBERSHIP_INTERVAL_COVERAGE"
        elif required == "EXTERNAL_SOURCE_REQUIRED":
            next_action = "COLLECT_EXACT_OFFICIAL_OR_ARCHIVED_EXTERNAL_SOURCE_AND_VALIDATE_TIMING"
        elif priority == "HIGH":
            next_action = "COLLECT_EXACT_OFFICIAL_OR_OFFICIAL_DERIVED_EVIDENCE_NEXT"
        elif priority == "MEDIUM":
            next_action = "COLLECT_EXACT_SOURCE_AND_VALIDATE_TIMING"
        else:
            next_action = "DEFER_UNTIL_TRADE_MATERIAL_GAPS_ARE_CLOSED"

        rows.append(
            {
                "symbol": symbol,
                "trade_count": trade_count,
                "first_old_pool_a_evidence_date": first_date,
                "last_old_pool_a_evidence_date": safe_str(row["last_old_pool_a_evidence_date"]),
                "likely_required_evidence": required,
                "priority": priority,
                "suggested_next_action": next_action,
            }
        )

    priority_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    ledger = pd.DataFrame(rows)
    ledger["priority_order"] = ledger["priority"].map(priority_order)
    ledger = ledger.sort_values(["priority_order", "trade_count", "symbol"], ascending=[True, False, True]).drop(columns=["priority_order"])
    return ledger.reset_index(drop=True)


def build_final_status_summary(
    accepted_ledger: pd.DataFrame,
    blocked_ledger: pd.DataFrame,
    violation_ledger: pd.DataFrame,
    unresolved_ledger: pd.DataFrame,
) -> pd.DataFrame:
    loader = read_csv(LOADER_SUMMARY)
    impact = read_csv(MANUAL_IMPACT)
    coverage = read_csv(COVERAGE_AUDIT)

    loader_row = loader.iloc[0].to_dict() if not loader.empty else {}
    impact_row = impact.iloc[0].to_dict() if not impact.empty else {}

    current = float(loader_row.get("strict_pit_membership_coverage_pct_pre_manual", 0.0) or 0.0)
    after = float(loader_row.get("strict_pit_membership_coverage_pct", 0.0) or 0.0)
    delta = round(after - current, 2)
    gt90_theoretical = after > 90.0 or ((after < 90.0) and len(unresolved_ledger[unresolved_ledger["priority"] == "HIGH"]) >= 1)

    row = {
        "verdict": loader_row.get("verdict", "PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION"),
        "strict_pit_coverage_before_manual_pct": current,
        "strict_pit_coverage_after_manual_pct": after,
        "strict_pit_coverage_delta_pct": delta,
        "accepted_manual_membership_rows": int(loader_row.get("manual_accepted_membership_rows", len(accepted_ledger)) or 0),
        "accepted_safe_evidence_rows": int(len(accepted_ledger)),
        "blocked_evidence_rows": int(len(blocked_ledger)),
        "confirmed_or_likely_pit_violations": int(len(violation_ledger)),
        "remaining_unresolved_symbols": int(len(unresolved_ledger)),
        "missing_pdf_periods": loader_row.get("missing_pdf_periods", ""),
        "tiny_paper_approved": bool(loader_row.get("tiny_paper_approved", False)),
        "production_mutation": bool(loader_row.get("production_mutation", False)),
        "promotion_status": "RESEARCH_ONLY_NOT_PROMOTABLE_PIT_BLOCKER_REMAINS",
        "gt_90pct_currently_validated": after > 90.0,
        "gt_90pct_currently_reachable_without_new_external_evidence": False,
        "gt_90pct_theoretical_if_more_external_evidence_arrives": bool(gt90_theoretical),
        "exact_next_task": "COLLECT_HIGH_PRIORITY_UNRESOLVED_EVIDENCE_AND_DESIGN_PIT_CLEAN_RERUN_FOR_MEDANTA_TIMING_VIOLATION",
    }
    return pd.DataFrame([row])


def write_report(
    accepted_ledger: pd.DataFrame,
    blocked_ledger: pd.DataFrame,
    violation_ledger: pd.DataFrame,
    unresolved_ledger: pd.DataFrame,
    final_status: pd.DataFrame,
) -> None:
    final_row = final_status.iloc[0].to_dict() if not final_status.empty else {}
    high_priority = unresolved_ledger[unresolved_ledger["priority"] == "HIGH"].copy() if not unresolved_ledger.empty else pd.DataFrame()
    report = f"""# Old Pool A PIT Violation and Unresolved-Gap Ledger Report

Research/data-integrity only. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic was modified.

## Coverage
- Strict PIT coverage before manual evidence: `{final_row.get('strict_pit_coverage_before_manual_pct', 0.0)}%`
- Strict PIT coverage after manual evidence: `{final_row.get('strict_pit_coverage_after_manual_pct', 0.0)}%`
- Coverage delta: `{final_row.get('strict_pit_coverage_delta_pct', 0.0)}%`
- PIT blocker remains: `{final_row.get('verdict', '')}`
- >90% currently validated: `{final_row.get('gt_90pct_currently_validated', False)}`
- >90% currently reachable without new external evidence: `{final_row.get('gt_90pct_currently_reachable_without_new_external_evidence', False)}`

## Accepted Evidence Rows
{markdown_table(accepted_ledger, max_rows=20)}

## Blocked Evidence Rows
{markdown_table(blocked_ledger, max_rows=40)}

## Confirmed / Likely Violations
{markdown_table(violation_ledger, max_rows=20)}

## Unresolved Symbols By Priority
{markdown_table(unresolved_ledger, max_rows=40)}

## High Priority Gaps
{markdown_table(high_priority, max_rows=20)}

## Final Promotion Status
- Promotion status: `{final_row.get('promotion_status', '')}`
- Tiny paper approved: `{final_row.get('tiny_paper_approved', False)}`
- Production mutation: `{final_row.get('production_mutation', False)}`
- Exact next recommended task: `{final_row.get('exact_next_task', '')}`

Generated: {datetime.now().isoformat(timespec="seconds")}
"""
    REPORT_OUT.write_text(report, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    accepted_ledger = build_accepted_evidence_ledger()
    blocked_ledger = build_blocked_evidence_ledger()
    violation_ledger = build_violation_ledger()
    unresolved_ledger = build_unresolved_gap_ledger()
    final_status = build_final_status_summary(
        accepted_ledger,
        blocked_ledger,
        violation_ledger,
        unresolved_ledger,
    )

    accepted_ledger.to_csv(ACCEPTED_LEDGER_OUT, index=False)
    blocked_ledger.to_csv(BLOCKED_LEDGER_OUT, index=False)
    violation_ledger.to_csv(VIOLATION_LEDGER_OUT, index=False)
    unresolved_ledger.to_csv(UNRESOLVED_LEDGER_OUT, index=False)
    final_status.to_csv(FINAL_STATUS_OUT, index=False)
    write_report(
        accepted_ledger,
        blocked_ledger,
        violation_ledger,
        unresolved_ledger,
        final_status,
    )
    print(f"Wrote PIT violation ledger outputs to {pit.rel(OUT_DIR)}")


if __name__ == "__main__":
    main()
