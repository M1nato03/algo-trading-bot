"""Recertify Supertrend as a standalone-only Strategy Arena shadow candidate.

This is a research-only governance script. It reads existing evidence, fails
closed when the expected evidence chain is inconsistent, and writes reports.
It does not import or call trading, broker, routing, dashboard, or runtime code.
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
ADAPTER_DIR = ARENA / "supertrend_adapter_v2"
CAPACITY_DIR = ARENA / "supertrend_v2_capacity_frontier"
ROLE_DIR = ARENA / "supertrend_role_tests"
REGISTRY_DIR = ARENA / "candidate_registry_expansion"
OUT_DIR = ARENA / "supertrend_standalone_retention"

INPUTS = {
    "adapter_readiness": ADAPTER_DIR / "supertrend_v2_arena_readiness.csv",
    "adapter_performance": ADAPTER_DIR / "supertrend_v2_performance_summary.csv",
    "adapter_role_profile": ADAPTER_DIR / "supertrend_v2_role_profile.csv",
    "capacity_readiness": CAPACITY_DIR / "supertrend_capacity_readiness.csv",
    "capacity_champions": CAPACITY_DIR / "supertrend_capacity_champion_candidates.csv",
    "role_readiness": ROLE_DIR / "supertrend_role_readiness.csv",
    "role_scorecard": ROLE_DIR / "supertrend_role_scorecard.csv",
    "arena_registry": REGISTRY_DIR / "arena_candidate_registry_expanded.csv",
    "arena_priority_queue": REGISTRY_DIR / "arena_candidate_priority_queue.csv",
    "arena_rankings": ARENA / "strategy_arena_baseline_rankings.csv",
}

SOURCE_OUT = OUT_DIR / "supertrend_retention_source_inventory.csv"
EVIDENCE_OUT = OUT_DIR / "supertrend_retention_evidence_ledger.csv"
BLOCKER_OUT = OUT_DIR / "supertrend_retention_blocker_ledger.csv"
CANDIDATE_OUT = OUT_DIR / "supertrend_retention_candidate_status.csv"
SUMMARY_OUT = OUT_DIR / "supertrend_retention_recertification_summary.csv"
REPORT_OUT = OUT_DIR / "supertrend_retention_report.md"
DOSSIER_OUT = DOCS / "SUPERTREND_STANDALONE_RETENTION_RECERTIFICATION.md"

FINAL_LABEL = "SUPERTREND_RETAINED_STANDALONE_SHADOW_CANDIDATE_NO_PA52_ROLE"
NEXT_TASK = "BUILD_NEXT_STRATEGY_ADAPTER_MACD_SMA200"
HARD_WARNING = (
    "Research-only. This does not authorize live trading, broker execution, "
    "tiny paper, production routing, or runtime mutation."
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


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def as_float(value: Any) -> float:
    return float(value)


def select(frame: pd.DataFrame, column: str, value: str) -> dict[str, Any]:
    if frame.empty or column not in frame.columns:
        return {}
    rows = frame[frame[column].astype(str) == value]
    return rows.iloc[0].to_dict() if not rows.empty else {}


def markdown_table(frame: pd.DataFrame, max_rows: int = 100) -> str:
    if frame.empty:
        return "_No rows._"
    view = frame.head(max_rows).fillna("")
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        values = [str(row[column]).replace("|", "/").replace("\n", " ") for column in view.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    purpose = {
        "adapter_readiness": "Standalone winner, validation status, and governance permissions.",
        "adapter_performance": "ST_7_3 standalone performance and cost-aware metrics.",
        "adapter_role_profile": "Pre-test role hypotheses retained as historical context only.",
        "capacity_readiness": "Unlevered capacity winner and leverage quarantine.",
        "capacity_champions": "ST_14_3 deployable-unlevered capacity metrics.",
        "role_readiness": "Final role-test verdict and PA52 helper decision.",
        "role_scorecard": "Exit/filter/veto/sizing role-level evidence.",
        "arena_registry": "Current candidate eligibility and backlog status.",
        "arena_priority_queue": "Governed next-task ordering.",
        "arena_rankings": "Current Arena rankings and legacy Supertrend registration state.",
    }
    rows = []
    for source_name, path in INPUTS.items():
        frame = frames[source_name]
        rows.append(
            {
                "source_name": source_name,
                "source_path": rel(path),
                "exists": path.exists(),
                "row_count": len(frame),
                "usable": bool(path.exists() and not frame.empty),
                "required": True,
                "purpose": purpose[source_name],
            }
        )
    return pd.DataFrame(rows)


def validate(
    frames: dict[str, pd.DataFrame], inventory: pd.DataFrame
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    if not inventory["usable"].all():
        missing = inventory.loc[~inventory["usable"], "source_name"].tolist()
        raise RuntimeError(f"Required evidence is missing or empty: {missing}")

    adapter = frames["adapter_readiness"].iloc[0].to_dict()
    capacity = frames["capacity_readiness"].iloc[0].to_dict()
    role = frames["role_readiness"].iloc[0].to_dict()
    st7 = select(frames["adapter_performance"], "variant_id", "ST_7_3")
    if st7 and st7.get("fill_scenario") != "NEXT_CLOSE":
        rows = frames["adapter_performance"]
        rows = rows[
            (rows["variant_id"].astype(str) == "ST_7_3")
            & (rows["fill_scenario"].astype(str) == "NEXT_CLOSE")
        ]
        st7 = rows.iloc[0].to_dict() if not rows.empty else {}
    st14 = select(
        frames["capacity_champions"],
        "capacity_variant_id",
        "ST_14_3__C_CAP20L_MAX40_50K",
    )

    exit_rows = frames["role_scorecard"][
        frames["role_scorecard"]["role_id"].astype(str) == "EXIT_OVERLAY"
    ]
    no_op_rows = frames["role_scorecard"][
        frames["role_scorecard"]["role_id"].astype(str).isin(
            ["CONFIRMATION_FILTER", "VETO_FILTER", "SIZING_HELPER"]
        )
    ]
    registry_st14 = select(
        frames["arena_registry"], "strategy_id", "SUPERTREND_V2_ST14_CAPACITY_UNLEVERED"
    )
    macd_queue = select(frames["arena_priority_queue"], "strategy_id", "MACD_SMA200_TREND")
    pa52_rank = select(frames["arena_rankings"], "strategy_id", "PRICE_ACTION_BREAKOUT_52W")

    checks = {
        "adapter_label": adapter.get("final_supertrend_v2_label")
        == "SUPERTREND_V2_STANDALONE_SHADOW_CANDIDATE",
        "adapter_identity": adapter.get("best_standalone_variant") == "ST_7_3 / NEXT_CLOSE",
        "adapter_metrics": round(as_float(adapter.get("best_standalone_net_return_fees_slippage_pct")), 4)
        == 187.7167
        and round(as_float(adapter.get("best_standalone_max_drawdown_pct")), 4) == -8.6276,
        "adapter_rank_eligible": as_bool(adapter.get("standalone_arena_rank_eligible")),
        "adapter_permissions_blocked": not any(
            as_bool(adapter.get(column))
            for column in [
                "promotion_eligible",
                "tiny_paper_allowed",
                "production_allowed",
                "live_router_allowed",
            ]
        ),
        "st7_performance_row": bool(st7)
        and st7.get("fill_scenario") == "NEXT_CLOSE"
        and st7.get("oos_status") == "WATCH"
        and st7.get("walkforward_status") == "WATCH"
        and st7.get("stress_status") == "PASS",
        "capacity_label": capacity.get("final_capacity_label")
        == "SUPERTREND_V2_CAPACITY_FRONTIER_UNLEVERED_SHADOW_CANDIDATE",
        "capacity_identity": capacity.get("best_unlevered_candidate")
        == "ST_14_3__C_CAP20L_MAX40_50K",
        "capacity_rank_eligible": as_bool(capacity.get("arena_rank_eligible")),
        "capacity_leverage_quarantined": as_bool(
            capacity.get("leverage_diagnostic_not_deployable")
        ),
        "st14_capacity_row": bool(st14)
        and as_bool(st14.get("deployable_unlevered"))
        and not as_bool(st14.get("leverage_diagnostic"))
        and st14.get("oos_status") == "PASS"
        and st14.get("walkforward_status") == "PASS"
        and st14.get("stress_status") == "PASS",
        "role_label": role.get("final_role_label") == "SUPERTREND_ROLE_TESTS_NO_HELPFUL_ROLE",
        "role_rejected": role.get("best_role_status") == "HARMFUL"
        and not as_bool(role.get("did_supertrend_help_primary_candidate"))
        and not as_bool(role.get("role_candidate_eligible")),
        "exit_overlays_harmful": len(exit_rows) == 2
        and set(exit_rows["role_status"].astype(str)) == {"HARMFUL"}
        and set(exit_rows["OOS_status"].astype(str)) == {"BLOCK"}
        and set(exit_rows["walkforward_status"].astype(str)) == {"BLOCK"},
        "other_roles_no_op": len(no_op_rows) == 6
        and set(no_op_rows["role_status"].astype(str)) == {"NO_OP"}
        and no_op_rows["no_op"].map(as_bool).all(),
        "registry_st14_rank_ready": registry_st14.get("current_status") == "RANK_READY_SHADOW"
        and as_bool(registry_st14.get("arena_rank_eligible")),
        "macd_is_p1_adapter_backlog": macd_queue.get("priority") == "P1"
        and macd_queue.get("current_status") == "NEEDS_LEDGER_ADAPTER",
        "pa52_rank_one_unchanged": str(pa52_rank.get("arena_rank")) in {"1", "1.0"},
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(f"Supertrend retention recertification failed closed: {failed}")
    return adapter, capacity, role, st14


def build_evidence(
    frames: dict[str, pd.DataFrame],
    adapter: dict[str, Any],
    capacity: dict[str, Any],
    role: dict[str, Any],
    st14: dict[str, Any],
) -> pd.DataFrame:
    exit_best = frames["role_scorecard"].sort_values("rank").iloc[0].to_dict()
    legacy_ranker = select(frames["arena_rankings"], "strategy_id", "SUPER_TREND_RESEARCH")
    registry_st14 = select(
        frames["arena_registry"], "strategy_id", "SUPERTREND_V2_ST14_CAPACITY_UNLEVERED"
    )
    return pd.DataFrame(
        [
            {
                "evidence_id": "ST7_STANDALONE",
                "decision": "RETAIN_STANDALONE_SHADOW",
                "status": "WATCH",
                "evidence": (
                    f"ST_7_3 / NEXT_CLOSE net={adapter['best_standalone_net_return_fees_slippage_pct']}%, "
                    f"DD={adapter['best_standalone_max_drawdown_pct']}%, "
                    f"OOS={adapter['oos_status']}, WF={adapter['walkforward_status']}, "
                    f"stress={adapter['stress_status']}, fill={adapter['fill_realism_status']}."
                ),
                "source_path": rel(INPUTS["adapter_readiness"]),
                "governance_effect": "Retain standalone family; do not promote.",
            },
            {
                "evidence_id": "ST14_UNLEVERED_CAPACITY",
                "decision": "RETAIN_CAPACITY_PROFILE",
                "status": "PASS",
                "evidence": (
                    f"{capacity['best_unlevered_candidate']} net={capacity['best_unlevered_net_return_fees_slippage_pct']}%, "
                    f"DD={capacity['best_unlevered_max_drawdown_pct']}%, capital={st14['research_capital']}, "
                    f"positions={st14['max_positions_rule']}, OOS/WF/stress="
                    f"{st14['oos_status']}/{st14['walkforward_status']}/{st14['stress_status']}."
                ),
                "source_path": rel(INPUTS["capacity_champions"]),
                "governance_effect": "Use as unlevered capacity reference; leverage remains diagnostic-only.",
            },
            {
                "evidence_id": "PA52_EXIT_OVERLAY",
                "decision": "BLOCK_ROLE",
                "status": "HARMFUL",
                "evidence": (
                    f"Best tested role={role['best_role']}; return={exit_best['net_return_fees_slippage_pct']}%, "
                    f"DD={exit_best['max_drawdown_pct']}%, preservation={exit_best['return_preservation_pct']}%, "
                    f"OOS/WF={exit_best['OOS_status']}/{exit_best['walkforward_status']}."
                ),
                "source_path": rel(INPUTS["role_scorecard"]),
                "governance_effect": "Do not use Supertrend to exit PA52 positions.",
            },
            {
                "evidence_id": "PA52_FILTER_VETO_SIZING",
                "decision": "BLOCK_ROLE",
                "status": "NO_OP",
                "evidence": "Confirmation, veto, and sizing-helper tests altered zero trades for ST_7_3 and ST_14_3.",
                "source_path": rel(INPUTS["role_scorecard"]),
                "governance_effect": "No PA52 confirmation, veto, or sizing role is eligible.",
            },
            {
                "evidence_id": "ARENA_ELIGIBILITY",
                "decision": "ELIGIBLE_UNRANKED",
                "status": "REGISTRATION_PENDING",
                "evidence": (
                    f"Expanded registry={registry_st14.get('current_status')} / eligible="
                    f"{registry_st14.get('arena_rank_eligible')}; legacy ranker="
                    f"{legacy_ranker.get('tier')} / {legacy_ranker.get('cost_proof_level')}."
                ),
                "source_path": f"{rel(INPUTS['arena_registry'])};{rel(INPUTS['arena_rankings'])}",
                "governance_effect": "Retain rank eligibility; do not claim an Arena rank until ranker registration is updated.",
            },
            {
                "evidence_id": "GOVERNANCE_PERMISSIONS",
                "decision": "BLOCK_DEPLOYMENT",
                "status": "PASS",
                "evidence": "Promotion, tiny paper, production, and live-router permissions remain false.",
                "source_path": f"{rel(INPUTS['adapter_readiness'])};{rel(INPUTS['capacity_readiness'])};{rel(INPUTS['role_readiness'])}",
                "governance_effect": "Research shadow only.",
            },
        ]
    )


def build_blockers() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "blocker_id": "ST7_OOS_WATCH",
                "scope": "STANDALONE_ST7",
                "severity": "WATCH",
                "blocks": "PROMOTION",
                "detail": "ST_7_3 standalone OOS status remains WATCH.",
                "required_resolution": "Fresh untouched OOS evidence.",
            },
            {
                "blocker_id": "ST7_WALKFORWARD_WATCH",
                "scope": "STANDALONE_ST7",
                "severity": "WATCH",
                "blocks": "PROMOTION",
                "detail": "ST_7_3 standalone walk-forward status remains WATCH.",
                "required_resolution": "Additional stable walk-forward windows without parameter tuning.",
            },
            {
                "blocker_id": "CURRENT_UNIVERSE_PIT_CAVEAT",
                "scope": "STANDALONE_FAMILY",
                "severity": "WATCH",
                "blocks": "PROMOTION",
                "detail": "Capacity evidence carries a current-universe point-in-time caveat.",
                "required_resolution": "Point-in-time universe certification.",
            },
            {
                "blocker_id": "PA52_EXIT_OVERLAY_HARMFUL",
                "scope": "PA52_HELPER",
                "severity": "BLOCK",
                "blocks": "ROLE_CANDIDATE",
                "detail": "ST_14_3 exit overlay preserved only 18.5223% of base return and failed OOS/WF.",
                "required_resolution": "None in this contract; tested role is rejected.",
            },
            {
                "blocker_id": "PA52_OTHER_ROLES_NO_OP",
                "scope": "PA52_HELPER",
                "severity": "BLOCK",
                "blocks": "ROLE_CANDIDATE",
                "detail": "Confirmation, veto, and sizing roles made no causal trade changes.",
                "required_resolution": "None in this contract; no role evidence exists.",
            },
            {
                "blocker_id": "BASELINE_RANKER_REGISTRATION_PENDING",
                "scope": "ARENA_REGISTRATION",
                "severity": "WATCH",
                "blocks": "CURRENT_ARENA_RANK",
                "detail": "Expanded registry is rank-ready, but the baseline ranker retains a legacy needs-adapter row.",
                "required_resolution": "Future ranker integration task; this recertification does not mutate the ranker.",
            },
            {
                "blocker_id": "DEPLOYMENT_AUTHORIZATION_ABSENT",
                "scope": "ALL_SUPERTREND_USES",
                "severity": "BLOCK",
                "blocks": "PROMOTION_TINY_PAPER_PRODUCTION_LIVE",
                "detail": "No evidence source authorizes deployment.",
                "required_resolution": "Separate governed authorization after all evidence gates pass.",
            },
        ]
    )


def build_candidate_status(
    adapter: dict[str, Any], capacity: dict[str, Any], st14: dict[str, Any], generated_at: str
) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "candidate_id": "SUPERTREND_V2_STANDALONE_FAMILY",
                "current_status": "RANK_READY_SHADOW",
                "retained_role": "STANDALONE_SHADOW_ONLY",
                "primary_standalone_variant": "ST_7_3 / NEXT_CLOSE",
                "primary_net_return_pct": adapter["best_standalone_net_return_fees_slippage_pct"],
                "primary_max_drawdown_pct": adapter["best_standalone_max_drawdown_pct"],
                "primary_oos_status": adapter["oos_status"],
                "primary_walkforward_status": adapter["walkforward_status"],
                "capacity_reference_variant": capacity["best_unlevered_candidate"],
                "capacity_reference_net_return_pct": capacity[
                    "best_unlevered_net_return_fees_slippage_pct"
                ],
                "capacity_reference_max_drawdown_pct": capacity[
                    "best_unlevered_max_drawdown_pct"
                ],
                "capacity_reference_oos_status": st14["oos_status"],
                "capacity_reference_walkforward_status": st14["walkforward_status"],
                "standalone_retained": True,
                "role_candidate_eligible": False,
                "pa52_helper_allowed": False,
                "arena_rank_eligible": True,
                "currently_arena_ranked": False,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_label": FINAL_LABEL,
                "exact_next_task": NEXT_TASK,
                "generated_at": generated_at,
            }
        ]
    )


def build_summary(generated_at: str) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "recertification_created": True,
                "standalone_retained": True,
                "retained_role": "STANDALONE_SHADOW_ONLY",
                "st7_standalone_status": "WATCH",
                "st14_capacity_status": "PASS",
                "role_candidate_eligible": False,
                "pa52_exit_overlay_allowed": False,
                "pa52_confirmation_filter_allowed": False,
                "pa52_veto_filter_allowed": False,
                "pa52_sizing_helper_allowed": False,
                "pa52_helper_allowed": False,
                "arena_rank_eligible": True,
                "currently_arena_ranked": False,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_label": FINAL_LABEL,
                "exact_next_task": NEXT_TASK,
                "hard_warning": HARD_WARNING,
                "generated_at": generated_at,
            }
        ]
    )


def render_report(
    inventory: pd.DataFrame,
    evidence: pd.DataFrame,
    blockers: pd.DataFrame,
    candidate: pd.DataFrame,
    summary: pd.DataFrame,
) -> str:
    return f"""# Supertrend Standalone Retention Recertification

