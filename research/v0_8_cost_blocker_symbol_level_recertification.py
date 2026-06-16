"""Recertify the V0.8 execution-cost blocker after symbol-level adapters.

Research-only governance script. Reads existing cost-ledger reports and writes
local governance reports. It does not call broker/execution code and does not
mutate production state.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
EXECUTION_REPORTS = REPORTS / "execution_cost_ledger"
GOVERNANCE_REPORTS = REPORTS / "governance"
DOCS = ROOT / "docs" / "strategy_dossiers"

UNIVERSAL_GOVERNANCE = EXECUTION_REPORTS / "v0_8_child_order_governance_readiness.csv"
UNIVERSAL_PERFORMANCE = EXECUTION_REPORTS / "v0_8_child_order_cost_adjusted_performance.csv"
SYMBOL_GOVERNANCE = EXECUTION_REPORTS / "symbol_level_child_order_governance_readiness.csv"
SYMBOL_COST_SUMMARY = EXECUTION_REPORTS / "symbol_level_child_order_cost_summary.csv"
COMBINED_SYMBOL_LEDGER = EXECUTION_REPORTS / "combined_symbol_level_child_order_ledger.csv"
FINAL_LOCK = GOVERNANCE_REPORTS / "v0_8_final_shadow_governance_lock.csv"

SUMMARY_OUT = GOVERNANCE_REPORTS / "v0_8_execution_cost_blocker_recertification_summary.csv"
COMPONENT_STATUS_OUT = GOVERNANCE_REPORTS / "v0_8_execution_cost_blocker_component_status.csv"
BLOCKER_LEDGER_OUT = GOVERNANCE_REPORTS / "v0_8_execution_cost_blocker_ledger.csv"
REPORT_OUT = GOVERNANCE_REPORTS / "v0_8_execution_cost_blocker_recertification_report.md"
DOC_OUT = DOCS / "V0_8_EXECUTION_COST_BLOCKER_RECERTIFICATION.md"

FINAL_BLOCKER_STATUS = "CHILD_ORDER_COST_PROOF_PARTIALLY_REDUCED_SYMBOL_LEVEL_FOR_SOME_COMPONENTS"
FINAL_LABEL = "V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT"
OPTIONAL_LABEL = "V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT_COST_PROOF_PARTIAL"
NEXT_TASK = "BUILD_STRATEGY_ARENA_LEDGER_INTERFACE"
BLOCKER_CLEAR_TASK = "BUILD_V0_8_SYMBOL_LEVEL_ORDER_EXPORT"
HARD_WARNING = (
    "This does not authorize live trading, broker execution, tiny paper, "
    "or production routing."
)


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def first_row(path: Path) -> Dict[str, str]:
    rows = read_csv_rows(path)
    return rows[0] if rows else {}


def write_csv(path: Path, rows: List[Dict[str, object]], fieldnames: Iterable[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def bool_value(row: Dict[str, str], key: str) -> bool:
    return str(row.get(key, "")).strip().lower() == "true"


def count_csv_rows(path: Path) -> int:
    rows = read_csv_rows(path)
    return len(rows)


def find_symbol_cost(symbol_cost_rows: List[Dict[str, str]], source_variant: str, scenario: str) -> Dict[str, str]:
    for row in symbol_cost_rows:
        if row.get("source_variant") == source_variant and row.get("scenario") == scenario:
            return row
    return {}


def create_component_status(symbol_ready: Dict[str, str]) -> List[Dict[str, object]]:
    old_pool_a_ready = bool_value(symbol_ready, "old_pool_a_symbol_level_ready")
    pool_b_ready = bool_value(symbol_ready, "pool_b_symbol_level_ready")

    return [
        {
            "component": "Old Pool A",
            "proof_status": "SYMBOL_LEVEL_COST_PROOF_AVAILABLE_CERTIFIED_REPLAY_TRADES",
            "child_order_level": "SYMBOL_LEVEL" if old_pool_a_ready else "MISSING",
            "symbol_level_ready": old_pool_a_ready,
            "source_evidence": "reports/execution_cost_ledger/old_pool_a_symbol_child_order_ledger.csv",
            "governance_interpretation": "Certified archive reference only; not execution authority.",
            "remaining_gap": "Old Pool A remains certified archive reference, not snapshot-native V0.8.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "component": "Pool B",
            "proof_status": "SYMBOL_LEVEL_COST_PROOF_AVAILABLE_LIMITED_HISTORY",
            "child_order_level": "SYMBOL_LEVEL" if pool_b_ready else "MISSING",
            "symbol_level_ready": pool_b_ready,
            "source_evidence": "reports/execution_cost_ledger/pool_b_symbol_child_order_ledger.csv",
            "governance_interpretation": "Limited symbol-level proof from Pool B history; Pool B remains WATCH.",
            "remaining_gap": "Pool B still has WATCH/governance blockers and is not ACTIVE.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "component": "V0.8 Simple Core",
            "proof_status": "COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION",
            "child_order_level": "COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION",
            "symbol_level_ready": False,
            "source_evidence": "reports/execution_cost_ledger/v0_8_child_order_execution_ledger.csv",
            "governance_interpretation": "V0.8 aggregate cost model remains component-proxy derived.",
            "remaining_gap": "Needs true symbol-level V0.8 order export to clear this blocker.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "component": "V0.8 Full/Low-Vol",
            "proof_status": "COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION",
            "child_order_level": "COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION",
            "symbol_level_ready": False,
            "source_evidence": "reports/execution_cost_ledger/v0_8_child_order_execution_ledger.csv",
            "governance_interpretation": "Full-system plus Low-Vol costs remain component-proxy derived.",
            "remaining_gap": "Low-Vol and aggregate V0.8 need symbol-level export and PIT clearance.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "component": "Low-Vol",
            "proof_status": "SYMBOL_LEVEL_COST_PROOF_MISSING_OR_PIT_BLOCKED",
            "child_order_level": "MISSING",
            "symbol_level_ready": False,
            "source_evidence": "docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md",
            "governance_interpretation": "Low-Vol remains blocked by PIT sector evidence and lacks symbol-level proof.",
            "remaining_gap": "Resolve PIT sector membership and build symbol-level adapter.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "component": "HMM",
            "proof_status": "REGIME_SCALER_NOT_DIRECT_ORDER_SOURCE",
            "child_order_level": "NOT_APPLICABLE",
            "symbol_level_ready": False,
            "source_evidence": "docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md",
            "governance_interpretation": "HMM is regime/scaler context only and is not a direct order source.",
            "remaining_gap": "Separate retrain wrapper required if HMM is pursued.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
    ]


def create_blocker_ledger() -> List[Dict[str, object]]:
    return [
        {
            "blocker_id": "CHILD_ORDER_EXECUTION_COST_PROOF_MISSING",
            "previous_status": "OPEN",
            "new_status": FINAL_BLOCKER_STATUS,
            "affected_scope": "V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "severity": "BLOCKING_FOR_EXECUTION_CERTIFICATION",
            "evidence": "reports/execution_cost_ledger/symbol_level_child_order_governance_readiness.csv",
            "what_improved": "Old Pool A and Pool B now have symbol-level child-order cost ledgers.",
            "what_is_missing": "V0.8 aggregate still emits component-level derived orders, not true symbol-level child orders.",
            "required_resolution": BLOCKER_CLEAR_TASK,
            "dashboard_shadow_allowed": True,
            "research_comparison_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "blocker_id": "OLD_POOL_A_CERTIFIED_REFERENCE_NOT_SNAPSHOT_NATIVE",
            "previous_status": "OPEN",
            "new_status": "UNCHANGED_FINAL_CAVEAT",
            "affected_scope": "OLD_POOL_A;V0_8_SIMPLE_CORE",
            "severity": "FINAL_CAVEAT",
            "evidence": "docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md",
            "what_improved": "Symbol-level cost proof exists for certified replay trades.",
            "what_is_missing": "Old Pool A is still not snapshot-native V0.8 execution logic.",
            "required_resolution": "Only reopen with certified scaler/model contract and side-effect-free simulator.",
            "dashboard_shadow_allowed": True,
            "research_comparison_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "blocker_id": "LOW_VOL_PIT_SECTOR_BLOCKER",
            "previous_status": "OPEN_IF_COMPONENT_INCLUDED",
            "new_status": "UNCHANGED_OPEN_IF_COMPONENT_INCLUDED",
            "affected_scope": "LOW_VOL;FULL_SYSTEM",
            "severity": "BLOCKING_FOR_PROMOTION",
            "evidence": "docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md",
            "what_improved": "No direct improvement from symbol-level Old Pool A/Pool B adapters.",
            "what_is_missing": "Low-Vol PIT sector evidence and symbol-level adapter.",
            "required_resolution": "BUILD_LOW_VOL_SYMBOL_LEVEL_ADAPTER",
            "dashboard_shadow_allowed": True,
            "research_comparison_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "blocker_id": "POOL_B_WATCH_OR_GOVERNANCE_BLOCKER",
            "previous_status": "OPEN_IF_COMPONENT_INCLUDED",
            "new_status": "PARTIAL_COST_PROOF_BUT_WATCH_UNCHANGED",
            "affected_scope": "POOL_B;FULL_SYSTEM",
            "severity": "WATCH_BLOCKER",
            "evidence": "reports/execution_cost_ledger/pool_b_symbol_child_order_ledger.csv",
            "what_improved": "Limited Pool B symbol-level cost proof exists from history.",
            "what_is_missing": "Pool B governance/PIT/default-variant blockers remain.",
            "required_resolution": "Resolve Pool B governance blockers before activation.",
            "dashboard_shadow_allowed": True,
            "research_comparison_allowed": True,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
    ]


def markdown_table(rows: List[Dict[str, object]], columns: List[str]) -> str:
    if not rows:
        return ""
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join(["---"] * len(columns)) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in columns) + " |")
    return "\n".join(lines)


def create_summary(
    universal_ready: Dict[str, str],
    symbol_ready: Dict[str, str],
    final_lock: Dict[str, str],
    symbol_cost_rows: List[Dict[str, str]],
) -> List[Dict[str, object]]:
    old_pool_a_cost = find_symbol_cost(
        symbol_cost_rows,
        "OLD_POOL_A_SYMBOL_LEVEL_FROM_CERTIFIED_TRADE_LEDGER",
        "VERIFIED_FEES_PLUS_10BPS_SLIPPAGE",
    )
    pool_b_cost = find_symbol_cost(
        symbol_cost_rows,
        "POOL_B_SYMBOL_LEVEL_FROM_HISTORY_LEDGER",
        "VERIFIED_FEES_PLUS_10BPS_SLIPPAGE",
    )

    return [
        {
            "final_execution_cost_blocker_status": FINAL_BLOCKER_STATUS,
            "previous_execution_cost_blocker_status": "CHILD_ORDER_EXECUTION_COST_PROOF_MISSING",
            "old_pool_a_symbol_level_ready": bool_value(symbol_ready, "old_pool_a_symbol_level_ready"),
            "pool_b_symbol_level_ready": bool_value(symbol_ready, "pool_b_symbol_level_ready"),
            "v0_8_symbol_level_ready": False,
            "v0_8_child_order_level": universal_ready.get(
                "child_order_level",
                symbol_ready.get("v0_8_child_order_level", "COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION"),
            ),
            "verified_fee_model_applied": bool_value(universal_ready, "verified_broker_fee_model_applied")
            and bool_value(symbol_ready, "verified_fee_model_applied"),
            "slippage_model_applied": bool_value(universal_ready, "slippage_model_applied"),
            "cost_reconciliation_status": universal_ready.get("cost_reconciliation_status", "UNKNOWN"),
            "old_pool_a_symbol_order_rows_10bps": old_pool_a_cost.get("order_rows", ""),
            "old_pool_a_symbol_total_cost_10bps": old_pool_a_cost.get("total_execution_cost", ""),
            "pool_b_symbol_order_rows_10bps": pool_b_cost.get("order_rows", ""),
            "pool_b_symbol_total_cost_10bps": pool_b_cost.get("total_execution_cost", ""),
            "v0_8_final_label_changed": False,
            "v0_8_final_label": final_lock.get("final_label", FINAL_LABEL) or FINAL_LABEL,
            "optional_conservative_label_if_updated": OPTIONAL_LABEL,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
            "exact_next_task": NEXT_TASK,
            "v0_8_blocker_clear_task": BLOCKER_CLEAR_TASK,
            "hard_warning": HARD_WARNING,
            "generated_at": datetime.now().replace(microsecond=0).isoformat(),
        }
    ]


def write_report(
    summary: Dict[str, object],
    component_status: List[Dict[str, object]],
    blocker_ledger: List[Dict[str, object]],
    performance_rows: List[Dict[str, str]],
) -> str:
    perf_cols = [
        "source_variant",
        "scenario",
        "gross_return_pct",
        "child_order_net_return_pct",
        "child_order_net_max_drawdown_pct",
        "cost_reconciliation_status",
        "promotion_status",
    ]
    component_cols = [
        "component",
        "proof_status",
        "child_order_level",
        "symbol_level_ready",
        "remaining_gap",
    ]
    blocker_cols = [
        "blocker_id",
        "new_status",
        "affected_scope",
        "what_improved",
        "what_is_missing",
        "required_resolution",
    ]

    report = f"""# V0.8 Execution-Cost Blocker Recertification

