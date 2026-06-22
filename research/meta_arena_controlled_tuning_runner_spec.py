"""Generate the research-only Meta-Arena Controlled Tuning Runner spec.

This module defines eligibility, budgets, grids, data splits, freeze rules,
penalties, reporting, blockers, and a future roadmap. It does not import
strategy implementations, enumerate grids, run trials, select parameters, or
mutate any candidate rule.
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
META_SPEC = ARENA / "meta_arena_optimizer_spec"
GATE = ARENA / "meta_arena_standalone_benchmark_gate_runner"
REGISTRY = ARENA / "candidate_registry_refresh"
OUT_DIR = ARENA / "meta_arena_controlled_tuning_runner_spec"

INPUTS = {
    "meta_spec_readiness": META_SPEC / "meta_arena_spec_readiness.csv",
    "meta_tuning_protocol": META_SPEC / "meta_arena_tuning_protocol.csv",
    "meta_overfit_controls": META_SPEC / "meta_arena_overfit_risk_controls.csv",
    "meta_lifecycle": META_SPEC / "meta_arena_candidate_lifecycle.csv",
    "gate_readiness": GATE / "meta_arena_gate_readiness.csv",
    "gate_results": GATE / "meta_arena_gate_role_aware_results.csv",
    "gate_rank_ready": GATE / "meta_arena_gate_rank_ready_candidates.csv",
    "gate_watch": GATE / "meta_arena_gate_watch_alternates.csv",
    "gate_low_priority": GATE / "meta_arena_gate_low_priority_retained.csv",
    "gate_role_only": GATE / "meta_arena_gate_role_candidate_only.csv",
    "gate_blocked": GATE / "meta_arena_gate_governance_blocked.csv",
    "gate_retest": GATE / "meta_arena_gate_retest_later.csv",
    "refreshed_priority": REGISTRY / "arena_candidate_priority_refreshed.csv",
    "refreshed_registry": REGISTRY / "arena_candidate_registry_refreshed.csv",
    "pa52_governance": ARENA / "price_action_breakout_52w_prospective_oos_monitor"
    / "pa52_prospective_oos_monitor_readiness.csv",
    "supertrend_governance": ARENA / "supertrend_standalone_retention"
    / "supertrend_retention_recertification_summary.csv",
    "macd_governance": ARENA / "macd_sma200_registration_recertification"
    / "macd_sma200_registration_recertification_summary.csv",
    "v08_reference": REPORTS / "governance" / "v0_8_post_cost_performance_table.csv",
    "old_pool_a_reference": REPORTS / "pit_universe"
    / "old_pool_a_archived_sim_trace_report_summary.csv",
}

SOURCE_OUT = OUT_DIR / "meta_arena_tuning_source_inventory.csv"
ELIGIBILITY_OUT = OUT_DIR / "meta_arena_tuning_candidate_eligibility.csv"
BUDGET_OUT = OUT_DIR / "meta_arena_tuning_budget_policy.csv"
GRID_OUT = OUT_DIR / "meta_arena_tuning_parameter_grid_policy.csv"
SPLIT_OUT = OUT_DIR / "meta_arena_tuning_train_validation_oos_protocol.csv"
FREEZE_OUT = OUT_DIR / "meta_arena_tuning_freeze_protocol.csv"
OVERFIT_OUT = OUT_DIR / "meta_arena_tuning_overfit_penalty_policy.csv"
TRIAL_OUT = OUT_DIR / "meta_arena_tuning_trial_reporting_policy.csv"
LOW_PRIORITY_OUT = OUT_DIR / "meta_arena_tuning_low_priority_candidate_policy.csv"
BLOCKERS_OUT = OUT_DIR / "meta_arena_tuning_promotion_blockers.csv"
ROADMAP_OUT = OUT_DIR / "meta_arena_tuning_runner_roadmap.csv"
READINESS_OUT = OUT_DIR / "meta_arena_tuning_spec_readiness.csv"
REPORT_OUT = OUT_DIR / "meta_arena_controlled_tuning_runner_spec_report.md"
DOSSIER_OUT = DOCS / "META_ARENA_CONTROLLED_TUNING_RUNNER_SPEC.md"

FINAL_LABEL = "META_ARENA_CONTROLLED_TUNING_RUNNER_SPEC_READY"
NEXT_TASK = "BUILD_META_ARENA_CONTROLLED_TUNING_ELIGIBILITY_READER"
HARD_WARNING = (
    "Specification only. No tuning, grid enumeration, candidate-rule mutation, "
    "tiny paper, production routing, live trading, broker execution, or runtime "
    "mutation is authorized."
)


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
        raise RuntimeError(f"Required controlled-tuning spec inputs missing: {missing}")
    gate = frames["gate_readiness"].iloc[0]
    spec = frames["meta_spec_readiness"].iloc[0]
    if (
        not as_bool(gate["runner_created"])
        or gate["final_gate_runner_label"]
        != "META_ARENA_STANDALONE_BENCHMARK_GATE_RUNNER_READY"
        or int(gate["candidate_count"]) != 28
        or int(gate["rejected_invalid_count"]) != 0
    ):
        raise RuntimeError("Standalone benchmark gate is not ready.")
    if (
        not as_bool(spec["spec_created"])
        or spec["final_meta_arena_spec_label"]
        != "META_ARENA_OPTIMIZER_SPEC_READY_LOW_PRIORITY_RETENTION_INCLUDED"
    ):
        raise RuntimeError("Parent Meta-Arena specification is not ready.")
    results = frames["gate_results"]
    if len(results) != 28 or results["strategy_id"].nunique() != 28:
        raise RuntimeError("Gate candidate identity contract changed.")


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for name, path in INPUTS.items():
        rows.append(
            {
                "source_name": name,
                "source_path": rel(path),
                "exists": path.exists(),
                "row_count": len(frames[name]),
                "usable": bool(path.exists() and not frames[name].empty),
                "read_only": True,
                "execution_used": False,
                "purpose": (
                    "ELIGIBILITY_AND_BUDGET"
                    if name.startswith("gate_") or name.startswith("refreshed_")
                    else (
                        "PARENT_POLICY"
                        if name.startswith("meta_")
                        else "GOVERNANCE_OR_BENCHMARK_CONTEXT"
                    )
                ),
            }
        )
    return pd.DataFrame(rows)


def budget_policy() -> pd.DataFrame:
    rows = [
        ("P0_MEDIUM", "P0", "RANK_READY_OR_WATCH", 20, 3, 60, "WARN_AT_30_MIN_PER_CANDIDATE", 2.0, 4.0),
        ("P1_MEDIUM_SMALL", "P1", "RANK_READY_OR_WATCH", 12, 3, 36, "WARN_AT_20_MIN_PER_CANDIDATE", 2.5, 4.5),
        ("P2_SMALL", "P2", "LOW_PRIORITY_RETAINED", 6, 2, 12, "WARN_AT_10_MIN_PER_CANDIDATE", 3.0, 5.0),
        ("ROLE_ONLY_SMALL", "ANY", "ROLE_CANDIDATE_ONLY", 4, 2, 8, "WARN_AT_10_MIN_PER_ROLE", 3.0, 5.0),
        ("RETEST_ZERO", "ANY", "RETEST_LATER", 0, 0, 0, "NO_RUN_ALLOWED", 0.0, 0.0),
        ("P3_DIAGNOSTIC", "P3", "ARCHIVE_OR_REFERENCE", 0, 0, 0, "DIAGNOSTIC_ONLY", 0.0, 0.0),
        ("BLOCKED_ZERO", "BLOCKED", "GOVERNANCE_BLOCKED_OR_INVALID", 0, 0, 0, "NO_RUN_ALLOWED", 0.0, 0.0),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "budget_class",
            "priority",
            "eligible_state",
            "max_variants",
            "max_parameters",
            "max_total_trials",
            "max_runtime_warning",
            "parameter_count_penalty_points_each_above_two",
            "multiple_comparison_penalty_points_per_budget_multiple",
        ],
    ).assign(
        hard_budget=True,
        override_requires_new_governance_spec=True,
        runner_implemented=False,
    )


def eligibility(
    gate_results: pd.DataFrame, priority: pd.DataFrame
) -> pd.DataFrame:
    priorities = dict(zip(priority["strategy_id"], priority["priority"]))
    rows = []
    for row in gate_results.to_dict("records"):
        decision = text(row["gate_decision"])
        strategy_id = text(row["strategy_id"])
        priority_value = priorities.get(strategy_id, "P2")
        if decision == "PASS_RANK_READY_SHADOW":
            tuning_allowed = True
            mode = "STANDALONE_BOUNDED"
            budget = "P0_MEDIUM" if priority_value == "P0" else "P1_MEDIUM_SMALL"
            reason = "Rank-ready evidence permits bounded train/validation tuning."
            refresh_required = False
        elif decision in {
            "PASS_WATCH_ALTERNATE",
            "PASS_LOW_DD_OR_DIVERSIFICATION",
        }:
            tuning_allowed = True
            mode = "STANDALONE_OR_ROLE_BOUNDED"
            budget = "P0_MEDIUM" if priority_value == "P0" else "P1_MEDIUM_SMALL"
            reason = "WATCH/defensive evidence permits bounded tuning with caveat retention."
            refresh_required = False
        elif decision == "RETAIN_LOW_PRIORITY_UNDERPERFORMER":
            tuning_allowed = True
            mode = "LOW_PRIORITY_SMALL_BUDGET"
            budget = "P2_SMALL"
            reason = "Underperformance does not delete; only a small evidence-building budget is allowed."
            refresh_required = False
        elif decision == "ROLE_CANDIDATE_ONLY":
            tuning_allowed = True
            mode = "ROLE_SPECIFIC_ONLY"
            budget = "ROLE_ONLY_SMALL"
            reason = "Only parameters intrinsic to the predeclared role hypothesis may vary."
            refresh_required = False
        elif decision == "RETEST_LATER":
            tuning_allowed = False
            mode = "EVIDENCE_REFRESH_REQUIRED"
            budget = "RETEST_ZERO"
            reason = "No tuning until adapter, ledger, OOS/WF, or role evidence is refreshed."
            refresh_required = True
        elif decision == "ARCHIVE_REFERENCE_ONLY":
            tuning_allowed = False
            mode = "DIAGNOSTIC_ONLY"
            budget = "P3_DIAGNOSTIC"
            reason = "Reference may be read but not tuned."
            refresh_required = False
        else:
            tuning_allowed = False
            mode = "BLOCKED"
            budget = "BLOCKED_ZERO"
            reason = "Governance/validity blocker must be repaired before tuning."
            refresh_required = True
        rows.append(
            {
                "strategy_id": strategy_id,
                "family": row["family"],
                "candidate_label": row["candidate_label"],
                "gate_decision": decision,
                "priority": priority_value,
                "primary_role": row["primary_role"],
                "tuning_allowed": tuning_allowed,
                "tuning_mode": mode,
                "budget_class": budget,
                "eligibility_reason": reason,
                "evidence_refresh_required": refresh_required,
                "current_overfit_risk": row["overfit_risk"],
                "main_caveats": row["main_caveats"],
                "exact_prerequisite_task": row["exact_next_task"]
                if refresh_required
                else "NONE_BEFORE_SPEC_READER",
                "strategy_rules_mutable": False,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
            }
        )
    return pd.DataFrame(rows)


def parameter_grid_policy() -> pd.DataFrame:
    rows = [
        (1, "PREDEFINED_GRID_ONLY", "Grid values and parameter names are written before any train result.", "BLOCK undeclared values."),
        (2, "NO_OPEN_ENDED_OPTIMIZER", "No Bayesian, evolutionary, gradient, adaptive, or unbounded search in v0.x.", "BLOCK unsupported search method."),
        (3, "NO_FULL_SAMPLE_SELECTION", "Full sample may describe but cannot select a winner.", "BLOCK winner lineage."),
        (4, "NO_DYNAMIC_GRID_MUTATION", "Results cannot cause same-run grid expansion or narrowing.", "NEW_VERSION required."),
        (5, "GRID_MANIFEST_BEFORE_RUN", "Hash/log candidate id, role, parameters, values, trial count, data cutoffs, costs, and fills.", "BLOCK if manifest missing."),
        (6, "REPORT_ALL_ATTEMPTS", "Every successful, failed, skipped, and invalid trial is retained.", "BLOCK readiness on winner-only reporting."),
        (7, "PARAMETER_SEMANTICS_FIXED", "Parameter meaning and strategy causality cannot change inside tuning.", "New adapter required for rule mutation."),
        (8, "EXECUTION_ASSUMPTIONS_FIXED", "Fill, fees, slippage, sizing, capital, and capacity are grid-external unless explicitly governed.", "BLOCK winner-specific assumptions."),
        (9, "CATEGORICAL_ROLE_GRID", "Role candidates may tune only predeclared role settings, not standalone strategy rules.", "BLOCK role-scope escape."),
        (10, "BUDGET_PRECHECK", "Cartesian grid size must fit max_variants and max_total_trials before execution.", "REFUSE run if oversized."),
    ]
    return pd.DataFrame(
        rows,
        columns=["rule_order", "policy_id", "policy_rule", "violation_effect"],
    ).assign(grid_execution_currently_allowed=False)


def split_protocol() -> pd.DataFrame:
    rows = [
        ("TRAIN", "Earliest eligible chronological segment.", "Fit/select only inside predefined grid.", "No OOS/validation observation."),
        ("VALIDATION", "Chronological segment after train.", "Select finalist using role-aware score and penalties.", "No grid mutation."),
        ("FREEZE_BOUNDARY", "Timestamp after finalist selection.", "Freeze config, data cutoff, benchmark, role, fills, costs, universe.", "Required before OOS."),
        ("UNTOUCHED_OOS", "Chronological segment strictly after freeze cutoff.", "Evaluate once for certification lineage.", "No same-lineage retuning."),
        ("WALK_FORWARD", "Fixed config across rolling/expanding test windows.", "Measure temporal stability after freeze.", "No per-window selection."),
        ("PROSPECTIVE_MONITOR", "Fresh observations after final research freeze.", "Track trades/days/months/regime events.", "Required before champion upgrade."),
    ]
    return pd.DataFrame(
        rows,
        columns=["stage", "window_definition", "allowed_use", "prohibited_use"],
    ).assign(
        chronological_only=True,
        random_time_split_allowed=False,
        minimum_exact_dates_defined_by_candidate_contract=True,
    )


def freeze_protocol() -> pd.DataFrame:
    rows = [
        (1, "FREEZE_CONFIG_ID", "Stable id linking candidate, role, grid manifest, and selected trial."),
        (2, "FREEZE_PARAMETER_SET", "Exact parameter names, values, count, and defaults."),
        (3, "FREEZE_DATA_CUTOFF", "Last date visible during train/validation selection."),
        (4, "FREEZE_BENCHMARK_REFERENCES", "Benchmark ids, versions, periods, and capital conventions."),
        (5, "FREEZE_ROLE_HYPOTHESIS", "Standalone/filter/veto/exit/sizing/regime/sleeve role and causal contract."),
        (6, "FREEZE_EXECUTION_CONTRACT", "Fill, costs, slippage, sizing, capital, exposure, and capacity."),
        (7, "FREEZE_UNIVERSE_AND_PIT", "Universe snapshot, PIT status, corporate-action status, and source lineage."),
        (8, "FREEZE_SELECTION_SCORE", "Validation score, penalties, tie-breaks, and runner version."),
        (9, "OOS_RUN_ONCE", "Evaluate untouched OOS without changing the frozen record."),
        (10, "OOS_FAILURE_NEW_LINEAGE", "Failure cannot be fixed in the same run; new hypothesis/version/freeze required."),
    ]
    return pd.DataFrame(
        rows, columns=["freeze_order", "freeze_field", "required_content"]
    ).assign(required=True, mutable_after_freeze=False)


def overfit_penalty_policy() -> pd.DataFrame:
    rows = [
        ("PARAMETER_COUNT", "0 for <=2; 2.5 points per parameter above 2; hard review at 4; default block above 5.", "Complexity"),
        ("GRID_SIZE", "0 within half-budget; 3 points above half; 8 points at full budget.", "Search breadth"),
        ("TOTAL_TRIALS", "2 points per complete budget multiple including folds/seeds/roles.", "Multiple comparisons"),
        ("NARROW_WINNING_MARGIN", "5 points when finalist beats runner-up by <5% of score scale.", "Selection fragility"),
        ("UNSTABLE_OOS_WF", "5 WATCH; 15 BLOCK; no champion upgrade on BLOCK.", "Temporal instability"),
        ("CONCENTRATION", "5 WATCH; 15 BLOCK based on predeclared symbol/trade/year thresholds.", "Dependency risk"),
        ("FILL_COST_SENSITIVITY", "5 WATCH; 15 BLOCK when edge fails realistic alternate fill/cost.", "Execution fragility"),
        ("SINGLE_WINDOW_SURVIVAL", "10 points when winner is profitable in only one validation/OOS window.", "Window dependence"),
        ("TOP_TRADE_DEPENDENCY", "5 WATCH; 15 BLOCK when top-trade removal destroys edge.", "Tail dependency"),
        ("PIT_OR_DATA_CAVEAT", "5 partial; 15 blocking PIT/corporate-action gap.", "Data governance"),
    ]
    return pd.DataFrame(
        rows,
        columns=["penalty_id", "penalty_rule", "risk_dimension"],
    ).assign(
        penalty_applied_before_finalist_selection=True,
        missing_evidence_treatment="MAX_RELEVANT_PENALTY",
    )


def trial_reporting_policy() -> pd.DataFrame:
    fields = [
        ("trial_id", "Stable unique trial identity."),
        ("candidate_id", "Strategy and family identity."),
        ("role_id", "Standalone or predeclared role."),
        ("grid_manifest_id", "Pre-run immutable grid reference."),
        ("parameter_set", "All names and values, including defaults."),
        ("parameter_count", "Number of tuned degrees of freedom."),
        ("trial_status", "SUCCESS/FAILED/SKIPPED/INVALID/BUDGET_BLOCKED."),
        ("train_performance", "Costed train metrics."),
        ("validation_performance", "Costed validation metrics."),
        ("oos_performance", "Untouched OOS metrics after freeze."),
        ("walkforward_performance", "Fixed-config WF metrics."),
        ("stress_performance", "Slippage/removal/fill/concentration stresses."),
        ("overfit_risk_score", "Total and component penalties."),
        ("rejection_reason", "Exact gate or failure explanation."),
        ("freeze_id", "Finalist freeze reference or blank."),
        ("data_cutoffs", "Train/validation/OOS boundaries."),
        ("execution_contract", "Costs, fills, sizing, capital, and capacity."),
    ]
    return pd.DataFrame(
        [
            {
                "field_order": index,
                "required_field": field,
                "definition": definition,
                "required_for_every_attempt": field not in {
                    "oos_performance", "walkforward_performance",
                    "stress_performance", "freeze_id",
                },
                "winner_only_field": False,
            }
            for index, (field, definition) in enumerate(fields, 1)
        ]
    ).assign(full_trial_reporting_required=True)


def low_priority_policy() -> pd.DataFrame:
    rows = [
        ("UNDERPERFORMER_RETAINED", "P2_SMALL", "Standalone or role-specific bounded grid.", "Never delete for benchmark underperformance."),
        ("ROLE_ONLY", "ROLE_ONLY_SMALL", "Tune only predeclared causal role settings.", "No standalone-rule expansion."),
        ("WATCH_WITH_WEAK_OOS_WF", "P2_SMALL", "Evidence-building search only after freezeable contract.", "Cannot receive P0/P1 budget."),
        ("GRADUATION", "NEXT_PRIORITY_AFTER_RECERTIFICATION", "Improve OOS/WF/stress without leakage or budget breach.", "Separate registry/gate recertification required."),
        ("FAILED_SMALL_BUDGET", "ZERO_UNTIL_NEW_HYPOTHESIS", "Retain result and failure reason.", "No immediate larger budget."),
        ("BENCHMARK_UNDERPERFORMANCE", "NO_DELETION", "Priority demotion or role reassignment.", "Candidate identity and trials remain stored."),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "candidate_condition", "allowed_budget", "allowed_scope",
            "governance_rule",
        ],
    ).assign(
        candidate_deleted=False,
        large_budget_allowed=False,
        promotion_from_tuning_allowed=False,
    )


def promotion_blockers() -> pd.DataFrame:
    blockers = [
        ("TUNING_RESULT_NOT_AUTHORIZATION", "A tuned winner remains research-only."),
        ("UNTOUCHED_OOS_REQUIRED", "No promotion without frozen untouched OOS."),
        ("WALK_FORWARD_REQUIRED", "Fixed-config WF stability must pass separate governance."),
        ("STRESS_AND_FILL_REQUIRED", "Cost/fill/stress survival must be recertified."),
        ("PIT_CORPORATE_ACTION_REQUIRED", "Blocking PIT/corporate-action gaps must clear."),
        ("PROSPECTIVE_MONITOR_REQUIRED", "Finalists need post-freeze fresh evidence."),
        ("FULL_TRIAL_LEDGER_REQUIRED", "All attempted trials and failures must be published."),
        ("OVERFIT_RISK_REVIEW_REQUIRED", "Penalty score and search budget require audit."),
        ("SEPARATE_PROMOTION_RECERTIFICATION", "Only a later explicit governance task may alter permissions."),
    ]
    return pd.DataFrame(
        [
            {
                "blocker_id": blocker_id,
                "blocker_rule": rule,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
            }
            for blocker_id, rule in blockers
        ]
    )


def roadmap() -> pd.DataFrame:
    rows = [
        ("v0.1", "SPEC_ONLY", "Current policies and schemas only.", "READY", NEXT_TASK),
        ("v0.2", "CANDIDATE_ELIGIBILITY_READER", "Read and validate eligibility/budget classes; no grid execution.", "NEXT", "BUILD_META_ARENA_DRY_RUN_GRID_ENUMERATOR"),
        ("v0.3", "DRY_RUN_GRID_ENUMERATOR", "Enumerate and refuse oversized grids without backtesting.", "FUTURE", "BUILD_META_ARENA_CONTROLLED_TUNING_EXECUTION_RUNNER"),
        ("v0.4", "CONTROLLED_TUNING_EXECUTION_RUNNER", "Execute bounded train/validation trials with full ledger.", "FUTURE", "BUILD_META_ARENA_FREEZE_AND_OOS_EVALUATOR"),
        ("v0.5", "FREEZE_AND_OOS_EVALUATOR", "Freeze finalists and run untouched OOS/WF/stress.", "FUTURE", "BUILD_META_ARENA_TUNING_DASHBOARD_PANEL"),
        ("v0.6", "DASHBOARD_PANEL", "Read-only budgets, trials, penalties, freezes, and blockers.", "FUTURE", "BUILD_META_ARENA_TUNING_PROSPECTIVE_MONITOR"),
        ("v0.7", "PROSPECTIVE_MONITOR_INTEGRATION", "Track fresh post-freeze finalist evidence.", "FUTURE", "RECERTIFY_META_ARENA_CONTROLLED_TUNING"),
    ]
    return pd.DataFrame(
        rows,
        columns=["version", "phase", "scope", "status", "exit_next_task"],
    ).assign(
        tuning_executed=False,
        live_trading_allowed=False,
    )


def readiness(candidate_count: int, generated_at: str) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "spec_created": True,
                "candidate_count": candidate_count,
                "tuning_eligibility_defined": True,
                "priority_budget_policy_defined": True,
                "parameter_grid_policy_defined": True,
                "train_validation_oos_defined": True,
                "freeze_protocol_defined": True,
                "overfit_penalty_defined": True,
                "low_priority_retention_supported": True,
                "full_trial_reporting_required": True,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_tuning_spec_label": FINAL_LABEL,
                "exact_next_task": NEXT_TASK,
                "generated_at": generated_at,
            }
        ]
    )


def render_report(
    inventory: pd.DataFrame,
    eligible: pd.DataFrame,
    budgets: pd.DataFrame,
    grids: pd.DataFrame,
    splits: pd.DataFrame,
    freezes: pd.DataFrame,
    penalties: pd.DataFrame,
    trials: pd.DataFrame,
    low_priority: pd.DataFrame,
    blockers: pd.DataFrame,
    runner_roadmap: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    counts = eligible.groupby(["tuning_allowed", "tuning_mode"]).size().reset_index(name="count")
    return f"""# Meta-Arena Controlled Tuning Runner Specification