## Executive verdict

Supertrend is retained as a **standalone shadow candidate only**. The ST_7_3 /
NEXT_CLOSE result remains the best standalone headline, while the ST_14_3
₹20L/40-position configuration remains the preferred unlevered capacity
reference. Standalone Arena rank eligibility is retained, but no current Arena
rank is claimed because the baseline ranker still has a legacy registration
row.

Supertrend is not allowed as a PA52 exit, confirmation, veto, or sizing helper.
The exit overlay was harmful; the other tested roles were no-ops.

Final label: `{FINAL_LABEL}`

## Candidate status

{markdown_table(candidate)}

## Evidence ledger

{markdown_table(evidence)}

## Blocker ledger

{markdown_table(blockers)}

## Source inventory

{markdown_table(inventory)}

## Governance interpretation

- ST_7_3 / NEXT_CLOSE: retained standalone shadow evidence; OOS and
  walk-forward remain WATCH.
- ST_14_3 unlevered capacity: retained capacity profile; OOS/WF/stress PASS.
- Leverage diagnostic: non-deployable and excluded from the retained decision.
- PA52 exit overlay: blocked as harmful.
- PA52 confirmation, veto, and sizing roles: blocked because they were no-ops.
- Arena eligibility is not equivalent to a current rank or deployment approval.

