"""Enumerate bounded Meta-Arena tuning manifests without executing trials.

This dry-run reads tuning eligibility and existing fixed-rule evidence, creates
static parameter-set and planned-fold records, and verifies hard budgets. It
does not import strategies, backtest, optimize, recompute performance, mutate
rules, or authorize execution.
"""

from __future__ import annotations

from datetime import datetime
import itertools
import json
from pathlib import Path
import sys
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
ARENA = REPORTS / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"
ELIGIBILITY = ARENA / "meta_arena_controlled_tuning_eligibility_reader"
TUNING_SPEC = ARENA / "meta_arena_controlled_tuning_runner_spec"
GATE = ARENA / "meta_arena_standalone_benchmark_gate_runner"
REGISTRY = ARENA / "candidate_registry_refresh"
OUT_DIR = ARENA / "meta_arena_dry_run_grid_enumerator"

INPUTS = {
    "eligibility_readiness": ELIGIBILITY / "meta_arena_tuning_eligibility_readiness.csv",
    "eligible_candidates": ELIGIBILITY / "meta_arena_tuning_eligible_candidates.csv",
    "zero_budget_candidates": ELIGIBILITY / "meta_arena_tuning_zero_budget_candidates.csv",
    "budget_assignments": ELIGIBILITY / "meta_arena_tuning_budget_assignments.csv",
    "allowed_modes": ELIGIBILITY / "meta_arena_tuning_allowed_modes.csv",
    "tuning_budget_policy": TUNING_SPEC / "meta_arena_tuning_budget_policy.csv",
    "parameter_grid_policy": TUNING_SPEC / "meta_arena_tuning_parameter_grid_policy.csv",
    "split_protocol": TUNING_SPEC / "meta_arena_tuning_train_validation_oos_protocol.csv",
    "freeze_protocol": TUNING_SPEC / "meta_arena_tuning_freeze_protocol.csv",
    "gate_results": GATE / "meta_arena_gate_role_aware_results.csv",
    "refreshed_registry": REGISTRY / "arena_candidate_registry_refreshed.csv",
    "pa52_sizing_grid": ARENA / "price_action_breakout_52w_position_sizing"
    / "price_action_52w_position_sizing_variant_grid.csv",
    "pa52_variant_inventory": ARENA / "price_action_breakout_52w_variant_router"
    / "pa52_variant_inventory.csv",
    "macd_variant_grid": ARENA / "macd_sma200_adapter" / "macd_sma200_variant_grid.csv",
    "supertrend_variant_grid": ARENA / "supertrend_adapter_v2"
    / "supertrend_v2_variant_grid.csv",
    "v08_reference": REPORTS / "governance" / "v0_8_post_cost_performance_table.csv",
    "old_pool_a_reference": REPORTS / "pit_universe"
    / "old_pool_a_archived_sim_trace_report_summary.csv",
}

SOURCE_OUT = OUT_DIR / "meta_arena_grid_source_inventory.csv"
INPUT_OUT = OUT_DIR / "meta_arena_grid_input_eligible_candidates.csv"
BUDGET_MAP_OUT = OUT_DIR / "meta_arena_grid_candidate_budget_map.csv"
CATALOG_OUT = OUT_DIR / "meta_arena_grid_parameter_catalog.csv"
TRIALS_OUT = OUT_DIR / "meta_arena_grid_enumerated_trials.csv"
COMPLIANCE_OUT = OUT_DIR / "meta_arena_grid_budget_compliance.csv"
RISK_OUT = OUT_DIR / "meta_arena_grid_overfit_risk_preview.csv"
ASSERTIONS_OUT = OUT_DIR / "meta_arena_grid_zero_execution_assertions.csv"
READINESS_OUT = OUT_DIR / "meta_arena_grid_readiness.csv"
REPORT_OUT = OUT_DIR / "meta_arena_dry_run_grid_enumerator_report.md"
DOSSIER_OUT = DOCS / "META_ARENA_DRY_RUN_GRID_ENUMERATOR.md"

