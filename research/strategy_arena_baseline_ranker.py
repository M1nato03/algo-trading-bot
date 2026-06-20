"""Caveat-aware baseline ranker for the Strategy Arena.

Research-only ranking task. Ranks only research-comparable baselines and keeps
promotion eligibility disabled for every candidate.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
ARENA = REPORTS / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"

CANDIDATE_REGISTRY = ARENA / "strategy_arena_candidate_registry.csv"
BASELINE_CANDIDATES = ARENA / "strategy_arena_baseline_candidates.csv"
COST_MAPPING = ARENA / "strategy_arena_cost_interface_mapping.csv"
OUTPUT_CONTRACT = ARENA / "strategy_arena_output_contract.csv"
SNAPSHOT_SUMMARY = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_summary.csv"
V08_COST_PERFORMANCE = REPORTS / "execution_cost_ledger" / "v0_8_child_order_cost_adjusted_performance.csv"
SYMBOL_COST_SUMMARY = REPORTS / "execution_cost_ledger" / "symbol_level_child_order_cost_summary.csv"
FINAL_LOCK = REPORTS / "governance" / "v0_8_final_shadow_governance_lock.csv"
EXEC_COST_RECERT = REPORTS / "governance" / "v0_8_execution_cost_blocker_recertification_summary.csv"
HMM_RECERT = REPORTS / "governance" / "v0_8_hmm_snapshot_retrain_recertification_summary.csv"
PRICE_ACTION_DIR = ARENA / "price_action_breakout_52w"
PRICE_ACTION_ARENA_ROW = PRICE_ACTION_DIR / "price_action_52w_arena_candidate_row.csv"
PRICE_ACTION_PERFORMANCE = PRICE_ACTION_DIR / "price_action_52w_performance_summary.csv"
PRICE_ACTION_READINESS = PRICE_ACTION_DIR / "price_action_52w_adapter_readiness.csv"
PRICE_ACTION_COST_SUMMARY = PRICE_ACTION_DIR / "price_action_52w_cost_summary.csv"
PRICE_ACTION_DELAYED_DIR = ARENA / "price_action_breakout_52w_delayed_close_validation"
PRICE_ACTION_DELAYED_READINESS = PRICE_ACTION_DELAYED_DIR / "price_action_52w_delayed_close_readiness.csv"
PRICE_ACTION_DELAYED_PERFORMANCE = PRICE_ACTION_DELAYED_DIR / "price_action_52w_delayed_close_performance_summary.csv"
PRICE_ACTION_DELAYED_OOS = PRICE_ACTION_DELAYED_DIR / "price_action_52w_delayed_close_oos_performance.csv"
PRICE_ACTION_DELAYED_WALKFORWARD = PRICE_ACTION_DELAYED_DIR / "price_action_52w_delayed_close_walkforward_performance.csv"
PRICE_ACTION_DELAYED_STRESS = PRICE_ACTION_DELAYED_DIR / "price_action_52w_delayed_close_stress_summary.csv"
PRICE_ACTION_POST_SIZING_DIR = ARENA / "price_action_breakout_52w_post_sizing_recertification"
PRICE_ACTION_POST_SIZING_SUMMARY = PRICE_ACTION_POST_SIZING_DIR / "price_action_52w_post_sizing_recertification_summary.csv"
PRICE_ACTION_POST_SIZING_STATUS = PRICE_ACTION_POST_SIZING_DIR / "price_action_52w_post_sizing_candidate_status.csv"
PRICE_ACTION_POST_SIZING_BLOCKERS = PRICE_ACTION_POST_SIZING_DIR / "price_action_52w_post_sizing_blocker_ledger.csv"
PRICE_ACTION_SIZING_DIR = ARENA / "price_action_breakout_52w_position_sizing"
PRICE_ACTION_SIZING_READINESS = PRICE_ACTION_SIZING_DIR / "price_action_52w_position_sizing_readiness.csv"
PRICE_ACTION_SIZING_CHAMPIONS = PRICE_ACTION_SIZING_DIR / "price_action_52w_position_sizing_champion_candidates.csv"
PRICE_ACTION_POST_ROUTER_DIR = ARENA / "price_action_breakout_52w_post_variant_router_recertification"
PRICE_ACTION_POST_ROUTER_SUMMARY = PRICE_ACTION_POST_ROUTER_DIR / "price_action_52w_post_variant_router_recertification_summary.csv"
PRICE_ACTION_POST_ROUTER_STATUS = PRICE_ACTION_POST_ROUTER_DIR / "price_action_52w_post_variant_router_candidate_status.csv"

INPUT_AUDIT_OUT = ARENA / "strategy_arena_baseline_ranker_input_audit.csv"
SCORING_CONTRACT_OUT = ARENA / "strategy_arena_baseline_scoring_contract.csv"
RANKINGS_OUT = ARENA / "strategy_arena_baseline_rankings.csv"
CAVEAT_LEDGER_OUT = ARENA / "strategy_arena_baseline_rankings_caveat_ledger.csv"
READINESS_OUT = ARENA / "strategy_arena_baseline_ranker_readiness.csv"
REPORT_OUT = ARENA / "strategy_arena_baseline_ranker_report.md"
DOC_OUT = DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md"

HARD_WARNING = (
    "This does not authorize live trading, broker execution, tiny paper, "
    "or production routing."
)


def read_df(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def read_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def first_row(path: Path) -> Dict[str, str]:
    rows = read_rows(path)
    return rows[0] if rows else {}


def write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: Iterable[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = rows[0].keys() if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def to_float(value: Any) -> float:
    try:
        out = float(value)
        return out if np.isfinite(out) else np.nan
    except Exception:
        return np.nan


def bool_text(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def metric_available(value: Any) -> bool:
    return np.isfinite(to_float(value))


def v08_cost_metrics(strategy_id: str, scenario: str) -> Dict[str, Any]:
    perf = read_df(V08_COST_PERFORMANCE)
    if perf.empty:
        return {}
    rows = perf[
        (perf["source_variant"].astype(str) == strategy_id)
        & (perf["scenario"].astype(str) == scenario)
    ]
    if rows.empty:
        return {}
    return rows.iloc[0].to_dict()


def price_action_row() -> Dict[str, Any]:
    post_summary = read_df(PRICE_ACTION_POST_SIZING_SUMMARY)
    post_status = read_df(PRICE_ACTION_POST_SIZING_STATUS)
    sizing_champions = read_df(PRICE_ACTION_SIZING_CHAMPIONS)
    if not post_summary.empty and not post_status.empty:
        summary_row = post_summary.iloc[0].to_dict()
        status_row = post_status.iloc[0].to_dict()
        selected_sizing = str(status_row.get("selected_sizing_variant", ""))
        champion = (
            sizing_champions[sizing_champions["variant_id"].astype(str) == selected_sizing]
            if not sizing_champions.empty and "variant_id" in sizing_champions.columns
            else pd.DataFrame()
        )
        champion_row = champion.iloc[0].to_dict() if not champion.empty else {}
        rank_ready = bool_text(status_row.get("arena_rank_eligible", False))
        shadow_champion = bool_text(status_row.get("shadow_champion_candidate", False))
        promotion_blocked = not bool_text(status_row.get("promotion_eligible", True))
        identity_ok = (
            str(status_row.get("strategy_id", "")) == "PRICE_ACTION_BREAKOUT_52W"
            and str(status_row.get("selected_variant", "")) == "VOL_TOP25_SKIP"
            and str(status_row.get("selected_fill_scenario", "")) == "NEXT_CLOSE_DELAYED"
            and selected_sizing == "D_NIFTY_HALF_BELOW200"
        )
        if rank_ready and shadow_champion and promotion_blocked and identity_ok and not champion.empty:
            caveats = [
                "OOS_WATCH",
                "WALK_FORWARD_PASS",
                "STRESS_PASS",
                "CONCENTRATION_WATCH",
                "DRAWDOWN_WATCH",
                "WORSE_OF_OPEN_CLOSE_DRAWDOWN_WATCH",
                "PIT_CORPORATE_ACTION_EVIDENCE_PENDING",
                "LIVE_EXECUTION_PROOF_MISSING",
                "POSITION_SIZING_GOVERNANCE_IMPROVED",
                "NOT_PROMOTION_READY",
                "NO_TINY_PAPER",
                "NO_LIVE_ROUTING",
            ]
            return {
                "strategy_id": "PRICE_ACTION_BREAKOUT_52W",
                "source_variant": status_row.get("selected_variant", "VOL_TOP25_SKIP"),
                "primary_variant": status_row.get("selected_variant", "VOL_TOP25_SKIP"),
                "primary_fill_scenario": status_row.get("selected_fill_scenario", "NEXT_CLOSE_DELAYED"),
                "primary_sizing_variant": selected_sizing,
                "gross_return_pct": to_float(champion_row.get("gross_return_pct")),
                "net_return_fees_only_pct": to_float(champion_row.get("net_return_fees_only_pct")),
                "net_return_fees_slippage_pct": to_float(status_row.get("net_return_fees_slippage_pct")),
                "CAGR": to_float(champion_row.get("CAGR")),
                "max_drawdown": to_float(status_row.get("max_drawdown_pct")),
                "cost_drag_pct": to_float(champion_row.get("cost_drag_pct")),
                "trade_count": int(to_float(champion_row.get("trade_count")))
                if np.isfinite(to_float(champion_row.get("trade_count")))
                else "",
                "cost_proof_status": "SYMBOL_LEVEL_PROOF_AVAILABLE",
                "governance_status": "RESEARCH_ONLY_SHADOW_CHAMPION_WATCH",
                "final_label": status_row.get("final_label", summary_row.get("final_label", "")),
                "leakage_check_status": "PASS",
                "arena_rank_eligible": True,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "watch_caveats": "|".join(caveats),
                "caveat": "; ".join(caveats),
                "delayed_close_loaded": True,
                "post_sizing_loaded": True,
            }

    delayed_ready = read_df(PRICE_ACTION_DELAYED_READINESS)
    delayed_perf = read_df(PRICE_ACTION_DELAYED_PERFORMANCE)
    if not delayed_ready.empty and not delayed_perf.empty:
        ready_row = delayed_ready.iloc[0].to_dict()
        perf_row = delayed_perf.iloc[0].to_dict()
        leakage_ok = str(ready_row.get("leakage_status", perf_row.get("leakage_status", ""))).upper() == "PASS"
        rank_ready = bool_text(ready_row.get("arena_rank_eligible", False))
        promotion_blocked = not bool_text(ready_row.get("promotion_eligible", True))
        fill_scenario = str(perf_row.get("fill_scenario", "")).upper()
        if leakage_ok and rank_ready and promotion_blocked and fill_scenario == "NEXT_CLOSE_DELAYED":
            caveats = [
                "OOS_WATCH",
                "WALK_FORWARD_WATCH",
                "CONCENTRATION_WATCH",
                "STRESS_WATCH",
                "WORSE_OF_OPEN_CLOSE_DRAWDOWN_WATCH",
                "NOT_PROMOTION_READY",
                "NO_TINY_PAPER",
                "NO_LIVE_ROUTING",
            ]
            return {
                "strategy_id": "PRICE_ACTION_BREAKOUT_52W",
                "source_variant": perf_row.get("variant_id", "VOL_TOP25_SKIP"),
                "primary_variant": perf_row.get("variant_id", "VOL_TOP25_SKIP"),
                "primary_fill_scenario": "NEXT_CLOSE_DELAYED",
                "primary_sizing_variant": "",
                "gross_return_pct": to_float(perf_row.get("gross_return_pct")),
                "net_return_fees_only_pct": to_float(perf_row.get("net_return_fees_only_pct")),
                "net_return_fees_slippage_pct": to_float(perf_row.get("net_return_fees_slippage_pct")),
                "CAGR": to_float(perf_row.get("CAGR")),
                "max_drawdown": to_float(perf_row.get("max_drawdown_pct")),
                "cost_drag_pct": to_float(perf_row.get("cost_drag_pct")),
                "trade_count": int(to_float(perf_row.get("trade_count"))) if np.isfinite(to_float(perf_row.get("trade_count"))) else "",
                "cost_proof_status": "SYMBOL_LEVEL_PROOF_AVAILABLE",
                "governance_status": "RESEARCH_ONLY_SHADOW_CHAMPION_WATCH",
                "final_label": ready_row.get("final_delayed_close_label", "PRICE_ACTION_52W_DELAYED_CLOSE_WATCH_CANDIDATE"),
                "leakage_check_status": "PASS",
                "arena_rank_eligible": True,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "watch_caveats": "|".join(caveats),
                "caveat": "; ".join(caveats),
                "delayed_close_loaded": True,
                "post_sizing_loaded": False,
            }

    arena = read_df(PRICE_ACTION_ARENA_ROW)
    perf = read_df(PRICE_ACTION_PERFORMANCE)
    ready = read_df(PRICE_ACTION_READINESS)
    if arena.empty:
        return {}
    row = arena.iloc[0].to_dict()
    perf_row = perf.iloc[0].to_dict() if not perf.empty else {}
    ready_row = ready.iloc[0].to_dict() if not ready.empty else {}
    leakage_ok = str(ready_row.get("leakage_check_status", perf_row.get("leakage_check_status", ""))).upper() == "PASS"
    rank_ready = bool_text(ready_row.get("arena_rank_eligible", row.get("arena_rank_eligible", False)))
    row.update(
        {
            "strategy_id": "PRICE_ACTION_BREAKOUT_52W",
            "source_variant": perf_row.get("source_variant", "BREAKOUT_52W_FIXED_CONFIG_514"),
            "gross_return_pct": to_float(row.get("gross_return_pct")),
            "cost_proof_status": perf_row.get("cost_proof_level", "SYMBOL_LEVEL_PROOF_AVAILABLE"),
            "governance_status": "RESEARCH_ONLY_ARENA_RANK_ELIGIBLE" if leakage_ok and rank_ready else "RESEARCH_ONLY_NEEDS_REVIEW",
            "leakage_check_status": "PASS" if leakage_ok else str(ready_row.get("leakage_check_status", "UNKNOWN")),
            "arena_rank_eligible": bool(leakage_ok and rank_ready),
            "primary_variant": perf_row.get("source_variant", "BREAKOUT_52W_FIXED_CONFIG_514"),
            "primary_fill_scenario": "CLOSE_BASELINE",
            "primary_sizing_variant": "",
            "final_label": "PRICE_ACTION_52W_LEGACY_ARENA_ROW",
            "delayed_close_loaded": False,
            "post_sizing_loaded": False,
            "caveat": (
                "Price Action 52W rebuilt from snapshot fixed rules; prior ledger lacked entry/exit prices; "
                "SANITY_WATCH_HIGH_RETURN_REQUIRES_OOS_AND_WALK_FORWARD; promotion disabled."
            ),
        }
    )
    return row


def apply_net_metrics(row: Dict[str, Any]) -> Dict[str, Any]:
    strategy_id = str(row.get("strategy_id", ""))
    out = dict(row)
    out["net_return_fees_only_pct"] = np.nan
    out["net_return_fees_slippage_pct"] = np.nan
    out["net_cagr_fees_only_pct"] = np.nan
    out["net_cagr_fees_slippage_pct"] = np.nan
    out["net_max_drawdown_fees_slippage_pct"] = np.nan
    out["cost_drag_pct"] = np.nan

    fees_only = v08_cost_metrics(strategy_id, "VERIFIED_FEES_ONLY")
    fees_slip = v08_cost_metrics(strategy_id, "VERIFIED_FEES_PLUS_10BPS_SLIPPAGE")
    if fees_only:
        out["net_return_fees_only_pct"] = to_float(fees_only.get("child_order_net_return_pct"))
        out["net_cagr_fees_only_pct"] = to_float(fees_only.get("child_order_net_cagr_pct"))
    if fees_slip:
        out["net_return_fees_slippage_pct"] = to_float(fees_slip.get("child_order_net_return_pct"))
        out["net_cagr_fees_slippage_pct"] = to_float(fees_slip.get("child_order_net_cagr_pct"))
        out["net_max_drawdown_fees_slippage_pct"] = to_float(fees_slip.get("child_order_net_max_drawdown_pct"))

    gross = to_float(out.get("gross_return_pct"))
    net_slip = to_float(out.get("net_return_fees_slippage_pct"))
    if np.isfinite(gross) and np.isfinite(net_slip):
        out["cost_drag_pct"] = round(gross - net_slip, 4)
    return out


def tier_for_candidate(strategy_id: str, baseline: Dict[str, Any], registry: Dict[str, Dict[str, Any]]) -> str:
    status = str(registry.get(strategy_id, {}).get("candidate_status", ""))
    governance = str(baseline.get("governance_status", registry.get(strategy_id, {}).get("current_governance_label", "")))
    if strategy_id == "PRICE_ACTION_BREAKOUT_52W":
        if bool_text(baseline.get("arena_rank_eligible", False)) and str(baseline.get("leakage_check_status", "")).upper() == "PASS":
            return "TIER_1_RESEARCH_BASELINE_COMPARABLE"
        return "TIER_4_NEEDS_ADAPTER"
    if strategy_id in {"V0_8_SIMPLE_CORE", "V0_8_CORE_PLUS_LOWVOL_5"}:
        return "TIER_1_RESEARCH_BASELINE_COMPARABLE"
    if strategy_id in {"NIFTY_BUY_HOLD", "GOLD_BUY_HOLD", "OLD_POOL_A_CERTIFIED_REFERENCE", "OLD_POOL_A_CERTIFIED_FULL_SPAN_ARCHIVE"}:
        return "TIER_2_REFERENCE_ONLY"
    if "WATCH" in governance or "BLOCK" in governance or status == "BLOCKED_GOVERNANCE":
        return "TIER_3_BLOCKED_GOVERNANCE"
    if status == "NEEDS_LEDGER_ADAPTER":
        return "TIER_4_NEEDS_ADAPTER"
    if status == "BLOCKED_MISSING_REPORTS":
        return "TIER_5_MISSING_REPORTS"
    return "TIER_4_NEEDS_ADAPTER"


def research_rank_eligible(tier: str, strategy_id: str) -> bool:
    return tier == "TIER_1_RESEARCH_BASELINE_COMPARABLE" and strategy_id in {
        "V0_8_SIMPLE_CORE",
        "V0_8_CORE_PLUS_LOWVOL_5",
        "PRICE_ACTION_BREAKOUT_52W",
    }


def reason_not_eligible(tier: str, strategy_id: str, caveat: str) -> str:
    if research_rank_eligible(tier, strategy_id):
        return "Research-comparable baseline only; not promotion eligible."
    reasons = {
        "TIER_2_REFERENCE_ONLY": "Reference or benchmark only; not an arena winner.",
        "TIER_3_BLOCKED_GOVERNANCE": "Governance-blocked or WATCH status.",
        "TIER_4_NEEDS_ADAPTER": "Needs universal child-order ledger adapter.",
        "TIER_5_MISSING_REPORTS": "Missing reports or confirmed source evidence.",
    }
    return reasons.get(tier, caveat or "Not eligible.")


def return_drawdown_score(return_pct: Any, max_dd_pct: Any) -> float:
    ret = to_float(return_pct)
    dd = abs(to_float(max_dd_pct))
    if not np.isfinite(ret) or not np.isfinite(dd) or dd == 0:
        return np.nan
    return round(ret / dd, 4)


def sanity_watch_flag(net_return: Any, max_dd_pct: Any, score: Any) -> str:
    net = to_float(net_return)
    dd = to_float(max_dd_pct)
    rd_score = to_float(score)
    if (np.isfinite(net) and net > 500.0) or (np.isfinite(dd) and dd < -35.0) or (np.isfinite(rd_score) and rd_score > 20.0):
        return "SANITY_WATCH_HIGH_RETURN_REQUIRES_OOS_AND_WALK_FORWARD"
    return ""


def input_audit_rows() -> List[Dict[str, Any]]:
    registry = read_df(CANDIDATE_REGISTRY)
    baselines = read_df(BASELINE_CANDIDATES)
    costs = read_df(COST_MAPPING)
    pa_row = price_action_row()
    rows: List[Dict[str, Any]] = []
    ids = sorted(set(registry.get("strategy_id", pd.Series(dtype=str)).astype(str)).union(
        set(baselines.get("strategy_id", pd.Series(dtype=str)).astype(str))
    ))
    if pa_row:
        ids = sorted(set(ids).union({"PRICE_ACTION_BREAKOUT_52W"}))
    for strategy_id in ids:
        reg = registry[registry["strategy_id"].astype(str) == strategy_id] if not registry.empty else pd.DataFrame()
        base = baselines[baselines["strategy_id"].astype(str) == strategy_id] if not baselines.empty else pd.DataFrame()
        cost = costs[costs["strategy_id"].astype(str) == strategy_id] if not costs.empty else pd.DataFrame()
        base_row = base.iloc[0].to_dict() if not base.empty else {}
        if strategy_id == "PRICE_ACTION_BREAKOUT_52W" and pa_row:
            base_row = pa_row
        reg_row = reg.iloc[0].to_dict() if not reg.empty else {}
        cost_row = cost.iloc[0].to_dict() if not cost.empty else {}
        rows.append(
            {
                "strategy_id": strategy_id,
                "source_available": not reg.empty or not base.empty or (strategy_id == "PRICE_ACTION_BREAKOUT_52W" and bool(pa_row)),
                "gross_metrics_available": metric_available(base_row.get("gross_return_pct")),
                "net_cost_metrics_available": bool(v08_cost_metrics(strategy_id, "VERIFIED_FEES_PLUS_10BPS_SLIPPAGE")) or metric_available(base_row.get("net_return_fees_slippage_pct")),
                "max_drawdown_available": metric_available(base_row.get("max_drawdown")),
                "governance_label_available": bool(base_row.get("governance_status") or reg_row.get("current_governance_label")),
                "child_order_cost_proof_status": (
                    base_row.get("cost_proof_status", "SYMBOL_LEVEL_PROOF_AVAILABLE")
                    if strategy_id == "PRICE_ACTION_BREAKOUT_52W"
                    else cost_row.get("cost_proof_status", base_row.get("cost_proof_status", "UNKNOWN"))
                ),
                "ranking_eligibility": bool_text(reg_row.get("arena_rank_eligible", False)) or bool_text(base_row.get("arena_rank_eligible", False)),
                "primary_variant": base_row.get("primary_variant", base_row.get("source_variant", "")),
                "primary_fill_scenario": base_row.get("primary_fill_scenario", ""),
                "primary_sizing_variant": base_row.get("primary_sizing_variant", ""),
                "final_label": base_row.get("final_label", ""),
                "delayed_close_source_loaded": bool_text(base_row.get("delayed_close_loaded", False)),
                "post_sizing_source_loaded": bool_text(base_row.get("post_sizing_loaded", False)),
                "caveat": base_row.get("caveat", reg_row.get("reason_if_not_eligible", "")),
            }
        )
    for item in post_variant_router_rows():
        rows.append(
            {
                "strategy_id": item["strategy_id"],
                "source_available": True,
                "gross_metrics_available": False,
                "net_cost_metrics_available": metric_available(item.get("net_return_fees_slippage_pct")),
                "max_drawdown_available": metric_available(item.get("max_drawdown_pct")),
                "governance_label_available": True,
                "child_order_cost_proof_status": item.get("cost_proof_level", "SYMBOL_LEVEL_PROOF_AVAILABLE"),
                "ranking_eligibility": False,
                "primary_variant": item.get("primary_variant", ""),
                "primary_fill_scenario": item.get("primary_fill_scenario", ""),
                "primary_sizing_variant": item.get("primary_sizing_variant", ""),
                "final_label": item.get("final_label", ""),
                "delayed_close_source_loaded": True,
                "post_sizing_source_loaded": True,
                "caveat": item.get("caveat", ""),
            }
        )
    return rows


def post_variant_router_rows() -> List[Dict[str, Any]]:
    summary = read_df(PRICE_ACTION_POST_ROUTER_SUMMARY)
    status = read_df(PRICE_ACTION_POST_ROUTER_STATUS)
    if summary.empty or status.empty:
        return []
    summary_row = summary.iloc[0].to_dict()
    if (
        not bool_text(summary_row.get("primary_retained", False))
        or bool_text(summary_row.get("arena_primary_changed", True))
        or str(summary_row.get("final_recertification_label", ""))
        != "PRICE_ACTION_52W_POST_VARIANT_ROUTER_PRIMARY_RETAINED_WATCH"
    ):
        return []

    specs = {
        "PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF": {
            "decision": "WATCH_ALTERNATE",
            "tier": "TIER_3_BLOCKED_GOVERNANCE",
            "governance_status": "PRICE_ACTION_52W_ROUTER_C_WATCH_ALTERNATE",
            "reason": "WATCH alternate only; full-sample-selected annual stability is not true held-out OOS certification.",
        },
        "PRICE_ACTION_BREAKOUT_52W_ROUTER_B_RISK_OFF_SWITCH": {
            "decision": "BLOCKED_CONCENTRATION",
            "tier": "TIER_3_BLOCKED_GOVERNANCE",
            "governance_status": "PRICE_ACTION_52W_ROUTER_B_BLOCKED_CONCENTRATION",
            "reason": "Blocked because positive-P&L concentration is 74.1285%.",
        },
        "PRICE_ACTION_BREAKOUT_52W_ORACLE_DIAGNOSTIC": {
            "decision": "BLOCKED_NON_DEPLOYABLE",
            "tier": "TIER_2_REFERENCE_ONLY",
            "governance_status": "ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE",
            "reason": "Hindsight year/regime upper-bound diagnostic; not deployable.",
        },
    }
    rows: List[Dict[str, Any]] = []
    for strategy_id, spec in specs.items():
        match = status[
            (status["candidate_id"].astype(str) == strategy_id)
            & (status["decision"].astype(str) == spec["decision"])
        ]
        if match.empty:
            return []
        item = match.iloc[0].to_dict()
        rows.append(
            {
                "arena_rank": "",
                "strategy_id": strategy_id,
                "tier": spec["tier"],
                "primary_variant": item.get("source_candidate_id", ""),
                "primary_fill_scenario": "NEXT_CLOSE_DELAYED_COMMON_CAPITAL"
                if "ROUTER_" in strategy_id
                else "HINDSIGHT_DIAGNOSTIC",
                "primary_sizing_variant": "VARIANT_FAMILY_ROUTER"
                if "ROUTER_" in strategy_id
                else "",
                "final_label": item.get("final_label", spec["governance_status"]),
                "gross_return_pct": np.nan,
                "net_return_fees_only_pct": np.nan,
                "net_return_fees_slippage_pct": to_float(item.get("net_return_fees_slippage_pct")),
                "cagr_pct": np.nan,
                "max_drawdown_pct": to_float(item.get("max_drawdown_pct")),
                "return_drawdown_score": return_drawdown_score(
                    item.get("net_return_fees_slippage_pct"), item.get("max_drawdown_pct")
                ),
                "caveat_aware_research_score": np.nan,
                "cost_drag_pct": np.nan,
                "cost_proof_level": "SYMBOL_LEVEL_PROOF_AVAILABLE",
                "governance_status": spec["governance_status"],
                "ranking_eligible": False,
                "promotion_eligible": False,
                "sanity_watch_flag": "",
                "reason_if_not_eligible": spec["reason"],
                "caveat": (
                    spec["reason"]
                    + " Promotion, tiny paper, production, and live routing remain disabled."
                ),
            }
        )
    return rows


def scoring_contract_rows() -> List[Dict[str, Any]]:
    fields = [
        ("net_return_fees_slippage_pct", "Primary return metric after verified fees plus 10 bps slippage where available.", "Higher is better."),
        ("CAGR", "Annualized gross CAGR if net CAGR unavailable.", "Higher is better."),
        ("max_drawdown_pct", "Maximum drawdown percentage.", "Less negative is better."),
        ("return_drawdown_score", "Net or gross return divided by absolute max drawdown.", "Higher is better."),
        ("caveat_aware_research_score", "Return/drawdown score with a transparent WATCH penalty.", "Higher is better; research ranking only."),
        ("cost_drag_pct", "Gross return minus net fees+slippage return.", "Lower is better."),
        ("data_quality_status", "Snapshot/freshness/data quality label.", "Must be explicit."),
        ("governance_status", "Current governance label.", "Must not imply promotion."),
        ("cost_proof_level", "Symbol/component/no-ledger cost proof classification.", "Symbol-level preferred."),
        ("ranking_eligible", "Whether included in research baseline ranking.", "Research-only."),
        ("promotion_eligible", "Whether promotion is allowed.", "Always False for now."),
    ]
    return [
        {
            "field_name": name,
            "description": desc,
            "scoring_direction_or_rule": rule,
            "promotion_eligible_default": False,
        }
        for name, desc, rule in fields
    ]


def build_rankings() -> List[Dict[str, Any]]:
    baselines = read_df(BASELINE_CANDIDATES)
    registry_df = read_df(CANDIDATE_REGISTRY)
    cost_df = read_df(COST_MAPPING)
    registry = {row["strategy_id"]: row for row in registry_df.to_dict("records")} if not registry_df.empty else {}
    costs = {row["strategy_id"]: row for row in cost_df.to_dict("records")} if not cost_df.empty else {}
    rows: List[Dict[str, Any]] = []
    baseline_ids: set[str] = set()

    def ranking_row(item: Dict[str, Any], sid: str) -> Dict[str, Any]:
        tier = tier_for_candidate(sid, item, registry)
        rank_eligible = research_rank_eligible(tier, sid)
        gross = to_float(item.get("gross_return_pct"))
        net_slip = to_float(item.get("net_return_fees_slippage_pct"))
        ranking_return = net_slip if np.isfinite(net_slip) else gross
        net_dd = to_float(item.get("net_max_drawdown_fees_slippage_pct"))
        max_dd = net_dd if np.isfinite(net_dd) else to_float(item.get("max_drawdown"))
        score = return_drawdown_score(ranking_return, max_dd)
        watch_penalty = 0.9 if sid == "PRICE_ACTION_BREAKOUT_52W" else 1.0
        caveat_score = round(score * watch_penalty, 4) if np.isfinite(to_float(score)) else np.nan
        cost_proof = (
            item.get("cost_proof_status", "SYMBOL_LEVEL_PROOF_AVAILABLE")
            if sid == "PRICE_ACTION_BREAKOUT_52W"
            else costs.get(sid, {}).get("cost_proof_status", item.get("cost_proof_status", "UNKNOWN"))
        )
        flag = sanity_watch_flag(ranking_return, max_dd, score)
        caveat = str(item.get("caveat", ""))
        if flag and flag not in caveat:
            caveat = (caveat + "; " if caveat else "") + flag
        return {
            "arena_rank": "",
            "strategy_id": sid,
            "tier": tier,
            "primary_variant": item.get("primary_variant", item.get("source_variant", "")),
            "primary_fill_scenario": item.get("primary_fill_scenario", ""),
            "primary_sizing_variant": item.get("primary_sizing_variant", ""),
            "final_label": item.get("final_label", ""),
            "gross_return_pct": round(gross, 4) if np.isfinite(gross) else np.nan,
            "net_return_fees_only_pct": round(to_float(item.get("net_return_fees_only_pct")), 4)
            if np.isfinite(to_float(item.get("net_return_fees_only_pct")))
            else np.nan,
            "net_return_fees_slippage_pct": round(net_slip, 4) if np.isfinite(net_slip) else np.nan,
            "cagr_pct": round(to_float(item.get("net_cagr_fees_slippage_pct")), 4)
            if np.isfinite(to_float(item.get("net_cagr_fees_slippage_pct")))
            else (round(to_float(item.get("CAGR")), 4) if np.isfinite(to_float(item.get("CAGR"))) else np.nan),
            "max_drawdown_pct": round(max_dd, 4) if np.isfinite(max_dd) else np.nan,
            "return_drawdown_score": score,
            "caveat_aware_research_score": caveat_score,
            "cost_drag_pct": round(to_float(item.get("cost_drag_pct")), 4)
            if np.isfinite(to_float(item.get("cost_drag_pct")))
            else np.nan,
            "cost_proof_level": normalize_cost_proof(cost_proof),
            "governance_status": item.get("governance_status", registry.get(sid, {}).get("current_governance_label", "")),
            "ranking_eligible": rank_eligible,
            "promotion_eligible": False,
            "sanity_watch_flag": flag,
            "reason_if_not_eligible": reason_not_eligible(tier, sid, caveat),
            "caveat": caveat,
        }

    for base in baselines.to_dict("records") if not baselines.empty else []:
        sid = str(base.get("strategy_id", ""))
        baseline_ids.add(sid)
        rows.append(ranking_row(apply_net_metrics(base), sid))

    pa = price_action_row()
    if pa:
        sid = "PRICE_ACTION_BREAKOUT_52W"
        baseline_ids.add(sid)
        rows.append(ranking_row(pa, sid))

    rows.extend(post_variant_router_rows())

    for sid, reg in registry.items():
        if sid in baseline_ids:
            continue
        tier = tier_for_candidate(sid, {}, registry)
        cost_proof = costs.get(sid, {}).get(
            "cost_proof_status",
            "NEEDS_LEDGER_ADAPTER" if str(reg.get("candidate_status", "")) == "NEEDS_LEDGER_ADAPTER" else "NO_COST_LEDGER",
        )
        caveat = str(reg.get("reason_if_not_eligible", ""))
        rows.append(
            {
                "arena_rank": "",
                "strategy_id": sid,
                "tier": tier,
                "primary_variant": "",
                "primary_fill_scenario": "",
                "primary_sizing_variant": "",
                "final_label": "",
                "gross_return_pct": np.nan,
                "net_return_fees_only_pct": np.nan,
                "net_return_fees_slippage_pct": np.nan,
                "cagr_pct": np.nan,
                "max_drawdown_pct": np.nan,
                "return_drawdown_score": np.nan,
                "caveat_aware_research_score": np.nan,
                "cost_drag_pct": np.nan,
                "cost_proof_level": normalize_cost_proof(cost_proof),
                "governance_status": reg.get("current_governance_label", ""),
                "ranking_eligible": False,
                "promotion_eligible": False,
                "sanity_watch_flag": "",
                "reason_if_not_eligible": reason_not_eligible(tier, sid, caveat),
                "caveat": caveat,
            }
        )

    eligible = [row for row in rows if row["ranking_eligible"]]
    eligible.sort(
        key=lambda row: (to_float(row["caveat_aware_research_score"]), to_float(row["net_return_fees_slippage_pct"])),
        reverse=True,
    )
    rank_by_id = {row["strategy_id"]: idx + 1 for idx, row in enumerate(eligible)}
    tier_order = {
        "TIER_1_RESEARCH_BASELINE_COMPARABLE": 1,
        "TIER_2_REFERENCE_ONLY": 2,
        "TIER_3_BLOCKED_GOVERNANCE": 3,
        "TIER_4_NEEDS_ADAPTER": 4,
        "TIER_5_MISSING_REPORTS": 5,
    }
    for row in rows:
        row["arena_rank"] = rank_by_id.get(row["strategy_id"], "")
    rows.sort(
        key=lambda row: (
            tier_order.get(str(row["tier"]), 99),
            999 if row["arena_rank"] == "" else int(row["arena_rank"]),
            -to_float(row["gross_return_pct"]) if np.isfinite(to_float(row["gross_return_pct"])) else 999999,
        )
    )
    return rows


def normalize_cost_proof(status: Any) -> str:
    text = str(status)
    if text == "SYMBOL_LEVEL_PROOF_AVAILABLE_LIMITED_HISTORY":
        return "SYMBOL_LEVEL_PROOF_AVAILABLE_FOR_SOME_COMPONENTS"
    if text in {"SYMBOL_LEVEL_PROOF_AVAILABLE", "COMPONENT_LEVEL_DERIVED", "NO_COST_LEDGER", "NEEDS_LEDGER_ADAPTER"}:
        return text
    if text == "NEEDS_ADAPTER":
        return "NEEDS_LEDGER_ADAPTER"
    return text or "NO_COST_LEDGER"


def caveat_rows() -> List[Dict[str, Any]]:
    return [
        *[
            {
                "caveat_id": caveat_id,
                "affected_candidates": "PRICE_ACTION_BREAKOUT_52W",
                "severity": severity,
                "description": description,
                "ranking_effect": "Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled.",
            }
            for caveat_id, severity, description in [
                ("OOS_WATCH", "WATCH", "Recent OOS windows remain weak despite strong full-sample performance."),
                ("WALK_FORWARD_PASS", "PASS_EVIDENCE", "Post-sizing fixed-rule walk-forward status improved to PASS."),
                ("STRESS_PASS", "PASS_EVIDENCE", "Post-sizing stress status improved to PASS."),
                ("CONCENTRATION_WATCH", "WATCH", "Top-five positive-P&L concentration remains approximately 57.01%."),
                ("DRAWDOWN_WATCH", "WATCH", "Post-sizing max drawdown remains approximately -30.40%."),
                ("WORSE_OF_OPEN_CLOSE_DRAWDOWN_WATCH", "WATCH", "Inherited worse-of-open/close drawdown reaches approximately -38.62%; not rerun under sizing."),
                ("PIT_CORPORATE_ACTION_EVIDENCE_PENDING", "WATCH", "PIT and corporate-action evidence remains below promotion grade."),
                ("LIVE_EXECUTION_PROOF_MISSING", "BLOCKING_GOVERNANCE", "Research child-order proof is not live execution proof."),
                ("POSITION_SIZING_GOVERNANCE_IMPROVED", "PASS_EVIDENCE", "NIFTY SMA200 half-size preserves about 97.10% of return and improves WF/stress posture."),
                ("NOT_PROMOTION_READY", "BLOCKING_GOVERNANCE", "Validated as a research shadow candidate only."),
                ("NO_TINY_PAPER", "BLOCKING_GOVERNANCE", "Tiny-paper permission is explicitly false."),
                ("NO_LIVE_ROUTING", "BLOCKING_GOVERNANCE", "Live-router permission is explicitly false."),
            ]
        ],
        {
            "caveat_id": "PRICE_ACTION_ROUTER_C_TRUE_OOS_PENDING",
            "affected_candidates": "PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF",
            "severity": "WATCH",
            "description": "Router C is common-capital-safe but role selection used full-sample evidence; annual windows are stability proxies.",
            "ranking_effect": "Registered as an unranked Tier 3 WATCH alternate; true OOS recertification required.",
        },
        {
            "caveat_id": "PRICE_ACTION_ROUTER_B_CONCENTRATION_BLOCK",
            "affected_candidates": "PRICE_ACTION_BREAKOUT_52W_ROUTER_B_RISK_OFF_SWITCH",
            "severity": "BLOCKING",
            "description": "Router B positive-P&L concentration is 74.1285%.",
            "ranking_effect": "Unranked Tier 3 concentration-blocked candidate.",
        },
        {
            "caveat_id": "PRICE_ACTION_ORACLE_NON_DEPLOYABLE",
            "affected_candidates": "PRICE_ACTION_BREAKOUT_52W_ORACLE_DIAGNOSTIC",
            "severity": "REFERENCE_ONLY",
            "description": "Oracle selects the best year/regime variant after outcomes are known.",
            "ranking_effect": "Tier 2 diagnostic/reference only; never rank or deploy.",
        },
        {
            "caveat_id": "PRICE_ACTION_52W_SNAPSHOT_REBUILT_FIXED_RULES",
            "affected_candidates": "PRICE_ACTION_BREAKOUT_52W",
            "severity": "RESEARCH_RANKING_CAVEAT",
            "description": "Price Action 52W was rebuilt from validated snapshot OHLCV because the prior ledger lacked entry/exit prices.",
            "ranking_effect": "Allowed as research-comparable after leakage PASS and child-order cost application; promotion disabled.",
        },
        {
            "caveat_id": "SANITY_WATCH_HIGH_RETURN_REQUIRES_OOS_AND_WALK_FORWARD",
            "affected_candidates": "PRICE_ACTION_BREAKOUT_52W",
            "severity": "SANITY_WATCH",
            "description": "Large 2020+ net return and deep drawdown require independent OOS/walk-forward validation before any promotion discussion.",
            "ranking_effect": "Can rank as research candidate but cannot be promoted or treated as production-ready.",
        },
        {
            "caveat_id": "V0_8_COMPONENT_LEVEL_DERIVED_ORDERS",
            "affected_candidates": "V0_8_SIMPLE_CORE;V0_8_CORE_PLUS_LOWVOL_5",
            "severity": "RANKING_CAVEAT",
            "description": "V0.8 rows are component-level derived proxy orders, not true symbol execution.",
            "ranking_effect": "Allowed only as research-comparable baseline tier; promotion disabled.",
        },
        {
            "caveat_id": "OLD_POOL_A_CERTIFIED_ARCHIVE_REFERENCE",
            "affected_candidates": "OLD_POOL_A_CERTIFIED_REFERENCE;OLD_POOL_A_CERTIFIED_FULL_SPAN_ARCHIVE",
            "severity": "REFERENCE_ONLY",
            "description": "Old Pool A is a certified archive reference, not execution authority.",
            "ranking_effect": "Reference tier only; not a winner or promotion candidate.",
        },
        {
            "caveat_id": "POOL_B_LIMITED_HISTORY_GOVERNANCE_BLOCKER",
            "affected_candidates": "POOL_B_RESEARCH_OR_HISTORY",
            "severity": "GOVERNANCE_BLOCKED",
            "description": "Pool B has limited symbol-level history proof but remains WATCH/governance blocked.",
            "ranking_effect": "Tier 3 blocked governance; not ranked over clean baselines.",
        },
        {
            "caveat_id": "LOW_VOL_PIT_BLOCKER",
            "affected_candidates": "LOW_VOL_RESEARCH;V0_8_CORE_PLUS_LOWVOL_5",
            "severity": "BLOCKING",
            "description": "Low-Vol PIT sector membership blocker remains.",
            "ranking_effect": "Low-Vol standalone is blocked; V0.8 Low-Vol composite remains caveated.",
        },
        {
            "caveat_id": "PRICE_ACTION_SUPERTREND_NEED_ADAPTER",
            "affected_candidates": "SUPER_TREND_RESEARCH",
            "severity": "NEEDS_ADAPTER",
            "description": "Supertrend still needs a universal child-order ledger adapter before fair arena ranking.",
            "ranking_effect": "Tier 4 adapter-needed.",
        },
        {
            "caveat_id": "MEAN_REVERSION_MISSING_REPORTS",
            "affected_candidates": "MEAN_REVERSION_RESEARCH",
            "severity": "MISSING_REPORTS",
            "description": "No confirmed mean-reversion report/script evidence found in the current arena interface.",
            "ranking_effect": "Tier 5 missing reports.",
        },
    ]


def readiness_rows(rankings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    eligible = sum(1 for row in rankings if bool_text(row.get("ranking_eligible")))
    blocked = sum(1 for row in rankings if row.get("tier") == "TIER_3_BLOCKED_GOVERNANCE")
    adapter = sum(1 for row in rankings if row.get("tier") == "TIER_4_NEEDS_ADAPTER")
    missing = sum(1 for row in rankings if row.get("tier") == "TIER_5_MISSING_REPORTS")
    pa_rows = [row for row in rankings if row.get("strategy_id") == "PRICE_ACTION_BREAKOUT_52W"]
    top_rows = [row for row in rankings if bool_text(row.get("ranking_eligible")) and row.get("arena_rank") == 1]
    sanity_count = sum(1 for row in rankings if row.get("sanity_watch_flag"))
    watch_count = sum(1 for row in rankings if "WATCH" in str(row.get("governance_status", "")) or "WATCH" in str(row.get("caveat", "")))
    pa = pa_rows[0] if pa_rows else {}
    router_c_registered = any(row.get("strategy_id") == "PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF" for row in rankings)
    router_b_blocked = any(
        row.get("strategy_id") == "PRICE_ACTION_BREAKOUT_52W_ROUTER_B_RISK_OFF_SWITCH"
        and row.get("tier") == "TIER_3_BLOCKED_GOVERNANCE"
        for row in rankings
    )
    oracle_registered = any(
        row.get("strategy_id") == "PRICE_ACTION_BREAKOUT_52W_ORACLE_DIAGNOSTIC"
        and row.get("tier") == "TIER_2_REFERENCE_ONLY"
        for row in rankings
    )
    return [
        {
            "baseline_ranker_created": True,
            "research_ranking_enabled": eligible > 0,
            "promotion_ranking_enabled": False,
            "price_action_52w_loaded": bool(pa_rows),
            "price_action_52w_rank_eligible": bool(pa_rows and bool_text(pa_rows[0].get("ranking_eligible"))),
            "delayed_close_price_action_loaded": bool(pa_rows and pa.get("primary_fill_scenario") == "NEXT_CLOSE_DELAYED"),
            "delayed_close_price_action_rank_eligible": bool(
                pa_rows and pa.get("primary_fill_scenario") == "NEXT_CLOSE_DELAYED" and bool_text(pa.get("ranking_eligible"))
            ),
            "post_sizing_price_action_loaded": bool(
                pa_rows and pa.get("primary_sizing_variant") == "D_NIFTY_HALF_BELOW200"
            ),
            "post_sizing_price_action_rank_eligible": bool(
                pa_rows
                and pa.get("primary_sizing_variant") == "D_NIFTY_HALF_BELOW200"
                and bool_text(pa.get("ranking_eligible"))
            ),
            "price_action_router_c_watch_alternate_registered": router_c_registered,
            "price_action_router_b_concentration_blocked": router_b_blocked,
            "price_action_oracle_diagnostic_registered": oracle_registered,
            "top_ranked_research_candidate": top_rows[0].get("strategy_id", "") if top_rows else "",
            "top_ranked_final_label": top_rows[0].get("final_label", "") if top_rows else "",
            "sanity_watch_candidate_count": sanity_count,
            "eligible_research_candidate_count": eligible,
            "blocked_candidate_count": blocked,
            "watch_candidate_count": watch_count,
            "needs_adapter_count": adapter,
            "missing_report_count": missing,
            "v0_8_final_label": first_row(FINAL_LOCK).get("final_label", "V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT"),
            "execution_cost_blocker_status": first_row(EXEC_COST_RECERT).get("final_execution_cost_blocker_status", ""),
            "hmm_status": first_row(HMM_RECERT).get("recommended_hmm_label", ""),
            "exact_next_task": (
                "BUILD_PRICE_ACTION_52W_ROUTER_C_TRUE_OOS_RECERTIFICATION"
                if router_c_registered
                else "BUILD_PRICE_ACTION_52W_OOS_DEEP_DIVE"
            ),
            "hard_warning": HARD_WARNING,
            "generated_at": datetime.now().replace(microsecond=0).isoformat(),
        }
    ]


def markdown_table(rows: List[Dict[str, Any]], cols: List[str]) -> str:
    if not rows:
        return "_No rows._"
    lines = [
        "| " + " | ".join(cols) + " |",
        "| " + " | ".join(["---"] * len(cols)) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in cols) + " |")
    return "\n".join(lines)


def build_report(readiness: Dict[str, Any], rankings: List[Dict[str, Any]], caveats: List[Dict[str, Any]]) -> str:
    top = [row for row in rankings if bool_text(row.get("ranking_eligible"))]
    price_action = next((row for row in rankings if row.get("strategy_id") == "PRICE_ACTION_BREAKOUT_52W"), {})
    needs_adapters = [row for row in rankings if row.get("tier") in {"TIER_4_NEEDS_ADAPTER", "TIER_5_MISSING_REPORTS"}]
    blocked = [row for row in rankings if row.get("tier") == "TIER_3_BLOCKED_GOVERNANCE"]
    sanity = [row for row in rankings if row.get("sanity_watch_flag")]
    router_rows = [
        row for row in rankings
        if row.get("strategy_id") in {
            "PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF",
            "PRICE_ACTION_BREAKOUT_52W_ROUTER_B_RISK_OFF_SWITCH",
            "PRICE_ACTION_BREAKOUT_52W_ORACLE_DIAGNOSTIC",
        }
    ]
    return f"""# Strategy Arena Baseline Ranker

