"""Read and reconcile Meta-Arena controlled-tuning eligibility.

This is a read-only classification layer. It does not import strategy code,
enumerate parameter grids, execute trials, tune candidates, or modify rules.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
ARENA = REPORTS / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"
SPEC = ARENA / "meta_arena_controlled_tuning_runner_spec"
GATE = ARENA / "meta_arena_standalone_benchmark_gate_runner"
REGISTRY = ARENA / "candidate_registry_refresh"
META_SPEC = ARENA / "meta_arena_optimizer_spec"
OUT_DIR = ARENA / "meta_arena_controlled_tuning_eligibility_reader"

INPUTS = {
    "tuning_spec_readiness": SPEC / "meta_arena_tuning_spec_readiness.csv",
    "spec_eligibility": SPEC / "meta_arena_tuning_candidate_eligibility.csv",
    "budget_policy": SPEC / "meta_arena_tuning_budget_policy.csv",
    "grid_policy": SPEC / "meta_arena_tuning_parameter_grid_policy.csv",
    "freeze_protocol": SPEC / "meta_arena_tuning_freeze_protocol.csv",
    "gate_readiness": GATE / "meta_arena_gate_readiness.csv",
    "gate_results": GATE / "meta_arena_gate_role_aware_results.csv",
    "refreshed_registry": REGISTRY / "arena_candidate_registry_refreshed.csv",
    "refreshed_priority": REGISTRY / "arena_candidate_priority_refreshed.csv",
    "role_protocol": META_SPEC / "meta_arena_role_permutation_protocol.csv",
    "macd_governance": ARENA / "macd_sma200_registration_recertification"
    / "macd_sma200_registration_candidate_status.csv",
    "supertrend_governance": ARENA / "supertrend_standalone_retention"
    / "supertrend_retention_candidate_status.csv",
    "pa52_governance": ARENA / "price_action_breakout_52w_prospective_oos_monitor"
    / "pa52_prospective_oos_monitor_readiness.csv",
    "v08_reference": REPORTS / "governance" / "v0_8_post_cost_performance_table.csv",
    "old_pool_a_reference": REPORTS / "pit_universe"
    / "old_pool_a_archived_sim_trace_report_summary.csv",
}

SOURCE_OUT = OUT_DIR / "meta_arena_tuning_eligibility_source_inventory.csv"
INPUT_OUT = OUT_DIR / "meta_arena_tuning_eligibility_input_candidates.csv"
ELIGIBLE_OUT = OUT_DIR / "meta_arena_tuning_eligible_candidates.csv"
ZERO_OUT = OUT_DIR / "meta_arena_tuning_zero_budget_candidates.csv"
BUDGET_OUT = OUT_DIR / "meta_arena_tuning_budget_assignments.csv"
MODES_OUT = OUT_DIR / "meta_arena_tuning_allowed_modes.csv"
BLOCKED_OUT = OUT_DIR / "meta_arena_tuning_blocked_reasons.csv"
READINESS_OUT = OUT_DIR / "meta_arena_tuning_eligibility_readiness.csv"
REPORT_OUT = OUT_DIR / "meta_arena_controlled_tuning_eligibility_reader_report.md"
DOSSIER_OUT = DOCS / "META_ARENA_CONTROLLED_TUNING_ELIGIBILITY_READER.md"

FINAL_LABEL = "META_ARENA_CONTROLLED_TUNING_ELIGIBILITY_READER_READY"
NEXT_TASK = "BUILD_META_ARENA_DRY_RUN_GRID_ENUMERATOR"
HARD_WARNING = (
    "Eligibility reader only. No strategy tuning, grid enumeration, optimizer "
    "trial, rule mutation, tiny paper, production routing, live trading, broker "
    "execution, or runtime mutation is authorized."
)

REQUIRED_FIELDS = [
    "strategy_id",
    "family",
    "current_status",
    "priority",
    "primary_role",
    "benchmark_gate_decision",
    "tuning_eligible",
    "tuning_class",
    "max_variants",
    "max_trials",
    "allowed_tuning_mode",
    "requires_adapter",
    "requires_ledger",
    "requires_cost_proof",
    "requires_oos_wf",
    "governance_blocked",
    "zero_budget_reason",
    "low_priority_retained",
    "role_candidate_only",
    "benchmark_underperformer_retained",
    "overfit_risk_starting_level",
    "next_required_task",
    "exact_next_task",
]

TUNING_CLASSES = {
    "P0_MEDIUM_BUDGET",
    "P1_SMALL_MEDIUM_BUDGET",
    "P2_SMALL_BUDGET",
    "ROLE_ONLY_MICRO_BUDGET",
    "DIAGNOSTIC_DRY_RUN_ONLY",
    "ZERO_BUDGET_BLOCKED",
    "ZERO_BUDGET_RETEST_LATER",
    "ZERO_BUDGET_ARCHIVE_REFERENCE",
}

ALLOWED_MODES = {
    "STANDALONE_PARAMETER_GRID",
    "ROLE_SPECIFIC_GRID",
    "EXIT_ONLY_GRID",
    "FILTER_ONLY_GRID",
    "SIZING_ONLY_GRID",
    "DIAGNOSTIC_DRY_RUN_ONLY",
    "NO_TUNING_ALLOWED",
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def text(value: Any, default: str = "") -> str:
    if value is None or pd.isna(value):
        return default
    return str(value)


def markdown_table(frame: pd.DataFrame, max_rows: int = 50) -> str:
    if frame.empty:
        return "_No rows._"
    view = frame.head(max_rows).fillna("")
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        values = [
            str(row[column]).replace("|", "/").replace("\n", " ")
            for column in view.columns
        ]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def validate_inputs(frames: dict[str, pd.DataFrame]) -> None:
    missing = [
        name for name, frame in frames.items()
        if not INPUTS[name].exists() or frame.empty
    ]
    if missing:
        raise RuntimeError(f"Required eligibility reader inputs missing: {missing}")
    spec = frames["tuning_spec_readiness"].iloc[0]
    gate = frames["gate_readiness"].iloc[0]
    if (
        not as_bool(spec["spec_created"])
        or spec["final_tuning_spec_label"]
        != "META_ARENA_CONTROLLED_TUNING_RUNNER_SPEC_READY"
        or int(spec["candidate_count"]) != 28
    ):
        raise RuntimeError("Controlled-tuning specification is not ready.")
    if (
        not as_bool(gate["runner_created"])
        or gate["final_gate_runner_label"]
        != "META_ARENA_STANDALONE_BENCHMARK_GATE_RUNNER_READY"
    ):
        raise RuntimeError("Standalone benchmark gate is not ready.")
    for name in ["spec_eligibility", "gate_results", "refreshed_registry"]:
        frame = frames[name]
        if len(frame) != 28 or frame["strategy_id"].nunique() != 28:
            raise RuntimeError(f"Candidate identity contract changed in {name}.")


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "source_name": name,
                "source_path": rel(path),
                "exists": path.exists(),
                "row_count": len(frames[name]),
                "usable": bool(path.exists() and not frames[name].empty),
                "read_only": True,
                "grid_enumerated": False,
                "trial_executed": False,
                "purpose": (
                    "PRIMARY_ELIGIBILITY_CONTRACT"
                    if name in {
                        "tuning_spec_readiness",
                        "spec_eligibility",
                        "budget_policy",
                    }
                    else (
                        "GATE_AND_REGISTRY_RECONCILIATION"
                        if name in {
                            "gate_readiness",
                            "gate_results",
                            "refreshed_registry",
                            "refreshed_priority",
                        }
                        else "GOVERNANCE_CONTEXT"
                    )
                ),
            }
            for name, path in INPUTS.items()
        ]
    )


def prerequisite_flags(row: dict[str, Any]) -> dict[str, bool]:
    status = text(row.get("current_status")).upper()
    cost = text(row.get("cost_status")).upper()
    oos = text(row.get("OOS_status")).upper()
    wf = text(row.get("WF_status")).upper()
    blockers = text(row.get("main_blockers")).upper()
    return {
        "requires_adapter": status in {
            "MISSING_REPORTS",
            "FUTURE_RESEARCH",
        } or "NO_STANDARDIZED_REPORT" in blockers,
        "requires_ledger": status == "NEEDS_LEDGER_ADAPTER"
        or "LEDGER" in blockers
        or "NO_STRATEGY_LEVEL_LEDGER" in blockers,
        "requires_cost_proof": (
            "MISSING" in cost
            or "NO_SYMBOL_LEVEL_COST_PROOF" in blockers
            or "AGGREGATE_COST_ONLY" in cost
        ),
        "requires_oos_wf": (
            status == "NEEDS_OOS_VALIDATION"
            or "MISSING" in oos
            or "MISSING" in wf
            or "NO_UNTOUCHED_OOS" in blockers
            or "NO_WALKFORWARD" in blockers
        ),
    }


def mode_for(primary_role: str, spec_mode: str, eligible: bool) -> str:
    if not eligible:
        return "NO_TUNING_ALLOWED"
    role = primary_role.upper()
    if spec_mode == "ROLE_SPECIFIC_ONLY":
        if role == "EXIT_OVERLAY":
            return "EXIT_ONLY_GRID"
        if role in {"CONFIRMATION_FILTER", "VETO_FILTER"}:
            return "FILTER_ONLY_GRID"
        if role == "SIZING_HELPER":
            return "SIZING_ONLY_GRID"
        return "ROLE_SPECIFIC_GRID"
    if role == "EXIT_OVERLAY" and spec_mode != "STANDALONE_BOUNDED":
        return "EXIT_ONLY_GRID"
    if role in {"CONFIRMATION_FILTER", "VETO_FILTER"} and spec_mode != "STANDALONE_BOUNDED":
        return "FILTER_ONLY_GRID"
    if role == "SIZING_HELPER" and spec_mode != "STANDALONE_BOUNDED":
        return "SIZING_ONLY_GRID"
    return "STANDALONE_PARAMETER_GRID"


def class_for(
    decision: str,
    priority: str,
    spec_mode: str,
    spec_allowed: bool,
) -> tuple[str, int, int, bool, str]:
    if decision == "ARCHIVE_REFERENCE_ONLY":
        return (
            "ZERO_BUDGET_ARCHIVE_REFERENCE",
            0,
            0,
            False,
            "ARCHIVE_OR_DIAGNOSTIC_REFERENCE_HAS_NO_TUNING_BUDGET",
        )
    if decision == "GOVERNANCE_BLOCKED" or decision == "REJECTED_INVALID":
        return (
            "ZERO_BUDGET_BLOCKED",
            0,
            0,
            False,
            "GOVERNANCE_OR_VALIDITY_BLOCKER_MUST_CLEAR_FIRST",
        )
    if decision == "RETEST_LATER" or not spec_allowed:
        return (
            "ZERO_BUDGET_RETEST_LATER",
            0,
            0,
            False,
            "FRESH_ADAPTER_LEDGER_COST_OR_OOS_WF_EVIDENCE_REQUIRED",
        )
    if decision == "ROLE_CANDIDATE_ONLY" or spec_mode == "ROLE_SPECIFIC_ONLY":
        return ("ROLE_ONLY_MICRO_BUDGET", 4, 8, True, "")
    if decision == "RETAIN_LOW_PRIORITY_UNDERPERFORMER" or priority == "P2":
        return ("P2_SMALL_BUDGET", 6, 12, True, "")
    if priority == "P0":
        return ("P0_MEDIUM_BUDGET", 20, 60, True, "")
    return ("P1_SMALL_MEDIUM_BUDGET", 12, 36, True, "")


def build_assignments(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    registry = frames["refreshed_registry"].set_index("strategy_id")
    gate = frames["gate_results"].set_index("strategy_id")
    spec = frames["spec_eligibility"].set_index("strategy_id")
    priority = frames["refreshed_priority"].set_index("strategy_id")
    identities = list(frames["refreshed_registry"]["strategy_id"])
    rows = []
    for strategy_id in identities:
        registry_row = registry.loc[strategy_id].to_dict()
        gate_row = gate.loc[strategy_id].to_dict()
        spec_row = spec.loc[strategy_id].to_dict()
        priority_value = text(priority.loc[strategy_id]["priority"])
        decision = text(gate_row["gate_decision"])
        spec_allowed = as_bool(spec_row["tuning_allowed"])
        tuning_class, max_variants, max_trials, tuning_eligible, zero_reason = (
            class_for(
                decision,
                priority_value,
                text(spec_row["tuning_mode"]),
                spec_allowed,
            )
        )
        flags = prerequisite_flags(registry_row)
        if any(flags.values()) and tuning_eligible:
            tuning_eligible = False
            tuning_class = "ZERO_BUDGET_RETEST_LATER"
            max_variants = 0
            max_trials = 0
            zero_reason = "MISSING_ADAPTER_LEDGER_COST_OR_OOS_WF_PREREQUISITE"
        allowed_mode = mode_for(
            text(gate_row["primary_role"]),
            text(spec_row["tuning_mode"]),
            tuning_eligible,
        )
        if tuning_class == "ZERO_BUDGET_ARCHIVE_REFERENCE":
            allowed_mode = "DIAGNOSTIC_DRY_RUN_ONLY"
        rows.append(
            {
                "strategy_id": strategy_id,
                "family": registry_row["family"],
                "current_status": registry_row["current_status"],
                "priority": priority_value,
                "primary_role": gate_row["primary_role"],
                "benchmark_gate_decision": decision,
                "tuning_eligible": tuning_eligible,
                "tuning_class": tuning_class,
                "max_variants": max_variants,
                "max_trials": max_trials,
                "allowed_tuning_mode": allowed_mode,
                **flags,
                "governance_blocked": decision == "GOVERNANCE_BLOCKED",
                "zero_budget_reason": zero_reason,
                "low_priority_retained": decision
                == "RETAIN_LOW_PRIORITY_UNDERPERFORMER",
                "role_candidate_only": decision == "ROLE_CANDIDATE_ONLY",
                "benchmark_underperformer_retained": as_bool(
                    gate_row["underperforms_current_champion"]
                )
                and not as_bool(gate_row["rejected_invalid"]),
                "overfit_risk_starting_level": gate_row["overfit_risk"],
                "next_required_task": registry_row["next_required_task"],
                "exact_next_task": (
                    gate_row["exact_next_task"]
                    if not tuning_eligible
                    else NEXT_TASK
                ),
                "candidate_deleted": False,
                "grid_enumerated": False,
                "trial_executed": False,
                "strategy_rules_mutable": False,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
            }
        )
    result = pd.DataFrame(rows)
    if list(result.columns[: len(REQUIRED_FIELDS)]) != REQUIRED_FIELDS:
        raise RuntimeError("Eligibility reader required-field order mismatch.")
    return result


def allowed_modes(assignments: pd.DataFrame) -> pd.DataFrame:
    descriptions = {
        "STANDALONE_PARAMETER_GRID": "Bounded predeclared standalone parameters only.",
        "ROLE_SPECIFIC_GRID": "Bounded parameters intrinsic to the declared causal role.",
        "EXIT_ONLY_GRID": "Exit-rule parameters only; entries remain frozen.",
        "FILTER_ONLY_GRID": "Confirmation/veto parameters only; base strategy remains frozen.",
        "SIZING_ONLY_GRID": "Predeclared size multipliers only; alpha rules remain frozen.",
        "DIAGNOSTIC_DRY_RUN_ONLY": "Schema/manifest inspection only; zero variants and zero trials.",
        "NO_TUNING_ALLOWED": "No grid, enumeration, or trial permitted.",
    }
    counts = assignments["allowed_tuning_mode"].value_counts()
    return pd.DataFrame(
        [
            {
                "allowed_tuning_mode": mode,
                "definition": descriptions[mode],
                "candidate_count": int(counts.get(mode, 0)),
                "executes_grid_now": False,
                "mutates_strategy_rules": False,
            }
            for mode in sorted(ALLOWED_MODES)
        ]
    )


def blocked_reasons(assignments: pd.DataFrame) -> pd.DataFrame:
    rows = []
    zero = assignments[~assignments["tuning_eligible"].map(as_bool)]
    for row in zero.to_dict("records"):
        prerequisites = [
            key
            for key in [
                "requires_adapter",
                "requires_ledger",
                "requires_cost_proof",
                "requires_oos_wf",
            ]
            if as_bool(row[key])
        ]
        rows.append(
            {
                "strategy_id": row["strategy_id"],
                "tuning_class": row["tuning_class"],
                "benchmark_gate_decision": row["benchmark_gate_decision"],
                "zero_budget_reason": row["zero_budget_reason"],
                "missing_prerequisites": ";".join(prerequisites),
                "governance_blocked": row["governance_blocked"],
                "evidence_refresh_task": row["exact_next_task"],
                "candidate_retained": True,
            }
        )
    return pd.DataFrame(rows)


def readiness(assignments: pd.DataFrame, generated_at: str) -> pd.DataFrame:
    eligible = assignments[assignments["tuning_eligible"].map(as_bool)]
    zero = assignments[~assignments["tuning_eligible"].map(as_bool)]
    counts = assignments["tuning_class"].value_counts()
    return pd.DataFrame(
        [
            {
                "reader_created": True,
                "candidate_count": len(assignments),
                "tuning_eligible_count": len(eligible),
                "zero_budget_count": len(zero),
                "p0_budget_count": int(counts.get("P0_MEDIUM_BUDGET", 0)),
                "p1_budget_count": int(
                    counts.get("P1_SMALL_MEDIUM_BUDGET", 0)
                ),
                "p2_budget_count": int(counts.get("P2_SMALL_BUDGET", 0)),
                "role_only_budget_count": int(
                    counts.get("ROLE_ONLY_MICRO_BUDGET", 0)
                ),
                "diagnostic_only_count": int(
                    counts.get("ZERO_BUDGET_ARCHIVE_REFERENCE", 0)
                ),
                "low_priority_retention_supported": True,
                "benchmark_underperformance_deletes_candidate": False,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_eligibility_reader_label": FINAL_LABEL,
                "exact_next_task": NEXT_TASK,
                "generated_at": generated_at,
            }
        ]
    )


def render_report(
    inventory: pd.DataFrame,
    assignments: pd.DataFrame,
    eligible: pd.DataFrame,
    zero: pd.DataFrame,
    budgets: pd.DataFrame,
    modes: pd.DataFrame,
    blocked: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    return f"""# Meta-Arena Controlled Tuning Eligibility Reader