FINAL_LABEL = "META_ARENA_DRY_RUN_GRID_ENUMERATOR_READY_ZERO_EXECUTION"
NEXT_TASK = "BUILD_META_ARENA_FREEZE_PROTOCOL_VALIDATOR"
HARD_WARNING = (
    "Dry-run manifests only. No backtest, grid execution, optimizer trial, "
    "metric recomputation, strategy-rule mutation, tiny paper, production "
    "routing, live trading, broker execution, or runtime mutation is authorized."
)

FOLDS = [
    {
        "fold_id": "FOLD_1",
        "train": "2020-01-01/2022-12-31",
        "validation": "2023-01-01/2023-12-31",
        "oos": "2024-01-01/2024-12-31",
    },
    {
        "fold_id": "FOLD_2",
        "train": "2020-01-01/2023-12-31",
        "validation": "2024-01-01/2024-12-31",
        "oos": "2025-01-01/2025-12-31",
    },
    {
        "fold_id": "FOLD_3",
        "train": "2020-01-01/2024-12-31",
        "validation": "2025-01-01/2025-12-31",
        "oos": "2026-01-01/LATEST_AVAILABLE",
    },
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


def canonical_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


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
    missing = [
        name for name, frame in frames.items()
        if not INPUTS[name].exists() or frame.empty
    ]
    if missing:
        raise RuntimeError(f"Required dry-run enumerator inputs missing: {missing}")
    ready = frames["eligibility_readiness"].iloc[0]
    if (
        not as_bool(ready["reader_created"])
        or ready["final_eligibility_reader_label"]
        != "META_ARENA_CONTROLLED_TUNING_ELIGIBILITY_READER_READY"
        or int(ready["candidate_count"]) != 28
        or int(ready["tuning_eligible_count"]) != 9
        or int(ready["zero_budget_count"]) != 19
    ):
        raise RuntimeError("Eligibility reader contract does not match dry-run input.")
    eligible = frames["eligible_candidates"]
    if len(eligible) != 9 or not eligible["tuning_eligible"].map(as_bool).all():
        raise RuntimeError("Eligible-candidate input contract changed.")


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
                "metrics_recomputed": False,
                "grid_executed": False,
                "source_role": (
                    "ELIGIBILITY_AND_BUDGET"
                    if name in {
                        "eligibility_readiness",
                        "eligible_candidates",
                        "zero_budget_candidates",
                        "budget_assignments",
                        "allowed_modes",
                    }
                    else (
                        "POLICY"
                        if name in {
                            "tuning_budget_policy",
                            "parameter_grid_policy",
                            "split_protocol",
                            "freeze_protocol",
                        }
                        else "CANDIDATE_FIXED_RULE_REFERENCE"
                    )
                ),
            }
            for name, path in INPUTS.items()
        ]
    )


