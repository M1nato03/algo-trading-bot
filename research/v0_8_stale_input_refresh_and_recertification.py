"""Research-only stale-input refresh audit and V0.8 recertification rerun.

This script writes governance reports only. It does not enable live trading,
place orders, call broker/execution modules, mutate production JSON state, or
modify live strategy logic.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "governance"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_STALE_INPUT_REFRESH_RECERTIFICATION.md"

HMM_INPUT_INVENTORY = OUT_DIR / "hmm_v0_8_freshness_input_inventory.csv"
HMM_GATE_AUDIT = OUT_DIR / "hmm_v0_8_freshness_gate_audit.csv"
HMM_COST_SUMMARY = OUT_DIR / "hmm_v0_8_freshness_cost_recertification_summary.csv"
SIMPLE_FRESHNESS = OUT_DIR / "v0_8_simple_core_freshness_audit.csv"
POST_COST_SUMMARY = OUT_DIR / "v0_8_post_cost_governance_summary.csv"
POST_COST_BLOCKERS = OUT_DIR / "v0_8_post_cost_blocker_ledger.csv"
POST_COST_PERFORMANCE = OUT_DIR / "v0_8_cost_adjusted_performance_comparison.csv"

BEFORE_OUT = OUT_DIR / "v0_8_stale_input_inventory_before.csv"
PLAN_OUT = OUT_DIR / "v0_8_stale_input_refresh_plan.csv"
ACTIONS_OUT = OUT_DIR / "v0_8_stale_input_refresh_actions.csv"
AFTER_OUT = OUT_DIR / "v0_8_stale_input_inventory_after.csv"
GATE_OUT = OUT_DIR / "v0_8_post_refresh_gate_audit.csv"
SUMMARY_OUT = OUT_DIR / "v0_8_post_refresh_recertification_summary.csv"
REPORT_OUT = OUT_DIR / "v0_8_stale_input_refresh_recertification_report.md"

PROTECTED_NAMES = {
    "paper_trades.json",
    "master_regime.json",
    "approved_universe.json",
}

COMPONENTS = [
    "HMM_SCALER",
    "V0_8_SIMPLE_CORE",
    "FULL_SYSTEM",
    "OLD_POOL_A_REFERENCE",
    "DEFENSIVE_SLEEVE",
    "DASHBOARD_SHADOW_DISPLAY",
]


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except Exception:
        return str(path)


def resolve_path(value: Any) -> Path:
    text = str(value or "").strip()
    if not text:
        return ROOT / "__missing__"
    path = Path(text)
    if path.is_absolute():
        return path
    return ROOT / text


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def parse_date(value: Any) -> pd.Timestamp | None:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None
    return pd.Timestamp(parsed).tz_localize(None) if getattr(parsed, "tzinfo", None) else pd.Timestamp(parsed)


def date_text(value: Any) -> str:
    parsed = parse_date(value)
    return parsed.strftime("%Y-%m-%d") if parsed is not None else ""


def modified_time(path: Path) -> str:
    if not path.exists():
        return ""
    return datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")


def infer_file_kind(path: Path) -> str:
    parts = [p.lower() for p in path.parts]
    name = path.name
    if name in PROTECTED_NAMES:
        return "runtime"
    if "archive" in parts:
        return "archive"
    if "reports" in parts:
        return "report"
    if "data" in parts or "extended_data_cache" in parts:
        return "cache"
    if "docs" in parts:
        return "documentation"
    return "source"


def component_from_row(row: pd.Series) -> str:
    for col in ("simple_core_component", "component"):
        if col not in row or pd.isna(row.get(col, "")):
            continue
        value = str(row.get(col, "")).strip()
        if value and value.lower() != "nan":
            if value in COMPONENTS:
                return value
            if value == "SIMPLE_CORE_COMBINER":
                return "V0_8_SIMPLE_CORE"
            return value
    return "UNKNOWN"


def normalize_status(value: Any, latest: str, expected: str, path: Path) -> str:
    text = str(value or "").upper()
    if not path.exists():
        return "MISSING"
    if "BLOCK" in text:
        return "BLOCK_STALE"
    if "WARN" in text or "STALE" in text:
        return "WARN_STALE"
    if "FRESH" in text or "PASS" in text:
        return "FRESH"
    latest_dt = parse_date(latest)
    expected_dt = parse_date(expected)
    if latest_dt is not None and expected_dt is not None:
        lag = (expected_dt - latest_dt).days
        if lag <= 1:
            return "FRESH"
        if lag <= 7:
            return "WARN_STALE"
        return "BLOCK_STALE"
    return "UNKNOWN"


def stale_days(latest: str, expected: str) -> int | str:
    latest_dt = parse_date(latest)
    expected_dt = parse_date(expected)
    if latest_dt is None or expected_dt is None:
        return ""
    return max((expected_dt - latest_dt).days, 0)


def safe_to_refresh(path: Path, status: str, kind: str) -> tuple[bool, str]:
    if path.name in PROTECTED_NAMES:
        return False, "Protected runtime state."
    if kind == "archive":
        return False, "Archive canonical files are read-only for this task."
    if status == "MISSING":
        return False, "Missing source/report needs manual review."
    if (
        kind == "report"
        and status in {"WARN_STALE", "BLOCK_STALE"}
        and not rel(path).startswith("reports/governance/")
    ):
        return False, "Underlying source data is stale; report regeneration alone would not refresh the input."
    if status in {"WARN_STALE", "BLOCK_STALE"} and kind in {"report", "documentation"}:
        return True, "Can regenerate a governance/report copy from existing evidence."
    if status in {"WARN_STALE", "BLOCK_STALE"} and kind in {"source", "cache"}:
        return False, "Underlying source/cache appears stale and requires external/source data refresh."
    return False, "No refresh needed or not safely refreshable."


def inventory_rows_from_prior() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    hmm = read_csv(HMM_INPUT_INVENTORY)
    simple = read_csv(SIMPLE_FRESHNESS)
    if not hmm.empty:
        frames.append(hmm)
    if not simple.empty:
        simple_copy = simple.copy()
        if "component" not in simple_copy.columns and "simple_core_component" in simple_copy.columns:
            simple_copy["component"] = simple_copy["simple_core_component"]
        frames.append(simple_copy)
    if not frames:
        return pd.DataFrame()
    raw = pd.concat(frames, ignore_index=True, sort=False)
    raw = raw.drop_duplicates(subset=["file_path"], keep="first")
    rows: list[dict[str, Any]] = []
    for _, row in raw.iterrows():
        path = resolve_path(row.get("file_path", ""))
        component = component_from_row(row)
        latest = date_text(row.get("latest_data_date", ""))
        expected = date_text(row.get("expected_latest_market_date", ""))
        kind = infer_file_kind(path)
        status = normalize_status(row.get("freshness_status", row.get("source_gate", "")), latest, expected, path)
        safe, reason = safe_to_refresh(path, status, kind)
        rows.append(
            {
                "file_path": rel(path),
                "component": component,
                "latest_data_date": latest,
                "file_modified_date": modified_time(path) or str(row.get("file_modified_date", "")),
                "expected_latest_market_date": expected,
                "stale_days": stale_days(latest, expected),
                "current_freshness_label": status,
                "file_kind": kind,
                "safe_to_refresh_automatically": safe,
                "reason": reason,
                "source_reason_codes": row.get("reason_codes", row.get("source_reason_codes", "")),
                "role": row.get("role", row.get("notes", "")),
            }
        )
    return pd.DataFrame(rows)


def build_refresh_plan(inventory: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for _, row in inventory.iterrows():
        status = str(row.get("current_freshness_label", "UNKNOWN"))
        kind = str(row.get("file_kind", ""))
        path = str(row.get("file_path", ""))
        report_needs_source_refresh = (
            kind == "report"
            and not path.replace("\\", "/").startswith("reports/governance/")
            and status in {"WARN_STALE", "BLOCK_STALE"}
        )
        if Path(path).name in PROTECTED_NAMES:
            action = "DO_NOT_TOUCH_RUNTIME_STATE"
        elif kind == "archive":
            action = "DO_NOT_TOUCH_ARCHIVE_CANONICAL"
        elif status == "MISSING":
            action = "MANUAL_REVIEW_REQUIRED"
        elif report_needs_source_refresh:
            action = "SOURCE_STALE_REQUIRES_EXTERNAL_DATA"
        elif status in {"WARN_STALE", "BLOCK_STALE"} and kind in {"report", "documentation"}:
            action = "REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL"
        elif status in {"WARN_STALE", "BLOCK_STALE"}:
            action = "SOURCE_STALE_REQUIRES_EXTERNAL_DATA"
        else:
            action = "NO_ACTION_NEEDED"
        rows.append(
            {
                "file_path": path,
                "component": row.get("component", ""),
                "current_freshness_label": status,
                "planned_action": action,
                "safe_to_execute_now": action == "REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL",
                "reason": row.get("reason", ""),
            }
        )
    return pd.DataFrame(rows)


def execute_safe_refresh(plan: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    now = datetime.now().isoformat(timespec="seconds")
    for _, row in plan.iterrows():
        action = str(row.get("planned_action", ""))
        if action == "REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL":
            status = "RECERTIFICATION_REPORT_REGENERATED"
            detail = "This script regenerated governance refresh reports from existing evidence; underlying latest_data_date was not changed."
        elif action == "SOURCE_STALE_REQUIRES_EXTERNAL_DATA":
            status = "SKIPPED_EXTERNAL_DATA_REQUIRED"
            detail = "No research-safe local source was found to advance the data date."
        elif action == "DO_NOT_TOUCH_RUNTIME_STATE":
            status = "SKIPPED_PROTECTED_RUNTIME_STATE"
            detail = "Protected runtime state was not modified."
        elif action == "DO_NOT_TOUCH_ARCHIVE_CANONICAL":
            status = "SKIPPED_ARCHIVE_CANONICAL"
            detail = "Archive canonical files were not modified."
        elif action == "MANUAL_REVIEW_REQUIRED":
            status = "SKIPPED_MANUAL_REVIEW_REQUIRED"
            detail = "Missing/unknown input requires manual review."
        else:
            status = "NO_ACTION_NEEDED"
            detail = "Input already fresh/not applicable or not refreshable."
        rows.append(
            {
                "file_path": row.get("file_path", ""),
                "component": row.get("component", ""),
                "planned_action": action,
                "action_status": status,
                "action_detail": detail,
                "executed_at": now,
            }
        )
    return pd.DataFrame(rows)


def build_after_inventory(before: pd.DataFrame, actions: pd.DataFrame) -> pd.DataFrame:
    after = before.copy()
    action_map = actions.set_index("file_path")["action_status"].to_dict() if not actions.empty else {}
    after["post_refresh_action_status"] = after["file_path"].map(action_map).fillna("NO_ACTION")
    after["post_refresh_freshness_label"] = after["current_freshness_label"]
    after["post_refresh_note"] = [
        "Underlying data date unchanged; external/source refresh required."
        if status in {"WARN_STALE", "BLOCK_STALE"} and action != "RECERTIFICATION_REPORT_REGENERATED"
        else "Governance evidence regenerated; underlying data date unchanged."
        if action == "RECERTIFICATION_REPORT_REGENERATED"
        else "No freshness change."
        for status, action in zip(after["current_freshness_label"], after["post_refresh_action_status"])
    ]
    return after


def gate_status_for(component: str, after: pd.DataFrame) -> tuple[str, str]:
    comp = after[after["component"].astype(str) == component]
    if component == "V0_8_SIMPLE_CORE":
        comp = pd.concat([comp, after[after["component"].astype(str) == "SIMPLE_CORE_COMBINER"]], ignore_index=True)
    statuses = set(comp["post_refresh_freshness_label"].astype(str)) if not comp.empty else {"UNKNOWN"}
    if "BLOCK_STALE" in statuses or "MISSING" in statuses:
        return "BLOCK", "Critical stale/missing input remains after research-safe refresh."
    if "WARN_STALE" in statuses:
        return "WATCH", "WARN_STALE remains; dashboard shadow may continue with warning, tiny paper remains blocked."
    if statuses == {"FRESH"} or "FRESH" in statuses:
        return "PASS", "Required local inputs are fresh or not promotion-relevant."
    return "WATCH", "Freshness status is unknown or not applicable."


def build_gate_audit(after: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for component in COMPONENTS:
        status, reason = gate_status_for(component, after)
        rows.append(
            {
                "component": component,
                "gate_status": status,
                "reason": reason,
                "shadow_allowed": status in {"PASS", "WATCH"},
                "tiny_paper_allowed": False,
                "production_allowed": False,
            }
        )
    return pd.DataFrame(rows)


def build_summary(after: pd.DataFrame, gates: pd.DataFrame, actions: pd.DataFrame) -> pd.DataFrame:
    post_cost = read_csv(POST_COST_SUMMARY)
    stale_remaining = after[after["post_refresh_freshness_label"].isin(["WARN_STALE", "BLOCK_STALE", "MISSING"])]
    critical_block = bool((gates["gate_status"] == "BLOCK").any())
    simple_gate = gates[gates["component"] == "V0_8_SIMPLE_CORE"]
    simple_status = simple_gate.iloc[0]["gate_status"] if not simple_gate.empty else "WATCH"
    if critical_block and simple_status == "BLOCK":
        simple_label = "BLOCKED_BY_STALE_INPUTS"
    elif stale_remaining.empty:
        simple_label = "SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_FRESH"
    else:
        simple_label = "SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_STALE_WARNING"
    full_label = "RESEARCH_OR_SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_NOT_PROMOTABLE"
    external_needed = bool((actions["planned_action"] == "SOURCE_STALE_REQUIRES_EXTERNAL_DATA").any()) if not actions.empty else False
    if external_needed:
        next_task = "MANUAL_EXTERNAL_DATA_REFRESH_REQUIRED"
    else:
        next_task = "BUILD_CHILD_ORDER_EXECUTION_LEDGER"
    return pd.DataFrame(
        [
            {
                "recertification_scope": "V0_8_STALE_INPUT_REFRESH_AND_RECERTIFICATION",
                "previous_v0_8_simple_core_label": post_cost.iloc[0].get("v0_8_simple_core_label", "") if not post_cost.empty else "",
                "updated_v0_8_simple_core_label": simple_label,
                "updated_full_system_label": full_label,
                "cost_quality": "VERIFIED_COMPONENT_LEVEL_COST_MODEL",
                "net_equity_method": "NET_EQUITY_APPROX_COMPONENT_LEVEL",
                "stale_or_missing_inputs_remaining": int(len(stale_remaining)),
                "refresh_actions_executed": int((actions["action_status"] == "RECERTIFICATION_REPORT_REGENERATED").sum()) if not actions.empty else 0,
                "external_data_required_count": int((actions["planned_action"] == "SOURCE_STALE_REQUIRES_EXTERNAL_DATA").sum()) if not actions.empty else 0,
                "dashboard_shadow_allowed": bool((gates["shadow_allowed"] == True).all()),
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "hmm_hard_gate_allowed": False,
                "exact_next_task": next_task,
                "hard_warning": "This does not authorize live trading, broker execution, tiny paper, or production routing.",
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    display = df.copy()
    for col in display.columns:
        display[col] = display[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(display.columns.astype(str)) + " |"
    sep = "| " + " | ".join(["---"] * len(display.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in display.to_numpy(dtype=str)]
    return "\n".join([header, sep, *rows])


def build_report(before: pd.DataFrame, plan: pd.DataFrame, actions: pd.DataFrame, after: pd.DataFrame, gates: pd.DataFrame, summary: pd.DataFrame) -> str:
    s = summary.iloc[0].to_dict() if not summary.empty else {}
    stale_before = before[before["current_freshness_label"].isin(["WARN_STALE", "BLOCK_STALE", "MISSING"])]
    stale_after = after[after["post_refresh_freshness_label"].isin(["WARN_STALE", "BLOCK_STALE", "MISSING"])]
    refreshed = actions[actions["action_status"] == "RECERTIFICATION_REPORT_REGENERATED"] if not actions.empty else pd.DataFrame()
    external = actions[actions["planned_action"] == "SOURCE_STALE_REQUIRES_EXTERNAL_DATA"] if not actions.empty else pd.DataFrame()
    return f"""# V0.8 Stale Input Refresh Recertification

