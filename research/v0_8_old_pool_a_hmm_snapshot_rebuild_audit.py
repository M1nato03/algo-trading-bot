"""Audit whether Old Pool A and HMM can be rebuilt from the V0.8 research snapshot.

Research/reporting only. This script writes only to
reports/full_system_replay_snapshot_components/ and a curated strategy dossier.
It does not call broker/execution code, place orders, mutate production JSON
state, modify dashboard runtime state, overwrite archive canonical files, or
touch root data_cache.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "full_system_replay_snapshot_components"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_OLD_POOL_A_HMM_SNAPSHOT_REBUILD_AUDIT.md"

SNAPSHOT_DATA_DIR = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
COMPONENT_INVENTORY = OUT_DIR / "v0_8_component_snapshot_source_inventory.csv"
COMPONENT_METRICS = OUT_DIR / "v0_8_component_snapshot_metrics.csv"
COMPONENT_READINESS = REPORTS / "governance" / "v0_8_component_snapshot_rebuild_readiness.csv"

ARCHIVE = ROOT / "archive"
PIT_REPORTS = REPORTS / "pit_universe"
POOL_A_REPORTS = REPORTS / "pool_a_champion_adapter"
HMM_REPORTS = REPORTS / "hmm_regime"

OLD_POOL_A_SOURCE_INVENTORY_OUT = OUT_DIR / "v0_8_old_pool_a_hmm_snapshot_source_inventory.csv"
OLD_POOL_A_PLAN_OUT = OUT_DIR / "v0_8_old_pool_a_snapshot_rebuild_plan.csv"
HMM_PLAN_OUT = OUT_DIR / "v0_8_hmm_snapshot_refresh_plan.csv"
OLD_POOL_A_ACTIONS_OUT = OUT_DIR / "v0_8_old_pool_a_snapshot_rebuild_actions.csv"
HMM_ACTIONS_OUT = OUT_DIR / "v0_8_hmm_snapshot_refresh_actions.csv"
READINESS_OUT = OUT_DIR / "v0_8_old_pool_a_hmm_snapshot_rebuild_readiness.csv"
REPORT_OUT = OUT_DIR / "v0_8_old_pool_a_hmm_snapshot_rebuild_report.md"
OLD_POOL_A_CURVE_OUT = OUT_DIR / "v0_8_old_pool_a_snapshot_curve.csv"
HMM_POSTURE_OUT = OUT_DIR / "v0_8_hmm_snapshot_posture.csv"

OLD_POOL_A_DEPS = [
    ("snapshot_ohlcv_dir", SNAPSHOT_DATA_DIR, "snapshot data", True, False, "Snapshot OHLCV available for traded symbols."),
    ("authoritative_signal_csv", PIT_REPORTS / "old_pool_a_archived_oos_signals_export.csv", "signal surface", False, True, "Authoritative signals are exported from archive parquet, not rebuilt from snapshot."),
    ("authoritative_signal_manifest", PIT_REPORTS / "old_pool_a_archived_oos_signals_export_manifest.csv", "signal surface manifest", False, True, "Manifest proves archive export, not snapshot-native signal generation."),
    ("archive_signal_parquet", ARCHIVE / "walk_forward_oos_signals.parquet", "archive canonical signal surface", False, True, "Canonical archive dependency; must not be overwritten."),
    ("archive_model_json", ARCHIVE / "xgboost_meta_classifier.json", "trained model", False, True, "Model exists but snapshot-native prediction wrapper is not certified."),
    ("archive_master_history_parquet", ARCHIVE / "nifty50_master_history.parquet", "archive canonical OHLCV/features", False, True, "Canonical archive dependency; not snapshot data."),
    ("exact_simulator_code", ARCHIVE / "walk_forward_portfolio_sim.py", "simulator loop", False, True, "Archive simulator writes canonical outputs if run directly."),
    ("read_only_trace_wrapper", ROOT / "research" / "old_pool_a_archived_simulator_trace_wrapper.py", "safe simulator trace wrapper", False, False, "Read-only wrapper exists but is not snapshot-data-dir-native."),
    ("pit_clean_full_span_script", ROOT / "research" / "old_pool_a_pit_clean_full_span_replay.py", "PIT-clean replay script", False, False, "Research script hardcodes root data_cache plus archive raw cache, not snapshot data dir."),
    ("pit_membership", PIT_REPORTS / "pit_index_membership.csv", "PIT membership", True, False, "PIT membership evidence is report data, but coverage remains incomplete."),
    ("shadow_baseline_certification", PIT_REPORTS / "old_pool_a_shadow_baseline_certification_summary.csv", "certified baseline", False, False, "Certification supports reference use, not snapshot-native rebuild."),
    ("full_span_pit_curve", PIT_REPORTS / "old_pool_a_pit_clean_full_span_equity_curve.csv", "PIT-clean full span curve", False, False, "Existing research curve is not generated from snapshot data dir."),
]

HMM_DEPS = [
    ("snapshot_nifty", SNAPSHOT_DATA_DIR / "NIFTY.csv", "market series", True, False, "Snapshot NIFTY close is available."),
    ("hmm_train_expanding_script", ROOT / "research" / "hmm_train_expanding_persistence.py", "train-expanding persistence", False, False, "Script has no data-dir argument and uses existing tuning/base helpers."),
    ("hmm_tuning_script", ROOT / "research" / "hmm_bull_confirmation_tuning_experiment.py", "feature/tuning logic", False, False, "Feature builder source exists, but snapshot-native wrapper is not certified here."),
    ("persisted_daily_posture", HMM_REPORTS / "hmm_3_train_expanding_daily_posture.csv", "persisted posture", False, False, "Current V0.8 consumes persisted posture; this remains a persisted dependency."),
    ("persisted_daily_states", HMM_REPORTS / "hmm_3_train_expanding_daily_states.csv", "persisted states", False, False, "Persisted state output exists but is not refreshed from snapshot."),
    ("current_posture_refresh_script", ROOT / "research" / "hmm_current_posture_refresh.py", "current posture refresh", False, False, "Refresh script exists but is not a full train-expanding snapshot rerun wrapper."),
    ("hmm_validation_report", REPORTS / "hmm" / "hmm_regime_detector_validation_report.csv", "validation report", False, False, "Validation labels HMM shadow-only/hard-gate blocked."),
]


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except Exception:
        return str(path)


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    view = df.fillna("").copy()
    for col in view.columns:
        view[col] = view[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(view.columns.astype(str)) + " |"
    sep = "| " + " | ".join(["---"] * len(view.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in view.to_numpy(dtype=str)]
    return "\n".join([header, sep, *rows])


def inspect_path(path: Path) -> dict[str, Any]:
    row: dict[str, Any] = {
        "path": rel(path),
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() and path.is_file() else "",
        "row_count": "",
        "date_column": "",
        "min_date": "",
        "max_date": "",
        "columns": "",
    }
    if not path.exists():
        return row
    if path.is_dir():
        files = list(path.glob("*.csv"))
        row["row_count"] = len(files)
        row["columns"] = "csv_files"
        return row
    if path.suffix.lower() != ".csv":
        return row
    df = read_csv(path)
    if df.empty:
        return row
    row["row_count"] = len(df)
    row["columns"] = ",".join(map(str, df.columns[:16]))
    for col in ["Date", "date", "entry_date", "signal_date", "order_date", "train_end"]:
        if col in df.columns:
            dates = pd.to_datetime(df[col], errors="coerce").dropna()
            row["date_column"] = col
            if not dates.empty:
                row["min_date"] = dates.min().date().isoformat()
                row["max_date"] = dates.max().date().isoformat()
            break
    return row


def inventory_rows() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for scope, deps in [("OLD_POOL_A", OLD_POOL_A_DEPS), ("HMM", HMM_DEPS)]:
        for name, path, role, snapshot_compatible, archive_dependency, note in deps:
            info = inspect_path(path)
            blocker = ""
            mutation_risk = "LOW_READ_ONLY"
            if archive_dependency:
                blocker = "ARCHIVE_CANONICAL_DEPENDENCY"
                mutation_risk = "ARCHIVE_CANONICAL_READ_ONLY_DO_NOT_RUN_MAIN"
            if not snapshot_compatible and not blocker:
                blocker = "NOT_SNAPSHOT_NATIVE"
            rows.append(
                {
                    "scope": scope,
                    "dependency": name,
                    "role": role,
                    **info,
                    "snapshot_compatible": bool(snapshot_compatible),
                    "archive_canonical_dependency": bool(archive_dependency),
                    "mutation_risk": mutation_risk,
                    "blocker": blocker,
                    "notes": note,
                }
            )
    return pd.DataFrame(rows)


def old_pool_a_decision(inventory: pd.DataFrame) -> str:
    old = inventory[inventory["scope"] == "OLD_POOL_A"]
    missing = old[~old["exists"].astype(bool)]
    if not missing.empty:
        return "OLD_POOL_A_SNAPSHOT_REBUILD_BLOCKED"
    if old["archive_canonical_dependency"].astype(bool).any():
        return "OLD_POOL_A_REQUIRES_ARCHIVE_CANONICAL_DEPENDENCY"
    if (~old["snapshot_compatible"].astype(bool)).any():
        return "OLD_POOL_A_REQUIRES_ARCHIVED_SIGNAL_SURFACE"
    return "OLD_POOL_A_SNAPSHOT_REBUILD_READY"


def hmm_decision(inventory: pd.DataFrame) -> str:
    hmm = inventory[inventory["scope"] == "HMM"]
    missing = hmm[~hmm["exists"].astype(bool)]
    if not missing.empty:
        return "HMM_SNAPSHOT_REFRESH_BLOCKED"
    if (~hmm["snapshot_compatible"].astype(bool)).any():
        return "HMM_REQUIRES_RETRAIN_WRAPPER"
    return "HMM_SNAPSHOT_REFRESH_READY"


def build_old_plan(inventory: pd.DataFrame, decision: str) -> pd.DataFrame:
    old = inventory[inventory["scope"] == "OLD_POOL_A"].copy()
    rows = []
    for _, dep in old.iterrows():
        if decision == "OLD_POOL_A_SNAPSHOT_REBUILD_READY":
            action = "REBUILD_FROM_SNAPSHOT"
        elif dep["archive_canonical_dependency"]:
            action = "BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY"
        elif not dep["snapshot_compatible"]:
            action = "BLOCKED_NOT_SNAPSHOT_NATIVE"
        else:
            action = "AVAILABLE_SNAPSHOT_INPUT"
        rows.append(
            {
                "dependency": dep["dependency"],
                "path": dep["path"],
                "exists": dep["exists"],
                "snapshot_compatible": dep["snapshot_compatible"],
                "archive_canonical_dependency": dep["archive_canonical_dependency"],
                "planned_action": action,
                "blocker": dep["blocker"],
                "notes": dep["notes"],
            }
        )
    return pd.DataFrame(rows)


def build_hmm_plan(inventory: pd.DataFrame, decision: str) -> pd.DataFrame:
    hmm = inventory[inventory["scope"] == "HMM"].copy()
    rows = []
    for _, dep in hmm.iterrows():
        if decision == "HMM_SNAPSHOT_REFRESH_READY":
            action = "REFRESH_FROM_SNAPSHOT"
        elif dep["dependency"] == "snapshot_nifty" and dep["snapshot_compatible"]:
            action = "AVAILABLE_SNAPSHOT_INPUT"
        elif dep["dependency"] in {"hmm_train_expanding_script", "hmm_tuning_script"}:
            action = "REQUIRES_SNAPSHOT_DATA_DIR_WRAPPER"
        elif dep["dependency"].startswith("persisted"):
            action = "KEEP_PERSISTED_REFERENCE_ONLY"
        else:
            action = "BLOCKED_NOT_SNAPSHOT_NATIVE"
        rows.append(
            {
                "dependency": dep["dependency"],
                "path": dep["path"],
                "exists": dep["exists"],
                "snapshot_compatible": dep["snapshot_compatible"],
                "planned_action": action,
                "blocker": dep["blocker"],
                "notes": dep["notes"],
            }
        )
    return pd.DataFrame(rows)


def build_actions(plan: pd.DataFrame, kind: str, ready: bool) -> pd.DataFrame:
    rows = []
    for _, item in plan.iterrows():
        can_use = bool(item["exists"]) and bool(item["snapshot_compatible"])
        status = "COMPLETED" if ready else "NOT_REBUILT"
        if not ready and can_use:
            status = "INPUT_AVAILABLE"
        rows.append(
            {
                "scope": kind,
                "dependency": item["dependency"],
                "action_taken": item["planned_action"],
                "action_status": status,
                "output_file": rel(OLD_POOL_A_CURVE_OUT if kind == "OLD_POOL_A" else HMM_POSTURE_OUT),
                "output_written": False,
                "mutation_performed": False,
                "notes": item["notes"],
            }
        )
    return pd.DataFrame(rows)


def build_readiness(old_decision: str, hmm_decision_value: str) -> pd.DataFrame:
    old_ready = old_decision == "OLD_POOL_A_SNAPSHOT_REBUILD_READY"
    hmm_ready = hmm_decision_value == "HMM_SNAPSHOT_REFRESH_READY"
    old_rebuilt = False
    hmm_refreshed = False
    certified_reference_dependency = not old_ready
    persisted_hmm_dependency = not hmm_ready
    caveat = not (old_rebuilt and hmm_refreshed)
    if old_rebuilt and hmm_refreshed:
        mode = "FULL_SNAPSHOT_REBUILT"
        next_task = "RECERTIFY_V0_8_AFTER_OLD_POOL_A_HMM_SNAPSHOT_REBUILD"
    elif not old_ready:
        mode = "PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE_AND_PERSISTED_HMM"
        next_task = "BUILD_OLD_POOL_A_SNAPSHOT_SIGNAL_SURFACE"
    elif not hmm_ready:
        mode = "PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE_AND_PERSISTED_HMM"
        next_task = "BUILD_HMM_SNAPSHOT_RETRAIN_WRAPPER"
    else:
        mode = "REBUILD_BLOCKED"
        next_task = "STOP_AT_SHADOW_WITH_COMPONENT_CAVEAT"
    blockers = []
    if not old_ready:
        blockers.append(f"Old Pool A: {old_decision}")
    if not hmm_ready:
        blockers.append(f"HMM: {hmm_decision_value}")
    return pd.DataFrame(
        [
            {
                "old_pool_a_snapshot_rebuilt": bool(old_rebuilt),
                "old_pool_a_rebuild_decision": old_decision,
                "hmm_snapshot_refreshed": bool(hmm_refreshed),
                "hmm_refresh_decision": hmm_decision_value,
                "certified_reference_dependency": bool(certified_reference_dependency),
                "persisted_hmm_dependency": bool(persisted_hmm_dependency),
                "component_curve_caveat_after_audit": bool(caveat),
                "final_component_curve_source_mode": mode,
                "exact_blocker": "; ".join(blockers),
                "exact_next_task": next_task,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "hard_warning": "This does not authorize live trading, broker execution, tiny paper, or production routing.",
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )


def build_report(
    inventory: pd.DataFrame,
    old_plan: pd.DataFrame,
    hmm_plan: pd.DataFrame,
    old_actions: pd.DataFrame,
    hmm_actions: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    row = readiness.iloc[0]
    lines = [
        "# V0.8 Old Pool A / HMM Snapshot Rebuild Audit",
        "",
        "Research-only snapshot compatibility audit. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.",
        "",
        "## Executive Verdict",
        f"- Old Pool A rebuild decision: `{row['old_pool_a_rebuild_decision']}`",
        f"- HMM refresh decision: `{row['hmm_refresh_decision']}`",
        f"- Old Pool A snapshot rebuilt: `{row['old_pool_a_snapshot_rebuilt']}`",
        f"- HMM snapshot refreshed: `{row['hmm_snapshot_refreshed']}`",
        f"- Component-curve caveat after audit: `{row['component_curve_caveat_after_audit']}`",
        f"- Final component curve source mode: `{row['final_component_curve_source_mode']}`",
        f"- Tiny paper allowed: `{row['tiny_paper_allowed']}`",
        f"- Production allowed: `{row['production_allowed']}`",
        f"- Live router allowed: `{row['live_router_allowed']}`",
        f"- Hard warning: `{row['hard_warning']}`",
        "",
        "Old Pool A cannot be honestly marked snapshot-native from the current repo state because its authoritative signal surface is an archive-derived artifact and the safe full-span replay scripts are not parameterized to consume the V0.8 research snapshot directory. HMM cannot be marked snapshot-refreshed because the train-expanding persistence chain has no snapshot data-dir wrapper and the persisted posture remains the current dependency.",
        "",
        "## Old Pool A Rebuild Plan",
        markdown_table(old_plan),
        "",
        "## HMM Refresh Plan",
        markdown_table(hmm_plan),
        "",
        "## Old Pool A Actions",
        markdown_table(old_actions),
        "",
        "## HMM Actions",
        markdown_table(hmm_actions),
        "",
        "## Source Inventory",
        markdown_table(inventory),
        "",
        "## Readiness Summary",
        markdown_table(readiness),
        "",
        "## What Can Be Safely Rebuilt",
        "Snapshot OHLCV inputs can be used by future wrappers. No Old Pool A snapshot curve or HMM snapshot posture was emitted because the full dependency chain is not snapshot-native yet.",
        "",
        "## Remaining Dependencies",
        "- Old Pool A still depends on certified/archive-derived signal surface and exact simulator assumptions.",
        "- HMM still depends on persisted HMM_3_TRAIN_EXPANDING posture.",
        "- V0.8 remains shadow-only with the component-curve caveat.",
        "",
        "## Exact Next Task",
        str(row["exact_next_task"]),
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    inventory = inventory_rows()
    old_decision = old_pool_a_decision(inventory)
    hmm_decision_value = hmm_decision(inventory)
    old_plan = build_old_plan(inventory, old_decision)
    hmm_plan = build_hmm_plan(inventory, hmm_decision_value)
    old_actions = build_actions(old_plan, "OLD_POOL_A", old_decision == "OLD_POOL_A_SNAPSHOT_REBUILD_READY")
    hmm_actions = build_actions(hmm_plan, "HMM", hmm_decision_value == "HMM_SNAPSHOT_REFRESH_READY")
    readiness = build_readiness(old_decision, hmm_decision_value)
    report = build_report(inventory, old_plan, hmm_plan, old_actions, hmm_actions, readiness)

    inventory.to_csv(OLD_POOL_A_SOURCE_INVENTORY_OUT, index=False)
    old_plan.to_csv(OLD_POOL_A_PLAN_OUT, index=False)
    hmm_plan.to_csv(HMM_PLAN_OUT, index=False)
    old_actions.to_csv(OLD_POOL_A_ACTIONS_OUT, index=False)
    hmm_actions.to_csv(HMM_ACTIONS_OUT, index=False)
    readiness.to_csv(READINESS_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    print(f"Wrote Old Pool A / HMM snapshot rebuild audit to {OUT_DIR}")
    print(readiness.to_string(index=False))


if __name__ == "__main__":
    main()
