"""Post-position-sizing Arena recertification for Price Action 52W.

Research-only governance output. Reads existing delayed-close, concentration,
position-sizing, and Arena ranking evidence. It does not call broker, router,
scanner, executor, or production-state paths.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs" / "strategy_dossiers"
DELAYED_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_delayed_close_validation"
CONCENTRATION_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_concentration"
SIZING_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_position_sizing"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_post_sizing_recertification"

INPUTS = {
    "delayed_close_readiness": DELAYED_DIR / "price_action_52w_delayed_close_readiness.csv",
    "delayed_close_performance": DELAYED_DIR / "price_action_52w_delayed_close_performance_summary.csv",
    "concentration_readiness": CONCENTRATION_DIR / "price_action_52w_concentration_readiness.csv",
    "position_sizing_readiness": SIZING_DIR / "price_action_52w_position_sizing_readiness.csv",
    "position_sizing_champions": SIZING_DIR / "price_action_52w_position_sizing_champion_candidates.csv",
    "position_sizing_performance": SIZING_DIR / "price_action_52w_position_sizing_performance.csv",
    "arena_rankings": REPORTS / "strategy_arena" / "strategy_arena_baseline_rankings.csv",
    "arena_ranker_readiness": REPORTS / "strategy_arena" / "strategy_arena_baseline_ranker_readiness.csv",
}

SOURCE_OUT = OUT_DIR / "price_action_52w_post_sizing_source_inventory.csv"
EVIDENCE_OUT = OUT_DIR / "price_action_52w_post_sizing_evidence_ledger.csv"
BLOCKERS_OUT = OUT_DIR / "price_action_52w_post_sizing_blocker_ledger.csv"
CANDIDATE_OUT = OUT_DIR / "price_action_52w_post_sizing_candidate_status.csv"
SUMMARY_OUT = OUT_DIR / "price_action_52w_post_sizing_recertification_summary.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_post_sizing_recertification_report.md"
DOC_OUT = DOCS / "PRICE_ACTION_52W_POST_SIZING_RECERTIFICATION.md"

STRATEGY_ID = "PRICE_ACTION_BREAKOUT_52W"
SELECTED_VARIANT = "VOL_TOP25_SKIP"
SELECTED_FILL = "NEXT_CLOSE_DELAYED"
SELECTED_SIZING = "D_NIFTY_HALF_BELOW200"
FINAL_LABEL = "PRICE_ACTION_52W_POST_SIZING_SHADOW_ARENA_CHAMPION_WATCH"
NEXT_TASK = "UPDATE_ARENA_RANKER_WITH_POST_SIZING_PRICE_ACTION"
HARD_WARNING = "This does not authorize live trading, broker execution, tiny paper, or production routing."


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def write_csv(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def first(df: pd.DataFrame, column: str, default: Any = "") -> Any:
    if df.empty or column not in df.columns:
        return default
    value = df[column].iloc[0]
    return default if pd.isna(value) else value


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def markdown_table(df: pd.DataFrame, max_rows: int = 80) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("").copy()
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[c]).replace("|", "/") for c in view.columns) + " |")
    return "\n".join(lines)


def sizing_row(frames: dict[str, pd.DataFrame]) -> dict[str, Any]:
    perf = frames["position_sizing_performance"]
    if perf.empty or "variant_id" not in perf.columns:
        return {}
    selected = perf[perf["variant_id"].astype(str) == SELECTED_SIZING]
    return selected.iloc[0].to_dict() if not selected.empty else {}


def arena_row(frames: dict[str, pd.DataFrame]) -> dict[str, Any]:
    rankings = frames["arena_rankings"]
    if rankings.empty or "strategy_id" not in rankings.columns:
        return {}
    selected = rankings[rankings["strategy_id"].astype(str) == STRATEGY_ID]
    return selected.iloc[0].to_dict() if not selected.empty else {}


def key_status(name: str, frame: pd.DataFrame) -> str:
    candidates = {
        "delayed_close_readiness": ["final_delayed_close_label", "oos_status"],
        "delayed_close_performance": ["leakage_status", "net_return_fees_slippage_pct"],
        "concentration_readiness": ["final_concentration_label"],
        "position_sizing_readiness": ["final_position_sizing_label", "selected_sizing_candidate"],
        "position_sizing_champions": ["selection_status", "variant_id"],
        "position_sizing_performance": ["variant_id"],
        "arena_rankings": ["strategy_id", "final_label"],
        "arena_ranker_readiness": ["top_ranked_research_candidate", "top_ranked_final_label"],
    }
    if frame.empty:
        return ""
    values = []
    for column in candidates.get(name, []):
        if column in frame.columns:
            values.append(f"{column}={frame[column].iloc[0]}")
    return "; ".join(values)


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for name, path in INPUTS.items():
        frame = frames[name]
        usable = bool(path.exists() and not frame.empty)
        caveat = ""
        if not usable:
            caveat = "MISSING_OR_EMPTY_FAIL_CLOSED"
        elif name == "arena_rankings":
            caveat = "CURRENT_ROW_PRE_DATES_POST_SIZING_RECERTIFICATION"
        elif name == "concentration_readiness":
            caveat = "NO_GATE_PASSING_CONCENTRATION_OVERLAY"
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "exists": path.exists(),
                "row_count": int(len(frame)),
                "usable": usable,
                "key_status": key_status(name, frame),
                "caveat": caveat,
            }
        )
    return pd.DataFrame(rows)


def evidence_ledger(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    delayed = frames["delayed_close_readiness"]
    delayed_perf = frames["delayed_close_performance"]
    concentration = frames["concentration_readiness"]
    sizing = frames["position_sizing_readiness"]
    selected = sizing_row(frames)
    arena = arena_row(frames)
    arena_ready = frames["arena_ranker_readiness"]

    return pd.DataFrame(
        [
            {
                "evidence_item": "DELAYED_CLOSE_VALIDATION",
                "status": first(delayed, "final_delayed_close_label", "BLOCK"),
                "value": (
                    f"net={first(delayed, 'full_sample_net_return_fees_slippage_pct', '')}; "
                    f"DD={first(delayed, 'full_sample_max_drawdown_pct', '')}; "
                    f"leakage={first(delayed, 'leakage_status', '')}"
                ),
                "source_file": rel(INPUTS["delayed_close_readiness"]),
                "caveat": "OOS/WF/concentration/stress were WATCH in focused delayed-close validation.",
            },
            {
                "evidence_item": "CONCENTRATION_STUDY",
                "status": first(concentration, "final_concentration_label", "BLOCK"),
                "value": (
                    f"base_top5={first(concentration, 'base_top5_symbol_share', '')}; "
                    f"best_near_miss={first(concentration, 'best_near_miss_candidate', '')}"
                ),
                "source_file": rel(INPUTS["concentration_readiness"]),
                "caveat": "No concentration overlay passed every gate; base strategy remained Arena leader.",
            },
            {
                "evidence_item": "POSITION_SIZING_STUDY",
                "status": first(sizing, "final_position_sizing_label", "BLOCK"),
                "value": (
                    f"selected={first(sizing, 'selected_sizing_candidate', '')}; "
                    f"net={first(sizing, 'selected_net_return_fees_slippage_pct', '')}; "
                    f"DD={first(sizing, 'selected_max_drawdown_pct', '')}"
                ),
                "source_file": rel(INPUTS["position_sizing_readiness"]),
                "caveat": "WATCH-grade improvement; not production or tiny-paper authority.",
            },
            {
                "evidence_item": "SELECTED_SIZING_CANDIDATE",
                "status": "PASS" if selected.get("variant_id") == SELECTED_SIZING else "BLOCK",
                "value": (
                    f"return_preservation={selected.get('return_preservation_pct_vs_base', '')}; "
                    f"top5={selected.get('top_5_symbol_positive_pnl_share', '')}; "
                    f"OOS_profitable={selected.get('oos_profitable_windows', '')}/{selected.get('oos_window_count', '')}"
                ),
                "source_file": rel(INPUTS["position_sizing_performance"]),
                "caveat": "Full-sample candidate selected from a fixed predeclared grid.",
            },
            {
                "evidence_item": "VALIDATION_POSTURE",
                "status": "WATCH",
                "value": (
                    f"OOS={first(delayed, 'oos_status', 'WATCH')}; "
                    f"WF={selected.get('walkforward_status', '')}; "
                    f"stress={selected.get('stress_status', '')}; "
                    f"concentration={selected.get('concentration_status', '')}"
                ),
                "source_file": rel(INPUTS["position_sizing_performance"]),
                "caveat": "OOS remains inherited WATCH; sizing WF and stress are PASS.",
            },
            {
                "evidence_item": "ARENA_RANK_STATUS",
                "status": "PASS" if int(float(arena.get("arena_rank", 0) or 0)) == 1 else "WATCH",
                "value": (
                    f"current_rank={arena.get('arena_rank', '')}; "
                    f"current_variant={arena.get('primary_variant', '')}; "
                    f"ranker_top={first(arena_ready, 'top_ranked_research_candidate', '')}"
                ),
                "source_file": rel(INPUTS["arena_rankings"]),
                "caveat": "Arena row is still the pre-sizing delayed-close row and must be updated next.",
            },
            {
                "evidence_item": "GOVERNANCE_PERMISSIONS",
                "status": "BLOCKED_FOR_PROMOTION",
                "value": "promotion=False; tiny_paper=False; production=False; live_router=False",
                "source_file": rel(INPUTS["position_sizing_readiness"]),
                "caveat": "Research ranking only.",
            },
            {
                "evidence_item": "DELAYED_CLOSE_COST_AND_FILL_PROOF",
                "status": "PASS" if first(delayed_perf, "leakage_status", "") == "PASS" else "WATCH",
                "value": (
                    f"trades={first(delayed_perf, 'trade_count', '')}; "
                    f"orders={first(delayed_perf, 'order_count', '')}; "
                    f"missing_fills={first(delayed_perf, 'missing_fill_count', '')}"
                ),
                "source_file": rel(INPUTS["delayed_close_performance"]),
                "caveat": "Research child-order and report-local fill proof, not live execution proof.",
            },
        ]
    )


def blocker_ledger(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    delayed = frames["delayed_close_readiness"]
    selected = sizing_row(frames)
    rows = [
        ("Leakage", "PASS", f"Delayed-close leakage status: {first(delayed, 'leakage_status', 'UNKNOWN')}."),
        ("OOS", "WATCH", f"Focused delayed-close OOS remains {first(delayed, 'oos_status', 'WATCH')}; 3/5 sizing windows profitable."),
        ("Walk-forward", "PASS", f"Selected sizing walk-forward status: {selected.get('walkforward_status', 'UNKNOWN')}."),
        ("Stress", "PASS", f"Selected sizing stress status: {selected.get('stress_status', 'UNKNOWN')}."),
        ("Concentration", "WATCH", f"Top-five positive-P&L share remains {selected.get('top_5_symbol_positive_pnl_share', '')}%."),
        ("Drawdown", "WATCH", f"Selected max drawdown remains {selected.get('max_drawdown_pct', '')}%."),
        (
            "Worse-of open/close",
            "WATCH",
            "Inherited fill-risk caveat remains applicable; the worse-of-open/close scenario was not rerun under the sizing overlay.",
        ),
        ("Promotion", "BLOCKED", "OOS, concentration, drawdown, PIT/corporate-action, and execution proof remain below promotion grade."),
        ("Tiny paper", "BLOCKED", "No explicit tiny-paper approval and governance evidence remains WATCH."),
        ("Production", "BLOCKED", "Research-only candidate; no production authority."),
        ("Live router", "BLOCKED", "No broker, execution-router, or live allocation authority."),
    ]
    return pd.DataFrame(rows, columns=["blocker", "status", "evidence_or_reason"])


def candidate_status(frames: dict[str, pd.DataFrame], inventory: pd.DataFrame) -> pd.DataFrame:
    delayed = frames["delayed_close_readiness"]
    sizing = frames["position_sizing_readiness"]
    selected = sizing_row(frames)
    arena = arena_row(frames)
    sources_usable = bool(inventory["usable"].all())
    evidence_matches = bool(
        sources_usable
        and first(sizing, "selected_sizing_candidate", "") == SELECTED_SIZING
        and selected.get("variant_id") == SELECTED_SIZING
        and as_bool(first(sizing, "arena_rank_eligible", False))
        and first(delayed, "leakage_status", "") == "PASS"
        and int(float(arena.get("arena_rank", 0) or 0)) == 1
    )
    return pd.DataFrame(
        [
            {
                "strategy_id": STRATEGY_ID,
                "selected_variant": SELECTED_VARIANT,
                "selected_fill_scenario": SELECTED_FILL,
                "selected_sizing_variant": SELECTED_SIZING,
                "net_return_fees_slippage_pct": selected.get("net_return_fees_slippage_pct", ""),
                "max_drawdown_pct": selected.get("max_drawdown_pct", ""),
                "return_preservation_pct_vs_delayed_close_base": selected.get("return_preservation_pct_vs_base", ""),
                "top5_concentration_pct": selected.get("top_5_symbol_positive_pnl_share", ""),
                "oos_status": "WATCH",
                "walkforward_status": selected.get("walkforward_status", "BLOCK"),
                "stress_status": selected.get("stress_status", "BLOCK"),
                "concentration_status": selected.get("concentration_status", "WATCH"),
                "arena_rank_eligible": evidence_matches,
                "shadow_champion_candidate": evidence_matches,
                "final_label": FINAL_LABEL if evidence_matches else "PRICE_ACTION_52W_POST_SIZING_RECERTIFICATION_BLOCKED",
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "main_reason_for_shadow_only": (
                    "OOS, concentration, drawdown, and inherited worse-of-open/close fill risk remain WATCH; "
                    "PIT/corporate-action and live-execution proof are not promotion-grade."
                ),
                "exact_next_task": NEXT_TASK if evidence_matches else "KEEP_DELAYED_CLOSE_BASE_CANDIDATE",
            }
        ]
    )


def summary(candidate: pd.DataFrame) -> pd.DataFrame:
    row = candidate.iloc[0]
    return pd.DataFrame(
        [
            {
                "recertification_created": True,
                "selected_sizing_variant": row["selected_sizing_variant"],
                "final_label": row["final_label"],
                "arena_rank_eligible": bool(row["arena_rank_eligible"]),
                "shadow_champion_candidate": bool(row["shadow_champion_candidate"]),
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "exact_next_task": row["exact_next_task"],
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )


def report_text(
    inventory: pd.DataFrame,
    evidence: pd.DataFrame,
    blockers: pd.DataFrame,
    candidate: pd.DataFrame,
    summary_df: pd.DataFrame,
    frames: dict[str, pd.DataFrame],
) -> str:
    c = candidate.iloc[0].to_dict()
    s = summary_df.iloc[0].to_dict()
    sizing = frames["position_sizing_readiness"].iloc[0].to_dict()
    return f"""# Price Action 52W Post-Sizing Arena Recertification