Research-only Strategy Arena ranking task. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Baseline ranker created: `{readiness['baseline_ranker_created']}`
- Research ranking enabled: `{readiness['research_ranking_enabled']}`
- Promotion ranking enabled: `False`
- Price Action 52W loaded: `{readiness['price_action_52w_loaded']}`
- Price Action 52W rank eligible: `{readiness['price_action_52w_rank_eligible']}`
- Delayed-close Price Action loaded: `{readiness['delayed_close_price_action_loaded']}`
- Delayed-close Price Action rank eligible: `{readiness['delayed_close_price_action_rank_eligible']}`
- Post-sizing Price Action loaded: `{readiness['post_sizing_price_action_loaded']}`
- Post-sizing Price Action rank eligible: `{readiness['post_sizing_price_action_rank_eligible']}`
- Router C WATCH alternate registered: `{readiness['price_action_router_c_watch_alternate_registered']}`
- Router B concentration blocked: `{readiness['price_action_router_b_concentration_blocked']}`
- Oracle diagnostic registered: `{readiness['price_action_oracle_diagnostic_registered']}`
- Top ranked research candidate: `{readiness['top_ranked_research_candidate']}`
- Top ranked final label: `{readiness['top_ranked_final_label']}`
- Sanity-watch candidate count: `{readiness['sanity_watch_candidate_count']}`
- Eligible research candidate count: `{readiness['eligible_research_candidate_count']}`
- Blocked candidate count: `{readiness['blocked_candidate_count']}`
- WATCH candidate count: `{readiness['watch_candidate_count']}`
- Needs adapter count: `{readiness['needs_adapter_count']}`
- Missing report count: `{readiness['missing_report_count']}`
- Exact next task: `{readiness['exact_next_task']}`

