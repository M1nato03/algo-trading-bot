"""Generate the future Meta-Arena controlled-tuning execution specification.

This design-only generator defines how a later research runner may consume
validated dry-run manifests. It does not import candidate strategies, execute
backtests/trials, recompute performance, select winners, or mutate rules.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARENA = ROOT / "reports" / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"
FREEZE = ARENA / "meta_arena_freeze_protocol_validator"
GRID = ARENA / "meta_arena_dry_run_grid_enumerator"
ELIGIBILITY = ARENA / "meta_arena_controlled_tuning_eligibility_reader"
TUNING_SPEC = ARENA / "meta_arena_controlled_tuning_runner_spec"
GATE = ARENA / "meta_arena_standalone_benchmark_gate_runner"
REGISTRY = ARENA / "candidate_registry_refresh"
OUT_DIR = ARENA / "meta_arena_controlled_tuning_execution_runner_spec"

INPUTS = {
    "freeze_readiness": FREEZE / "meta_arena_freeze_readiness.csv",
    "freeze_id_registry": FREEZE / "meta_arena_freeze_id_registry.csv",
    "freeze_violations": FREEZE / "meta_arena_freeze_protocol_violations.csv",
    "freeze_execution_guard": FREEZE / "meta_arena_freeze_execution_guard.csv",
    "freeze_oos_guard": FREEZE / "meta_arena_freeze_oos_retuning_guard.csv",
    "grid_readiness": GRID / "meta_arena_grid_readiness.csv",
    "grid_trials": GRID / "meta_arena_grid_enumerated_trials.csv",
    "grid_budget_compliance": GRID / "meta_arena_grid_budget_compliance.csv",
    "eligibility_readiness": ELIGIBILITY / "meta_arena_tuning_eligibility_readiness.csv",
    "eligibility_assignments": ELIGIBILITY / "meta_arena_tuning_eligibility_input_candidates.csv",
    "parent_tuning_spec": TUNING_SPEC / "meta_arena_tuning_spec_readiness.csv",
    "trial_reporting_policy": TUNING_SPEC / "meta_arena_tuning_trial_reporting_policy.csv",
    "promotion_blockers": TUNING_SPEC / "meta_arena_tuning_promotion_blockers.csv",
    "gate_readiness": GATE / "meta_arena_gate_readiness.csv",
    "refreshed_registry": REGISTRY / "arena_candidate_registry_refreshed.csv",
}

SOURCE_OUT = OUT_DIR / "meta_arena_execution_spec_source_inventory.csv"
CONTRACT_OUT = OUT_DIR / "meta_arena_execution_runner_contract.csv"
REQUIREMENTS_OUT = OUT_DIR / "meta_arena_execution_input_requirements.csv"
PREFLIGHT_OUT = OUT_DIR / "meta_arena_execution_preflight_checks.csv"
LIFECYCLE_OUT = OUT_DIR / "meta_arena_execution_trial_lifecycle.csv"
TRAIN_VALIDATION_OUT = OUT_DIR / "meta_arena_execution_train_validation_policy.csv"
OOS_OUT = OUT_DIR / "meta_arena_execution_oos_policy.csv"
RESULT_SCHEMA_OUT = OUT_DIR / "meta_arena_execution_result_schema.csv"
ABORT_OUT = OUT_DIR / "meta_arena_execution_abort_conditions.csv"
PERMISSIONS_OUT = OUT_DIR / "meta_arena_execution_permission_guards.csv"
AUDIT_OUT = OUT_DIR / "meta_arena_execution_audit_trail_policy.csv"
ROADMAP_OUT = OUT_DIR / "meta_arena_execution_runner_roadmap.csv"
READINESS_OUT = OUT_DIR / "meta_arena_execution_spec_readiness.csv"
REPORT_OUT = OUT_DIR / "meta_arena_controlled_tuning_execution_runner_spec_report.md"
DOSSIER_OUT = DOCS / "META_ARENA_CONTROLLED_TUNING_EXECUTION_RUNNER_SPEC.md"

FINAL_LABEL = "META_ARENA_CONTROLLED_TUNING_EXECUTION_RUNNER_SPEC_READY"
NEXT_TASK = "BUILD_META_ARENA_TUNING_PREFLIGHT_ONLY_RUNNER"
HARD_WARNING = (
    "Specification only. No tuning, backtest, optimizer trial, OOS evaluation, "
    "strategy-rule mutation, champion selection, order placement, broker call, "
    "runtime mutation, tiny paper, production routing, or live trading is authorized."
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


def as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def markdown_table(frame: pd.DataFrame, max_rows: int = 60) -> str:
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
    # The violations ledger is valid when header-only, so existence is checked
    # separately from non-empty evidence tables.
    missing = []
    for name, path in INPUTS.items():
        if not path.exists() or path.stat().st_size == 0:
            missing.append(name)
        elif name != "freeze_violations" and frames[name].empty:
            missing.append(name)
    if missing:
        raise RuntimeError(f"Required execution-spec inputs missing: {missing}")
    freeze = frames["freeze_readiness"].iloc[0]
    grid = frames["grid_readiness"].iloc[0]
    if (
        not as_bool(freeze["validator_created"])
        or freeze["final_freeze_validator_label"]
        != "META_ARENA_FREEZE_PROTOCOL_VALIDATOR_READY"
        or int(freeze["total_violations_count"]) != 0
        or not as_bool(freeze["future_tuning_runner_allowed"])
    ):
        raise RuntimeError("Freeze validator does not permit the next specification.")
    if (
        not as_bool(grid["enumerator_created"])
        or grid["final_grid_enumerator_label"]
        != "META_ARENA_DRY_RUN_GRID_ENUMERATOR_READY_ZERO_EXECUTION"
        or int(grid["planned_trial_count"]) != 99
    ):
        raise RuntimeError("Dry-run grid contract changed.")


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "source_name": name,
                "source_path": rel(path),
                "exists": path.exists(),
                "row_count": len(frames[name]),
                "usable": path.exists()
                and path.stat().st_size > 0
                and (name == "freeze_violations" or not frames[name].empty),
                "read_only": True,
                "execution_performed": False,
                "purpose": (
                    "MANDATORY_PREFLIGHT_EVIDENCE"
                    if name.startswith("freeze_") or name.startswith("grid_")
                    else (
                        "ELIGIBILITY_AND_BUDGET"
                        if name.startswith("eligibility_")
                        else "PARENT_POLICY_AND_GOVERNANCE"
                    )
                ),
            }
            for name, path in INPUTS.items()
        ]
    )


def runner_contract() -> pd.DataFrame:
    rows = [
        ("RUNNER_MODE", "RESEARCH_ONLY_CONTROLLED_TUNING", True, "Future runner cannot expose broker/live/runtime capabilities."),
        ("MANIFEST_MEMBERSHIP", "Trial must exist exactly in dry-run enumerated ledger.", True, "Unknown trial ids abort."),
        ("FREEZE_VALIDATION", "Freeze id and canonical identity must pass validator.", True, "Invalid freeze aborts."),
        ("BUDGET_COMPLIANCE", "Candidate variants/trials remain within eligibility budget.", True, "Budget excess aborts before loading strategy."),
        ("DRY_RUN_EXECUTION_FLAG", "Dry-run execution_allowed remains False.", True, "Future research harness uses a separate internal evaluation permission; source row is never rewritten."),
        ("RESEARCH_EVALUATION_PERMISSION", "Future harness may evaluate only after clean preflight and new run_id.", False, "Not enabled by this specification."),
        ("PERMISSION_INVARIANT", "Promotion/tiny/production/live remain False in every input/result.", True, "Any true value aborts."),
        ("NO_RULE_MUTATION", "Frozen parameter set may be loaded; strategy semantics cannot change.", True, "Rule mutation requires a new adapter/spec lineage."),
        ("NO_CHAMPION_SELECTION", "Execution output may flag rank/watch candidates but cannot replace champion.", True, "Separate Arena recertification required."),
        ("OUTPUT_ISOLATION", "Each future run writes to a new research run_id directory.", True, "Existing frozen runs cannot be overwritten."),
    ]
    return pd.DataFrame(
        rows,
        columns=["contract_id", "contract_rule", "required", "enforcement"],
    ).assign(current_spec_executes=False)


def input_requirements() -> pd.DataFrame:
    rows = [
        ("run_id", "Unique immutable research run identifier.", "PREFLIGHT"),
        ("trial_id", "Must match dry-run enumerated trial.", "PREFLIGHT"),
        ("freeze_id", "Must match validated freeze registry.", "PREFLIGHT"),
        ("freeze_fingerprint", "Canonical validator SHA-256 identity.", "PREFLIGHT"),
        ("strategy_id", "Eligible candidate identity.", "PREFLIGHT"),
        ("family", "Candidate family.", "PREFLIGHT"),
        ("parameter_set_id", "Frozen parameter-set identity.", "PREFLIGHT"),
        ("parameter_json", "Exact frozen parameter payload.", "PREFLIGHT"),
        ("train_window", "Frozen chronological train window.", "PREFLIGHT"),
        ("validation_window", "Frozen chronological validation window.", "PREFLIGHT"),
        ("oos_window", "Frozen untouched OOS window.", "PREFLIGHT"),
        ("budget_assignment", "Max variants/trials and tuning class.", "PREFLIGHT"),
        ("adapter_reference", "Read-only strategy adapter/version.", "PREFLIGHT"),
        ("ledger_contract", "Trade and child-order schema.", "PREFLIGHT"),
        ("cost_model_reference", "Verified fee/slippage version.", "PREFLIGHT"),
        ("data_source_inventory", "Read-only research sources and hashes.", "PREFLIGHT"),
        ("output_directory", "New non-conflicting research run directory.", "PREFLIGHT"),
    ]
    return pd.DataFrame(
        rows, columns=["required_input", "definition", "validation_stage"]
    ).assign(required=True, missing_effect="ABORT")


def preflight_checks() -> pd.DataFrame:
    rows = [
        (1, "FREEZE_VALIDATOR_PRESENT", "Validator readiness exists and label matches.", "FREEZE_VALIDATION_FAILED"),
        (2, "ZERO_FREEZE_VIOLATIONS", "total_violations_count equals zero.", "FREEZE_VALIDATION_FAILED"),
        (3, "GRID_MANIFEST_MEMBERSHIP", "Trial/freeze/parameter/window tuple exists in dry-run ledger.", "MISSING_DATA"),
        (4, "BUDGET_COMPLIANT", "Variant and trial totals remain within assignment.", "BUDGET_EXCEEDED"),
        (5, "OOS_MUTATION_GUARDS_FALSE", "All OOS-retuning and post-OOS mutation flags are false.", "OOS_RETUNING_TRUE"),
        (6, "DEPLOYMENT_PERMISSIONS_FALSE", "Promotion/tiny/production/live flags are false.", "LIVE_PERMISSION_TRUE_OR_EQUIVALENT"),
        (7, "REQUIRED_SOURCES_PRESENT", "Adapter, data, ledger, cost, eligibility, and freeze sources exist.", "MISSING_DATA"),
        (8, "ADAPTER_PRESENT", "Candidate adapter and causal contract are available.", "MISSING_DATA"),
        (9, "LEDGER_PRESENT", "Trade/child-order ledger contracts are available.", "MISSING_LEDGER"),
        (10, "COST_MODEL_PRESENT", "Verified costs and declared slippage are available.", "MISSING_COST_MODEL"),
        (11, "RUNTIME_MUTATION_STATIC_SCAN", "Planned imports/paths exclude runtime/live/broker/state targets.", "RUNTIME_STATE_MUTATION_RISK"),
        (12, "OUTPUT_RUN_ID_UNIQUE", "Output directory does not already contain a frozen run.", "OUTPUT_OVERWRITE_RISK"),
        (13, "SOURCE_HASHES_STABLE", "Input hashes match preflight inventory for entire run.", "MISSING_DATA"),
        (14, "NO_SOURCE_REPORT_WRITE", "All source report paths remain read-only.", "RUNTIME_STATE_MUTATION_RISK"),
    ]
    return pd.DataFrame(
        rows,
        columns=["check_order", "preflight_check", "pass_condition", "abort_code"],
    ).assign(mandatory=True, current_spec_check_only=True)


def trial_lifecycle() -> pd.DataFrame:
    rows = [
        (1, "PREFLIGHT", "Validate run id, manifests, freezes, budgets, sources, permissions, and output isolation.", "ABORTED or PREFLIGHT_PASSED"),
        (2, "LOAD_CANDIDATE", "Load read-only adapter and causal contract.", "CANDIDATE_LOADED"),
        (3, "LOAD_FROZEN_PARAMETERS", "Load exact parameter_json without mutation.", "PARAMETERS_FROZEN"),
        (4, "VERIFY_WINDOWS", "Revalidate train/validation/OOS boundaries.", "WINDOWS_VERIFIED"),
        (5, "TRAIN_EVALUATION", "Evaluate frozen config on train only.", "TRAIN_RECORDED"),
        (6, "VALIDATION_EVALUATION", "Evaluate frozen config on validation only.", "VALIDATION_RECORDED"),
        (7, "SELECT_FROM_TRAIN_VALIDATION", "Apply declared score/penalties using train and validation only.", "SELECTED_FOR_OOS or NOT_SELECTED"),
        (8, "FINALIST_FREEZE", "Persist selected config, benchmark, role, execution, data cutoff, and score.", "FINALIST_FROZEN"),
        (9, "OOS_EVALUATION", "Run untouched OOS exactly once after finalist freeze.", "OOS_RECORDED"),
        (10, "WF_STRESS_EVALUATION", "Run frozen config through WF/stress/cost/fill/concentration checks.", "ROBUSTNESS_RECORDED"),
        (11, "RECORD_ALL_TRIALS", "Publish winners, losers, failures, aborts, and non-selected variants.", "TRIAL_LEDGER_COMPLETE"),
        (12, "READINESS_REPORT", "Emit research-only readiness with all permissions false.", "RUN_COMPLETE_RESEARCH_ONLY"),
    ]
    return pd.DataFrame(
        rows,
        columns=["lifecycle_order", "stage", "required_action", "allowed_transition"],
    ).assign(
        oos_retuning_allowed=False,
        grid_replacement_allowed=False,
        champion_replacement_allowed=False,
    )


def train_validation_policy() -> pd.DataFrame:
    fields = [
        ("train_return", "Costed return in train window."),
        ("train_dd", "Maximum train drawdown."),
        ("validation_return", "Costed validation return."),
        ("validation_dd", "Maximum validation drawdown."),
        ("validation_score", "Role-aware score after overfit penalties."),
        ("selected_for_oos", "True only for predeclared finalist rule."),
        ("selection_reason", "Deterministic score, tie-break, or rejection explanation."),
    ]
    return pd.DataFrame(
        [
            {
                "required_field": field,
                "definition": definition,
                "required": True,
                "selection_use_allowed": True,
                "oos_data_use_allowed": False,
                "missing_effect": "ABORT_OR_NOT_SELECT",
            }
            for field, definition in fields
        ]
    )


def oos_policy() -> pd.DataFrame:
    rows = [
        ("OOS_ROLE", "Untouched final evaluation after finalist freeze.", True),
        ("OOS_RUN_COUNT", "At most one OOS evaluation per freeze lineage.", True),
        ("OOS_RETURN", "Report costed oos_return.", True),
        ("OOS_DD", "Report oos_dd.", True),
        ("OOS_STATUS", "Report PASS/WATCH/BLOCK using predeclared thresholds.", True),
        ("OOS_FAILURE_REASON", "Required when status is WATCH/BLOCK or run aborts.", True),
        ("NO_OOS_RETUNING_ASSERTION", "Must be True for every result.", True),
        ("OOS_FAILURE_EFFECT", "No same-lineage repair; create new hypothesis/version/grid/freeze.", True),
        ("POST_OOS_GRID_MUTATION", "Always prohibited.", True),
        ("CHAMPION_UPGRADE", "Never authorized by execution runner output.", True),
    ]
    return pd.DataFrame(
        rows, columns=["policy_id", "policy_rule", "mandatory"]
    ).assign(oos_retuning_allowed=False)


def result_schema() -> pd.DataFrame:
    fields = [
        ("strategy_id", "string", True),
        ("family", "string", True),
        ("freeze_id", "string", True),
        ("parameter_set_id", "string", True),
        ("parameter_json", "json_string", True),
        ("train_window", "window", True),
        ("validation_window", "window", True),
        ("oos_window", "window", True),
        ("train_metrics", "json_string", True),
        ("validation_metrics", "json_string", True),
        ("oos_metrics", "json_string", False),
        ("wf_metrics", "json_string", False),
        ("stress_metrics", "json_string", False),
        ("cost_metrics", "json_string", True),
        ("fill_metrics", "json_string", True),
        ("concentration_metrics", "json_string", True),
        ("overfit_penalty", "float_or_json", True),
        ("final_score", "float", True),
        ("selected_for_oos", "bool", True),
        ("rank_candidate", "bool", True),
        ("watch_candidate", "bool", True),
        ("low_priority_retained", "bool", True),
        ("governance_blocked", "bool", True),
        ("promotion_eligible", "bool_false", True),
        ("tiny_paper_allowed", "bool_false", True),
        ("production_allowed", "bool_false", True),
        ("live_router_allowed", "bool_false", True),
        ("no_oos_retuning_assertion", "bool_true", True),
        ("trial_status", "enum", True),
        ("abort_code", "string", False),
    ]
    return pd.DataFrame(
        [
            {
                "field_order": index,
                "field_name": field,
                "field_type": field_type,
                "required": required,
                "winner_only": False,
            }
            for index, (field, field_type, required) in enumerate(fields, 1)
        ]
    )


def abort_conditions() -> pd.DataFrame:
    rows = [
        ("LIVE_PERMISSION_TRUE", "Any live_router_allowed flag is true.", "CRITICAL", "Abort before candidate load."),
        ("PRODUCTION_PERMISSION_TRUE", "Any production_allowed flag is true.", "CRITICAL", "Abort before candidate load."),
        ("TINY_PAPER_PERMISSION_TRUE", "Any tiny_paper_allowed flag is true.", "CRITICAL", "Abort before candidate load."),
        ("OOS_RETUNING_TRUE", "OOS retuning or post-OOS mutation is allowed.", "CRITICAL", "Abort run and invalidate lineage."),
        ("FREEZE_VALIDATION_FAILED", "Freeze readiness missing, violated, or identity mismatch.", "CRITICAL", "Abort affected run."),
        ("BUDGET_EXCEEDED", "Variants/trials exceed assigned hard budget.", "CRITICAL", "Abort before evaluation."),
        ("MISSING_LEDGER", "Required trade/child-order ledger missing.", "CRITICAL", "Abort candidate."),
        ("MISSING_COST_MODEL", "Verified cost/slippage contract missing.", "CRITICAL", "Abort candidate."),
        ("MISSING_DATA", "Required data/source/hash missing or changed.", "CRITICAL", "Abort candidate or run."),
        ("RUNTIME_STATE_MUTATION_RISK", "Import/path/static scan indicates runtime/live/state write risk.", "CRITICAL", "Abort entire run."),
        ("OUTPUT_OVERWRITE_RISK", "run_id output folder already exists or contains frozen artifacts.", "CRITICAL", "Require new run_id."),
        ("GRID_MANIFEST_MISMATCH", "Trial is not exactly in dry-run manifest.", "CRITICAL", "Abort trial."),
        ("INCOMPLETE_TRIAL_LEDGER", "Any attempted trial is omitted from report.", "BLOCK", "Readiness false; preserve outputs."),
        ("SOURCE_HASH_DRIFT", "Input changes after preflight.", "CRITICAL", "Abort and create new run."),
    ]
    return pd.DataFrame(
        rows,
        columns=["abort_code", "trigger", "severity", "required_action"],
    ).assign(must_block_future_execution=True)


def permission_guards() -> pd.DataFrame:
    guards = [
        ("promotion_eligible", False),
        ("tiny_paper_allowed", False),
        ("production_allowed", False),
        ("live_router_allowed", False),
        ("orders_allowed", False),
        ("broker_calls_allowed", False),
        ("runtime_mutation_allowed", False),
        ("source_report_mutation_allowed", False),
        ("champion_replacement_allowed", False),
        ("oos_retuning_allowed", False),
    ]
    return pd.DataFrame(
        [
            {
                "permission": permission,
                "required_value": required_value,
                "violation_effect": "CRITICAL_ABORT",
                "mutable_by_execution_runner": False,
            }
            for permission, required_value in guards
        ]
    )


def audit_trail_policy() -> pd.DataFrame:
    artifacts = [
        ("run_id", "Unique run directory and immutable identifier."),
        ("timestamp", "UTC/local timestamp and runner version."),
        ("input_hashes", "Hashes for data, adapter, grid, freeze, cost, and policy inputs."),
        ("source_inventory", "Every read-only source and row/file count."),
        ("freeze_validator_reference", "Validator label, readiness, and canonical fingerprints."),
        ("dry_run_grid_reference", "Exact manifest and budget compliance files."),
        ("trial_ledger", "Every attempted, failed, skipped, aborted, and successful trial."),
        ("selection_ledger", "Train/validation scores, penalties, tie-breaks, and selection decisions."),
        ("oos_ledger", "Finalist-only untouched OOS results and assertions."),
        ("stress_ledger", "WF/stress/cost/fill/concentration outputs."),
        ("abort_ledger", "Every abort code, trigger, stage, and preserved evidence."),
        ("readiness_csv", "Run-level governance summary with permissions false."),
        ("report_md", "Human-readable full audit report."),
    ]
    return pd.DataFrame(
        [
            {
                "artifact_order": index,
                "audit_artifact": artifact,
                "required_content": content,
                "required": True,
                "overwrite_allowed": False,
            }
            for index, (artifact, content) in enumerate(artifacts, 1)
        ]
    )


def roadmap() -> pd.DataFrame:
    rows = [
        ("v0.1", "EXECUTION_SPEC_ONLY", "Current contract; no execution.", "READY", NEXT_TASK),
        ("v0.2", "PREFLIGHT_ONLY_RUNNER", "Validate sources, hashes, freezes, budgets, permissions, and run_id; no backtests.", "NEXT", "BUILD_META_ARENA_SINGLE_CANDIDATE_DRY_EXECUTION_HARNESS_SPEC"),
        ("v0.3", "SINGLE_CANDIDATE_DRY_EXECUTION_HARNESS", "Exercise orchestration with synthetic/no-op evaluator only.", "FUTURE", "BUILD_META_ARENA_CONTROLLED_TRIAL_EXECUTION_RUNNER"),
        ("v0.4", "CONTROLLED_TRIAL_EXECUTION_RUNNER", "Bounded train/validation research evaluations with full ledgers.", "FUTURE", "BUILD_META_ARENA_FREEZE_AND_OOS_EVALUATOR"),
        ("v0.5", "FREEZE_AND_OOS_EVALUATOR", "Finalist freeze and untouched OOS-only evaluation.", "FUTURE", "BUILD_META_ARENA_STRESS_WF_INTEGRATION"),
        ("v0.6", "STRESS_WF_INTEGRATION", "Frozen-config stress, WF, cost, fill, and concentration.", "FUTURE", "BUILD_META_ARENA_TUNING_DASHBOARD_PANEL"),
        ("v0.7", "DASHBOARD_PANEL", "Read-only run, trial, selection, OOS, stress, and abort audit.", "FUTURE", "BUILD_META_ARENA_PROSPECTIVE_MONITOR_INTEGRATION"),
        ("v0.8", "PROSPECTIVE_MONITOR_INTEGRATION", "Track post-freeze finalist evidence.", "FUTURE", "RECERTIFY_META_ARENA_CONTROLLED_TUNING_ENGINE"),
    ]
    return pd.DataFrame(
        rows,
        columns=["version", "phase", "scope", "status", "exit_next_task"],
    ).assign(
        tuning_executed=False,
        live_trading_allowed=False,
    )


def readiness(generated_at: str) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "spec_created": True,
                "freeze_validator_pass_required": True,
                "dry_run_grid_required": True,
                "preflight_abort_conditions_defined": True,
                "trial_lifecycle_defined": True,
                "train_validation_policy_defined": True,
                "oos_policy_defined": True,
                "result_schema_defined": True,
                "audit_trail_defined": True,
                "permission_guards_defined": True,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "orders_allowed": False,
                "broker_calls_allowed": False,
                "runtime_mutation_allowed": False,
                "final_execution_spec_label": FINAL_LABEL,
                "exact_next_task": NEXT_TASK,
                "generated_at": generated_at,
            }
        ]
    )


def render_report(
    inventory: pd.DataFrame,
    contract: pd.DataFrame,
    requirements: pd.DataFrame,
    preflight: pd.DataFrame,
    lifecycle: pd.DataFrame,
    train_validation: pd.DataFrame,
    oos: pd.DataFrame,
    schema: pd.DataFrame,
    aborts: pd.DataFrame,
    permissions: pd.DataFrame,
    audit: pd.DataFrame,
    runner_roadmap: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    return f"""# Meta-Arena Controlled Tuning Execution Runner Specification

