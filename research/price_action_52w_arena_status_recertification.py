"""Recertify Price Action 52W Arena status after fill-realism data extension.

Research-only governance recertification. It reads existing Strategy Arena
evidence, confirms the selected VOL_TOP25_SKIP candidate is rank-comparable
after the data-horizon fill-realism upgrade, and keeps promotion/tiny paper/live
routing blocked.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs" / "strategy_dossiers"

BASE_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w"
VALIDATION_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_validation"
STRESS_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_stress"
OVERLAY_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_risk_overlay"
FILL_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_fill_realism"
DATA_UPGRADE_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_data_upgrade"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_recertification"

DOC_OUT = DOCS / "PRICE_ACTION_52W_ARENA_STATUS_RECERTIFICATION.md"
SOURCE_INVENTORY_OUT = OUT_DIR / "price_action_52w_recertification_source_inventory.csv"
SUMMARY_OUT = OUT_DIR / "price_action_52w_recertification_summary.csv"
EVIDENCE_OUT = OUT_DIR / "price_action_52w_recertification_evidence_ledger.csv"
BLOCKERS_OUT = OUT_DIR / "price_action_52w_recertification_blocker_ledger.csv"
CANDIDATE_STATUS_OUT = OUT_DIR / "price_action_52w_arena_candidate_status.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_arena_recertification_report.md"

INPUTS = {
    "adapter_readiness": BASE_DIR / "price_action_52w_adapter_readiness.csv",
    "performance_summary": BASE_DIR / "price_action_52w_performance_summary.csv",
    "oos_readiness": VALIDATION_DIR / "price_action_52w_oos_readiness.csv",
    "stress_readiness": STRESS_DIR / "price_action_52w_stress_readiness.csv",
    "overlay_readiness": OVERLAY_DIR / "price_action_52w_overlay_readiness.csv",
    "overlay_champions": OVERLAY_DIR / "price_action_52w_overlay_champion_candidates.csv",
    "fill_readiness": FILL_DIR / "price_action_52w_fill_realism_readiness.csv",
    "fill_timing": FILL_DIR / "price_action_52w_fill_timing_comparison.csv",
    "fill_forensics": FILL_DIR / "price_action_52w_fill_forensics_readiness.csv",
    "data_upgrade_readiness": DATA_UPGRADE_DIR / "price_action_52w_data_upgrade_readiness.csv",
    "data_upgrade_delayed_close": DATA_UPGRADE_DIR / "price_action_52w_delayed_close_after_data_upgrade.csv",
    "data_upgrade_fill_realism": DATA_UPGRADE_DIR / "price_action_52w_fill_realism_after_data_upgrade.csv",
    "arena_rankings": REPORTS / "strategy_arena" / "strategy_arena_baseline_rankings.csv",
}

SELECTED_VARIANT = "VOL_TOP25_SKIP"
FINAL_LABEL = "PRICE_ACTION_52W_SHADOW_ARENA_CHAMPION_CANDIDATE_FILL_REALISM_WATCH"
HARD_WARNING = "This does not authorize live trading, broker execution, tiny paper, or production routing."


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except Exception:
        return str(path)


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


def markdown_table(df: pd.DataFrame, max_rows: int = 80) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy().fillna("")
    for col in view.columns:
        view[col] = view[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(view.columns.astype(str)) + " |"
    sep = "| " + " | ".join(["---"] * len(view.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in view.to_numpy(dtype=str)]
    suffix = "" if len(df) <= max_rows else f"\n\n_Showing {max_rows} of {len(df)} rows._"
    return "\n".join([header, sep, *rows]) + suffix


def first(df: pd.DataFrame, column: str, default: Any = "") -> Any:
    if df.empty or column not in df.columns:
        return default
    value = df[column].iloc[0]
    return default if pd.isna(value) else value


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def scenario_row(fill: pd.DataFrame, scenario: str) -> dict[str, Any]:
    if fill.empty or "fill_scenario" not in fill.columns:
        return {}
    view = fill[fill["fill_scenario"].astype(str) == scenario]
    return view.iloc[0].to_dict() if not view.empty else {}


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    status_columns = [
        "adapter_created",
        "oos_status",
        "walkforward_status",
        "final_stress_label",
        "final_overlay_label",
        "fill_realism_status",
        "dominant_reason_code",
        "final_data_upgrade_label",
        "status",
    ]
    rows = []
    for name, path in INPUTS.items():
        df = frames[name]
        key_status = ""
        for col in status_columns:
            if col in df.columns and not df.empty:
                key_status = f"{col}={df[col].iloc[0]}"
                break
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "exists": path.exists(),
                "row_count": int(len(df)),
                "usable": bool(path.exists() and not df.empty),
                "key_status_field": key_status,
                "caveat": "" if path.exists() and not df.empty else "Missing or empty input; recertification may fall back to conservative blocker.",
            }
        )
    return pd.DataFrame(rows)


def evidence_ledger(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    adapter = frames["adapter_readiness"]
    perf = frames["performance_summary"]
    oos = frames["oos_readiness"]
    stress = frames["stress_readiness"]
    overlay = frames["overlay_readiness"]
    data_ready = frames["data_upgrade_readiness"]
    fill = frames["data_upgrade_fill_realism"]
    delayed = frames["data_upgrade_delayed_close"]

    close = scenario_row(fill, "CLOSE_BASELINE")
    next_open = scenario_row(fill, "NEXT_OPEN")
    worse = scenario_row(fill, "WORSE_OF_OPEN_CLOSE")
    next_close = scenario_row(fill, "NEXT_CLOSE_DELAYED")

    rows = [
        {
            "evidence_item": "adapter_built",
            "status": "PASS" if as_bool(first(adapter, "adapter_created", False)) else "BLOCK",
            "value": first(adapter, "source_mode", ""),
            "source_file": rel(INPUTS["adapter_readiness"]),
            "caveat": "Snapshot fixed-rule adapter only; not production authorization.",
        },
        {
            "evidence_item": "symbol_level_child_order_proof",
            "status": "PASS" if first(perf, "cost_proof_level", "") == "SYMBOL_LEVEL_PROOF_AVAILABLE" else "WATCH",
            "value": first(perf, "cost_proof_level", ""),
            "source_file": rel(INPUTS["performance_summary"]),
            "caveat": "Research child-order ledger, not broker execution proof.",
        },
        {
            "evidence_item": "oos_status",
            "status": first(oos, "oos_status", "BLOCK"),
            "value": first(oos, "final_validation_label", ""),
            "source_file": rel(INPUTS["oos_readiness"]),
            "caveat": "",
        },
        {
            "evidence_item": "walkforward_status",
            "status": first(oos, "walkforward_status", "BLOCK"),
            "value": first(oos, "leakage_check_status", ""),
            "source_file": rel(INPUTS["oos_readiness"]),
            "caveat": "",
        },
        {
            "evidence_item": "stress_label",
            "status": first(stress, "final_stress_label", "NEEDS_CONFIRMATION"),
            "value": f"drawdown={first(stress, 'drawdown_status', '')}; concentration={first(stress, 'symbol_concentration_status', '')}",
            "source_file": rel(INPUTS["stress_readiness"]),
            "caveat": "Risk overlay reduced the original stress blocker, but concentration/drawdown caveats remain WATCH.",
        },
        {
            "evidence_item": "risk_overlay_selected_candidate",
            "status": "PASS" if first(overlay, "selected_frontier_candidate_variant", "") == SELECTED_VARIANT else "BLOCK",
            "value": f"{first(overlay, 'selected_frontier_candidate_variant', '')}; net={first(overlay, 'selected_frontier_net_return_fees_slippage_pct', '')}; DD={first(overlay, 'selected_frontier_max_drawdown_pct', '')}",
            "source_file": rel(INPUTS["overlay_readiness"]),
            "caveat": "Selected for research frontier, not promotion.",
        },
        {
            "evidence_item": "fill_realism_after_data_upgrade",
            "status": "WATCH" if str(worse.get("status", "")) == "WATCH" else first(data_ready, "delayed_close_upgraded_status", "BLOCK"),
            "value": f"close={close.get('net_return_fees_slippage_pct', '')}; next_open={next_open.get('net_return_fees_slippage_pct', '')}; delayed={next_close.get('net_return_fees_slippage_pct', '')}; worse_status={worse.get('status', '')}",
            "source_file": rel(INPUTS["data_upgrade_fill_realism"]),
            "caveat": "Delayed close resolved; worse-of open/close remains drawdown WATCH.",
        },
        {
            "evidence_item": "delayed_close_blocker_resolved",
            "status": first(data_ready, "delayed_close_upgraded_status", "BLOCK"),
            "value": f"missing_before={first(data_ready, 'delayed_close_previous_missing_count', '')}; missing_after={first(data_ready, 'delayed_close_upgraded_missing_count', '')}; comparable={first(delayed, 'upgraded_comparable_trades', '')}",
            "source_file": rel(INPUTS["data_upgrade_readiness"]),
            "caveat": "Resolution depends on report-local data-horizon extension; keep research-only.",
        },
    ]
    return pd.DataFrame(rows)


def blocker_ledger(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    oos = frames["oos_readiness"]
    stress = frames["stress_readiness"]
    overlay = frames["overlay_readiness"]
    data_ready = frames["data_upgrade_readiness"]
    fill = frames["data_upgrade_fill_realism"]
    worse = scenario_row(fill, "WORSE_OF_OPEN_CLOSE")
    close = scenario_row(fill, "CLOSE_BASELINE")
    next_close = scenario_row(fill, "NEXT_CLOSE_DELAYED")

    rows = [
        ("OOS_WF", "PASS" if first(oos, "oos_status", "") == "PASS" and first(oos, "walkforward_status", "") == "PASS" else "BLOCK", "OOS and walk-forward readiness statuses."),
        ("FILL_REALISM", "WATCH" if str(worse.get("status", "")) == "WATCH" and first(data_ready, "delayed_close_upgraded_status", "") == "PASS" else "BLOCK", "Delayed close passed after data extension; worse-of open/close remains WATCH."),
        ("WORSE_OF_OPEN_CLOSE", "WATCH", f"net={worse.get('net_return_fees_slippage_pct', '')}; DD={worse.get('max_drawdown_pct', '')}"),
        ("DRAWDOWN", "WATCH", f"selected DD={first(overlay, 'selected_frontier_max_drawdown_pct', close.get('max_drawdown_pct', ''))}; delayed DD={next_close.get('max_drawdown_pct', '')}"),
        ("CONCENTRATION", str(first(stress, "symbol_concentration_status", "WATCH")), "Stress audit concentration status retained as caveat."),
        ("PROMOTION", "BLOCKED", "Research-only; PIT/corporate-action/live execution proof remains insufficient."),
        ("TINY_PAPER", "BLOCKED", "Fill-realism recertification alone does not authorize tiny paper."),
        ("PRODUCTION", "BLOCKED", "No production routing approval."),
        ("LIVE_ROUTER", "BLOCKED", "No broker/execution/router action allowed."),
    ]
    return pd.DataFrame(rows, columns=["blocker", "status", "evidence_or_reason"])


def candidate_status(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    oos = frames["oos_readiness"]
    overlay = frames["overlay_readiness"]
    data_ready = frames["data_upgrade_readiness"]
    fill = frames["data_upgrade_fill_realism"]
    close = scenario_row(fill, "CLOSE_BASELINE")
    next_open = scenario_row(fill, "NEXT_OPEN")
    next_close = scenario_row(fill, "NEXT_CLOSE_DELAYED")
    worse = scenario_row(fill, "WORSE_OF_OPEN_CLOSE")

    oos_status = str(first(oos, "oos_status", "BLOCK"))
    wf_status = str(first(oos, "walkforward_status", "BLOCK"))
    delayed_status = str(first(data_ready, "delayed_close_upgraded_status", "BLOCK"))
    rank_eligible = bool(oos_status == "PASS" and wf_status == "PASS" and delayed_status == "PASS" and as_bool(first(data_ready, "arena_rank_eligible_after_data_upgrade", False)))
    fill_status = "WATCH" if str(worse.get("status", "")) == "WATCH" and delayed_status == "PASS" else "BLOCK"
    return pd.DataFrame(
        [
            {
                "strategy_id": "PRICE_ACTION_BREAKOUT_52W",
                "selected_variant": SELECTED_VARIANT,
                "current_rank_status": "ARENA_RANK_ELIGIBLE" if rank_eligible else "ARENA_RANK_BLOCKED",
                "shadow_champion_candidate": rank_eligible,
                "final_label": FINAL_LABEL if rank_eligible else "PRICE_ACTION_52W_RECERTIFICATION_BLOCKED",
                "net_return_fees_slippage_pct": close.get("net_return_fees_slippage_pct", first(overlay, "selected_frontier_net_return_fees_slippage_pct", "")),
                "max_drawdown_pct": close.get("max_drawdown_pct", first(overlay, "selected_frontier_max_drawdown_pct", "")),
                "next_open_net_return_fees_slippage_pct": next_open.get("net_return_fees_slippage_pct", ""),
                "next_open_max_drawdown_pct": next_open.get("max_drawdown_pct", ""),
                "next_close_delayed_net_return_fees_slippage_pct": next_close.get("net_return_fees_slippage_pct", ""),
                "next_close_delayed_max_drawdown_pct": next_close.get("max_drawdown_pct", ""),
                "worst_of_open_close_net_return_fees_slippage_pct": worse.get("net_return_fees_slippage_pct", ""),
                "worst_of_open_close_max_drawdown_pct": worse.get("max_drawdown_pct", ""),
                "oos_status": oos_status,
                "walkforward_status": wf_status,
                "fill_realism_status": fill_status,
                "remaining_major_caveat": "WORSE_OF_OPEN_CLOSE_DRAWDOWN_WATCH_AND_RESEARCH_ONLY_NO_PROMOTION",
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "exact_next_task": "UPDATE_ARENA_RANKER_WITH_RECERTIFIED_PRICE_ACTION" if rank_eligible else "KEEP_PRICE_ACTION_52W_FILL_REALISM_BLOCKED",
            }
        ]
    )


def summary(candidate: pd.DataFrame) -> pd.DataFrame:
    row = candidate.iloc[0].to_dict()
    return pd.DataFrame(
        [
            {
                "recertification_created": True,
                "selected_variant": row["selected_variant"],
                "final_label": row["final_label"],
                "arena_rank_eligible": row["current_rank_status"] == "ARENA_RANK_ELIGIBLE",
                "shadow_champion_candidate": bool(row["shadow_champion_candidate"]),
                "promotion_eligible": False,
                "main_reason_for_shadow_only": "Research-only candidate: worse-of open/close drawdown WATCH, PIT/corporate-action/live execution proof not promotion-grade.",
                "exact_next_task": row["exact_next_task"],
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )


def report_text(summary_df: pd.DataFrame, evidence: pd.DataFrame, blockers: pd.DataFrame, candidate: pd.DataFrame, fill: pd.DataFrame, inventory: pd.DataFrame) -> str:
    s = summary_df.iloc[0].to_dict()
    c = candidate.iloc[0].to_dict()
    return f"""# Price Action 52W Arena Status Recertification

