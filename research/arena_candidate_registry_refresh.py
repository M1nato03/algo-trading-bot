"""Refresh the research-only Strategy Arena candidate registry.

The refresh upgrades MACD/SMA200 after registration and formalizes a retention
policy in which benchmark underperformance changes priority rather than
deleting potentially useful standalone, sleeve, filter, exit, or regime roles.
No trading, runtime, broker, router, cache, archive, or source report is
mutated.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARENA = ROOT / "reports" / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"
EXPANSION = ARENA / "candidate_registry_expansion"
MACD_REG = ARENA / "macd_sma200_registration_recertification"
MACD_ADAPTER = ARENA / "macd_sma200_adapter"
SUPERTREND = ARENA / "supertrend_standalone_retention"
PA_MONITOR = ARENA / "price_action_breakout_52w_prospective_oos_monitor"
PA_POST = ARENA / "price_action_breakout_52w_post_sizing_recertification"
PA_ROUTER = ARENA / "price_action_breakout_52w_post_variant_router_recertification"
OUT_DIR = ARENA / "candidate_registry_refresh"

INPUTS = {
    "expanded_registry": EXPANSION / "arena_candidate_registry_expanded.csv",
    "expanded_priority": EXPANSION / "arena_candidate_priority_queue.csv",
    "expanded_readiness": EXPANSION / "arena_candidate_registry_readiness.csv",
    "macd_candidate": MACD_REG / "macd_sma200_registration_candidate_status.csv",
    "macd_summary": MACD_REG / "macd_sma200_registration_recertification_summary.csv",
    "macd_blockers": MACD_REG / "macd_sma200_registration_blocker_ledger.csv",
    "macd_adapter": MACD_ADAPTER / "macd_sma200_arena_readiness.csv",
    "supertrend_candidate": SUPERTREND / "supertrend_retention_candidate_status.csv",
    "supertrend_summary": SUPERTREND / "supertrend_retention_recertification_summary.csv",
    "pa_monitor": PA_MONITOR / "pa52_prospective_oos_monitor_readiness.csv",
    "pa_post_sizing": PA_POST / "price_action_52w_post_sizing_candidate_status.csv",
    "pa_router_status": PA_ROUTER / "price_action_52w_post_variant_router_candidate_status.csv",
    "rankings": ARENA / "strategy_arena_baseline_rankings.csv",
}

REGISTRY_OUT = OUT_DIR / "arena_candidate_registry_refreshed.csv"
PRIORITY_OUT = OUT_DIR / "arena_candidate_priority_refreshed.csv"
LOW_PRIORITY_OUT = OUT_DIR / "arena_candidate_low_priority_retention.csv"
ROLE_POOL_OUT = OUT_DIR / "arena_candidate_role_candidate_pool.csv"
UNDERPERFORMER_OUT = OUT_DIR / "arena_candidate_benchmark_underperformers.csv"
BLOCKERS_OUT = OUT_DIR / "arena_candidate_governance_blockers_refreshed.csv"
READINESS_OUT = OUT_DIR / "arena_candidate_registry_refresh_readiness.csv"
REPORT_OUT = OUT_DIR / "arena_candidate_registry_refresh_report.md"
DOSSIER_OUT = DOCS / "ARENA_CANDIDATE_REGISTRY_REFRESH.md"

FINAL_LABEL = "ARENA_CANDIDATE_REGISTRY_REFRESHED_WITH_LOW_PRIORITY_RETENTION"
NEXT_TASK = "BUILD_META_ARENA_OPTIMIZER_SPEC"
CHAMPION_ID = "PRICE_ACTION_BREAKOUT_52W"
MACD_ID = "MACD_SMA200_TREND"
HARD_WARNING = (
    "Research-only registry control. Nothing here authorizes live trading, "
    "broker execution, tiny paper, production routing, or runtime mutation."
)

REQUIRED_FIELDS = [
    "strategy_id",
    "family",
    "current_label",
    "current_status",
    "priority",
    "rank_ready",
    "currently_ranked",
    "benchmark_result",
    "benchmark_gate_status",
    "retention_reason",
    "low_priority_allowed",
    "role_candidate_allowed",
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


def select(frame: pd.DataFrame, column: str, value: str) -> dict[str, Any]:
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
        raise RuntimeError(f"Required registry refresh inputs missing or empty: {missing}")
    registry = frames["expanded_registry"]
    if len(registry) != 28 or registry["strategy_id"].nunique() != len(registry):
        raise RuntimeError("Expanded registry identity/count contract changed.")
    macd = frames["macd_candidate"].iloc[0]
    if (
        macd["strategy_id"] != MACD_ID
        or macd["candidate_status"] != "STANDALONE_SHADOW_CANDIDATE"
        or not as_bool(macd["arena_rank_eligible"])
        or as_bool(macd["currently_arena_ranked"])
    ):
        raise RuntimeError("MACD registration evidence does not support refresh.")
    supertrend = frames["supertrend_summary"].iloc[0]
    if (
        not as_bool(supertrend["standalone_retained"])
        or as_bool(supertrend["pa52_helper_allowed"])
        or as_bool(supertrend["role_candidate_eligible"])
    ):
        raise RuntimeError("Supertrend standalone-only governance mismatch.")
    pa_rank = select(frames["rankings"], "strategy_id", CHAMPION_ID)
    if str(pa_rank.get("arena_rank")) not in {"1", "1.0"}:
        raise RuntimeError("Current PA52 champion evidence is not rank 1.")


def label_map(frames: dict[str, pd.DataFrame]) -> dict[str, str]:
    labels: dict[str, str] = {}
    for row in frames["rankings"].to_dict("records"):
        label = text(row.get("final_label"))
        if label:
            labels[text(row.get("strategy_id"))] = label
    for row in frames["pa_router_status"].to_dict("records"):
        labels[text(row.get("candidate_id"))] = text(row.get("final_label"))
    labels[MACD_ID] = text(frames["macd_candidate"].iloc[0]["final_label"])
    supertrend_label = text(frames["supertrend_summary"].iloc[0]["final_label"])
    labels["SUPERTREND_V2_ST14_CAPACITY_UNLEVERED"] = supertrend_label
    labels["SUPERTREND_V2_ST7_STANDALONE"] = supertrend_label
    labels["SUPERTREND_V2_PA_FILTER_INTERACTION"] = "SUPERTREND_ROLE_TESTS_NO_HELPFUL_ROLE"
    return labels


def classify_status(strategy_id: str, old_status: str) -> str:
    if strategy_id == MACD_ID:
        return "RANK_READY_SHADOW"
    if strategy_id == "SUPERTREND_V2_ST7_STANDALONE":
        return "LOW_PRIORITY_RETAINED"
    if strategy_id == "SUPERTREND_V2_PA_FILTER_INTERACTION":
        return "LOW_PRIORITY_RETEST_LATER"
    if old_status == "PIT_BLOCKED":
        return "GOVERNANCE_BLOCKED"
    return old_status


def classify_priority(
    strategy_id: str, status: str, old_priority: str
) -> str:
    if status == "GOVERNANCE_BLOCKED":
        return "BLOCKED"
    if status == "ARCHIVE_REFERENCE_ONLY":
        return "P3"
    if strategy_id in {
        CHAMPION_ID,
        "PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF",
        "V0_8_SIMPLE_CORE",
        "V0_8_CORE_PLUS_LOWVOL_5",
    }:
        return "P0"
    if strategy_id == MACD_ID or status == "RANK_READY_SHADOW":
        return "P1"
    if status in {
        "LOW_PRIORITY_RETAINED",
        "LOW_PRIORITY_RETEST_LATER",
        "ROLE_CANDIDATE_ONLY",
        "MISSING_REPORTS",
        "FUTURE_RESEARCH",
    }:
        return "P2"
    return old_priority if old_priority in {"P0", "P1", "P2", "P3"} else "P2"


def role_allowed(strategy_id: str, status: str, roles: str) -> bool:
    if strategy_id.startswith("SUPERTREND_V2"):
        return False
    if status in {
        "GOVERNANCE_BLOCKED",
        "ARCHIVE_REFERENCE_ONLY",
    }:
        return False
    if not roles or roles in {"NONE", "BLOCKED_DIAGNOSTIC", "UPPER_BOUND_DIAGNOSTIC"}:
        return False
    role_tokens = {
        "FILTER", "OVERLAY", "HELPER", "SLEEVE", "DIVERSIFIER", "REGIME",
        "ROTATION", "CONFIRMATION", "VETO", "EXIT", "ADVISOR", "COMPLEMENT",
    }
    return any(token in roles.upper() for token in role_tokens)


def retention_reason(
    strategy_id: str,
    status: str,
    benchmark_result: str,
    roles: str,
    best_return: float | None,
    best_dd: float | None,
) -> str:
    if strategy_id == CHAMPION_ID:
        return "CURRENT_ARENA_CHAMPION_RETAINED"
    if strategy_id == MACD_ID:
        return "COSTED_STANDALONE_EDGE_WITH_LOW_DRAWDOWN_AND_PASSING_STRESS"
    if strategy_id.startswith("SUPERTREND_V2"):
        if "PA_FILTER" in strategy_id:
            return "NO_HELPFUL_PA52_ROLE; DOCUMENTED_FOR_LATER_RETEST_ONLY"
        return "STANDALONE_TREND_DIVERSIFIER_WITH_STRONG_DRAWDOWN_CONTROL"
    if status == "WATCH_ALTERNATE":
        return "USEFUL_ALTERNATE_OR_SLEEVE_DESPITE_CHAMPION_UNDERPERFORMANCE"
    if status == "RANK_READY_SHADOW":
        return "GOVERNANCE_QUALIFIED_RESEARCH_CANDIDATE"
    if status == "ARCHIVE_REFERENCE_ONLY":
        return "DIAGNOSTIC_OR_HISTORICAL_REFERENCE_RETAINED"
    if status == "GOVERNANCE_BLOCKED":
        return "IDENTITY_RETAINED_WHILE_GOVERNANCE_BLOCKERS_ARE_REPAIRED"
    if status in {"NEEDS_LEDGER_ADAPTER", "NEEDS_OOS_VALIDATION", "MISSING_REPORTS"}:
        return "PLAUSIBLE_RESEARCH_IDEA_RETAINED_PENDING_STANDARDIZED_EVIDENCE"
    if status == "FUTURE_RESEARCH":
        return "FUTURE_RESEARCH_INBOX_RETAINED"
    if best_dd is not None and best_dd > -12:
        return "LOW_DRAWDOWN_CHARACTERISTICS_RETAINED"
    if roles:
        return "POSSIBLE_ROLE_VALUE_RETAINED"
    if best_return is not None:
        return "DOCUMENTED_STANDALONE_CANDIDATE_RETAINED"
    return "CANDIDATE_IDENTITY_RETAINED_PENDING_EVIDENCE"


def build_registry(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    base = frames["expanded_registry"].copy()
    labels = label_map(frames)
    rank_map = {
        text(row.get("strategy_id")): not pd.isna(row.get("arena_rank"))
        and text(row.get("arena_rank")) != ""
        for row in frames["rankings"].to_dict("records")
    }
    champion = select(frames["rankings"], "strategy_id", CHAMPION_ID)
    benchmark_return = float(champion["net_return_fees_slippage_pct"])
    macd = frames["macd_candidate"].iloc[0].to_dict()
    pa_monitor = frames["pa_monitor"].iloc[0].to_dict()

    rows = []
    for old in base.to_dict("records"):
        strategy_id = text(old["strategy_id"])
        status = classify_status(strategy_id, text(old["current_status"]))
        priority = classify_priority(strategy_id, status, text(old["priority"]))
        best_return = number(old.get("best_known_return"))
        best_dd = number(old.get("best_known_dd"))
        oos_status = text(old.get("OOS_status"), "MISSING")
        wf_status = text(old.get("WF_status"), "MISSING")
        stress_status = text(old.get("stress_status"), "MISSING")
        concentration_status = text(old.get("concentration_status"), "UNKNOWN")
        pit_status = text(old.get("PIT_status"), "UNKNOWN")
        cost_status = text(old.get("cost_proof_status"), "MISSING")
        fill_status = text(old.get("fill_realism_status"), "MISSING")
        blockers = text(old.get("blockers"))
        roles = text(old.get("suitable_roles"))
        next_adapter = text(old.get("next_required_adapter"))
        exact_next = text(old.get("exact_next_task"))

        if strategy_id == MACD_ID:
            best_return = float(macd["net_return_fees_slippage_pct"])
            best_dd = float(macd["max_drawdown_pct"])
            oos_status = text(macd["OOS_status"])
            wf_status = text(macd["WF_status"])
            stress_status = text(macd["stress_status"])
            concentration_status = text(macd["concentration_status"])
            pit_status = "CURRENT_UNIVERSE_RESEARCH_NOT_PIT_CERTIFIED"
            cost_status = "SYMBOL_LEVEL_VERIFIED_FEES_PLUS_10BPS"
            fill_status = text(macd["fill_realism_status"])
            blockers = (
                "OOS_WATCH;WALKFORWARD_WATCH;CURRENT_UNIVERSE_PIT_CAVEAT;"
                "RANKER_REGISTRATION_PENDING;ROLE_INTERACTION_UNPROVEN"
            )
            roles = "STANDALONE_ALPHA;CONFIRMATION_FILTER;VETO_FILTER;EXIT_OVERLAY;REGIME_HELPER"
            next_adapter = "REGISTRY_AND_RANKER_INTEGRATION"
            exact_next = NEXT_TASK
        elif strategy_id == CHAMPION_ID:
            blockers = (
                blockers
                + f";PROSPECTIVE_SAMPLE_{text(pa_monitor.get('sample_status'))};"
                + "POST_FREEZE_SAMPLE_ACCUMULATION_PENDING"
            ).strip(";")
            exact_next = text(pa_monitor.get("exact_next_task"), exact_next)
        elif strategy_id == "PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF":
            exact_next = "ACCUMULATE_POST_FREEZE_PA52_PRIMARY_AND_ROUTER_C_SAMPLE"
        elif strategy_id in {
            "SUPERTREND_V2_ST14_CAPACITY_UNLEVERED",
            "SUPERTREND_V2_ST7_STANDALONE",
        }:
            roles = "STANDALONE_TREND;DIVERSIFIER"
            next_adapter = "ARENA_REGISTRY_AND_RANKER_INTEGRATION"
            exact_next = NEXT_TASK
        elif strategy_id == "SUPERTREND_V2_PA_FILTER_INTERACTION":
            blockers = "ROLE_TESTS_NO_HELPFUL_ROLE;EXIT_OVERLAY_HARMFUL;OTHER_ROLES_NO_OP"
            roles = "NONE"
            next_adapter = "NONE_UNTIL_NEW_NON_PA52_HYPOTHESIS"
            exact_next = "RETEST_ONLY_IF_NEW_CAUSAL_ROLE_HYPOTHESIS"

        if strategy_id == CHAMPION_ID:
            benchmark_result = "CURRENT_ARENA_CHAMPION"
            benchmark_gate = "PASS_CHAMPION"
        elif best_return is None:
            benchmark_result = "MISSING_COMPARABLE_RETURN"
            benchmark_gate = "RETAIN_PENDING_EVIDENCE"
        elif status == "ARCHIVE_REFERENCE_ONLY":
            benchmark_result = (
                "BELOW_ARENA_CHAMPION_RETURN"
                if best_return < benchmark_return
                else "NOT_DEPLOYABLE_COMPARISON"
            )
            benchmark_gate = "REFERENCE_ONLY_NOT_DELETION"
        elif best_return >= benchmark_return:
            benchmark_result = "MEETS_OR_BEATS_ARENA_CHAMPION_RETURN"
            benchmark_gate = "PASS_RETURN_GATE_SUBJECT_TO_GOVERNANCE"
        else:
            benchmark_result = "BELOW_ARENA_CHAMPION_RETURN"
            benchmark_gate = "RETAIN_GOVERNANCE_AND_ROLE_LED"

        rank_ready = status == "RANK_READY_SHADOW"
        role_candidate = role_allowed(strategy_id, status, roles)
        low_priority = status in {
            "LOW_PRIORITY_RETAINED",
            "LOW_PRIORITY_RETEST_LATER",
            "ROLE_CANDIDATE_ONLY",
            "NEEDS_LEDGER_ADAPTER",
            "NEEDS_OOS_VALIDATION",
            "MISSING_REPORTS",
            "FUTURE_RESEARCH",
        } or (
            benchmark_result == "BELOW_ARENA_CHAMPION_RETURN"
            and status not in {
                "GOVERNANCE_BLOCKED",
                "ARCHIVE_REFERENCE_ONLY",
                "RANK_READY_SHADOW",
                "WATCH_ALTERNATE",
            }
        )
        rows.append(
            {
                "strategy_id": strategy_id,
                "family": text(old["family"]),
                "current_label": labels.get(strategy_id, status),
                "current_status": status,
                "priority": priority,
                "rank_ready": rank_ready,
                "currently_ranked": rank_map.get(strategy_id, False),
                "benchmark_result": benchmark_result,
                "benchmark_gate_status": benchmark_gate,
                "retention_reason": retention_reason(
                    strategy_id, status, benchmark_result, roles, best_return, best_dd
                ),
                "low_priority_allowed": low_priority,
                "role_candidate_allowed": role_candidate,
                "possible_roles": roles,
                "best_known_return": best_return if best_return is not None else "",
                "best_known_dd": best_dd if best_dd is not None else "",
                "OOS_status": oos_status,
                "WF_status": wf_status,
                "stress_status": stress_status,
                "concentration_status": concentration_status,
                "PIT_status": pit_status,
                "cost_status": cost_status,
                "fill_status": fill_status,
                "main_blockers": blockers,
                "next_required_task": next_adapter,
                "exact_next_task": exact_next,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
            }
        )
    registry = pd.DataFrame(rows)
    if list(registry.columns[: len(REQUIRED_FIELDS)]) != REQUIRED_FIELDS:
        raise RuntimeError("Refreshed registry required-field order mismatch.")
    return registry


def build_priority(registry: pd.DataFrame) -> pd.DataFrame:
    order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3, "BLOCKED": 4}
    status_order = {
        "RANK_READY_SHADOW": 0,
        "WATCH_ALTERNATE": 1,
        "LOW_PRIORITY_RETAINED": 2,
        "NEEDS_OOS_VALIDATION": 3,
        "NEEDS_LEDGER_ADAPTER": 4,
        "MISSING_REPORTS": 5,
        "FUTURE_RESEARCH": 6,
        "LOW_PRIORITY_RETEST_LATER": 7,
        "ARCHIVE_REFERENCE_ONLY": 8,
        "GOVERNANCE_BLOCKED": 9,
    }
    out = registry.copy()
    out["_priority"] = out["priority"].map(order).fillna(9)
    out["_status"] = out["current_status"].map(status_order).fillna(9)
    out = out.sort_values(
        ["_priority", "_status", "rank_ready", "best_known_return"],
        ascending=[True, True, False, False],
    ).drop(columns=["_priority", "_status"]).reset_index(drop=True)
    out.insert(0, "queue_rank", range(1, len(out) + 1))
    return out[
        [
            "queue_rank", "strategy_id", "family", "priority", "current_status",
            "rank_ready", "currently_ranked", "benchmark_result",
            "retention_reason", "possible_roles", "main_blockers", "exact_next_task",
        ]
    ]


def build_blockers(registry: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for row in registry.to_dict("records"):
        blockers = [item for item in text(row["main_blockers"]).split(";") if item]
        if not blockers:
            blockers = ["NO_EXPLICIT_BLOCKER_RECORDED"]
        for blocker in blockers:
            if row["priority"] == "BLOCKED":
                severity = "BLOCK"
            elif any(token in blocker for token in ["BLOCK", "HINDSIGHT", "NON_DEPLOYABLE"]):
                severity = "BLOCK"
            else:
                severity = "WATCH"
            rows.append(
                {
                    "strategy_id": row["strategy_id"],
                    "current_status": row["current_status"],
                    "priority": row["priority"],
                    "blocker": blocker,
                    "severity": severity,
                    "rank_blocked": not as_bool(row["rank_ready"]),
                    "promotion_blocked": True,
                    "required_task": row["exact_next_task"],
                }
            )
    return pd.DataFrame(rows)


def build_readiness(
    before: pd.DataFrame,
    registry: pd.DataFrame,
    low_priority: pd.DataFrame,
    role_pool: pd.DataFrame,
    underperformers: pd.DataFrame,
    generated_at: str,
) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "registry_refresh_created": True,
                "candidate_count_before": len(before),
                "candidate_count_after": len(registry),
                "macd_registered": bool(
                    (
                        (registry["strategy_id"] == MACD_ID)
                        & registry["current_status"].eq("RANK_READY_SHADOW")
                        & registry["rank_ready"].map(as_bool)
                    ).any()
                ),
                "low_priority_retention_count": len(low_priority),
                "role_candidate_pool_count": len(role_pool),
                "benchmark_underperformer_count": len(underperformers),
                "rank_ready_count": int(registry["rank_ready"].map(as_bool).sum()),
                "watch_count": int(
                    registry["current_status"].isin(
                        ["WATCH_ALTERNATE", "LOW_PRIORITY_RETEST_LATER"]
                    ).sum()
                ),
                "blocked_count": int(
                    registry["current_status"].eq("GOVERNANCE_BLOCKED").sum()
                ),
                "final_registry_refresh_label": FINAL_LABEL,
                "exact_next_task": NEXT_TASK,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "generated_at": generated_at,
            }
        ]
    )


def render_report(
    registry: pd.DataFrame,
    priority: pd.DataFrame,
    low_priority: pd.DataFrame,
    role_pool: pd.DataFrame,
    underperformers: pd.DataFrame,
    blockers: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    ready = readiness.iloc[0]
    macd = registry[registry["strategy_id"] == MACD_ID]
    champion = registry[registry["strategy_id"] == CHAMPION_ID]
    return f"""# Arena Candidate Registry Refresh

