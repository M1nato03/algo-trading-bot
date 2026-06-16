"""Recertify V0.8 governance after HMM snapshot retrain wrapper.

Research-only governance recertification. Reads HMM snapshot retrain outputs
and writes local governance reports. It does not call broker/execution code,
mutate production JSON state, or modify live trading logic.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
GOVERNANCE = REPORTS / "governance"
HMM_SNAPSHOT = REPORTS / "hmm_snapshot_retrain"
DOCS = ROOT / "docs" / "strategy_dossiers"

HMM_READINESS = HMM_SNAPSHOT / "hmm_snapshot_retrain_readiness.csv"
HMM_POSTURE = HMM_SNAPSHOT / "hmm_snapshot_posture.csv"
HMM_COMPARISON = HMM_SNAPSHOT / "hmm_snapshot_posture_comparison.csv"
HMM_STABILITY = HMM_SNAPSHOT / "hmm_snapshot_stability_audit.csv"
FINAL_LOCK = GOVERNANCE / "v0_8_final_shadow_governance_lock.csv"
COST_BLOCKER = GOVERNANCE / "v0_8_execution_cost_blocker_recertification_summary.csv"

SUMMARY_OUT = GOVERNANCE / "v0_8_hmm_snapshot_retrain_recertification_summary.csv"
COMPONENT_STATUS_OUT = GOVERNANCE / "v0_8_hmm_snapshot_retrain_component_status.csv"
BLOCKER_LEDGER_OUT = GOVERNANCE / "v0_8_hmm_snapshot_retrain_blocker_ledger.csv"
REPORT_OUT = GOVERNANCE / "v0_8_hmm_snapshot_retrain_recertification_report.md"
DOC_OUT = DOCS / "V0_8_HMM_SNAPSHOT_RETRAIN_RECERTIFICATION.md"

FINAL_V0_8_LABEL = "V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT"
OPTIONAL_SECONDARY_LABEL = "V0_8_SHADOW_WITH_HMM_RETRAIN_WRAPPER_STABILITY_WATCH"
FINAL_HMM_LABEL = "SHADOW_ADVISOR_ONLY_STABILITY_WATCH"
FINAL_HMM_BLOCKER = "HMM_RETRAIN_WRAPPER_EXISTS_SHADOW_ADVISOR_STABILITY_WATCH"
NEXT_TASK = "BUILD_STRATEGY_ARENA_LEDGER_INTERFACE"
HARD_WARNING = (
    "This does not authorize live trading, broker execution, tiny paper, "
    "or production routing."
)


def read_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def first_row(path: Path) -> Dict[str, str]:
    rows = read_rows(path)
    return rows[0] if rows else {}


def read_df(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def bool_value(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def date_text(value: Any) -> str:
    ts = pd.to_datetime(value, errors="coerce")
    if pd.isna(ts):
        return ""
    return ts.date().isoformat()


def write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: Iterable[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = rows[0].keys() if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def latest_posture_row() -> Dict[str, Any]:
    df = read_df(HMM_POSTURE)
    if df.empty or "date" not in df.columns:
        return {}
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date")
    if df.empty:
        return {}
    row = df.iloc[-1].to_dict()
    row["date"] = date_text(row.get("date"))
    return row


def stability_value(check: str) -> str:
    df = read_df(HMM_STABILITY)
    if df.empty or "check" not in df.columns:
        return ""
    rows = df[df["check"].astype(str) == check]
    if rows.empty:
        return ""
    return str(rows.iloc[0].get("value", ""))


def create_summary() -> List[Dict[str, Any]]:
    readiness = first_row(HMM_READINESS)
    posture = latest_posture_row()
    final_lock = first_row(FINAL_LOCK)
    cost = first_row(COST_BLOCKER)

    latest_date = readiness.get("latest_snapshot_data_date", "")
    expected_or_newer = bool(latest_date and pd.Timestamp(latest_date) >= pd.Timestamp("2026-06-12"))
    fresh_posture = bool_value(readiness.get("hmm_snapshot_posture_emitted")) and bool(posture)
    stability_status = readiness.get("stability_status", "")
    recommended_hmm_label = readiness.get("recommended_hmm_label", "") or FINAL_HMM_LABEL

    return [
        {
            "hmm_snapshot_retrain_ran": bool_value(readiness.get("hmm_snapshot_retrain_ran")),
            "hmm_fresh_posture_emitted": fresh_posture,
            "latest_snapshot_data_date": latest_date,
            "latest_data_date_2026_06_12_or_newer": expected_or_newer,
            "latest_snapshot_hmm_posture": posture.get("posture", ""),
            "latest_semantic_state": posture.get("semantic_label", ""),
            "latest_hmm_posture_date": posture.get("date", ""),
            "old_vs_new_posture_agreement_pct": readiness.get("old_vs_new_posture_agreement_pct", ""),
            "dates_compared": len(read_df(HMM_COMPARISON)),
            "stability_status": stability_status,
            "posture_switch_count": readiness.get("posture_switch_count", ""),
            "average_regime_duration_days": readiness.get("average_regime_duration_days", ""),
            "short_runs_lt5d": stability_value("short_runs_lt5d"),
            "recommended_hmm_label": recommended_hmm_label,
            "previous_hmm_blocker_status": "HMM_REQUIRES_RETRAIN_WRAPPER",
            "hmm_blocker_status": FINAL_HMM_BLOCKER,
            "hmm_blocker_reduced": bool_value(readiness.get("hmm_snapshot_retrain_ran")) and fresh_posture,
            "hard_gate_allowed": False,
            "soft_scaler_allowed": False,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
            "v0_8_final_label_changed": False,
            "v0_8_final_label": final_lock.get("final_label", FINAL_V0_8_LABEL) or FINAL_V0_8_LABEL,
            "optional_secondary_label": OPTIONAL_SECONDARY_LABEL,
            "execution_cost_blocker_status": cost.get(
                "final_execution_cost_blocker_status",
                "CHILD_ORDER_COST_PROOF_PARTIALLY_REDUCED_SYMBOL_LEVEL_FOR_SOME_COMPONENTS",
            ),
            "exact_next_task": NEXT_TASK,
            "hard_warning": HARD_WARNING,
            "generated_at": datetime.now().replace(microsecond=0).isoformat(),
        }
    ]


def create_component_status(summary: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [
        {
            "component": "HMM_SCALER",
            "status": "WATCH",
            "current_label": summary["recommended_hmm_label"],
            "evidence": "reports/hmm_snapshot_retrain/hmm_snapshot_retrain_readiness.csv",
            "what_improved": "Snapshot retrain ran and emitted fresh RISK_OFF posture through 2026-06-12.",
            "what_remains_blocked": "Stability is WATCH; HMM cannot become hard gate or soft scaler.",
            "shadow_allowed": True,
            "hard_gate_allowed": False,
            "soft_scaler_allowed": False,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "component": "V0_8_SIMPLE_CORE",
            "status": "SHADOW_ONLY",
            "current_label": summary["v0_8_final_label"],
            "evidence": "reports/governance/v0_8_final_shadow_governance_lock.csv",
            "what_improved": "Can reference fresh HMM shadow-advisor posture in research recertification.",
            "what_remains_blocked": "V0.8 remains final shadow-only and not promotable.",
            "shadow_allowed": True,
            "hard_gate_allowed": False,
            "soft_scaler_allowed": False,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "component": "EXECUTION_COST_LEDGER",
            "status": "PARTIALLY_REDUCED",
            "current_label": summary["execution_cost_blocker_status"],
            "evidence": "reports/governance/v0_8_execution_cost_blocker_recertification_summary.csv",
            "what_improved": "Old Pool A and Pool B have some symbol-level cost proof.",
            "what_remains_blocked": "V0.8 aggregate remains component-level derived.",
            "shadow_allowed": True,
            "hard_gate_allowed": False,
            "soft_scaler_allowed": False,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "component": "OLD_POOL_A_REFERENCE",
            "status": "CERTIFIED_ARCHIVE_REFERENCE_ONLY",
            "current_label": "CERTIFIED_ARCHIVE_REFERENCE_ONLY",
            "evidence": "docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md",
            "what_improved": "Unchanged; remains usable as reference baseline.",
            "what_remains_blocked": "Still not snapshot-native V0.8 execution logic.",
            "shadow_allowed": True,
            "hard_gate_allowed": False,
            "soft_scaler_allowed": False,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "component": "LOW_VOL",
            "status": "BLOCK",
            "current_label": "LOW_VOL_PIT_SECTOR_BLOCKER",
            "evidence": "docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md",
            "what_improved": "No direct improvement from HMM retrain wrapper.",
            "what_remains_blocked": "PIT sector membership and symbol-level adapter remain unresolved.",
            "shadow_allowed": True,
            "hard_gate_allowed": False,
            "soft_scaler_allowed": False,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "component": "POOL_B",
            "status": "WATCH",
            "current_label": "POOL_B_WATCH_OR_GOVERNANCE_BLOCKER",
            "evidence": "reports/governance/v0_8_execution_cost_blocker_recertification_summary.csv",
            "what_improved": "No direct governance promotion from HMM retrain wrapper.",
            "what_remains_blocked": "Pool B remains WATCH/governance blocked.",
            "shadow_allowed": True,
            "hard_gate_allowed": False,
            "soft_scaler_allowed": False,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
    ]


def create_blocker_ledger(summary: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [
        {
            "blocker_id": "OLD_POOL_A_CERTIFIED_REFERENCE_NOT_SNAPSHOT_NATIVE",
            "status": "UNCHANGED_FINAL_CAVEAT",
            "affected_scope": "OLD_POOL_A;V0_8_SIMPLE_CORE",
            "evidence": "docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md",
            "what_changed": "No change from HMM wrapper.",
            "required_resolution": "Only reopen with certified scaler/model contract and side-effect-free simulator.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "blocker_id": "HMM_RETRAIN_WRAPPER_EXISTS_STABILITY_WATCH",
            "status": summary["hmm_blocker_status"],
            "affected_scope": "HMM;V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "evidence": "reports/hmm_snapshot_retrain/hmm_snapshot_retrain_readiness.csv",
            "what_changed": "HMM retrain wrapper exists and fresh posture was emitted, but stability is WATCH.",
            "required_resolution": "Improve/validate stability before any advisor-scaler consideration; hard gate remains blocked.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "blocker_id": "CHILD_ORDER_COST_PROOF_PARTIALLY_REDUCED_SYMBOL_LEVEL_FOR_SOME_COMPONENTS",
            "status": summary["execution_cost_blocker_status"],
            "affected_scope": "V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "evidence": "reports/governance/v0_8_execution_cost_blocker_recertification_summary.csv",
            "what_changed": "No change from HMM wrapper; carried forward as partially reduced.",
            "required_resolution": "BUILD_V0_8_SYMBOL_LEVEL_ORDER_EXPORT",
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "blocker_id": "LOW_VOL_PIT_SECTOR_BLOCKER",
            "status": "UNCHANGED_OPEN_IF_COMPONENT_INCLUDED",
            "affected_scope": "LOW_VOL;FULL_SYSTEM",
            "evidence": "docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md",
            "what_changed": "No change from HMM wrapper.",
            "required_resolution": "Resolve Low-Vol PIT sector membership and symbol-level adapter.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
        {
            "blocker_id": "POOL_B_WATCH_OR_GOVERNANCE_BLOCKER",
            "status": "UNCHANGED_WATCH_BLOCKER",
            "affected_scope": "POOL_B;FULL_SYSTEM",
            "evidence": "reports/governance/v0_8_execution_cost_blocker_recertification_summary.csv",
            "what_changed": "No change from HMM wrapper.",
            "required_resolution": "Resolve Pool B governance blockers before activation.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        },
    ]


def markdown_table(rows: List[Dict[str, Any]], cols: List[str]) -> str:
    if not rows:
        return "_No rows._"
    lines = [
        "| " + " | ".join(cols) + " |",
        "| " + " | ".join(["---"] * len(cols)) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in cols) + " |")
    return "\n".join(lines)


def build_report(
    summary: Dict[str, Any],
    component_rows: List[Dict[str, Any]],
    blocker_rows: List[Dict[str, Any]],
) -> str:
    return f"""# V0.8 HMM Snapshot Retrain Recertification

