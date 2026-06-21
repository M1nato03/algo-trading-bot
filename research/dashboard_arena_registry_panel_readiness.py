"""Validate the read-only Dashboard Arena Registry Panel.

The validator reads source files and generated registry reports only. It writes
its own research readiness outputs under reports/strategy_arena.
"""

from __future__ import annotations

import subprocess
from datetime import datetime
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DASHBOARD = ROOT / "dashboard_v2.py"
REGISTRY_DIR = ROOT / "reports" / "strategy_arena" / "candidate_registry_expansion"
OUT = ROOT / "reports" / "strategy_arena" / "dashboard_registry_panel"
READINESS_OUT = OUT / "dashboard_registry_panel_readiness.csv"
REPORT_OUT = OUT / "dashboard_registry_panel_report.md"

REGISTRY_FILES = {
    "expanded_registry": (
        REGISTRY_DIR / "arena_candidate_registry_expanded.csv",
        {
            "strategy_id",
            "family",
            "current_status",
            "arena_rank_eligible",
            "promotion_eligible",
            "priority",
            "blockers",
            "exact_next_task",
        },
    ),
    "family_taxonomy": (
        REGISTRY_DIR / "arena_candidate_family_taxonomy.csv",
        {"family", "candidate_count"},
    ),
    "readiness_matrix": (
        REGISTRY_DIR / "arena_candidate_readiness_matrix.csv",
        {"strategy_id", "current_status", "arena_rank_eligible"},
    ),
    "adapter_backlog": (
        REGISTRY_DIR / "arena_candidate_adapter_backlog.csv",
        {"strategy_id", "priority", "next_required_adapter", "exact_next_task"},
    ),
    "governance_blockers": (
        REGISTRY_DIR / "arena_candidate_governance_blockers.csv",
        {"strategy_id", "blocker", "blocker_category"},
    ),
    "priority_queue": (
        REGISTRY_DIR / "arena_candidate_priority_queue.csv",
        {"queue_rank", "strategy_id", "priority", "current_status"},
    ),
    "registry_readiness": (
        REGISTRY_DIR / "arena_candidate_registry_readiness.csv",
        {
            "candidate_count",
            "rank_ready_count",
            "watch_count",
            "governance_blocked_count",
            "recommended_next_task",
            "final_registry_label",
        },
    ),
}

FORBIDDEN_CHANGED_NAMES = {
    "paper_trades.json",
    "master_regime.json",
    "approved_universe.json",
    "dip_buyer_trades.json",
    "monthly_report.json",
    "dip_buyer_status.json",
    "portfolio_summary.json",
    "equity_history.json",
}
PANEL_FORBIDDEN_TOKENS = {
    "safe_write_json(",
    "save_json(",
    "execution_router",
    "place_order",
    "broker.",
    "paper_trader",
    "DASHBOARD_WRITE_SNAPSHOT",
}
FINAL_LABEL = "ARENA_DASHBOARD_REGISTRY_PANEL_READ_ONLY_READY"
EXACT_NEXT_TASK = "BUILD_PRICE_ACTION_52W_OOS_DEEP_DIVE"
HARD_WARNING = (
    "This dashboard is research-only and does not authorize live trading, broker "
    "execution, tiny paper, or production routing."
)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def changed_paths() -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--name-only"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    return [line.strip().replace("\\", "/") for line in result.stdout.splitlines() if line.strip()]


def markdown_table(frame: pd.DataFrame) -> str:
    view = frame.fillna("").astype(str)
    lines = [
        "| " + " | ".join(view.columns) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(row[col].replace("|", "/") for col in view.columns) + " |")
    return "\n".join(lines)