## Executive verdict

The v0.2.1 reader reconciled all {len(assignments)} candidates against the
benchmark gate and controlled-tuning specification. It did not enumerate a
grid, run a trial, or modify a strategy.

Final label: `{FINAL_LABEL}`

## Budget distribution

{markdown_table(ready)}

## Eligible candidates

{markdown_table(eligible, 40)}

## Zero-budget candidates

{markdown_table(zero, 40)}

Zero-budget candidates are retained. Governance-blocked and evidence-incomplete
records must clear their prerequisites; archive/diagnostic references may only
be inspected through a zero-trial diagnostic dry run.

## All budget assignments

{markdown_table(budgets, 40)}

## Allowed modes

{markdown_table(modes)}

## Blocked reasons

{markdown_table(blocked, 40)}

## Reader rules

- P0 receives at most 20 variants / 60 trials.
- P1 receives at most 12 variants / 36 trials.
- P2 retained receives at most 6 variants / 12 trials.
- Role-only receives at most 4 variants / 8 trials.
- Missing adapter, ledger, cost proof, or OOS/WF evidence forces zero budget.
- Diagnostic references have zero variants/trials.
- Benchmark underperformance never deletes a reproducible candidate.
- Every row remains promotion/tiny-paper/production/live blocked.

## Source inventory