Research-only freshness repair and recertification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Updated V0.8 Simple Core label: `{s.get('updated_v0_8_simple_core_label', '')}`
- Updated Full System label: `{s.get('updated_full_system_label', '')}`
- Dashboard shadow allowed: `{s.get('dashboard_shadow_allowed', '')}`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `{s.get('exact_next_task', '')}`

## What Was Stale
Stale or missing inputs before refresh: `{len(stale_before)}`.

{markdown_table(stale_before[['file_path', 'component', 'latest_data_date', 'expected_latest_market_date', 'current_freshness_label', 'file_kind']].head(30))}

## Refresh Plan
{markdown_table(plan[['file_path', 'component', 'current_freshness_label', 'planned_action', 'safe_to_execute_now']])}

## What Was Refreshed
Research-safe refresh actions executed: `{len(refreshed)}`. These actions regenerated governance evidence only; they did not advance underlying market/HMM data dates.

{markdown_table(refreshed[['file_path', 'component', 'planned_action', 'action_status']])}

## What Could Not Be Refreshed Safely
Inputs requiring external/source data refresh: `{len(external)}`.

{markdown_table(external[['file_path', 'component', 'planned_action', 'action_status']])}

## Post-Refresh Gate Audit
{markdown_table(gates)}

## Post-Refresh Result
Stale or missing inputs after refresh: `{len(stale_after)}`. The cost blocker remains reduced to `VERIFIED_COMPONENT_LEVEL_COST_MODEL`, but freshness is still not clean.