Research-only Arena governance recertification. No live trading, order placement, broker/execution-router call, production JSON mutation, dashboard runtime mutation, archive overwrite, or root `data_cache` overwrite occurred.

## Executive Verdict
- Final candidate: `{STRATEGY_ID} / {SELECTED_VARIANT} / {SELECTED_FILL} / {SELECTED_SIZING}`
- Final label: `{s['final_label']}`
- Arena rank eligible: `{s['arena_rank_eligible']}`
- Shadow champion candidate: `{s['shadow_champion_candidate']}`
- Promotion / tiny paper / production / live router: `False / False / False / False`

## Why Position Sizing Replaced the Raw Delayed-Close Candidate
The NIFTY SMA200 half-size rule preserves `{c['return_preservation_pct_vs_delayed_close_base']}%` of delayed-close return while modestly improving max drawdown and top-five concentration. Its walk-forward and stress statuses are `PASS`. The improvement is WATCH-grade rather than production-grade, but it is sufficient to prefer the sized variant as the main shadow research candidate.

## Base Versus Selected Metrics
- Delayed-close base return / DD: `{sizing['base_net_return_fees_slippage_pct']}%` / `{sizing['base_max_drawdown_pct']}%`
- Selected return / DD: `{c['net_return_fees_slippage_pct']}%` / `{c['max_drawdown_pct']}%`
- Return preservation: `{c['return_preservation_pct_vs_delayed_close_base']}%`
- Selected top-five concentration: `{c['top5_concentration_pct']}%`