def proposed_sets(strategy_id: str) -> list[dict[str, Any]]:
    if strategy_id == "PRICE_ACTION_BREAKOUT_52W":
        return [
            {
                "volatility_skip_threshold": threshold,
                "sizing_rule": sizing,
                "fill_scenario": "NEXT_CLOSE_DELAYED_FIXED_NOT_OPTIMIZED",
            }
            for threshold, sizing in itertools.product(
                [20, 25, 30],
                [
                    "D_NIFTY_HALF_BELOW200",
                    "C_DD_TIERED",
                    "BASE_EXISTING",
                ],
            )
        ]
    if strategy_id == "PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF":
        return [
            {
                "router_policy": policy,
                "fill_scenario": "NEXT_CLOSE_DELAYED_COMMON_CAPITAL_FIXED",
            }
            for policy in [
                "ROUTER_C_EXISTING",
                "ROUTER_C_CONSERVATIVE_RISK_OFF",
                "ROUTER_C_PRIMARY_FALLBACK",
            ]
        ]
    if strategy_id == "PRICE_ACTION_BREAKOUT_52W_ATR2_LOW_DD":
        return [
            {
                "risk_overlay": "ATR2_FIXED",
                "sizing_rule": sizing,
                "fill_scenario": "NEXT_CLOSE_DELAYED_REBUILT_FIXED",
            }
            for sizing in [
                "BASE_EXISTING",
                "D_NIFTY_HALF_BELOW200",
                "C_DD_TIERED",
            ]
        ]
    if strategy_id == "PRICE_ACTION_BREAKOUT_52W_COMBO_ATR3_PARTIAL25":
        return [
            {
                "risk_overlay": "ATR3_FIXED",
                "partial_exit_fraction": fraction,
                "fill_scenario": "NEXT_CLOSE_DELAYED_REBUILT_FIXED",
            }
            for fraction in [0.15, 0.25, 0.35]
        ]
    if strategy_id == "SUPERTREND_V2_ST14_CAPACITY_UNLEVERED":
        return [
            {
                "supertrend_reference": "ST_14_3",
                "fill_scenario": fill,
                "capacity_contract": "CAP20L_MAX40_50K_FIXED",
                "pa52_helper_role": "DISABLED",
            }
            for fill in ["NEXT_CLOSE", "NEXT_OPEN_DIAGNOSTIC"]
        ]
    if strategy_id == "SUPERTREND_V2_ST7_STANDALONE":
        return [
            {
                "supertrend_reference": "ST_7_3",
                "fill_scenario": fill,
                "pa52_helper_role": "DISABLED",
            }
            for fill in ["NEXT_CLOSE", "NEXT_OPEN_DIAGNOSTIC"]
        ]
    if strategy_id == "V0_8_SIMPLE_CORE":
        return [
            {
                "system_variant": "V0_8_SIMPLE_CORE_FIXED_REFERENCE",
                "parameter_mutation": "NONE",
            }
        ]
    if strategy_id == "V0_8_CORE_PLUS_LOWVOL_5":
        return [
            {
                "system_variant": "V0_8_CORE_PLUS_LOWVOL_5_FIXED_REFERENCE",
                "parameter_mutation": "NONE",
            }
        ]
    if strategy_id == "MACD_SMA200_TREND":
        return [
            {
                "entry_rule_family": entry,
                "exit_rule_family": exit_rule,
                "macd_parameters": "12_26_9_FIXED",
                "sma_period": 200,
                "fill_scenario": "NEXT_CLOSE_FIXED",
            }
            for entry, exit_rule in itertools.product(
                [
                    "BULLISH_SIGNAL_CROSS",
                    "HISTOGRAM_TURNS_POSITIVE",
                    "ZERO_LINE_CROSS",
                ],
                [
                    "MACD_BEARISH_CROSS",
                    "SMA200_BREAK",
                    "ATR14_TRAILING_3X",
                ],
            )
        ]
    raise RuntimeError(f"No dry-run catalogue contract for eligible candidate {strategy_id}.")


def parameter_count(payload: dict[str, Any]) -> int:
    fixed_markers = ("FIXED", "DISABLED", "NONE", "DIAGNOSTIC")
    fixed_contract_keys = {
        "fill_scenario",
        "macd_parameters",
        "sma_period",
        "capacity_contract",
        "pa52_helper_role",
        "supertrend_reference",
        "system_variant",
        "parameter_mutation",
        "risk_overlay",
    }
    return sum(
        1
        for key, value in payload.items()
        if key not in fixed_contract_keys
        if not any(marker in str(value).upper() for marker in fixed_markers)
    )


