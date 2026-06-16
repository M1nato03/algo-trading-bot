"""Create the Strategy Arena ledger interface contract.

Research-only interface builder. It inventories candidate strategies, publishes
the canonical arena input/output contracts, maps candidates to the universal
child-order execution-cost schema, and keeps ranking disabled until evidence is
complete and governance-safe.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
RESEARCH = ROOT / "research"
DOCS = ROOT / "docs" / "strategy_dossiers"
OUT_DIR = REPORTS / "strategy_arena"

CHILD_SCHEMA = REPORTS / "execution_cost_ledger" / "child_order_schema_contract.csv"
V08_GOV = REPORTS / "execution_cost_ledger" / "v0_8_child_order_governance_readiness.csv"
SYMBOL_GOV = REPORTS / "execution_cost_ledger" / "symbol_level_child_order_governance_readiness.csv"
SNAPSHOT_SUMMARY = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_summary.csv"
FINAL_LOCK = REPORTS / "governance" / "v0_8_final_shadow_governance_lock.csv"
EXEC_COST_RECERT = REPORTS / "governance" / "v0_8_execution_cost_blocker_recertification_summary.csv"
HMM_RECERT = REPORTS / "governance" / "v0_8_hmm_snapshot_retrain_recertification_summary.csv"
OLD_POOL_A_CERT = REPORTS / "pit_universe" / "old_pool_a_shadow_baseline_certification_summary.csv"
POOL_B_FEE = REPORTS / "pool_b_certification" / "pool_b_fee_adjusted_canonical_summary.csv"

SOURCE_INVENTORY_OUT = OUT_DIR / "strategy_arena_candidate_source_inventory.csv"
INPUT_CONTRACT_OUT = OUT_DIR / "strategy_arena_input_contract.csv"
OUTPUT_CONTRACT_OUT = OUT_DIR / "strategy_arena_output_contract.csv"
CANDIDATE_REGISTRY_OUT = OUT_DIR / "strategy_arena_candidate_registry.csv"
BASELINE_CANDIDATES_OUT = OUT_DIR / "strategy_arena_baseline_candidates.csv"
COST_MAPPING_OUT = OUT_DIR / "strategy_arena_cost_interface_mapping.csv"
READINESS_OUT = OUT_DIR / "strategy_arena_readiness.csv"
REPORT_OUT = OUT_DIR / "strategy_arena_ledger_interface_report.md"
DOC_OUT = DOCS / "STRATEGY_ARENA_LEDGER_INTERFACE.md"

HARD_WARNING = (
    "This does not authorize live trading, broker execution, tiny paper, "
    "or production routing."
)


def read_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def first_row(path: Path) -> Dict[str, str]:
    rows = read_rows(path)
    return rows[0] if rows else {}


def read_df(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: Iterable[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = rows[0].keys() if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except Exception:
        return str(path)


def exists(path: Path) -> bool:
    return path.exists()


def path_is_set(path: Path) -> bool:
    text = str(path).strip()
    return bool(text) and text not in {".", ".\\"}


def row_count(path: Path) -> int | str:
    if not path_is_set(path):
        return ""
    df = read_df(path)
    if df.empty:
        return 0 if path.exists() else ""
    return len(df)


def candidate_definitions() -> List[Dict[str, Any]]:
    return [
        {
            "strategy_id": "V0_8_SIMPLE_CORE",
            "strategy_family": "FULL_SYSTEM_SHADOW",
            "source_path": RESEARCH / "v0_8_replay_with_order_intent.py",
            "report_path": SNAPSHOT_SUMMARY,
            "equity_curve_path": REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_equity_curve.csv",
            "trade_ledger_path": REPORTS / "governance" / "v0_8_snapshot_simple_core_replay_order_intent_ledger.csv",
            "child_order_ledger_path": REPORTS / "execution_cost_ledger" / "v0_8_child_order_execution_ledger.csv",
            "current_governance_label": "V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT",
            "candidate_status": "READY_AS_BASELINE",
        },
        {
            "strategy_id": "V0_8_CORE_PLUS_LOWVOL_5",
            "strategy_family": "FULL_SYSTEM_SHADOW",
            "source_path": RESEARCH / "v0_8_replay_with_order_intent.py",
            "report_path": SNAPSHOT_SUMMARY,
            "equity_curve_path": REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_equity_curve.csv",
            "trade_ledger_path": REPORTS / "governance" / "v0_8_snapshot_full_system_replay_order_intent_ledger.csv",
            "child_order_ledger_path": REPORTS / "execution_cost_ledger" / "v0_8_child_order_execution_ledger.csv",
            "current_governance_label": "V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT;LOW_VOL_PIT_SECTOR_BLOCKER",
            "candidate_status": "READY_AS_BASELINE",
        },
        {
            "strategy_id": "OLD_POOL_A_CERTIFIED_REFERENCE",
            "strategy_family": "POOL_A_REFERENCE",
            "source_path": RESEARCH / "old_pool_a_shadow_baseline_certification.py",
            "report_path": OLD_POOL_A_CERT,
            "equity_curve_path": REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv",
            "trade_ledger_path": REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv",
            "child_order_ledger_path": REPORTS / "execution_cost_ledger" / "old_pool_a_symbol_child_order_ledger.csv",
            "current_governance_label": "CERTIFIED_ARCHIVE_REFERENCE_ONLY",
            "candidate_status": "READY_AS_BASELINE",
        },
        {
            "strategy_id": "POOL_B_RESEARCH_OR_HISTORY",
            "strategy_family": "POOL_B_RECOVERY",
            "source_path": RESEARCH / "pool_b_fee_adjusted_canonical_replay.py",
            "report_path": POOL_B_FEE,
            "equity_curve_path": REPORTS / "pool_b_certification" / "pool_b_fee_adjusted_equity_curve.csv",
            "trade_ledger_path": Path("pool_b_history.json"),
            "child_order_ledger_path": REPORTS / "execution_cost_ledger" / "pool_b_symbol_child_order_ledger.csv",
            "current_governance_label": "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS",
            "candidate_status": "BLOCKED_GOVERNANCE",
        },
        {
            "strategy_id": "LOW_VOL_RESEARCH",
            "strategy_family": "LOW_VOL_SECTOR_ROTATION",
            "source_path": RESEARCH / "low_vol_sector_rotation_rebalance_experiment.py",
            "report_path": REPORTS / "sector_rotation_rebalance" / "low_vol_sector_rotation_summary.csv",
            "equity_curve_path": REPORTS / "sector_rotation_rebalance" / "low_vol_sector_rotation_daily_curve.csv",
            "trade_ledger_path": REPORTS / "sector_rotation_rebalance" / "low_vol_rebalance_turnover.csv",
            "child_order_ledger_path": Path(""),
            "current_governance_label": "LOW_VOL_PIT_SECTOR_BLOCKER",
            "candidate_status": "BLOCKED_GOVERNANCE",
        },
        {
            "strategy_id": "PRICE_ACTION_BREAKOUT_52W",
            "strategy_family": "PRICE_ACTION_BREAKOUT",
            "source_path": RESEARCH / "price_action_breakout_experiment.py",
            "report_path": REPORTS / "breakout_robustness_experiments" / "breakout_robustness_summary.csv",
            "equity_curve_path": Path(""),
            "trade_ledger_path": REPORTS / "breakout_robustness_experiments" / "breakout_robustness_trades.csv",
            "child_order_ledger_path": Path(""),
            "current_governance_label": "RESEARCH_ONLY_NEEDS_ARENA_ADAPTER",
            "candidate_status": "NEEDS_LEDGER_ADAPTER",
        },
        {
            "strategy_id": "SUPER_TREND_RESEARCH",
            "strategy_family": "SUPER_TREND",
            "source_path": RESEARCH / "supertrend_strategy_experiment.py",
            "report_path": REPORTS / "supertrend_experiments" / "supertrend_summary.csv",
            "equity_curve_path": Path(""),
            "trade_ledger_path": REPORTS / "supertrend_experiments" / "supertrend_trades.csv",
            "child_order_ledger_path": Path(""),
            "current_governance_label": "ARCHIVE_OR_RESEARCH_ONLY",
            "candidate_status": "NEEDS_LEDGER_ADAPTER",
        },
        {
            "strategy_id": "MEAN_REVERSION_RESEARCH",
            "strategy_family": "MEAN_REVERSION",
            "source_path": RESEARCH / "mean_reversion_strategy_experiment.py",
            "report_path": Path(""),
            "equity_curve_path": Path(""),
            "trade_ledger_path": Path(""),
            "child_order_ledger_path": Path(""),
            "current_governance_label": "MISSING_REPORT",
            "candidate_status": "BLOCKED_MISSING_REPORTS",
        },
    ]


def has_universal_schema(path: Path) -> bool:
    if not path or not str(path):
        return False
    df = read_df(path)
    if df.empty:
        return False
    required = {row["field_name"] for row in read_rows(CHILD_SCHEMA) if str(row.get("required")).lower() == "true"}
    return required.issubset(set(df.columns))


def build_source_inventory() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for item in candidate_definitions():
        trade_path = item["trade_ledger_path"]
        child_path = item["child_order_ledger_path"]
        report_path = item["report_path"]
        equity_path = item["equity_curve_path"]
        resolved_trade_path = ROOT / trade_path if path_is_set(trade_path) and not trade_path.is_absolute() else trade_path
        has_trade = path_is_set(trade_path) and exists(resolved_trade_path)
        has_child = path_is_set(child_path) and exists(child_path)
        has_equity = path_is_set(equity_path) and exists(equity_path)
        supports_schema = path_is_set(child_path) and has_universal_schema(child_path)
        if item["strategy_id"] in {"V0_8_SIMPLE_CORE", "V0_8_CORE_PLUS_LOWVOL_5"}:
            has_symbol = False
        elif item["strategy_id"] in {"OLD_POOL_A_CERTIFIED_REFERENCE", "POOL_B_RESEARCH_OR_HISTORY"}:
            has_symbol = has_child
        else:
            has_symbol = False
        rows.append(
            {
                "strategy_id": item["strategy_id"],
                "source_path": rel(item["source_path"]),
                "report_path": rel(report_path) if path_is_set(report_path) else "",
                "exists": exists(item["source_path"]),
                "has_equity_curve": has_equity,
                "has_trade_ledger": has_trade,
                "has_symbol_level_orders": has_symbol,
                "supports_universal_child_order_schema": supports_schema,
                "current_governance_label": item["current_governance_label"],
                "candidate_status": item["candidate_status"],
                "report_row_count": row_count(report_path),
                "trade_ledger_path": rel(trade_path) if path_is_set(trade_path) else "",
                "child_order_ledger_path": rel(child_path) if path_is_set(child_path) else "",
            }
        )
    return rows


def input_contract() -> List[Dict[str, Any]]:
    fields = [
        ("strategy_id", "string", True, "Stable strategy/candidate id."),
        ("strategy_family", "string", True, "Strategy family such as Pool A, Pool B, Low-Vol, Breakout."),
        ("version", "string", True, "Candidate version or experiment id."),
        ("universe", "string", True, "Universe definition and PIT status."),
        ("timeframe", "string", True, "Daily/weekly/intraday decision timeframe."),
        ("start_date", "date", True, "Replay start date."),
        ("end_date", "date", True, "Replay end date."),
        ("signal_time", "string", True, "Signal timestamp or decision timing assumption."),
        ("capital_base", "float", True, "Starting capital or capital scaling basis."),
        ("position_sizing_method", "string", True, "Position sizing rule."),
        ("risk_model", "string", True, "Risk controls and exposure caps."),
        ("trade_ledger_path", "path", True, "Trade-level ledger source."),
        ("equity_curve_path", "path", True, "Daily equity curve source."),
        ("child_order_ledger_path", "path", True, "Universal child-order cost ledger source."),
        ("cost_model", "string", True, "Verified fee/slippage model label."),
        ("slippage_bps", "float", True, "Slippage assumption in bps."),
        ("governance_label", "string", True, "Current governance label."),
        ("promotion_allowed", "boolean", True, "False by default; must be explicitly recertified."),
    ]
    return [
        {
            "field_name": name,
            "type": typ,
            "required": required,
            "description": desc,
            "default_or_rule": "False by default" if name == "promotion_allowed" else "",
        }
        for name, typ, required, desc in fields
    ]


def output_contract() -> List[Dict[str, Any]]:
    fields = [
        ("strategy_id", "string", True, "Candidate id."),
        ("gross_return_pct", "float", True, "Return before verified fees/slippage."),
        ("net_return_fees_only_pct", "float", True, "Return after verified fees only."),
        ("net_return_fees_slippage_pct", "float", True, "Return after verified fees plus slippage scenario."),
        ("CAGR", "float", True, "Annualized return."),
        ("max_drawdown", "float", True, "Maximum drawdown percent."),
        ("Sortino", "float", False, "Sortino ratio if available."),
        ("Sharpe", "float", False, "Sharpe ratio if available."),
        ("turnover", "float", True, "Gross turnover."),
        ("order_count", "integer", True, "Child-order count."),
        ("trade_count", "integer", True, "Trade count."),
        ("win_rate", "float", False, "Win rate if trade-level data exists."),
        ("average_trade_return", "float", False, "Average trade return if available."),
        ("worst_trade", "float", False, "Worst trade if available."),
        ("years_beating_nifty", "integer", False, "Years beating NIFTY."),
        ("years_beating_gold", "integer", False, "Years beating Gold."),
        ("regime_performance", "string", False, "Regime performance summary/path if available."),
        ("cost_drag_pct", "float", True, "Gross-to-net cost drag."),
        ("data_quality_status", "string", True, "Freshness/snapshot/data quality status."),
        ("pit_status", "string", True, "PIT/integrity status."),
        ("governance_status", "string", True, "Governance label."),
        ("arena_rank_eligible", "boolean", True, "True only when complete and governance-safe."),
        ("reason_if_not_eligible", "string", True, "Why ranking is disabled for this candidate."),
    ]
    return [
        {"field_name": name, "type": typ, "required": required, "description": desc}
        for name, typ, required, desc in fields
    ]


def baseline_rows() -> List[Dict[str, Any]]:
    summary = read_df(SNAPSHOT_SUMMARY)
    old_cert = first_row(OLD_POOL_A_CERT)
    pool_b = first_row(POOL_B_FEE)
    wanted = {
        "V0_8_SIMPLE_CORE": "V0.8 shadow-only component-derived baseline.",
        "V0_8_CORE_PLUS_LOWVOL_5": "V0.8 shadow-only with Low-Vol PIT blocker caveat.",
        "OLD_POOL_A_FREE_RUN": "Old Pool A snapshot reference row; certified archive reference remains separate.",
        "NIFTY_BUY_HOLD": "Clean market benchmark.",
        "GOLD_BUY_HOLD": "Gold benchmark.",
    }
    rows: List[Dict[str, Any]] = []
    for variant, caveat in wanted.items():
        match = summary[summary["variant"].astype(str) == variant] if not summary.empty else pd.DataFrame()
        if match.empty:
            continue
        row = match.iloc[0].to_dict()
        rows.append(
            {
                "strategy_id": "OLD_POOL_A_CERTIFIED_REFERENCE" if variant == "OLD_POOL_A_FREE_RUN" else variant,
                "source_variant": variant,
                "gross_return_pct": row.get("total_return_pct", ""),
                "CAGR": row.get("cagr_pct", ""),
                "max_drawdown": row.get("max_drawdown_pct", ""),
                "years_beating_nifty": row.get("years_beating_nifty", ""),
                "years_beating_gold": row.get("years_beating_gold", ""),
                "data_quality_status": row.get("snapshot_validation_status", row.get("data_quality", "")),
                "data_source_mode": row.get("data_source_mode", ""),
                "governance_status": (
                    "V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT"
                    if variant.startswith("V0_8")
                    else ("CERTIFIED_ARCHIVE_REFERENCE_ONLY" if variant == "OLD_POOL_A_FREE_RUN" else "BENCHMARK_ONLY")
                ),
                "cost_proof_status": (
                    "COMPONENT_LEVEL_DERIVED"
                    if variant.startswith("V0_8")
                    else ("SYMBOL_LEVEL_PROOF_AVAILABLE" if variant == "OLD_POOL_A_FREE_RUN" else "NO_COST_LEDGER")
                ),
                "arena_rank_eligible": False,
                "reason_if_not_eligible": "Arena ranking disabled until all candidates have complete universal child-order ledgers and governance-safe labels.",
                "caveat": caveat,
            }
        )
    if pool_b:
        rows.append(
            {
                "strategy_id": "POOL_B_RESEARCH_OR_HISTORY",
                "source_variant": pool_b.get("variant", "B_RECOVERY_TREND"),
                "gross_return_pct": pool_b.get("raw_return_pct", ""),
                "CAGR": "",
                "max_drawdown": pool_b.get("fee_plus_slippage_adjusted_max_drawdown_pct", ""),
                "years_beating_nifty": "",
                "years_beating_gold": "",
                "data_quality_status": "POOL_B_CANONICAL_FEE_ADJUSTED_RESEARCH",
                "data_source_mode": "POOL_B_CERTIFICATION_REPORT",
                "governance_status": pool_b.get("governance_status", "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS"),
                "cost_proof_status": "SYMBOL_LEVEL_PROOF_AVAILABLE_LIMITED_HISTORY",
                "arena_rank_eligible": False,
                "reason_if_not_eligible": "Pool B remains WATCH/governance blocked.",
                "caveat": "Pool B remains WATCH and not ACTIVE.",
            }
        )
    if old_cert:
        # Preserve the exact certified full-span result as a separate reference row.
        rows.append(
            {
                "strategy_id": "OLD_POOL_A_CERTIFIED_FULL_SPAN_ARCHIVE",
                "source_variant": "ARCHIVED_SIMULATOR_TRACE_REPRODUCED",
                "gross_return_pct": old_cert.get("archived_return", ""),
                "CAGR": "",
                "max_drawdown": old_cert.get("archived_max_dd", ""),
                "years_beating_nifty": "",
                "years_beating_gold": "",
                "data_quality_status": old_cert.get("archive_replay_match_status", ""),
                "data_source_mode": "CERTIFIED_ARCHIVE_REFERENCE",
                "governance_status": old_cert.get("final_governance_label", "ACCEPT_AS_SHADOW_BASELINE_ONLY"),
                "cost_proof_status": "SYMBOL_LEVEL_PROOF_AVAILABLE",
                "arena_rank_eligible": False,
                "reason_if_not_eligible": "Certified reference baseline only, not execution authority.",
                "caveat": "Trusted historical reference, not execution authority.",
            }
        )
    return rows


def cost_mapping_rows() -> List[Dict[str, Any]]:
    mapping = {
        "V0_8_SIMPLE_CORE": ("COMPONENT_LEVEL_DERIVED", "reports/execution_cost_ledger/v0_8_child_order_execution_ledger.csv", "V0.8 source rows are component proxy transitions."),
        "V0_8_CORE_PLUS_LOWVOL_5": ("COMPONENT_LEVEL_DERIVED", "reports/execution_cost_ledger/v0_8_child_order_execution_ledger.csv", "Full-system plus Low-Vol remains component derived; Low-Vol PIT blocker remains."),
        "OLD_POOL_A_CERTIFIED_REFERENCE": ("SYMBOL_LEVEL_PROOF_AVAILABLE", "reports/execution_cost_ledger/old_pool_a_symbol_child_order_ledger.csv", "Certified archive reference only."),
        "POOL_B_RESEARCH_OR_HISTORY": ("SYMBOL_LEVEL_PROOF_AVAILABLE_LIMITED_HISTORY", "reports/execution_cost_ledger/pool_b_symbol_child_order_ledger.csv", "Pool B remains WATCH/governance blocked."),
        "LOW_VOL_RESEARCH": ("NEEDS_ADAPTER", "", "Needs Low-Vol symbol-level adapter and PIT sector clearance."),
        "PRICE_ACTION_BREAKOUT_52W": ("NEEDS_ADAPTER", "", "Needs universal child-order adapter."),
        "SUPER_TREND_RESEARCH": ("NEEDS_ADAPTER", "", "Needs universal child-order adapter; archive/research only."),
        "MEAN_REVERSION_RESEARCH": ("NO_COST_LEDGER", "", "No confirmed report/script evidence."),
        "NIFTY_BUY_HOLD": ("NO_COST_LEDGER", "", "Benchmark only."),
        "GOLD_BUY_HOLD": ("NO_COST_LEDGER", "", "Benchmark only."),
    }
    return [
        {
            "strategy_id": sid,
            "cost_proof_status": status,
            "child_order_ledger_path": path,
            "requires_universal_child_order_schema": sid not in {"NIFTY_BUY_HOLD", "GOLD_BUY_HOLD"},
            "arena_rank_eligible": False,
            "reason": reason,
        }
        for sid, (status, path, reason) in mapping.items()
    ]


def registry_rows(inventory: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows = []
    for item in inventory:
        rows.append(
            {
                "strategy_id": item["strategy_id"],
                "strategy_family": next((d["strategy_family"] for d in candidate_definitions() if d["strategy_id"] == item["strategy_id"]), ""),
                "version": "INITIAL_ARENA_INTERFACE_2026_06_17",
                "candidate_status": item["candidate_status"],
                "current_governance_label": item["current_governance_label"],
                "supports_universal_child_order_schema": item["supports_universal_child_order_schema"],
                "has_symbol_level_orders": item["has_symbol_level_orders"],
                "promotion_allowed": False,
                "arena_rank_eligible": False,
                "reason_if_not_eligible": (
                    "Ranking disabled globally; candidate also needs adapter/governance clearance."
                    if item["candidate_status"] != "READY_AS_BASELINE"
                    else "Ranking disabled globally until comparable universal ledgers exist."
                ),
            }
        )
    return rows


def readiness_row(
    inventory: List[Dict[str, Any]],
    baselines: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    universal_available = CHILD_SCHEMA.exists()
    return [
        {
            "arena_interface_created": True,
            "candidate_registry_created": True,
            "universal_cost_schema_available": universal_available,
            "baseline_candidates_loaded": bool(baselines),
            "candidate_count": len(inventory),
            "baseline_candidate_count": len(baselines),
            "ranking_enabled": False,
            "reason_ranking_disabled": "Initial interface only: candidates have mixed governance labels, incomplete universal ledgers, and some component-level or missing cost proof.",
            "v0_8_final_label": first_row(FINAL_LOCK).get("final_label", "V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT"),
            "execution_cost_blocker_status": first_row(EXEC_COST_RECERT).get("final_execution_cost_blocker_status", "CHILD_ORDER_COST_PROOF_PARTIALLY_REDUCED_SYMBOL_LEVEL_FOR_SOME_COMPONENTS"),
            "hmm_status": first_row(HMM_RECERT).get("recommended_hmm_label", "SHADOW_ADVISOR_ONLY_STABILITY_WATCH"),
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
            "exact_next_task": "BUILD_ARENA_BASELINE_RANKER",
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


def build_report(
    readiness: Dict[str, Any],
    inventory: List[Dict[str, Any]],
    baselines: List[Dict[str, Any]],
    cost_mapping: List[Dict[str, Any]],
) -> str:
    return f"""# Strategy Arena Ledger Interface

