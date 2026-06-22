"""Research-only MACD + SMA200 Arena registration recertification.

Reads the completed adapter evidence, reconciles its symbol-level costs, and
registers the selected fixed-rule result as an eligible but unranked standalone
shadow candidate. No runtime, trading, broker, router, cache, or source report
is mutated.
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
ADAPTER_DIR = ARENA / "macd_sma200_adapter"
REGISTRY_DIR = ARENA / "candidate_registry_expansion"
OUT_DIR = ARENA / "macd_sma200_registration_recertification"

INPUTS = {
    "adapter_readiness": ADAPTER_DIR / "macd_sma200_arena_readiness.csv",
    "performance_summary": ADAPTER_DIR / "macd_sma200_performance_summary.csv",
    "trade_ledger": ADAPTER_DIR / "macd_sma200_trade_ledger.csv",
    "child_order_ledger": ADAPTER_DIR / "macd_sma200_child_order_ledger.csv",
    "oos_performance": ADAPTER_DIR / "macd_sma200_oos_performance.csv",
    "walkforward_summary": ADAPTER_DIR / "macd_sma200_walkforward_summary.csv",
    "stress_summary": ADAPTER_DIR / "macd_sma200_stress_summary.csv",
    "role_profile": ADAPTER_DIR / "macd_sma200_role_profile.csv",
    "arena_registry": REGISTRY_DIR / "arena_candidate_registry_expanded.csv",
    "arena_priority_queue": REGISTRY_DIR / "arena_candidate_priority_queue.csv",
    "arena_rankings": ARENA / "strategy_arena_baseline_rankings.csv",
    "supertrend_benchmark": (
        ARENA
        / "supertrend_standalone_retention"
        / "supertrend_retention_recertification_summary.csv"
    ),
}

SOURCE_OUT = OUT_DIR / "macd_sma200_registration_source_inventory.csv"
EVIDENCE_OUT = OUT_DIR / "macd_sma200_registration_evidence_ledger.csv"
BLOCKER_OUT = OUT_DIR / "macd_sma200_registration_blocker_ledger.csv"
CANDIDATE_OUT = OUT_DIR / "macd_sma200_registration_candidate_status.csv"
SUMMARY_OUT = OUT_DIR / "macd_sma200_registration_recertification_summary.csv"
REPORT_OUT = OUT_DIR / "macd_sma200_registration_report.md"
DOSSIER_OUT = DOCS / "MACD_SMA200_ARENA_REGISTRATION_RECERTIFICATION.md"

STRATEGY_ID = "MACD_SMA200_TREND"
EXPECTED_VARIANT = "E3_HIST_POSITIVE_STOCK_SMA200__X4_ATR_TRAILING_STOP"
EXPECTED_FILL = "NEXT_CLOSE"
FINAL_LABEL = "MACD_SMA200_REGISTERED_STANDALONE_SHADOW_CANDIDATE_WATCH"
NEXT_TASK = "BUILD_ARENA_CANDIDATE_REGISTRY_REFRESH"
HARD_WARNING = (
    "Research-only. This registration does not authorize live trading, broker "
    "execution, tiny paper, production routing, or runtime mutation."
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


def selected(
    frame: pd.DataFrame, conditions: dict[str, str]
) -> dict[str, Any]:
    if frame.empty or not set(conditions).issubset(frame.columns):
        return {}
    mask = pd.Series(True, index=frame.index)
    for column, value in conditions.items():
        mask &= frame[column].astype(str).eq(value)
    rows = frame[mask]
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
        values = [
            str(row[column]).replace("|", "/").replace("\n", " ")
            for column in view.columns
        ]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    purposes = {
        "adapter_readiness": "Adapter verdict and governance permissions.",
        "performance_summary": "Selected result and full-sample metrics.",
        "trade_ledger": "Symbol-level completed trade evidence.",
        "child_order_ledger": "Two-leg cost and slippage reconciliation.",
        "oos_performance": "Annual OOS evidence for 2022-2026 partial.",
        "walkforward_summary": "Fixed-rule annual walk-forward evidence.",
        "stress_summary": "Slippage, winner removal, year removal, fill, and concentration stress.",
        "role_profile": "Standalone and interaction-role hypotheses.",
        "arena_registry": "Pre-registration candidate state.",
        "arena_priority_queue": "Pre-registration task priority.",
        "arena_rankings": "Current Arena champion and benchmark rows.",
        "supertrend_benchmark": "Current standalone shadow benchmark governance state.",
    }
    rows = []
    for name, path in INPUTS.items():
        frame = frames[name]
        rows.append(
            {
                "source_name": name,
                "source_path": rel(path),
                "exists": path.exists(),
                "row_count": len(frame),
                "usable": bool(path.exists() and not frame.empty),
                "required": True,
                "purpose": purposes[name],
            }
        )
    return pd.DataFrame(rows)


def validate(
    frames: dict[str, pd.DataFrame], inventory: pd.DataFrame
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    if not inventory["usable"].all():
        missing = inventory.loc[~inventory["usable"], "source_name"].tolist()
        raise RuntimeError(f"Required registration evidence missing or empty: {missing}")

    ready = frames["adapter_readiness"].iloc[0].to_dict()
    perf = selected(
        frames["performance_summary"],
        {"variant_id": EXPECTED_VARIANT, "fill_scenario": EXPECTED_FILL},
    )
    role = selected(frames["role_profile"], {"role_id": "STANDALONE_ALPHA"})
    selected_trades = frames["trade_ledger"][
        (frames["trade_ledger"]["variant_id"].astype(str) == EXPECTED_VARIANT)
        & (frames["trade_ledger"]["fill_scenario"].astype(str) == EXPECTED_FILL)
    ]
    selected_orders = frames["child_order_ledger"][
        frames["child_order_ledger"]["trade_id"].isin(selected_trades["trade_id"])
    ]
    selected_oos = frames["oos_performance"][
        (frames["oos_performance"]["variant_id"].astype(str) == EXPECTED_VARIANT)
        & (frames["oos_performance"]["fill_scenario"].astype(str) == EXPECTED_FILL)
    ]
    selected_wf = frames["walkforward_summary"][
        (frames["walkforward_summary"]["variant_id"].astype(str) == EXPECTED_VARIANT)
        & (frames["walkforward_summary"]["fill_scenario"].astype(str) == EXPECTED_FILL)
    ]
    selected_stress = frames["stress_summary"][
        (frames["stress_summary"]["variant_id"].astype(str) == EXPECTED_VARIANT)
        & (
            (frames["stress_summary"]["fill_scenario"].astype(str) == EXPECTED_FILL)
            | (frames["stress_summary"]["stress_case"].astype(str) == "NEXT_OPEN_VS_NEXT_CLOSE")
        )
    ]
    registry = selected(
        frames["arena_registry"], {"strategy_id": STRATEGY_ID}
    )
    pa52 = selected(
        frames["arena_rankings"], {"strategy_id": "PRICE_ACTION_BREAKOUT_52W"}
    )

    order_counts = selected_orders.groupby("trade_id")["order_id"].count()
    checks = {
        "adapter_created": as_bool(ready.get("adapter_created")),
        "adapter_label": ready.get("final_macd_sma200_label")
        == "MACD_SMA200_STANDALONE_SHADOW_CANDIDATE",
        "selected_identity": ready.get("best_variant") == EXPECTED_VARIANT
        and ready.get("best_fill_scenario") == EXPECTED_FILL,
        "selected_metrics": round(float(ready.get("best_net_return_fees_slippage_pct")), 4)
        == 166.6085
        and round(float(ready.get("best_max_drawdown_pct")), 4) == -11.3618,
        "performance_row": bool(perf)
        and int(perf.get("trade_count", 0)) == len(selected_trades)
        and int(perf.get("order_count", 0)) == len(selected_orders),
        "costs_reconcile": len(selected_orders) == 2 * len(selected_trades)
        and selected_trades["trade_id"].nunique() == len(selected_trades)
        and selected_orders["trade_id"].nunique() == len(selected_trades)
        and order_counts.eq(2).all()
        and pd.to_numeric(
            selected_orders["total_execution_cost"], errors="coerce"
        ).notna().all()
        and pd.to_numeric(
            selected_orders["total_execution_cost"], errors="coerce"
        ).ge(0).all()
        and set(
            pd.to_numeric(selected_orders["slippage_bps"], errors="coerce")
            .dropna()
            .tolist()
        )
        == {10.0},
        "oos_not_block": ready.get("oos_status") == "WATCH"
        and len(selected_oos) == 5
        and not selected_oos["status"].astype(str).eq("BLOCK").any(),
        "wf_not_block": ready.get("walkforward_status") == "WATCH"
        and len(selected_wf) == 5
        and not selected_wf["status"].astype(str).eq("BLOCK").any(),
        "stress_pass": ready.get("stress_status") == "PASS"
        and not selected_stress["status"].astype(str).eq("BLOCK").any(),
        "concentration_pass": ready.get("concentration_status") == "PASS",
        "fill_realism_pass": ready.get("fill_realism_status") == "PASS",
        "standalone_role": role.get("role_status") == "PROMISING",
        "rank_eligible": as_bool(ready.get("standalone_arena_rank_eligible")),
        "permissions_blocked": not any(
            as_bool(ready.get(column))
            for column in [
                "promotion_eligible",
                "tiny_paper_allowed",
                "production_allowed",
                "live_router_allowed",
            ]
        ),
        "registry_is_stale_pre_adapter": registry.get("current_status")
        == "NEEDS_LEDGER_ADAPTER"
        and not as_bool(registry.get("arena_rank_eligible")),
        "pa52_remains_rank_one": str(pa52.get("arena_rank")) in {"1", "1.0"},
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(f"MACD/SMA200 registration failed closed: {failed}")
    return ready, perf, role


def evidence_ledger(
    frames: dict[str, pd.DataFrame],
    ready: dict[str, Any],
    perf: dict[str, Any],
    role: dict[str, Any],
) -> pd.DataFrame:
    oos = frames["oos_performance"]
    oos = oos[
        (oos["variant_id"].astype(str) == EXPECTED_VARIANT)
        & (oos["fill_scenario"].astype(str) == EXPECTED_FILL)
    ]
    stress = frames["stress_summary"]
    stress = stress[
        (stress["variant_id"].astype(str) == EXPECTED_VARIANT)
        & (stress["fill_scenario"].astype(str) == EXPECTED_FILL)
    ]
    trades = frames["trade_ledger"]
    trades = trades[
        (trades["variant_id"].astype(str) == EXPECTED_VARIANT)
        & (trades["fill_scenario"].astype(str) == EXPECTED_FILL)
    ]
    orders = frames["child_order_ledger"]
    orders = orders[orders["trade_id"].isin(trades["trade_id"])]
    oos_detail = "; ".join(
        f"{row.window_id}={row.net_return_fees_slippage_pct}%/{row.status}"
        for row in oos.itertuples()
    )
    stress_detail = "; ".join(
        f"{row.stress_case}={row.net_return_fees_slippage_pct}%/{row.status}"
        for row in stress.itertuples()
        if str(row.stress_case) in {
            "SLIPPAGE_50BPS",
            "REMOVE_TOP_5_WINNING_TRADES",
            "REMOVE_BEST_YEAR",
            "SYMBOL_CONCENTRATION",
        }
    )
    return pd.DataFrame(
        [
            {
                "evidence_id": "ADAPTER_VERDICT",
                "status": "PASS_REGISTER",
                "evidence": (
                    f"label={ready['final_macd_sma200_label']}; "
                    f"rank_eligible={ready['standalone_arena_rank_eligible']}."
                ),
                "source_path": rel(INPUTS["adapter_readiness"]),
                "governance_effect": "Register standalone shadow candidate.",
            },
            {
                "evidence_id": "SELECTED_PERFORMANCE",
                "status": "PASS",
                "evidence": (
                    f"net={perf['net_return_fees_slippage_pct']}%; "
                    f"DD={perf['max_drawdown_pct']}%; CAGR={perf['CAGR']}%; "
                    f"trades={perf['trade_count']}; score={perf['return_drawdown_score']}."
                ),
                "source_path": rel(INPUTS["performance_summary"]),
                "governance_effect": "Supports research ranking eligibility.",
            },
            {
                "evidence_id": "SYMBOL_LEVEL_COST_RECONCILIATION",
                "status": "PASS",
                "evidence": (
                    f"{len(trades)} trades reconcile to {len(orders)} child orders; "
                    "two orders per trade; verified fees plus 10 bps slippage."
                ),
                "source_path": f"{rel(INPUTS['trade_ledger'])};{rel(INPUTS['child_order_ledger'])}",
                "governance_effect": "Closes prior ledger and cost-proof blocker.",
            },
            {
                "evidence_id": "OOS_WINDOWS",
                "status": "WATCH",
                "evidence": oos_detail,
                "source_path": rel(INPUTS["oos_performance"]),
                "governance_effect": "Allow shadow registration; block promotion.",
            },
            {
                "evidence_id": "WALKFORWARD",
                "status": "WATCH",
                "evidence": "Five fixed-rule annual windows; aggregate status WATCH and none BLOCK.",
                "source_path": rel(INPUTS["walkforward_summary"]),
                "governance_effect": "Allow shadow registration; retain stability caveat.",
            },
            {
                "evidence_id": "STRESS_AND_CONCENTRATION",
                "status": "PASS",
                "evidence": stress_detail,
                "source_path": rel(INPUTS["stress_summary"]),
                "governance_effect": "Supports standalone shadow eligibility.",
            },
            {
                "evidence_id": "ROLE_PROFILE",
                "status": "PROMISING",
                "evidence": (
                    f"best_role={role['role_id']}; score={role['role_score_0_to_100']}; "
                    "role evidence is hypothesis-only."
                ),
                "source_path": rel(INPUTS["role_profile"]),
                "governance_effect": "Register standalone role only; do not enable interactions.",
            },
            {
                "evidence_id": "ARENA_BENCHMARK",
                "status": "REFERENCE_ONLY",
                "evidence": "PA52 remains Arena rank 1; MACD registration does not alter existing ranks.",
                "source_path": rel(INPUTS["arena_rankings"]),
                "governance_effect": "MACD is eligible but remains unranked pending registry/ranker refresh.",
            },
        ]
    )


def blocker_ledger() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "blocker_id": "OOS_WATCH",
                "scope": "MACD_STANDALONE",
                "severity": "WATCH",
                "blocks": "PROMOTION",
                "detail": "Aggregate OOS is WATCH; 2022 returned -2.4075%.",
                "required_resolution": "Additional untouched OOS evidence without rule changes.",
            },
            {
                "blocker_id": "WALKFORWARD_WATCH",
                "scope": "MACD_STANDALONE",
                "severity": "WATCH",
                "blocks": "PROMOTION",
                "detail": "Fixed-rule walk-forward aggregate remains WATCH.",
                "required_resolution": "More stable forward windows without parameter tuning.",
            },
            {
                "blocker_id": "CURRENT_UNIVERSE_PIT_CAVEAT",
                "scope": "DATA_GOVERNANCE",
                "severity": "WATCH",
                "blocks": "PROMOTION",
                "detail": "Available-universe OHLCV is validated but membership is not PIT-certified.",
                "required_resolution": "Point-in-time universe and corporate-action certification.",
            },
            {
                "blocker_id": "REGISTRY_REFRESH_PENDING",
                "scope": "ARENA_REGISTRATION",
                "severity": "WATCH",
                "blocks": "CURRENT_ARENA_RANK",
                "detail": "The existing registry still records the pre-adapter NEEDS_LEDGER_ADAPTER state.",
                "required_resolution": NEXT_TASK,
            },
            {
                "blocker_id": "RANKER_REGISTRATION_PENDING",
                "scope": "ARENA_RANKER",
                "severity": "WATCH",
                "blocks": "CURRENT_ARENA_RANK",
                "detail": "MACD/SMA200 is not yet represented in baseline ranker outputs.",
                "required_resolution": "Consume the refreshed registry through a governed ranker update.",
            },
            {
                "blocker_id": "ROLE_INTERACTION_UNPROVEN",
                "scope": "NON_STANDALONE_ROLES",
                "severity": "BLOCK",
                "blocks": "CONFIRMATION_VETO_EXIT_REGIME_USE",
                "detail": "Role profile scores are hypotheses, not causal combination tests.",
                "required_resolution": "Separate role-test contract if prioritized.",
            },
            {
                "blocker_id": "DEPLOYMENT_AUTHORIZATION_ABSENT",
                "scope": "ALL_MACD_USES",
                "severity": "BLOCK",
                "blocks": "PROMOTION_TINY_PAPER_PRODUCTION_LIVE",
                "detail": "No evidence grants deployment authority.",
                "required_resolution": "Separate governed authorization after all blockers clear.",
            },
        ]
    )


def candidate_status(
    ready: dict[str, Any], role: dict[str, Any], generated_at: str
) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "strategy_id": STRATEGY_ID,
                "candidate_status": "STANDALONE_SHADOW_CANDIDATE",
                "best_variant": ready["best_variant"],
                "best_fill_scenario": ready["best_fill_scenario"],
                "net_return_fees_slippage_pct": ready[
                    "best_net_return_fees_slippage_pct"
                ],
                "max_drawdown_pct": ready["best_max_drawdown_pct"],
                "OOS_status": ready["oos_status"],
                "WF_status": ready["walkforward_status"],
                "stress_status": ready["stress_status"],
                "concentration_status": ready["concentration_status"],
                "fill_realism_status": ready["fill_realism_status"],
                "best_role": role["role_id"],
                "best_role_status": role["role_status"],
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


def recertification_summary(generated_at: str) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "recertification_created": True,
                "strategy_id": STRATEGY_ID,
                "registration_decision": "REGISTER_STANDALONE_SHADOW_CANDIDATE",
                "costs_reconciled": True,
                "oos_status": "WATCH",
                "walkforward_status": "WATCH",
                "stress_status": "PASS",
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
    return f"""# MACD + SMA200 Arena Registration Recertification

