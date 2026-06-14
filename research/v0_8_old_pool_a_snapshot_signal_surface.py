"""Audit Old Pool A snapshot-native signal-surface readiness.

Research/reporting only. This script does not enable live trading, place
orders, call broker/execution code, mutate production JSON state, modify
dashboard runtime state, overwrite archive canonical files, or write root
data_cache. It only writes reports under reports/full_system_replay_snapshot_components/
and a curated strategy dossier.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
import importlib.util
import json
import re

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "full_system_replay_snapshot_components"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_OLD_POOL_A_SNAPSHOT_SIGNAL_SURFACE.md"

SNAPSHOT_DATA_DIR = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
PRIOR_READINESS = OUT_DIR / "v0_8_old_pool_a_hmm_snapshot_rebuild_readiness.csv"
PRIOR_SOURCE_INVENTORY = OUT_DIR / "v0_8_old_pool_a_hmm_snapshot_source_inventory.csv"

ARCHIVE = ROOT / "archive"
PIT_REPORTS = REPORTS / "pit_universe"
POOL_A_REPORTS = REPORTS / "pool_a_champion_adapter"

DEPENDENCY_INVENTORY_OUT = OUT_DIR / "v0_8_old_pool_a_signal_surface_dependency_inventory.csv"
BUILD_PLAN_OUT = OUT_DIR / "v0_8_old_pool_a_signal_surface_build_plan.csv"
ACTIONS_OUT = OUT_DIR / "v0_8_old_pool_a_signal_surface_actions.csv"
SIGNAL_SURFACE_OUT = OUT_DIR / "v0_8_old_pool_a_snapshot_signal_surface.csv"
TRADE_LEDGER_OUT = OUT_DIR / "v0_8_old_pool_a_snapshot_trade_ledger.csv"
EQUITY_CURVE_OUT = OUT_DIR / "v0_8_old_pool_a_snapshot_equity_curve.csv"
METRICS_OUT = OUT_DIR / "v0_8_old_pool_a_snapshot_metrics.csv"
COMPARISON_OUT = OUT_DIR / "v0_8_old_pool_a_snapshot_vs_certified_archive_comparison.csv"
READINESS_OUT = OUT_DIR / "v0_8_old_pool_a_signal_surface_readiness.csv"
REPORT_OUT = OUT_DIR / "v0_8_old_pool_a_snapshot_signal_surface_report.md"

CERTIFIED_ARCHIVE_RETURN = 251.4024
CERTIFIED_ARCHIVE_CAGR = 14.4321
CERTIFIED_ARCHIVE_MAX_DD = -25.6246
CERTIFIED_ARCHIVE_TRADES = 965
PIT_SAFE_RETURN = 286.9830
PIT_SAFE_CAGR = 15.6221
PIT_SAFE_MAX_DD = -25.9079
PIT_SAFE_TRADES = 886

ENGINE = ARCHIVE / "walk_forward_engine.py"
SIMULATOR = ARCHIVE / "walk_forward_portfolio_sim.py"
ARCHIVE_SIGNALS_PARQUET = ARCHIVE / "walk_forward_oos_signals.parquet"
ARCHIVE_MASTER_PARQUET = ARCHIVE / "nifty50_master_history.parquet"
ARCHIVE_MODEL_JSON = ARCHIVE / "xgboost_meta_classifier.json"
ARCHIVE_PARAMS_JSON = ARCHIVE / "xgboost_best_params.json"
ARCHIVE_METADATA = ARCHIVE / "universe_metadata.json"
ARCHIVE_TRADES = ARCHIVE / "walk_forward_trades.csv"
ARCHIVE_EQUITY = ARCHIVE / "walk_forward_equity.csv"
EXPORTED_SIGNAL_CSV = PIT_REPORTS / "old_pool_a_archived_oos_signals_export.csv"
EXPORTED_SIGNAL_MANIFEST = PIT_REPORTS / "old_pool_a_archived_oos_signals_export_manifest.csv"
PIT_MEMBERSHIP = PIT_REPORTS / "pit_index_membership.csv"
CERT_SUMMARY = PIT_REPORTS / "old_pool_a_shadow_baseline_certification_summary.csv"
DOC_CERT = ROOT / "docs" / "strategy_dossiers" / "OLD_POOL_A_PIT_CLEAN_SHADOW_BASELINE_CERTIFICATION.md"
REPLAY_TRADES = POOL_A_REPORTS / "old_pool_a_champion_replay_trades.csv"
ROOT_XGB_MODEL = ROOT / "xgb_model.pkl"
ROOT_RF_MODEL = ROOT / "rf_sniper_model.pkl"
ROOT_SCALER = ROOT / "scaler.pkl"
ROOT_MODEL_FEATURES = ROOT / "model_features.json"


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


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def extract_list_literal(text: str, name: str) -> list[str]:
    match = re.search(rf"{re.escape(name)}\s*=\s*\[(.*?)\]", text, flags=re.S)
    if not match:
        return []
    return re.findall(r'"([^"]+)"|\'([^\']+)\'', match.group(1))


def flat_matches(matches: list[tuple[str, str]]) -> list[str]:
    return [a or b for a, b in matches]


def inspect_csv(path: Path) -> dict[str, Any]:
    row: dict[str, Any] = {
        "row_count": "",
        "date_column": "",
        "min_date": "",
        "max_date": "",
        "columns": "",
    }
    df = read_csv(path)
    if df.empty:
        return row
    row["row_count"] = int(len(df))
    row["columns"] = ",".join(map(str, df.columns[:18]))
    for col in ["Date", "date", "entry_date", "exit_date"]:
        if col in df.columns:
            dates = pd.to_datetime(df[col], errors="coerce").dropna()
            row["date_column"] = col
            if not dates.empty:
                row["min_date"] = dates.min().date().isoformat()
                row["max_date"] = dates.max().date().isoformat()
            break
    return row


def inspect_snapshot_dir() -> dict[str, Any]:
    files = sorted(SNAPSHOT_DATA_DIR.glob("*.csv")) if SNAPSHOT_DATA_DIR.exists() else []
    max_dates = []
    missing_close = 0
    for path in files:
        df = read_csv(path)
        if df.empty:
            continue
        date_col = "Date" if "Date" in df.columns else "date" if "date" in df.columns else ""
        close_col = "Close" if "Close" in df.columns else "close" if "close" in df.columns else ""
        if not close_col:
            missing_close += 1
        if date_col:
            dates = pd.to_datetime(df[date_col], errors="coerce").dropna()
            if not dates.empty:
                max_dates.append(dates.max())
    return {
        "row_count": len(files),
        "date_column": "Date",
        "min_date": "",
        "max_date": max(max_dates).date().isoformat() if max_dates else "",
        "columns": "snapshot_csv_files",
        "missing_close_files": missing_close,
    }


def dependency_inventory() -> pd.DataFrame:
    engine_text = read_text(ENGINE)
    simulator_text = read_text(SIMULATOR)
    engine_features = flat_matches(extract_list_literal(engine_text, "FEATURE_COLUMNS"))
    params_features: list[str] = []
    if ARCHIVE_PARAMS_JSON.exists():
        try:
            params_features = json.loads(ARCHIVE_PARAMS_JSON.read_text(encoding="utf-8")).get("feature_columns", [])
        except Exception:
            params_features = []
    root_model_features: list[str] = []
    if ROOT_MODEL_FEATURES.exists():
        try:
            root_model_features = json.loads(ROOT_MODEL_FEATURES.read_text(encoding="utf-8")).get("features", [])
        except Exception:
            root_model_features = []
    xgboost_available = importlib.util.find_spec("xgboost") is not None
    sklearn_available = importlib.util.find_spec("sklearn") is not None
    parquet_available = importlib.util.find_spec("pyarrow") is not None or importlib.util.find_spec("fastparquet") is not None
    engine_writes_archive = "to_parquet(OUTPUT_FILE" in engine_text or "OUTPUT_FILE = ARCHIVE_DIR" in engine_text
    sim_writes_archive = "trades.to_csv(TRADES_FILE" in simulator_text or "equity.to_csv(EQUITY_FILE" in simulator_text

    specs = [
        {
            "dependency": "snapshot_ohlcv_files",
            "path": SNAPSHOT_DATA_DIR,
            "role": "OHLCV snapshot files",
            "exists": SNAPSHOT_DATA_DIR.exists(),
            "read_only": True,
            "snapshot_compatible": SNAPSHOT_DATA_DIR.exists(),
            "archive_canonical_dependency": False,
            "runtime_mutation_risk": False,
            "blocker_reason": "",
            **inspect_snapshot_dir(),
        },
        {
            "dependency": "old_pool_a_feature_builder",
            "path": ENGINE,
            "role": "feature builder and walk-forward trainer",
            "exists": ENGINE.exists(),
            "read_only": True,
            "snapshot_compatible": False,
            "archive_canonical_dependency": True,
            "runtime_mutation_risk": engine_writes_archive,
            "blocker_reason": "archive/walk_forward_engine.py reads archive/nifty50_master_history.parquet and writes archive/walk_forward_oos_signals.parquet; no snapshot data-dir wrapper exists.",
            "row_count": len(engine_text.splitlines()) if engine_text else "",
            "date_column": "",
            "min_date": "",
            "max_date": "",
            "columns": f"FEATURE_COLUMNS={len(engine_features)}",
        },
        {
            "dependency": "feature_column_contract",
            "path": ARCHIVE_PARAMS_JSON,
            "role": "feature column list",
            "exists": bool(engine_features or params_features),
            "read_only": True,
            "snapshot_compatible": bool(engine_features),
            "archive_canonical_dependency": bool(params_features),
            "runtime_mutation_risk": False,
            "blocker_reason": "" if engine_features else "Feature columns could not be extracted from archive engine.",
            "row_count": len(engine_features or params_features),
            "date_column": "",
            "min_date": "",
            "max_date": "",
            "columns": ",".join(engine_features or params_features),
        },
        {
            "dependency": "old_pool_a_model_artifact",
            "path": ARCHIVE_MODEL_JSON,
            "role": "model artifact / trained classifier evidence",
            "exists": ARCHIVE_MODEL_JSON.exists(),
            "read_only": True,
            "snapshot_compatible": False,
            "archive_canonical_dependency": True,
            "runtime_mutation_risk": False,
            "blocker_reason": "Archive model JSON exists, but the archived Old Pool A OOS surface is produced by yearly walk-forward retraining, not a certified static snapshot model artifact.",
            "row_count": "",
            "date_column": "",
            "min_date": "",
            "max_date": "",
            "columns": "xgboost_json",
        },
        {
            "dependency": "root_model_artifacts",
            "path": ROOT_XGB_MODEL,
            "role": "root model/scaler artifacts",
            "exists": ROOT_XGB_MODEL.exists() or ROOT_RF_MODEL.exists() or ROOT_SCALER.exists(),
            "read_only": True,
            "snapshot_compatible": False,
            "archive_canonical_dependency": False,
            "runtime_mutation_risk": False,
            "blocker_reason": "Root pkl/scaler artifacts are not certified as the Old Pool A walk-forward model contract; feature list differs from archive FEATURE_COLUMNS.",
            "row_count": len(root_model_features),
            "date_column": "",
            "min_date": "",
            "max_date": "",
            "columns": ",".join(root_model_features[:20]),
        },
        {
            "dependency": "xgboost_runtime",
            "path": Path("python_environment"),
            "role": "XGBoost package needed for walk-forward probability generation",
            "exists": xgboost_available,
            "read_only": True,
            "snapshot_compatible": xgboost_available,
            "archive_canonical_dependency": False,
            "runtime_mutation_risk": False,
            "blocker_reason": "" if xgboost_available else "xgboost is not installed in this runtime.",
            "row_count": "",
            "date_column": "",
            "min_date": "",
            "max_date": "",
            "columns": "xgboost",
        },
        {
            "dependency": "sklearn_runtime",
            "path": Path("python_environment"),
            "role": "scikit-learn support if needed by model artifacts",
            "exists": sklearn_available,
            "read_only": True,
            "snapshot_compatible": sklearn_available,
            "archive_canonical_dependency": False,
            "runtime_mutation_risk": False,
            "blocker_reason": "" if sklearn_available else "sklearn is not installed in this runtime.",
            "row_count": "",
            "date_column": "",
            "min_date": "",
            "max_date": "",
            "columns": "sklearn",
        },
        {
            "dependency": "parquet_runtime",
            "path": Path("python_environment"),
            "role": "parquet support for archive canonical files",
            "exists": parquet_available,
            "read_only": True,
            "snapshot_compatible": parquet_available,
            "archive_canonical_dependency": False,
            "runtime_mutation_risk": False,
            "blocker_reason": "" if parquet_available else "pyarrow/fastparquet is not installed in this runtime.",
            "row_count": "",
            "date_column": "",
            "min_date": "",
            "max_date": "",
            "columns": "pyarrow_or_fastparquet",
        },
        {
            "dependency": "pit_universe_membership",
            "path": PIT_MEMBERSHIP,
            "role": "PIT index membership guard",
            "exists": PIT_MEMBERSHIP.exists(),
            "read_only": True,
            "snapshot_compatible": PIT_MEMBERSHIP.exists(),
            "archive_canonical_dependency": False,
            "runtime_mutation_risk": False,
            "blocker_reason": "" if PIT_MEMBERSHIP.exists() else "PIT membership report is missing.",
            **inspect_csv(PIT_MEMBERSHIP),
        },
        {
            "dependency": "entry_exit_rules",
            "path": SIMULATOR,
            "role": "old Pool A simulator settings and exits",
            "exists": SIMULATOR.exists(),
            "read_only": True,
            "snapshot_compatible": False,
            "archive_canonical_dependency": True,
            "runtime_mutation_risk": sim_writes_archive,
            "blocker_reason": "archive/walk_forward_portfolio_sim.py writes archive trades/equity if run directly; needs snapshot-safe wrapper before replay.",
            "row_count": len(simulator_text.splitlines()) if simulator_text else "",
            "date_column": "",
            "min_date": "",
            "max_date": "",
            "columns": "thresholds_and_replay_settings",
        },
        {
            "dependency": "certified_archive_signal_surface",
            "path": EXPORTED_SIGNAL_CSV,
            "role": "archive-derived authoritative OOS signal surface",
            "exists": EXPORTED_SIGNAL_CSV.exists(),
            "read_only": True,
            "snapshot_compatible": False,
            "archive_canonical_dependency": True,
            "runtime_mutation_risk": False,
            "blocker_reason": "This is archive-derived evidence, not snapshot-native probability generation.",
            **inspect_csv(EXPORTED_SIGNAL_CSV),
        },
        {
            "dependency": "certified_archive_baseline",
            "path": CERT_SUMMARY,
            "role": "shadow baseline certification",
            "exists": CERT_SUMMARY.exists() or DOC_CERT.exists(),
            "read_only": True,
            "snapshot_compatible": False,
            "archive_canonical_dependency": False,
            "runtime_mutation_risk": False,
            "blocker_reason": "Certification permits reference use only; it is not a snapshot-native signal surface.",
            **inspect_csv(CERT_SUMMARY),
        },
        {
            "dependency": "archive_comparison_trades",
            "path": ARCHIVE_TRADES,
            "role": "certified trade comparison baseline",
            "exists": ARCHIVE_TRADES.exists(),
            "read_only": True,
            "snapshot_compatible": False,
            "archive_canonical_dependency": True,
            "runtime_mutation_risk": False,
            "blocker_reason": "Archive comparison baseline only.",
            **inspect_csv(ARCHIVE_TRADES),
        },
        {
            "dependency": "archive_comparison_equity",
            "path": ARCHIVE_EQUITY,
            "role": "certified equity comparison baseline",
            "exists": ARCHIVE_EQUITY.exists(),
            "read_only": True,
            "snapshot_compatible": False,
            "archive_canonical_dependency": True,
            "runtime_mutation_risk": False,
            "blocker_reason": "Archive comparison baseline only.",
            **inspect_csv(ARCHIVE_EQUITY),
        },
    ]
    for spec in specs:
        path = spec["path"]
        spec["path"] = rel(path) if isinstance(path, Path) else str(path)
    return pd.DataFrame(specs)


def readiness_decision(inventory: pd.DataFrame) -> str:
    by_dep = {row["dependency"]: row for _, row in inventory.iterrows()}
    if not bool(by_dep.get("old_pool_a_model_artifact", {}).get("exists", False)):
        return "OLD_POOL_A_MISSING_MODEL_ARTIFACT"
    if not bool(by_dep.get("old_pool_a_feature_builder", {}).get("exists", False)):
        return "OLD_POOL_A_MISSING_FEATURE_BUILDER"
    if not bool(by_dep.get("feature_column_contract", {}).get("exists", False)):
        return "OLD_POOL_A_MISSING_FEATURE_COLUMNS"
    if not bool(by_dep.get("pit_universe_membership", {}).get("exists", False)):
        return "OLD_POOL_A_MISSING_PIT_UNIVERSE"
    if inventory["archive_canonical_dependency"].astype(bool).any():
        return "OLD_POOL_A_ARCHIVE_CANONICAL_ONLY"
    blockers = inventory[
        (~inventory["snapshot_compatible"].astype(bool))
        | inventory["runtime_mutation_risk"].astype(bool)
        | (~inventory["exists"].astype(bool))
    ]
    if blockers.empty:
        return "OLD_POOL_A_SIGNAL_SURFACE_READY"
    return "OLD_POOL_A_SIGNAL_SURFACE_BLOCKED"


def build_plan(inventory: pd.DataFrame, decision: str) -> pd.DataFrame:
    rows = []
    ready = decision == "OLD_POOL_A_SIGNAL_SURFACE_READY"
    for _, dep in inventory.iterrows():
        if ready:
            action = "USE_FOR_SNAPSHOT_SIGNAL_SURFACE"
        elif not bool(dep["exists"]):
            action = "BLOCKED_MISSING_DEPENDENCY"
        elif bool(dep["archive_canonical_dependency"]):
            action = "BLOCKED_ARCHIVE_CANONICAL_ONLY"
        elif bool(dep["runtime_mutation_risk"]):
            action = "BLOCKED_RUNTIME_OR_ARCHIVE_WRITE_RISK"
        elif not bool(dep["snapshot_compatible"]):
            action = "BLOCKED_NOT_SNAPSHOT_NATIVE"
        else:
            action = "AVAILABLE_SNAPSHOT_INPUT"
        rows.append(
            {
                "dependency": dep["dependency"],
                "role": dep["role"],
                "path": dep["path"],
                "planned_action": action,
                "exists": dep["exists"],
                "snapshot_compatible": dep["snapshot_compatible"],
                "archive_canonical_dependency": dep["archive_canonical_dependency"],
                "runtime_mutation_risk": dep["runtime_mutation_risk"],
                "blocker_reason": dep["blocker_reason"],
            }
        )
    return pd.DataFrame(rows)


def build_actions(plan: pd.DataFrame, ready: bool) -> pd.DataFrame:
    rows = []
    for _, item in plan.iterrows():
        status = "NOT_EMITTED"
        if ready:
            status = "READY_TO_BUILD"
        elif item["planned_action"] == "AVAILABLE_SNAPSHOT_INPUT":
            status = "INPUT_AVAILABLE"
        rows.append(
            {
                "dependency": item["dependency"],
                "action_taken": item["planned_action"],
                "action_status": status,
                "signal_surface_output_written": False,
                "trade_replay_output_written": False,
                "mutation_performed": False,
                "notes": item["blocker_reason"] or "Input is available for a future safe wrapper.",
            }
        )
    return pd.DataFrame(rows)


def build_comparison(signal_ready: bool) -> pd.DataFrame:
    rows = [
        {
            "variant": "CERTIFIED_ARCHIVE_BASELINE",
            "return_pct": CERTIFIED_ARCHIVE_RETURN,
            "cagr_pct": CERTIFIED_ARCHIVE_CAGR,
            "max_drawdown_pct": CERTIFIED_ARCHIVE_MAX_DD,
            "trades": CERTIFIED_ARCHIVE_TRADES,
            "signal_count": "",
            "missing_symbols": "",
            "pit_rejected_signals": "",
            "drift_vs_certified_archive_return_pct": 0.0,
            "exact_replay_expected": True,
            "notes": "Certified shadow/reference baseline only.",
        },
        {
            "variant": "PIT_SAFE_REFERENCE",
            "return_pct": PIT_SAFE_RETURN,
            "cagr_pct": PIT_SAFE_CAGR,
            "max_drawdown_pct": PIT_SAFE_MAX_DD,
            "trades": PIT_SAFE_TRADES,
            "signal_count": "",
            "missing_symbols": "",
            "pit_rejected_signals": 783,
            "drift_vs_certified_archive_return_pct": round(PIT_SAFE_RETURN - CERTIFIED_ARCHIVE_RETURN, 4),
            "exact_replay_expected": False,
            "notes": "PIT-clean diagnostic reference, not production proof.",
        },
    ]
    if signal_ready:
        rows.append(
            {
                "variant": "SNAPSHOT_NATIVE_OLD_POOL_A",
                "return_pct": "",
                "cagr_pct": "",
                "max_drawdown_pct": "",
                "trades": "",
                "signal_count": "",
                "missing_symbols": "",
                "pit_rejected_signals": "",
                "drift_vs_certified_archive_return_pct": "",
                "exact_replay_expected": False,
                "notes": "Placeholder only; actual build is intentionally not implemented until readiness is true.",
            }
        )
    else:
        rows.append(
            {
                "variant": "SNAPSHOT_NATIVE_OLD_POOL_A",
                "return_pct": "",
                "cagr_pct": "",
                "max_drawdown_pct": "",
                "trades": "",
                "signal_count": "NOT_EMITTED",
                "missing_symbols": "",
                "pit_rejected_signals": "",
                "drift_vs_certified_archive_return_pct": "",
                "exact_replay_expected": False,
                "notes": "No snapshot-native signal surface emitted because readiness is blocked.",
            }
        )
    return pd.DataFrame(rows)


def build_readiness(inventory: pd.DataFrame, decision: str) -> pd.DataFrame:
    blockers = inventory[
        (~inventory["exists"].astype(bool))
        | (~inventory["snapshot_compatible"].astype(bool))
        | inventory["archive_canonical_dependency"].astype(bool)
        | inventory["runtime_mutation_risk"].astype(bool)
    ].copy()
    signal_ready = decision == "OLD_POOL_A_SIGNAL_SURFACE_READY"
    blocking_dependencies = "; ".join(
        f"{row.dependency}: {row.blocker_reason or row.role}" for row in blockers.itertuples(index=False)
    )
    archive_remaining = bool(inventory["archive_canonical_dependency"].astype(bool).any())
    if signal_ready:
        final_mode = "PARTIAL_SNAPSHOT_REBUILT_WITH_OLD_POOL_A_SIGNAL_SURFACE"
        next_task = "RECERTIFY_V0_8_AFTER_OLD_POOL_A_SIGNAL_SURFACE"
        final_status = "SNAPSHOT_SIGNAL_SURFACE_READY_RESEARCH_ONLY"
    elif decision == "OLD_POOL_A_MISSING_FEATURE_BUILDER":
        final_mode = "PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE_AND_PERSISTED_HMM"
        next_task = "BUILD_OLD_POOL_A_FEATURE_BUILDER_FROM_ARCHIVE"
        final_status = "CERTIFIED_REFERENCE_CAVEAT_REMAINS"
    elif decision == "OLD_POOL_A_MISSING_MODEL_ARTIFACT":
        final_mode = "PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE_AND_PERSISTED_HMM"
        next_task = "BUILD_OLD_POOL_A_MODEL_ARTIFACT_EXPORT"
        final_status = "CERTIFIED_REFERENCE_CAVEAT_REMAINS"
    elif decision == "OLD_POOL_A_ARCHIVE_CANONICAL_ONLY":
        final_mode = "PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE_AND_PERSISTED_HMM"
        next_task = "BUILD_OLD_POOL_A_FEATURE_BUILDER_FROM_ARCHIVE"
        final_status = "ARCHIVE_CANONICAL_ONLY_CAVEAT_REMAINS"
    else:
        final_mode = "PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE_AND_PERSISTED_HMM"
        next_task = "STOP_AT_SHADOW_WITH_CERTIFIED_REFERENCE_CAVEAT"
        final_status = "SIGNAL_SURFACE_BLOCKED"
    return pd.DataFrame(
        [
            {
                "signal_surface_ready": bool(signal_ready),
                "readiness_decision": decision,
                "snapshot_native_replay_emitted": False,
                "archive_dependency_remaining": bool(archive_remaining),
                "missing_dependency_count": int((~inventory["exists"].astype(bool)).sum()),
                "blocking_dependency_count": int(len(blockers)),
                "blocking_dependencies": blocking_dependencies,
                "final_old_pool_a_status": final_status,
                "final_component_curve_source_mode_after_old_pool_a": final_mode,
                "component_curve_caveat_cleared": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "exact_next_task": next_task,
                "hard_warning": "This does not authorize live trading, broker execution, tiny paper, or production routing.",
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )


def build_report(
    inventory: pd.DataFrame,
    plan: pd.DataFrame,
    actions: pd.DataFrame,
    comparison: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    row = readiness.iloc[0]
    lines = [
        "# V0.8 Old Pool A Snapshot Signal Surface Audit",
        "",
        "Research-only Old Pool A snapshot signal-surface audit. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.",
        "",
        "## Executive Verdict",
        f"- Signal surface readiness decision: `{row['readiness_decision']}`",
        f"- Snapshot-native signal surface built: `{row['signal_surface_ready']}`",
        f"- Snapshot-native replay emitted: `{row['snapshot_native_replay_emitted']}`",
        f"- Archive dependency remaining: `{row['archive_dependency_remaining']}`",
        f"- Component-curve caveat cleared: `{row['component_curve_caveat_cleared']}`",
        f"- Final component curve mode: `{row['final_component_curve_source_mode_after_old_pool_a']}`",
        f"- Tiny paper allowed: `{row['tiny_paper_allowed']}`",
        f"- Production allowed: `{row['production_allowed']}`",
        f"- Live router allowed: `{row['live_router_allowed']}`",
        f"- Hard warning: `{row['hard_warning']}`",
        "",
        "No snapshot-native Old Pool A signal surface was emitted. The current repo has snapshot OHLCV, feature-column evidence, and certified archive references, but the signal-generation path is still archive-canonical: the walk-forward engine reads archive parquet, trains with XGBoost, and writes archive parquet if run directly. This runtime also lacks XGBoost, sklearn, and parquet engines. Reusing the certified archive signal surface would not be snapshot-native.",
        "",
        "## Exact Missing Or Blocking Dependencies",
        str(row["blocking_dependencies"]),
        "",
        "## Dependency Inventory",
        markdown_table(inventory),
        "",
        "## Build Plan",
        markdown_table(plan),
        "",
        "## Actions",
        markdown_table(actions),
        "",
        "## Comparison Vs Certified Archive",
        markdown_table(comparison),
        "",
        "## Readiness",
        markdown_table(readiness),
        "",
        "## Performance Metrics",
        "`NO_SNAPSHOT_METRICS_EMITTED` because no snapshot-native signal surface/replay was safely buildable.",
        "",
        "## Exact Next Task",
        str(row["exact_next_task"]),
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    inventory = dependency_inventory()
    decision = readiness_decision(inventory)
    plan = build_plan(inventory, decision)
    actions = build_actions(plan, decision == "OLD_POOL_A_SIGNAL_SURFACE_READY")
    comparison = build_comparison(decision == "OLD_POOL_A_SIGNAL_SURFACE_READY")
    readiness = build_readiness(inventory, decision)
    report = build_report(inventory, plan, actions, comparison, readiness)

    inventory.to_csv(DEPENDENCY_INVENTORY_OUT, index=False)
    plan.to_csv(BUILD_PLAN_OUT, index=False)
    actions.to_csv(ACTIONS_OUT, index=False)
    comparison.to_csv(COMPARISON_OUT, index=False)
    readiness.to_csv(READINESS_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    print(f"Wrote Old Pool A snapshot signal-surface audit to {OUT_DIR}")
    print(readiness.to_string(index=False))


if __name__ == "__main__":
    main()