## Executive verdict

The registry now contains {ready['candidate_count_after']} candidates and
explicitly supports low-priority retention. Underperformance is not deletion.
Non-benchmark-beating strategies stay in the database when they remain
reproducible, governance-relevant, diagnostically useful, or plausible as
filters, exits, sleeves, diversifiers, or regime helpers.

Final label: `{FINAL_LABEL}`

## Current champion

{markdown_table(champion)}

PA52 remains the active Arena champion because the baseline ranker still places
it at rank 1. Its prospective OOS monitor is waiting for post-freeze evidence.

## MACD/SMA200 registration

{markdown_table(macd)}

MACD/SMA200 is a registered standalone shadow candidate and is rank-ready, but
it is not currently ranked. OOS/WF remain WATCH and interaction roles remain
unproven.

## Supertrend governance

Supertrend remains standalone-only. ST14 capacity evidence stays rank-ready;
ST7 is retained at low priority. Supertrend is not allowed as a PA52 helper,
and its prior PA52 interaction row is retained only as a documented retest-later
record.

## Retention philosophy

- Benchmark underperformance demotes priority; it does not erase identity.
- Strong drawdown, stress, diversification, or role value can justify retention.
- OOS/WF weakness without leakage becomes WATCH or retest-later.
- Leakage, impossible fills, and invalid data are governance blockers rather
  than silent deletion.