Research-only governance recertification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final execution-cost blocker status: `{summary["final_execution_cost_blocker_status"]}`
- V0.8 final label changed: `{summary["v0_8_final_label_changed"]}`
- V0.8 final label: `{summary["v0_8_final_label"]}`
- Optional conservative label if governance wording is later updated: `{summary["optional_conservative_label_if_updated"]}`
- Old Pool A symbol-level ready: `{summary["old_pool_a_symbol_level_ready"]}`
- Pool B symbol-level ready: `{summary["pool_b_symbol_level_ready"]}`
- V0.8 symbol-level ready: `{summary["v0_8_symbol_level_ready"]}`
- V0.8 child-order level: `{summary["v0_8_child_order_level"]}`
- Verified fee model applied: `{summary["verified_fee_model_applied"]}`
- Slippage model applied: `{summary["slippage_model_applied"]}`
- Cost reconciliation status: `{summary["cost_reconciliation_status"]}`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `{summary["exact_next_task"]}`

## What Improved
- Old Pool A certified replay trades now have symbol-level BUY/SELL child-order rows with verified broker fees and a 10 bps slippage scenario.
- Pool B history now has limited symbol-level BUY/SELL child-order rows with the same cost model.
- The universal cost ledger and symbol-level adapters now prove that the cost framework can handle true symbol-level rows for some components.