def main() -> None:
    dashboard_text = DASHBOARD.read_text(encoding="utf-8")
    start_marker = "# TAB 8 — STRATEGY ARENA REGISTRY (READ-ONLY)"
    end_marker = "# SECTION 4 — SIDEBAR: MANUAL OVERRIDES"
    source_updated = start_marker in dashboard_text and "Strategy Arena Registry" in dashboard_text
    panel_source = ""
    if source_updated and end_marker in dashboard_text:
        panel_source = dashboard_text.split(start_marker, 1)[1].split(end_marker, 1)[0]

    checks = []
    all_files_exist = True
    all_columns_exist = True
    for source_name, (path, required_columns) in REGISTRY_FILES.items():
        frame = read_csv(path)
        missing_columns = sorted(required_columns - set(frame.columns))
        exists = path.exists() and path.stat().st_size > 0 and not frame.empty
        columns_ok = exists and not missing_columns
        all_files_exist &= exists
        all_columns_exist &= columns_ok
        checks.append(
            {
                "check": f"registry_source_{source_name}",
                "status": "PASS" if columns_ok else "FAIL",
                "detail": (
                    f"{path.relative_to(ROOT)}; rows={len(frame)}"
                    if columns_ok
                    else f"missing_or_invalid; missing_columns={missing_columns}"
                ),
            }
        )

    changed = changed_paths()
    forbidden_changed = [
        path
        for path in changed
        if Path(path).name in FORBIDDEN_CHANGED_NAMES
        or path.startswith("data_cache/")
        or path.startswith("archive/")
    ]
    panel_forbidden = sorted(token for token in PANEL_FORBIDDEN_TOKENS if token in panel_source)
    permissions_blocked = all(
        token in panel_source
        for token in ['metric("Promotion", "BLOCKED")', 'metric("Tiny paper", "BLOCKED")',
                      'metric("Production", "BLOCKED")', 'metric("Live router", "BLOCKED")']
    )
    required_views = all(
        label in panel_source
        for label in [
            "Top Priority Queue",
            "Rank-ready Shadow Candidates",
            "WATCH Alternates",
            "Governance/PIT Blocked Candidates",
            "Adapter Backlog",
            "Full Candidate Registry",
        ]
    )
    required_filters = all(
        label in panel_source
        for label in [
            '"Priority"',
            '"Family"',
            '"Status"',
            '"Arena rank eligible"',
            '"Promotion eligible"',
            '"Blocker type"',
        ]
    )
    graceful_missing_behavior = (
        "python research/arena_candidate_registry_expansion.py" in panel_source
    )

    checks.extend(
        [
            {
                "check": "dashboard_source_updated",
                "status": "PASS" if source_updated else "FAIL",
                "detail": "dashboard_v2.py contains the read-only Strategy Arena Registry tab",
            },
            {
                "check": "required_tables_present",
                "status": "PASS" if required_views else "FAIL",
                "detail": "six requested registry table views",
            },
            {
                "check": "required_filters_present",
                "status": "PASS" if required_filters else "FAIL",
                "detail": "priority/family/status/rank/promotion/blocker filters",
            },
            {
                "check": "permissions_visibly_blocked",
                "status": "PASS" if permissions_blocked else "FAIL",
                "detail": "promotion/tiny-paper/production/live-router cards are BLOCKED",
            },
            {
                "check": "graceful_missing_file_behavior",
                "status": "PASS" if graceful_missing_behavior else "FAIL",
                "detail": "missing reports direct user to rebuild the registry",
            },
            {
                "check": "panel_has_no_mutation_or_execution_tokens",
                "status": "PASS" if not panel_forbidden else "FAIL",
                "detail": "none" if not panel_forbidden else ";".join(panel_forbidden),
            },
            {
                "check": "forbidden_runtime_files_unchanged",
                "status": "PASS" if not forbidden_changed else "FAIL",
                "detail": "none" if not forbidden_changed else ";".join(forbidden_changed),
            },
        ]
    )
    checks_df = pd.DataFrame(checks)
    ready = bool(
        source_updated
        and all_files_exist
        and all_columns_exist
        and required_views
        and required_filters
        and permissions_blocked
        and graceful_missing_behavior
        and not panel_forbidden
        and not forbidden_changed
    )

    registry = read_csv(REGISTRY_FILES["expanded_registry"][0])
    registry_ready = read_csv(REGISTRY_FILES["registry_readiness"][0])
    registry_row = registry_ready.iloc[0].to_dict() if not registry_ready.empty else {}
    readiness = pd.DataFrame(
        [
            {
                "dashboard_source_updated": source_updated,
                "registry_files_exist": all_files_exist,
                "required_columns_exist": all_columns_exist,
                "required_tables_present": required_views,
                "required_filters_present": required_filters,
                "permissions_visibly_blocked": permissions_blocked,
                "graceful_missing_file_behavior": graceful_missing_behavior,
                "panel_read_only": not panel_forbidden,
                "forbidden_runtime_files_modified": bool(forbidden_changed),
                "candidate_count": len(registry),
                "family_count": int(registry["family"].nunique()) if "family" in registry else 0,
                "recommended_registry_task": registry_row.get("recommended_next_task", ""),
                "exact_next_task": EXACT_NEXT_TASK,
                "dashboard_panel_ready": ready,
                "final_label": FINAL_LABEL if ready else "ARENA_DASHBOARD_REGISTRY_PANEL_BLOCKED",
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )

    OUT.mkdir(parents=True, exist_ok=True)
    readiness.to_csv(READINESS_OUT, index=False)
    REPORT_OUT.write_text(
        f"""# Dashboard Arena Registry Panel Readiness

Generated: {datetime.now().isoformat(timespec="seconds")}

## Verdict

`{"READY" if ready else "BLOCKED"}` — final label:
`{readiness.iloc[0]["final_label"]}`.

The active `dashboard_v2.py` now exposes a read-only Strategy Arena Registry tab
backed by the seven candidate-registry reports. The panel has no execution or
runtime-state mutation path.

## Validation checks

{markdown_table(checks_df)}

## Exact next task

`{EXACT_NEXT_TASK}`

## Hard warning

{HARD_WARNING}
""",
        encoding="utf-8",
    )
    if not ready:
        failed = checks_df[checks_df["status"].eq("FAIL")]["check"].tolist()
        raise RuntimeError(f"Dashboard Arena Registry Panel readiness failed: {failed}")


if __name__ == "__main__":
    main()