## Executive verdict

Register `{STRATEGY_ID}` as an eligible, unranked
`STANDALONE_SHADOW_CANDIDATE`.

The selected fixed-rule result is `{EXPECTED_VARIANT} / {EXPECTED_FILL}` with
166.6085% net return and -11.3618% maximum drawdown. Symbol-level costs
reconcile, stress/concentration/fill realism pass, and OOS/WF remain WATCH
rather than BLOCK.

Final label: `{FINAL_LABEL}`

## Candidate status

{markdown_table(candidate)}

## Evidence ledger

{markdown_table(evidence)}

## Blocker ledger

{markdown_table(blockers)}

## Arena interpretation

- Registration grants research ranking eligibility, not a current Arena rank.
- PA52 remains Arena rank 1; no existing ranking is changed.
- The registry still contains the pre-adapter `NEEDS_LEDGER_ADAPTER` state.
- The standalone role is registered; confirmation, veto, exit, and regime
  helper roles remain unproven.
- OOS and walk-forward WATCH caveats prevent promotion.

## Source inventory

{markdown_table(inventory)}

## Exact next task

`{NEXT_TASK}`

Refresh the research control registry from this recertification evidence before
any ranker integration. Do not hand-edit generated source reports.

## Summary

{markdown_table(summary)}

