"""Pool B current-universe research-only governance scope.

Governance/reporting only. This script scopes Pool B Recovery as current-
universe-derived WATCH research until PIT/survivorship evidence improves. It
does not call broker/execution modules, place orders, mutate production JSON
state, modify live Pool A/Pool B logic, or change approved_universe.json.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "pool_b_certification"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "POOL_B_CURRENT_UNIVERSE_GOVERNANCE_SCOPE.md"

STRESS_SUMMARY = OUT_DIR / "pool_b_survivorship_pit_stress_summary.csv"
STRESS_BLOCKERS = OUT_DIR / "pool_b_survivorship_pit_blocker_update.csv"
TOP_WINNER_STRESS = OUT_DIR / "pool_b_top_winner_removal_stress.csv"
RANDOM_STRESS = OUT_DIR / "pool_b_random_symbol_removal_stress.csv"
CORP_ACTION_SUMMARY = OUT_DIR / "pool_b_corporate_action_manual_review_summary.csv"
FAILED_MAPPING_REVIEW = OUT_DIR / "pool_b_failed_symbol_mapping_review.csv"
FRESHNESS_SUMMARY = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"
STRATEGY_HEALTH = REPORTS / "strategy_health" / "strategy_health_snapshot.csv"

SCOPE_SUMMARY_OUT = OUT_DIR / "pool_b_current_universe_scope_summary.csv"
PERMISSION_MATRIX_OUT = OUT_DIR / "pool_b_governance_permission_matrix.csv"
WARNING_LABELS_OUT = OUT_DIR / "pool_b_survivorship_warning_labels.csv"
PIT_PLAN_OUT = OUT_DIR / "pool_b_next_pit_reconstruction_plan.csv"
REPORT_OUT = OUT_DIR / "pool_b_current_universe_governance_report.md"


REASON_CODES = [
    "CURRENT_UNIVERSE_DERIVED",
    "SURVIVORSHIP_WATCH_BLOCKER",
    "TOP_WINNER_CONCENTRATION_RISK",
    "BSE_NS_CONCENTRATION_RISK",
    "PIT_EVIDENCE_PARTIAL",
    "CLOSE_BASED_REPLAY_ASSUMPTION",
    "B_RECOVERY_TREND_RESEARCH_GRADE",
    "A_BASELINE_PRODUCTION_FAITHFUL_DEFAULT",
]


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def first_row(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {}
    return df.iloc[0].to_dict()


def get_pool_b_freshness() -> dict[str, str]:
    df = read_csv(FRESHNESS_SUMMARY)
    if df.empty or "strategy_area" not in df.columns:
        return {"freshness_gate": "UNKNOWN", "freshness_status": "UNKNOWN", "promotion_status": "UNKNOWN"}
    row = first_row(df[df["strategy_area"].astype(str).eq("POOL_B_RECOVERY")])
    return {
        "freshness_gate": str(row.get("freshness_gate", "UNKNOWN")),
        "freshness_status": str(row.get("freshness_status", "UNKNOWN")),
        "promotion_status": str(row.get("promotion_status", "UNKNOWN")),
    }


def get_strategy_health() -> dict[str, str]:
    df = read_csv(STRATEGY_HEALTH)
    if df.empty or "engine_name" not in df.columns:
        return {"strategy_health": "UNKNOWN", "router_permission": "UNKNOWN"}
    row = first_row(df[df["engine_name"].astype(str).eq("POOL_B_RECOVERY")])
    return {
        "strategy_health": str(row.get("health_status", "UNKNOWN")),
        "router_permission": str(row.get("router_permission", "UNKNOWN")),
    }


def build_summary() -> pd.DataFrame:
    stress = first_row(read_csv(STRESS_SUMMARY))
    corp = first_row(read_csv(CORP_ACTION_SUMMARY))
    freshness = get_pool_b_freshness()
    health = get_strategy_health()
    failed = read_csv(FAILED_MAPPING_REVIEW)
    non_material_failed = int(
        failed.get("classification", pd.Series(dtype=str)).astype(str).eq("NON_MATERIAL_WARN").sum()
    ) if not failed.empty else 0

    return pd.DataFrame(
        [
            {
                "subject": "POOL_B_CURRENT_UNIVERSE_GOVERNANCE_SCOPE",
                "canonical_variant": str(stress.get("canonical_variant", "B_RECOVERY_TREND")),
                "latest_date": "2026-05-29",
                "return_pct": stress.get("base_return_pct", 127.44),
                "max_drawdown_pct": stress.get("base_max_drawdown_pct", -15.05),
                "freshness_gate": freshness["freshness_gate"],
                "freshness_status": freshness["freshness_status"],
                "corporate_action_materiality": str(
                    corp.get("corporate_action_blocker_status", stress.get("corporate_action_materiality_status", "CLEARED"))
                ),
                "failed_mappings_status": "NON_MATERIAL_WARN" if non_material_failed else "UNKNOWN",
                "universe_scope": "CURRENT_UNIVERSE_DERIVED",
                "pit_evidence": str(stress.get("pit_evidence_verdict", "PARTIAL_EVIDENCE_FOUND")),
                "survivorship_blocker": str(stress.get("survivorship_blocker_status", "WATCH_BLOCKER")),
                "top1_removed_return_pct": stress.get("top1_removed_return_pct", 69.37),
                "top10_removed_return_pct": stress.get("top10_removed_return_pct", 22.76),
                "random30_worst_return_pct": stress.get("random30_worst_return_pct", 25.72),
                "governance_status": "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS",
                "strategy_health_status": health["strategy_health"] if health["strategy_health"] != "UNKNOWN" else "WATCH",
                "router_permission": "shadow_or_tiny_paper_only",
                "tiny_paper_status": "BLOCKED_WITHOUT_EXPLICIT_APPROVAL_AND_ADDITIONAL_PIT_SURVIVORSHIP_EVIDENCE",
                "active_router_allocation": "BLOCKED",
                "v0_8_simple_core_inclusion": "NOT_ALLOWED",
                "reason_codes": "|".join(REASON_CODES),
                "pool_b_promoted_to_active": False,
                "no_production_mutation": True,
            }
        ]
    )


def build_permission_matrix() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "surface": "Research reports",
                "permission": "ALLOWED",
                "condition": "Reporting and diagnostics only.",
                "reason_codes": "CURRENT_UNIVERSE_DERIVED|B_RECOVERY_TREND_RESEARCH_GRADE",
            },
            {
                "surface": "Shadow comparison",
                "permission": "ALLOWED",
                "condition": "Separate shadow/research reports only; no paper_trades mutation.",
                "reason_codes": "SURVIVORSHIP_WATCH_BLOCKER|PIT_EVIDENCE_PARTIAL",
            },
            {
                "surface": "Tiny paper",
                "permission": "BLOCKED_WITHOUT_EXPLICIT_APPROVAL",
                "condition": "Requires explicit approval plus stronger PIT/survivorship evidence.",
                "reason_codes": "SURVIVORSHIP_WATCH_BLOCKER|CURRENT_UNIVERSE_DERIVED",
            },
            {
                "surface": "Real paper",
                "permission": "BLOCKED",
                "condition": "Current-universe-derived research replay is not paper execution evidence.",
                "reason_codes": "PIT_EVIDENCE_PARTIAL|CLOSE_BASED_REPLAY_ASSUMPTION",
            },
            {
                "surface": "ACTIVE router allocation",
                "permission": "BLOCKED",
                "condition": "Pool B remains WATCH and cannot receive normal allocation.",
                "reason_codes": "B_RECOVERY_TREND_RESEARCH_GRADE|A_BASELINE_PRODUCTION_FAITHFUL_DEFAULT",
            },
            {
                "surface": "V0.8 Simple Core inclusion",
                "permission": "NOT_ALLOWED",
                "condition": "V0.8 Simple Core promotion path excludes Pool B.",
                "reason_codes": "A_BASELINE_PRODUCTION_FAITHFUL_DEFAULT|SURVIVORSHIP_WATCH_BLOCKER",
            },
        ]
    )


def build_warning_labels() -> pd.DataFrame:
    top = read_csv(TOP_WINNER_STRESS)
    randoms = read_csv(RANDOM_STRESS)
    top1 = first_row(top[top["scenario"].astype(str).eq("REMOVE_TOP_1")]) if not top.empty else {}
    top10 = first_row(top[top["scenario"].astype(str).eq("REMOVE_TOP_10")]) if not top.empty else {}
    random30 = first_row(randoms[randoms["scenario"].astype(str).eq("RANDOM_REMOVE_30_PCT_SYMBOLS")]) if not randoms.empty else {}
    return pd.DataFrame(
        [
            {
                "label": "CURRENT_UNIVERSE_DERIVED",
                "severity": "WATCH_BLOCKER",
                "evidence": "Prior Pool B PIT audit found replay universe source is current approved_universe-derived.",
            },
            {
                "label": "SURVIVORSHIP_WATCH_BLOCKER",
                "severity": "WATCH_BLOCKER",
                "evidence": "All audited traded symbols remain current-universe survivors; delisted/symbol-changed representation is not proven.",
            },
            {
                "label": "TOP_WINNER_CONCENTRATION_RISK",
                "severity": "WARN",
                "evidence": f"Removing top 10 winners leaves approx return {top10.get('approx_remaining_return_pct', 'UNKNOWN')}%.",
            },
            {
                "label": "BSE_NS_CONCENTRATION_RISK",
                "severity": "WARN",
                "evidence": f"Removing BSE.NS leaves approx return {top1.get('approx_remaining_return_pct', 'UNKNOWN')}%.",
            },
            {
                "label": "PIT_EVIDENCE_PARTIAL",
                "severity": "WATCH_BLOCKER",
                "evidence": "Some archives/audits exist, but no file proves Pool B used PIT universe membership.",
            },
            {
                "label": "CLOSE_BASED_REPLAY_ASSUMPTION",
                "severity": "WATCH_BLOCKER",
                "evidence": "Canonical replay uses close-based assumptions and does not prove intraday/live fill behavior.",
            },
            {
                "label": "B_RECOVERY_TREND_RESEARCH_GRADE",
                "severity": "WATCH_BLOCKER",
                "evidence": "B_RECOVERY_TREND is canonical research replay, not production-faithful default.",
            },
            {
                "label": "A_BASELINE_PRODUCTION_FAITHFUL_DEFAULT",
                "severity": "INFO",
                "evidence": "A_BASELINE remains production-faithful default while B_RECOVERY_TREND remains research-grade.",
            },
            {
                "label": "RANDOM_REMOVAL_RESILIENCE",
                "severity": "INFO",
                "evidence": f"Random 30% symbol removal worst case leaves approx return {random30.get('worst_remaining_return_pct', 'UNKNOWN')}%.",
            },
        ]
    )


def build_pit_plan() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "priority": "P0",
                "task": "Search for historical Pool B universe snapshots",
                "purpose": "Prove whether replay membership existed before each test date.",
                "expected_output": "Dated universe snapshot inventory with source, date coverage, and symbol counts.",
                "status": "TODO",
            },
            {
                "priority": "P0",
                "task": "Archive/index constituent reconstruction",
                "purpose": "Build historical symbol eligibility from index constituents if local snapshots are missing.",
                "expected_output": "Constituent date ranges and membership rules.",
                "status": "TODO",
            },
            {
                "priority": "P0",
                "task": "Old approved_universe backup search",
                "purpose": "Find prior approved_universe versions or CI artifacts that can reduce current-universe bias.",
                "expected_output": "Backup file map and usable PIT reconstruction candidates.",
                "status": "TODO",
            },
            {
                "priority": "P1",
                "task": "Symbol lifecycle and delisting map",
                "purpose": "Identify symbol changes, delistings, mergers, and unavailable tickers.",
                "expected_output": "Symbol lifecycle table with current, old, delisted, changed, and missing labels.",
                "status": "TODO",
            },
            {
                "priority": "P1",
                "task": "Sector membership history check",
                "purpose": "Use sector history only if it affects Pool B eligibility or risk grouping.",
                "expected_output": "Sector PIT status and impact note.",
                "status": "OPTIONAL",
            },
            {
                "priority": "P1",
                "task": "Data vendor requirement decision",
                "purpose": "If local PIT evidence is absent, define minimum vendor data needed.",
                "expected_output": "Buy/build decision for PIT universe and symbol lifecycle evidence.",
                "status": "TODO",
            },
        ]
    )


def md_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    view = df.fillna("")
    cols = list(view.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in cols) + " |")
    return "\n".join(lines)


def build_report(summary: pd.DataFrame, matrix: pd.DataFrame, labels: pd.DataFrame, plan: pd.DataFrame) -> str:
    row = first_row(summary)
    return "\n".join(
        [
            "# Pool B Current-Universe Governance Scope",
            "",
            "## Executive Verdict",
            "",
            "Pool B Recovery is explicitly scoped as **current-universe research-only WATCH**.",
            f"Governance status: **{row.get('governance_status')}**.",
            f"Router permission: **{row.get('router_permission')}**.",
            "",
            "Tiny paper remains blocked without explicit approval and stronger PIT/survivorship evidence. Real paper, ACTIVE router allocation, and V0.8 Simple Core inclusion remain blocked.",
            "",
            "## Current Evidence",
            "",
            md_table(summary),
            "",
            "## Permission Matrix",
            "",
            md_table(matrix),
            "",
            "## Survivorship Warning Labels",
            "",
            md_table(labels),
            "",
            "## PIT Reconstruction Plan",
            "",
            md_table(plan),
            "",
            "## Governance Rules",
            "",
            "- Pool B may be used for research reports and shadow comparisons only.",
            "- `shadow_or_tiny_paper_only` is a maximum router permission, not approval for tiny paper.",
            "- Tiny paper requires explicit approval and additional PIT/survivorship evidence.",
            "- Pool B must not be promoted to ACTIVE from this audit.",
            "- Pool B remains excluded from V0.8 Simple Core.",
            "",
            "## No-Production-Mutation Disclaimer",
            "",
            "No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no `paper_trades.json`, `master_regime.json`, live Pool A/Pool B execution logic, or `approved_universe.json` was modified.",
            "",
        ]
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    summary = build_summary()
    matrix = build_permission_matrix()
    labels = build_warning_labels()
    plan = build_pit_plan()
    report = build_report(summary, matrix, labels, plan)

    summary.to_csv(SCOPE_SUMMARY_OUT, index=False)
    matrix.to_csv(PERMISSION_MATRIX_OUT, index=False)
    labels.to_csv(WARNING_LABELS_OUT, index=False)
    plan.to_csv(PIT_PLAN_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(report, encoding="utf-8")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