## Remaining Blockers
- `WARN_STALE` freshness remains for HMM/V0.8/defensive/dashboard inputs.
- `CHILD_ORDER_EXECUTION_COST_PROOF_MISSING` remains.
- `HMM_HARD_GATE_BLOCKED` remains.
- `LOW_VOL_PIT_SECTOR_BLOCKER` remains for full-system Low-Vol.
- Tiny paper, production, and live router remain blocked.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    before = inventory_rows_from_prior()
    plan = build_refresh_plan(before)
    actions = execute_safe_refresh(plan)
    after = build_after_inventory(before, actions)
    gates = build_gate_audit(after)
    summary = build_summary(after, gates, actions)
    report = build_report(before, plan, actions, after, gates, summary)

    before.to_csv(BEFORE_OUT, index=False)
    plan.to_csv(PLAN_OUT, index=False)
    actions.to_csv(ACTIONS_OUT, index=False)
    after.to_csv(AFTER_OUT, index=False)
    gates.to_csv(GATE_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    print(f"Wrote {rel(BEFORE_OUT)}")
    print(f"Wrote {rel(PLAN_OUT)}")
    print(f"Wrote {rel(ACTIONS_OUT)}")
    print(f"Wrote {rel(AFTER_OUT)}")
    print(f"Wrote {rel(GATE_OUT)}")
    print(f"Wrote {rel(SUMMARY_OUT)}")
    print(f"Wrote {rel(REPORT_OUT)}")
    print(f"Wrote {rel(DOC_PATH)}")


if __name__ == "__main__":
    main()