## Executive verdict

The controlled-tuning v0.1 specification is ready for all
{int(ready.iloc[0]['candidate_count'])} benchmark-gated candidates. This is a
design contract only: no grid was enumerated, no trial was run, and no strategy
rule was changed.

Final label: `{FINAL_LABEL}`

## Tuning rules

- Only predeclared finite grids are allowed.
- P0/P1/P2 candidates receive medium, medium/small, and small hard budgets.
- Role-only candidates may tune only their causal role settings.
- Retest-later, archive/reference, blocked, and invalid candidates receive zero
  tuning budget until their required evidence changes.
- Train, validation, untouched OOS, walk-forward, and prospective evidence are
  separated chronologically.
- Finalist configuration and execution assumptions freeze before OOS.
- OOS failure creates a new lineage; it cannot be repaired in the same run.
- Every attempted trial and failure must be reported.

## Eligibility counts

{markdown_table(counts)}

## Candidate tuning eligibility

{markdown_table(eligible, 40)}

## Priority-aware budget policy

{markdown_table(budgets)}

## Parameter-grid policy

{markdown_table(grids)}

## Train / validation / OOS protocol

{markdown_table(splits)}

## Freeze protocol

{markdown_table(freezes)}

## Overfit penalty policy

{markdown_table(penalties)}