def parameter_catalog(
    eligible: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, list[dict[str, Any]]]]:
    rows = []
    sets_by_candidate: dict[str, list[dict[str, Any]]] = {}
    for candidate in eligible.to_dict("records"):
        strategy_id = candidate["strategy_id"]
        sets = proposed_sets(strategy_id)
        sets_by_candidate[strategy_id] = sets
        options: dict[str, list[Any]] = {}
        for payload in sets:
            for key, value in payload.items():
                options.setdefault(key, [])
                if value not in options[key]:
                    options[key].append(value)
        for parameter_name, values in options.items():
            rows.append(
                {
                    "candidate_id": strategy_id,
                    "strategy_family": candidate["family"],
                    "tuning_class": candidate["tuning_class"],
                    "allowed_mode": candidate["allowed_tuning_mode"],
                    "parameter_name": parameter_name,
                    "proposed_values_json": json.dumps(values, separators=(",", ":")),
                    "value_count": len(values),
                    "parameter_semantics_fixed": True,
                    "dynamic_mutation_allowed": False,
                    "execution_assumption_parameter": parameter_name
                    in {"fill_scenario", "capacity_contract"},
                    "catalogue_only": True,
                }
            )
    return pd.DataFrame(rows), sets_by_candidate


def risk_level(
    candidate: dict[str, Any], variant_count: int, trial_count: int, max_param_count: int
) -> tuple[str, list[str]]:
    reasons = []
    points = 0
    starting = text(candidate["overfit_risk_starting_level"]).upper()
    if "HIGH" in starting:
        points += 3
        reasons.append("PRIOR_HIGH_OR_SANITY_WARNING")
    elif "MEDIUM" in starting:
        points += 2
        reasons.append("PRIOR_MEDIUM_WARNING")
    if variant_count > 12 or trial_count > 36:
        points += 2
        reasons.append("LARGE_PLANNED_CATALOGUE")
    elif variant_count > 6 or trial_count > 18:
        points += 1
        reasons.append("MODERATE_PLANNED_CATALOGUE")
    if max_param_count > 2:
        points += 2
        reasons.append("PARAMETER_COUNT_ABOVE_TWO")
    if candidate["priority"] == "P2":
        points += 1
        reasons.append("LOW_PRIORITY_RETAINED")
    if candidate["benchmark_gate_decision"] in {
        "PASS_WATCH_ALTERNATE",
        "PASS_LOW_DD_OR_DIVERSIFICATION",
        "RETAIN_LOW_PRIORITY_UNDERPERFORMER",
    }:
        points += 1
        reasons.append("WATCH_OR_UNDERPERFORMER")
    if points >= 6:
        return "HIGH", reasons
    if points >= 2:
        return "MEDIUM", reasons
    return "LOW", reasons