## Top Research-Comparable Baselines
{markdown_table(top, ['arena_rank', 'strategy_id', 'primary_variant', 'primary_fill_scenario', 'primary_sizing_variant', 'final_label', 'net_return_fees_slippage_pct', 'cagr_pct', 'max_drawdown_pct', 'return_drawdown_score', 'caveat_aware_research_score', 'governance_status', 'promotion_eligible', 'caveat'])}

## Why Post-Sizing Price Action Replaced Raw Delayed Close
`PRICE_ACTION_BREAKOUT_52W / VOL_TOP25_SKIP / NEXT_CLOSE_DELAYED / D_NIFTY_HALF_BELOW200` is loaded from the post-sizing recertification because `arena_rank_eligible=True`, `shadow_champion_candidate=True`, and `promotion_eligible=False`. Its net return after fees plus 10 bps slippage is `{price_action.get('net_return_fees_slippage_pct', '')}%`, CAGR is `{price_action.get('cagr_pct', '')}%`, and max drawdown is `{price_action.get('max_drawdown_pct', '')}%`.

The sized candidate preserves about `97.10%` of the raw delayed-close return, modestly improves drawdown, and upgrades walk-forward and stress evidence to `PASS`. It remains WATCH-grade because OOS, concentration, drawdown, inherited worse-of-open/close fill risk, and PIT/corporate-action evidence are unresolved. The caveat-aware score retains a transparent 10% WATCH penalty and grants no promotion authority.

