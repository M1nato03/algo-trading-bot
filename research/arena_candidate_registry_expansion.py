"""Build the research-only Strategy Arena candidate control registry.

This script synthesizes existing reports and planning documents. It does not
run a backtest, mutate source evidence, or authorize paper/production/live use.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARENA = ROOT / "reports" / "strategy_arena"
OUT = ARENA / "candidate_registry_expansion"
DOSSIER = ROOT / "docs" / "strategy_dossiers" / "ARENA_CANDIDATE_REGISTRY_EXPANSION.md"

FILES = {
    "rankings": ARENA / "strategy_arena_baseline_rankings.csv",
    "legacy_registry": ARENA / "strategy_arena_candidate_registry.csv",
    "pa_router_status": ARENA / "price_action_breakout_52w_post_variant_router_recertification"
    / "price_action_52w_post_variant_router_candidate_status.csv",
    "pa_router_inventory": ARENA / "price_action_breakout_52w_variant_router"
    / "pa52_variant_inventory.csv",
    "pa_router_readiness": ARENA / "price_action_breakout_52w_variant_router"
    / "pa52_variant_router_readiness.csv",
    "pa_true_oos": ARENA / "price_action_breakout_52w_router_c_true_oos"
    / "pa52_router_c_true_oos_recertification_summary.csv",
    "supertrend_readiness": ARENA / "supertrend_adapter_v2" / "supertrend_v2_arena_readiness.csv",
    "supertrend_roles": ARENA / "supertrend_adapter_v2" / "supertrend_v2_role_profile.csv",
    "supertrend_capacity": ARENA / "supertrend_v2_capacity_frontier"
    / "supertrend_capacity_readiness.csv",
    "interaction_readiness": ARENA / "strategy_interaction_arena_v0_1"
    / "interaction_arena_readiness.csv",
    "old_pool_a": ROOT / "reports" / "pool_a_champion_adapter"
    / "old_pool_a_champion_replay_summary.csv",
    "v08_readiness": ROOT / "reports" / "data_integrity"
    / "v0_8_simple_core_shadow_baseline_readiness.csv",
    "pool_b": ROOT / "reports" / "pool_b_certification" / "pool_b_certification_summary.csv",
    "lowvol": ROOT / "reports" / "sector_rotation_daily" / "low_vol_sector_daily_summary.csv",
    "lowvol_pit": ROOT / "reports" / "sector_rotation_certification"
    / "low_vol_pit_sector_summary.csv",
    "sector_rotation": ROOT / "reports" / "sector_rotation" / "sector_rotation_curve_summary.csv",
    "hmm": ROOT / "reports" / "governance"
    / "v0_8_hmm_snapshot_retrain_recertification_summary.csv",
    "feature_roadmap": ROOT / "FEATURE_ROADMAP.md",
    "feature_registry": ROOT / "feature_registry.json",
    "master_backlog": ROOT / "quant_sniper_master_backlog.md",
    "remaining_tasks": ROOT / "docs" / "strategy_dossiers" / "MASTER_REMAINING_TASKS_LEDGER.md",
}

REGISTRY_COLUMNS = [
    "strategy_id",
    "family",
    "source",
    "current_status",
    "best_known_return",
    "best_known_dd",
    "OOS_status",
    "WF_status",
    "stress_status",
    "concentration_status",
    "cost_proof_status",
    "fill_realism_status",
    "PIT_status",
    "capital_exposure_status",
    "arena_rank_eligible",
    "promotion_eligible",
    "tiny_paper_allowed",
    "production_allowed",
    "live_router_allowed",
    "blockers",
    "suitable_roles",
    "next_required_adapter",
    "exact_next_task",
    "priority",
]

FALSE_PERMISSIONS = {
    "promotion_eligible": False,
    "tiny_paper_allowed": False,
    "production_allowed": False,
    "live_router_allowed": False,
}

FINAL_LABEL = "ARENA_CANDIDATE_REGISTRY_EXPANDED_RESEARCH_CONTROL_READY"
RECOMMENDED_NEXT_TASK = "BUILD_DASHBOARD_ARENA_REGISTRY_PANEL"
HARD_WARNING = (
    "Nothing in this registry authorizes live trading, broker execution, tiny paper, "
    "production routing, or mutation of runtime state."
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


def row(frame: pd.DataFrame, column: str | None = None, value: str | None = None) -> dict[str, Any]:
    if frame.empty:
        return {}
    if column and column in frame.columns:
        selected = frame[frame[column].astype(str) == str(value)]
        return selected.iloc[0].to_dict() if not selected.empty else {}
    return frame.iloc[0].to_dict()


def value(record: dict[str, Any], key: str, default: Any = "") -> Any:
    result = record.get(key, default)
    return default if pd.isna(result) else result


def number(record: dict[str, Any], key: str, default: Any = "") -> Any:
    result = value(record, key, default)
    if result == "":
        return ""
    try:
        return round(float(result), 4)
    except (TypeError, ValueError):
        return default


def candidate(
    strategy_id: str,
    family: str,
    source: str,
    current_status: str,
    best_known_return: Any = "",
    best_known_dd: Any = "",
    OOS_status: str = "MISSING",
    WF_status: str = "MISSING",
    stress_status: str = "MISSING",
    concentration_status: str = "UNKNOWN",
    cost_proof_status: str = "MISSING",
    fill_realism_status: str = "MISSING",
    PIT_status: str = "UNKNOWN",
    capital_exposure_status: str = "UNKNOWN",
    arena_rank_eligible: bool = False,
    blockers: str = "",
    suitable_roles: str = "RESEARCH_CANDIDATE",
    next_required_adapter: str = "NONE",
    exact_next_task: str = "",
    priority: str = "P2",
) -> dict[str, Any]:
    return {
        "strategy_id": strategy_id,
        "family": family,
        "source": source,
        "current_status": current_status,
        "best_known_return": best_known_return,
        "best_known_dd": best_known_dd,
        "OOS_status": OOS_status,
        "WF_status": WF_status,
        "stress_status": stress_status,
        "concentration_status": concentration_status,
        "cost_proof_status": cost_proof_status,
        "fill_realism_status": fill_realism_status,
        "PIT_status": PIT_status,
        "capital_exposure_status": capital_exposure_status,
        "arena_rank_eligible": arena_rank_eligible,
        **FALSE_PERMISSIONS,
        "blockers": blockers or "NONE_FOR_RESEARCH_RANKING",
        "suitable_roles": suitable_roles,
        "next_required_adapter": next_required_adapter,
        "exact_next_task": exact_next_task,
        "priority": priority,
    }


def require_core_sources(frames: dict[str, pd.DataFrame]) -> None:
    required = ["rankings", "legacy_registry", "pa_router_status", "supertrend_readiness"]
    missing = [name for name in required if frames[name].empty]
    text_missing = [
        name
        for name in ["feature_roadmap", "feature_registry", "master_backlog"]
        if not FILES[name].exists() or FILES[name].stat().st_size == 0
    ]
    if missing or text_missing:
        raise RuntimeError(f"Required registry evidence missing: {missing + text_missing}")
    feature_data = json.loads(FILES["feature_registry"].read_text(encoding="utf-8"))
    feature_names = {item.get("feature_name") for item in feature_data.get("features", [])}
    required_features = {"RSI_14", "MACD_Hist", "Dist_SMA_200", "Sector relative strength"}
    if not required_features.issubset(feature_names):
        raise RuntimeError(
            f"Feature registry is missing required candidate evidence: "
            f"{sorted(required_features - feature_names)}"
        )


def build_registry(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rankings = frames["rankings"]
    pa_status = frames["pa_router_status"]
    pa_inventory = frames["pa_router_inventory"]

    pa = row(rankings, "strategy_id", "PRICE_ACTION_BREAKOUT_52W")
    router_c = row(pa_status, "candidate_id", "PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF")
    router_b = row(pa_status, "candidate_id", "PRICE_ACTION_BREAKOUT_52W_ROUTER_B_RISK_OFF_SWITCH")
    oracle = row(pa_status, "candidate_id", "PRICE_ACTION_BREAKOUT_52W_ORACLE_DIAGNOSTIC")
    atr2 = row(pa_inventory, "variant_id", "RISK::ATR2")
    combo = row(pa_inventory, "variant_id", "RISK::COMBO_ATR3_PARTIAL25")
    true_oos = row(frames["pa_true_oos"])

    st = row(frames["supertrend_readiness"])
    st_cap = row(frames["supertrend_capacity"])
    interaction = row(frames["interaction_readiness"])
    old = row(frames["old_pool_a"])
    pool_b = row(frames["pool_b"], "variant", "POOL_B_RECOVERY")
    lowvol = row(frames["lowvol"])
    lowvol_pit = row(frames["lowvol_pit"])
    sector = row(frames["sector_rotation"], "variant", "BASELINE_SECTOR_ROTATION")
    hmm = row(frames["hmm"])

    sources = {name: rel(path) for name, path in FILES.items()}
    rows: list[dict[str, Any]] = [
        candidate(
            "PRICE_ACTION_BREAKOUT_52W",
            "PRICE_ACTION_52W_VARIANTS",
            sources["rankings"],
            "RANK_READY_SHADOW",
            number(pa, "net_return_fees_slippage_pct"),
            number(pa, "max_drawdown_pct"),
            "WATCH",
            "PASS",
            "PASS",
            "WATCH",
            value(pa, "cost_proof_level", "SYMBOL_LEVEL_PROOF_AVAILABLE"),
            "PASS_WITH_WATCH_SCENARIOS",
            "PENDING_CORPORATE_ACTION_EVIDENCE",
            "SIZING_GOVERNED",
            True,
            "PIT_CORPORATE_ACTION_EVIDENCE_PENDING;LIVE_EXECUTION_PROOF_MISSING;"
            "HIGH_RETURN_SANITY_WATCH",
            "ARENA_PRIMARY;BREAKOUT_ALPHA",
            "OOS_DEEP_DIVE_ADAPTER",
            "BUILD_PRICE_ACTION_52W_OOS_DEEP_DIVE",
            "P0",
        ),
        candidate(
            "PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF",
            "PRICE_ACTION_52W_VARIANTS",
            f"{sources['pa_router_status']};{sources['pa_true_oos']}",
            "WATCH_ALTERNATE",
            number(router_c, "net_return_fees_slippage_pct"),
            number(router_c, "max_drawdown_pct"),
            "WATCH_INSUFFICIENT_TRUE_OOS",
            value(router_c, "walkforward_status", "WATCH"),
            value(router_c, "stress_status", "PASS"),
            value(router_c, "concentration_status", "WATCH"),
            "SYMBOL_LEVEL_PROOF_AVAILABLE",
            "COMMON_CAPITAL_DELAYED_CLOSE",
            "PENDING_CORPORATE_ACTION_EVIDENCE",
            "COMMON_CAPITAL_GOVERNED",
            False,
            value(true_oos, "failure_reason", "INSUFFICIENT_POST_FREEZE_MARKET_AND_TRADE_EVIDENCE"),
            "UNRANKED_ALTERNATE;REGIME_ROUTER",
            "TRUE_OOS_ACCUMULATION_ADAPTER",
            value(true_oos, "exact_next_task", "ACCUMULATE_POST_FREEZE_ROUTER_C_TRUE_OOS_SAMPLE"),
            "P0",
        ),
        candidate(
            "PRICE_ACTION_BREAKOUT_52W_ROUTER_B_RISK_OFF_SWITCH",
            "PRICE_ACTION_52W_VARIANTS",
            sources["pa_router_status"],
            "GOVERNANCE_BLOCKED",
            number(router_b, "net_return_fees_slippage_pct"),
            number(router_b, "max_drawdown_pct"),
            value(router_b, "oos_status", "WATCH"),
            value(router_b, "walkforward_status", "WATCH"),
            value(router_b, "stress_status", "PASS"),
            "BLOCK_74.1285_PCT",
            "SYMBOL_LEVEL_PROOF_AVAILABLE",
            "COMMON_CAPITAL_DELAYED_CLOSE",
            "PENDING_CORPORATE_ACTION_EVIDENCE",
            "COMMON_CAPITAL_GOVERNED",
            False,
            "POSITIVE_PNL_CONCENTRATION_74.1285_PCT",
            "BLOCKED_DIAGNOSTIC",
            "CONCENTRATION_REMEDIATION_RESEARCH",
            "RESEARCH_ROUTER_B_CONCENTRATION_REMEDIATION_ONLY",
            "P3",
        ),
        candidate(
            "PRICE_ACTION_BREAKOUT_52W_ATR2_LOW_DD",
            "PRICE_ACTION_52W_VARIANTS",
            sources["pa_router_inventory"],
            "WATCH_ALTERNATE",
            number(atr2, "original_net_return_fees_slippage_pct"),
            number(atr2, "original_max_drawdown_pct"),
            "PASS",
            "PASS",
            "WATCH",
            "WATCH",
            "SYMBOL_LEVEL_PROOF_AVAILABLE",
            "DELAYED_CLOSE_REBUILT",
            "PENDING_CORPORATE_ACTION_EVIDENCE",
            "SOURCE_NOTIONAL_NOT_PRIMARY_COMPARABLE",
            False,
            "LOW_RETURN_RELATIVE_TO_PRIMARY;CAPITAL_CONVENTION_NOT_PRIMARY_COMPARABLE",
            "LOW_DRAWDOWN_SLEEVE;RISK_OFF_ALTERNATE",
            "COMMON_CAPITAL_VARIANT_ADAPTER",
            "BUILD_NEXT_PRICE_ACTION_VARIANT_ADAPTER",
            "P1",
        ),
        candidate(
            "PRICE_ACTION_BREAKOUT_52W_COMBO_ATR3_PARTIAL25",
            "PRICE_ACTION_52W_VARIANTS",
            sources["pa_router_inventory"],
            "WATCH_ALTERNATE",
            number(combo, "original_net_return_fees_slippage_pct"),
            number(combo, "original_max_drawdown_pct"),
            "PASS",
            "PASS",
            "WATCH",
            "WATCH",
            "SYMBOL_LEVEL_PROOF_AVAILABLE",
            "DELAYED_CLOSE_REBUILT",
            "PENDING_CORPORATE_ACTION_EVIDENCE",
            "SOURCE_NOTIONAL_NOT_PRIMARY_COMPARABLE",
            False,
            "STRESS_WATCH;CAPITAL_CONVENTION_NOT_PRIMARY_COMPARABLE",
            "RISK_ON_SLEEVE;PARTIAL_EXIT_VARIANT",
            "COMMON_CAPITAL_VARIANT_ADAPTER",
            "BUILD_NEXT_PRICE_ACTION_VARIANT_ADAPTER",
            "P1",
        ),
        candidate(
            "PRICE_ACTION_BREAKOUT_52W_ORACLE_DIAGNOSTIC",
            "PRICE_ACTION_52W_VARIANTS",
            sources["pa_router_status"],
            "ARCHIVE_REFERENCE_ONLY",
            number(oracle, "net_return_fees_slippage_pct"),
            "",
            "NOT_APPLICABLE",
            "NOT_APPLICABLE",
            "NOT_APPLICABLE",
            "NOT_APPLICABLE",
            "SYMBOL_LEVEL_PROOF_AVAILABLE",
            "HINDSIGHT_DIAGNOSTIC",
            "NOT_APPLICABLE",
            "NON_DEPLOYABLE",
            False,
            "HINDSIGHT_YEAR_REGIME_SELECTION;ORACLE_NON_DEPLOYABLE",
            "UPPER_BOUND_DIAGNOSTIC",
            "NONE",
            "NO_ACTION_REFERENCE_ONLY",
            "P3",
        ),
        candidate(
            "SUPERTREND_V2_ST14_CAPACITY_UNLEVERED",
            "SUPERTREND_V2",
            sources["supertrend_capacity"],
            "RANK_READY_SHADOW",
            number(st_cap, "best_unlevered_net_return_fees_slippage_pct"),
            number(st_cap, "best_unlevered_max_drawdown_pct"),
            "PASS",
            "PASS",
            "PASS",
            "WATCH",
            "SYMBOL_LEVEL_CHILD_ORDER_PROOF",
            "PASS",
            "CURRENT_UNIVERSE_RESEARCH",
            "PASS_UNLEVERED",
            bool(value(st_cap, "arena_rank_eligible", True)),
            "NOT_ADOPTED_IN_BASELINE_RANKER;CURRENT_UNIVERSE_PIT_CAVEAT",
            "STANDALONE_TREND;DIVERSIFIER",
            "BASELINE_RANKER_REGISTRATION_ADAPTER",
            "BUILD_STRATEGY_ADAPTER_SUPERTREND_ROLE_TESTS",
            "P1",
        ),
        candidate(
            "SUPERTREND_V2_ST7_STANDALONE",
            "SUPERTREND_V2",
            sources["supertrend_readiness"],
            "WATCH_ALTERNATE",
            number(st, "best_standalone_net_return_fees_slippage_pct"),
            number(st, "best_standalone_max_drawdown_pct"),
            value(st, "oos_status", "WATCH"),
            value(st, "walkforward_status", "WATCH"),
            value(st, "stress_status", "PASS"),
            "WATCH",
            "SYMBOL_LEVEL_CHILD_ORDER_PROOF",
            value(st, "fill_realism_status", "PASS"),
            "CURRENT_UNIVERSE_RESEARCH",
            "PASS_UNLEVERED",
            False,
            "OOS_WATCH;WALKFORWARD_WATCH;ROLE_NOT_FINAL",
            "STANDALONE_TREND;DIVERSIFIER",
            "ROLE_TEST_ADAPTER",
            "BUILD_STRATEGY_ADAPTER_SUPERTREND_ROLE_TESTS",
            "P1",
        ),
        candidate(
            "SUPERTREND_V2_PA_FILTER_INTERACTION",
            "SUPERTREND_V2",
            f"{sources['supertrend_roles']};{sources['interaction_readiness']}",
            "NEEDS_OOS_VALIDATION",
            "",
            "",
            "WATCH",
            "WATCH",
            "PASS",
            "UNKNOWN",
            "INTERACTION_LEVEL_DERIVED",
            "SIMULATED_CAUSAL_ROLES",
            "INHERITS_COMPONENT_CAVEATS",
            "COMMON_CAPITAL_RESEARCH",
            False,
            "SUPERTREND_DID_NOT_IMPROVE_PA52_IN_V0_1;DEEP_ROLE_TEST_MISSING",
            "EXIT_OVERLAY;VETO_FILTER;CONFIRMATION_FILTER;SIZING_HELPER",
            "ROLE_TEST_ADAPTER",
            value(interaction, "exact_next_task", "TEST_SUPERTREND_AS_PRICE_ACTION_FILTER_DEEP_DIVE"),
            "P1",
        ),
        candidate(
            "OLD_POOL_A_CERTIFIED_REFERENCE",
            "OLD_POOL_A_CERTIFIED_REFERENCE",
            sources["old_pool_a"],
            "ARCHIVE_REFERENCE_ONLY",
            number(old, "replay_final_return_pct"),
            number(old, "replay_max_drawdown_pct"),
            "ARCHIVED_OOS_TRACE",
            "ARCHIVED_REFERENCE",
            "SURVIVORSHIP_STRESSED",
            "WATCH",
            "SYMBOL_LEVEL_PROOF_AVAILABLE",
            "EXACT_REPLAY",
            "ARCHIVE_PIT_CAVEAT",
            "REFERENCE_ONLY",
            False,
            "ARCHIVE_REFERENCE_NOT_EXECUTION_AUTHORITY;PIT_SURVIVORSHIP_CAVEAT",
            "HISTORICAL_BENCHMARK",
            "NONE",
            "PRESERVE_AS_CERTIFIED_REFERENCE",
            "P3",
        ),
        candidate(
            "V0_8_SIMPLE_CORE",
            "V0_8_FULL_SYSTEM",
            sources["rankings"],
            "RANK_READY_SHADOW",
            number(row(rankings, "strategy_id", "V0_8_SIMPLE_CORE"), "net_return_fees_slippage_pct"),
            number(row(rankings, "strategy_id", "V0_8_SIMPLE_CORE"), "max_drawdown_pct"),
            "PASS_WITH_RESTRICTIONS",
            "PASS_WITH_RESTRICTIONS",
            "PASS_WITH_RESTRICTIONS",
            "WATCH",
            "COMPONENT_LEVEL_DERIVED",
            "ORDER_INTENT_REPLAY",
            "PIT_BLOCKER_PRESENT",
            "COMPONENT_ALLOCATION_GOVERNED",
            True,
            "PIT_BLOCKER;COMPONENT_DERIVED_COST_PROOF;SHADOW_ONLY",
            "FULL_SYSTEM_BASELINE;DIVERSIFIED_CORE",
            "PIT_AND_COST_PROOF_ADAPTER",
            "BUILD_DASHBOARD_ARENA_REGISTRY_PANEL",
            "P0",
        ),
        candidate(
            "V0_8_CORE_PLUS_LOWVOL_5",
            "V0_8_FULL_SYSTEM",
            sources["rankings"],
            "RANK_READY_SHADOW",
            number(row(rankings, "strategy_id", "V0_8_CORE_PLUS_LOWVOL_5"), "net_return_fees_slippage_pct"),
            number(row(rankings, "strategy_id", "V0_8_CORE_PLUS_LOWVOL_5"), "max_drawdown_pct"),
            "PASS_WITH_RESTRICTIONS",
            "PASS_WITH_RESTRICTIONS",
            "PASS_WITH_RESTRICTIONS",
            "WATCH",
            "COMPONENT_LEVEL_DERIVED",
            "ORDER_INTENT_REPLAY",
            "BLOCKED_LOWVOL_PIT",
            "COMPONENT_ALLOCATION_GOVERNED",
            True,
            "LOW_VOL_PIT_SECTOR_BLOCKER;COMPONENT_DERIVED_COST_PROOF;SHADOW_ONLY",
            "FULL_SYSTEM_BASELINE;LOWVOL_DIVERSIFIER",
            "LOWVOL_PIT_ADAPTER",
            "RECONSTRUCT_LOWVOL_POINT_IN_TIME_SECTOR_MEMBERSHIP",
            "P0",
        ),
        candidate(
            "POOL_B_RECOVERY_TREND",
            "POOL_B_DIP_BUYER",
            sources["pool_b"],
            "GOVERNANCE_BLOCKED",
            number(pool_b, "total_return_pct"),
            number(pool_b, "max_drawdown_pct"),
            "CURRENT_UNIVERSE_REPLAY",
            "MISSING",
            "SURVIVORSHIP_STRESS_WATCH",
            "WATCH",
            "SYMBOL_LEVEL_FOR_SOME_COMPONENTS",
            "CLOSE_FILL_REALISM_MISSING",
            "PARTIAL_BLOCKING",
            "TRANCHE_CAPITAL_GOVERNED",
            False,
            "CURRENT_UNIVERSE_SURVIVORSHIP;PIT_PARTIAL;CORPORATE_ACTIONS;"
            "CLOSE_FILL_REALISM;EXIT_MODE_MISMATCH",
            "BEAR_DIP_BUYER;DIVERSIFIER",
            "UNIVERSAL_LEDGER_AND_PIT_ADAPTER",
            "BUILD_POOL_B_PIT_UNIVERSE_RECONSTRUCTION",
            "P1",
        ),
        candidate(
            "LOWVOL_SECTOR_ROTATION",
            "LOWVOL_SECTOR_ROTATION",
            f"{sources['lowvol']};{sources['lowvol_pit']}",
            "PIT_BLOCKED",
            number(lowvol, "total_return_pct"),
            number(lowvol, "max_drawdown_pct"),
            "MISSING",
            "MISSING",
            "WATCH",
            "WATCH",
            "DOCUMENTED_30_BPS_NOT_SYMBOL_LEVEL",
            "DAILY_MTM_RECONSTRUCTED",
            value(lowvol_pit, "pit_sector_blocker_status", "BLOCKING"),
            "REBALANCE_EXPOSURE_RECONSTRUCTED",
            False,
            "POINT_IN_TIME_CONSTITUENTS;CORPORATE_ACTION_CERTIFICATION;CURRENT_UNIVERSE_BIAS",
            "LOW_VOL_DIVERSIFIER;CHOPPY_MARKET_COMPLEMENT",
            "PIT_SECTOR_MEMBERSHIP_ADAPTER",
            "RECONSTRUCT_LOWVOL_POINT_IN_TIME_SECTOR_MEMBERSHIP",
            "P1",
        ),
        candidate(
            "HMM_REGIME_ADVISOR",
            "HMM_REGIME_ADVISOR",
            sources["hmm"],
            "GOVERNANCE_BLOCKED",
            "",
            "",
            "WATCH",
            "EXPANDING_RETRAIN_AVAILABLE",
            "STABILITY_WATCH",
            "NOT_APPLICABLE",
            "NOT_APPLICABLE_ADVISOR",
            "NOT_APPLICABLE_ADVISOR",
            "SNAPSHOT_RETRAINED",
            "NO_CAPITAL_AUTHORITY",
            False,
            f"POSTURE_SWITCHES_{value(hmm, 'posture_switch_count', 202)};"
            f"SHORT_RUNS_LT5D_{value(hmm, 'short_runs_lt5d', 134)};"
            "HARD_GATE_AND_SOFT_SCALER_DISABLED",
            "SHADOW_ADVISOR;REGIME_ANNOTATION",
            "STABILITY_AND_CALIBRATION_ADAPTER",
            "BUILD_HMM_ADVISOR_STABILITY_DEEP_DIVE",
            "P1",
        ),
        candidate(
            "MACD_SMA200_TREND",
            "MACD_SMA200",
            sources["feature_registry"],
            "NEEDS_LEDGER_ADAPTER",
            "",
            "",
            "MISSING",
            "MISSING",
            "MISSING",
            "UNKNOWN",
            "MISSING",
            "MISSING",
            "FEATURE_LEVEL_ONLY",
            "MISSING",
            False,
            "NO_STRATEGY_LEVEL_LEDGER;NO_OOS_REPORT;NO_COST_PROOF",
            "TREND_CONFIRMATION;STANDALONE_TECHNICAL",
            "UNIVERSAL_CHILD_ORDER_LEDGER_ADAPTER",
            "BUILD_MACD_SMA200_ARENA_ADAPTER",
            "P1",
        ),
        candidate(
            "NR7_BREAKOUT",
            "BAR_PATTERN_BREAKOUTS",
            sources["remaining_tasks"],
            "MISSING_REPORTS",
            blockers="NO_STANDARDIZED_REPORT;EXACT_CAUSAL_RULES_AND_LEDGER_MISSING",
            suitable_roles="VOLATILITY_COMPRESSION_BREAKOUT",
            next_required_adapter="PATTERN_RESEARCH_LEDGER_ADAPTER",
            exact_next_task="BUILD_NR7_PATTERN_RESEARCH_ADAPTER",
            priority="P2",
        ),
        candidate(
            "NR4_BREAKOUT",
            "BAR_PATTERN_BREAKOUTS",
            sources["remaining_tasks"],
            "MISSING_REPORTS",
            blockers="NO_STANDARDIZED_REPORT;EXACT_CAUSAL_RULES_AND_LEDGER_MISSING",
            suitable_roles="VOLATILITY_COMPRESSION_BREAKOUT",
            next_required_adapter="PATTERN_RESEARCH_LEDGER_ADAPTER",
            exact_next_task="BUILD_NR4_PATTERN_RESEARCH_ADAPTER",
            priority="P2",
        ),
        candidate(
            "INSIDE_BAR_BREAKOUT",
            "BAR_PATTERN_BREAKOUTS",
            sources["remaining_tasks"],
            "MISSING_REPORTS",
            blockers="NO_STANDARDIZED_REPORT;EXACT_CAUSAL_RULES_AND_LEDGER_MISSING",
            suitable_roles="COMPRESSION_BREAKOUT",
            next_required_adapter="PATTERN_RESEARCH_LEDGER_ADAPTER",
            exact_next_task="BUILD_INSIDE_BAR_PATTERN_RESEARCH_ADAPTER",
            priority="P2",
        ),
        candidate(
            "OUTSIDE_BAR_BREAKOUT",
            "BAR_PATTERN_BREAKOUTS",
            sources["remaining_tasks"],
            "MISSING_REPORTS",
            blockers="NO_STANDARDIZED_REPORT;EXACT_CAUSAL_RULES_AND_LEDGER_MISSING",
            suitable_roles="EXPANSION_REVERSAL_OR_CONTINUATION",
            next_required_adapter="PATTERN_RESEARCH_LEDGER_ADAPTER",
            exact_next_task="BUILD_OUTSIDE_BAR_PATTERN_RESEARCH_ADAPTER",
            priority="P2",
        ),
        candidate(
            "RSI_MEAN_REVERSION",
            "MEAN_REVERSION_RSI",
            "mean_reversion_final_v2.py;feature_registry.json",
            "NEEDS_LEDGER_ADAPTER",
            blockers="LEGACY_SCRIPTS_WITHOUT_STANDARDIZED_ARENA_REPORT;NO_SYMBOL_LEVEL_COST_PROOF",
            suitable_roles="MEAN_REVERSION;CHOPPY_MARKET_COMPLEMENT",
            next_required_adapter="UNIVERSAL_CHILD_ORDER_LEDGER_ADAPTER",
            exact_next_task="BUILD_MEAN_REVERSION_RSI_ARENA_ADAPTER",
            priority="P1",
        ),
        candidate(
            "OXFORDSTRAT_GAP",
            "OXFORDSTRAT_PATTERNS",
            sources["remaining_tasks"],
            "MISSING_REPORTS",
            blockers="EXACT_NON_PROPRIETARY_RULES_UNCONFIRMED;NO_FALSIFIABLE_REPORT",
            suitable_roles="GAP_CONTINUATION_OR_REVERSAL",
            next_required_adapter="PATTERN_DEFINITION_AND_LEDGER_ADAPTER",
            exact_next_task="DEFINE_AND_TEST_OXFORDSTRAT_GAP",
            priority="P2",
        ),
        candidate(
            "OXFORDSTRAT_ROSS_HOOK",
            "OXFORDSTRAT_PATTERNS",
            sources["remaining_tasks"],
            "MISSING_REPORTS",
            blockers="EXACT_NON_PROPRIETARY_RULES_UNCONFIRMED;NO_FALSIFIABLE_REPORT",
            suitable_roles="TREND_CONTINUATION_PATTERN",
            next_required_adapter="PATTERN_DEFINITION_AND_LEDGER_ADAPTER",
            exact_next_task="DEFINE_AND_TEST_ROSS_HOOK",
            priority="P2",
        ),
        candidate(
            "OXFORDSTRAT_SMASH_DAY",
            "OXFORDSTRAT_PATTERNS",
            sources["remaining_tasks"],
            "MISSING_REPORTS",
            blockers="EXACT_NON_PROPRIETARY_RULES_UNCONFIRMED;NO_FALSIFIABLE_REPORT",
            suitable_roles="REVERSAL_PATTERN",
            next_required_adapter="PATTERN_DEFINITION_AND_LEDGER_ADAPTER",
            exact_next_task="DEFINE_AND_TEST_SMASH_DAY",
            priority="P2",
        ),
        candidate(
            "SECTOR_RELATIVE_STRENGTH_MOMENTUM",
            "SECTOR_MOMENTUM",
            sources["sector_rotation"],
            "NEEDS_OOS_VALIDATION",
            number(sector, "total_return_pct"),
            number(sector, "max_drawdown_pct"),
            "MISSING",
            "MISSING",
            "WATCH",
            "WATCH",
            "AGGREGATE_COST_ONLY",
            "MONTHLY_CURVE",
            "CURRENT_SECTOR_MAP_CAVEAT",
            "REBALANCE_EXPOSURE_RECONSTRUCTED",
            False,
            "NO_UNTOUCHED_OOS;NO_WALKFORWARD;PIT_SECTOR_MEMBERSHIP_CAVEAT",
            "SECTOR_ROTATION;REGIME_COMPLEMENT;ALLOCATION_OVERLAY",
            "OOS_AND_PIT_SECTOR_ADAPTER",
            "BUILD_SECTOR_MOMENTUM_OOS_ADAPTER",
            "P1",
        ),
        candidate(
            "NETWORK_MOMENTUM_MST",
            "NETWORK_MOMENTUM",
            sources["remaining_tasks"],
            "FUTURE_RESEARCH",
            blockers="MST_CONSTRUCTION_UNCONFIRMED;SECTOR_UNIVERSE_AND_CADENCE_UNCONFIRMED",
            suitable_roles="SECTOR_LEADERSHIP_MAP;CONTAGION_FILTER",
            next_required_adapter="NETWORK_MOMENTUM_RESEARCH_ADAPTER",
            exact_next_task="BUILD_NETWORK_MOMENTUM_MST_EXPERIMENT",
            priority="P2",
        ),
        candidate(
            "FUTURE_PINESCRIPT_IMPORTS",
            "FUTURE_PINESCRIPT_IMPORTS",
            sources["feature_roadmap"],
            "FUTURE_RESEARCH",
            blockers="NO_IMPORTED_STRATEGY;CAUSALITY_AND_FILL_SEMANTICS_UNDEFINED",
            suitable_roles="IMPORT_INBOX",
            next_required_adapter="PINESCRIPT_IMPORT_ADAPTER",
            exact_next_task="BUILD_PINESCRIPT_IMPORT_ADAPTER",
            priority="P1",
        ),
        candidate(
            "FUTURE_PAPER_DERIVED_STRATEGIES",
            "FUTURE_PAPER_DERIVED",
            sources["feature_roadmap"],
            "FUTURE_RESEARCH",
            blockers="NO_SELECTED_PAPER;REPLICATION_CONTRACT_AND_DATA_LICENSE_UNDEFINED",
            suitable_roles="RESEARCH_INBOX",
            next_required_adapter="PAPER_REPLICATION_ADAPTER",
            exact_next_task="SELECT_NEXT_PAPER_DERIVED_STRATEGY",
            priority="P2",
        ),
    ]
    result = pd.DataFrame(rows, columns=REGISTRY_COLUMNS)
    if result["strategy_id"].duplicated().any():
        raise RuntimeError("Duplicate strategy_id in expanded registry")
    if result[list(FALSE_PERMISSIONS)].any(axis=None):
        raise RuntimeError("A forbidden promotion/paper/production/live permission was enabled")
    return result


def build_taxonomy(registry: pd.DataFrame) -> pd.DataFrame:
    descriptions = {
        "PRICE_ACTION_52W_VARIANTS": "52-week breakout primary, risk overlays, and causal routers.",
        "SUPERTREND_V2": "Standalone Supertrend, capacity, and interaction-role candidates.",
        "OLD_POOL_A_CERTIFIED_REFERENCE": "Exact archived replay retained only as a historical benchmark.",
        "V0_8_FULL_SYSTEM": "Simple Core and Core plus LowVol full-system shadow baselines.",
        "POOL_B_DIP_BUYER": "SMA200 tranche dip buyer and recovery-trend exit research.",
        "LOWVOL_SECTOR_ROTATION": "Low-volatility sector rotation diversification sleeve.",
        "HMM_REGIME_ADVISOR": "Regime annotation/advisor with no allocation authority.",
        "MACD_SMA200": "Classic trend confirmation family awaiting strategy-level evidence.",
        "BAR_PATTERN_BREAKOUTS": "NR7, NR4, inside-bar, and outside-bar pattern research.",
        "MEAN_REVERSION_RSI": "RSI and related price mean-reversion strategies.",
        "OXFORDSTRAT_PATTERNS": "Gap, Ross Hook, and Smash Day falsifiable pattern studies.",
        "SECTOR_MOMENTUM": "Sector relative-strength and rotation candidates.",
        "NETWORK_MOMENTUM": "Graph/MST sector leadership and contagion research.",
        "FUTURE_PINESCRIPT_IMPORTS": "Future externally specified PineScript strategy imports.",
        "FUTURE_PAPER_DERIVED": "Future strategies replicated from selected research papers.",
    }
    rows = []
    for index, (family, group) in enumerate(registry.groupby("family", sort=False), start=1):
        rows.append(
            {
                "family_id": f"F{index:02d}",
                "family": family,
                "description": descriptions[family],
                "candidate_count": len(group),
                "highest_priority": sorted(group["priority"].unique())[0],
                "rank_eligible_count": int(group["arena_rank_eligible"].sum()),
                "default_permissions": "RESEARCH_ONLY_NO_TINY_PAPER_NO_PRODUCTION_NO_LIVE",
            }
        )
    return pd.DataFrame(rows)


def build_readiness_matrix(registry: pd.DataFrame) -> pd.DataFrame:
    matrix = registry[
        [
            "strategy_id",
            "current_status",
            "OOS_status",
            "WF_status",
            "stress_status",
            "concentration_status",
            "cost_proof_status",
            "fill_realism_status",
            "PIT_status",
            "capital_exposure_status",
            "arena_rank_eligible",
            "promotion_eligible",
            "tiny_paper_allowed",
            "production_allowed",
            "live_router_allowed",
            "priority",
        ]
    ].copy()
    matrix.insert(2, "source_evidence_present", ~registry["current_status"].eq("FUTURE_RESEARCH"))
    matrix.insert(
        3,
        "standardized_arena_report",
        ~registry["current_status"].isin(["MISSING_REPORTS", "FUTURE_RESEARCH", "NEEDS_LEDGER_ADAPTER"]),
    )
    return matrix


def build_adapter_backlog(registry: pd.DataFrame) -> pd.DataFrame:
    backlog = registry[registry["next_required_adapter"].ne("NONE")].copy()
    backlog.insert(0, "backlog_rank", range(1, len(backlog) + 1))
    return backlog[
        [
            "backlog_rank",
            "strategy_id",
            "family",
            "priority",
            "current_status",
            "next_required_adapter",
            "exact_next_task",
            "blockers",
        ]
    ]


def build_blockers(registry: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, item in registry.iterrows():
        if item["blockers"] == "NONE_FOR_RESEARCH_RANKING":
            continue
        for blocker in str(item["blockers"]).split(";"):
            blocker = blocker.strip()
            if not blocker:
                continue
            padded = f"_{blocker}_"
            category = next(
                (
                    label
                    for token, label in [
                        ("_PIT_", "PIT_DATA"),
                        ("POINT_IN_TIME", "PIT_DATA"),
                        ("_OOS_", "OOS_VALIDATION"),
                        ("WALKFORWARD", "WALKFORWARD"),
                        ("COST", "COST_PROOF"),
                        ("FILL", "FILL_REALISM"),
                        ("CONCENTRATION", "CONCENTRATION"),
                        ("HINDSIGHT", "NON_DEPLOYABLE"),
                        ("ORACLE", "NON_DEPLOYABLE"),
                        ("REPORT", "MISSING_EVIDENCE"),
                        ("RULE", "SPECIFICATION"),
                        ("LEDGER", "LEDGER_ADAPTER"),
                    ]
                    if token in padded
                ),
                "GOVERNANCE",
            )
            rows.append(
                {
                    "strategy_id": item["strategy_id"],
                    "family": item["family"],
                    "priority": item["priority"],
                    "blocker": blocker,
                    "blocker_category": category,
                    "severity": "BLOCKING" if item["current_status"] in {"GOVERNANCE_BLOCKED", "PIT_BLOCKED"} else "REQUIRED",
                    "clearance_task": item["exact_next_task"],
                }
            )
    return pd.DataFrame(rows)


def build_priority_queue(registry: pd.DataFrame) -> pd.DataFrame:
    order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    status_order = {
        "RANK_READY_SHADOW": 0,
        "WATCH_ALTERNATE": 1,
        "NEEDS_OOS_VALIDATION": 2,
        "NEEDS_LEDGER_ADAPTER": 3,
        "NEEDS_SYMBOL_LEVEL_COST_PROOF": 4,
        "PIT_BLOCKED": 5,
        "GOVERNANCE_BLOCKED": 6,
        "MISSING_REPORTS": 7,
        "FUTURE_RESEARCH": 8,
        "ARCHIVE_REFERENCE_ONLY": 9,
    }
    queue = registry.copy()
    queue["_p"] = queue["priority"].map(order)
    queue["_s"] = queue["current_status"].map(status_order)
    queue = queue.sort_values(["_p", "_s", "strategy_id"]).drop(columns=["_p", "_s"]).reset_index(drop=True)
    queue.insert(0, "queue_rank", range(1, len(queue) + 1))
    return queue[
        [
            "queue_rank",
            "strategy_id",
            "family",
            "priority",
            "current_status",
            "arena_rank_eligible",
            "suitable_roles",
            "exact_next_task",
            "blockers",
        ]
    ]


def markdown_table(frame: pd.DataFrame) -> str:
    if frame.empty:
        return "_No rows._"
    view = frame.fillna("").astype(str)
    lines = [
        "| " + " | ".join(view.columns) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, record in view.iterrows():
        lines.append("| " + " | ".join(record[col].replace("|", "/") for col in view.columns) + " |")
    return "\n".join(lines)


def report_text(
    registry: pd.DataFrame,
    priority: pd.DataFrame,
    blockers: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    primary = registry[registry["strategy_id"].eq("PRICE_ACTION_BREAKOUT_52W")].iloc[0]
    watches = registry[registry["current_status"].eq("WATCH_ALTERNATE")]
    blocked = registry[registry["current_status"].isin(["GOVERNANCE_BLOCKED", "PIT_BLOCKED"])]
    adapters = build_adapter_backlog(registry).head(12)
    top = priority.head(10)
    return f"""# Strategy Arena Candidate Registry Expansion