def enumerate_trials(
    eligible: pd.DataFrame,
    sets_by_candidate: dict[str, list[dict[str, Any]]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    trial_rows = []
    risk_rows = []
    for candidate in eligible.to_dict("records"):
        strategy_id = candidate["strategy_id"]
        sets = sets_by_candidate[strategy_id]
        max_param_count = max(parameter_count(payload) for payload in sets)
        planned_trials = len(sets) * len(FOLDS)
        risk, reasons = risk_level(
            candidate, len(sets), planned_trials, max_param_count
        )
        risk_rows.append(
            {
                "candidate_id": strategy_id,
                "tuning_class": candidate["tuning_class"],
                "priority": candidate["priority"],
                "planned_variant_count": len(sets),
                "planned_trial_count": planned_trials,
                "max_parameter_count": max_param_count,
                "starting_overfit_risk": candidate["overfit_risk_starting_level"],
                "overfit_risk_preview": risk,
                "risk_reasons": ";".join(reasons),
                "metric_recomputed": False,
            }
        )
        for set_index, payload in enumerate(sets, 1):
            parameter_set_id = f"{strategy_id}__SET_{set_index:02d}"
            count = parameter_count(payload)
            for fold in FOLDS:
                trial_rows.append(
                    {
                        "candidate_id": strategy_id,
                        "strategy_family": candidate["family"],
                        "tuning_class": candidate["tuning_class"],
                        "allowed_mode": candidate["allowed_tuning_mode"],
                        "parameter_set_id": parameter_set_id,
                        "parameter_json": canonical_json(payload),
                        "parameter_count": count,
                        "planned_train_window": fold["train"],
                        "planned_validation_window": fold["validation"],
                        "planned_oos_window": fold["oos"],
                        "planned_freeze_id": (
                            f"DRYFREEZE::{parameter_set_id}::{fold['fold_id']}"
                        ),
                        "overfit_risk_preview": risk,
                        "budget_compliant": (
                            len(sets) <= int(candidate["max_variants"])
                            and planned_trials <= int(candidate["max_trials"])
                        ),
                        "execution_allowed": False,
                        "fold_id": fold["fold_id"],
                        "metrics_computed": False,
                        "winner_selected": False,
                        "grid_mutation_allowed": False,
                    }
                )
    return pd.DataFrame(trial_rows), pd.DataFrame(risk_rows)


def budget_map(
    eligible: pd.DataFrame,
    zero: pd.DataFrame,
    trials: pd.DataFrame,
) -> pd.DataFrame:
    rows = []
    for candidate in eligible.to_dict("records"):
        candidate_trials = trials[trials["candidate_id"] == candidate["strategy_id"]]
        rows.append(
            {
                "candidate_id": candidate["strategy_id"],
                "strategy_family": candidate["family"],
                "tuning_eligible": True,
                "tuning_class": candidate["tuning_class"],
                "allowed_mode": candidate["allowed_tuning_mode"],
                "max_variants": int(candidate["max_variants"]),
                "max_trials": int(candidate["max_trials"]),
                "proposed_variant_count": candidate_trials["parameter_set_id"].nunique(),
                "proposed_trial_count": len(candidate_trials),
                "zero_budget_reason": "",
                "execution_allowed": False,
            }
        )
    for candidate in zero.to_dict("records"):
        rows.append(
            {
                "candidate_id": candidate["strategy_id"],
                "strategy_family": candidate["family"],
                "tuning_eligible": False,
                "tuning_class": candidate["tuning_class"],
                "allowed_mode": candidate["allowed_tuning_mode"],
                "max_variants": 0,
                "max_trials": 0,
                "proposed_variant_count": 0,
                "proposed_trial_count": 0,
                "zero_budget_reason": candidate["zero_budget_reason"],
                "execution_allowed": False,
            }
        )
    return pd.DataFrame(rows)


def compliance_table(budget_map_frame: pd.DataFrame) -> pd.DataFrame:
    out = budget_map_frame.copy()
    out["variant_budget_compliant"] = (
        out["proposed_variant_count"] <= out["max_variants"]
    )
    out["trial_budget_compliant"] = (
        out["proposed_trial_count"] <= out["max_trials"]
    )
    out["all_budget_compliant"] = (
        out["variant_budget_compliant"] & out["trial_budget_compliant"]
    )
    out["budget_violation_reason"] = ""
    out.loc[~out["variant_budget_compliant"], "budget_violation_reason"] = (
        "PROPOSED_VARIANTS_EXCEED_MAX"
    )
    out.loc[~out["trial_budget_compliant"], "budget_violation_reason"] = (
        out["budget_violation_reason"].where(
            out["budget_violation_reason"].eq(""),
            out["budget_violation_reason"] + ";",
        )
        + "PROPOSED_TRIALS_EXCEED_MAX"
    )
    out["would_refuse_execution_if_violation"] = True
    return out


def zero_execution_assertions(
    trials: pd.DataFrame, budget_map_frame: pd.DataFrame
) -> pd.DataFrame:
    checks = [
        ("NO_BACKTEST_EXECUTION", True, "No strategy or backtest module imported."),
        ("NO_OPTIMIZER_TRIAL_EXECUTION", True, "All trial rows are plans only."),
        ("ALL_EXECUTION_ALLOWED_FALSE", not trials["execution_allowed"].map(as_bool).any(), "Every planned trial blocks execution."),
        ("NO_METRICS_COMPUTED", not trials["metrics_computed"].map(as_bool).any(), "No performance metric was recomputed."),
        ("NO_WINNER_SELECTED", not trials["winner_selected"].map(as_bool).any(), "No parameter set was ranked or selected."),
        ("NO_GRID_MUTATION", not trials["grid_mutation_allowed"].map(as_bool).any(), "Catalogue is immutable after enumeration."),
        ("ZERO_BUDGET_HAS_ZERO_PROPOSALS", bool(
            budget_map_frame.loc[
                ~budget_map_frame["tuning_eligible"].map(as_bool),
                ["proposed_variant_count", "proposed_trial_count"],
            ].eq(0).all().all()
        ), "All zero-budget candidates have zero planned work."),
        ("NO_STRATEGY_RULE_MUTATION", True, "Existing rule identities are referenced, not changed."),
        ("NO_LIVE_OR_PRODUCTION_AUTHORITY", True, "Dry-run output grants no deployment permission."),
    ]
    return pd.DataFrame(
        checks, columns=["assertion_id", "assertion_passed", "evidence"]
    )


def readiness(
    eligible: pd.DataFrame,
    zero: pd.DataFrame,
    trials: pd.DataFrame,
    compliance: pd.DataFrame,
    risk: pd.DataFrame,
    generated_at: str,
) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "enumerator_created": True,
                "candidate_count": len(eligible) + len(zero),
                "eligible_candidate_count": len(eligible),
                "zero_budget_candidate_count": len(zero),
                "planned_trial_count": len(trials),
                "budget_violations_count": int(
                    (~compliance["all_budget_compliant"].map(as_bool)).sum()
                ),
                "execution_allowed_count": int(
                    trials["execution_allowed"].map(as_bool).sum()
                ),
                "all_execution_allowed_false": not trials[
                    "execution_allowed"
                ].map(as_bool).any(),
                "all_budget_compliant": compliance[
                    "all_budget_compliant"
                ].map(as_bool).all(),
                "overfit_high_count": int(
                    risk["overfit_risk_preview"].eq("HIGH").sum()
                ),
                "low_priority_retention_supported": True,
                "benchmark_underperformance_deletes_candidate": False,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_grid_enumerator_label": FINAL_LABEL,
                "exact_next_task": NEXT_TASK,
                "generated_at": generated_at,
            }
        ]
    )


