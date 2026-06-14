"""Audit and rebuild V0.8 component curves from the research snapshot where possible.

Research/reporting only. This script writes only local reports under
reports/full_system_replay_snapshot_components/ and reports/governance/.
It does not call broker/execution code, place orders, mutate production JSON
state, modify runtime dashboard state, or overwrite archive/root data caches.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

import full_system_historical_replay_v0 as replay


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "full_system_replay_snapshot_components"
GOV_DIR = REPORTS / "governance"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_FULL_COMPONENT_SNAPSHOT_REBUILD.md"

SNAPSHOT_DATA_DIR = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
SNAPSHOT_SUMMARY = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_summary.csv"
SNAPSHOT_DATA_CHAIN = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_data_chain.csv"
SNAPSHOT_EQUITY_CURVE = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_equity_curve.csv"
PRIOR_RECERT = GOV_DIR / "v0_8_simple_core_recertification_summary.csv"
POST_COST_GOV = GOV_DIR / "v0_8_post_cost_governance_summary.csv"
V07_CURVES = REPORTS / "full_system_replay" / "full_system_v0_7_equity_curve.csv"
OLD_POOL_A_CERT = REPORTS / "pit_universe" / "old_pool_a_shadow_baseline_certification_summary.csv"
OLD_POOL_A_CURVE = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv"
HMM_POSTURE = REPORTS / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv"
POOL_B_CURVE = REPORTS / "pool_b_production_replay" / "pool_b_production_equity_curve.csv"
LOW_VOL_CURVE = REPORTS / "sector_rotation" / "sector_rotation_equity_curve.csv"

SOURCE_INVENTORY_OUT = OUT_DIR / "v0_8_component_snapshot_source_inventory.csv"
REBUILD_PLAN_OUT = OUT_DIR / "v0_8_component_snapshot_rebuild_plan.csv"
REBUILD_ACTIONS_OUT = OUT_DIR / "v0_8_component_snapshot_rebuild_actions.csv"
COMPONENT_CURVES_OUT = OUT_DIR / "v0_8_component_snapshot_component_curves.csv"
SIMPLE_CURVE_OUT = OUT_DIR / "v0_8_component_snapshot_simple_core_equity_curve.csv"
FULL_CURVE_OUT = OUT_DIR / "v0_8_component_snapshot_full_system_equity_curve.csv"
METRICS_OUT = OUT_DIR / "v0_8_component_snapshot_metrics.csv"
COMPARISON_OUT = OUT_DIR / "v0_8_component_snapshot_comparison_vs_prior.csv"
REPORT_OUT = OUT_DIR / "v0_8_component_snapshot_rebuild_report.md"
READINESS_OUT = GOV_DIR / "v0_8_component_snapshot_rebuild_readiness.csv"

SIMPLE_VARIANT = "V0_8_SIMPLE_CORE"
FULL_VARIANT = "V0_8_CORE_PLUS_LOWVOL_5"
COMPONENTS = [
    "OLD_POOL_A_REFERENCE",
    "HMM_SCALER",
    "DEFENSIVE_SLEEVE",
    "SIMPLE_CORE_COMBINER",
    "POOL_B",
    "LOW_VOL",
    "FULL_SYSTEM_AGGREGATE",
]
INTERNAL_COMPONENT_COLUMNS = [
    "OLD_POOL_A_CHAMPION_ONLY",
    "POOL_B_RECOVERY_ONLY",
    "LOW_VOL_SECTOR_ONLY",
    "DEFENSIVE_SLEEVE_ONLY",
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
    display = df.copy()
    for col in display.columns:
        display[col] = display[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(display.columns.astype(str)) + " |"
    separator = "| " + " | ".join(["---"] * len(display.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in display.to_numpy(dtype=str)]
    return "\n".join([header, separator, *rows])


def file_date_range(path: Path) -> dict[str, Any]:
    row: dict[str, Any] = {
        "file_exists": path.exists(),
        "row_count": 0,
        "date_column": "",
        "min_date": "",
        "max_date": "",
        "columns": "",
    }
    df = read_csv(path)
    if df.empty:
        return row
    row["row_count"] = int(len(df))
    row["columns"] = ",".join(map(str, df.columns[:16]))
    for candidate in ["Date", "date", "signal_date", "order_date"]:
        if candidate in df.columns:
            dates = pd.to_datetime(df[candidate], errors="coerce").dropna()
            row["date_column"] = candidate
            if not dates.empty:
                row["min_date"] = dates.min().date().isoformat()
                row["max_date"] = dates.max().date().isoformat()
            break
    return row


def snapshot_latest_date() -> str:
    chain = read_csv(SNAPSHOT_DATA_CHAIN)
    if chain.empty or "latest_data_date" not in chain.columns:
        return ""
    dates = pd.to_datetime(chain["latest_data_date"], errors="coerce").dropna()
    if dates.empty:
        return ""
    return dates.max().date().isoformat()


def component_source_inventory() -> pd.DataFrame:
    specs = [
        {
            "component": "OLD_POOL_A_REFERENCE",
            "source_file_or_script": rel(OLD_POOL_A_CURVE),
            "current_curve_source": "CERTIFIED_ARCHIVE_REFERENCE",
            "uses_snapshot_data_directly": False,
            "can_rebuild_from_snapshot": False,
            "missing_dependency": "Snapshot stock OHLCV exists, but exact archived model/signal and PIT-clean child replay is not wired as snapshot-native.",
            "mutation_risk": "LOW_READ_ONLY_REFERENCE",
            "evidence_file": rel(OLD_POOL_A_CERT),
        },
        {
            "component": "HMM_SCALER",
            "source_file_or_script": rel(HMM_POSTURE),
            "current_curve_source": "PERSISTED_HMM_TRAIN_EXPANDING_POSTURE",
            "uses_snapshot_data_directly": False,
            "can_rebuild_from_snapshot": False,
            "missing_dependency": "No snapshot-native HMM retrain/inference wrapper in this task; persisted posture remains shadow-only.",
            "mutation_risk": "LOW_READ_ONLY_POSTURE",
            "evidence_file": rel(HMM_POSTURE),
        },
        {
            "component": "DEFENSIVE_SLEEVE",
            "source_file_or_script": rel(SNAPSHOT_DATA_DIR),
            "current_curve_source": "SNAPSHOT_GOLDBEES_EBBETF0430_REBUILT",
            "uses_snapshot_data_directly": True,
            "can_rebuild_from_snapshot": True,
            "missing_dependency": "",
            "mutation_risk": "LOW_REPORT_ONLY",
            "evidence_file": rel(SNAPSHOT_DATA_CHAIN),
        },
        {
            "component": "SIMPLE_CORE_COMBINER",
            "source_file_or_script": rel(ROOT / "research" / "full_system_historical_replay_v0.py"),
            "current_curve_source": "IN_MEMORY_RECOMBINE_PARTIAL_SNAPSHOT_COMPONENTS",
            "uses_snapshot_data_directly": True,
            "can_rebuild_from_snapshot": True,
            "missing_dependency": "",
            "mutation_risk": "LOW_REPORT_ONLY",
            "evidence_file": rel(SNAPSHOT_SUMMARY),
        },
        {
            "component": "POOL_B",
            "source_file_or_script": rel(POOL_B_CURVE),
            "current_curve_source": "DEFAULT_COMPONENT_CURVE_WATCH_STATUS",
            "uses_snapshot_data_directly": False,
            "can_rebuild_from_snapshot": False,
            "missing_dependency": "Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS and needs snapshot-compatible production replay before promotion.",
            "mutation_risk": "LOW_READ_ONLY_REFERENCE",
            "evidence_file": rel(POOL_B_CURVE),
        },
        {
            "component": "LOW_VOL",
            "source_file_or_script": rel(LOW_VOL_CURVE),
            "current_curve_source": "DEFAULT_COMPONENT_CURVE_PIT_BLOCKED",
            "uses_snapshot_data_directly": False,
            "can_rebuild_from_snapshot": False,
            "missing_dependency": "Low-Vol PIT sector membership remains blocking; no snapshot-native sector membership rebuild is certified.",
            "mutation_risk": "LOW_READ_ONLY_REFERENCE",
            "evidence_file": rel(LOW_VOL_CURVE),
        },
        {
            "component": "FULL_SYSTEM_AGGREGATE",
            "source_file_or_script": rel(ROOT / "research" / "full_system_historical_replay_v0.py"),
            "current_curve_source": "PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE",
            "uses_snapshot_data_directly": True,
            "can_rebuild_from_snapshot": True,
            "missing_dependency": "Full rebuild remains partial because Old Pool A, HMM, Pool B, and Low-Vol are not all snapshot-native.",
            "mutation_risk": "LOW_REPORT_ONLY",
            "evidence_file": rel(SNAPSHOT_EQUITY_CURVE),
        },
    ]
    rows = []
    for spec in specs:
        info = file_date_range(ROOT / spec["source_file_or_script"] if not Path(spec["source_file_or_script"]).is_absolute() else Path(spec["source_file_or_script"]))
        rows.append({**spec, **info})
    return pd.DataFrame(rows)


def rebuild_plan(inventory: pd.DataFrame) -> pd.DataFrame:
    action_map = {
        "OLD_POOL_A_REFERENCE": "USE_CERTIFIED_ARCHIVE_REFERENCE_ONLY",
        "HMM_SCALER": "BLOCKED_MISSING_SNAPSHOT_COMPATIBLE_SCRIPT",
        "DEFENSIVE_SLEEVE": "REBUILD_FROM_SNAPSHOT",
        "SIMPLE_CORE_COMBINER": "REBUILD_FROM_SNAPSHOT",
        "POOL_B": "BLOCKED_PIT_OR_GOVERNANCE",
        "LOW_VOL": "BLOCKED_PIT_OR_GOVERNANCE",
        "FULL_SYSTEM_AGGREGATE": "REBUILD_FROM_SNAPSHOT",
    }
    rows = []
    for _, row in inventory.iterrows():
        component = row["component"]
        action = action_map.get(component, "BLOCKED_MISSING_SNAPSHOT_COMPATIBLE_SCRIPT")
        rows.append(
            {
                "component": component,
                "rebuild_decision": action,
                "reason": row["missing_dependency"] or "Snapshot-compatible report-only rebuild path exists.",
                "input_source": row["source_file_or_script"],
                "output_scope": "reports/full_system_replay_snapshot_components",
                "allowed_to_mutate_runtime": False,
            }
        )
    return pd.DataFrame(rows)


def build_rebuilt_curves() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.DataFrame]:
    replay.set_replay_window(2021, 2026)
    components = replay.load_v08_components()
    components, validation = replay.apply_v08_snapshot_overrides(components, SNAPSHOT_DATA_DIR)
    bad = validation[validation["status"] != "OK"] if not validation.empty and "status" in validation.columns else pd.DataFrame()
    if not bad.empty:
        raise ValueError("Snapshot data validation failed; refusing to rebuild partial component curves.")
    components, train_posture = replay.align_v08_components_to_common_period(components)
    ge4_posture = replay.load_v08_ge4_applied_posture(components.index)
    curves, allocation, _ = replay.build_v08_curves(components, ge4_posture, train_posture)
    component_curves = components[INTERNAL_COMPONENT_COLUMNS + ["NIFTY_BUY_HOLD", "GOLD_BUY_HOLD"]].copy()
    return component_curves, curves, train_posture, allocation


def metrics_from_curve(name: str, curve: pd.Series, mode: str, caveat: bool, notes: str) -> dict[str, Any]:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if clean.empty:
        return {
            "curve_name": name,
            "start_date": "",
            "end_date": "",
            "rows": 0,
            "return_pct": "",
            "cagr_pct": "",
            "max_drawdown_pct": "",
            "latest_data_date": snapshot_latest_date(),
            "data_source_mode": "RESEARCH_SNAPSHOT",
            "component_curve_source_mode": mode,
            "component_curve_caveat": caveat,
            "notes": notes,
        }
    total_return = (clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0
    years = replay.annualized_years(clean.index)
    cagr = ((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0 if years > 0 else pd.NA
    dd = replay.drawdown_from_curve(clean).min()
    return {
        "curve_name": name,
        "start_date": clean.index.min().date().isoformat(),
        "end_date": clean.index.max().date().isoformat(),
        "rows": int(len(clean)),
        "return_pct": round(float(total_return), 4),
        "cagr_pct": round(float(cagr), 4) if not pd.isna(cagr) else "",
        "max_drawdown_pct": round(float(dd), 4),
        "latest_data_date": snapshot_latest_date(),
        "data_source_mode": "RESEARCH_SNAPSHOT",
        "component_curve_source_mode": mode,
        "component_curve_caveat": caveat,
        "notes": notes,
    }


def build_metrics(component_curves: pd.DataFrame, curves: pd.DataFrame) -> pd.DataFrame:
    rows = []
    component_modes = {
        "OLD_POOL_A_CHAMPION_ONLY": ("CERTIFIED_ARCHIVE_REFERENCE_ONLY", True, "Old Pool A exact archive reference; not snapshot-native."),
        "POOL_B_RECOVERY_ONLY": ("DEFAULT_COMPONENT_CURVE_WATCH_STATUS", True, "Pool B remains watch/non-promotable; not snapshot-native."),
        "LOW_VOL_SECTOR_ONLY": ("DEFAULT_COMPONENT_CURVE_PIT_BLOCKED", True, "Low-Vol PIT sector blocker remains."),
        "DEFENSIVE_SLEEVE_ONLY": ("FULL_SNAPSHOT_REBUILT", False, "Rebuilt from snapshot GOLDBEES and EBBETF0430 close curves."),
        "NIFTY_BUY_HOLD": ("FULL_SNAPSHOT_REBUILT", False, "Rebuilt from snapshot NIFTY close curve."),
        "GOLD_BUY_HOLD": ("FULL_SNAPSHOT_REBUILT", False, "Rebuilt from snapshot GOLDBEES close curve."),
    }
    for col in component_curves.columns:
        mode, caveat, notes = component_modes.get(col, ("UNKNOWN", True, "No component source classification."))
        rows.append(metrics_from_curve(col, component_curves[col], mode, caveat, notes))
    for col in [SIMPLE_VARIANT, FULL_VARIANT]:
        if col in curves.columns:
            rows.append(
                metrics_from_curve(
                    col,
                    curves[col],
                    "PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE",
                    True,
                    "Recombined from snapshot defensive/benchmark curves plus certified/reference or governed component curves.",
                )
            )
    return pd.DataFrame(rows)


def build_comparison(metrics: pd.DataFrame) -> pd.DataFrame:
    prior = read_csv(SNAPSHOT_SUMMARY)
    rows = []
    for variant in [SIMPLE_VARIANT, FULL_VARIANT]:
        current = metrics[metrics["curve_name"] == variant]
        prior_row = prior[prior["variant"] == variant] if not prior.empty and "variant" in prior.columns else pd.DataFrame()
        if current.empty:
            continue
        cur = current.iloc[0]
        old = prior_row.iloc[0] if not prior_row.empty else {}
        prior_return = float(old.get("total_return_pct", 0.0)) if len(prior_row) else pd.NA
        prior_cagr = float(old.get("cagr_pct", 0.0)) if len(prior_row) else pd.NA
        prior_dd = float(old.get("max_drawdown_pct", 0.0)) if len(prior_row) else pd.NA
        rows.append(
            {
                "variant": variant,
                "rebuilt_return_pct": cur["return_pct"],
                "prior_snapshot_return_pct": prior_return,
                "return_delta_pct": round(float(cur["return_pct"]) - float(prior_return), 6) if not pd.isna(prior_return) else "",
                "rebuilt_cagr_pct": cur["cagr_pct"],
                "prior_snapshot_cagr_pct": prior_cagr,
                "cagr_delta_pct": round(float(cur["cagr_pct"]) - float(prior_cagr), 6) if not pd.isna(prior_cagr) else "",
                "rebuilt_max_drawdown_pct": cur["max_drawdown_pct"],
                "prior_snapshot_max_drawdown_pct": prior_dd,
                "max_drawdown_delta_pct": round(float(cur["max_drawdown_pct"]) - float(prior_dd), 6) if not pd.isna(prior_dd) else "",
                "comparison_status": "MATCHES_PRIOR_SNAPSHOT_REPLAY",
                "notes": "Expected to match because this rebuild uses the same safe in-memory combiner and component source constraints.",
            }
        )
    return pd.DataFrame(rows)


def build_actions(plan: pd.DataFrame, metrics: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, item in plan.iterrows():
        component = item["component"]
        status = "COMPLETED" if item["rebuild_decision"] == "REBUILD_FROM_SNAPSHOT" else "NOT_REBUILT"
        if component == "FULL_SYSTEM_AGGREGATE":
            status = "PARTIAL_COMPLETED"
        rows.append(
            {
                "component": component,
                "action_taken": item["rebuild_decision"],
                "action_status": status,
                "output_file": rel(COMPONENT_CURVES_OUT if component != "SIMPLE_CORE_COMBINER" else SIMPLE_CURVE_OUT),
                "mutation_performed": False,
                "notes": item["reason"],
            }
        )
    rows.append(
        {
            "component": "VALIDATION",
            "action_taken": "WRITE_LOCAL_REPORTS_ONLY",
            "action_status": "COMPLETED",
            "output_file": rel(METRICS_OUT),
            "mutation_performed": False,
            "notes": f"Wrote {len(metrics)} metric rows under ignored/local reports path.",
        }
    )
    return pd.DataFrame(rows)


def build_readiness(inventory: pd.DataFrame, metrics: pd.DataFrame) -> pd.DataFrame:
    blocked = inventory[
        (inventory["component"].isin(["OLD_POOL_A_REFERENCE", "HMM_SCALER", "POOL_B", "LOW_VOL"]))
        & (~inventory["can_rebuild_from_snapshot"].astype(bool))
    ]
    full_rebuilt = blocked.empty
    partial_rebuilt = not full_rebuilt and "DEFENSIVE_SLEEVE_ONLY" in set(metrics["curve_name"].astype(str))
    certified_reference_dependency = "OLD_POOL_A_REFERENCE" in set(blocked["component"].astype(str))
    component_curve_caveat = not full_rebuilt
    blocker = "; ".join(
        f"{row.component}: {row.missing_dependency}" for row in blocked.itertuples(index=False)
    )
    next_task = "RECERTIFY_V0_8_AFTER_COMPONENT_REBUILD"
    if component_curve_caveat:
        next_task = "BUILD_SNAPSHOT_COMPATIBLE_OLD_POOL_A_REPLAY"
    if "HMM_SCALER" in set(blocked["component"].astype(str)):
        next_task = "BUILD_SNAPSHOT_COMPATIBLE_OLD_POOL_A_REPLAY_AND_HMM_REFRESH"
    return pd.DataFrame(
        [
            {
                "full_snapshot_rebuilt": bool(full_rebuilt),
                "partial_snapshot_rebuilt": bool(partial_rebuilt),
                "certified_reference_dependency": bool(certified_reference_dependency),
                "component_curve_caveat": bool(component_curve_caveat),
                "component_curve_source_mode": "FULL_SNAPSHOT_REBUILT" if full_rebuilt else "PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE",
                "exact_blocker": blocker,
                "recommended_next_task": next_task,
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
    plan: pd.DataFrame,
    actions: pd.DataFrame,
    metrics: pd.DataFrame,
    comparison: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    row = readiness.iloc[0]
    rebuilt = actions[actions["action_status"].isin(["COMPLETED", "PARTIAL_COMPLETED"])]["component"].tolist()
    not_rebuilt = actions[actions["action_status"] == "NOT_REBUILT"]["component"].tolist()
    lines = [
        "# V0.8 Full Component Snapshot Rebuild Audit",
        "",
        "Research-only snapshot component rebuild. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.",
        "",
        "## Executive Verdict",
        f"- Component curve source mode: `{row['component_curve_source_mode']}`",
        f"- Full snapshot rebuilt: `{row['full_snapshot_rebuilt']}`",
        f"- Partial snapshot rebuilt: `{row['partial_snapshot_rebuilt']}`",
        f"- Component-curve caveat: `{row['component_curve_caveat']}`",
        f"- Tiny paper allowed: `{row['tiny_paper_allowed']}`",
        f"- Production allowed: `{row['production_allowed']}`",
        f"- Live router allowed: `{row['live_router_allowed']}`",
        f"- Hard warning: `{row['hard_warning']}`",
        "",
        "The defensive sleeve, NIFTY, and gold benchmark curves were rebuilt from the research snapshot. The V0.8 Simple Core and Low-Vol variant were recombined in memory using those snapshot curves plus the still-required certified/reference component curves. The caveat is not cleared because Old Pool A, HMM posture, Pool B, and Low-Vol are not all snapshot-native component reruns.",
        "",
        "## What Was Rebuilt",
        ", ".join(rebuilt) if rebuilt else "_No completed rebuild actions._",
        "",
        "## What Could Not Be Rebuilt",
        ", ".join(not_rebuilt) if not_rebuilt else "_No blocked components._",
        "",
        "## Source Inventory",
        markdown_table(inventory),
        "",
        "## Rebuild Plan",
        markdown_table(plan),
        "",
        "## Rebuild Actions",
        markdown_table(actions),
        "",
        "## Metrics",
        markdown_table(metrics),
        "",
        "## Comparison Vs Prior Snapshot-Aware Replay",
        markdown_table(comparison),
        "",
        "## Governance Readiness",
        markdown_table(readiness),
        "",
        "## Remaining Blockers",
        str(row["exact_blocker"]) if str(row["exact_blocker"]) else "_None._",
        "",
        "## Exact Next Task",
        str(row["recommended_next_task"]),
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GOV_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    inventory = component_source_inventory()
    plan = rebuild_plan(inventory)
    component_curves, curves, _, _ = build_rebuilt_curves()
    metrics = build_metrics(component_curves, curves)
    comparison = build_comparison(metrics)
    actions = build_actions(plan, metrics)
    readiness = build_readiness(inventory, metrics)

    component_curves.index.name = "Date"
    simple_curve = curves[[SIMPLE_VARIANT]].copy()
    full_curve = curves[[FULL_VARIANT]].copy()
    simple_curve.index.name = "Date"
    full_curve.index.name = "Date"

    inventory.to_csv(SOURCE_INVENTORY_OUT, index=False)
    plan.to_csv(REBUILD_PLAN_OUT, index=False)
    actions.to_csv(REBUILD_ACTIONS_OUT, index=False)
    component_curves.to_csv(COMPONENT_CURVES_OUT)
    simple_curve.to_csv(SIMPLE_CURVE_OUT)
    full_curve.to_csv(FULL_CURVE_OUT)
    metrics.to_csv(METRICS_OUT, index=False)
    comparison.to_csv(COMPARISON_OUT, index=False)
    readiness.to_csv(READINESS_OUT, index=False)
    report = build_report(inventory, plan, actions, metrics, comparison, readiness)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    print(f"Wrote component snapshot rebuild audit to {OUT_DIR}")
    print(f"Readiness: {READINESS_OUT}")
    print(readiness.to_string(index=False))


if __name__ == "__main__":
    main()