## Price Action Variant-Router Registrations
{markdown_table(router_rows, ['arena_rank', 'strategy_id', 'tier', 'primary_variant', 'final_label', 'net_return_fees_slippage_pct', 'max_drawdown_pct', 'governance_status', 'ranking_eligible', 'promotion_eligible', 'reason_if_not_eligible'])}

Router C is an unranked WATCH alternate pending true OOS recertification. Router B is blocked for concentration. The oracle is a hindsight-only reference diagnostic. The primary 975.1628% source-study headline and common-capital router returns use different capital conventions and are not directly comparable.

## Sanity-Watch Warning
{markdown_table(sanity, ['arena_rank', 'strategy_id', 'net_return_fees_slippage_pct', 'max_drawdown_pct', 'return_drawdown_score', 'sanity_watch_flag', 'caveat'])}

## Why Ranking Is Caveat-Aware
The ranker only assigns arena ranks inside `TIER_1_RESEARCH_BASELINE_COMPARABLE`. Governance-blocked modules, reference-only baselines, benchmark-only rows, and adapter-needed research labs are separated into tiers and cannot win over research-comparable baselines.

## Why No Candidate Is Promotion-Ready
Every row has `promotion_eligible=False`. V0.8 remains shadow-only, Old Pool A is a certified archive reference, Pool B remains WATCH/governance blocked, Low-Vol has PIT blockers, and older research labs need universal child-order adapters.

