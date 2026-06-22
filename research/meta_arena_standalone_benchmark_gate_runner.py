"""Run the read-only Meta-Arena v0.2 standalone benchmark gate.

This is an evidence aggregation and classification runner. It reads existing
reports, applies role-aware benchmark gates, and writes research reports. It
does not import strategies, tune parameters, run combinations/permutations,
place orders, call brokers/routers, or mutate runtime and production state.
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
REGISTRY_DIR = ARENA / "candidate_registry_refresh"
SPEC_DIR = ARENA / "meta_arena_optimizer_spec"
OUT_DIR = ARENA / "meta_arena_standalone_benchmark_gate_runner"

INPUTS = {
    "refreshed_registry": REGISTRY_DIR / "arena_candidate_registry_refreshed.csv",
    "registry_readiness": REGISTRY_DIR / "arena_candidate_registry_refresh_readiness.csv",
    "benchmark_gate_spec": SPEC_DIR / "meta_arena_benchmark_gate_spec.csv",
    "validation_protocol": SPEC_DIR / "meta_arena_validation_protocol.csv",
    "overfit_controls": SPEC_DIR / "meta_arena_overfit_risk_controls.csv",
    "meta_spec_readiness": SPEC_DIR / "meta_arena_spec_readiness.csv",
    "arena_rankings": ARENA / "strategy_arena_baseline_rankings.csv",
    "macd_registration": ARENA / "macd_sma200_registration_recertification"
    / "macd_sma200_registration_candidate_status.csv",
    "macd_adapter": ARENA / "macd_sma200_adapter" / "macd_sma200_arena_readiness.csv",
    "supertrend_retention": ARENA / "supertrend_standalone_retention"
    / "supertrend_retention_candidate_status.csv",
    "supertrend_role_tests": ARENA / "supertrend_role_tests"
    / "supertrend_role_readiness.csv",
    "pa52_prospective": ARENA / "price_action_breakout_52w_prospective_oos_monitor"
    / "pa52_prospective_oos_monitor_readiness.csv",
    "pa52_oos": ARENA / "price_action_breakout_52w_oos_deep_dive"
    / "pa52_oos_deep_dive_readiness.csv",
    "pa52_post_sizing": ARENA / "price_action_breakout_52w_post_sizing_recertification"
    / "price_action_52w_post_sizing_candidate_status.csv",
    "pa52_router": ARENA / "price_action_breakout_52w_post_variant_router_recertification"
    / "price_action_52w_post_variant_router_candidate_status.csv",
    "v08_benchmark": REPORTS / "governance" / "v0_8_post_cost_performance_table.csv",
    "old_pool_a_reference": REPORTS / "pit_universe"
    / "old_pool_a_archived_sim_trace_report_summary.csv",
}

SOURCE_OUT = OUT_DIR / "meta_arena_gate_source_inventory.csv"
INPUT_TABLE_OUT = OUT_DIR / "meta_arena_gate_candidate_input_table.csv"
BENCHMARK_OUT = OUT_DIR / "meta_arena_gate_benchmark_reference_table.csv"
RESULTS_OUT = OUT_DIR / "meta_arena_gate_role_aware_results.csv"
RANK_READY_OUT = OUT_DIR / "meta_arena_gate_rank_ready_candidates.csv"
WATCH_OUT = OUT_DIR / "meta_arena_gate_watch_alternates.csv"
LOW_PRIORITY_OUT = OUT_DIR / "meta_arena_gate_low_priority_retained.csv"
ROLE_ONLY_OUT = OUT_DIR / "meta_arena_gate_role_candidate_only.csv"
BLOCKED_OUT = OUT_DIR / "meta_arena_gate_governance_blocked.csv"
RETEST_OUT = OUT_DIR / "meta_arena_gate_retest_later.csv"
READINESS_OUT = OUT_DIR / "meta_arena_gate_readiness.csv"
REPORT_OUT = OUT_DIR / "meta_arena_standalone_benchmark_gate_report.md"
DOSSIER_OUT = DOCS / "META_ARENA_STANDALONE_BENCHMARK_GATE_RUNNER.md"

FINAL_LABEL = "META_ARENA_STANDALONE_BENCHMARK_GATE_RUNNER_READY"
NEXT_TASK = "BUILD_META_ARENA_CONTROLLED_TUNING_RUNNER_SPEC"
HARD_WARNING = (
    "Research-only benchmark aggregation. This does not authorize tuning, "
    "combinations, permutations, tiny paper, production routing, live trading, "
    "broker execution, or runtime mutation."
)

DECISIONS = {
    "PASS_RANK_READY_SHADOW",
    "PASS_WATCH_ALTERNATE",
    "PASS_LOW_DD_OR_DIVERSIFICATION",
    "RETAIN_LOW_PRIORITY_UNDERPERFORMER",
    "ROLE_CANDIDATE_ONLY",
    "RETEST_LATER",
    "GOVERNANCE_BLOCKED",
    "ARCHIVE_REFERENCE_ONLY",
    "REJECTED_INVALID",
}

RESULT_FIELDS = [
    "strategy_id",
    "family",
    "candidate_label",
    "candidate_status_before",
    "primary_role",
    "best_known_return",
    "best_known_dd",
    "benchmark_reference_used",
    "benchmark_return",
    "benchmark_dd",
    "benchmark_gate_status",
    "gate_decision",
    "rank_ready",
    "watch_alternate",
    "low_priority_retained",
    "role_candidate_only",
    "governance_blocked",
    "retest_later",
    "rejected_invalid",
    "retention_reason",
    "main_caveats",
    "OOS_status",
    "WF_status",
    "stress_status",
    "concentration_status",
    "PIT_status",
    "cost_status",
    "fill_status",
    "overfit_risk",
    "next_required_task",
    "exact_next_task",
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


def number(value: Any) -> float | None:
    parsed = pd.to_numeric(value, errors="coerce")
    return None if pd.isna(parsed) else float(parsed)


def selected(frame: pd.DataFrame, column: str, value: str) -> dict[str, Any]:
    if frame.empty or column not in frame.columns:
        return {}
    rows = frame[frame[column].astype(str) == value]
    return rows.iloc[0].to_dict() if not rows.empty else {}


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
        raise RuntimeError(f"Required benchmark gate inputs missing or empty: {missing}")
    registry = frames["refreshed_registry"]
    spec = frames["meta_spec_readiness"].iloc[0]
    if len(registry) != 28 or registry["strategy_id"].nunique() != 28:
        raise RuntimeError("Refreshed registry identity contract changed.")
    if (
        not as_bool(spec["spec_created"])
        or spec["final_meta_arena_spec_label"]
        != "META_ARENA_OPTIMIZER_SPEC_READY_LOW_PRIORITY_RETENTION_INCLUDED"
        or as_bool(spec["benchmark_underperformance_deletes_candidate"])
    ):
        raise RuntimeError("Meta-Arena specification is not ready for v0.2.")
    if as_bool(frames["supertrend_role_tests"].iloc[0]["role_candidate_eligible"]):
        raise RuntimeError("Supertrend role-test governance unexpectedly changed.")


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
                "source_class": (
                    "CONTROL_TABLE"
                    if name in {"refreshed_registry", "registry_readiness"}
                    else (
                        "META_ARENA_SPEC"
                        if name in {
                            "benchmark_gate_spec",
                            "validation_protocol",
                            "overfit_controls",
                            "meta_spec_readiness",
                        }
                        else "CANDIDATE_OR_BENCHMARK_EVIDENCE"
                    )
                ),
            }
            for name, path in INPUTS.items()
        ]
    )


def benchmark_references(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rankings = frames["arena_rankings"]
    rows = []
    mapping = [
        ("NIFTY_BUY_HOLD", "MARKET_BENCHMARK", False),
        ("OLD_POOL_A_CERTIFIED_REFERENCE", "CERTIFIED_REFERENCE", False),
        ("V0_8_SIMPLE_CORE", "SHADOW_SYSTEM_REFERENCE", True),
        ("V0_8_CORE_PLUS_LOWVOL_5", "SHADOW_SYSTEM_REFERENCE", True),
        ("PRICE_ACTION_BREAKOUT_52W", "CURRENT_ARENA_CHAMPION", True),
    ]
    for strategy_id, reference_type, costed in mapping:
        row = selected(rankings, "strategy_id", strategy_id)
        if not row:
            continue
        return_value = number(row.get("net_return_fees_slippage_pct"))
        if return_value is None:
            return_value = number(row.get("gross_return_pct"))
        rows.append(
            {
                "benchmark_id": strategy_id,
                "reference_type": reference_type,
                "return_pct": return_value if return_value is not None else "",
                "max_drawdown_pct": number(row.get("max_drawdown_pct"))
                if number(row.get("max_drawdown_pct")) is not None
                else "",
                "costed_comparison": costed,
                "rank_eligible": as_bool(row.get("ranking_eligible")),
                "deployment_authority": False,
                "source_path": rel(INPUTS["arena_rankings"]),
                "caveat": text(row.get("caveat")),
            }
        )
    rows.extend(
        [
            {
                "benchmark_id": "BASE_STRATEGY_UNFILTERED",
                "reference_type": "CANDIDATE_SPECIFIC_ROLE_BENCHMARK",
                "return_pct": "",
                "max_drawdown_pct": "",
                "costed_comparison": True,
                "rank_eligible": False,
                "deployment_authority": False,
                "source_path": rel(INPUTS["benchmark_gate_spec"]),
                "caveat": "Role tests must compare against the same candidate without the role.",
            },
            {
                "benchmark_id": "CURRENT_CHAMPION_DRAWDOWN",
                "reference_type": "DEFENSIVE_ROLE_BENCHMARK",
                "return_pct": 975.1628,
                "max_drawdown_pct": -30.4032,
                "costed_comparison": True,
                "rank_eligible": False,
                "deployment_authority": False,
                "source_path": rel(INPUTS["pa52_post_sizing"]),
                "caveat": "Used for drawdown improvement, not a raw-return deletion gate.",
            },
        ]
    )
    return pd.DataFrame(rows)


def primary_role(row: dict[str, Any]) -> str:
    strategy_id = text(row["strategy_id"])
    roles = text(row.get("possible_roles")).upper()
    status = text(row.get("current_status"))
    if status == "ARCHIVE_REFERENCE_ONLY":
        return "DIAGNOSTIC_REFERENCE"
    if "STANDALONE_ALPHA" in roles:
        return "STANDALONE_ALPHA"
    if "LOW_DRAWDOWN" in roles or "RISK_OFF" in roles or "DEFENSIVE" in roles:
        return "DEFENSIVE_SLEEVE"
    if "DIVERSIFIER" in roles or "LOWVOL" in roles or "ROTATION" in roles:
        return "DIVERSIFICATION_SLEEVE"
    if "REGIME" in roles or "ADVISOR" in roles:
        return "REGIME_HELPER"
    if "EXIT_OVERLAY" in roles:
        return "EXIT_OVERLAY"
    if "VETO_FILTER" in roles:
        return "VETO_FILTER"
    if "CONFIRMATION_FILTER" in roles:
        return "CONFIRMATION_FILTER"
    if strategy_id.startswith("SUPERTREND_V2_PA_FILTER"):
        return "EXIT_OVERLAY"
    return "STANDALONE_ALPHA"


def benchmark_for_role(
    role: str, references: pd.DataFrame
) -> tuple[str, Any, Any]:
    benchmark_id = {
        "STANDALONE_ALPHA": "NIFTY_BUY_HOLD",
        "DEFENSIVE_SLEEVE": "CURRENT_CHAMPION_DRAWDOWN",
        "DIVERSIFICATION_SLEEVE": "V0_8_SIMPLE_CORE",
        "CONFIRMATION_FILTER": "BASE_STRATEGY_UNFILTERED",
        "VETO_FILTER": "BASE_STRATEGY_UNFILTERED",
        "EXIT_OVERLAY": "BASE_STRATEGY_UNFILTERED",
        "SIZING_HELPER": "BASE_STRATEGY_UNFILTERED",
        "REGIME_HELPER": "BASE_STRATEGY_UNFILTERED",
        "DIAGNOSTIC_REFERENCE": "PRICE_ACTION_BREAKOUT_52W",
    }[role]
    match = references[references["benchmark_id"] == benchmark_id]
    if match.empty:
        return benchmark_id, "", ""
    row = match.iloc[0]
    return benchmark_id, row["return_pct"], row["max_drawdown_pct"]


def hard_governance_block(row: dict[str, Any]) -> bool:
    status = text(row.get("current_status"))
    if status == "GOVERNANCE_BLOCKED":
        return True
    joined = " ".join(
        text(row.get(column))
        for column in ["PIT_status", "cost_status", "fill_status", "main_blockers"]
    ).upper()
    hard_tokens = [
        "LEAKAGE",
        "IMPOSSIBLE_FILL",
        "PIT_BLOCK",
        "BLOCKING",
        "SURVIVORSHIP",
        "NO_SYMBOL_LEVEL_COST_PROOF",
        "CLOSE_FILL_REALISM_MISSING",
        "POSITIVE_PNL_CONCENTRATION_74",
        "HARD_GATE",
    ]
    return any(token in joined for token in hard_tokens)


def overfit_risk(row: dict[str, Any]) -> str:
    status = text(row.get("current_status"))
    blockers = text(row.get("main_blockers")).upper()
    if "HINDSIGHT" in blockers or "ORACLE" in blockers:
        return "NOT_APPLICABLE_NON_CAUSAL"
    if status in {"MISSING_REPORTS", "FUTURE_RESEARCH", "NEEDS_LEDGER_ADAPTER"}:
        return "NOT_ASSESSED"
    if "HIGH_RETURN_SANITY" in blockers:
        return "MEDIUM_HIGH_SANITY_WATCH"
    if text(row.get("strategy_id")) in {
        "MACD_SMA200_TREND",
        "SUPERTREND_V2_ST14_CAPACITY_UNLEVERED",
        "SUPERTREND_V2_ST7_STANDALONE",
    }:
        return "LOW_FIXED_RULE_GRID"
    if "MISSING" in text(row.get("OOS_status")).upper():
        return "HIGH_MISSING_VALIDATION"
    return "MEDIUM_GOVERNANCE_REVIEW"


def classify(
    row: dict[str, Any], role: str
) -> tuple[str, str]:
    strategy_id = text(row["strategy_id"])
    status = text(row["current_status"])
    ret = number(row.get("best_known_return"))
    dd = number(row.get("best_known_dd"))
    role_allowed = as_bool(row.get("role_candidate_allowed"))
    rank_ready = as_bool(row.get("rank_ready"))

    invalid_tokens = ["STRUCTURALLY_INVALID", "DATA_LEAK", "IMPOSSIBLE_TO_REPRODUCE"]
    joined = text(row.get("main_blockers")).upper()
    if any(token in joined for token in invalid_tokens):
        return "REJECTED_INVALID", "Structural invalidity overrides retention."
    if status == "ARCHIVE_REFERENCE_ONLY":
        return "ARCHIVE_REFERENCE_ONLY", "Reproducible benchmark/reference retained without ranking."
    if rank_ready:
        return "PASS_RANK_READY_SHADOW", "Existing evidence passes minimum shadow-ranking governance."
    if hard_governance_block(row):
        return "GOVERNANCE_BLOCKED", "Hard governance evidence blocks ranking but preserves the record."
    if strategy_id == "SUPERTREND_V2_PA_FILTER_INTERACTION":
        return "RETEST_LATER", "Completed role tests were harmful/no-op; retain only for a new causal hypothesis."
    if status == "WATCH_ALTERNATE":
        if role in {"DEFENSIVE_SLEEVE", "DIVERSIFICATION_SLEEVE"} and dd is not None and dd > -12:
            return "PASS_LOW_DD_OR_DIVERSIFICATION", "Drawdown/sleeve value qualifies despite lower return."
        return "PASS_WATCH_ALTERNATE", "Useful governed alternate remains WATCH."
    if status == "LOW_PRIORITY_RETAINED":
        return "RETAIN_LOW_PRIORITY_UNDERPERFORMER", "Positive controlled standalone evidence remains useful below champion return."
    if role_allowed and status in {
        "NEEDS_LEDGER_ADAPTER",
        "NEEDS_OOS_VALIDATION",
        "FUTURE_RESEARCH",
        "ROLE_CANDIDATE_ONLY",
    }:
        return "ROLE_CANDIDATE_ONLY", "Plausible supporting role retained pending causal proof."
    if ret is not None and ret > 0 and dd is not None and dd > -20:
        return "RETAIN_LOW_PRIORITY_UNDERPERFORMER", "Positive controlled result retained at low priority."
    return "RETEST_LATER", "Evidence is incomplete; preserve identity and retest after the required adapter."


def gate_results(
    registry: pd.DataFrame, references: pd.DataFrame
) -> pd.DataFrame:
    rows = []
    for candidate in registry.to_dict("records"):
        role = primary_role(candidate)
        benchmark_id, benchmark_return, benchmark_dd = benchmark_for_role(
            role, references
        )
        decision, reason = classify(candidate, role)
        best_return = number(candidate.get("best_known_return"))
        best_dd = number(candidate.get("best_known_dd"))
        if decision == "PASS_RANK_READY_SHADOW":
            gate_status = "PASS_MINIMUM_GOVERNANCE"
        elif decision in {
            "PASS_WATCH_ALTERNATE",
            "PASS_LOW_DD_OR_DIVERSIFICATION",
            "RETAIN_LOW_PRIORITY_UNDERPERFORMER",
            "ROLE_CANDIDATE_ONLY",
        }:
            gate_status = "PASS_RETENTION_OR_ROLE_GATE"
        elif decision == "ARCHIVE_REFERENCE_ONLY":
            gate_status = "REFERENCE_NOT_RANKED"
        elif decision == "GOVERNANCE_BLOCKED":
            gate_status = "BLOCK_UNTIL_GOVERNANCE_REPAIRED"
        elif decision == "REJECTED_INVALID":
            gate_status = "REJECT_STRUCTURAL_INVALIDITY"
        else:
            gate_status = "WAIT_FOR_REQUIRED_EVIDENCE"
        rows.append(
            {
                "strategy_id": candidate["strategy_id"],
                "family": candidate["family"],
                "candidate_label": candidate["current_label"],
                "candidate_status_before": candidate["current_status"],
                "primary_role": role,
                "best_known_return": best_return if best_return is not None else "",
                "best_known_dd": best_dd if best_dd is not None else "",
                "benchmark_reference_used": benchmark_id,
                "benchmark_return": benchmark_return,
                "benchmark_dd": benchmark_dd,
                "benchmark_gate_status": gate_status,
                "gate_decision": decision,
                "rank_ready": decision == "PASS_RANK_READY_SHADOW",
                "watch_alternate": decision in {
                    "PASS_WATCH_ALTERNATE",
                    "PASS_LOW_DD_OR_DIVERSIFICATION",
                },
                "low_priority_retained": decision
                == "RETAIN_LOW_PRIORITY_UNDERPERFORMER",
                "role_candidate_only": decision == "ROLE_CANDIDATE_ONLY",
                "governance_blocked": decision == "GOVERNANCE_BLOCKED",
                "retest_later": decision == "RETEST_LATER",
                "rejected_invalid": decision == "REJECTED_INVALID",
                "retention_reason": reason,
                "main_caveats": candidate["main_blockers"],
                "OOS_status": candidate["OOS_status"],
                "WF_status": candidate["WF_status"],
                "stress_status": candidate["stress_status"],
                "concentration_status": candidate["concentration_status"],
                "PIT_status": candidate["PIT_status"],
                "cost_status": candidate["cost_status"],
                "fill_status": candidate["fill_status"],
                "overfit_risk": overfit_risk(candidate),
                "next_required_task": candidate["next_required_task"],
                "exact_next_task": candidate["exact_next_task"],
                "underperforms_current_champion": candidate["benchmark_result"]
                == "BELOW_ARENA_CHAMPION_RETURN",
                "benchmark_underperformance_deleted_candidate": False,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
            }
        )
    result = pd.DataFrame(rows)
    if list(result.columns[: len(RESULT_FIELDS)]) != RESULT_FIELDS:
        raise RuntimeError("Role-aware result required-field order mismatch.")
    return result


def candidate_input_table(registry: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "strategy_id",
        "family",
        "current_label",
        "current_status",
        "priority",
        "rank_ready",
        "currently_ranked",
        "possible_roles",
        "best_known_return",
        "best_known_dd",
        "OOS_status",
        "WF_status",
        "stress_status",
        "concentration_status",
        "PIT_status",
        "cost_status",
        "fill_status",
        "main_blockers",
        "next_required_task",
        "exact_next_task",
    ]
    out = registry[columns].copy()
    out["input_snapshot_read_only"] = True
    out["tuning_performed"] = False
    out["combination_test_performed"] = False
    return out


def readiness(results: pd.DataFrame, generated_at: str) -> pd.DataFrame:
    underperformers_retained = results[
        results["underperforms_current_champion"].map(as_bool)
        & ~results["rejected_invalid"].map(as_bool)
    ]
    return pd.DataFrame(
        [
            {
                "runner_created": True,
                "candidate_count": len(results),
                "rank_ready_count": int(results["rank_ready"].map(as_bool).sum()),
                "watch_alternate_count": int(
                    results["watch_alternate"].map(as_bool).sum()
                ),
                "low_priority_retained_count": int(
                    results["low_priority_retained"].map(as_bool).sum()
                ),
                "role_candidate_only_count": int(
                    results["role_candidate_only"].map(as_bool).sum()
                ),
                "benchmark_underperformers_retained_count": len(
                    underperformers_retained
                ),
                "governance_blocked_count": int(
                    results["governance_blocked"].map(as_bool).sum()
                ),
                "retest_later_count": int(
                    results["retest_later"].map(as_bool).sum()
                ),
                "rejected_invalid_count": int(
                    results["rejected_invalid"].map(as_bool).sum()
                ),
                "benchmark_underperformance_deletes_candidate": False,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_gate_runner_label": FINAL_LABEL,
                "exact_next_task": NEXT_TASK,
                "generated_at": generated_at,
            }
        ]
    )


def render_report(
    inventory: pd.DataFrame,
    references: pd.DataFrame,
    results: pd.DataFrame,
    rank_ready: pd.DataFrame,
    watch: pd.DataFrame,
    low_priority: pd.DataFrame,
    role_only: pd.DataFrame,
    blocked: pd.DataFrame,
    retest: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    return f"""# Meta-Arena Standalone Benchmark Gate Runner