## What to build next

`{NEXT_TASK}`

This moves to the P1 MACD/SMA200 ledger-adapter backlog after closing the
Supertrend role question. It does not alter Supertrend, PA52, or Arena rankings.

## Summary

{markdown_table(summary)}

## Safety

**{HARD_WARNING}**
"""


def render_dossier(candidate: pd.DataFrame, blockers: pd.DataFrame) -> str:
    return f"""# Supertrend Standalone Retention Recertification

## Verdict

Retain Supertrend as `STANDALONE_SHADOW_ONLY`. The standalone family remains
Arena rank eligible, but it is not currently assigned an Arena rank.

Final label: `{FINAL_LABEL}`

## Retained evidence

- ST_7_3 / NEXT_CLOSE: 187.7167% net return, -8.6276% max drawdown,
  OOS/WF WATCH/WATCH, stress/fill realism PASS/PASS.
- ST_14_3 at ₹20L and 40 positions: 163.5789% net return, -9.2015% max
  drawdown, OOS/WF/stress PASS/PASS/PASS.
- The leveraged capacity result remains diagnostic-only and non-deployable.

## PA52 role decision

`pa52_helper_allowed=False`.

- EXIT_OVERLAY / ST_14_3 was harmful: 35.6681% return, -5.705% drawdown,
  18.5223% return preservation, and OOS/WF BLOCK/BLOCK.