Price Action 52W records improvements `WALK_FORWARD_PASS`, `STRESS_PASS`, and `POSITION_SIZING_GOVERNANCE_IMPROVED`. It retains `OOS_WATCH`, `CONCENTRATION_WATCH`, `DRAWDOWN_WATCH`, `WORSE_OF_OPEN_CLOSE_DRAWDOWN_WATCH`, `PIT_CORPORATE_ACTION_EVIDENCE_PENDING`, `LIVE_EXECUTION_PROOF_MISSING`, `NOT_PROMOTION_READY`, `NO_TINY_PAPER`, and `NO_LIVE_ROUTING`.

## Blocked Candidates
{markdown_table(blocked, ['strategy_id', 'tier', 'governance_status', 'reason_if_not_eligible', 'caveat'])}

## Candidates Needing Adapters Or Reports
{markdown_table(needs_adapters, ['strategy_id', 'tier', 'cost_proof_level', 'reason_if_not_eligible', 'caveat'])}

## Caveat Ledger
{markdown_table(caveats, ['caveat_id', 'affected_candidates', 'severity', 'description', 'ranking_effect'])}

## Recommended Next Task
`{readiness['exact_next_task']}`

## Hard Warning
{HARD_WARNING}

Generated: {readiness['generated_at']}
"""


def update_reference_docs(readiness: Dict[str, Any], rankings: List[Dict[str, Any]]) -> None:
    price_action = next((row for row in rankings if row.get("strategy_id") == "PRICE_ACTION_BREAKOUT_52W"), {})
    snippet = (
        "\n\n## Arena Ranker Adoption\n"
        f"- Arena rank: `{price_action.get('arena_rank', '')}`\n"
        f"- Primary candidate: `PRICE_ACTION_BREAKOUT_52W / {price_action.get('primary_variant', '')} / "
        f"{price_action.get('primary_fill_scenario', '')} / {price_action.get('primary_sizing_variant', '')}`\n"
        f"- Net return / max DD: `{price_action.get('net_return_fees_slippage_pct', '')}%` / "
        f"`{price_action.get('max_drawdown_pct', '')}%`\n"
        f"- Final label: `{price_action.get('final_label', '')}`\n"
        "- Walk-forward and stress: `PASS / PASS`; OOS, concentration, and drawdown remain `WATCH`.\n"
        "- Promotion, tiny paper, production, and live routing remain blocked.\n"
        f"- Next task: `{readiness['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "PRICE_ACTION_52W_POST_SIZING_RECERTIFICATION.md",
        DOCS / "PRICE_ACTION_52W_POSITION_SIZING_STUDY.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Arena Ranker Adoption"
        if marker in text:
            text = text.split(marker)[0].rstrip() + snippet
        else:
            text = text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    ARENA.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    audit = input_audit_rows()
    scoring = scoring_contract_rows()
    rankings = build_rankings()
    caveats = caveat_rows()
    readiness = readiness_rows(rankings)

    write_csv(INPUT_AUDIT_OUT, audit)
    write_csv(SCORING_CONTRACT_OUT, scoring)
    write_csv(RANKINGS_OUT, rankings)
    write_csv(CAVEAT_LEDGER_OUT, caveats)
    write_csv(READINESS_OUT, readiness)

    report = build_report(readiness[0], rankings, caveats)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")

    for path in [
        INPUT_AUDIT_OUT,
        SCORING_CONTRACT_OUT,
        RANKINGS_OUT,
        CAVEAT_LEDGER_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_OUT,
    ]:
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