## Full trial reporting

{markdown_table(trials)}

## Low-priority candidate policy

{markdown_table(low_priority)}

Underperformers are retained. They receive small budgets or role-specific
budgets and can graduate only through improved OOS/WF/stress evidence without
leakage.

## Promotion blockers

{markdown_table(blockers)}

## Runner roadmap

{markdown_table(runner_roadmap)}

## Source inventory

{markdown_table(inventory)}

## Readiness

{markdown_table(ready)}

## Exact next task

`{NEXT_TASK}`

The eligibility reader may validate these tables but must not enumerate or run
strategy grids.

## Hard warning

**{HARD_WARNING}**
"""


def render_dossier(
    eligible: pd.DataFrame,
    budgets: pd.DataFrame,
    freezes: pd.DataFrame,
    penalties: pd.DataFrame,
    low_priority: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    return f"""# Meta-Arena Controlled Tuning Runner Specification

## Verdict

`{FINAL_LABEL}`

This specification defines future controlled tuning; it does not perform it.

## Eligibility

{markdown_table(eligible, 40)}

## Budgets

{markdown_table(budgets)}

## Freeze discipline

{markdown_table(freezes)}

## Overfit controls

{markdown_table(penalties)}

## Low-priority treatment

{markdown_table(low_priority)}