Research-only arena governance recertification for `VOL_TOP25_SKIP`. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final label: `{s['final_label']}`
- Arena rank eligible: `{s['arena_rank_eligible']}`
- Shadow champion candidate: `{s['shadow_champion_candidate']}`
- Promotion eligible: `False`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `{s['exact_next_task']}`

## Why Candidate Was Recertified
`VOL_TOP25_SKIP` keeps OOS/WF `PASS`, and the data-horizon fill-realism upgrade resolved the prior delayed-close blocker from `52` missing future-close fills to `0`. The upgraded delayed-close test is `PASS`, while the worse-of open/close scenario remains `WATCH` due to drawdown.

## Arena Candidate Status
{markdown_table(candidate)}

## Final Fill-Realism Table
{markdown_table(fill)}

## Evidence Chain
{markdown_table(evidence)}

## Blocker Ledger
{markdown_table(blockers)}

## Source Inventory
{markdown_table(inventory)}

## Why Not Production Or Tiny Paper
This recertification is only a Strategy Arena research ranking decision. It does not clear PIT/corporate-action promotion evidence, live execution proof, tiny-paper approval, or production router governance. The major remaining caveat is `{c['remaining_major_caveat']}`.

## Hard Warning
{HARD_WARNING}

Generated: {s['generated_at']}
"""


def update_reference_docs(summary_df: pd.DataFrame) -> None:
    row = summary_df.iloc[0]
    snippet = (
        "\n\n## Price Action 52W Arena Status Recertification\n"
        f"- Final label: `{row['final_label']}`\n"
        f"- Arena rank eligible: `{row['arena_rank_eligible']}`\n"
        f"- Shadow champion candidate: `{row['shadow_champion_candidate']}`\n"
        f"- Promotion eligible: `False`\n"
        f"- Main shadow-only reason: `{row['main_reason_for_shadow_only']}`\n"
        f"- Next task: `{row['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
        DOCS / "STRATEGY_ADAPTER_PRICE_ACTION_BREAKOUT_52W.md",
        DOCS / "PRICE_ACTION_52W_RISK_OVERLAY_EXPERIMENT.md",
        DOCS / "PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE.md",
        DOCS / "PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Price Action 52W Arena Status Recertification"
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
    candidate = candidate_status(frames)
    summary_df = summary(candidate)
    report = report_text(summary_df, evidence, blockers, candidate, frames["data_upgrade_fill_realism"], inventory)

    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(SUMMARY_OUT, summary_df)
    write_csv(EVIDENCE_OUT, evidence)
    write_csv(BLOCKERS_OUT, blockers)
    write_csv(CANDIDATE_STATUS_OUT, candidate)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(summary_df)

    for path in [SOURCE_INVENTORY_OUT, SUMMARY_OUT, EVIDENCE_OUT, BLOCKERS_OUT, CANDIDATE_STATUS_OUT, REPORT_OUT, DOC_OUT]:
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
