"""Generate the research-only Meta-Arena Optimizer specification.

This module writes design and governance contracts only. It does not execute
strategy tuning, combinations, permutations, backtests, orders, broker calls,
runtime mutations, or cache writes.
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
REFRESH = ARENA / "candidate_registry_refresh"
EXPANSION = ARENA / "candidate_registry_expansion"
OUT_DIR = ARENA / "meta_arena_optimizer_spec"

INPUTS = {
    "refreshed_registry": REFRESH / "arena_candidate_registry_refreshed.csv",
    "refreshed_priority": REFRESH / "arena_candidate_priority_refreshed.csv",
    "low_priority_retention": REFRESH / "arena_candidate_low_priority_retention.csv",
    "role_candidate_pool": REFRESH / "arena_candidate_role_candidate_pool.csv",
    "benchmark_underperformers": REFRESH / "arena_candidate_benchmark_underperformers.csv",
    "registry_refresh_readiness": REFRESH / "arena_candidate_registry_refresh_readiness.csv",
    "expanded_registry": EXPANSION / "arena_candidate_registry_expanded.csv",
    "arena_rankings": ARENA / "strategy_arena_baseline_rankings.csv",
    "pa52_post_sizing": ARENA / "price_action_breakout_52w_post_sizing_recertification"
    / "price_action_52w_post_sizing_candidate_status.csv",
    "pa52_prospective_monitor": ARENA / "price_action_breakout_52w_prospective_oos_monitor"
    / "pa52_prospective_oos_monitor_readiness.csv",
    "supertrend_retention": ARENA / "supertrend_standalone_retention"
    / "supertrend_retention_recertification_summary.csv",
    "supertrend_role_tests": ARENA / "supertrend_role_tests"
    / "supertrend_role_readiness.csv",
    "macd_registration": ARENA / "macd_sma200_registration_recertification"
    / "macd_sma200_registration_recertification_summary.csv",
    "v08_benchmark": REPORTS / "governance" / "v0_8_post_cost_performance_table.csv",
    "old_pool_a_reference": REPORTS / "pit_universe"
    / "old_pool_a_archived_sim_trace_report_summary.csv",
}

SOURCE_OUT = OUT_DIR / "meta_arena_source_inventory.csv"
LIFECYCLE_OUT = OUT_DIR / "meta_arena_candidate_lifecycle.csv"
BENCHMARK_OUT = OUT_DIR / "meta_arena_benchmark_gate_spec.csv"
RETENTION_OUT = OUT_DIR / "meta_arena_low_priority_retention_policy.csv"
TUNING_OUT = OUT_DIR / "meta_arena_tuning_protocol.csv"
COMBINATION_OUT = OUT_DIR / "meta_arena_combination_protocol.csv"
ROLE_OUT = OUT_DIR / "meta_arena_role_permutation_protocol.csv"
VALIDATION_OUT = OUT_DIR / "meta_arena_validation_protocol.csv"
SCORING_OUT = OUT_DIR / "meta_arena_scoring_rubric.csv"
OVERFIT_OUT = OUT_DIR / "meta_arena_overfit_risk_controls.csv"
ROADMAP_OUT = OUT_DIR / "meta_arena_engine_roadmap.csv"
READINESS_OUT = OUT_DIR / "meta_arena_spec_readiness.csv"
REPORT_OUT = OUT_DIR / "meta_arena_optimizer_spec_report.md"
DOSSIER_OUT = DOCS / "META_ARENA_OPTIMIZER_SPEC.md"

FINAL_LABEL = "META_ARENA_OPTIMIZER_SPEC_READY_LOW_PRIORITY_RETENTION_INCLUDED"
NEXT_TASK = "BUILD_META_ARENA_STANDALONE_BENCHMARK_GATE_RUNNER"
HARD_WARNING = (
    "Specification only. This does not authorize live trading, broker "
    "execution, tiny paper, production routing, tuning runs, combination "
    "searches, or runtime mutation."
)

LIFECYCLE_STATES = [
    "RAW_IDEA",
    "NEEDS_ADAPTER",
    "ADAPTER_BUILT",
    "NEEDS_LEDGER",
    "NEEDS_COST_PROOF",
    "NEEDS_OOS_WF",
    "RANK_READY_SHADOW",
    "WATCH_ALTERNATE",
    "LOW_PRIORITY_RETAINED",
    "ROLE_CANDIDATE_ONLY",
    "DIAGNOSTIC_REFERENCE",
    "GOVERNANCE_BLOCKED",
    "ARCHIVE_ONLY",
    "REJECTED_INVALID",
]

ROLES = [
    "STANDALONE_ALPHA",
    "CONFIRMATION_FILTER",
    "VETO_FILTER",
    "EXIT_OVERLAY",
    "SIZING_HELPER",
    "REGIME_HELPER",
    "DEFENSIVE_SLEEVE",
    "DIVERSIFICATION_SLEEVE",
    "DIAGNOSTIC_REFERENCE",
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
        raise RuntimeError(f"Required Meta-Arena spec inputs missing or empty: {missing}")
    registry = frames["refreshed_registry"]
    refresh = frames["registry_refresh_readiness"].iloc[0]
    if (
        len(registry) != 28
        or registry["strategy_id"].nunique() != 28
        or not as_bool(refresh["registry_refresh_created"])
        or refresh["final_registry_refresh_label"]
        != "ARENA_CANDIDATE_REGISTRY_REFRESHED_WITH_LOW_PRIORITY_RETENTION"
    ):
        raise RuntimeError("Registry refresh evidence does not match the specification contract.")
    pa52 = frames["arena_rankings"][
        frames["arena_rankings"]["strategy_id"].astype(str)
        == "PRICE_ACTION_BREAKOUT_52W"
    ]
    if pa52.empty or str(pa52.iloc[0]["arena_rank"]) not in {"1", "1.0"}:
        raise RuntimeError("Current Arena champion evidence is missing.")
    supertrend = frames["supertrend_retention"].iloc[0]
    if (
        not as_bool(supertrend["standalone_retained"])
        or as_bool(supertrend["pa52_helper_allowed"])
    ):
        raise RuntimeError("Supertrend governance mismatch.")


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    purposes = {
        "refreshed_registry": "Primary candidate control table.",
        "refreshed_priority": "Priority-aware search-budget source.",
        "low_priority_retention": "Explicit non-deletion population.",
        "role_candidate_pool": "Role-hypothesis population.",
        "benchmark_underperformers": "Underperformance retention evidence.",
        "registry_refresh_readiness": "Registry identity and readiness contract.",
        "expanded_registry": "Pre-refresh lineage and taxonomy.",
        "arena_rankings": "Current champion and benchmark references.",
        "pa52_post_sizing": "Champion governance evidence.",
        "pa52_prospective_monitor": "Post-freeze finalist-monitor precedent.",
        "supertrend_retention": "Standalone-only retention precedent.",
        "supertrend_role_tests": "Harmful/no-op role-test precedent.",
        "macd_registration": "New rank-ready standalone precedent.",
        "v08_benchmark": "V0.8 benchmark reference.",
        "old_pool_a_reference": "Old Pool A archival benchmark reference.",
    }
    return pd.DataFrame(
        [
            {
                "source_name": name,
                "source_path": rel(path),
                "exists": path.exists(),
                "row_count": len(frames[name]),
                "usable": bool(path.exists() and not frames[name].empty),
                "read_only": True,
                "purpose": purposes[name],
            }
            for name, path in INPUTS.items()
        ]
    )


def lifecycle_spec(registry: pd.DataFrame) -> pd.DataFrame:
    descriptions = {
        "RAW_IDEA": ("Idea recorded without a falsifiable adapter contract.", "Define causal rules and data contract.", "NEEDS_ADAPTER"),
        "NEEDS_ADAPTER": ("Rules exist but no standard Arena adapter exists.", "Build deterministic research adapter.", "ADAPTER_BUILT"),
        "ADAPTER_BUILT": ("Adapter runs but evidence stack is incomplete.", "Create ledger, cost, and validation evidence.", "NEEDS_LEDGER"),
        "NEEDS_LEDGER": ("No reproducible symbol/order-level ledger.", "Build trade and child-order ledgers.", "NEEDS_COST_PROOF"),
        "NEEDS_COST_PROOF": ("Ledger exists without verified costs/slippage.", "Apply universal cost and fill contracts.", "NEEDS_OOS_WF"),
        "NEEDS_OOS_WF": ("Costed result lacks untouched OOS or walk-forward proof.", "Freeze configuration and validate.", "RANK_READY_SHADOW"),
        "RANK_READY_SHADOW": ("Minimum research governance passes; shadow ranking allowed.", "Benchmark and monitor without deployment.", "WATCH_ALTERNATE"),
        "WATCH_ALTERNATE": ("Useful alternate with material caveats.", "Accumulate evidence or test a bounded role.", "RANK_READY_SHADOW"),
        "LOW_PRIORITY_RETAINED": ("Below-priority but reproducible/useful candidate.", "Retest only under a bounded budget or role hypothesis.", "ROLE_CANDIDATE_ONLY"),
        "ROLE_CANDIDATE_ONLY": ("Standalone case is weak; a causal supporting role is plausible.", "Run role-specific incremental-value test.", "WATCH_ALTERNATE"),
        "DIAGNOSTIC_REFERENCE": ("Benchmark, oracle, or diagnostic not eligible to deploy.", "Preserve as a comparison reference.", "DIAGNOSTIC_REFERENCE"),
        "GOVERNANCE_BLOCKED": ("Known PIT, leakage, fill, concentration, or validity blocker.", "Repair blocker before ranking.", "NEEDS_OOS_WF"),
        "ARCHIVE_ONLY": ("Historical evidence retained without current execution authority.", "Preserve reproducibility; no active search budget.", "ARCHIVE_ONLY"),
        "REJECTED_INVALID": ("Structurally invalid, leaking, irreproducible, or logically unusable.", "Retain rejection record; no retest without a new contract.", "REJECTED_INVALID"),
    }
    status_map = {
        "RANK_READY_SHADOW": "RANK_READY_SHADOW",
        "WATCH_ALTERNATE": "WATCH_ALTERNATE",
        "LOW_PRIORITY_RETAINED": "LOW_PRIORITY_RETAINED",
        "LOW_PRIORITY_RETEST_LATER": "LOW_PRIORITY_RETAINED",
        "ROLE_CANDIDATE_ONLY": "ROLE_CANDIDATE_ONLY",
        "ARCHIVE_REFERENCE_ONLY": "DIAGNOSTIC_REFERENCE",
        "GOVERNANCE_BLOCKED": "GOVERNANCE_BLOCKED",
        "NEEDS_LEDGER_ADAPTER": "NEEDS_LEDGER",
        "NEEDS_OOS_VALIDATION": "NEEDS_OOS_WF",
        "MISSING_REPORTS": "NEEDS_ADAPTER",
        "FUTURE_RESEARCH": "RAW_IDEA",
    }
    counts = (
        registry["current_status"].map(status_map).fillna("RAW_IDEA").value_counts()
    )
    rows = []
    for order, state in enumerate(LIFECYCLE_STATES, 1):
        description, required_evidence, normal_next = descriptions[state]
        rows.append(
            {
                "lifecycle_order": order,
                "state": state,
                "definition": description,
                "minimum_entry_evidence": required_evidence,
                "normal_next_state": normal_next,
                "rank_eligible": state == "RANK_READY_SHADOW",
                "search_budget_allowed": state not in {
                    "GOVERNANCE_BLOCKED", "ARCHIVE_ONLY", "REJECTED_INVALID",
                    "DIAGNOSTIC_REFERENCE",
                },
                "current_candidate_count": int(counts.get(state, 0)),
                "deletion_allowed": state == "REJECTED_INVALID",
            }
        )
    return pd.DataFrame(rows)


def benchmark_gate_spec() -> pd.DataFrame:
    rows = [
        (
            "STANDALONE_ALPHA",
            "NIFTY;OLD_POOL_A;V0_8_SIMPLE_CORE;V0_8_CORE_PLUS_LOWVOL;CURRENT_ARENA_RANKER",
            "Positive costed edge plus acceptable DD, OOS/WF, stress, concentration, fill, and PIT evidence.",
            "Return/DD efficiency and robustness may qualify even below the champion.",
            "RANK_READY_SHADOW or WATCH_ALTERNATE",
        ),
        (
            "LOW_DD_OR_DEFENSIVE_SLEEVE",
            "CURRENT_CHAMPION_DD;NIFTY_DD;PORTFOLIO_STRESS",
            "Material DD, worst-trade, stress, or capital-efficiency improvement.",
            "Lower return is acceptable when defensive value is measured and repeatable.",
            "WATCH_ALTERNATE or LOW_PRIORITY_RETAINED",
        ),
        (
            "CONFIRMATION_FILTER",
            "BASE_STRATEGY_UNFILTERED",
            "Improves OOS robustness, trade quality, or DD while preserving a predefined return floor.",
            "Suggested return-preservation floor 75%; report sensitivity at 60/75/90%.",
            "ROLE_CANDIDATE_ONLY or WATCH_ALTERNATE",
        ),
        (
            "VETO_FILTER",
            "BASE_STRATEGY_UNFILTERED",
            "Skipped losses exceed skipped winners and OOS/DD improves.",
            "Must report admitted/skipped trades and skipped-trade opportunity cost.",
            "ROLE_CANDIDATE_ONLY or WATCH_ALTERNATE",
        ),
        (
            "EXIT_OVERLAY",
            "BASE_STRATEGY_ORIGINAL_EXIT",
            "Improves DD/worst trade/OOS without excessive return destruction.",
            "Suggested return-preservation floor 75%; harmful overlays remain documented.",
            "ROLE_CANDIDATE_ONLY or LOW_PRIORITY_RETAINED",
        ),
        (
            "REGIME_OR_SIZING_HELPER",
            "BASE_ROUTER_OR_CONSTANT_SIZE",
            "Improves routing precision, exposure efficiency, tail loss, or regime robustness.",
            "No standalone benchmark-beating requirement.",
            "ROLE_CANDIDATE_ONLY",
        ),
        (
            "DIAGNOSTIC_REFERENCE",
            "RELEVANT_ARENA_CANDIDATES",
            "Provides reproducible context, upper/lower bound, or market baseline.",
            "Never rank or deploy hindsight or non-causal diagnostics.",
            "DIAGNOSTIC_REFERENCE",
        ),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "candidate_role",
            "benchmark_set",
            "qualification_gate",
            "underperformance_treatment",
            "allowed_outcome",
        ],
    ).assign(
        underperformance_deletes_candidate=False,
        invalid_or_leaking_override="GOVERNANCE_BLOCKED_OR_REJECTED_INVALID",
    )


def retention_policy() -> pd.DataFrame:
    rows = [
        ("BENCHMARK_UNDERPERFORMANCE", "Demote priority; preserve candidate and evidence.", "LOW_PRIORITY_RETAINED", "Return alone is not a deletion gate."),
        ("LOW_DRAWDOWN_VALUE", "Retain for defensive-sleeve tests.", "WATCH_ALTERNATE", "Require stress and capacity evidence."),
        ("DIVERSIFICATION_VALUE", "Retain for correlation and blended-capital tests.", "ROLE_CANDIDATE_ONLY", "Require common-period ledger alignment."),
        ("FILTER_OR_VETO_HYPOTHESIS", "Allow low-budget causal interaction test.", "ROLE_CANDIDATE_ONLY", "No role promotion from heuristic score alone."),
        ("EXIT_OVERLAY_HYPOTHESIS", "Test return preservation and tail-risk improvement.", "ROLE_CANDIDATE_ONLY", "Reject harmful overlay, retain standalone evidence."),
        ("OOS_OR_WF_WATCH", "Retain and accumulate untouched evidence.", "LOW_PRIORITY_RETAINED", "No retuning after OOS observation."),
        ("MISSING_STANDARD_ADAPTER", "Preserve identity in adapter backlog.", "NEEDS_ADAPTER", "No benchmark conclusion without standardized evidence."),
        ("GOVERNANCE_BLOCKER", "Keep record but allocate zero ranking budget.", "GOVERNANCE_BLOCKED", "Repair PIT/leakage/fill/concentration issue first."),
        ("ARCHIVE_OR_BENCHMARK", "Retain for reproducibility and comparisons.", "ARCHIVE_ONLY", "No execution authority."),
        ("STRUCTURALLY_INVALID", "Record exact invalidity and stop search.", "REJECTED_INVALID", "Only deletion-level outcome; requires auditable reason."),
    ]
    return pd.DataFrame(
        rows,
        columns=["condition", "policy_action", "default_outcome", "governance_rule"],
    ).assign(
        candidate_deleted=False,
        future_retest_allowed=lambda x: ~x["default_outcome"].eq("REJECTED_INVALID"),
    )


def tuning_protocol() -> pd.DataFrame:
    rows = [
        (1, "PREDECLARE_GRID", "Parameters and bounds fixed before train results.", "All tried variants must be registered.", "BLOCK if undeclared parameter appears."),
        (2, "SEARCH_BUDGET", "P0/P1/P2/P3 maximum configurations: 20/12/6/2.", "Count configurations, parameters, seeds, and folds.", "BLOCK when budget exceeded without new protocol."),
        (3, "PARAMETER_COUNT", "Target <=3 tuned parameters; hard review at 4; default block above 5.", "Apply parameter-count and interaction penalties.", "HIGH_OVERFIT_RISK above review threshold."),
        (4, "DATA_SPLIT", "Separate train, validation, and untouched OOS by time.", "No random leakage across dates or symbols.", "BLOCK on overlap."),
        (5, "WINNER_FREEZE", "Freeze rule, parameters, fills, costs, universe, and timestamp before final OOS.", "Store immutable research contract hash later.", "BLOCK if freeze evidence missing."),
        (6, "NO_FULL_SAMPLE_TUNING", "Full sample may describe, never select.", "Selection must use train/validation only.", "BLOCK on full-sample winner selection."),
        (7, "NO_OOS_RETUNING", "Observed OOS cannot trigger parameter changes in the same certification.", "New hypothesis requires new version and new freeze.", "RESET evidence lineage."),
        (8, "REPORT_ALL_TRIALS", "Publish every attempted configuration and failure.", "No winner-only reporting.", "BLOCK readiness if trial ledger incomplete."),
        (9, "FIXED_EXECUTION", "Costs, slippage, fill scenarios, and position constraints predeclared.", "No winner-specific execution assumptions.", "BLOCK on inconsistent execution."),
        (10, "FINALIST_PROSPECTIVE_MONITOR", "Finalists accumulate post-freeze trades/days/months/regime events.", "Champion upgrade requires untouched evidence.", "WATCH until threshold met."),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "step_order", "protocol_step", "rule", "required_record",
            "violation_effect",
        ],
    ).assign(engine_executes_tuning=False)


def combination_protocol() -> pd.DataFrame:
    rows = [
        ("A", "PAIRS", "Two candidates with compatible contracts/ledgers.", "P0/P1 pairs first; bounded P2 role pairs.", "Incremental OOS/DD/diversification value.", "Do not advance harmful or duplicate-edge pairs."),
        ("B", "TRIPLES", "Only survivors from Phase A.", "Top pair plus one distinct role candidate.", "Adds robust value beyond best pair.", "No direct all-candidate triple search."),
        ("C", "ROLE_BASED_ROUTERS", "Validated role hypothesis and causal state available at decision time.", "Entry/filter/veto/exit/sizing/regime permutations.", "Improves routing precision and OOS robustness.", "No hindsight oracle routing."),
        ("D", "CAPITAL_ALLOCATION_BLENDS", "Common-period returns, ledgers, costs, and exposure contracts.", "Coarse predeclared weight grid only.", "Portfolio DD/efficiency/diversification improvement.", "No continuous optimizer until later governance."),
        ("E", "REGIME_CONDITIONED_ROUTING", "Frozen regime model and post-freeze evaluation.", "Only prior phase survivors.", "Stable regime-specific improvement.", "No full-sample regime selection."),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "phase", "phase_name", "entry_requirements", "search_scope",
            "survivor_gate", "prohibited_behavior",
        ],
    ).assign(
        brute_force_all_candidates=False,
        low_priority_budget="SMALL_ROLE_HYPOTHESIS_BUDGET",
        engine_implemented=False,
    )


def role_permutation_protocol() -> pd.DataFrame:
    details = {
        "STANDALONE_ALPHA": ("Independent entries/exits and capital.", "Net return, DD, OOS/WF, stress, costs.", "Standalone ledger required."),
        "CONFIRMATION_FILTER": ("Admit entry only when role state confirms.", "Admitted/skipped quality and return preservation.", "Causal state at signal time."),
        "VETO_FILTER": ("Reject entry when veto state is active.", "Avoided losses vs skipped winners.", "No lookahead veto."),
        "EXIT_OVERLAY": ("Replace or supplement exit with role signal.", "DD/worst trade/OOS and return preservation.", "Original entry unchanged."),
        "SIZING_HELPER": ("Scale predefined sizes by causal state.", "Capital efficiency, DD, exposure, return.", "Fixed size multipliers."),
        "REGIME_HELPER": ("Annotate or route by frozen regime state.", "Routing precision and regime robustness.", "No hindsight regime choice."),
        "DEFENSIVE_SLEEVE": ("Allocate bounded capital to low-DD strategy.", "Portfolio tail risk and stress survival.", "Common-period capital accounting."),
        "DIVERSIFICATION_SLEEVE": ("Blend distinct return stream.", "Correlation, marginal DD, portfolio efficiency.", "Common-period costed returns."),
        "DIAGNOSTIC_REFERENCE": ("Compare only; never route capital.", "Context and falsification value.", "Non-deployable."),
    }
    return pd.DataFrame(
        [
            {
                "role": role,
                "causal_contract": details[role][0],
                "primary_metrics": details[role][1],
                "minimum_evidence": details[role][2],
                "standalone_strength_required": role == "STANDALONE_ALPHA",
                "low_priority_candidate_allowed": role != "DIAGNOSTIC_REFERENCE",
                "promotion_from_spec_allowed": False,
            }
            for role in ROLES
        ]
    )


def validation_protocol() -> pd.DataFrame:
    rows = [
        ("COSTS_AND_SLIPPAGE", "Verified fees plus explicit 10/20/30/50 bps scenarios.", "BLOCK without cost contract."),
        ("CHILD_ORDER_LEDGER", "Symbol-level child orders where source supports them.", "WATCH for derived component-only evidence."),
        ("OOS", "Untouched chronological OOS after configuration freeze.", "BLOCK champion upgrade without it."),
        ("WALK_FORWARD", "Fixed-rule rolling/expanding windows with no retuning.", "WATCH/BLOCK based on stability."),
        ("STRESS", "Slippage, winner removal, best-year removal, and adverse scenarios.", "BLOCK if edge does not survive minimum stress."),
        ("CONCENTRATION", "Symbol, trade, year, sector, and regime concentration.", "Penalty or block at predefined thresholds."),
        ("FILL_REALISM", "Next-close/open sensitivity and causal timing.", "BLOCK impossible or same-bar hindsight fills."),
        ("PIT_AND_CORPORATE_ACTIONS", "Universe membership, delistings, splits, dividends, and source lineage.", "Penalty/WATCH/BLOCK by severity."),
        ("PROSPECTIVE_MONITOR", "Post-freeze trades, days, months, and meaningful regime events.", "Required for finalists/champion changes."),
        ("UNDERPERFORMER_RETENTION", "Store useful candidates even below benchmark.", "Demote priority; do not delete."),
        ("REPRODUCIBILITY", "Contract, source inventory, trial ledger, seed, version, and timestamps.", "BLOCK when result cannot be reproduced."),
    ]
    return pd.DataFrame(
        rows,
        columns=["validation_gate", "required_test", "governance_effect"],
    ).assign(required_before_production=True, production_authorized=False)


def scoring_rubric() -> pd.DataFrame:
    rows = [
        ("NET_RETURN", 10, "BONUS", "Costed return normalized to role-aware benchmark."),
        ("CAGR", 5, "BONUS", "Annualized costed growth."),
        ("DRAWDOWN", 12, "BONUS", "Lower absolute DD scores higher."),
        ("RETURN_DD_EFFICIENCY", 10, "BONUS", "Net return divided by absolute DD."),
        ("OOS_STABILITY", 12, "BONUS", "Profitable/stable untouched windows."),
        ("WF_STABILITY", 10, "BONUS", "Profitable/stable fixed-rule WF windows."),
        ("STRESS_SURVIVAL", 10, "BONUS", "Preservation under predeclared stresses."),
        ("CONCENTRATION_PENALTY", 6, "PENALTY", "Symbol/trade/year/sector/regime dependence."),
        ("COST_DRAG_PENALTY", 5, "PENALTY", "Turnover and execution-cost burden."),
        ("FILL_REALISM_PENALTY", 5, "PENALTY", "Open/close sensitivity and impossible fills."),
        ("PIT_PENALTY", 7, "PENALTY", "Universe/corporate-action evidence gaps."),
        ("OVERFIT_PENALTY", 10, "PENALTY", "Search size, parameter count, and multiple comparisons."),
        ("ROLE_USEFULNESS_BONUS", 8, "BONUS", "Measured incremental role value."),
        ("DIVERSIFICATION_BONUS", 8, "BONUS", "Marginal portfolio efficiency and low correlation."),
        ("LOW_PRIORITY_RETENTION_SCORE", 4, "BONUS", "Reproducibility plus plausible future value."),
    ]
    return pd.DataFrame(
        rows,
        columns=["score_component", "max_points", "direction", "measurement"],
    ).assign(
        role_aware=True,
        missing_evidence_default="ZERO_BONUS_OR_MAX_PENALTY",
        rank_from_in_sample_only=False,
    )


def overfit_controls() -> pd.DataFrame:
    rows = [
        ("SEARCH_BUDGET_LIMIT", "P0/P1/P2/P3 grids capped at 20/12/6/2 configurations.", "BLOCK_EXCESS_SEARCH"),
        ("PARAMETER_COUNT_PENALTY", "<=3 preferred; review at 4; default block above 5.", "OVERFIT_PENALTY"),
        ("MULTIPLE_COMPARISON_WARNING", "Record total variants, folds, seeds, roles, and combinations.", "MANDATORY_WARNING_AND_PENALTY"),
        ("OOS_FREEZE_DISCIPLINE", "Freeze all rules before final OOS.", "BLOCK_CHAMPION_UPGRADE"),
        ("NO_OOS_RETUNING", "New tuning after OOS creates a new lineage/version.", "RESET_OOS_EVIDENCE"),
        ("NO_IN_SAMPLE_PROMOTION", "In-sample rank cannot authorize promotion.", "SHADOW_ONLY"),
        ("SURVIVOR_BIAS_CONTROL", "Report failed variants and eliminated combinations.", "BLOCK_INCOMPLETE_TRIAL_LEDGER"),
        ("RANDOMIZATION_TESTS_LATER", "Permutation/bootstrap/null tests when feasible.", "ROADMAP_NOT_CURRENT_ENGINE"),
        ("CHAMPION_UPGRADE_EVIDENCE", "Untouched OOS plus prospective post-freeze evidence.", "BLOCK_WITHOUT_EVIDENCE"),
        ("ROLE_HYPOTHESIS_DISCIPLINE", "Role score permits a test, not adoption.", "SEPARATE_CAUSAL_ROLE_TEST"),
    ]
    return pd.DataFrame(
        rows,
        columns=["control_id", "control_rule", "violation_or_status"],
    ).assign(control_defined=True, engine_enforcement_future=True)


def engine_roadmap() -> pd.DataFrame:
    rows = [
        ("v0.1", "SPEC_ONLY", "Current lifecycle, gates, protocols, scoring, and controls.", "READY", NEXT_TASK),
        ("v0.2", "STANDALONE_BENCHMARK_GATE_RUNNER", "Read-only role-aware standalone benchmark evaluation.", "NEXT", "BUILD_META_ARENA_CONTROLLED_TUNING_RUNNER"),
        ("v0.3", "CONTROLLED_TUNING_RUNNER", "Bounded grids, split discipline, freeze, and trial ledger.", "FUTURE", "BUILD_META_ARENA_PAIRWISE_COMBINATION_RUNNER"),
        ("v0.4", "PAIRWISE_COMBINATION_RUNNER", "Priority-aware pairs with survivor gating.", "FUTURE", "BUILD_META_ARENA_ROLE_PERMUTATION_RUNNER"),
        ("v0.5", "ROLE_PERMUTATION_RUNNER", "Causal filter/veto/exit/sizing/regime tests.", "FUTURE", "BUILD_META_ARENA_META_RANKER_DASHBOARD"),
        ("v0.6", "META_RANKER_AND_DASHBOARD", "Role-aware scores, audit trail, and read-only panel.", "FUTURE", "BUILD_META_ARENA_PROSPECTIVE_MONITOR_INTEGRATION"),
        ("v0.7", "PROSPECTIVE_MONITOR_INTEGRATION", "Finalist freezes and post-freeze evidence tracking.", "FUTURE", "RECERTIFY_META_ARENA_ENGINE"),
    ]
    return pd.DataFrame(
        rows,
        columns=["version", "phase", "scope", "status", "exit_next_task"],
    ).assign(live_trading_allowed=False)


def readiness(
    registry: pd.DataFrame, generated_at: str
) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "spec_created": True,
                "candidate_count": len(registry),
                "low_priority_retention_supported": True,
                "benchmark_underperformance_deletes_candidate": False,
                "tuning_protocol_defined": True,
                "combination_protocol_defined": True,
                "role_protocol_defined": True,
                "overfit_controls_defined": True,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_meta_arena_spec_label": FINAL_LABEL,
                "exact_next_task": NEXT_TASK,
                "generated_at": generated_at,
            }
        ]
    )


def render_report(
    inventory: pd.DataFrame,
    lifecycle: pd.DataFrame,
    benchmarks: pd.DataFrame,
    retention: pd.DataFrame,
    tuning: pd.DataFrame,
    combinations: pd.DataFrame,
    roles: pd.DataFrame,
    validation: pd.DataFrame,
    scoring: pd.DataFrame,
    overfit: pd.DataFrame,
    roadmap: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    return f"""# Meta-Arena Optimizer Specification

