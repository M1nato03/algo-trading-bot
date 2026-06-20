"""Post-variant-router Arena recertification for Price Action 52W.

Research-only governance task. It retains the existing post-sizing Price
Action candidate as primary, registers Router C as a WATCH alternate, blocks
Router B for concentration, and quarantines the hindsight oracle.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
ARENA = REPORTS / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"
POST_SIZING_DIR = ARENA / "price_action_breakout_52w_post_sizing_recertification"
ROUTER_DIR = ARENA / "price_action_breakout_52w_variant_router"
OUT_DIR = ARENA / "price_action_breakout_52w_post_variant_router_recertification"

INPUTS = {
    "post_sizing_status": POST_SIZING_DIR / "price_action_52w_post_sizing_candidate_status.csv",
    "router_readiness": ROUTER_DIR / "pa52_variant_router_readiness.csv",
    "router_results": ROUTER_DIR / "pa52_variant_router_results.csv",
    "router_oos": ROUTER_DIR / "pa52_variant_router_oos_results.csv",
    "router_walkforward": ROUTER_DIR / "pa52_variant_router_walkforward_results.csv",
    "router_stress": ROUTER_DIR / "pa52_variant_router_stress_results.csv",
    "router_oracle": ROUTER_DIR / "pa52_variant_oracle_router_diagnostic.csv",
    "arena_rankings": ARENA / "strategy_arena_baseline_rankings.csv",
}

SOURCE_OUT = OUT_DIR / "price_action_52w_post_variant_router_source_inventory.csv"
EVIDENCE_OUT = OUT_DIR / "price_action_52w_post_variant_router_evidence_ledger.csv"
BLOCKER_OUT = OUT_DIR / "price_action_52w_post_variant_router_blocker_ledger.csv"
CANDIDATE_OUT = OUT_DIR / "price_action_52w_post_variant_router_candidate_status.csv"
SUMMARY_OUT = OUT_DIR / "price_action_52w_post_variant_router_recertification_summary.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_post_variant_router_recertification_report.md"
DOC_OUT = DOCS / "PRICE_ACTION_52W_POST_VARIANT_ROUTER_RECERTIFICATION.md"

PRIMARY_ID = "PRICE_ACTION_BREAKOUT_52W"
ROUTER_C_SOURCE_ID = "ROUTER_C_RISK_ON_OFF"
ROUTER_B_SOURCE_ID = "ROUTER_B_RISK_OFF_SWITCH"
ROUTER_C_ID = "PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF"
ROUTER_B_ID = "PRICE_ACTION_BREAKOUT_52W_ROUTER_B_RISK_OFF_SWITCH"
ORACLE_ID = "PRICE_ACTION_BREAKOUT_52W_ORACLE_DIAGNOSTIC"
FINAL_LABEL = "PRICE_ACTION_52W_POST_VARIANT_ROUTER_PRIMARY_RETAINED_WATCH"
NEXT_TASK = "BUILD_PRICE_ACTION_52W_ROUTER_C_TRUE_OOS_RECERTIFICATION"
HARD_WARNING = "This does not authorize live trading, broker execution, tiny paper, or production routing."


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def write_csv(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def first(frame: pd.DataFrame, column: str, default: Any = "") -> Any:
    if frame.empty or column not in frame.columns:
        return default
    value = frame[column].iloc[0]
    return default if pd.isna(value) else value


def selected(frame: pd.DataFrame, column: str, value: str) -> dict[str, Any]:
    if frame.empty or column not in frame.columns:
        return {}
    rows = frame[frame[column].astype(str) == value]
    return rows.iloc[0].to_dict() if not rows.empty else {}


def markdown_table(frame: pd.DataFrame, max_rows: int = 100) -> str:
    if frame.empty:
        return "_No rows._"
    view = frame.head(max_rows).fillna("").copy()
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[col]).replace("|", "/") for col in view.columns) + " |")
    return "\n".join(lines)


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for name, path in INPUTS.items():
        frame = frames[name]
        rows.append({
            "source_name": name,
            "path": rel(path),
            "exists": path.exists(),
            "row_count": len(frame),
            "usable": bool(path.exists() and not frame.empty),
            "required": True,
            "caveat": (
                "Annual windows are stability proxies after full-sample role selection."
                if name in {"router_oos", "router_walkforward"}
                else ("Hindsight-only diagnostic." if name == "router_oracle" else "")
            ),
        })
    return pd.DataFrame(rows)


def validate_inputs(frames: dict[str, pd.DataFrame], inventory: pd.DataFrame) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    if not inventory["usable"].all():
        missing = inventory[~inventory["usable"]]["source_name"].tolist()
        raise RuntimeError(f"Required recertification inputs missing or empty: {missing}")

    primary = frames["post_sizing_status"].iloc[0].to_dict()
    readiness = frames["router_readiness"].iloc[0].to_dict()
    router_c = selected(frames["router_results"], "variant_id", ROUTER_C_SOURCE_ID)
    router_b = selected(frames["router_results"], "variant_id", ROUTER_B_SOURCE_ID)
    arena_primary = selected(frames["arena_rankings"], "strategy_id", PRIMARY_ID)
    oracle = selected(frames["router_oracle"], "year", "AGGREGATE")

    checks = {
        "primary_identity": (
            primary.get("strategy_id") == PRIMARY_ID
            and primary.get("selected_variant") == "VOL_TOP25_SKIP"
            and primary.get("selected_fill_scenario") == "NEXT_CLOSE_DELAYED"
            and primary.get("selected_sizing_variant") == "D_NIFTY_HALF_BELOW200"
        ),
        "primary_rank_one": str(arena_primary.get("arena_rank", "")) in {"1", "1.0"},
        "primary_label_matches": arena_primary.get("final_label") == primary.get("final_label"),
        "router_c_present": bool(router_c),
        "router_c_watch": router_c.get("OOS_status") == "WATCH" and router_c.get("walkforward_status") == "WATCH",
        "router_c_not_oos_certified": not as_bool(readiness.get("router_improvement_certified_oos", True)),
        "router_b_present": bool(router_b),
        "router_b_concentration_block": router_b.get("concentration_status") == "BLOCK" and float(router_b.get("concentration_pct", 0)) >= 70.0,
        "oracle_present": bool(oracle),
        "oracle_non_deployable": (
            as_bool(readiness.get("oracle_diagnostic_not_deployable", False))
            and oracle.get("label") == "ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE"
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(f"Post-variant-router recertification failed closed: {failed}")
    return primary, router_c, router_b, oracle


def evidence_ledger(
    frames: dict[str, pd.DataFrame],
    primary: dict[str, Any],
    router_c: dict[str, Any],
    router_b: dict[str, Any],
    oracle: dict[str, Any],
) -> pd.DataFrame:
    readiness = frames["router_readiness"].iloc[0].to_dict()
    return pd.DataFrame([
        {
            "evidence_item": "PRIMARY_POST_SIZING_STATUS",
            "status": "PASS_RETAIN_PRIMARY",
            "value": (
                f"return={primary['net_return_fees_slippage_pct']}; DD={primary['max_drawdown_pct']}; "
                f"OOS={primary['oos_status']}; WF={primary['walkforward_status']}; "
                f"stress={primary['stress_status']}; concentration={primary['concentration_status']}"
            ),
            "source_file": rel(INPUTS["post_sizing_status"]),
            "governance_effect": "Keep current PA52 candidate as rank-1 primary.",
        },
        {
            "evidence_item": "ROUTER_C_COMMON_CAPITAL",
            "status": "WATCH_ALTERNATE",
            "value": (
                f"return={router_c['net_return_fees_slippage_pct']}; DD={router_c['max_drawdown_pct']}; "
                f"concentration={router_c['concentration_pct']}; exposure={router_c['max_exposure_pct']}; "
                f"score={router_c['final_score']}"
            ),
            "source_file": rel(INPUTS["router_results"]),
            "governance_effect": "Register unranked WATCH alternate; require true OOS recertification.",
        },
        {
            "evidence_item": "ROUTER_C_VALIDATION_SCOPE",
            "status": "WATCH_NOT_TRUE_OOS",
            "value": (
                f"OOS={router_c['OOS_status']}; WF={router_c['walkforward_status']}; "
                f"certified_oos={readiness['router_improvement_certified_oos']}"
            ),
            "source_file": rel(INPUTS["router_oos"]),
            "governance_effect": "Annual stability evidence cannot replace untouched OOS selection proof.",
        },
        {
            "evidence_item": "ROUTER_B_CONCENTRATION",
            "status": "BLOCKED_CONCENTRATION",
            "value": (
                f"return={router_b['net_return_fees_slippage_pct']}; DD={router_b['max_drawdown_pct']}; "
                f"concentration={router_b['concentration_pct']}; status={router_b['concentration_status']}"
            ),
            "source_file": rel(INPUTS["router_results"]),
            "governance_effect": "Register unranked concentration-blocked diagnostic row.",
        },
        {
            "evidence_item": "ORACLE_UPPER_BOUND",
            "status": "BLOCKED_NON_DEPLOYABLE",
            "value": f"upper_bound_return={oracle['return_on_10L_pct']}; label={oracle['label']}",
            "source_file": rel(INPUTS["router_oracle"]),
            "governance_effect": "Reference/diagnostic tier only; never rank or deploy.",
        },
        {
            "evidence_item": "METRIC_CONVENTION",
            "status": "NOT_DIRECTLY_COMPARABLE",
            "value": (
                f"primary_source_return={primary['net_return_fees_slippage_pct']}; "
                f"router_c_common_capital_return={router_c['net_return_fees_slippage_pct']}"
            ),
            "source_file": rel(INPUTS["router_readiness"]),
            "governance_effect": "Do not replace the primary solely by comparing differently normalized return headlines.",
        },
    ])


def blocker_ledger(primary: dict[str, Any], router_c: dict[str, Any], router_b: dict[str, Any]) -> pd.DataFrame:
    rows = [
        ("PRIMARY_OOS", "WATCH", f"Current primary OOS status remains {primary['oos_status']}."),
        ("PRIMARY_CONCENTRATION", "WATCH", f"Current primary top-five concentration remains {primary['top5_concentration_pct']}%."),
        ("ROUTER_C_TRUE_OOS", "BLOCKS_PROMOTION", "Router C roles were selected from full-sample evidence; annual windows are stability proxies."),
        ("ROUTER_C_CONCENTRATION", "WATCH", f"Router C concentration is {router_c['concentration_pct']}%."),
        ("ROUTER_B_CONCENTRATION", "BLOCKED", f"Router B concentration is {router_b['concentration_pct']}%, above the accepted WATCH range."),
        ("ORACLE_HINDSIGHT", "BLOCKED", "Oracle selects variants after outcomes are known and is not deployable."),
        ("METRIC_CONVENTION", "WATCH", "Primary 975.1628% and router common-capital returns use different capital assumptions."),
        ("PROMOTION", "BLOCKED", "No candidate in this recertification receives promotion authority."),
        ("TINY_PAPER", "BLOCKED", "Tiny-paper permission remains false."),
        ("PRODUCTION", "BLOCKED", "Production permission remains false."),
        ("LIVE_ROUTER", "BLOCKED", "Live-router permission remains false."),
    ]
    return pd.DataFrame(rows, columns=["blocker", "status", "evidence_or_reason"])


def candidate_status(
    primary: dict[str, Any],
    router_c: dict[str, Any],
    router_b: dict[str, Any],
    oracle: dict[str, Any],
) -> pd.DataFrame:
    common = {
        "promotion_eligible": False,
        "tiny_paper_allowed": False,
        "production_allowed": False,
        "live_router_allowed": False,
    }
    rows = [
        {
            "candidate_id": PRIMARY_ID,
            "source_candidate_id": PRIMARY_ID,
            "decision": "PRIMARY_RETAINED",
            "arena_role": "PRIMARY",
            "arena_rank": 1,
            "ranking_eligible": True,
            "net_return_fees_slippage_pct": primary["net_return_fees_slippage_pct"],
            "max_drawdown_pct": primary["max_drawdown_pct"],
            "concentration_pct": primary["top5_concentration_pct"],
            "oos_status": primary["oos_status"],
            "walkforward_status": primary["walkforward_status"],
            "stress_status": primary["stress_status"],
            "concentration_status": primary["concentration_status"],
            "final_label": primary["final_label"],
            "reason": "Existing post-sizing candidate remains the Arena rank-1 primary.",
            **common,
        },
        {
            "candidate_id": ROUTER_C_ID,
            "source_candidate_id": ROUTER_C_SOURCE_ID,
            "decision": "WATCH_ALTERNATE",
            "arena_role": "UNRANKED_ALTERNATE",
            "arena_rank": "",
            "ranking_eligible": False,
            "net_return_fees_slippage_pct": router_c["net_return_fees_slippage_pct"],
            "max_drawdown_pct": router_c["max_drawdown_pct"],
            "concentration_pct": router_c["concentration_pct"],
            "oos_status": "WATCH",
            "walkforward_status": "WATCH",
            "stress_status": router_c["stress_status"],
            "concentration_status": router_c["concentration_status"],
            "final_label": "PRICE_ACTION_52W_ROUTER_C_WATCH_ALTERNATE",
            "reason": "Common-capital-safe research alternate; role selection lacks untouched OOS certification.",
            **common,
        },
        {
            "candidate_id": ROUTER_B_ID,
            "source_candidate_id": ROUTER_B_SOURCE_ID,
            "decision": "BLOCKED_CONCENTRATION",
            "arena_role": "UNRANKED_BLOCKED",
            "arena_rank": "",
            "ranking_eligible": False,
            "net_return_fees_slippage_pct": router_b["net_return_fees_slippage_pct"],
            "max_drawdown_pct": router_b["max_drawdown_pct"],
            "concentration_pct": router_b["concentration_pct"],
            "oos_status": "WATCH",
            "walkforward_status": "WATCH",
            "stress_status": router_b["stress_status"],
            "concentration_status": "BLOCK",
            "final_label": "PRICE_ACTION_52W_ROUTER_B_BLOCKED_CONCENTRATION",
            "reason": "Blocked because positive-P&L concentration is 74.1285%.",
            **common,
        },
        {
            "candidate_id": ORACLE_ID,
            "source_candidate_id": "ORACLE_YEAR_REGIME_BEST",
            "decision": "BLOCKED_NON_DEPLOYABLE",
            "arena_role": "REFERENCE_DIAGNOSTIC",
            "arena_rank": "",
            "ranking_eligible": False,
            "net_return_fees_slippage_pct": oracle["return_on_10L_pct"],
            "max_drawdown_pct": "",
            "concentration_pct": "",
            "oos_status": "NOT_APPLICABLE",
            "walkforward_status": "NOT_APPLICABLE",
            "stress_status": "NOT_APPLICABLE",
            "concentration_status": "NOT_APPLICABLE",
            "final_label": "ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE",
            "reason": "After-the-fact year/regime selection; upper-bound diagnostic only.",
            **common,
        },
    ]
    return pd.DataFrame(rows)


def summary(candidate: pd.DataFrame) -> pd.DataFrame:
    primary = candidate[candidate["decision"] == "PRIMARY_RETAINED"].iloc[0]
    router_c = candidate[candidate["decision"] == "WATCH_ALTERNATE"].iloc[0]
    return pd.DataFrame([{
        "recertification_created": True,
        "primary_candidate": primary["candidate_id"],
        "primary_retained": True,
        "primary_arena_rank": 1,
        "primary_final_label": primary["final_label"],
        "watch_alternate_candidate": router_c["candidate_id"],
        "router_c_registered": True,
        "router_c_true_oos_certified": False,
        "router_b_blocked_concentration": True,
        "oracle_blocked_non_deployable": True,
        "final_recertification_label": FINAL_LABEL,
        "arena_primary_changed": False,
        "promotion_eligible": False,
        "tiny_paper_allowed": False,
        "production_allowed": False,
        "live_router_allowed": False,
        "exact_next_task": NEXT_TASK,
        "hard_warning": HARD_WARNING,
        "generated_at": datetime.now().replace(microsecond=0).isoformat(),
    }])


def report_text(
    inventory: pd.DataFrame,
    evidence: pd.DataFrame,
    blockers: pd.DataFrame,
    candidates: pd.DataFrame,
    summary_df: pd.DataFrame,
) -> str:
    row = summary_df.iloc[0]
    primary = candidates[candidates["decision"] == "PRIMARY_RETAINED"].iloc[0]
    router_c = candidates[candidates["decision"] == "WATCH_ALTERNATE"].iloc[0]
    router_b = candidates[candidates["decision"] == "BLOCKED_CONCENTRATION"].iloc[0]
    oracle = candidates[candidates["decision"] == "BLOCKED_NON_DEPLOYABLE"].iloc[0]
    return f"""# Price Action 52W Post-Variant-Router Recertification