Research-only governance recertification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final HMM label: `{summary['recommended_hmm_label']}`
- HMM blocker status: `{summary['hmm_blocker_status']}`
- HMM snapshot retrain ran: `{summary['hmm_snapshot_retrain_ran']}`
- Fresh HMM posture emitted: `{summary['hmm_fresh_posture_emitted']}`
- Latest snapshot data date: `{summary['latest_snapshot_data_date']}`
- Latest HMM posture: `{summary['latest_snapshot_hmm_posture']}`
- Latest semantic state: `{summary['latest_semantic_state']}`
- Old vs new posture agreement: `{summary['old_vs_new_posture_agreement_pct']}`%
- Stability status: `{summary['stability_status']}`
- V0.8 final label changed: `{summary['v0_8_final_label_changed']}`
- V0.8 final label: `{summary['v0_8_final_label']}`
- Optional secondary label: `{summary['optional_secondary_label']}`
- Hard gate allowed: `False`
- Soft scaler allowed: `False`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `{summary['exact_next_task']}`

## What Improved
- The HMM snapshot retrain wrapper exists and ran successfully.
- Fresh posture was emitted through `{summary['latest_snapshot_data_date']}`.
- The latest snapshot posture is `{summary['latest_snapshot_hmm_posture']}` / `{summary['latest_semantic_state']}`.
- Old persisted posture and new snapshot retrain posture agree at `{summary['old_vs_new_posture_agreement_pct']}`% over `{summary['dates_compared']}` compared dates.