## Executive verdict

The Meta-Arena v0.1 specification is ready. It is a governance and design
contract only: no optimizer engine, tuning run, combination permutation, or
strategy mutation has been built or executed.

Final label: `{FINAL_LABEL}`

The specification covers all {int(ready.iloc[0]['candidate_count'])} refreshed
registry candidates. Benchmark underperformance does not delete a candidate.
It changes budget, status, or role unless the evidence is structurally invalid,
leaking, impossible to reproduce, or logically unusable.

## Core rules

- Search only inside predeclared bounded grids.
- Separate train, validation, untouched OOS, and prospective evidence.
- Freeze winners before final OOS; never retune the same lineage after OOS.
- Report every trial, including failed variants.
- Combine only candidates with compatible contracts and ledgers.
- Use phased survivor gating rather than blind brute force.
- Let low-priority strategies enter small role-aware tests.
- Never promote from in-sample ranking alone.

## Candidate lifecycle

{markdown_table(lifecycle)}

## Role-aware benchmark gates

{markdown_table(benchmarks)}

## Low-priority retention

{markdown_table(retention)}

## Safe tuning protocol

{markdown_table(tuning)}

## Combination protocol

{markdown_table(combinations)}

## Role permutation protocol

{markdown_table(roles)}

## Validation protocol