Research-only Arena governance recertification. No live trading, order placement, broker/execution-router call, production JSON mutation, PIT evidence mutation, dashboard runtime mutation, archive overwrite, or root `data_cache` overwrite occurred.

## Executive Verdict
- Final label: `{row['final_recertification_label']}`
- Primary retained: `{primary['candidate_id']}` at Arena rank `1`
- Primary candidate label preserved: `{primary['final_label']}`
- Router C: `{router_c['decision']}` and unranked
- Router B: `{router_b['decision']}` and unranked
- Oracle: `{oracle['decision']}` and non-deployable
- Promotion / tiny paper / production / live router: `False / False / False / False`

## Governance Decision
The current post-sizing Price Action candidate remains primary. Router C is registered only as a WATCH alternate because its annual windows are stability proxies after full-sample role selection, not untouched OOS evidence. Router B is blocked because concentration is `{router_b['concentration_pct']}%`. The oracle is an after-the-fact upper bound and cannot be ranked or deployed.

## Metric-Convention Warning
The primary headline return of `{primary['net_return_fees_slippage_pct']}%` comes from the source post-sizing study. Router C's `{router_c['net_return_fees_slippage_pct']}%` uses the later one-pool INR 10L common-capital normalization. These figures are not directly comparable and cannot justify replacing the primary.