Generated: {datetime.now().isoformat(timespec="seconds")}

## Executive verdict

The master research control table now covers {len(registry)} candidates across
{registry["family"].nunique()} families. It reconciles current Arena evidence with
the roadmap, preserves all promotion and execution permissions as false, and labels
missing evidence explicitly. Final label: `{FINAL_LABEL}`.

## Current Arena top candidate

`{primary["strategy_id"]}` remains the rank-ready shadow primary with best-known
net return `{primary["best_known_return"]}%`, drawdown `{primary["best_known_dd"]}%`,
and current status `{primary["current_status"]}`. Its OOS, PIT, and high-return
sanity caveats remain open.

## Current WATCH alternates

{markdown_table(watches[["strategy_id", "best_known_return", "best_known_dd", "OOS_status", "exact_next_task"]])}

## Blocked candidates

{markdown_table(blocked[["strategy_id", "current_status", "blockers", "exact_next_task"]])}

## Adapter backlog

{markdown_table(adapters)}

## Top 10 priority queue

{markdown_table(top)}

## What to build next

Recommended next task: `{RECOMMENDED_NEXT_TASK}`.

The panel should consume these generated CSVs read-only, expose current candidate
status and blockers, and preserve every false permission. Strategy-specific follow-up
remains led by PA52 prospective Router C evidence, PA52 OOS deep-dive work, LowVol
PIT reconstruction, and Supertrend role tests.