Benchmark underperformance never deletes a reproducible candidate. Search
budget remains deliberately small until evidence improves.

## Readiness

{markdown_table(ready)}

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
    budgets = budget_policy()
    eligible = eligibility(frames["gate_results"], frames["refreshed_priority"])
    grids = parameter_grid_policy()
    splits = split_protocol()
    freezes = freeze_protocol()
    penalties = overfit_penalty_policy()
    trials = trial_reporting_policy()
    low_priority = low_priority_policy()
    blockers = promotion_blockers()
    runner_roadmap = roadmap()
    ready = readiness(len(eligible), generated_at)
    report = render_report(
        inventory,
        eligible,
        budgets,
        grids,
        splits,
        freezes,
        penalties,
        trials,
        low_priority,
        blockers,
        runner_roadmap,
        ready,
    )
    dossier = render_dossier(
        eligible, budgets, freezes, penalties, low_priority, ready
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    outputs = [
        (SOURCE_OUT, inventory),
        (ELIGIBILITY_OUT, eligible),
        (BUDGET_OUT, budgets),
        (GRID_OUT, grids),
        (SPLIT_OUT, splits),
        (FREEZE_OUT, freezes),
        (OVERFIT_OUT, penalties),
        (TRIAL_OUT, trials),
        (LOW_PRIORITY_OUT, low_priority),
        (BLOCKERS_OUT, blockers),
        (ROADMAP_OUT, runner_roadmap),
        (READINESS_OUT, ready),
    ]
    for path, frame in outputs:
        frame.to_csv(path, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOSSIER_OUT.write_text(dossier, encoding="utf-8")

    expected = [path for path, _ in outputs] + [REPORT_OUT]
    if len(expected) != 13 or any(
        not path.exists() or path.stat().st_size == 0 for path in expected
    ):
        raise RuntimeError("The thirteen required controlled-tuning spec artifacts were not created.")
    if len(eligible) != 28 or eligible["strategy_id"].nunique() != 28:
        raise RuntimeError("Candidate eligibility identity/count contract changed.")
    budget_names = set(budgets["budget_class"])
    if not set(eligible["budget_class"]).issubset(budget_names):
        raise RuntimeError("Eligibility references an undefined budget class.")
    blocked_modes = eligible["tuning_mode"].isin(
        ["BLOCKED", "DIAGNOSTIC_ONLY", "EVIDENCE_REFRESH_REQUIRED"]
    )
    if eligible.loc[blocked_modes, "tuning_allowed"].map(as_bool).any():
        raise RuntimeError("Zero-budget state unexpectedly permits tuning.")
    low_rows = eligible["tuning_mode"].eq("LOW_PRIORITY_SMALL_BUDGET")
    if not eligible.loc[low_rows, "budget_class"].eq("P2_SMALL").all():
        raise RuntimeError("Low-priority candidate received an incorrect budget.")
    if low_priority["candidate_deleted"].map(as_bool).any():
        raise RuntimeError("Low-priority policy unexpectedly deletes candidates.")
    if not trials["full_trial_reporting_required"].map(as_bool).all():
        raise RuntimeError("Full trial reporting is not mandatory.")
    status = ready.iloc[0]
    for permission in [
        "promotion_eligible",
        "tiny_paper_allowed",
        "production_allowed",
        "live_router_allowed",
    ]:
        if as_bool(status[permission]):
            raise RuntimeError(f"Forbidden permission enabled: {permission}")

    print(ready.to_csv(index=False).strip())
    print()
    print(eligible.to_csv(index=False).strip())
    print()
    print(budgets.to_csv(index=False).strip())
    print()
    print(grids.to_csv(index=False).strip())
    print()
    print(freezes.to_csv(index=False).strip())
    print()
    print(penalties.to_csv(index=False).strip())
    print()
    print(low_priority.to_csv(index=False).strip())
    print()
    print(runner_roadmap.to_csv(index=False).strip())
    print()
    print(report)
    print()
    print(dossier)


if __name__ == "__main__":
    main()