## Executive verdict

The v0.2 read-only benchmark gate classified all {len(results)} registry
candidates without tuning or running strategy combinations.

Final label: `{FINAL_LABEL}`

Benchmark underperformance does not delete a candidate. Positive controlled
standalone evidence may remain rank-ready, WATCH, or low-priority; defensive
strategies may qualify through drawdown/stress value; and plausible supporting
roles may enter the role-only pool. Structural invalidity is the only rejection
route, and no current candidate triggered it.

## Counts

{markdown_table(ready)}

## Benchmark references

{markdown_table(references)}

## Rank-ready shadows

{markdown_table(rank_ready)}

## WATCH and defensive/diversification passes

{markdown_table(watch)}

## Low-priority retained

{markdown_table(low_priority)}

## Role-candidate only

{markdown_table(role_only)}

## Governance blocked

{markdown_table(blocked)}

Blocked candidates remain documented and receive no ranking eligibility until
their PIT, cost, fill, leakage, concentration, or hard-validation blocker is
repaired.

## Retest later

{markdown_table(retest)}

## Role-aware results

{markdown_table(results, 40)}

## Governance interpretation

- PA52 remains rank-ready and the current rank-1 champion.
- MACD/SMA200 remains rank-ready and currently unranked.
- Supertrend ST14 remains standalone rank-ready; ST7 remains low-priority.
- Supertrend's PA52 helper interaction is `RETEST_LATER`, not role-eligible,
  because completed role tests were harmful/no-op.