Research-only Strategy Arena interface task. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Arena interface created: `{readiness['arena_interface_created']}`
- Candidate registry created: `{readiness['candidate_registry_created']}`
- Universal cost schema available: `{readiness['universal_cost_schema_available']}`
- Baseline candidates loaded: `{readiness['baseline_candidates_loaded']}`
- Ranking enabled: `{readiness['ranking_enabled']}`
- Reason ranking disabled: `{readiness['reason_ranking_disabled']}`
- V0.8 label: `{readiness['v0_8_final_label']}`
- Execution-cost blocker: `{readiness['execution_cost_blocker_status']}`
- HMM status: `{readiness['hmm_status']}`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `{readiness['exact_next_task']}`

## What The Interface Supports
- Canonical candidate input contract for future strategy submissions.
- Canonical output contract for fair cost-adjusted comparison.
- Universal child-order schema mapping for cost proof.
- Initial candidate registry across V0.8, Old Pool A, Pool B, Low-Vol, breakout, supertrend, and missing mean-reversion evidence.
- Baseline rows for V0.8, Old Pool A, NIFTY, Gold, and Pool B research/history where evidence exists.

## Candidate Registry Snapshot
{markdown_table(inventory, ['strategy_id', 'candidate_status', 'has_equity_curve', 'has_trade_ledger', 'has_symbol_level_orders', 'supports_universal_child_order_schema', 'current_governance_label'])}

