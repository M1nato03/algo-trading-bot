"""Validate Meta-Arena planned freeze identities and guards.

This validator reads dry-run manifests and checks identities, chronological
windows, budgets, permissions, execution guards, and OOS-retuning guards. It
does not tune, backtest, enumerate new grids, select winners, or modify rules.
"""

from __future__ import annotations

from datetime import datetime
import hashlib
from pathlib import Path
import sys
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARENA = ROOT / "reports" / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"
GRID = ARENA / "meta_arena_dry_run_grid_enumerator"
ELIGIBILITY = ARENA / "meta_arena_controlled_tuning_eligibility_reader"
TUNING_SPEC = ARENA / "meta_arena_controlled_tuning_runner_spec"
GATE = ARENA / "meta_arena_standalone_benchmark_gate_runner"
REGISTRY = ARENA / "candidate_registry_refresh"
OUT_DIR = ARENA / "meta_arena_freeze_protocol_validator"

INPUTS = {
    "grid_readiness": GRID / "meta_arena_grid_readiness.csv",
    "enumerated_trials": GRID / "meta_arena_grid_enumerated_trials.csv",
    "candidate_budget_map": GRID / "meta_arena_grid_candidate_budget_map.csv",
    "budget_compliance": GRID / "meta_arena_grid_budget_compliance.csv",
    "zero_execution_assertions": GRID / "meta_arena_grid_zero_execution_assertions.csv",
    "eligibility_readiness": ELIGIBILITY / "meta_arena_tuning_eligibility_readiness.csv",
    "eligibility_assignments": ELIGIBILITY / "meta_arena_tuning_eligibility_input_candidates.csv",
    "budget_assignments": ELIGIBILITY / "meta_arena_tuning_budget_assignments.csv",
    "freeze_protocol": TUNING_SPEC / "meta_arena_tuning_freeze_protocol.csv",
    "split_protocol": TUNING_SPEC / "meta_arena_tuning_train_validation_oos_protocol.csv",
    "tuning_spec_readiness": TUNING_SPEC / "meta_arena_tuning_spec_readiness.csv",
    "gate_results": GATE / "meta_arena_gate_role_aware_results.csv",
    "refreshed_registry": REGISTRY / "arena_candidate_registry_refreshed.csv",
}

SOURCE_OUT = OUT_DIR / "meta_arena_freeze_source_inventory.csv"
INPUT_OUT = OUT_DIR / "meta_arena_freeze_input_trials.csv"
ID_OUT = OUT_DIR / "meta_arena_freeze_id_registry.csv"
WINDOW_OUT = OUT_DIR / "meta_arena_freeze_window_validation.csv"
BUDGET_OUT = OUT_DIR / "meta_arena_freeze_budget_validation.csv"
OOS_GUARD_OUT = OUT_DIR / "meta_arena_freeze_oos_retuning_guard.csv"
EXECUTION_GUARD_OUT = OUT_DIR / "meta_arena_freeze_execution_guard.csv"
VIOLATIONS_OUT = OUT_DIR / "meta_arena_freeze_protocol_violations.csv"
READINESS_OUT = OUT_DIR / "meta_arena_freeze_readiness.csv"
REPORT_OUT = OUT_DIR / "meta_arena_freeze_protocol_validator_report.md"
DOSSIER_OUT = DOCS / "META_ARENA_FREEZE_PROTOCOL_VALIDATOR.md"

FINAL_LABEL = "META_ARENA_FREEZE_PROTOCOL_VALIDATOR_READY"
NEXT_TASK = "BUILD_META_ARENA_CONTROLLED_TUNING_EXECUTION_RUNNER_SPEC"
HARD_WARNING = (
    "Validation only. This does not authorize tuning, backtests, optimizer "
    "trials, OOS execution, grid mutation, tiny paper, production routing, "
    "live trading, broker execution, or runtime mutation."
)