- Underperformers remain represented across rank-ready, WATCH, low-priority,
  role-only, blocked, reference, and retest buckets.

## Source inventory

{markdown_table(inventory)}

## Exact next task

`{NEXT_TASK}`

This next step is another specification task. It must not run tuning until a
bounded controlled-tuning contract is reviewed.

## Hard warning

**{HARD_WARNING}**
"""


def render_dossier(
    results: pd.DataFrame, references: pd.DataFrame, ready: pd.DataFrame
) -> str:
    return f"""# Meta-Arena Standalone Benchmark Gate Runner

## Verdict

`{FINAL_LABEL}`

The runner classifies existing evidence only. No strategy was tuned, combined,
promoted, or deleted for benchmark underperformance.

## Readiness

{markdown_table(ready)}

## Benchmark set

{markdown_table(references)}

## Decisions

{markdown_table(results, 40)}

## Policy

Underperformers are retained when reproducible and potentially useful.
`REJECTED_INVALID` is reserved for structural invalidity, leakage,
irreproducibility, impossible fills, or logical unusability.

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
    inventory = source_inventory(frames)
    references = benchmark_references(frames)
    input_table = candidate_input_table(registry)
    results = gate_results(registry, references)
    generated_at = datetime.now().replace(microsecond=0).isoformat()

    rank_ready = results[results["rank_ready"].map(as_bool)].copy()
    watch = results[results["watch_alternate"].map(as_bool)].copy()
    low_priority = results[results["low_priority_retained"].map(as_bool)].copy()
    role_only = results[results["role_candidate_only"].map(as_bool)].copy()
    blocked = results[results["governance_blocked"].map(as_bool)].copy()
    retest = results[results["retest_later"].map(as_bool)].copy()
    ready = readiness(results, generated_at)
    report = render_report(
        inventory,
        references,
        results,
        rank_ready,
        watch,
        low_priority,
        role_only,
        blocked,
        retest,
        ready,
    )
    dossier = render_dossier(results, references, ready)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    outputs = [
        (SOURCE_OUT, inventory),
        (INPUT_TABLE_OUT, input_table),
        (BENCHMARK_OUT, references),
        (RESULTS_OUT, results),
        (RANK_READY_OUT, rank_ready),
        (WATCH_OUT, watch),
        (LOW_PRIORITY_OUT, low_priority),
        (ROLE_ONLY_OUT, role_only),
        (BLOCKED_OUT, blocked),
        (RETEST_OUT, retest),
        (READINESS_OUT, ready),
    ]
    for path, frame in outputs:
        frame.to_csv(path, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOSSIER_OUT.write_text(dossier, encoding="utf-8")

    expected = [path for path, _ in outputs] + [REPORT_OUT]
    if len(expected) != 12 or any(
        not path.exists() or path.stat().st_size == 0 for path in expected
    ):
        raise RuntimeError("The twelve required benchmark gate artifacts were not created.")
    if len(results) != 28 or results["strategy_id"].nunique() != 28:
        raise RuntimeError("Candidate identity/count contract changed.")
    if not set(results["gate_decision"]).issubset(DECISIONS):
        raise RuntimeError("Unknown benchmark gate decision.")
    decision_flags = results[
        [
            "rank_ready",
            "watch_alternate",
            "low_priority_retained",
            "role_candidate_only",
            "governance_blocked",
            "retest_later",
            "rejected_invalid",
        ]
    ].apply(lambda column: column.map(as_bool))
    archive_rows = results["gate_decision"].eq("ARCHIVE_REFERENCE_ONLY")
    if not (decision_flags.sum(axis=1) + archive_rows.astype(int)).eq(1).all():
        raise RuntimeError("Gate outcomes are not mutually exclusive.")
    if results["benchmark_underperformance_deleted_candidate"].map(as_bool).any():
        raise RuntimeError("Benchmark underperformance unexpectedly deleted a candidate.")
    if results["rejected_invalid"].map(as_bool).any():
        raise RuntimeError("Unexpected REJECTED_INVALID outcome.")
    supertrend_role = results[
        results["strategy_id"] == "SUPERTREND_V2_PA_FILTER_INTERACTION"
    ].iloc[0]
    if supertrend_role["gate_decision"] != "RETEST_LATER":
        raise RuntimeError("Supertrend failed-role governance was not preserved.")
    for permission in [
        "promotion_eligible",
        "tiny_paper_allowed",
        "production_allowed",
        "live_router_allowed",
    ]:
        if results[permission].map(as_bool).any():
            raise RuntimeError(f"Forbidden permission enabled: {permission}")

    print(ready.to_csv(index=False).strip())
    print()
    print(results.head(40).to_csv(index=False).strip())
    print()
    print(rank_ready.to_csv(index=False).strip())
    print()
    print(low_priority.to_csv(index=False).strip())
    print()
    print(role_only.to_csv(index=False).strip())
    print()
    print(blocked.to_csv(index=False).strip())
    print()
    print(report)
    print()
    print(dossier)


if __name__ == "__main__":
    main()