def render_report(
    inventory: pd.DataFrame,
    eligible: pd.DataFrame,
    budget_map_frame: pd.DataFrame,
    catalog: pd.DataFrame,
    trials: pd.DataFrame,
    compliance: pd.DataFrame,
    risk: pd.DataFrame,
    assertions: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    return f"""# Meta-Arena Dry-Run Grid Enumerator

## Executive verdict

The v0.2.2 enumerator created immutable planned manifests for
{len(eligible)} eligible candidates. It proposed
{trials['parameter_set_id'].nunique()} unique parameter sets and
{len(trials)} chronological fold records. No grid or trial was executed.

Final label: `{FINAL_LABEL}`

## Candidate design

- PA52 uses a tiny conservative neighbourhood around validated volatility and
  sizing choices; fill is fixed and not optimized.
- MACD/SMA200 uses structural entry/exit families with MACD 12/26/9 and SMA200
  fixed.
- Supertrend uses only ST_7_3 and ST_14_3 references; PA52 helper roles remain
  disabled.
- V0.8 candidates are fixed benchmark manifests with no parameter mutation.
- The P2 Supertrend record receives only two reference manifests and six folds.

## Readiness

{markdown_table(ready)}

## Candidate budget map

{markdown_table(budget_map_frame, 40)}

## Parameter catalogue

{markdown_table(catalog, 60)}

## Enumerated trial plans

{markdown_table(trials, 60)}

## Budget compliance

{markdown_table(compliance, 40)}

## Overfit risk preview

{markdown_table(risk, 40)}

The risk preview is static. It uses catalogue size, parameter count, priority,
prior OOS/WF/concentration warnings, and low-priority status; it does not use
or recompute strategy performance.

## Zero-execution assertions

{markdown_table(assertions)}

## Source inventory

{markdown_table(inventory)}

## Exact next task

`{NEXT_TASK}`

Validate that every planned freeze record contains the required configuration,
data cutoff, benchmark, role, universe, cost, fill, and selection-score fields.

## Hard warning

**{HARD_WARNING}**
"""


def render_dossier(
    budget_map_frame: pd.DataFrame,
    catalog: pd.DataFrame,
    compliance: pd.DataFrame,
    assertions: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    return f"""# Meta-Arena Dry-Run Grid Enumerator

## Verdict

`{FINAL_LABEL}`

The enumerator writes planned manifests only. It does not tune or execute.

## Readiness

{markdown_table(ready)}

## Budget assignments

{markdown_table(budget_map_frame, 40)}

## Static catalogue

{markdown_table(catalog, 60)}

## Compliance

{markdown_table(compliance, 40)}

## Zero execution

{markdown_table(assertions)}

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
    eligible = frames["eligible_candidates"].copy()
    zero = frames["zero_budget_candidates"].copy()
    catalog, sets_by_candidate = parameter_catalog(eligible)
    trials, risk = enumerate_trials(eligible, sets_by_candidate)
    budget_map_frame = budget_map(eligible, zero, trials)
    compliance = compliance_table(budget_map_frame)
    assertions = zero_execution_assertions(trials, budget_map_frame)
    ready = readiness(
        eligible, zero, trials, compliance, risk, generated_at
    )
    report = render_report(
        inventory,
        eligible,
        budget_map_frame,
        catalog,
        trials,
        compliance,
        risk,
        assertions,
        ready,
    )
    dossier = render_dossier(
        budget_map_frame, catalog, compliance, assertions, ready
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    outputs = [
        (SOURCE_OUT, inventory),
        (INPUT_OUT, eligible),
        (BUDGET_MAP_OUT, budget_map_frame),
        (CATALOG_OUT, catalog),
        (TRIALS_OUT, trials),
        (COMPLIANCE_OUT, compliance),
        (RISK_OUT, risk),
        (ASSERTIONS_OUT, assertions),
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
        raise RuntimeError("The ten required dry-run enumerator artifacts were not created.")
    if set(trials["candidate_id"]) != set(eligible["strategy_id"]):
        raise RuntimeError("Eligible candidates and enumerated trial candidates differ.")
    if not trials["budget_compliant"].map(as_bool).all():
        raise RuntimeError("A planned trial belongs to a budget-violating catalogue.")
    if not compliance["all_budget_compliant"].map(as_bool).all():
        raise RuntimeError("Candidate budget compliance failed.")
    if trials["execution_allowed"].map(as_bool).any():
        raise RuntimeError("A dry-run trial unexpectedly permits execution.")
    if trials["metrics_computed"].map(as_bool).any():
        raise RuntimeError("A dry-run trial unexpectedly computed metrics.")
    if not assertions["assertion_passed"].map(as_bool).all():
        failed = assertions.loc[
            ~assertions["assertion_passed"].map(as_bool), "assertion_id"
        ].tolist()
        raise RuntimeError(f"Zero-execution assertion failed: {failed}")
    zero_rows = budget_map_frame[
        ~budget_map_frame["tuning_eligible"].map(as_bool)
    ]
    if not zero_rows[
        ["proposed_variant_count", "proposed_trial_count"]
    ].eq(0).all().all():
        raise RuntimeError("Zero-budget candidate received a proposed grid.")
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
    print(budget_map_frame.to_csv(index=False).strip())
    print()
    print(catalog.to_csv(index=False).strip())
    print()
    print(trials.head(60).to_csv(index=False).strip())
    print()
    print(compliance.to_csv(index=False).strip())
    print()
    print(risk.to_csv(index=False).strip())
    print()
    print(assertions.to_csv(index=False).strip())
    print()
    print(report)
    print()
    print(dossier)


if __name__ == "__main__":
    main()