- `REJECTED_INVALID` is reserved for structurally invalid evidence. No current
  candidate met that deletion-level standard.

## Top 30 refreshed priority queue

{markdown_table(priority, 30)}

## Low-priority retention

{markdown_table(low_priority)}

## Role-candidate pool

{markdown_table(role_pool)}

## Benchmark underperformers

{markdown_table(underperformers)}

These rows are retained. The benchmark result is descriptive, not a deletion
gate.

## Governance blockers

{markdown_table(blockers, 50)}

## Readiness

{markdown_table(readiness)}

## Exact next task

`{NEXT_TASK}`

## Hard warning

**{HARD_WARNING}**
"""


def render_dossier(
    registry: pd.DataFrame,
    low_priority: pd.DataFrame,
    role_pool: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    macd = registry[registry["strategy_id"] == MACD_ID]
    return f"""# Arena Candidate Registry Refresh

## Verdict

`{FINAL_LABEL}`

The refreshed control registry retains every existing candidate identity and
upgrades MACD/SMA200 from `NEEDS_LEDGER_ADAPTER` to `RANK_READY_SHADOW`.

## MACD/SMA200

{markdown_table(macd)}

It is standalone-shadow and rank-ready, not currently ranked, and not approved
for promotion, tiny paper, production, or live routing.

