"""Post-cost V0.8 governance recertification.

Research/reporting only. This script reads existing V0.8 cost/freshness
evidence and writes governance summaries. It does not call broker/execution
modules, place orders, mutate production JSON state, or alter live strategy
logic.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "governance"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_POST_COST_GOVERNANCE_RECERTIFICATION.md"

COST_SUMMARY = OUT_DIR / "v0_8_verified_component_cost_summary.csv"
PERFORMANCE = OUT_DIR / "v0_8_cost_adjusted_performance_comparison.csv"
COST_BLOCKERS = OUT_DIR / "v0_8_verified_component_cost_blocker_update.csv"
SNAPSHOT_COST_SUMMARY = OUT_DIR / "v0_8_snapshot_verified_component_cost_summary.csv"
SNAPSHOT_PERFORMANCE = OUT_DIR / "v0_8_snapshot_cost_adjusted_performance_comparison.csv"
SNAPSHOT_COST_BLOCKERS = OUT_DIR / "v0_8_snapshot_verified_component_cost_blocker_update.csv"
SNAPSHOT_REPLAY_METRICS = OUT_DIR / "v0_8_snapshot_replay_order_intent_metrics.csv"
ORDER_INTENT_METRICS = OUT_DIR / "v0_8_replay_order_intent_metrics.csv"
SIMPLE_RECERT = OUT_DIR / "v0_8_simple_core_recertification_summary.csv"
HMM_COST_RECERT = OUT_DIR / "hmm_v0_8_freshness_cost_recertification_summary.csv"
SYSTEM_GOV_REPORT = OUT_DIR / "v0_8_system_governance_certification_report.md"
VERIFIED_COST_DOC = ROOT / "docs" / "strategy_dossiers" / "V0_8_VERIFIED_COMPONENT_COST_CERTIFICATION.md"

SUMMARY_OUT = OUT_DIR / "v0_8_post_cost_governance_summary.csv"
PERFORMANCE_OUT = OUT_DIR / "v0_8_post_cost_performance_table.csv"
BLOCKER_OUT = OUT_DIR / "v0_8_post_cost_blocker_ledger.csv"
REPORT_OUT = OUT_DIR / "v0_8_post_cost_governance_report.md"
FINAL_LOCK_OUT = OUT_DIR / "v0_8_final_shadow_governance_lock.csv"
FINAL_BLOCKER_OUT = OUT_DIR / "v0_8_final_shadow_governance_blocker_ledger.csv"
FINAL_REPORT_OUT = OUT_DIR / "v0_8_final_shadow_governance_report.md"
FINAL_DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md"
FEATURE_BUILDER_READINESS = REPORTS / "full_system_replay_snapshot_components" / "old_pool_a_snapshot_feature_builder_readiness.csv"
FEATURE_BUILDER_DOC = ROOT / "docs" / "strategy_dossiers" / "OLD_POOL_A_SNAPSHOT_FEATURE_BUILDER_ADAPTER.md"
SIMPLE_RECERT_DOC = ROOT / "docs" / "strategy_dossiers" / "V0_8_SIMPLE_CORE_REFRESH_RECERTIFICATION.md"
FULL_COMPONENT_DOC = ROOT / "docs" / "strategy_dossiers" / "V0_8_FULL_COMPONENT_SNAPSHOT_REBUILD.md"
SIGNAL_SURFACE_DOC = ROOT / "docs" / "strategy_dossiers" / "V0_8_OLD_POOL_A_SNAPSHOT_SIGNAL_SURFACE.md"

FINAL_LOCK_LABEL = "V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT"

FINAL_LABELS = {
    "V0.8 Simple Core": "SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_STALE_WARNING",
    "V0.8 Simple Core Snapshot": "SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_SNAPSHOT_VALIDATED_COMPONENT_CURVE_CAVEAT",
    "Full System": "RESEARCH_OR_SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_NOT_PROMOTABLE",
    "HMM": "SHADOW_ADVISOR_ONLY_HARD_GATE_BLOCKED",
    "Old Pool A": "ACCEPT_AS_SHADOW_BASELINE_ONLY",
}


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except Exception:
        return str(path)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def first_value(df: pd.DataFrame, column: str, default: Any = "") -> Any:
    if df.empty or column not in df.columns:
        return default
    value = df.iloc[0].get(column, default)
    return default if pd.isna(value) else value


def scenario_row(performance: pd.DataFrame, variant: str, scenario: str) -> pd.Series:
    if performance.empty:
        return pd.Series(dtype=object)
    rows = performance[
        (performance["variant_name"].astype(str) == variant)
        & (performance["scenario"].astype(str) == scenario)
    ]
    return rows.iloc[0] if not rows.empty else pd.Series(dtype=object)


def build_performance_table(performance_path: Path = PERFORMANCE) -> pd.DataFrame:
    perf = read_csv(performance_path)
    rows: list[dict[str, Any]] = []
    for variant, display_name in [
        ("V0_8_SIMPLE_CORE", "V0.8 Simple Core"),
        ("V0_8_CORE_PLUS_LOWVOL_5", "Full System V0_8_CORE_PLUS_LOWVOL_5"),
    ]:
        fees = scenario_row(perf, variant, "VERIFIED_FEES_ONLY")
        slip = scenario_row(perf, variant, "VERIFIED_FEES_PLUS_10BPS_SLIPPAGE")
        rows.append(
            {
                "system": display_name,
                "variant_name": variant,
                "gross_return_pct": fees.get("gross_return_pct", ""),
                "gross_cagr_pct": fees.get("gross_cagr_pct", ""),
                "gross_max_drawdown_pct": fees.get("gross_max_drawdown_pct", ""),
                "fees_only_net_return_pct": fees.get("net_return_pct", ""),
                "fees_only_net_cagr_pct": fees.get("net_cagr_pct", ""),
                "fees_only_net_max_drawdown_pct": fees.get("net_max_drawdown_pct", ""),
                "fees_only_cost_drag_pct_points": fees.get("cost_drag_pct_points", ""),
                "fees_plus_10bps_net_return_pct": slip.get("net_return_pct", ""),
                "fees_plus_10bps_net_cagr_pct": slip.get("net_cagr_pct", ""),
                "fees_plus_10bps_net_max_drawdown_pct": slip.get("net_max_drawdown_pct", ""),
                "fees_plus_10bps_cost_drag_pct_points": slip.get("cost_drag_pct_points", ""),
                "effective_bps_fees_only": fees.get("effective_bps_cost", ""),
                "effective_bps_fees_plus_10bps": slip.get("effective_bps_cost", ""),
                "cost_quality_label": fees.get("cost_quality_label", "VERIFIED_COMPONENT_LEVEL_COST_MODEL"),
                "net_equity_method": fees.get("net_equity_method", "NET_EQUITY_APPROX_COMPONENT_LEVEL"),
                "promotion_status": "RESEARCH_ONLY_NOT_PROMOTABLE",
            }
        )
    return pd.DataFrame(rows)


def build_blocker_ledger(cost_blockers_path: Path = COST_BLOCKERS, use_snapshot: bool = False) -> pd.DataFrame:
    rows = [
        {
            "blocker_id": "WARN_STALE",
            "affected_system": "V0_8_SIMPLE_CORE;FULL_SYSTEM;HMM",
            "severity": "BLOCKING_FOR_TINY_PAPER",
            "current_status": "COMPONENT_CURVE_CAVEAT" if use_snapshot else "OPEN",
            "evidence": rel(HMM_COST_RECERT),
            "required_resolution": "Build full component-snapshot rebuild and rerun freshness/data-integrity recertification." if use_snapshot else "Refresh stale inputs and rerun freshness/data-integrity recertification.",
            "dashboard_shadow_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "CHILD_ORDER_EXECUTION_COST_PROOF_MISSING",
            "affected_system": "V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "severity": "BLOCKING_FOR_EXECUTION_CERTIFICATION",
            "current_status": "OPEN",
            "evidence": rel(cost_blockers_path),
            "required_resolution": "Build child-order execution ledger for underlying component symbols.",
            "dashboard_shadow_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "HMM_HARD_GATE_BLOCKED",
            "affected_system": "HMM;V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "severity": "BLOCKING",
            "current_status": "OPEN",
            "evidence": rel(HMM_COST_RECERT),
            "required_resolution": "Keep HMM shadow/advisor only until freshness, leakage, and stability are cleared.",
            "dashboard_shadow_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "LOW_VOL_PIT_SECTOR_BLOCKER",
            "affected_system": "FULL_SYSTEM_V0_8_CORE_PLUS_LOWVOL_5",
            "severity": "BLOCKING_FOR_PROMOTION",
            "current_status": "OPEN",
            "evidence": rel(COST_BLOCKERS),
            "required_resolution": "Resolve Low-Vol PIT sector membership/data-integrity evidence.",
            "dashboard_shadow_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "POOL_B_SURVIVORSHIP_WARNING",
            "affected_system": "POOL_B;FULL_SYSTEM_CONTEXT",
            "severity": "WATCH",
            "current_status": "OPEN",
            "evidence": "Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS in current governance.",
            "required_resolution": "Resolve Pool B PIT/current-universe/default-variant blockers before activation.",
            "dashboard_shadow_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "LIVE_ROUTER_BLOCKED",
            "affected_system": "ALL",
            "severity": "BLOCKING",
            "current_status": "OPEN",
            "evidence": "No live-router approval requested or granted.",
            "required_resolution": "Separate explicit approval and live safety design.",
            "dashboard_shadow_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "TINY_PAPER_NOT_APPROVED",
            "affected_system": "V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "severity": "BLOCKING",
            "current_status": "OPEN",
            "evidence": "Verified component costs do not authorize capital routing.",
            "required_resolution": "Clear freshness and child-order proof, then seek explicit tiny-paper approval.",
            "dashboard_shadow_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "PRODUCTION_NOT_APPROVED",
            "affected_system": "ALL",
            "severity": "BLOCKING",
            "current_status": "OPEN",
            "evidence": "Research-only governance recertification.",
            "required_resolution": "Production safety design, live controls, reconciliation, and explicit approval.",
            "dashboard_shadow_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
    ]
    return pd.DataFrame(rows)


def build_summary(performance_table: pd.DataFrame, blockers: pd.DataFrame, use_snapshot: bool = False) -> pd.DataFrame:
    simple_recert = read_csv(SIMPLE_RECERT)
    hmm_recert = read_csv(HMM_COST_RECERT)
    cost_blockers = read_csv(SNAPSHOT_COST_BLOCKERS if use_snapshot else COST_BLOCKERS)
    cost_summary = read_csv(SNAPSHOT_COST_SUMMARY if use_snapshot else COST_SUMMARY)
    simple_cost = cost_summary[cost_summary["variant_name"].astype(str) == "V0_8_SIMPLE_CORE"] if not cost_summary.empty else pd.DataFrame()
    full_cost = cost_summary[cost_summary["variant_name"].astype(str) == "V0_8_CORE_PLUS_LOWVOL_5"] if not cost_summary.empty else pd.DataFrame()
    return pd.DataFrame(
        [
            {
                "recertification_scope": "POST_COST_V0_8_GOVERNANCE",
                "v0_8_simple_core_label": FINAL_LABELS["V0.8 Simple Core Snapshot"] if use_snapshot else FINAL_LABELS["V0.8 Simple Core"],
                "full_system_label": FINAL_LABELS["Full System"],
                "hmm_label": FINAL_LABELS["HMM"],
                "old_pool_a_label": FINAL_LABELS["Old Pool A"],
                "previous_cost_blocker": "APPROXIMATE_COST_MODEL",
                "current_cost_quality": "VERIFIED_COMPONENT_LEVEL_COST_MODEL",
                "cost_blocker_status": "REDUCED_TO_CHILD_ORDER_CAVEAT",
                "cost_caveat": "CHILD_ORDER_EXECUTION_COST_PROOF_MISSING",
                "net_equity_method": "NET_EQUITY_APPROX_COMPONENT_LEVEL",
                "dashboard_shadow_comparator_allowed": True,
                "research_comparison_allowed": True,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "hmm_hard_gate_allowed": False,
                "freshness_status": "SNAPSHOT_VALIDATED_WITH_COMPONENT_CAVEAT" if use_snapshot else first_value(hmm_recert, "freshness_status", "WARN_STALE"),
                "snapshot_replay_validated": bool(use_snapshot),
                "component_curve_source_mode": "DEFAULT_COMPONENT_CURVES_WITH_SNAPSHOT_BENCHMARKS" if use_snapshot else "DEFAULT",
                "component_curve_caveat": bool(use_snapshot),
                "simple_core_cost_scenarios": int(len(simple_cost)),
                "full_system_cost_scenarios": int(len(full_cost)),
                "open_blocker_count": int((blockers["current_status"] == "OPEN").sum()) if not blockers.empty else 0,
                "simple_previous_label": first_value(simple_recert, "final_label", ""),
                "verified_cost_blocker_evidence": rel(SNAPSHOT_COST_BLOCKERS if use_snapshot else COST_BLOCKERS),
                "exact_next_task": "BUILD_FULL_COMPONENT_SNAPSHOT_REBUILD_OR_CHILD_ORDER_EXECUTION_LEDGER" if use_snapshot else "REFRESH_STALE_INPUTS_AND_RERUN_RECERTIFICATION",
                "hard_warning": "This does not authorize live trading, broker execution, tiny paper, or production routing.",
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    display = df.copy()
    for col in display.columns:
        display[col] = display[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(display.columns.astype(str)) + " |"
    sep = "| " + " | ".join(["---"] * len(display.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in display.to_numpy(dtype=str)]
    return "\n".join([header, sep, *rows])


def build_report(summary: pd.DataFrame, performance_table: pd.DataFrame, blockers: pd.DataFrame) -> str:
    row = summary.iloc[0].to_dict() if not summary.empty else {}
    return f"""# V0.8 Post-Cost Governance Recertification