## Readiness

{markdown_table(readiness)}

## Hard warning

{HARD_WARNING}
"""


def dossier_text(registry: pd.DataFrame, priority: pd.DataFrame, readiness: pd.DataFrame) -> str:
    return f"""# Arena Candidate Registry Expansion

## Verdict

The research-only Strategy Arena registry is established as the control table for
future tournament work. It contains {len(registry)} candidates across
{registry["family"].nunique()} families and carries final label `{FINAL_LABEL}`.

The current Arena leader remains `PRICE_ACTION_BREAKOUT_52W`. Router C remains a
WATCH alternate because the post-freeze true-OOS sample is still empty. Supertrend
v2 has a rank-ready unlevered capacity candidate but has not been adopted as an
Arena-ranked baseline. V0.8 candidates remain shadow-only. Old Pool A is retained
only as an archive reference.

## Governance rules

- Every candidate has promotion, tiny-paper, production, and live-router permission set to false.
- Missing reports and adapters are visible blockers, not inferred evidence.
- Newer recertifications override stale candidate-registry labels.
- Oracle and leverage diagnostics remain non-deployable.
- Source reports are consumed read-only.

## Highest-priority work

{markdown_table(priority.head(10)[["queue_rank", "strategy_id", "priority", "current_status", "exact_next_task"]])}