## Baseline Candidates
{markdown_table(baselines, ['strategy_id', 'source_variant', 'gross_return_pct', 'CAGR', 'max_drawdown', 'governance_status', 'cost_proof_status', 'arena_rank_eligible', 'caveat'])}

## Cost-Proof Status
{markdown_table(cost_mapping, ['strategy_id', 'cost_proof_status', 'child_order_ledger_path', 'requires_universal_child_order_schema', 'arena_rank_eligible', 'reason'])}

## Why Ranking Is Disabled
Ranking is disabled because the first arena interface is a contract layer, not a tournament engine. Candidates currently mix certified archive references, component-level V0.8 proxy orders, limited Pool B history, and older research labs without universal child-order adapters. Enabling rank now would imply unfair comparability.

## Recommended Next Arena Task
`{readiness['exact_next_task']}`

## Hard Warning
{HARD_WARNING}

Generated: {readiness['generated_at']}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    inventory = build_source_inventory()
    inputs = input_contract()
    outputs = output_contract()
    registry = registry_rows(inventory)
    baselines = baseline_rows()
    cost_mapping = cost_mapping_rows()
    readiness = readiness_row(inventory, baselines)

    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(INPUT_CONTRACT_OUT, inputs)
    write_csv(OUTPUT_CONTRACT_OUT, outputs)
    write_csv(CANDIDATE_REGISTRY_OUT, registry)
    write_csv(BASELINE_CANDIDATES_OUT, baselines)
    write_csv(COST_MAPPING_OUT, cost_mapping)
    write_csv(READINESS_OUT, readiness)

    report = build_report(readiness[0], inventory, baselines, cost_mapping)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")

    for path in [
        SOURCE_INVENTORY_OUT,
        INPUT_CONTRACT_OUT,
        OUTPUT_CONTRACT_OUT,
        CANDIDATE_REGISTRY_OUT,
        BASELINE_CANDIDATES_OUT,
        COST_MAPPING_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_OUT,
    ]:
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