{markdown_table(inventory)}

## Exact next task

`{NEXT_TASK}`

The dry-run enumerator may validate finite grid manifests and refuse oversized
grids. It must not execute backtests or trials.

## Hard warning

**{HARD_WARNING}**
"""


def render_dossier(
    assignments: pd.DataFrame,
    eligible: pd.DataFrame,
    zero: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    return f"""# Meta-Arena Controlled Tuning Eligibility Reader

## Verdict

`{FINAL_LABEL}`

This reader assigns budgets and modes only. It does not tune.

## Readiness

{markdown_table(ready)}

## Eligible candidates

{markdown_table(eligible, 40)}

## Zero-budget retained candidates

{markdown_table(zero, 40)}

## Full classification

{markdown_table(assignments, 40)}

Underperformers remain stored as eligible small-budget, role-only, diagnostic,
or retest-later candidates according to their evidence.

## Exact next task

`{NEXT_TASK}`

## Hard warning

**{HARD_WARNING}**
"""


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    frames = {name: read_csv(path) for name, path in INPUTS.items()}
    validate_inputs(frames)
    generated_at = datetime.now().replace(microsecond=0).isoformat()

    inventory = source_inventory(frames)
    assignments = build_assignments(frames)
    eligible = assignments[assignments["tuning_eligible"].map(as_bool)].copy()
    zero = assignments[~assignments["tuning_eligible"].map(as_bool)].copy()
    budgets = assignments[
        [
            "strategy_id",
            "priority",
            "tuning_class",
            "max_variants",
            "max_trials",
            "allowed_tuning_mode",
            "tuning_eligible",
            "overfit_risk_starting_level",
        ]
    ].copy()
    modes = allowed_modes(assignments)
    blocked = blocked_reasons(assignments)
    ready = readiness(assignments, generated_at)
    report = render_report(
        inventory,
        assignments,
        eligible,
        zero,
        budgets,
        modes,
        blocked,
        ready,
    )
    dossier = render_dossier(assignments, eligible, zero, ready)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    outputs = [
        (SOURCE_OUT, inventory),
        (INPUT_OUT, assignments),
        (ELIGIBLE_OUT, eligible),
        (ZERO_OUT, zero),
        (BUDGET_OUT, budgets),
        (MODES_OUT, modes),
        (BLOCKED_OUT, blocked),
        (READINESS_OUT, ready),
    ]
    for path, frame in outputs:
        frame.to_csv(path, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOSSIER_OUT.write_text(dossier, encoding="utf-8")

    expected = [path for path, _ in outputs] + [REPORT_OUT]
    if len(expected) != 9 or any(
        not path.exists() or path.stat().st_size == 0 for path in expected
    ):
        raise RuntimeError("The nine required eligibility reader artifacts were not created.")
    if len(assignments) != 28 or assignments["strategy_id"].nunique() != 28:
        raise RuntimeError("Candidate identity/count contract changed.")
    if not set(assignments["tuning_class"]).issubset(TUNING_CLASSES):
        raise RuntimeError("Undefined tuning class assigned.")
    if not set(assignments["allowed_tuning_mode"]).issubset(ALLOWED_MODES):
        raise RuntimeError("Undefined tuning mode assigned.")
    if not (
        assignments["tuning_eligible"].map(as_bool)
        == (
            (assignments["max_variants"] > 0)
            & (assignments["max_trials"] > 0)
        )
    ).all():
        raise RuntimeError("Eligibility and budget values do not reconcile.")
    if assignments["candidate_deleted"].map(as_bool).any():
        raise RuntimeError("Eligibility reader unexpectedly deleted a candidate.")
    diagnostic = assignments["tuning_class"].eq(
        "ZERO_BUDGET_ARCHIVE_REFERENCE"
    )
    if not assignments.loc[
        diagnostic, "allowed_tuning_mode"
    ].eq("DIAGNOSTIC_DRY_RUN_ONLY").all():
        raise RuntimeError("Diagnostic reference mode mismatch.")
    for permission in [
        "promotion_eligible",
        "tiny_paper_allowed",
        "production_allowed",
        "live_router_allowed",
    ]:
        if assignments[permission].map(as_bool).any():
            raise RuntimeError(f"Forbidden permission enabled: {permission}")

    print(ready.to_csv(index=False).strip())
    print()
    print(eligible.to_csv(index=False).strip())
    print()
    print(zero.to_csv(index=False).strip())
    print()
    print(budgets.to_csv(index=False).strip())
    print()
    print(modes.to_csv(index=False).strip())
    print()
    print(blocked.to_csv(index=False).strip())
    print()
    print(report)
    print()
    print(dossier)


if __name__ == "__main__":
    main()