## Recommended next task

`{RECOMMENDED_NEXT_TASK}`

This is the appropriate registry-level next step because it exposes the control
table without altering any strategy, router, scanner, executor, broker, or runtime
state.

## Registry readiness

{markdown_table(readiness)}

## Hard no-live warning

{HARD_WARNING}
"""


def main() -> None:
    frames = {name: read_csv(path) for name, path in FILES.items() if path.suffix.lower() == ".csv"}
    require_core_sources(frames)
    registry = build_registry(frames)
    taxonomy = build_taxonomy(registry)
    matrix = build_readiness_matrix(registry)
    adapters = build_adapter_backlog(registry)
    blockers = build_blockers(registry)
    priority = build_priority_queue(registry)

    readiness = pd.DataFrame(
        [
            {
                "registry_created": True,
                "candidate_count": len(registry),
                "rank_ready_count": int(registry["current_status"].eq("RANK_READY_SHADOW").sum()),
                "watch_count": int(registry["current_status"].eq("WATCH_ALTERNATE").sum()),
                "adapter_needed_count": int(
                    registry["current_status"].isin(
                        ["NEEDS_LEDGER_ADAPTER", "NEEDS_SYMBOL_LEVEL_COST_PROOF"]
                    ).sum()
                ),
                "governance_blocked_count": int(
                    registry["current_status"].isin(["GOVERNANCE_BLOCKED", "PIT_BLOCKED"]).sum()
                ),
                "p0_count": int(registry["priority"].eq("P0").sum()),
                "p1_count": int(registry["priority"].eq("P1").sum()),
                "recommended_next_task": RECOMMENDED_NEXT_TASK,
                "final_registry_label": FINAL_LABEL,
            }
        ]
    )

    OUT.mkdir(parents=True, exist_ok=True)
    outputs = {
        "arena_candidate_registry_expanded.csv": registry,
        "arena_candidate_family_taxonomy.csv": taxonomy,
        "arena_candidate_readiness_matrix.csv": matrix,
        "arena_candidate_adapter_backlog.csv": adapters,
        "arena_candidate_governance_blockers.csv": blockers,
        "arena_candidate_priority_queue.csv": priority,
        "arena_candidate_registry_readiness.csv": readiness,
    }
    for name, frame in outputs.items():
        frame.to_csv(OUT / name, index=False)

    report = report_text(registry, priority, blockers, readiness)
    (OUT / "arena_candidate_registry_expansion_report.md").write_text(report, encoding="utf-8")
    DOSSIER.parent.mkdir(parents=True, exist_ok=True)
    DOSSIER.write_text(dossier_text(registry, priority, readiness), encoding="utf-8")

    expected = list(outputs) + ["arena_candidate_registry_expansion_report.md"]
    if len(expected) != 8 or any(not (OUT / name).exists() or (OUT / name).stat().st_size == 0 for name in expected):
        raise RuntimeError("Registry expansion did not create exactly eight non-empty report artifacts")


if __name__ == "__main__":
    main()