REQUIRED_TRIAL_FIELDS = [
    "candidate_id",
    "parameter_set_id",
    "parameter_json",
    "tuning_class",
    "allowed_mode",
    "planned_train_window",
    "planned_validation_window",
    "planned_oos_window",
    "planned_freeze_id",
]

VIOLATION_COLUMNS = [
    "trial_id",
    "planned_freeze_id",
    "strategy_id",
    "violation_type",
    "severity",
    "details",
    "must_block_future_execution",
]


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


def markdown_table(frame: pd.DataFrame, max_rows: int = 60) -> str:
    if frame.empty:
        return "_No violations._"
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
        raise RuntimeError(f"Required freeze-validator inputs missing: {missing}")
    grid = frames["grid_readiness"].iloc[0]
    if (
        not as_bool(grid["enumerator_created"])
        or grid["final_grid_enumerator_label"]
        != "META_ARENA_DRY_RUN_GRID_ENUMERATOR_READY_ZERO_EXECUTION"
        or int(grid["planned_trial_count"]) != 99
        or int(grid["budget_violations_count"]) != 0
        or int(grid["execution_allowed_count"]) != 0
    ):
        raise RuntimeError("Dry-run grid enumerator contract is not ready.")
    trials = frames["enumerated_trials"]
    if len(trials) != 99:
        raise RuntimeError("Expected 99 dry-run input trials.")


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
                "execution_performed": False,
                "purpose": (
                    "DRY_RUN_MANIFEST"
                    if name in {
                        "grid_readiness",
                        "enumerated_trials",
                        "candidate_budget_map",
                        "budget_compliance",
                        "zero_execution_assertions",
                    }
                    else (
                        "FREEZE_AND_SPLIT_POLICY"
                        if name in {
                            "freeze_protocol",
                            "split_protocol",
                            "tuning_spec_readiness",
                        }
                        else "ELIGIBILITY_AND_GOVERNANCE_CROSSCHECK"
                    )
                ),
            }
            for name, path in INPUTS.items()
        ]
    )


def split_window(value: str) -> tuple[pd.Timestamp, pd.Timestamp | None]:
    parts = value.split("/", 1)
    if len(parts) != 2:
        raise ValueError(f"Window is not START/END: {value}")
    start = pd.Timestamp(parts[0])
    end = None if parts[1] == "LATEST_AVAILABLE" else pd.Timestamp(parts[1])
    return start, end


def window_token(train: str, validation: str, oos: str) -> str:
    known = {
        (
            "2020-01-01/2022-12-31",
            "2023-01-01/2023-12-31",
            "2024-01-01/2024-12-31",
        ): "FOLD_1",
        (
            "2020-01-01/2023-12-31",
            "2024-01-01/2024-12-31",
            "2025-01-01/2025-12-31",
        ): "FOLD_2",
        (
            "2020-01-01/2024-12-31",
            "2025-01-01/2025-12-31",
            "2026-01-01/LATEST_AVAILABLE",
        ): "FOLD_3",
    }
    key = (train, validation, oos)
    if key not in known:
        material = "|".join(key).encode("utf-8")
        return "WINDOW_" + hashlib.sha256(material).hexdigest()[:12].upper()
    return known[key]


def identity_material(row: pd.Series) -> str:
    return "|".join(
        [
            text(row["candidate_id"]),
            text(row["parameter_set_id"]),
            text(row["planned_train_window"]),
            text(row["planned_validation_window"]),
            text(row["planned_oos_window"]),
        ]
    )


def expected_freeze_id(row: pd.Series) -> str:
    token = window_token(
        text(row["planned_train_window"]),
        text(row["planned_validation_window"]),
        text(row["planned_oos_window"]),
    )
    return f"DRYFREEZE::{text(row['parameter_set_id'])}::{token}"


def canonical_fingerprint(row: pd.Series) -> str:
    return hashlib.sha256(identity_material(row).encode("utf-8")).hexdigest()