{markdown_table(validation)}

## Scoring rubric

{markdown_table(scoring)}

Scores are role-aware. A low-DD sleeve is not required to beat the champion's
raw return, and a filter/exit/helper must demonstrate incremental causal value
rather than standalone headline performance.

## Overfit controls

{markdown_table(overfit)}

## Engine roadmap

{markdown_table(roadmap)}

## Source inventory

{markdown_table(inventory)}

## Readiness

{markdown_table(ready)}

## Exact next task

`{NEXT_TASK}`

Build only the read-only standalone benchmark-gate runner next. Controlled
tuning and permutations remain later phases.

## Hard warning

**{HARD_WARNING}**
"""


def render_dossier(
    lifecycle: pd.DataFrame,
    benchmarks: pd.DataFrame,
    tuning: pd.DataFrame,
    combinations: pd.DataFrame,
    scoring: pd.DataFrame,
    roadmap: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    return f"""# Meta-Arena Optimizer Specification

## Verdict

`{FINAL_LABEL}`

This is a specification, not an optimizer implementation.

## Non-negotiable philosophy

Underperformance is not deletion. A candidate may remain as low-priority
standalone research, a filter, veto, exit, defensive sleeve, diversification
module, regime helper, or diagnostic reference. Only structurally invalid,
leaking, irreproducible, or logically unusable evidence reaches
`REJECTED_INVALID`.

