"""Build a manual external/source data refresh runbook for V0.8 recertification.

Planning/runbook only. This script does not fetch external data, enable live
trading, place orders, call broker/execution modules, mutate production JSON
state, modify dashboard runtime state, or edit live strategy logic.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "governance"
DOC_PATH = ROOT / "docs" / "ops" / "V0_8_EXTERNAL_DATA_REFRESH_RUNBOOK.md"

BEFORE = OUT_DIR / "v0_8_stale_input_inventory_before.csv"
PLAN = OUT_DIR / "v0_8_stale_input_refresh_plan.csv"
ACTIONS = OUT_DIR / "v0_8_stale_input_refresh_actions.csv"
AFTER = OUT_DIR / "v0_8_stale_input_inventory_after.csv"
SUMMARY = OUT_DIR / "v0_8_post_refresh_recertification_summary.csv"
GATES = OUT_DIR / "v0_8_post_refresh_gate_audit.csv"

REQUIRED_OUT = OUT_DIR / "v0_8_external_refresh_required_inputs.csv"
COMMAND_OUT = OUT_DIR / "v0_8_external_refresh_command_plan.csv"
RISK_OUT = OUT_DIR / "v0_8_external_refresh_mutation_risk.csv"
VALIDATION_OUT = OUT_DIR / "v0_8_external_refresh_validation_plan.csv"
REPORT_OUT = OUT_DIR / "v0_8_external_refresh_runbook_report.md"

PYTHON = "python"


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except Exception:
        return str(path).replace("\\", "/")


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def text(value: Any, default: str = "") -> str:
    if value is None or pd.isna(value):
        return default
    return str(value).strip()


def source_type_for(path: str, component: str) -> str:
    lowered = path.lower()
    if "hmm" in lowered or component == "HMM_SCALER":
        return "HMM_INPUT"
    if "gold" in lowered or "bharat_bond" in lowered or component == "DEFENSIVE_SLEEVE":
        return "DEFENSIVE_SLEEVE_INPUT"
    if "nifty_benchmark" in lowered or "pool_a_champion" in lowered or "full_system_replay" in lowered:
        return "OHLCV_CACHE"
    if "v0_8_simple_core_shadow" in lowered or component == "DASHBOARD_SHADOW_DISPLAY":
        return "REPORT_ONLY"
    if "regime" in lowered:
        return "REGIME_FEATURES"
    return "UNKNOWN"


def required_for_simple_core(component: str, path: str) -> bool:
    if component in {
        "HMM_SCALER",
        "V0_8_SIMPLE_CORE",
        "OLD_POOL_A_REFERENCE",
        "DEFENSIVE_SLEEVE",
        "DASHBOARD_SHADOW_DISPLAY",
    }:
        return True
    return "v0_8_simple_core" in path.lower()


def required_for_full_system(component: str, path: str) -> bool:
    if component in {
        "HMM_SCALER",
        "V0_8_SIMPLE_CORE",
        "FULL_SYSTEM",
        "OLD_POOL_A_REFERENCE",
        "DEFENSIVE_SLEEVE",
    }:
        return True
    return "full_system" in path.lower()


def stale_severity(component: str, source_type: str, label: str) -> str:
    if "BLOCK" in label.upper() or label.upper() == "MISSING":
        return "BLOCKING"
    if component in {"V0_8_SIMPLE_CORE", "HMM_SCALER", "DEFENSIVE_SLEEVE", "OLD_POOL_A_REFERENCE"}:
        return "WATCH"
    if component == "FULL_SYSTEM":
        return "WATCH"
    if source_type == "REPORT_ONLY":
        return "INFO"
    return "WATCH"


def build_required_inputs() -> pd.DataFrame:
    before = read_csv(BEFORE)
    plan = read_csv(PLAN)
    actions = read_csv(ACTIONS)
    after = read_csv(AFTER)
    if plan.empty:
        return pd.DataFrame()

    external = plan[plan["planned_action"].astype(str).eq("SOURCE_STALE_REQUIRES_EXTERNAL_DATA")].copy()
    if external.empty:
        return pd.DataFrame()

    before_idx = before.set_index("file_path") if "file_path" in before.columns else pd.DataFrame()
    after_idx = after.set_index("file_path") if "file_path" in after.columns else pd.DataFrame()
    action_idx = actions.set_index("file_path") if "file_path" in actions.columns else pd.DataFrame()
    rows: list[dict[str, Any]] = []
    for _, item in external.iterrows():
        path = text(item.get("file_path"))
        component = text(item.get("component"), "OTHER") or "OTHER"
        before_row = before_idx.loc[path] if not before_idx.empty and path in before_idx.index else pd.Series(dtype=object)
        after_row = after_idx.loc[path] if not after_idx.empty and path in after_idx.index else pd.Series(dtype=object)
        action_row = action_idx.loc[path] if not action_idx.empty and path in action_idx.index else pd.Series(dtype=object)
        current_label = text(after_row.get("post_refresh_freshness_label"), text(item.get("current_freshness_label"), "UNKNOWN"))
        source_type = source_type_for(path, component)
        rows.append(
            {
                "component": component,
                "file_path": path,
                "current_latest_data_date": text(before_row.get("latest_data_date")),
                "expected_latest_date": text(before_row.get("expected_latest_market_date")),
                "post_refresh_freshness_label": current_label,
                "source_type": source_type,
                "required_for_simple_core": required_for_simple_core(component, path),
                "required_for_full_system": required_for_full_system(component, path),
                "stale_severity": stale_severity(component, source_type, current_label),
                "refresh_action_status": text(action_row.get("action_status"), "SKIPPED_EXTERNAL_DATA_REQUIRED"),
            }
        )
    return pd.DataFrame(rows)


def command_for(row: pd.Series) -> dict[str, str]:
    component = text(row.get("component"))
    path = text(row.get("file_path"))
    source_type = text(row.get("source_type"))
    if component == "HMM_SCALER":
        return {
            "source_system": "HMM regime research reports",
            "recommended_command": f"{PYTHON} research/hmm_train_expanding_persistence.py",
            "expected_generated_or_updated_file": "reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv and related HMM diagnostics",
            "safety_notes": "Research/report outputs only. Does not write production JSON. Follow with current posture and HMM validation reruns.",
            "validation_command": f"{PYTHON} research/hmm_current_posture_refresh.py",
        }
    if source_type == "DEFENSIVE_SLEEVE_INPUT":
        return {
            "source_system": "Defensive sleeve benchmark caches",
            "recommended_command": f"{PYTHON} research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026",
            "expected_generated_or_updated_file": "reports/full_system_replay/gold_benchmark_cache.csv and bharat_bond_benchmark_cache.csv",
            "safety_notes": "Research-only replay output under reports/full_system_replay. Requires local/external market data availability.",
            "validation_command": f"{PYTHON} research/v0_8_stale_input_refresh_and_recertification.py",
        }
    if component == "FULL_SYSTEM":
        return {
            "source_system": "Full-system v0.8 replay",
            "recommended_command": f"{PYTHON} research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026",
            "expected_generated_or_updated_file": "reports/full_system_replay/full_system_v0_8_equity_curve.csv and full_system_v0_8_drawdown.csv",
            "safety_notes": "Research-only replay; do not run live scanners or execution wrappers.",
            "validation_command": f"{PYTHON} research/v0_8_post_cost_governance_recertification.py",
        }
    if component == "V0_8_SIMPLE_CORE":
        return {
            "source_system": "V0.8 Simple Core replay/governance reports",
            "recommended_command": f"{PYTHON} research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026",
            "expected_generated_or_updated_file": path,
            "safety_notes": "Research-only replay output. Still requires post-cost and freshness recertification after rerun.",
            "validation_command": f"{PYTHON} research/v0_8_simple_core_refresh_recertification.py",
        }
    if component == "OLD_POOL_A_REFERENCE":
        return {
            "source_system": "Old Pool A shadow/reference reports",
            "recommended_command": f"{PYTHON} research/old_pool_a_shadow_baseline_certification.py",
            "expected_generated_or_updated_file": "reports/pit_universe/old_pool_a_shadow_baseline_certification_summary.csv",
            "safety_notes": "Certification/report-only. Old Pool A remains shadow/reference, not execution authority.",
            "validation_command": f"{PYTHON} research/v0_8_stale_input_refresh_and_recertification.py",
        }
    if component == "DASHBOARD_SHADOW_DISPLAY":
        return {
            "source_system": "V0.8 Simple Core dashboard shadow reports",
            "recommended_command": f"{PYTHON} research/v0_8_simple_core_shadow_baseline.py",
            "expected_generated_or_updated_file": "reports/v0_8_simple_core_shadow/*",
            "safety_notes": "Writes shadow/report artifacts and v0_8_simple_core_shadow_state.json. Treat as dashboard-runtime-state risk; do not run without explicit approval.",
            "validation_command": f"{PYTHON} research/v0_8_stale_input_refresh_and_recertification.py",
        }
    return {
        "source_system": "Unknown",
        "recommended_command": "MANUAL_REVIEW_REQUIRED",
        "expected_generated_or_updated_file": path,
        "safety_notes": "No clearly safe refresh command discovered.",
        "validation_command": f"{PYTHON} research/v0_8_stale_input_refresh_and_recertification.py",
    }


def build_command_plan(required: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for _, item in required.iterrows():
        command = command_for(item)
        mutation_risk = risk_for_command(command["recommended_command"])
        rows.append(
            {
                **item.to_dict(),
                **command,
                "working_directory": rel(ROOT),
                "mutation_risk": mutation_risk,
                "rollback_no_touch_notes": "Do not overwrite archive canonical files. Do not stage generated reports unless explicitly approved.",
            }
        )
    return pd.DataFrame(rows)


def risk_for_command(command: str) -> str:
    lowered = command.lower()
    if command == "MANUAL_REVIEW_REQUIRED":
        return "MANUAL_REVIEW_REQUIRED"
    if "refresh_runtime_prices.py" in lowered:
        if "--write" in lowered:
            return "WRITES_RUNTIME_STATE"
        return "EXTERNAL_NETWORK_REQUIRED"
    if "pool_b_scanner.py" in lowered or "daily_updater.py" in lowered or "run_daily_paper_bot_ci.py" in lowered:
        return "MAY_CALL_BROKER"
    if "v0_8_simple_core_shadow_baseline.py" in lowered:
        return "WRITES_RUNTIME_STATE"
    if "download" in lowered or "fetch" in lowered:
        return "EXTERNAL_NETWORK_REQUIRED"
    if "full_system_historical_replay_v0.py" in lowered:
        return "RESEARCH_SAFE"
    if "hmm_" in lowered or "v0_8_" in lowered or "old_pool_a_" in lowered:
        return "RESEARCH_SAFE"
    return "MANUAL_REVIEW_REQUIRED"


def discovered_script_rows() -> list[dict[str, str]]:
    candidates = [
        ("research/hmm_train_expanding_persistence.py", f"{PYTHON} research/hmm_train_expanding_persistence.py", "RESEARCH_SAFE", "Rebuilds HMM train-expanding reports only."),
        ("research/hmm_current_posture_refresh.py", f"{PYTHON} research/hmm_current_posture_refresh.py", "RESEARCH_SAFE", "Reads master_regime.json but writes only HMM reports."),
        ("research/hmm_regime_detector_validation.py", f"{PYTHON} research/hmm_regime_detector_validation.py", "RESEARCH_SAFE", "Writes HMM validation reports only."),
        ("research/full_system_historical_replay_v0.py", f"{PYTHON} research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026", "RESEARCH_SAFE", "Writes reports/full_system_replay only."),
        ("research/v0_8_simple_core_refresh_recertification.py", f"{PYTHON} research/v0_8_simple_core_refresh_recertification.py", "RESEARCH_SAFE", "Governance/report-only recertification."),
        ("research/v0_8_post_cost_governance_recertification.py", f"{PYTHON} research/v0_8_post_cost_governance_recertification.py", "RESEARCH_SAFE", "Governance/report-only recertification."),
        ("scripts/refresh_runtime_prices.py", f"{PYTHON} scripts/refresh_runtime_prices.py --dry-run", "EXTERNAL_NETWORK_REQUIRED", "Dry-run only; --write mutates runtime JSON and is not part of this runbook."),
        ("scripts/refresh_runtime_prices.py", f"{PYTHON} scripts/refresh_runtime_prices.py --write", "WRITES_RUNTIME_STATE", "Avoid for V0.8 recertification unless explicitly approved."),
        ("pool_b_scanner.py", f"{PYTHON} pool_b_scanner.py", "MAY_CALL_BROKER", "Avoid; Pool B scanner can update state and has execution-router integration."),
        ("daily_updater.py", f"{PYTHON} daily_updater.py", "MANUAL_REVIEW_REQUIRED", "Broad updater; not classified as safe for this task."),
        ("download_nifty500_cache.py", f"{PYTHON} download_nifty500_cache.py", "EXTERNAL_NETWORK_REQUIRED", "May fetch/update local cache; manual review before use."),
    ]
    rows = []
    for script, command, risk, notes in candidates:
        path = ROOT / script
        rows.append(
            {
                "script_path": script,
                "exists": path.exists(),
                "command": command,
                "mutation_risk": risk,
                "risk_reason": notes,
                "allowed_in_this_task": False,
            }
        )
    return rows


def build_mutation_risk(command_plan: pd.DataFrame) -> pd.DataFrame:
    rows = discovered_script_rows()
    if not command_plan.empty:
        for command in sorted(command_plan["recommended_command"].dropna().unique()):
            rows.append(
                {
                    "script_path": command.split(" ", 2)[1] if command.startswith(f"{PYTHON} ") and len(command.split(" ", 2)) > 1 else command,
                    "exists": True,
                    "command": command,
                    "mutation_risk": risk_for_command(command),
                    "risk_reason": "Command appears in stale-input command plan.",
                    "allowed_in_this_task": False,
                }
            )
    return pd.DataFrame(rows).drop_duplicates(subset=["command"], keep="first")


def build_validation_plan() -> pd.DataFrame:
    rows = [
        {
            "step_order": 1,
            "phase": "manual_source_refresh",
            "command": "Run only selected research-safe/manual-reviewed refresh commands from v0_8_external_refresh_command_plan.csv.",
            "expected_result": "Underlying HMM/full-system/defensive/source report dates advance if data is available.",
        },
        {
            "step_order": 2,
            "phase": "freshness_guard",
            "command": f"{PYTHON} research/research_data_freshness_rollout.py",
            "expected_result": "Freshness reports clearly show FRESH or remaining WARN_STALE/BLOCK_STALE.",
        },
        {
            "step_order": 3,
            "phase": "stale_input_rerun",
            "command": f"{PYTHON} research/v0_8_stale_input_refresh_and_recertification.py",
            "expected_result": "Updated stale-input inventory and recertification labels.",
        },
        {
            "step_order": 4,
            "phase": "hmm_v0_8_cost_recertification",
            "command": f"{PYTHON} research/hmm_v0_8_freshness_cost_recertification.py",
            "expected_result": "HMM/V0.8 freshness and verified-cost recertification refreshed.",
        },
        {
            "step_order": 5,
            "phase": "post_cost_governance",
            "command": f"{PYTHON} research/v0_8_post_cost_governance_recertification.py",
            "expected_result": "Governance labels remain shadow/research unless all blockers clear.",
        },
        {
            "step_order": 6,
            "phase": "diff_check",
            "command": "git diff --check",
            "expected_result": "No whitespace errors. Generated reports remain local unless explicitly approved.",
        },
    ]
    return pd.DataFrame(rows)


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy() if max_rows else df.copy()
    view = view.fillna("")
    for col in view.columns:
        view[col] = view[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(view.columns.astype(str)) + " |"
    sep = "| " + " | ".join(["---"] * len(view.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in view.to_numpy(dtype=str)]
    if max_rows and len(df) > max_rows:
        rows.append(f"\n_Showing {max_rows} of {len(df)} rows._")
    return "\n".join([header, sep, *rows])


def build_report(required: pd.DataFrame, command_plan: pd.DataFrame, risk: pd.DataFrame, validation: pd.DataFrame) -> str:
    simple_blockers = required[required["required_for_simple_core"] == True]
    full_only = required[(required["required_for_full_system"] == True) & (required["required_for_simple_core"] == False)]
    safe_commands = command_plan[command_plan["mutation_risk"].eq("RESEARCH_SAFE")] if not command_plan.empty else pd.DataFrame()
    avoid = risk[~risk["mutation_risk"].isin(["RESEARCH_SAFE"])] if not risk.empty else pd.DataFrame()
    return f"""# V0.8 External Data Refresh Runbook

