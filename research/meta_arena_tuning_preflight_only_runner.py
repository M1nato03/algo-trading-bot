"""Research-only Meta-Arena tuning preflight runner.

This runner validates whether a future controlled-tuning run is allowed to
proceed to a later dry-run orchestrator. It performs no optimization, tuning,
backtests, parameter search, OOS execution, walk-forward execution, broker
calls, paper trading, production mutation, runtime mutation, or source report
mutation.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import hashlib
import sys

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARENA = ROOT / "reports" / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"

EXEC_SPEC = ARENA / "meta_arena_controlled_tuning_execution_runner_spec"
FREEZE = ARENA / "meta_arena_freeze_protocol_validator"
GRID = ARENA / "meta_arena_dry_run_grid_enumerator"
ELIGIBILITY = ARENA / "meta_arena_controlled_tuning_eligibility_reader"
REGISTRY = ARENA / "candidate_registry_refresh"
OUT_DIR = ARENA / "meta_arena_tuning_preflight_only_runner"

INPUTS = {
    "execution_spec_readiness": EXEC_SPEC / "meta_arena_execution_spec_readiness.csv",
    "execution_permission_guards": EXEC_SPEC / "meta_arena_execution_permission_guards.csv",
    "execution_preflight_checks": EXEC_SPEC / "meta_arena_execution_preflight_checks.csv",
    "freeze_readiness": FREEZE / "meta_arena_freeze_readiness.csv",
    "freeze_id_registry": FREEZE / "meta_arena_freeze_id_registry.csv",
    "freeze_budget_validation": FREEZE / "meta_arena_freeze_budget_validation.csv",
    "freeze_execution_guard": FREEZE / "meta_arena_freeze_execution_guard.csv",
    "freeze_oos_retuning_guard": FREEZE / "meta_arena_freeze_oos_retuning_guard.csv",
    "freeze_violations": FREEZE / "meta_arena_freeze_protocol_violations.csv",
    "grid_readiness": GRID / "meta_arena_grid_readiness.csv",
    "grid_enumerated_trials": GRID / "meta_arena_grid_enumerated_trials.csv",
    "grid_parameter_catalog": GRID / "meta_arena_grid_parameter_catalog.csv",
    "grid_budget_compliance": GRID / "meta_arena_grid_budget_compliance.csv",
    "eligible_candidates": ELIGIBILITY / "meta_arena_tuning_eligible_candidates.csv",
    "budget_assignments": ELIGIBILITY / "meta_arena_tuning_budget_assignments.csv",
    "eligibility_readiness": ELIGIBILITY / "meta_arena_tuning_eligibility_readiness.csv",
    "refreshed_registry": REGISTRY / "arena_candidate_registry_refreshed.csv",
}

SUMMARY_OUT = OUT_DIR / "preflight_summary.csv"
DECISIONS_OUT = OUT_DIR / "candidate_decisions.csv"
BLOCKED_OUT = OUT_DIR / "blocked_candidates.csv"
WATCH_OUT = OUT_DIR / "watch_candidates.csv"
FREEZE_COVERAGE_OUT = OUT_DIR / "freeze_coverage.csv"
MANIFEST_COVERAGE_OUT = OUT_DIR / "manifest_coverage.csv"
BUDGET_OUT = OUT_DIR / "budget_readiness.csv"
LINEAGE_OUT = OUT_DIR / "lineage_validation.csv"
FUTURE_MANIFEST_OUT = OUT_DIR / "future_run_manifest_snapshot.csv"
REPORT_OUT = OUT_DIR / "full_report.md"
DOSSIER_OUT = DOCS / "META_ARENA_TUNING_PREFLIGHT_ONLY_RUNNER.md"

FINAL_LABEL = "META_ARENA_TUNING_PREFLIGHT_ONLY_RUNNER_READY_ZERO_EXECUTION"
NEXT_TASK = "BUILD_META_ARENA_CONTROLLED_TUNING_DRY_RUN_ORCHESTRATOR"
PERMISSION_COLUMNS = [
    "production_allowed",
    "live_router_allowed",
    "broker_allowed",
    "paper_trading_allowed",
    "execution_allowed",
    "tuning_allowed",
]
HARD_WARNING = (
    "Preflight-only. No optimization, tuning, backtest, parameter search, "
    "OOS execution, walk-forward execution, broker call, paper trading, "
    "production mutation, runtime mutation, order placement, or live routing "
    "is authorized."
)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path.resolve()).replace("\\", "/")


def as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def safe_int(value: object, default: int = 0) -> int:
    try:
        if pd.isna(value):
            return default
        return int(value)
    except Exception:
        return default


def cell(frame: pd.DataFrame, column: str, default: object = "") -> object:
    if frame.empty or column not in frame.columns:
        return default
    return frame.iloc[0].get(column, default)


def markdown_table(frame: pd.DataFrame, max_rows: int = 80) -> str:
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


def validate_required_inputs(frames: dict[str, pd.DataFrame]) -> None:
    missing = []
    for name, path in INPUTS.items():
        if not path.exists() or path.stat().st_size == 0:
            missing.append(name)
        elif name != "freeze_violations" and frames[name].empty:
            missing.append(name)
    if missing:
        raise RuntimeError(f"Missing required preflight inputs: {missing}")

    execution = frames["execution_spec_readiness"]
    freeze = frames["freeze_readiness"]
    grid = frames["grid_readiness"]
    eligibility = frames["eligibility_readiness"]
    if cell(execution, "final_execution_spec_label") != "META_ARENA_CONTROLLED_TUNING_EXECUTION_RUNNER_SPEC_READY":
        raise RuntimeError("Execution runner spec readiness label mismatch.")
    if cell(execution, "exact_next_task") != "BUILD_META_ARENA_TUNING_PREFLIGHT_ONLY_RUNNER":
        raise RuntimeError("Execution runner spec does not point to this preflight task.")
    if cell(freeze, "final_freeze_validator_label") != "META_ARENA_FREEZE_PROTOCOL_VALIDATOR_READY":
        raise RuntimeError("Freeze validator readiness label mismatch.")
    if safe_int(cell(freeze, "total_violations_count")) != 0:
        raise RuntimeError("Freeze validator reports violations.")
    if cell(grid, "final_grid_enumerator_label") != "META_ARENA_DRY_RUN_GRID_ENUMERATOR_READY_ZERO_EXECUTION":
        raise RuntimeError("Dry-run grid readiness label mismatch.")
    if not as_bool(cell(eligibility, "reader_created", True)):
        raise RuntimeError("Eligibility reader readiness is not created.")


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
                "mutated": False,
            }
            for name, path in INPUTS.items()
        ]
    )


def build_budget_readiness(
    eligible: pd.DataFrame,
    grid_budget: pd.DataFrame,
    freeze_budget: pd.DataFrame,
) -> pd.DataFrame:
    rows = []
    for _, candidate in eligible.iterrows():
        sid = candidate["strategy_id"]
        gb = grid_budget[grid_budget["candidate_id"] == sid]
        fb = freeze_budget[freeze_budget["strategy_id"] == sid]
        gb_row = gb.iloc[0].to_dict() if not gb.empty else {}
        fb_row = fb.iloc[0].to_dict() if not fb.empty else {}
        rows.append(
            {
                "strategy_id": sid,
                "tuning_class": candidate.get("tuning_class", ""),
                "max_variants": safe_int(candidate.get("max_variants")),
                "max_trials": safe_int(candidate.get("max_trials")),
                "proposed_variant_count": safe_int(
                    gb_row.get("proposed_variant_count", fb_row.get("actual_variant_count", 0))
                ),
                "proposed_trial_count": safe_int(
                    gb_row.get("proposed_trial_count", fb_row.get("actual_trial_count", 0))
                ),
                "variant_budget_compliant": as_bool(
                    gb_row.get("variant_budget_compliant", fb_row.get("variant_budget_valid", False))
                ),
                "trial_budget_compliant": as_bool(
                    gb_row.get("trial_budget_compliant", fb_row.get("trial_budget_valid", False))
                ),
                "dry_run_count_reconciled": as_bool(
                    fb_row.get("dry_run_count_reconciled", False)
                )
                if fb_row
                else False,
                "all_budget_compliant": as_bool(
                    gb_row.get("all_budget_compliant", fb_row.get("budget_validation_passed", False))
                ),
                "budget_violation_reason": gb_row.get("budget_violation_reason", ""),
            }
        )
    return pd.DataFrame(rows)


def build_manifest_coverage(eligible: pd.DataFrame, trials: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, candidate in eligible.iterrows():
        sid = candidate["strategy_id"]
        subset = trials[trials["candidate_id"] == sid]
        rows.append(
            {
                "strategy_id": sid,
                "manifest_trial_count": len(subset),
                "manifest_variant_count": subset["parameter_set_id"].nunique()
                if "parameter_set_id" in subset.columns
                else 0,
                "fold_count": subset["fold_id"].nunique()
                if "fold_id" in subset.columns
                else 0,
                "budget_compliant_rows": int(subset["budget_compliant"].map(as_bool).sum())
                if "budget_compliant" in subset.columns
                else 0,
                "execution_allowed_rows": int(subset["execution_allowed"].map(as_bool).sum())
                if "execution_allowed" in subset.columns
                else 0,
                "metrics_computed_rows": int(subset["metrics_computed"].map(as_bool).sum())
                if "metrics_computed" in subset.columns
                else 0,
                "winner_selected_rows": int(subset["winner_selected"].map(as_bool).sum())
                if "winner_selected" in subset.columns
                else 0,
                "grid_mutation_allowed_rows": int(subset["grid_mutation_allowed"].map(as_bool).sum())
                if "grid_mutation_allowed" in subset.columns
                else 0,
                "manifest_coverage_passed": len(subset) > 0
                and (
                    "budget_compliant" not in subset.columns
                    or bool(subset["budget_compliant"].map(as_bool).all())
                )
                and (
                    "execution_allowed" not in subset.columns
                    or not bool(subset["execution_allowed"].map(as_bool).any())
                )
                and (
                    "metrics_computed" not in subset.columns
                    or not bool(subset["metrics_computed"].map(as_bool).any())
                )
                and (
                    "winner_selected" not in subset.columns
                    or not bool(subset["winner_selected"].map(as_bool).any())
                )
                and (
                    "grid_mutation_allowed" not in subset.columns
                    or not bool(subset["grid_mutation_allowed"].map(as_bool).any())
                ),
            }
        )
    return pd.DataFrame(rows)


def build_freeze_coverage(
    eligible: pd.DataFrame,
    trials: pd.DataFrame,
    freeze_ids: pd.DataFrame,
    execution_guard: pd.DataFrame,
    oos_guard: pd.DataFrame,
) -> pd.DataFrame:
    rows = []
    for _, candidate in eligible.iterrows():
        sid = candidate["strategy_id"]
        t = trials[trials["candidate_id"] == sid]
        f = freeze_ids[freeze_ids["strategy_id"] == sid]
        e = execution_guard[execution_guard["strategy_id"] == sid]
        o = oos_guard[oos_guard["strategy_id"] == sid]
        manifest_ids = set(t.get("planned_freeze_id", pd.Series(dtype=str)).dropna())
        freeze_ids_present = set(f.get("planned_freeze_id", pd.Series(dtype=str)).dropna())
        missing = sorted(manifest_ids - freeze_ids_present)
        extra = sorted(freeze_ids_present - manifest_ids)
        rows.append(
            {
                "strategy_id": sid,
                "manifest_trial_count": len(t),
                "freeze_record_count": len(f),
                "manifest_freeze_ids": len(manifest_ids),
                "validated_freeze_ids": len(freeze_ids_present),
                "missing_freeze_count": len(missing),
                "extra_freeze_count": len(extra),
                "all_freeze_ids_present": len(missing) == 0 and len(manifest_ids) > 0,
                "all_freeze_ids_deterministic": bool(f["freeze_id_deterministic"].map(as_bool).all())
                if not f.empty and "freeze_id_deterministic" in f.columns
                else False,
                "all_freeze_ids_unique": bool(f["freeze_id_unique"].map(as_bool).all())
                if not f.empty and "freeze_id_unique" in f.columns
                else False,
                "all_identity_fields_complete": bool(
                    f["required_identity_fields_complete"].map(as_bool).all()
                )
                if not f.empty and "required_identity_fields_complete" in f.columns
                else False,
                "execution_guard_passed": bool(e["execution_guard_passed"].map(as_bool).all())
                if not e.empty and "execution_guard_passed" in e.columns
                else False,
                "oos_guard_passed": bool(o["oos_guard_passed"].map(as_bool).all())
                if not o.empty and "oos_guard_passed" in o.columns
                else False,
                "freeze_coverage_passed": len(missing) == 0
                and len(manifest_ids) > 0
                and not f.empty
                and bool(f["freeze_id_deterministic"].map(as_bool).all())
                and bool(f["freeze_id_unique"].map(as_bool).all())
                and bool(f["required_identity_fields_complete"].map(as_bool).all())
                and not e.empty
                and bool(e["execution_guard_passed"].map(as_bool).all())
                and not o.empty
                and bool(o["oos_guard_passed"].map(as_bool).all()),
                "missing_freeze_ids": ";".join(missing),
            }
        )
    return pd.DataFrame(rows)


def build_lineage_validation(
    eligible: pd.DataFrame,
    trials: pd.DataFrame,
    freeze_ids: pd.DataFrame,
    oos_guard: pd.DataFrame,
) -> pd.DataFrame:
    rows = []
    freeze_index = freeze_ids.set_index(
        ["strategy_id", "parameter_set_id", "planned_freeze_id"], drop=False
    )
    for _, candidate in eligible.iterrows():
        sid = candidate["strategy_id"]
        subset = trials[trials["candidate_id"] == sid]
        mismatches = 0
        missing_fingerprints = 0
        duplicate_fingerprints = 0
        fingerprints: list[str] = []
        for _, trial in subset.iterrows():
            key = (sid, trial.get("parameter_set_id"), trial.get("planned_freeze_id"))
            if key not in freeze_index.index:
                mismatches += 1
                continue
            row = freeze_index.loc[key]
            if isinstance(row, pd.DataFrame):
                duplicate_fingerprints += len(row) - 1
                row = row.iloc[0]
            expected_material = (
                f"{sid}|{trial.get('parameter_set_id')}|"
                f"{trial.get('planned_train_window')}|"
                f"{trial.get('planned_validation_window')}|"
                f"{trial.get('planned_oos_window')}"
            )
            if str(row.get("freeze_identity_material")) != expected_material:
                mismatches += 1
            fp = str(row.get("canonical_freeze_fingerprint_sha256", ""))
            if not fp or fp == "nan":
                missing_fingerprints += 1
            else:
                fingerprints.append(fp)
        o = oos_guard[oos_guard["strategy_id"] == sid]
        oos_retuning_rows = int(o["oos_retuning_allowed"].map(as_bool).sum()) if not o.empty else 0
        post_oos_mutation_rows = (
            int(o["post_oos_grid_mutation_allowed"].map(as_bool).sum())
            if not o.empty
            else 0
        )
        rows.append(
            {
                "strategy_id": sid,
                "lineage_trial_count": len(subset),
                "identity_mismatch_count": mismatches,
                "missing_fingerprint_count": missing_fingerprints,
                "duplicate_fingerprint_count": duplicate_fingerprints,
                "unique_fingerprint_count": len(set(fingerprints)),
                "oos_retuning_allowed_rows": oos_retuning_rows,
                "post_oos_grid_mutation_allowed_rows": post_oos_mutation_rows,
                "same_lineage_oos_retuning_possible": oos_retuning_rows > 0
                or post_oos_mutation_rows > 0,
                "lineage_validation_passed": len(subset) > 0
                and mismatches == 0
                and missing_fingerprints == 0
                and duplicate_fingerprints == 0
                and len(fingerprints) == len(set(fingerprints))
                and oos_retuning_rows == 0
                and post_oos_mutation_rows == 0,
            }
        )
    return pd.DataFrame(rows)


def has_watch_caveats(candidate: pd.Series, registry_row: pd.Series | None) -> list[str]:
    reasons: list[str] = []
    status = str(candidate.get("current_status", ""))
    if "WATCH" in status:
        reasons.append(f"candidate_status_{status}")
    if "LOW_PRIORITY" in status:
        reasons.append("low_priority_retained_candidate")
    if as_bool(candidate.get("low_priority_retained", False)):
        reasons.append("low_priority_retained")
    if as_bool(candidate.get("benchmark_underperformer_retained", False)):
        reasons.append("benchmark_underperformer_retained")
    if "WATCH" in str(candidate.get("overfit_risk_starting_level", "")):
        reasons.append("overfit_sanity_watch")
    if "GOVERNANCE" in str(candidate.get("overfit_risk_starting_level", "")):
        reasons.append("governance_review_watch")
    if registry_row is not None:
        for column in [
            "OOS_status",
            "WF_status",
            "stress_status",
            "concentration_status",
            "PIT_status",
            "cost_status",
            "fill_status",
            "main_blockers",
        ]:
            value = str(registry_row.get(column, ""))
            if "WATCH" in value:
                reasons.append(f"{column}_watch")
            if "PENDING" in value:
                reasons.append(f"{column}_pending")
            if "INSUFFICIENT" in value:
                reasons.append(f"{column}_insufficient")
    return sorted(set(reasons))


def build_candidate_decisions(
    eligible: pd.DataFrame,
    registry: pd.DataFrame,
    budget: pd.DataFrame,
    manifest: pd.DataFrame,
    freeze: pd.DataFrame,
    lineage: pd.DataFrame,
) -> pd.DataFrame:
    rows = []
    registry_index = registry.set_index("strategy_id", drop=False) if not registry.empty else None
    for _, candidate in eligible.iterrows():
        sid = candidate["strategy_id"]
        b = budget[budget["strategy_id"] == sid].iloc[0]
        m = manifest[manifest["strategy_id"] == sid].iloc[0]
        f = freeze[freeze["strategy_id"] == sid].iloc[0]
        l = lineage[lineage["strategy_id"] == sid].iloc[0]
        registry_row = None
        if registry_index is not None and sid in registry_index.index:
            row = registry_index.loc[sid]
            registry_row = row.iloc[0] if isinstance(row, pd.DataFrame) else row

        block_reasons = []
        if not as_bool(candidate.get("tuning_eligible", False)):
            block_reasons.append("invalid_candidate_status")
        if as_bool(candidate.get("governance_blocked", False)):
            block_reasons.append("invalid_candidate_status_governance_blocked")
        if not as_bool(b["all_budget_compliant"]):
            block_reasons.append("budget_violation")
        if not as_bool(m["manifest_coverage_passed"]):
            block_reasons.append("manifest_mismatch")
        if not as_bool(f["freeze_coverage_passed"]):
            block_reasons.append("missing_freeze")
        if safe_int(f["missing_freeze_count"]) > 0:
            block_reasons.append("missing_freeze")
        if not as_bool(l["lineage_validation_passed"]):
            block_reasons.append("lineage_conflict")
        if as_bool(l["same_lineage_oos_retuning_possible"]):
            block_reasons.append("oos_contamination_risk")
        if safe_int(m["execution_allowed_rows"]) > 0:
            block_reasons.append("execution_permission_violation")
        if safe_int(m["metrics_computed_rows"]) > 0 or safe_int(m["winner_selected_rows"]) > 0:
            block_reasons.append("manifest_already_executed")

        watch_reasons = has_watch_caveats(candidate, registry_row)
        decision = "BLOCK" if block_reasons else ("WATCH" if watch_reasons else "ALLOW")
        rows.append(
            {
                "strategy_id": sid,
                "family": candidate.get("family", ""),
                "current_status": candidate.get("current_status", ""),
                "priority": candidate.get("priority", ""),
                "primary_role": candidate.get("primary_role", ""),
                "tuning_class": candidate.get("tuning_class", ""),
                "preflight_decision": decision,
                "block_reasons": ";".join(sorted(set(block_reasons))),
                "watch_reasons": ";".join(watch_reasons),
                "variant_count": safe_int(b["proposed_variant_count"]),
                "trial_count": safe_int(b["proposed_trial_count"]),
                "freeze_record_count": safe_int(f["freeze_record_count"]),
                "manifest_coverage_passed": as_bool(m["manifest_coverage_passed"]),
                "budget_compliant": as_bool(b["all_budget_compliant"]),
                "freeze_coverage_passed": as_bool(f["freeze_coverage_passed"]),
                "lineage_validation_passed": as_bool(l["lineage_validation_passed"]),
                "same_lineage_oos_retuning_possible": as_bool(
                    l["same_lineage_oos_retuning_possible"]
                ),
                "future_run_consumable": decision in {"ALLOW", "WATCH"},
                "production_allowed": False,
                "live_router_allowed": False,
                "broker_allowed": False,
                "paper_trading_allowed": False,
                "execution_allowed": False,
                "tuning_allowed": False,
            }
        )
    return pd.DataFrame(rows)


def build_future_run_manifest_snapshot(
    trials: pd.DataFrame,
    freeze_ids: pd.DataFrame,
    decisions: pd.DataFrame,
    run_id: str,
) -> pd.DataFrame:
    freeze_cols = [
        "strategy_id",
        "parameter_set_id",
        "planned_freeze_id",
        "canonical_freeze_fingerprint_sha256",
    ]
    freeze_join = freeze_ids[freeze_cols].rename(columns={"strategy_id": "candidate_id"})
    manifest = trials.merge(
        freeze_join,
        how="left",
        on=["candidate_id", "parameter_set_id", "planned_freeze_id"],
    )
    decision_cols = ["strategy_id", "preflight_decision", "block_reasons", "watch_reasons"]
    manifest = manifest.merge(
        decisions[decision_cols].rename(columns={"strategy_id": "candidate_id"}),
        how="left",
        on="candidate_id",
    )
    manifest.insert(0, "future_run_id", run_id)
    manifest.insert(
        1,
        "future_manifest_row_id",
        [
            f"{run_id}::ROW_{idx + 1:04d}"
            for idx in range(len(manifest))
        ],
    )
    manifest["preflight_only"] = True
    for column in PERMISSION_COLUMNS:
        manifest[column] = False
    manifest["backtest_allowed"] = False
    manifest["oos_execution_allowed"] = False
    manifest["walkforward_execution_allowed"] = False
    manifest["same_lineage_oos_retuning_allowed"] = False
    manifest["consumable_by_future_orchestrator"] = manifest["preflight_decision"].isin(
        ["ALLOW", "WATCH"]
    )
    return manifest


def assert_permissions_false(*frames: pd.DataFrame) -> None:
    for frame in frames:
        for column in PERMISSION_COLUMNS:
            if column in frame.columns and bool(frame[column].map(as_bool).any()):
                raise RuntimeError(f"Permission invariant failed: {column} contains True")


def build_summary(
    decisions: pd.DataFrame,
    budget: pd.DataFrame,
    freeze: pd.DataFrame,
    manifest: pd.DataFrame,
    lineage: pd.DataFrame,
    future_manifest: pd.DataFrame,
    run_id: str,
) -> pd.DataFrame:
    counts = decisions["preflight_decision"].value_counts().to_dict()
    summary = {
        "preflight_created": True,
        "future_run_id": run_id,
        "candidate_count": len(decisions),
        "allow_count": int(counts.get("ALLOW", 0)),
        "block_count": int(counts.get("BLOCK", 0)),
        "watch_count": int(counts.get("WATCH", 0)),
        "planned_trial_count": len(future_manifest),
        "planned_variant_count": future_manifest["parameter_set_id"].nunique()
        if "parameter_set_id" in future_manifest.columns
        else 0,
        "budget_ready_count": int(budget["all_budget_compliant"].map(as_bool).sum()),
        "freeze_covered_count": int(freeze["freeze_coverage_passed"].map(as_bool).sum()),
        "manifest_covered_count": int(
            manifest["manifest_coverage_passed"].map(as_bool).sum()
        ),
        "lineage_valid_count": int(lineage["lineage_validation_passed"].map(as_bool).sum()),
        "missing_freeze_total": int(freeze["missing_freeze_count"].sum()),
        "budget_violation_count": int((~budget["all_budget_compliant"].map(as_bool)).sum()),
        "manifest_mismatch_count": int(
            (~manifest["manifest_coverage_passed"].map(as_bool)).sum()
        ),
        "lineage_conflict_count": int(
            (~lineage["lineage_validation_passed"].map(as_bool)).sum()
        ),
        "oos_contamination_risk_count": int(
            lineage["same_lineage_oos_retuning_possible"].map(as_bool).sum()
        ),
        "production_allowed": False,
        "live_router_allowed": False,
        "broker_allowed": False,
        "paper_trading_allowed": False,
        "execution_allowed": False,
        "tuning_allowed": False,
        "final_preflight_label": FINAL_LABEL,
        "exact_next_task": NEXT_TASK,
        "generated_at": datetime.now().replace(microsecond=0).isoformat(),
    }
    return pd.DataFrame([summary])


def write_report(
    summary: pd.DataFrame,
    decisions: pd.DataFrame,
    blocked: pd.DataFrame,
    watch: pd.DataFrame,
    budget: pd.DataFrame,
    freeze: pd.DataFrame,
    manifest: pd.DataFrame,
    lineage: pd.DataFrame,
    source: pd.DataFrame,
) -> str:
    report = f"""# Meta-Arena Tuning Preflight-Only Runner