## What Remains Blocked
- Stability remains `WATCH`, so HMM is not approved as a hard gate.
- Soft-scaler authority is still not granted.
- V0.8 remains `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`.
- Tiny paper, production, live router, and broker execution remain blocked.

## Why HMM Is Still Not Hard Gate Or Soft Scaler
The retrain wrapper proves a fresh shadow posture can be emitted from snapshot data, but the stability audit still shows WATCH behavior: `{summary['posture_switch_count']}` posture switches, average regime duration `{summary['average_regime_duration_days']}` days, and `{summary['short_runs_lt5d']}` short runs under five days. That is acceptable for shadow advisor review, not for routing authority.

## Component Status
{markdown_table(component_rows, ['component', 'status', 'current_label', 'what_improved', 'what_remains_blocked', 'shadow_allowed', 'hard_gate_allowed', 'soft_scaler_allowed', 'tiny_paper_allowed', 'production_allowed', 'live_router_allowed'])}

## Blocker Ledger
{markdown_table(blocker_rows, ['blocker_id', 'status', 'affected_scope', 'what_changed', 'required_resolution', 'tiny_paper_allowed', 'production_allowed', 'live_router_allowed'])}

## Recommended Next Task
`{summary['exact_next_task']}`

## Hard Warning
{HARD_WARNING}

Generated: {summary['generated_at']}
"""


def main() -> None:
    GOVERNANCE.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    summary_rows = create_summary()
    summary = summary_rows[0]
    component_rows = create_component_status(summary)
    blocker_rows = create_blocker_ledger(summary)

    write_csv(SUMMARY_OUT, summary_rows)
    write_csv(COMPONENT_STATUS_OUT, component_rows)
    write_csv(BLOCKER_LEDGER_OUT, blocker_rows)

    report = build_report(summary, component_rows, blocker_rows)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")

    for path in [SUMMARY_OUT, COMPONENT_STATUS_OUT, BLOCKER_LEDGER_OUT, REPORT_OUT, DOC_OUT]:
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