## Lifecycle

{markdown_table(lifecycle)}

## Benchmark gates

{markdown_table(benchmarks)}

## Tuning discipline

{markdown_table(tuning)}

## Combination phases

{markdown_table(combinations)}

## Scoring

{markdown_table(scoring)}

## Roadmap

{markdown_table(roadmap)}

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
    registry = frames["refreshed_registry"]
    generated_at = datetime.now().replace(microsecond=0).isoformat()

    inventory = source_inventory(frames)
    lifecycle = lifecycle_spec(registry)
    benchmarks = benchmark_gate_spec()
    retention = retention_policy()
    tuning = tuning_protocol()
    combinations = combination_protocol()
    roles = role_permutation_protocol()
    validation = validation_protocol()
    scoring = scoring_rubric()
    overfit = overfit_controls()
    roadmap = engine_roadmap()
    ready = readiness(registry, generated_at)
    report = render_report(
        inventory, lifecycle, benchmarks, retention, tuning, combinations,
        roles, validation, scoring, overfit, roadmap, ready,
    )
    dossier = render_dossier(
        lifecycle, benchmarks, tuning, combinations, scoring, roadmap, ready
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    outputs = [
        (SOURCE_OUT, inventory),
        (LIFECYCLE_OUT, lifecycle),
        (BENCHMARK_OUT, benchmarks),
        (RETENTION_OUT, retention),
        (TUNING_OUT, tuning),
        (COMBINATION_OUT, combinations),
        (ROLE_OUT, roles),
        (VALIDATION_OUT, validation),
        (SCORING_OUT, scoring),
        (OVERFIT_OUT, overfit),
        (ROADMAP_OUT, roadmap),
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
        raise RuntimeError("The thirteen required Meta-Arena spec artifacts were not created.")
    if set(lifecycle["state"]) != set(LIFECYCLE_STATES):
        raise RuntimeError("Candidate lifecycle state contract is incomplete.")
    if set(roles["role"]) != set(ROLES):
        raise RuntimeError("Role permutation contract is incomplete.")
    required_scores = {
        "NET_RETURN", "CAGR", "DRAWDOWN", "RETURN_DD_EFFICIENCY",
        "OOS_STABILITY", "WF_STABILITY", "STRESS_SURVIVAL",
        "CONCENTRATION_PENALTY", "COST_DRAG_PENALTY",
        "FILL_REALISM_PENALTY", "PIT_PENALTY", "OVERFIT_PENALTY",
        "ROLE_USEFULNESS_BONUS", "DIVERSIFICATION_BONUS",
        "LOW_PRIORITY_RETENTION_SCORE",
    }
    if set(scoring["score_component"]) != required_scores:
        raise RuntimeError("Scoring rubric component contract is incomplete.")
    if retention["candidate_deleted"].map(as_bool).any():
        raise RuntimeError("Retention policy unexpectedly deletes a candidate.")
    status = ready.iloc[0]
    if (
        as_bool(status["benchmark_underperformance_deletes_candidate"])
        or as_bool(status["promotion_eligible"])
        or as_bool(status["tiny_paper_allowed"])
        or as_bool(status["production_allowed"])
        or as_bool(status["live_router_allowed"])
    ):
        raise RuntimeError("Forbidden Meta-Arena permission or deletion policy enabled.")

    print(ready.to_csv(index=False).strip())
    print()
    print(lifecycle.to_csv(index=False).strip())
    print()
    print(benchmarks.to_csv(index=False).strip())
    print()
    print(retention.to_csv(index=False).strip())
    print()
    print(tuning.to_csv(index=False).strip())
    print()
    print(combinations.to_csv(index=False).strip())
    print()
    print(scoring.to_csv(index=False).strip())
    print()
    print(roadmap.to_csv(index=False).strip())
    print()
    print(report)
    print()
    print(dossier)


if __name__ == "__main__":
    main()