## Executive verdict

The future execution-runner contract is ready as a specification only. It may
eventually consume the 99 validated dry-run manifests, but this task executes
none of them.

Final label: `{FINAL_LABEL}`

The source dry-run records remain `execution_allowed=False`. A future research
harness may evaluate a manifest only after a clean preflight, a unique run_id,
validated freezes/budgets, stable input hashes, and static proof that it cannot
touch runtime/live/broker/state paths. That internal research-evaluation gate
does not change any source permission or deployment permission.

## Runner contract

{markdown_table(contract)}

## Input requirements

{markdown_table(requirements)}

## Mandatory preflight checks

{markdown_table(preflight)}

## Trial lifecycle

{markdown_table(lifecycle)}

## Train / validation policy

{markdown_table(train_validation)}

Train and validation may select finalists. OOS data may not influence that
selection.

## OOS policy

{markdown_table(oos)}

OOS is a one-time untouched final evaluation for a frozen lineage. An OOS
failure cannot be repaired by same-run retuning.

## Future result schema

{markdown_table(schema)}

## Critical abort conditions

{markdown_table(aborts)}

## Permission guards

{markdown_table(permissions)}

## Audit trail policy

{markdown_table(audit)}

## Runner roadmap

{markdown_table(runner_roadmap)}

## Source inventory