Research-only governance recertification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- V0.8 Simple Core label: `{row.get('v0_8_simple_core_label', '')}`
- Full System label: `{row.get('full_system_label', '')}`
- HMM label: `{row.get('hmm_label', '')}`
- Old Pool A label: `{row.get('old_pool_a_label', '')}`
- Current cost quality: `{row.get('current_cost_quality', '')}`
- Cost caveat: `{row.get('cost_caveat', '')}`
- Snapshot replay validated: `{row.get('snapshot_replay_validated', False)}`
- Component curve source mode: `{row.get('component_curve_source_mode', '')}`
- Component curve caveat: `{row.get('component_curve_caveat', False)}`
- Exact next task: `{row.get('exact_next_task', '')}`

## What Improved
- Previous cost blocker was `APPROXIMATE_COST_MODEL`.
- Current cost quality is `VERIFIED_COMPONENT_LEVEL_COST_MODEL`.
- V0.8 Simple Core and full-system variants now have component-level verified broker-fee cost evidence.
- Cost blocker status moved to `REDUCED_TO_CHILD_ORDER_CAVEAT`.

## Performance Table
{markdown_table(performance_table)}

## Blocker Ledger
{markdown_table(blockers)}

## Allowed Actions
- Dashboard shadow comparator: `True`
- Research comparison: `True`
- Tiny paper: `False`
- Production: `False`
- Live router: `False`
- HMM hard gate: `False`