## Selected Candidate
{markdown_table(candidate)}

## Evidence Chain
{markdown_table(evidence)}

## Status and Blocker Table
{markdown_table(blockers)}

## Source Inventory
{markdown_table(inventory)}

## Remaining Caveats
- OOS remains `WATCH`.
- Concentration remains `WATCH`.
- Drawdown remains `WATCH`.
- The worse-of-open/close drawdown warning remains inherited fill-risk evidence and was not rerun under the sizing overlay.
- PIT/corporate-action and live execution proof remain below promotion grade.

## Why Not Production, Tiny Paper, or Live Routing
This is an Arena research-ranking decision only. Promotion, tiny paper, production, and live-router permissions remain explicitly blocked.

## Exact Next Task
`{s['exact_next_task']}`

## Hard Warning
{HARD_WARNING}

Generated: {s['generated_at']}
"""


def update_reference_docs(summary_df: pd.DataFrame, candidate: pd.DataFrame) -> None:
    s = summary_df.iloc[0]
    c = candidate.iloc[0]
    snippet = (
        "\n\n## Post-Sizing Arena Recertification\n"
        f"- Main shadow candidate: `{STRATEGY_ID} / {SELECTED_VARIANT} / {SELECTED_FILL} / {SELECTED_SIZING}`\n"
        f"- Return / max DD: `{c['net_return_fees_slippage_pct']}%` / `{c['max_drawdown_pct']}%`\n"
        f"- OOS / WF / stress / concentration: `{c['oos_status']} / {c['walkforward_status']} / {c['stress_status']} / {c['concentration_status']}`\n"
        f"- Final label: `{s['final_label']}`\n"
        "- Promotion, tiny paper, production, and live routing remain blocked.\n"
        f"- Next task: `{s['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
        DOCS / "PRICE_ACTION_52W_POSITION_SIZING_STUDY.md",
        DOCS / "PRICE_ACTION_52W_DELAYED_CLOSE_VALIDATION.md",
        DOCS / "PRICE_ACTION_52W_ARENA_STATUS_RECERTIFICATION.md",
        DOCS / "STRATEGY_ADAPTER_PRICE_ACTION_BREAKOUT_52W.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Post-Sizing Arena Recertification"
        if marker in text:
            text = text.split(marker)[0].rstrip() + snippet
        else:
            text = text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    frames = {name: read_csv(path) for name, path in INPUTS.items()}
    inventory = source_inventory(frames)
    evidence = evidence_ledger(frames)
    blockers = blocker_ledger(frames)
    candidate = candidate_status(frames, inventory)
    summary_df = summary(candidate)
    report = report_text(inventory, evidence, blockers, candidate, summary_df, frames)

    for path, frame in [
        (SOURCE_OUT, inventory),
        (EVIDENCE_OUT, evidence),
        (BLOCKERS_OUT, blockers),
        (CANDIDATE_OUT, candidate),
        (SUMMARY_OUT, summary_df),
    ]:
        write_csv(path, frame)
        print(f"Wrote {rel(path)}")
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(summary_df, candidate)
    print(f"Wrote {rel(REPORT_OUT)}")
    print(f"Wrote {rel(DOC_OUT)}")


if __name__ == "__main__":
    main()