- Confirmation, veto, and sizing-helper variants were no-ops.
- No role candidate is eligible.

## Arena governance

The expanded registry marks ST_14_3 unlevered capacity `RANK_READY_SHADOW`.
The baseline ranker still contains a legacy Supertrend needs-adapter row, so
this dossier records rank eligibility without claiming or manufacturing a
current rank. A later ranker integration may reconcile that state.

## Candidate status

{markdown_table(candidate)}

## Active blockers

{markdown_table(blockers)}

## Exact next task

`{NEXT_TASK}`

## Hard warning

**{HARD_WARNING}**
"""


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    frames = {name: read_csv(path) for name, path in INPUTS.items()}
    inventory = source_inventory(frames)
    adapter, capacity, role, st14 = validate(frames, inventory)
    generated_at = datetime.now().replace(microsecond=0).isoformat()

    evidence = build_evidence(frames, adapter, capacity, role, st14)
    blockers = build_blockers()
    candidate = build_candidate_status(adapter, capacity, st14, generated_at)
    summary = build_summary(generated_at)
    report = render_report(inventory, evidence, blockers, candidate, summary)
    dossier = render_dossier(candidate, blockers)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    inventory.to_csv(SOURCE_OUT, index=False)
    evidence.to_csv(EVIDENCE_OUT, index=False)
    blockers.to_csv(BLOCKER_OUT, index=False)
    candidate.to_csv(CANDIDATE_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOSSIER_OUT.write_text(dossier, encoding="utf-8")

    expected = [SOURCE_OUT, EVIDENCE_OUT, BLOCKER_OUT, CANDIDATE_OUT, SUMMARY_OUT, REPORT_OUT]
    if any(not path.exists() or path.stat().st_size == 0 for path in expected):
        raise RuntimeError("One or more required recertification outputs were not created.")

    status = candidate.iloc[0]
    assertions = {
        "standalone retained": as_bool(status["standalone_retained"]),
        "role candidate rejected": not as_bool(status["role_candidate_eligible"]),
        "PA52 helper rejected": not as_bool(status["pa52_helper_allowed"]),
        "Arena rank eligible": as_bool(status["arena_rank_eligible"]),
        "promotion blocked": not as_bool(status["promotion_eligible"]),
        "tiny paper blocked": not as_bool(status["tiny_paper_allowed"]),
        "production blocked": not as_bool(status["production_allowed"]),
        "live router blocked": not as_bool(status["live_router_allowed"]),
        "final label exact": status["final_label"] == FINAL_LABEL,
        "next task allowed": status["exact_next_task"]
        in {
            "BUILD_NEXT_STRATEGY_ADAPTER_MACD_SMA200",
            "BUILD_NEXT_PRICE_ACTION_VARIANT_ADAPTER",
            "BUILD_PINESCRIPT_IMPORT_ADAPTER",
            "BUILD_ARENA_DASHBOARD_NEXT_TASK_PANEL",
        },
    }
    failed = [name for name, passed in assertions.items() if not passed]
    if failed:
        raise RuntimeError(f"Generated candidate status failed validation: {failed}")

    print(summary.to_csv(index=False).strip())
    print()
    print(candidate.to_csv(index=False).strip())
    print()
    print(blockers.to_csv(index=False).strip())
    print()
    print(report)
    print()
    print(dossier)


if __name__ == "__main__":
    main()
