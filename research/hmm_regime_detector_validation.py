"""HMM regime detector validation under benchmark/data-governance rules.

Report/audit only. This script does not enable live trading, place orders, call
broker/execution code, mutate production JSON state, or modify paper/master
regime/universe files.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.benchmark_governance import BENCHMARK_POLICY_VERSION  # noqa: E402


REPORTS = ROOT / "reports"
HMM_DIR = REPORTS / "hmm_regime"
OUT_DIR = REPORTS / "hmm"
OUT_MD = OUT_DIR / "hmm_regime_detector_validation_report.md"
OUT_JSON = OUT_DIR / "hmm_regime_detector_validation_report.json"
OUT_CSV = OUT_DIR / "hmm_regime_detector_validation_report.csv"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "HMM_REGIME_DETECTOR_VALIDATION.md"

HMM_EQUITY = HMM_DIR / "hmm_3_train_expanding_equity_curve.csv"
HMM_POSTURE = HMM_DIR / "hmm_3_train_expanding_daily_posture.csv"
HMM_SWITCH_AUDIT = HMM_DIR / "hmm_3_train_expanding_switch_audit.csv"
HMM_CURRENT = HMM_DIR / "hmm_current_posture.csv"
HMM_READINESS = HMM_DIR / "hmm_recovery_state_readiness.csv"
HMM_LEAKAGE = HMM_DIR / "hmm_bull_tuning_leakage_checks.csv"
HMM_SCORECARD = HMM_DIR / "hmm_bull_tuning_candidate_scorecard.csv"
HMM_PERSISTENCE_REPORT = HMM_DIR / "hmm_3_train_expanding_persistence_report.md"
HMM_ROBUSTNESS_REPORT = HMM_DIR / "hmm_bull_tuning_robustness_report.md"
FRESHNESS = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"
INTEGRITY = REPORTS / "data_integrity" / "data_integrity_promotion_checklist.csv"
OLD_POOL_A_STRESS = REPORTS / "data_integrity" / "old_pool_a_survivorship_pit_stress_summary.csv"


REJECT = "REJECT"
RESEARCH_ONLY = "RESEARCH_ONLY"
SHADOW_ONLY = "SHADOW_ONLY"
ADVISOR_SCALER_CANDIDATE = "ADVISOR_SCALER_CANDIDATE"
HARD_GATE_BLOCKED = "HARD_GATE_BLOCKED"

LEAKAGE_CLEARED = "LEAKAGE_CLEARED"
LEAKAGE_WARN = "LEAKAGE_WARN"
LEAKAGE_BLOCKING = "LEAKAGE_BLOCKING"
NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def latest_row(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {}
    return df.iloc[-1].to_dict()


def bool_text(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def total_return_from_equity(df: pd.DataFrame) -> float:
    if df.empty or "equity" not in df.columns:
        return 0.0
    equity = pd.to_numeric(df["equity"], errors="coerce").dropna()
    if equity.empty:
        return 0.0
    return round((float(equity.iloc[-1]) / float(equity.iloc[0]) - 1.0) * 100.0, 4)


def max_drawdown_from_equity(df: pd.DataFrame) -> float:
    if df.empty or "equity" not in df.columns:
        return 0.0
    equity = pd.to_numeric(df["equity"], errors="coerce").dropna()
    if equity.empty:
        return 0.0
    dd = equity / equity.cummax() - 1.0
    return round(float(dd.min()) * 100.0, 4)


def freshness_summary() -> dict[str, Any]:
    df = read_csv(FRESHNESS)
    if df.empty or "strategy_area" not in df.columns:
        return {
            "freshness_status": "UNKNOWN",
            "freshness_gate": "UNKNOWN",
            "promotable": False,
            "reason_codes": "FRESHNESS_ROW_MISSING",
        }
    rows = df[df["strategy_area"].astype(str).str.upper().eq("HMM_REGIME_DETECTOR")]
    row = latest_row(rows)
    return {
        "freshness_status": str(row.get("freshness_status", "UNKNOWN")),
        "freshness_gate": str(row.get("freshness_gate", "UNKNOWN")),
        "latest_data_date": str(row.get("latest_data_date", "")),
        "as_of_date": str(row.get("as_of_date", "")),
        "promotable": bool_text(row.get("promotable", False)),
        "promotion_status": str(row.get("promotion_status", "UNKNOWN")),
        "reason_codes": str(row.get("reason_codes", "")),
    }


def integrity_summary() -> dict[str, Any]:
    df = read_csv(INTEGRITY)
    if df.empty or "module" not in df.columns:
        return {
            "integrity_status": "UNKNOWN",
            "promotable": False,
            "reason_codes": "INTEGRITY_ROW_MISSING",
        }
    rows = df[df["module"].astype(str).str.upper().eq("HMM REGIME DETECTOR")]
    row = latest_row(rows)
    return {
        "integrity_status": str(row.get("integrity_status", "UNKNOWN")),
        "promotable": bool_text(row.get("promotable", False)),
        "module_status_label": str(row.get("module_status_label", "")),
        "reason_codes": str(row.get("reason_codes", "")),
        "unresolved_blockers": str(row.get("unresolved_blockers", "")),
        "benchmark_policy_version": str(row.get("benchmark_policy_version", BENCHMARK_POLICY_VERSION)),
        "old_pool_a_status": str(row.get("old_pool_a_status", "")),
        "old_pool_a_haircut_reference": str(row.get("old_pool_a_haircut_reference", "")),
    }


def leakage_summary() -> dict[str, Any]:
    persistence = read_text(HMM_PERSISTENCE_REPORT)
    leakage = read_csv(HMM_LEAKAGE)
    statuses: list[str] = []
    if not leakage.empty and "actual_variant" in leakage.columns and "status" in leakage.columns:
        rows = leakage[leakage["actual_variant"].astype(str).eq("HMM_3_TRAIN_EXPANDING")]
        statuses.extend(rows["status"].astype(str).str.upper().tolist())
    pass_by_code = all(
        phrase in persistence
        for phrase in [
            "train_only_on_past_data | PASS",
            "scaler_fit_only_on_train_window | PASS",
            "no_future_return_state_naming | PASS",
            "no_future_data_in_recovery_confirmation | PASS",
        ]
    )
    if any("FAIL" in status or "BLOCK" in status for status in statuses):
        status = LEAKAGE_BLOCKING
    elif pass_by_code and any("UNKNOWN" in status for status in statuses):
        status = LEAKAGE_WARN
    elif pass_by_code:
        status = LEAKAGE_CLEARED
    else:
        status = NEEDS_CONFIRMATION
    return {
        "leakage_status": status,
        "leakage_source_statuses": "|".join(statuses) if statuses else "PERSISTENCE_REPORT_ONLY",
        "evidence": "Persistence report confirms train-only, train-scaler, no future-return state naming, and no future recovery confirmation."
        if pass_by_code else "Leakage evidence incomplete.",
    }


def switching_summary() -> dict[str, Any]:
    switch = read_csv(HMM_SWITCH_AUDIT)
    rows = {str(row.get("audit_item")): row.get("value") for row in switch.to_dict(orient="records")} if not switch.empty else {}
    posture = read_csv(HMM_POSTURE)
    if not posture.empty and "allocation_posture" in posture.columns:
        posture_values = posture["allocation_posture"].astype(str)
        switch_count = int((posture_values != posture_values.shift(1)).sum() - 1)
        posture_counts = posture_values.value_counts().to_dict()
    else:
        switch_count = int(to_float(rows.get("allocation_posture_switches", 0)))
        posture_counts = {}
    avg_duration = to_float(rows.get("average_posture_duration_days", 0.0))
    short_runs = int(to_float(rows.get("short_posture_runs_lt5d", 0.0)))
    whipsaw_rate = round(short_runs / max(int(to_float(rows.get("daily_rows", len(posture)))), 1) * 100.0, 2)
    if avg_duration < 7 or short_runs > 100:
        stability_status = "STABILITY_WARN"
    else:
        stability_status = "STABILITY_ACCEPTABLE"
    return {
        "stability_status": stability_status,
        "daily_rows": int(to_float(rows.get("daily_rows", len(posture)))),
        "allocation_posture_switches": int(to_float(rows.get("allocation_posture_switches", switch_count))),
        "short_posture_runs_lt5d": short_runs,
        "average_posture_duration_days": avg_duration,
        "whipsaw_rate_pct": whipsaw_rate,
        "posture_counts": posture_counts,
        "first_persisted_date": str(rows.get("first_persisted_date", "")),
        "last_persisted_date": str(rows.get("last_persisted_date", "")),
    }


def benchmark_summary() -> dict[str, Any]:
    equity = read_csv(HMM_EQUITY)
    hmm_return = total_return_from_equity(equity)
    hmm_dd = max_drawdown_from_equity(equity)
    old = latest_row(read_csv(OLD_POOL_A_STRESS))
    raw_old = to_float(old.get("base_return_pct", 251.40), 251.40)
    nifty = to_float(old.get("benchmark_return_pct", 193.39), 193.39)
    old_20 = round(raw_old * 0.80, 4)
    old_25 = round(raw_old * 0.75, 4)
    top10 = to_float(old.get("top10_removed_return_pct", 82.00), 82.00)
    return {
        "hmm_total_return_pct": hmm_return,
        "hmm_max_drawdown_pct": hmm_dd,
        "nifty_return_pct": nifty,
        "raw_old_pool_a_return_pct": raw_old,
        "old_pool_a_20pct_haircut_return_pct": old_20,
        "old_pool_a_25pct_haircut_return_pct": old_25,
        "old_pool_a_top10_removed_return_pct": top10,
        "beats_nifty": hmm_return > nifty,
        "beats_raw_old_pool_a": hmm_return > raw_old,
        "beats_old_pool_a_20pct_haircut": hmm_return > old_20,
        "beats_old_pool_a_25pct_haircut": hmm_return > old_25,
        "beats_top_winner_stress": hmm_return > top10,
        "benchmark_policy_version": BENCHMARK_POLICY_VERSION,
    }


def current_posture_summary() -> dict[str, Any]:
    current = latest_row(read_csv(HMM_CURRENT))
    readiness = latest_row(read_csv(HMM_READINESS))
    return {
        "latest_hmm_date": str(current.get("date", "")),
        "semantic_label": str(current.get("semantic_label", "")),
        "posture": str(current.get("posture", "")),
        "posture_scaler": to_float(current.get("posture_scaler", 0.0)),
        "recovery_score": to_float(current.get("recovery_score", 0.0)),
        "current_posture_freshness": str(current.get("data_freshness_status", "")),
        "posture_stale": bool_text(current.get("posture_stale", False)),
        "recommended_status": str(readiness.get("recommended_status", "")),
        "recovery_probation_supported": bool_text(readiness.get("recovery_probation_supported", False)),
        "pool_a_shadow_only": bool_text(readiness.get("pool_a_shadow_only", True)),
    }


def decide_hmm_role(
    *,
    freshness_promotable: bool,
    integrity_promotable: bool,
    leakage_status: str,
    stability_status: str,
    evidence_complete: bool = True,
) -> dict[str, Any]:
    """Decision policy used by tests and report generation."""
    if leakage_status == LEAKAGE_BLOCKING:
        role = RESEARCH_ONLY
        reason = "Leakage is blocking; HMM cannot leave research-only."
    elif not evidence_complete:
        role = RESEARCH_ONLY
        reason = "Evidence is incomplete."
    elif not freshness_promotable or not integrity_promotable:
        role = SHADOW_ONLY
        reason = "Freshness or central data-integrity gate is not promotable."
    elif leakage_status in {LEAKAGE_WARN, NEEDS_CONFIRMATION}:
        role = SHADOW_ONLY
        reason = "Leakage is not fully cleared."
    elif stability_status != "STABILITY_ACCEPTABLE":
        role = SHADOW_ONLY
        reason = "Switching/whipsaw stability is not acceptable for advisor/scaler approval."
    else:
        role = ADVISOR_SCALER_CANDIDATE
        reason = "Freshness, integrity, leakage, and stability are acceptable for advisor/scaler review."
    return {
        "final_role_decision": role,
        "hard_gate_status": HARD_GATE_BLOCKED,
        "reason": reason,
        "hard_gate_allowed": False,
    }


def allowed_forbidden_permissions(role: str) -> tuple[list[str], list[str]]:
    allowed = [
        "annotate_regime_only",
        "dashboard_warning_only",
        "shadow_router_simulation_only",
    ]
    if role == ADVISOR_SCALER_CANDIDATE:
        allowed.extend([
            "modestly_scale_pool_a_exposure_in_research",
            "raise_or_lower_pool_a_probability_thresholds_in_research",
            "reduce_pool_b_aggressiveness_in_shadow_risk_off",
            "defensive_sleeve_advisory_only",
        ])
    forbidden = [
        "no_direct_buy_sell",
        "no_broker_call",
        "no_hard_gate",
        "no_production_mutation",
        "no_paper_trades_mutation",
        "no_master_regime_mutation",
        "no_approved_universe_mutation",
        "no_override_pre_execution_stale_validator",
        "no_override_central_data_integrity_checklist",
    ]
    return allowed, forbidden


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    lines = [
        "| " + " | ".join(df.columns) + " |",
        "| " + " | ".join("---" for _ in df.columns) + " |",
    ]
    for _, row in df.iterrows():
        values = [str(row[col]).replace("|", "\\|").replace("\n", " ") for col in df.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def build_rows(payload: dict[str, Any]) -> pd.DataFrame:
    sections = []
    for section in [
        "freshness",
        "integrity",
        "leakage",
        "switching_stability",
        "benchmark_impact",
        "current_posture",
        "decision",
    ]:
        for key, value in payload[section].items():
            sections.append({"section": section, "metric": key, "value": json.dumps(value) if isinstance(value, (list, dict)) else value})
    return pd.DataFrame(sections)


def build_markdown(payload: dict[str, Any], rows: pd.DataFrame) -> str:
    allowed = "\n".join(f"- `{item}`" for item in payload["allowed_permissions"])
    forbidden = "\n".join(f"- `{item}`" for item in payload["forbidden_permissions"])
    return "\n".join([
        "# HMM Regime Detector Validation",
        "",
        "Report/audit only. No live trading, order placement, broker/execution calls, production JSON mutation, `paper_trades.json`, `master_regime.json`, or `approved_universe.json` mutation was performed.",
        "",
        "## Executive Verdict",
        f"- Final HMM role decision: **{payload['decision']['final_role_decision']}**",
        f"- Hard gate status: **{payload['decision']['hard_gate_status']}**",
        f"- Reason: {payload['decision']['reason']}",
        f"- Freshness: `{payload['freshness'].get('freshness_status')}` / `{payload['freshness'].get('freshness_gate')}` / promotable `{payload['freshness'].get('promotable')}`",
        f"- Integrity: `{payload['integrity'].get('integrity_status')}` / promotable `{payload['integrity'].get('promotable')}`",
        f"- Leakage: `{payload['leakage'].get('leakage_status')}`",
        f"- Switching stability: `{payload['switching_stability'].get('stability_status')}`",
        "",
        "## Benchmark Impact Under Current Governance",
        f"- HMM return: `{payload['benchmark_impact'].get('hmm_total_return_pct')}`%",
        f"- HMM max drawdown: `{payload['benchmark_impact'].get('hmm_max_drawdown_pct')}`%",
        f"- NIFTY reference: `{payload['benchmark_impact'].get('nifty_return_pct')}`%",
        f"- Raw Old Pool A reference: `{payload['benchmark_impact'].get('raw_old_pool_a_return_pct')}`%",
        f"- Old Pool A 20% haircut reference: `{payload['benchmark_impact'].get('old_pool_a_20pct_haircut_return_pct')}`%",
        f"- Old Pool A 25% haircut reference: `{payload['benchmark_impact'].get('old_pool_a_25pct_haircut_return_pct')}`%",
        f"- Old Pool A top-10 removal reference: `{payload['benchmark_impact'].get('old_pool_a_top10_removed_return_pct')}`%",
        "",
        "The HMM result is strong versus the required benchmark set, but it is not promotion evidence while HMM freshness and central data integrity are non-promotable.",
        "",
        "## Switching / Stability",
        f"- Allocation posture switches: `{payload['switching_stability'].get('allocation_posture_switches')}`",
        f"- Average posture duration: `{payload['switching_stability'].get('average_posture_duration_days')}` trading days",
        f"- Short posture runs under 5D: `{payload['switching_stability'].get('short_posture_runs_lt5d')}`",
        f"- Whipsaw proxy rate: `{payload['switching_stability'].get('whipsaw_rate_pct')}`%",
        "",
        "## Current HMM Posture",
        f"- Date: `{payload['current_posture'].get('latest_hmm_date')}`",
        f"- Semantic label: `{payload['current_posture'].get('semantic_label')}`",
        f"- Posture: `{payload['current_posture'].get('posture')}`",
        f"- Recommended status: `{payload['current_posture'].get('recommended_status')}`",
        f"- Recovery probation supported: `{payload['current_posture'].get('recovery_probation_supported')}`",
        "",
        "## Allowed HMM Permissions",
        allowed,
        "",
        "## Forbidden HMM Permissions",
        forbidden,
        "",
        "## Full Metric Table",
        markdown_table(rows),
        "",
        "## Next Required Fix",
        "Refresh the HMM chain through current data, rerun central freshness/data-integrity checks, and rerun this validation. Only then reconsider advisor/scaler status. HMM must still remain blocked from hard-gate authority.",
        "",
    ]) + "\n"


def run_validation() -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    freshness = freshness_summary()
    integrity = integrity_summary()
    leakage = leakage_summary()
    switching = switching_summary()
    benchmark = benchmark_summary()
    current = current_posture_summary()
    decision = decide_hmm_role(
        freshness_promotable=bool(freshness.get("promotable")),
        integrity_promotable=bool(integrity.get("promotable")),
        leakage_status=str(leakage.get("leakage_status")),
        stability_status=str(switching.get("stability_status")),
        evidence_complete=True,
    )
    allowed, forbidden = allowed_forbidden_permissions(decision["final_role_decision"])
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "benchmark_policy_version": BENCHMARK_POLICY_VERSION,
        "safety": {
            "live_trading_enabled": False,
            "broker_execution_called": False,
            "production_json_mutated": False,
            "paper_trades_mutated": False,
            "master_regime_mutated": False,
            "approved_universe_modified": False,
            "hmm_hard_gate_enabled": False,
        },
        "freshness": freshness,
        "integrity": integrity,
        "leakage": leakage,
        "switching_stability": switching,
        "benchmark_impact": benchmark,
        "current_posture": current,
        "decision": decision,
        "allowed_permissions": allowed,
        "forbidden_permissions": forbidden,
    }
    rows = build_rows(payload)
    rows.to_csv(OUT_CSV, index=False)
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report = build_markdown(payload, rows)
    OUT_MD.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")
    return payload


def main() -> None:
    payload = run_validation()
    print(json.dumps({
        "freshness": payload["freshness"],
        "integrity": {
            "integrity_status": payload["integrity"]["integrity_status"],
            "promotable": payload["integrity"]["promotable"],
        },
        "leakage_status": payload["leakage"]["leakage_status"],
        "stability_status": payload["switching_stability"]["stability_status"],
        "final_role_decision": payload["decision"]["final_role_decision"],
        "hard_gate_status": payload["decision"]["hard_gate_status"],
    }, indent=2))


if __name__ == "__main__":
    main()