Planning/runbook only. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- External/source-stale inputs requiring manual refresh: `{len(required)}`
- Inputs blocking V0.8 Simple Core/dashboard freshness: `{len(simple_blockers)}`
- Inputs blocking Full System only: `{len(full_only)}`
- Safe research/report commands identified: `{len(safe_commands['recommended_command'].drop_duplicates()) if not safe_commands.empty else 0}`
- Commands with runtime/network/broker/manual-review risk are listed under commands to avoid.

## Simple Core Freshness Blockers
{markdown_table(simple_blockers[['component', 'file_path', 'current_latest_data_date', 'expected_latest_date', 'source_type', 'stale_severity']])}

## Full System Only Blockers
{markdown_table(full_only[['component', 'file_path', 'current_latest_data_date', 'expected_latest_date', 'source_type', 'stale_severity']])}

## Manual Refresh Command Plan
{markdown_table(command_plan[['component', 'file_path', 'source_system', 'recommended_command', 'expected_generated_or_updated_file', 'mutation_risk', 'validation_command']])}

## Commands To Avoid Or Review
{markdown_table(avoid[['command', 'mutation_risk', 'risk_reason']])}

## Post-Refresh Recertification Sequence
{markdown_table(validation)}

## Hard Warning
This runbook does not authorize live trading, broker execution, tiny paper, or production routing. Do not run commands marked `WRITES_RUNTIME_STATE`, `MAY_CALL_BROKER`, `WRITES_ARCHIVE_CANONICAL`, or `MANUAL_REVIEW_REQUIRED` without a separate explicit approval and safety review.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    required = build_required_inputs()
    command_plan = build_command_plan(required)
    risk = build_mutation_risk(command_plan)
    validation = build_validation_plan()
    report = build_report(required, command_plan, risk, validation)

    required.to_csv(REQUIRED_OUT, index=False)
    command_plan.to_csv(COMMAND_OUT, index=False)
    risk.to_csv(RISK_OUT, index=False)
    validation.to_csv(VALIDATION_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    print(f"Wrote {rel(REQUIRED_OUT)}")
    print(f"Wrote {rel(COMMAND_OUT)}")
    print(f"Wrote {rel(RISK_OUT)}")
    print(f"Wrote {rel(VALIDATION_OUT)}")
    print(f"Wrote {rel(REPORT_OUT)}")
    print(f"Wrote {rel(DOC_PATH)}")


if __name__ == "__main__":
    main()