## Candidate Decisions
{markdown_table(candidates)}

## Evidence Chain
{markdown_table(evidence)}

## Blockers
{markdown_table(blockers)}

## Source Inventory
{markdown_table(inventory)}

## Ranker Registration
The baseline ranker should preserve the existing primary row and add three unranked derived rows: Router C in Tier 3 WATCH, Router B in Tier 3 concentration-blocked, and the oracle in Tier 2 diagnostic/reference. All three remain `ranking_eligible=False` and `promotion_eligible=False`.

## Exact Next Task
`{row['exact_next_task']}`

## Hard Warning
{HARD_WARNING}

Generated: {row['generated_at']}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    frames = {name: read_csv(path) for name, path in INPUTS.items()}
    inventory = source_inventory(frames)
    primary, router_c, router_b, oracle = validate_inputs(frames, inventory)
    evidence = evidence_ledger(frames, primary, router_c, router_b, oracle)
    blockers = blocker_ledger(primary, router_c, router_b)
    candidates = candidate_status(primary, router_c, router_b, oracle)
    summary_df = summary(candidates)
    report = report_text(inventory, evidence, blockers, candidates, summary_df)

    for path, frame in [
        (SOURCE_OUT, inventory),
        (EVIDENCE_OUT, evidence),
        (BLOCKER_OUT, blockers),
        (CANDIDATE_OUT, candidates),
        (SUMMARY_OUT, summary_df),
    ]:
        write_csv(path, frame)
        print(f"Wrote {rel(path)}")
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    print(f"Wrote {rel(REPORT_OUT)}")
    print(f"Wrote {rel(DOC_OUT)}")


if __name__ == "__main__":
    main()