{markdown_table(inventory)}

## Readiness

{markdown_table(ready)}

## Exact next task

`{NEXT_TASK}`

The next runner must perform preflight checks only. It must not load or execute
a candidate strategy.

## Hard warning

**{HARD_WARNING}**
"""


def render_dossier(
    contract: pd.DataFrame,
    preflight: pd.DataFrame,
    lifecycle: pd.DataFrame,
    oos: pd.DataFrame,
    aborts: pd.DataFrame,
    permissions: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    return f"""# Meta-Arena Controlled Tuning Execution Runner Specification

## Verdict

`{FINAL_LABEL}`

This document specifies a future research runner. It does not execute tuning.

## Contract

{markdown_table(contract)}

## Preflight

{markdown_table(preflight)}

## Lifecycle

{markdown_table(lifecycle)}

## OOS discipline

{markdown_table(oos)}

## Abort rules

{markdown_table(aborts)}

## Permission guards

{markdown_table(permissions)}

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
    contract = runner_contract()
    requirements = input_requirements()
    preflight = preflight_checks()
    lifecycle = trial_lifecycle()
    train_validation = train_validation_policy()
    oos = oos_policy()
    schema = result_schema()
    aborts = abort_conditions()
    permissions = permission_guards()
    audit = audit_trail_policy()
    runner_roadmap = roadmap()
    ready = readiness(generated_at)
    report = render_report(
        inventory,
        contract,
        requirements,
        preflight,
        lifecycle,
        train_validation,
        oos,
        schema,
        aborts,
        permissions,
        audit,
        runner_roadmap,
        ready,
    )
    dossier = render_dossier(
        contract, preflight, lifecycle, oos, aborts, permissions, ready
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    outputs = [
        (SOURCE_OUT, inventory),
        (CONTRACT_OUT, contract),
        (REQUIREMENTS_OUT, requirements),
        (PREFLIGHT_OUT, preflight),
        (LIFECYCLE_OUT, lifecycle),
        (TRAIN_VALIDATION_OUT, train_validation),
        (OOS_OUT, oos),
        (RESULT_SCHEMA_OUT, schema),
        (ABORT_OUT, aborts),
        (PERMISSIONS_OUT, permissions),
        (AUDIT_OUT, audit),
        (ROADMAP_OUT, runner_roadmap),
        (READINESS_OUT, ready),
    ]
    for path, frame in outputs:
        frame.to_csv(path, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOSSIER_OUT.write_text(dossier, encoding="utf-8")

    expected = [path for path, _ in outputs] + [REPORT_OUT]
    if len(expected) != 14 or any(
        not path.exists() or path.stat().st_size == 0 for path in expected
    ):
        raise RuntimeError("The fourteen required execution-spec artifacts were not created.")
    required_abort_codes = {
        "LIVE_PERMISSION_TRUE",
        "PRODUCTION_PERMISSION_TRUE",
        "TINY_PAPER_PERMISSION_TRUE",
        "OOS_RETUNING_TRUE",
        "FREEZE_VALIDATION_FAILED",
        "BUDGET_EXCEEDED",
        "MISSING_LEDGER",
        "MISSING_COST_MODEL",
        "MISSING_DATA",
        "RUNTIME_STATE_MUTATION_RISK",
        "OUTPUT_OVERWRITE_RISK",
    }
    if not required_abort_codes.issubset(set(aborts["abort_code"])):
        raise RuntimeError("Critical abort condition contract is incomplete.")
    required_result_fields = {
        "strategy_id",
        "family",
        "freeze_id",
        "parameter_set_id",
        "parameter_json",
        "train_window",
        "validation_window",
        "oos_window",
        "train_metrics",
        "validation_metrics",
        "oos_metrics",
        "wf_metrics",
        "stress_metrics",
        "cost_metrics",
        "fill_metrics",
        "concentration_metrics",
        "overfit_penalty",
        "final_score",
        "selected_for_oos",
        "rank_candidate",
        "watch_candidate",
        "low_priority_retained",
        "governance_blocked",
        "promotion_eligible",
        "tiny_paper_allowed",
        "production_allowed",
        "live_router_allowed",
    }
    if not required_result_fields.issubset(set(schema["field_name"])):
        raise RuntimeError("Future execution result schema is incomplete.")
    if permissions["required_value"].map(as_bool).any():
        raise RuntimeError("Permission guard unexpectedly permits an action.")
    status = ready.iloc[0]
    for permission in [
        "promotion_eligible",
        "tiny_paper_allowed",
        "production_allowed",
        "live_router_allowed",
        "orders_allowed",
        "broker_calls_allowed",
        "runtime_mutation_allowed",
    ]:
        if as_bool(status[permission]):
            raise RuntimeError(f"Forbidden permission enabled: {permission}")

    print(ready.to_csv(index=False).strip())
    print()
    print(contract.to_csv(index=False).strip())
    print()
    print(preflight.to_csv(index=False).strip())
    print()
    print(lifecycle.to_csv(index=False).strip())
    print()
    print(oos.to_csv(index=False).strip())
    print()
    print(aborts.to_csv(index=False).strip())
    print()
    print(permissions.to_csv(index=False).strip())
    print()
    print(runner_roadmap.to_csv(index=False).strip())
    print()
    print(report)
    print()
    print(dossier)


if __name__ == "__main__":
    main()