## Low-priority retention

Underperformance is not deletion. These candidates remain available for future
standalone retests, filters, exits, sleeves, diversification, and regime work:

{markdown_table(low_priority)}

## Role-candidate pool

{markdown_table(role_pool)}

Supertrend remains standalone-only and is not a PA52 helper.

## Readiness

{markdown_table(readiness)}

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
    registry = build_registry(frames)
    generated_at = datetime.now().replace(microsecond=0).isoformat()

    priority = build_priority(registry)
    low_priority = registry[
        registry["low_priority_allowed"].map(as_bool)
    ].copy().reset_index(drop=True)
    role_pool = registry[
        registry["role_candidate_allowed"].map(as_bool)
    ].copy().reset_index(drop=True)
    underperformers = registry[
        registry["benchmark_result"].eq("BELOW_ARENA_CHAMPION_RETURN")
    ].copy().reset_index(drop=True)
    blockers = build_blockers(registry)
    readiness = build_readiness(
        frames["expanded_registry"],
        registry,
        low_priority,
        role_pool,
        underperformers,
        generated_at,
    )
    report = render_report(
        registry, priority, low_priority, role_pool, underperformers, blockers,
        readiness,
    )
    dossier = render_dossier(registry, low_priority, role_pool, readiness)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    outputs = [
        (REGISTRY_OUT, registry),
        (PRIORITY_OUT, priority),
        (LOW_PRIORITY_OUT, low_priority),
        (ROLE_POOL_OUT, role_pool),
        (UNDERPERFORMER_OUT, underperformers),
        (BLOCKERS_OUT, blockers),
        (READINESS_OUT, readiness),
    ]
    for path, frame in outputs:
        frame.to_csv(path, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOSSIER_OUT.write_text(dossier, encoding="utf-8")

    expected = [path for path, _ in outputs] + [REPORT_OUT]
    if len(expected) != 8 or any(
        not path.exists() or path.stat().st_size == 0 for path in expected
    ):
        raise RuntimeError("The eight required registry refresh artifacts were not created.")
    if len(registry) != len(frames["expanded_registry"]):
        raise RuntimeError("Candidate identity was added or deleted unexpectedly.")
    if registry["strategy_id"].nunique() != len(registry):
        raise RuntimeError("Duplicate strategy identity in refreshed registry.")
    if "REJECTED_INVALID" in set(registry["current_status"]):
        raise RuntimeError("Unexpected invalid rejection in refreshed registry.")
    macd = registry[registry["strategy_id"] == MACD_ID].iloc[0]
    if (
        macd["current_status"] != "RANK_READY_SHADOW"
        or not as_bool(macd["rank_ready"])
        or as_bool(macd["currently_ranked"])
    ):
        raise RuntimeError("MACD refresh registration assertion failed.")
    for permission in [
        "promotion_eligible", "tiny_paper_allowed", "production_allowed",
        "live_router_allowed",
    ]:
        if registry[permission].map(as_bool).any():
            raise RuntimeError(f"Forbidden permission enabled: {permission}")

    print(readiness.to_csv(index=False).strip())
    print()
    print(registry.head(30).to_csv(index=False).strip())
    print()
    print(low_priority.to_csv(index=False).strip())
    print()
    print(role_pool.to_csv(index=False).strip())
    print()
    print(underperformers.to_csv(index=False).strip())
    print()
    print(report)
    print()
    print(dossier)


if __name__ == "__main__":
    main()