## Why Costs Do Not Authorize Capital Routing
Verified component-level costs reduce one blocker, but they do not prove child-order execution costs, refresh stale inputs, clear HMM hard-gate status, resolve Low-Vol PIT sector evidence, or approve live routing. Component-level cost certification is research evidence, not capital-routing authority.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""


def build_final_lock_summary() -> pd.DataFrame:
    feature_readiness = read_csv(FEATURE_BUILDER_READINESS)
    feature_row = first_value(feature_readiness, "readiness_decision", "OLD_POOL_A_FEATURE_BUILDER_BLOCKED_SIDE_EFFECT_RISK")
    next_task = "MOVE_TO_NEXT_PROJECT_MODULE_OR_BUILD_HMM_RETRAIN_WRAPPER"
    return pd.DataFrame(
        [
            {
                "final_label": FINAL_LOCK_LABEL,
                "dashboard_shadow_allowed": True,
                "research_comparison_allowed": True,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "old_pool_a_status": "CERTIFIED_ARCHIVE_REFERENCE_ONLY",
                "old_pool_a_snapshot_native": False,
                "old_pool_a_feature_builder_decision": feature_row,
                "hmm_status": "PERSISTED_OR_SHADOW_ONLY_REQUIRES_RETRAIN_WRAPPER",
                "snapshot_data_validated": True,
                "component_curve_source_mode": "PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE_AND_PERSISTED_HMM",
                "cost_quality": "VERIFIED_COMPONENT_LEVEL_COST_MODEL",
                "remaining_cost_caveat": "CHILD_ORDER_EXECUTION_COST_PROOF_MISSING",
                "final_blockers": (
                    "OLD_POOL_A_CERTIFIED_REFERENCE_NOT_SNAPSHOT_NATIVE;"
                    "HMM_REQUIRES_RETRAIN_WRAPPER;"
                    "CHILD_ORDER_EXECUTION_COST_PROOF_MISSING;"
                    "LOW_VOL_PIT_SECTOR_BLOCKER;"
                    "POOL_B_WATCH_OR_GOVERNANCE_BLOCKER"
                ),
                "exact_next_task": next_task,
                "hard_warning": "This does not authorize live trading, broker execution, tiny paper, or production routing.",
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )


def build_final_blocker_ledger() -> pd.DataFrame:
    rows = [
        {
            "blocker_id": "OLD_POOL_A_CERTIFIED_REFERENCE_NOT_SNAPSHOT_NATIVE",
            "affected_scope": "V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "severity": "FINAL_CAVEAT",
            "current_status": "ACCEPTED_STOP_DECISION",
            "evidence": rel(FEATURE_BUILDER_READINESS),
            "required_resolution": "Only revisit if a future explicit task exports a certified scaler/model contract and side-effect-free simulator.",
            "dashboard_shadow_allowed": True,
            "research_comparison_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "blocker_id": "HMM_REQUIRES_RETRAIN_WRAPPER",
            "affected_scope": "HMM;V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "severity": "BLOCKING_FOR_PROMOTION",
            "current_status": "OPEN",
            "evidence": rel(HMM_COST_RECERT),
            "required_resolution": "Build a research-only HMM retrain/inference wrapper before advisor/scaler recertification.",
            "dashboard_shadow_allowed": True,
            "research_comparison_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "blocker_id": "CHILD_ORDER_EXECUTION_COST_PROOF_MISSING",
            "affected_scope": "V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "severity": "BLOCKING_FOR_EXECUTION_CERTIFICATION",
            "current_status": "OPEN",
            "evidence": rel(SNAPSHOT_COST_BLOCKERS),
            "required_resolution": "Prove child-order/component-symbol execution costs before any tiny-paper discussion.",
            "dashboard_shadow_allowed": True,
            "research_comparison_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "blocker_id": "LOW_VOL_PIT_SECTOR_BLOCKER",
            "affected_scope": "LOW_VOL;FULL_SYSTEM",
            "severity": "BLOCKING_FOR_PROMOTION",
            "current_status": "OPEN_IF_COMPONENT_INCLUDED",
            "evidence": rel(FULL_COMPONENT_DOC),
            "required_resolution": "Resolve Low-Vol PIT sector membership before treating Low-Vol as promotable.",
            "dashboard_shadow_allowed": True,
            "research_comparison_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "blocker_id": "POOL_B_WATCH_OR_GOVERNANCE_BLOCKER",
            "affected_scope": "POOL_B;FULL_SYSTEM",
            "severity": "WATCH_BLOCKER",
            "current_status": "OPEN_IF_COMPONENT_INCLUDED",
            "evidence": "Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS in current governance.",
            "required_resolution": "Clear Pool B PIT/current-universe/default-variant blockers before activation.",
            "dashboard_shadow_allowed": True,
            "research_comparison_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
    ]
    return pd.DataFrame(rows)


def build_final_lock_report(summary: pd.DataFrame, blockers: pd.DataFrame) -> str:
    row = summary.iloc[0].to_dict() if not summary.empty else {}
    return f"""# V0.8 Final Shadow Governance Lock

Research-only governance finalization. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final label: `{row.get('final_label', FINAL_LOCK_LABEL)}`
- Dashboard shadow allowed: `{row.get('dashboard_shadow_allowed', True)}`
- Research comparison allowed: `{row.get('research_comparison_allowed', True)}`
- Tiny paper allowed: `{row.get('tiny_paper_allowed', False)}`
- Production allowed: `{row.get('production_allowed', False)}`
- Live router allowed: `{row.get('live_router_allowed', False)}`
- Old Pool A status: `{row.get('old_pool_a_status', '')}`
- Old Pool A snapshot-native: `{row.get('old_pool_a_snapshot_native', False)}`
- HMM status: `{row.get('hmm_status', '')}`
- Snapshot data validated: `{row.get('snapshot_data_validated', True)}`
- Component curve source mode: `{row.get('component_curve_source_mode', '')}`
- Cost quality: `{row.get('cost_quality', '')}`
- Remaining cost caveat: `{row.get('remaining_cost_caveat', '')}`
- Exact next task: `{row.get('exact_next_task', '')}`

## Governance Decision
V0.8 is locked as a shadow-only dashboard/research comparator. Old Pool A is accepted as a certified archive reference only, not a snapshot-native execution component. Snapshot data is validated for benchmarks, OHLCV, defensive sleeve, and partial component recombination, but the component-curve caveat remains.

The Old Pool A snapshot-native chase stops here for V0.8. The feature-builder adapter proved that formulas can be mirrored and sample features can be emitted, but the certified scaler/model contract and side-effect-free simulator are still not available. V0.8 should not pretend Old Pool A is snapshot-native.

## Allowed Actions
- Dashboard shadow comparison: `True`
- Research comparison: `True`
- Use Old Pool A as certified archive reference: `True`
- Use snapshot data for validated benchmark/OHLCV and partial component reports: `True`

## Blocked Actions
- Tiny paper: `False`
- Production: `False`
- Live router: `False`
- Broker/execution: `False`
- Treat Old Pool A as snapshot-native: `False`
- Treat V0.8/full-system as promotable: `False`

## Final Blocker Ledger
{markdown_table(blockers)}

## Interpretation For Future V0.8 Work
Future V0.8 reports should say `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT` when using this chain. They may compare against the certified Old Pool A archive reference and snapshot-validated benchmarks, but they must keep tiny paper, production, and live router blocked.

## Exact Next Task
`{row.get('exact_next_task', 'MOVE_TO_NEXT_PROJECT_MODULE_OR_BUILD_HMM_RETRAIN_WRAPPER')}`

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""


def upsert_final_lock_section(path: Path, summary: pd.DataFrame) -> None:
    if not path.exists():
        return
    row = summary.iloc[0].to_dict() if not summary.empty else {}
    marker_start = "<!-- V0_8_FINAL_SHADOW_GOVERNANCE_LOCK_START -->"
    marker_end = "<!-- V0_8_FINAL_SHADOW_GOVERNANCE_LOCK_END -->"
    section = f"""{marker_start}
## Final Shadow Governance Lock
- Final label: `{row.get('final_label', FINAL_LOCK_LABEL)}`
- Old Pool A status: `CERTIFIED_ARCHIVE_REFERENCE_ONLY`
- Old Pool A snapshot-native: `False`
- Dashboard shadow allowed: `True`
- Research comparison allowed: `True`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `{row.get('exact_next_task', 'MOVE_TO_NEXT_PROJECT_MODULE_OR_BUILD_HMM_RETRAIN_WRAPPER')}`

This dossier is superseded by `docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md` for V0.8 governance. Stop chasing Old Pool A snapshot-native status unless a future explicit task provides a certified scaler/model contract and a side-effect-free simulator wrapper.
{marker_end}
"""
    text = path.read_text(encoding="utf-8")
    if marker_start in text and marker_end in text:
        before = text.split(marker_start, 1)[0].rstrip()
        after = text.split(marker_end, 1)[1].lstrip()
        path.write_text(f"{before}\n\n{section}\n{after}".rstrip() + "\n", encoding="utf-8")
        return
    path.write_text(text.rstrip() + "\n\n" + section, encoding="utf-8")


def write_final_lock_outputs() -> None:
    summary = build_final_lock_summary()
    blockers = build_final_blocker_ledger()
    report = build_final_lock_report(summary, blockers)

    summary.to_csv(FINAL_LOCK_OUT, index=False)
    blockers.to_csv(FINAL_BLOCKER_OUT, index=False)
    FINAL_REPORT_OUT.write_text(report, encoding="utf-8")
    FINAL_DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    FINAL_DOC_PATH.write_text(report, encoding="utf-8")

    for doc in [DOC_PATH, SIMPLE_RECERT_DOC, FULL_COMPONENT_DOC, SIGNAL_SURFACE_DOC, FEATURE_BUILDER_DOC]:
        upsert_final_lock_section(doc, summary)

    print(f"Wrote {rel(FINAL_LOCK_OUT)}")
    print(f"Wrote {rel(FINAL_BLOCKER_OUT)}")
    print(f"Wrote {rel(FINAL_REPORT_OUT)}")
    print(f"Wrote {rel(FINAL_DOC_PATH)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run post-cost V0.8 governance recertification.")
    parser.add_argument("--use-snapshot", action="store_true", help="Use snapshot verified-cost outputs and labels.")
    parser.add_argument("--final-lock", action="store_true", help="Write final shadow-only governance lock outputs.")
    args = parser.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    performance_table = build_performance_table(SNAPSHOT_PERFORMANCE if args.use_snapshot else PERFORMANCE)
    blockers = build_blocker_ledger(SNAPSHOT_COST_BLOCKERS if args.use_snapshot else COST_BLOCKERS, use_snapshot=args.use_snapshot)
    summary = build_summary(performance_table, blockers, use_snapshot=args.use_snapshot)
    report = build_report(summary, performance_table, blockers)

    summary.to_csv(SUMMARY_OUT, index=False)
    performance_table.to_csv(PERFORMANCE_OUT, index=False)
    blockers.to_csv(BLOCKER_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    print(f"Wrote {rel(SUMMARY_OUT)}")
    print(f"Wrote {rel(PERFORMANCE_OUT)}")
    print(f"Wrote {rel(BLOCKER_OUT)}")
    print(f"Wrote {rel(REPORT_OUT)}")
    print(f"Wrote {rel(DOC_PATH)}")

    if args.final_lock:
        write_final_lock_outputs()


if __name__ == "__main__":
    main()