## Hard warning

**{HARD_WARNING}**
"""


def render_dossier(
    candidate: pd.DataFrame, evidence: pd.DataFrame, blockers: pd.DataFrame
) -> str:
    return f"""# MACD + SMA200 Arena Registration Recertification

## Verdict

`{FINAL_LABEL}`

MACD + SMA200 is registered as an eligible, currently unranked standalone
shadow candidate. It is not promoted and receives no tiny-paper, production,
or live authorization.

## Selected candidate

{markdown_table(candidate)}

## Why registration is supported

{markdown_table(evidence)}

## Caveats and blockers

{markdown_table(blockers)}

The principal research caveats are OOS WATCH, walk-forward WATCH, the
current-universe PIT limitation, and pending registry/ranker integration.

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
    ready, perf, role = validate(frames, inventory)
    generated_at = datetime.now().replace(microsecond=0).isoformat()

    evidence = evidence_ledger(frames, ready, perf, role)
    blockers = blocker_ledger()
    candidate = candidate_status(ready, role, generated_at)
    summary = recertification_summary(generated_at)
    report = render_report(inventory, evidence, blockers, candidate, summary)
    dossier = render_dossier(candidate, evidence, blockers)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    inventory.to_csv(SOURCE_OUT, index=False)
    evidence.to_csv(EVIDENCE_OUT, index=False)
    blockers.to_csv(BLOCKER_OUT, index=False)
    candidate.to_csv(CANDIDATE_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOSSIER_OUT.write_text(dossier, encoding="utf-8")

    expected = [
        SOURCE_OUT, EVIDENCE_OUT, BLOCKER_OUT, CANDIDATE_OUT, SUMMARY_OUT,
        REPORT_OUT,
    ]
    if len(expected) != 6 or any(
        not path.exists() or path.stat().st_size == 0 for path in expected
    ):
        raise RuntimeError("The six required registration artifacts were not created.")
    status = candidate.iloc[0]
    assertions = {
        "candidate registered": status["candidate_status"]
        == "STANDALONE_SHADOW_CANDIDATE",
        "rank eligible": as_bool(status["arena_rank_eligible"]),
        "not currently ranked": not as_bool(status["currently_arena_ranked"]),
        "promotion blocked": not as_bool(status["promotion_eligible"]),
        "tiny paper blocked": not as_bool(status["tiny_paper_allowed"]),
        "production blocked": not as_bool(status["production_allowed"]),
        "live blocked": not as_bool(status["live_router_allowed"]),
        "label exact": status["final_label"] == FINAL_LABEL,
        "next task allowed": status["exact_next_task"]
        in {
            "BUILD_META_ARENA_OPTIMIZER_SPEC",
            "BUILD_ARENA_CANDIDATE_REGISTRY_REFRESH",
            "BUILD_NEXT_STRATEGY_ADAPTER_NR7_INSIDE_BAR",
        },
    }
    failed = [name for name, passed in assertions.items() if not passed]
    if failed:
        raise RuntimeError(f"Generated registration status failed: {failed}")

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
