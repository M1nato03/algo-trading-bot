"""Benchmark governance helpers for research and dashboard labeling.

Audit/reporting only. This module does not place orders, call broker/execution
code, mutate production JSON state, or modify strategy state files.
"""

from __future__ import annotations

from typing import Any

import pandas as pd


BENCHMARK_POLICY_VERSION = "BENCHMARK_GOVERNANCE_2026_06_03"
OLD_POOL_A_STATUS = "PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS"
POOL_B_STATUS = "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS"
RESEARCH_ONLY_NOT_PROMOTABLE = "RESEARCH_ONLY_NOT_PROMOTABLE"
DATA_INTEGRITY_FAIL = "DATA_INTEGRITY_FAIL"
DEFAULT_OLD_POOL_A_HAIRCUT_RANGE = "20-25%"
DEFAULT_OLD_POOL_A_HAIRCUT_PCT = 25.0


def _row_by_module(checklist: pd.DataFrame | None, module: str) -> dict[str, Any]:
    if checklist is None or checklist.empty or "module" not in checklist.columns:
        return {}
    rows = checklist[checklist["module"].astype(str).str.upper().eq(module.upper())]
    if rows.empty:
        return {}
    return rows.iloc[0].to_dict()


def central_checklist_promotable(checklist: pd.DataFrame | None, module: str) -> bool:
    """Return True only when the central data-integrity checklist explicitly clears a module."""
    row = _row_by_module(checklist, module)
    if not row:
        return False
    return str(row.get("promotable", "False")).strip().lower() == "true"


def central_checklist_label(checklist: pd.DataFrame | None, module: str) -> str:
    row = _row_by_module(checklist, module)
    if not row:
        return f"DATA_INTEGRITY_UNKNOWN | {RESEARCH_ONLY_NOT_PROMOTABLE}"
    label = str(row.get("module_status_label", "")).strip()
    if label:
        return label
    status = str(row.get("integrity_status", "UNKNOWN")).upper()
    if status == "PASS" and central_checklist_promotable(checklist, module):
        return "DATA_INTEGRITY_PASS"
    prefix = DATA_INTEGRITY_FAIL if status == "FAIL" else "DATA_INTEGRITY_WARN"
    return f"{prefix} | {RESEARCH_ONLY_NOT_PROMOTABLE}"


def old_pool_a_stress_label(stress_summary: pd.DataFrame | None) -> str:
    if stress_summary is not None and not stress_summary.empty:
        row = stress_summary.iloc[0].to_dict()
        decision = str(row.get("updated_old_pool_a_benchmark_recommendation", "")).strip()
        if decision:
            return decision
    return OLD_POOL_A_STATUS


def pool_b_stress_label(stress_summary: pd.DataFrame | None) -> str:
    if stress_summary is not None and not stress_summary.empty:
        row = stress_summary.iloc[0].to_dict()
        status = str(row.get("updated_pool_b_health_recommendation", "")).strip()
        if status:
            return status
    return POOL_B_STATUS


def benchmark_policy_metadata(
    checklist: pd.DataFrame | None = None,
    old_pool_a_stress_summary: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Return required benchmark metadata for future research reports."""
    old_label = old_pool_a_stress_label(old_pool_a_stress_summary)
    return {
        "benchmark_policy_version": BENCHMARK_POLICY_VERSION,
        "nifty_reference": "REQUIRED",
        "raw_old_pool_a_reference": "REQUIRED_HISTORICAL_REFERENCE_ONLY",
        "old_pool_a_status": old_label,
        "old_pool_a_haircut_reference": f"REQUIRED_{DEFAULT_OLD_POOL_A_HAIRCUT_RANGE}_UNTIL_PIT_EVIDENCE_CLEARS",
        "old_pool_a_top_winner_removal_reference": "REQUIRED_INTERPRETATION",
        "data_integrity_promotable": central_checklist_promotable(checklist, "Old Pool A Champion"),
        "promotion_rule": "CENTRAL_CHECKLIST_MUST_BE_PROMOTABLE_TRUE",
    }


def dashboard_governance_snapshot(
    checklist: pd.DataFrame | None = None,
    old_pool_a_stress_summary: pd.DataFrame | None = None,
    pool_b_stress_summary: pd.DataFrame | None = None,
) -> dict[str, Any]:
    old_checklist_label = central_checklist_label(checklist, "Old Pool A Champion")
    pool_b_checklist_label = central_checklist_label(checklist, "Pool B Recovery")
    old_promotable = central_checklist_promotable(checklist, "Old Pool A Champion")
    pool_b_promotable = central_checklist_promotable(checklist, "Pool B Recovery")
    return {
        "benchmark_policy_version": BENCHMARK_POLICY_VERSION,
        "old_pool_a_status": old_pool_a_stress_label(old_pool_a_stress_summary),
        "old_pool_a_checklist_label": old_checklist_label,
        "old_pool_a_dashboard_label": f"{old_pool_a_stress_label(old_pool_a_stress_summary)} | {old_checklist_label}",
        "old_pool_a_promotable": old_promotable,
        "pool_b_status": pool_b_stress_label(pool_b_stress_summary),
        "pool_b_checklist_label": pool_b_checklist_label,
        "pool_b_dashboard_label": f"{pool_b_stress_label(pool_b_stress_summary)} | {pool_b_checklist_label}",
        "pool_b_promotable": pool_b_promotable,
        "all_major_modules_promotable": bool(old_promotable and pool_b_promotable),
        "required_benchmark_set": [
            "NIFTY",
            "RAW_OLD_POOL_A_HISTORICAL_REFERENCE",
            f"OLD_POOL_A_HAIRCUT_{DEFAULT_OLD_POOL_A_HAIRCUT_RANGE}",
            "OLD_POOL_A_TOP_WINNER_REMOVAL_STRESS",
        ],
    }


def actionable_dashboard_orders_from_trade_sheet(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Return dashboard-actionable buy orders, suppressing diagnostic-only sheets."""
    if not isinstance(payload, dict):
        return []
    diagnostic = (
        str(payload.get("trade_sheet_type", "")).upper() == "DIAGNOSTIC_ONLY"
        or bool(payload.get("diagnostic_only", False))
        or str(payload.get("status", "")).upper() == "DIAGNOSTIC_ONLY"
        or bool(payload.get("trade_allowed") is False and payload.get("paper_execution_allowed") is False)
    )
    if diagnostic:
        return []
    orders = payload.get("buy_orders_for_tomorrow", [])
    return orders if isinstance(orders, list) else []