## Verdict

`{FINAL_LABEL}`

This runner reconciles eligible candidates, tuning budgets, freeze IDs, dry-run manifests, parameter-grid lineage, OOS protection, and permission guards before any future tuning run can begin.

## Hard warning

{HARD_WARNING}

## Summary

{markdown_table(summary)}

## Candidate decisions

{markdown_table(decisions)}

## Blocked candidates

{markdown_table(blocked)}

## WATCH candidates

{markdown_table(watch)}

## Budget readiness

{markdown_table(budget)}

## Freeze coverage

{markdown_table(freeze)}

## Manifest coverage

{markdown_table(manifest)}

## Lineage validation

{markdown_table(lineage)}

## Source inventory

{markdown_table(source)}

## Future-run manifest snapshot

The generated `future_run_manifest_snapshot.csv` is consumable by a later dry-run orchestrator, but it remains inert: `execution_allowed`, `tuning_allowed`, `paper_trading_allowed`, `broker_allowed`, `production_allowed`, and `live_router_allowed` are all false.

## Exact next task

`{NEXT_TASK}`
"""
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOSSIER_OUT.parent.mkdir(parents=True, exist_ok=True)
    DOSSIER_OUT.write_text(report, encoding="utf-8")
    return report


def validate_outputs(paths: list[Path], summary: pd.DataFrame, decisions: pd.DataFrame, future_manifest: pd.DataFrame) -> None:
    missing = [rel(path) for path in paths if not path.exists() or path.stat().st_size == 0]
    if missing:
        raise RuntimeError(f"Missing/empty preflight outputs: {missing}")
    assert_permissions_false(summary, decisions, future_manifest)
    row = summary.iloc[0]
    if row["final_preflight_label"] != FINAL_LABEL:
        raise RuntimeError("Final preflight label mismatch.")
    if row["exact_next_task"] != NEXT_TASK:
        raise RuntimeError("Next task mismatch.")
    if bool(future_manifest["execution_allowed"].map(as_bool).any()):
        raise RuntimeError("Future manifest has execution_allowed=True.")
    if bool(future_manifest["tuning_allowed"].map(as_bool).any()):
        raise RuntimeError("Future manifest has tuning_allowed=True.")
    if len(decisions) == 0:
        raise RuntimeError("No candidate decisions were generated.")
    if len(future_manifest) == 0:
        raise RuntimeError("Future run manifest snapshot is empty.")


def print_file(title: str, path: Path) -> None:
    print(f"\n===== {title}: {rel(path)} =====")
    print(path.read_text(encoding="utf-8"))


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    frames = {name: read_csv(path) for name, path in INPUTS.items()}
    validate_required_inputs(frames)

    source = source_inventory(frames)
    eligible = frames["eligible_candidates"]
    registry = frames["refreshed_registry"]
    trials = frames["grid_enumerated_trials"]
    freeze_ids = frames["freeze_id_registry"]

    budget = build_budget_readiness(
        eligible,
        frames["grid_budget_compliance"],
        frames["freeze_budget_validation"],
    )
    manifest = build_manifest_coverage(eligible, trials)
    freeze = build_freeze_coverage(
        eligible,
        trials,
        freeze_ids,
        frames["freeze_execution_guard"],
        frames["freeze_oos_retuning_guard"],
    )
    lineage = build_lineage_validation(
        eligible,
        trials,
        freeze_ids,
        frames["freeze_oos_retuning_guard"],
    )
    decisions = build_candidate_decisions(
        eligible,
        registry,
        budget,
        manifest,
        freeze,
        lineage,
    )
    run_hash_material = "|".join(
        [
            FINAL_LABEL,
            str(len(decisions)),
            str(len(trials)),
            "|".join(sorted(decisions["strategy_id"].astype(str))),
        ]
    )
    run_hash = hashlib.sha256(run_hash_material.encode("utf-8")).hexdigest()[:12]
    run_id = f"PREFLIGHT_ONLY_{datetime.now().strftime('%Y%m%dT%H%M%S')}_{run_hash}"
    future_manifest = build_future_run_manifest_snapshot(
        trials,
        freeze_ids,
        decisions,
        run_id,
    )
    summary = build_summary(
        decisions,
        budget,
        freeze,
        manifest,
        lineage,
        future_manifest,
        run_id,
    )
    blocked = decisions[decisions["preflight_decision"] == "BLOCK"].copy()
    watch = decisions[decisions["preflight_decision"] == "WATCH"].copy()

    source.to_csv(OUT_DIR / "source_inventory.csv", index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    decisions.to_csv(DECISIONS_OUT, index=False)
    blocked.to_csv(BLOCKED_OUT, index=False)
    watch.to_csv(WATCH_OUT, index=False)
    freeze.to_csv(FREEZE_COVERAGE_OUT, index=False)
    manifest.to_csv(MANIFEST_COVERAGE_OUT, index=False)
    budget.to_csv(BUDGET_OUT, index=False)
    lineage.to_csv(LINEAGE_OUT, index=False)
    future_manifest.to_csv(FUTURE_MANIFEST_OUT, index=False)
    write_report(
        summary,
        decisions,
        blocked,
        watch,
        budget,
        freeze,
        manifest,
        lineage,
        source,
    )

    validate_outputs(
        [
            SUMMARY_OUT,
            DECISIONS_OUT,
            BLOCKED_OUT,
            WATCH_OUT,
            FREEZE_COVERAGE_OUT,
            MANIFEST_COVERAGE_OUT,
            BUDGET_OUT,
            LINEAGE_OUT,
            FUTURE_MANIFEST_OUT,
            REPORT_OUT,
            DOSSIER_OUT,
        ],
        summary,
        decisions,
        future_manifest,
    )

    print_file("preflight summary", SUMMARY_OUT)
    print_file("candidate decisions", DECISIONS_OUT)
    print_file("blocked candidates", BLOCKED_OUT)
    print_file("watch candidates", WATCH_OUT)
    print_file("budget readiness", BUDGET_OUT)
    print_file("freeze coverage", FREEZE_COVERAGE_OUT)
    print_file("manifest coverage", MANIFEST_COVERAGE_OUT)
    print_file("lineage validation", LINEAGE_OUT)
    print_file("future run manifest snapshot", FUTURE_MANIFEST_OUT)
    print_file("full report", REPORT_OUT)
    print_file("dossier", DOSSIER_OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