## What Is Still Missing
- V0.8 Simple Core still emits component-level derived order rows, not true symbol-level child orders.
- V0.8 Full/Low-Vol remains component-level derived and Low-Vol still has PIT/sector blockers.
- HMM is a regime/scaler context, not a direct order source.
- Pool B remains WATCH/governance blocked even though limited cost proof exists.

## Component Status
{markdown_table(component_status, component_cols)}

## V0.8 Cost-Adjusted Performance Evidence
{markdown_table(performance_rows, perf_cols)}

## Blocker Ledger
{markdown_table(blocker_ledger, blocker_cols)}

## Why V0.8 Is Still Not Promotable
The blocker is reduced, not cleared. Symbol-level cost proof exists for Old Pool A as a certified archive reference and for limited Pool B history, but V0.8 itself still consumes component proxy transitions. That means the aggregate V0.8 execution-cost proof is still not true symbol-level execution evidence.

## Recommended Next Task
Use `{summary["exact_next_task"]}` for the next research architecture step. If the goal is specifically to clear V0.8's execution-cost blocker, the required blocker-clear task is `{summary["v0_8_blocker_clear_task"]}`.

## Hard Warning
{HARD_WARNING}

Generated: {summary["generated_at"]}
"""
    return report


def main() -> None:
    GOVERNANCE_REPORTS.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    universal_ready = first_row(UNIVERSAL_GOVERNANCE)
    symbol_ready = first_row(SYMBOL_GOVERNANCE)
    final_lock = first_row(FINAL_LOCK)
    performance_rows = read_csv_rows(UNIVERSAL_PERFORMANCE)
    symbol_cost_rows = read_csv_rows(SYMBOL_COST_SUMMARY)

    summary_rows = create_summary(universal_ready, symbol_ready, final_lock, symbol_cost_rows)
    summary = summary_rows[0]
    component_status = create_component_status(symbol_ready)
    blocker_ledger = create_blocker_ledger()

    summary["combined_symbol_level_ledger_rows"] = count_csv_rows(COMBINED_SYMBOL_LEDGER)

    write_csv(SUMMARY_OUT, summary_rows, summary_rows[0].keys())
    write_csv(COMPONENT_STATUS_OUT, component_status, component_status[0].keys())
    write_csv(BLOCKER_LEDGER_OUT, blocker_ledger, blocker_ledger[0].keys())

    report = write_report(summary, component_status, blocker_ledger, performance_rows)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")

    print(f"Wrote {SUMMARY_OUT.relative_to(ROOT)}")
    print(f"Wrote {COMPONENT_STATUS_OUT.relative_to(ROOT)}")
    print(f"Wrote {BLOCKER_LEDGER_OUT.relative_to(ROOT)}")
    print(f"Wrote {REPORT_OUT.relative_to(ROOT)}")
    print(f"Wrote {DOC_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