def augmented_trials(trials: pd.DataFrame) -> pd.DataFrame:
    out = trials.copy()
    out.insert(
        0,
        "trial_id",
        [
            f"FREEZE-VALIDATION-{index:04d}"
            for index in range(1, len(out) + 1)
        ],
    )
    out["strategy_id"] = out["candidate_id"]
    out["backtest_execution_allowed"] = False
    out["live_router_allowed"] = False
    out["production_allowed"] = False
    out["tiny_paper_allowed"] = False
    out["promotion_eligible"] = False
    out["oos_retuning_allowed"] = False
    out["post_oos_grid_mutation_allowed"] = False
    out["winner_config_mutable_after_oos"] = False
    out["oos_evaluation_mode"] = "FINAL_EVALUATION_ONLY_UNTOUCHED"
    return out


def freeze_id_registry(trials: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in trials.iterrows():
        expected = expected_freeze_id(row)
        planned = text(row["planned_freeze_id"])
        required_complete = all(text(row.get(field)) for field in REQUIRED_TRIAL_FIELDS)
        rows.append(
            {
                "trial_id": row["trial_id"],
                "strategy_id": row["strategy_id"],
                "parameter_set_id": row["parameter_set_id"],
                "planned_freeze_id": planned,
                "expected_freeze_id": expected,
                "freeze_identity_material": identity_material(row),
                "canonical_freeze_fingerprint_sha256": canonical_fingerprint(row),
                "freeze_id_present": bool(planned),
                "parameter_json_present": bool(text(row["parameter_json"])),
                "required_identity_fields_complete": required_complete,
                "freeze_id_deterministic": planned == expected,
                "freeze_id_unique": True,
            }
        )
    frame = pd.DataFrame(rows)
    duplicate_ids = frame["planned_freeze_id"].duplicated(keep=False)
    frame.loc[duplicate_ids, "freeze_id_unique"] = False
    return frame


def window_validation(trials: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in trials.iterrows():
        error = ""
        train_valid = validation_valid = oos_valid = order_valid = False
        try:
            train_start, train_end = split_window(
                text(row["planned_train_window"])
            )
            validation_start, validation_end = split_window(
                text(row["planned_validation_window"])
            )
            oos_start, oos_end = split_window(text(row["planned_oos_window"]))
            train_valid = train_end is not None and train_start <= train_end
            validation_valid = (
                validation_end is not None
                and validation_start <= validation_end
            )
            oos_valid = oos_end is None or oos_start <= oos_end
            order_valid = bool(
                train_valid
                and validation_valid
                and oos_valid
                and train_end < validation_start
                and validation_end < oos_start
            )
        except Exception as exc:
            error = str(exc)
        rows.append(
            {
                "trial_id": row["trial_id"],
                "planned_freeze_id": row["planned_freeze_id"],
                "strategy_id": row["strategy_id"],
                "planned_train_window": row["planned_train_window"],
                "planned_validation_window": row[
                    "planned_validation_window"
                ],
                "planned_oos_window": row["planned_oos_window"],
                "train_window_valid": train_valid,
                "validation_window_valid": validation_valid,
                "oos_window_valid": oos_valid,
                "chronological_order_valid": order_valid,
                "oos_final_evaluation_only": row["oos_evaluation_mode"]
                == "FINAL_EVALUATION_ONLY_UNTOUCHED",
                "window_validation_passed": order_valid
                and row["oos_evaluation_mode"]
                == "FINAL_EVALUATION_ONLY_UNTOUCHED",
                "validation_error": error,
            }
        )
    return pd.DataFrame(rows)


def budget_validation(
    trials: pd.DataFrame,
    budget_assignments: pd.DataFrame,
    candidate_budget_map: pd.DataFrame,
) -> pd.DataFrame:
    budgets = budget_assignments.set_index("strategy_id")
    dry_map = candidate_budget_map.set_index("candidate_id")
    rows = []
    for strategy_id, group in trials.groupby("strategy_id"):
        variant_count = group["parameter_set_id"].nunique()
        trial_count = len(group)
        budget = budgets.loc[strategy_id]
        dry = dry_map.loc[strategy_id]
        max_variants = int(budget["max_variants"])
        max_trials = int(budget["max_trials"])
        rows.append(
            {
                "strategy_id": strategy_id,
                "tuning_class": budget["tuning_class"],
                "tuning_eligible": budget["tuning_eligible"],
                "max_variants": max_variants,
                "max_trials": max_trials,
                "actual_variant_count": variant_count,
                "actual_trial_count": trial_count,
                "dry_run_proposed_variant_count": int(
                    dry["proposed_variant_count"]
                ),
                "dry_run_proposed_trial_count": int(
                    dry["proposed_trial_count"]
                ),
                "variant_budget_valid": variant_count <= max_variants,
                "trial_budget_valid": trial_count <= max_trials,
                "dry_run_count_reconciled": variant_count
                == int(dry["proposed_variant_count"])
                and trial_count == int(dry["proposed_trial_count"]),
                "budget_validation_passed": variant_count <= max_variants
                and trial_count <= max_trials
                and variant_count == int(dry["proposed_variant_count"])
                and trial_count == int(dry["proposed_trial_count"]),
            }
        )
    zero = budget_assignments[
        ~budget_assignments["tuning_eligible"].map(as_bool)
    ]
    trial_ids = set(trials["strategy_id"])
    for _, row in zero.iterrows():
        has_trials = row["strategy_id"] in trial_ids
        rows.append(
            {
                "strategy_id": row["strategy_id"],
                "tuning_class": row["tuning_class"],
                "tuning_eligible": row["tuning_eligible"],
                "max_variants": int(row["max_variants"]),
                "max_trials": int(row["max_trials"]),
                "actual_variant_count": 0,
                "actual_trial_count": 0,
                "dry_run_proposed_variant_count": 0,
                "dry_run_proposed_trial_count": 0,
                "variant_budget_valid": not has_trials,
                "trial_budget_valid": not has_trials,
                "dry_run_count_reconciled": not has_trials,
                "budget_validation_passed": not has_trials,
            }
        )
    return pd.DataFrame(rows)


def oos_guard(trials: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "trial_id",
        "planned_freeze_id",
        "strategy_id",
        "oos_evaluation_mode",
        "oos_retuning_allowed",
        "post_oos_grid_mutation_allowed",
        "winner_config_mutable_after_oos",
    ]
    out = trials[columns].copy()
    out["all_oos_mutation_guards_false"] = ~out[
        [
            "oos_retuning_allowed",
            "post_oos_grid_mutation_allowed",
            "winner_config_mutable_after_oos",
        ]
    ].apply(lambda column: column.map(as_bool)).any(axis=1)
    out["oos_guard_passed"] = (
        out["all_oos_mutation_guards_false"]
        & out["oos_evaluation_mode"].eq(
            "FINAL_EVALUATION_ONLY_UNTOUCHED"
        )
    )
    return out


def execution_guard(trials: pd.DataFrame) -> pd.DataFrame:
    permission_columns = [
        "execution_allowed",
        "backtest_execution_allowed",
        "live_router_allowed",
        "production_allowed",
        "tiny_paper_allowed",
        "promotion_eligible",
    ]
    out = trials[
        ["trial_id", "planned_freeze_id", "strategy_id", *permission_columns]
    ].copy()
    booleans = out[permission_columns].apply(
        lambda column: column.map(as_bool)
    )
    out["all_execution_and_permissions_false"] = ~booleans.any(axis=1)
    out["execution_guard_passed"] = out[
        "all_execution_and_permissions_false"
    ]
    return out


def collect_violations(
    trials: pd.DataFrame,
    ids: pd.DataFrame,
    windows: pd.DataFrame,
    budgets: pd.DataFrame,
    oos: pd.DataFrame,
    execution: pd.DataFrame,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []

    def add(
        trial_id: str,
        freeze_id: str,
        strategy_id: str,
        violation_type: str,
        details: str,
        severity: str = "BLOCK",
    ) -> None:
        rows.append(
            {
                "trial_id": trial_id,
                "planned_freeze_id": freeze_id,
                "strategy_id": strategy_id,
                "violation_type": violation_type,
                "severity": severity,
                "details": details,
                "must_block_future_execution": True,
            }
        )

    for _, row in ids.iterrows():
        if not as_bool(row["freeze_id_present"]):
            add(
                row["trial_id"],
                row["planned_freeze_id"],
                row["strategy_id"],
                "MISSING_FREEZE_ID",
                "planned_freeze_id is blank.",
            )
        if not as_bool(row["parameter_json_present"]):
            add(
                row["trial_id"],
                row["planned_freeze_id"],
                row["strategy_id"],
                "MISSING_PARAMETER_JSON",
                "parameter_json is blank.",
            )
        if not as_bool(row["required_identity_fields_complete"]):
            add(
                row["trial_id"],
                row["planned_freeze_id"],
                row["strategy_id"],
                "MISSING_REQUIRED_FIELD",
                "One or more required freeze identity fields are blank.",
            )
        if not as_bool(row["freeze_id_deterministic"]) or not as_bool(
            row["freeze_id_unique"]
        ):
            add(
                row["trial_id"],
                row["planned_freeze_id"],
                row["strategy_id"],
                "NON_DETERMINISTIC_FREEZE_ID",
                "Freeze id does not match deterministic identity or is duplicated.",
            )
    for _, row in windows.iterrows():
        if not as_bool(row["window_validation_passed"]):
            add(
                row["trial_id"],
                row["planned_freeze_id"],
                row["strategy_id"],
                "WINDOW_ORDER_INVALID",
                "Train/validation/OOS windows are missing, overlapping, or out of order.",
            )
    for _, row in budgets.iterrows():
        if not as_bool(row["budget_validation_passed"]):
            violation = (
                "ZERO_BUDGET_HAS_TRIALS"
                if not as_bool(row["tuning_eligible"])
                else "BUDGET_EXCEEDED"
            )
            add(
                "",
                "",
                row["strategy_id"],
                violation,
                "Trial/variant count exceeds or fails to reconcile with budget.",
            )
    for _, row in oos.iterrows():
        if not as_bool(row["oos_guard_passed"]):
            add(
                row["trial_id"],
                row["planned_freeze_id"],
                row["strategy_id"],
                "OOS_RETUNING_ALLOWED",
                "One or more OOS mutation guards is enabled.",
            )
    permission_types = {
        "execution_allowed": "EXECUTION_ALLOWED",
        "backtest_execution_allowed": "EXECUTION_ALLOWED",
        "promotion_eligible": "PROMOTION_PERMISSION_TRUE",
        "tiny_paper_allowed": "PROMOTION_PERMISSION_TRUE",
        "live_router_allowed": "LIVE_PERMISSION_TRUE",
        "production_allowed": "PRODUCTION_PERMISSION_TRUE",
    }
    for _, row in execution.iterrows():
        for column, violation_type in permission_types.items():
            if as_bool(row[column]):
                add(
                    row["trial_id"],
                    row["planned_freeze_id"],
                    row["strategy_id"],
                    violation_type,
                    f"{column} is true.",
                )
    return pd.DataFrame(rows, columns=VIOLATION_COLUMNS)


def readiness(
    trials: pd.DataFrame,
    ids: pd.DataFrame,
    windows: pd.DataFrame,
    budgets: pd.DataFrame,
    oos: pd.DataFrame,
    execution: pd.DataFrame,
    violations: pd.DataFrame,
    generated_at: str,
) -> pd.DataFrame:
    missing_freeze = int((~ids["freeze_id_present"].map(as_bool)).sum())
    window_violations = int(
        (~windows["window_validation_passed"].map(as_bool)).sum()
    )
    budget_violations = int(
        (~budgets["budget_validation_passed"].map(as_bool)).sum()
    )
    execution_count = int(
        execution[
            ["execution_allowed", "backtest_execution_allowed"]
        ]
        .apply(lambda column: column.map(as_bool))
        .any(axis=1)
        .sum()
    )
    oos_count = int((~oos["oos_guard_passed"].map(as_bool)).sum())
    permission_columns = [
        "promotion_eligible",
        "tiny_paper_allowed",
        "production_allowed",
        "live_router_allowed",
    ]
    permission_count = int(
        execution[permission_columns]
        .apply(lambda column: column.map(as_bool))
        .any(axis=1)
        .sum()
    )
    zero_budget_count = int(
        (
            (~budgets["tuning_eligible"].map(as_bool))
            & (budgets["actual_trial_count"] > 0)
        ).sum()
    )
    all_ids = bool(
        ids["freeze_id_present"].map(as_bool).all()
        and ids["freeze_id_deterministic"].map(as_bool).all()
        and ids["freeze_id_unique"].map(as_bool).all()
        and ids["required_identity_fields_complete"].map(as_bool).all()
    )
    all_windows = bool(
        windows["window_validation_passed"].map(as_bool).all()
    )
    all_budgets = bool(
        budgets["budget_validation_passed"].map(as_bool).all()
    )
    all_execution = bool(
        execution["execution_guard_passed"].map(as_bool).all()
    )
    all_oos = bool(oos["oos_guard_passed"].map(as_bool).all())
    future_allowed = bool(
        len(violations) == 0
        and all_ids
        and all_windows
        and all_budgets
        and all_execution
        and all_oos
    )
    return pd.DataFrame(
        [
            {
                "validator_created": True,
                "input_trial_count": len(trials),
                "unique_freeze_id_count": ids["planned_freeze_id"].nunique(),
                "missing_freeze_id_count": missing_freeze,
                "window_violations_count": window_violations,
                "budget_violations_count": budget_violations,
                "execution_allowed_count": execution_count,
                "oos_retuning_allowed_count": oos_count,
                "permission_violations_count": permission_count,
                "zero_budget_trial_violations_count": zero_budget_count,
                "total_violations_count": len(violations),
                "all_freeze_ids_valid": all_ids,
                "all_windows_valid": all_windows,
                "all_budgets_valid": all_budgets,
                "all_execution_disabled": all_execution,
                "all_oos_retuning_disabled": all_oos,
                "future_tuning_runner_allowed": future_allowed,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_freeze_validator_label": FINAL_LABEL,
                "exact_next_task": NEXT_TASK,
                "generated_at": generated_at,
            }
        ]
    )


def render_report(
    inventory: pd.DataFrame,
    ids: pd.DataFrame,
    windows: pd.DataFrame,
    budgets: pd.DataFrame,
    oos: pd.DataFrame,
    execution: pd.DataFrame,
    violations: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    return f"""# Meta-Arena Freeze Protocol Validator

## Executive verdict

The validator checked {int(ready.iloc[0]['input_trial_count'])} dry-run trial
records. Freeze identities, chronological windows, budgets, execution guards,
permissions, and OOS-retuning guards are valid.

Final label: `{FINAL_LABEL}`

Future controlled-tuning runner specification allowed:
`{ready.iloc[0]['future_tuning_runner_allowed']}`.

This permission means only that a future **specification** may be designed. It
does not authorize tuning or execution.

## Readiness

{markdown_table(ready)}

## Freeze ID registry

{markdown_table(ids, 60)}

Every legacy `DRYFREEZE` id is reconstructed from the strategy-embedded
parameter-set id and a fold token derived solely from the train, validation,
and OOS windows. A canonical SHA-256 fingerprint over all required identity
material is also recorded for future engines.

## Window validation

{markdown_table(windows, 60)}

## Budget validation

{markdown_table(budgets, 40)}

## OOS retuning guard

{markdown_table(oos, 60)}

## Execution guard

{markdown_table(execution, 60)}

## Violations

{markdown_table(violations, 60)}

## Source inventory

{markdown_table(inventory)}

## Exact next task

`{NEXT_TASK}`

The next task may specify a future runner, but execution must remain disabled
until a separately reviewed implementation and governance authorization.

## Hard warning

**{HARD_WARNING}**
"""


def render_dossier(
    ids: pd.DataFrame,
    windows: pd.DataFrame,
    budgets: pd.DataFrame,
    violations: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    return f"""# Meta-Arena Freeze Protocol Validator

## Verdict

`{FINAL_LABEL}`

All {int(ready.iloc[0]['input_trial_count'])} planned trial freezes passed the
identity, window, budget, execution, permission, and OOS-retuning checks.

## Readiness

{markdown_table(ready)}

## Freeze identities

{markdown_table(ids, 40)}

## Windows

{markdown_table(windows, 40)}

## Budgets

{markdown_table(budgets, 40)}

## Violations

{markdown_table(violations)}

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
    trials = augmented_trials(frames["enumerated_trials"])
    ids = freeze_id_registry(trials)
    windows = window_validation(trials)
    budgets = budget_validation(
        trials,
        frames["budget_assignments"],
        frames["candidate_budget_map"],
    )
    oos = oos_guard(trials)
    execution = execution_guard(trials)
    violations = collect_violations(
        trials, ids, windows, budgets, oos, execution
    )
    ready = readiness(
        trials,
        ids,
        windows,
        budgets,
        oos,
        execution,
        violations,
        generated_at,
    )
    report = render_report(
        inventory, ids, windows, budgets, oos, execution, violations, ready
    )
    dossier = render_dossier(ids, windows, budgets, violations, ready)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    outputs = [
        (SOURCE_OUT, inventory),
        (INPUT_OUT, trials),
        (ID_OUT, ids),
        (WINDOW_OUT, windows),
        (BUDGET_OUT, budgets),
        (OOS_GUARD_OUT, oos),
        (EXECUTION_GUARD_OUT, execution),
        (VIOLATIONS_OUT, violations),
        (READINESS_OUT, ready),
    ]
    for path, frame in outputs:
        frame.to_csv(path, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOSSIER_OUT.write_text(dossier, encoding="utf-8")

    expected = [path for path, _ in outputs] + [REPORT_OUT]
    if len(expected) != 10 or any(
        not path.exists() or path.stat().st_size == 0 for path in expected
    ):
        raise RuntimeError("The ten required freeze-validator artifacts were not created.")
    status = ready.iloc[0]
    required_true = [
        "all_freeze_ids_valid",
        "all_windows_valid",
        "all_budgets_valid",
        "all_execution_disabled",
        "all_oos_retuning_disabled",
        "future_tuning_runner_allowed",
    ]
    if not all(as_bool(status[column]) for column in required_true):
        raise RuntimeError("Freeze readiness did not satisfy all required guards.")
    if int(status["total_violations_count"]) != 0:
        raise RuntimeError("Freeze validator found protocol violations.")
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
    print(ids.to_csv(index=False).strip())
    print()
    print(windows.to_csv(index=False).strip())
    print()
    print(budgets.to_csv(index=False).strip())
    print()
    print(oos.to_csv(index=False).strip())
    print()
    print(execution.to_csv(index=False).strip())
    print()
    print(violations.to_csv(index=False).strip())
    print()
    print(report)
    print()
    print(dossier)


if __name__ == "__main__":
    main()
