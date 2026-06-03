"""Corporate-action, PIT, and structural data-integrity promotion checklist.

Audit/reporting only. This script reads existing guard, freshness, PIT,
survivorship, dividend, and strategy-health evidence, then writes promotion
checklist artifacts under reports/data_integrity/. It does not enable live
trading, place orders, call broker/execution modules, mutate production JSON
state, modify Pool A/Pool B execution, or edit approved_universe.json.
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

try:
    from research.benchmark_governance import benchmark_policy_metadata
except Exception:
    def benchmark_policy_metadata(checklist=None, old_pool_a_stress_summary=None):
        return {
            "benchmark_policy_version": "BENCHMARK_GOVERNANCE_UNAVAILABLE",
            "old_pool_a_status": "PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS",
            "old_pool_a_haircut_reference": "REQUIRED_20-25%_UNTIL_PIT_EVIDENCE_CLEARS",
            "nifty_reference": "REQUIRED",
            "data_integrity_promotable": False,
        }


REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "data_integrity"
DOC_PATH = ROOT / "docs" / "ops" / "CORPORATE_ACTION_DATA_INTEGRITY_PROMOTION_CHECKLIST.md"

OUT_JSON = OUT_DIR / "data_integrity_promotion_checklist.json"
OUT_CSV = OUT_DIR / "data_integrity_promotion_checklist.csv"
OUT_MD = OUT_DIR / "data_integrity_promotion_checklist.md"

CORP_BY_ENGINE = OUT_DIR / "corporate_action_data_guard_by_engine.csv"
CORP_SNAPSHOT = OUT_DIR / "corporate_action_data_guard_snapshot.csv"
CORP_REVIEW_QUEUE = OUT_DIR / "symbol_manual_review_queue.csv"
DIVIDEND_BY_ENGINE = OUT_DIR / "dividend_corporate_action_by_engine.csv"
OLD_POOL_A_SUMMARY = OUT_DIR / "old_pool_a_pit_universe_summary.csv"
OLD_POOL_A_SCORECARD = OUT_DIR / "old_pool_a_pit_evidence_scorecard.csv"
OLD_POOL_A_MISSING_DELISTED = OUT_DIR / "old_pool_a_missing_delisted_symbol_audit.csv"
OLD_POOL_A_FORENSICS_JSON = OUT_DIR / "old_pool_a_survivorship_symbol_audit.json"
OLD_POOL_A_FORENSICS_CSV = OUT_DIR / "old_pool_a_survivorship_symbol_audit.csv"
OLD_POOL_A_STRESS_SUMMARY = OUT_DIR / "old_pool_a_survivorship_pit_stress_summary.csv"
OLD_POOL_A_STRESS_BLOCKER_UPDATE = OUT_DIR / "old_pool_a_survivorship_pit_blocker_update.csv"
POOL_B_SUMMARY = REPORTS / "pool_b_certification" / "pool_b_pit_survivorship_summary.csv"
POOL_B_MANUAL_REVIEW_SUMMARY = REPORTS / "pool_b_certification" / "pool_b_corporate_action_manual_review_summary.csv"
POOL_B_BLOCKER_UPDATE = REPORTS / "pool_b_certification" / "pool_b_corporate_action_blocker_update.csv"
POOL_B_STRESS_SUMMARY = REPORTS / "pool_b_certification" / "pool_b_survivorship_pit_stress_summary.csv"
POOL_B_STRESS_BLOCKER_UPDATE = REPORTS / "pool_b_certification" / "pool_b_survivorship_pit_blocker_update.csv"
FRESHNESS_SUMMARY = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"
STRATEGY_HEALTH = REPORTS / "strategy_health" / "strategy_health_snapshot.csv"
HMM_VALIDATION_JSON = REPORTS / "hmm" / "hmm_regime_detector_validation_report.json"

PASS = "PASS"
WARN = "WARN"
FAIL = "FAIL"
UNKNOWN = "UNKNOWN"

DATA_INTEGRITY_PASS = "DATA_INTEGRITY_PASS"
CORPORATE_ACTION_UNKNOWN = "CORPORATE_ACTION_UNKNOWN"
SPLIT_RISK = "SPLIT_RISK"
DIVIDEND_NOT_REPLAYED = "DIVIDEND_NOT_REPLAYED"
SYMBOL_CHANGE_RISK = "SYMBOL_CHANGE_RISK"
DELISTED_SYMBOL_RISK = "DELISTED_SYMBOL_RISK"
SURVIVORSHIP_BIAS_RISK = "SURVIVORSHIP_BIAS_RISK"
POINT_IN_TIME_UNSAFE = "POINT_IN_TIME_UNSAFE"
ADJUSTED_OHLCV_ASSUMPTION = "ADJUSTED_OHLCV_ASSUMPTION"
CLOSE_EXECUTION_NOT_PROVEN = "CLOSE_EXECUTION_NOT_PROVEN"
COST_MODEL_INCOMPLETE = "COST_MODEL_INCOMPLETE"
PROMOTION_BLOCKED_DATA_INTEGRITY = "PROMOTION_BLOCKED_DATA_INTEGRITY"
RESEARCH_ONLY_NOT_PROMOTABLE = "RESEARCH_ONLY_NOT_PROMOTABLE"

CHECK_COLUMNS = [
    "freshness",
    "split_adjustment",
    "dividend_handling",
    "symbol_change_handling",
    "delisted_symbol_handling",
    "survivorship_bias",
    "point_in_time_safe",
    "close_execution_realism",
    "cost_slippage_model",
    "universe_reconstruction",
]

CHECK_REASON_MAP = {
    "freshness": [PROMOTION_BLOCKED_DATA_INTEGRITY],
    "split_adjustment": [SPLIT_RISK, ADJUSTED_OHLCV_ASSUMPTION],
    "dividend_handling": [DIVIDEND_NOT_REPLAYED],
    "symbol_change_handling": [SYMBOL_CHANGE_RISK],
    "delisted_symbol_handling": [DELISTED_SYMBOL_RISK],
    "survivorship_bias": [SURVIVORSHIP_BIAS_RISK],
    "point_in_time_safe": [POINT_IN_TIME_UNSAFE],
    "close_execution_realism": [CLOSE_EXECUTION_NOT_PROVEN],
    "cost_slippage_model": [COST_MODEL_INCOMPLETE],
    "universe_reconstruction": [SURVIVORSHIP_BIAS_RISK, POINT_IN_TIME_UNSAFE],
}

MODULES = [
    "Old Pool A Champion",
    "C466 Challenger",
    "Pool B Recovery",
    "Defensive Sleeve",
    "Low-Vol Sector Rotation",
    "HMM Regime Detector",
    "Full System v0.7",
    "Full System v0.8",
    "Strategy Health Monitor",
    "Pre-execution Validator",
    "Breakout Research Labs",
    "Valuation Research Labs",
    "Abnormal-Volume/Pattern Research Labs",
]

ENGINE_MAP = {
    "Old Pool A Champion": "OLD_POOL_A_CHAMPION",
    "C466 Challenger": "C466_CHALLENGER",
    "Pool B Recovery": "POOL_B_RECOVERY",
    "Defensive Sleeve": "DEFENSIVE_SLEEVE",
    "Low-Vol Sector Rotation": "LOW_VOL_SECTOR_ROTATION",
    "HMM Regime Detector": "HMM_REGIME_DETECTOR",
    "Full System v0.7": "FULL_SYSTEM_V0_7",
    "Full System v0.8": "FULL_SYSTEM_V0_8",
    "Strategy Health Monitor": "STRATEGY_HEALTH_MONITOR",
    "Pre-execution Validator": "PRE_EXECUTION_VALIDATOR",
    "Breakout Research Labs": "BREAKOUT_RESEARCH_LABS",
    "Valuation Research Labs": "VALUATION_RESEARCH_LABS",
    "Abnormal-Volume/Pattern Research Labs": "ABNORMAL_PATTERN_RESEARCH_LABS",
}

FRESHNESS_AREA_MAP = {
    "Old Pool A Champion": "OLD_POOL_A_CHAMPION",
    "Pool B Recovery": "POOL_B_RECOVERY",
    "Low-Vol Sector Rotation": "LOW_VOL_SECTOR_ROTATION",
    "HMM Regime Detector": "HMM_REGIME_DETECTOR",
    "Full System v0.7": "FULL_SYSTEM_V0_7",
    "Full System v0.8": "FULL_SYSTEM_V0_8",
    "Strategy Health Monitor": "STRATEGY_HEALTH_MONITOR",
}


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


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
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists() or path.stat().st_size <= 2:
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def normalize_status(value: Any) -> str:
    text = str(value or "").strip().upper()
    if text in {"PASS", "CLEARED", "DATA_OK", "PROMOTABLE", "TRUE", "YES"}:
        return PASS
    if text in {"WARN", "WARNING", "WATCH", "REDUCED_TO_WARN", "PARTIAL", "STALE_WARNING"}:
        return WARN
    if text in {"FAIL", "BLOCKING", "BLOCKED", "NOT_PROMOTABLE", "FALSE", "NO"}:
        return FAIL
    return UNKNOWN


def status_rank(status: str) -> int:
    return {PASS: 0, WARN: 1, UNKNOWN: 2, FAIL: 3}.get(normalize_status(status), 2)


def worst_status(statuses: list[str]) -> str:
    if not statuses:
        return UNKNOWN
    return max((normalize_status(status) for status in statuses), key=status_rank)


def evaluate_integrity_schema(
    checks: dict[str, str],
    extra_reason_codes: list[str] | None = None,
) -> dict[str, Any]:
    """Evaluate required data-integrity checks into the standard schema."""
    normalized = {name: normalize_status(checks.get(name, UNKNOWN)) for name in CHECK_COLUMNS}
    integrity_status = worst_status(list(normalized.values()))
    reason_codes: list[str] = list(extra_reason_codes or [])

    for name, status in normalized.items():
        if status != PASS:
            reason_codes.extend(CHECK_REASON_MAP.get(name, [CORPORATE_ACTION_UNKNOWN]))
            if status == UNKNOWN:
                reason_codes.append(CORPORATE_ACTION_UNKNOWN)

    if integrity_status == PASS:
        reason_codes.append(DATA_INTEGRITY_PASS)

    promotable = integrity_status == PASS
    if not promotable:
        reason_codes.extend([PROMOTION_BLOCKED_DATA_INTEGRITY, RESEARCH_ONLY_NOT_PROMOTABLE])

    return {
        "integrity_status": integrity_status,
        "promotable": bool(promotable),
        "checks": normalized,
        "reason_codes": list(dict.fromkeys(reason_codes)),
    }


def dashboard_integrity_label(record: dict[str, Any]) -> str:
    """Stable label used by dashboard/tests so integrity failures stay visible."""
    status = normalize_status(record.get("integrity_status"))
    if status == FAIL:
        prefix = "DATA_INTEGRITY_FAIL"
    elif status in {WARN, UNKNOWN}:
        prefix = "DATA_INTEGRITY_WARN"
    else:
        prefix = "DATA_INTEGRITY_PASS"
    if not bool(record.get("promotable", False)):
        return f"{prefix} | {RESEARCH_ONLY_NOT_PROMOTABLE}"
    return prefix


def pool_b_fake_split_like_dip_check(
    summary_row: dict[str, Any] | None,
    manual_review_row: dict[str, Any] | None = None,
) -> tuple[str, list[str], str]:
    """Classify whether Pool B split-like dip risk is safely handled."""
    if not summary_row:
        return UNKNOWN, [SPLIT_RISK, CORPORATE_ACTION_UNKNOWN], "Pool B PIT/corporate-action summary missing."
    corp_verdict = str(summary_row.get("corporate_action_verdict", "UNKNOWN")).upper()
    manual_review = int(pd.to_numeric(pd.Series([summary_row.get("symbols_requiring_manual_corporate_action_review", 0)]), errors="coerce").fillna(0).iloc[0])
    universe = str(summary_row.get("universe_source_verdict", "UNKNOWN")).upper()
    if manual_review_row:
        blocker_status = str(manual_review_row.get("corporate_action_blocker_status", "UNKNOWN")).upper()
        material_symbols = int(pd.to_numeric(pd.Series([manual_review_row.get("material_blocker_symbols", 0)]), errors="coerce").fillna(0).iloc[0])
        still_required = int(pd.to_numeric(pd.Series([manual_review_row.get("manual_review_still_required", 0)]), errors="coerce").fillna(0).iloc[0])
        reviewed = int(pd.to_numeric(pd.Series([manual_review_row.get("flagged_symbols_reviewed", 0)]), errors="coerce").fillna(0).iloc[0])
        if blocker_status == "CLEARED" and material_symbols == 0 and still_required == 0:
            if universe == "PIT_CONFIRMED":
                return PASS, [], f"manual_review_status=CLEARED; reviewed_symbols={reviewed}; material_blocker_symbols=0; universe_source={universe}."
            return (
                WARN,
                [ADJUSTED_OHLCV_ASSUMPTION, SURVIVORSHIP_BIAS_RISK, POINT_IN_TIME_UNSAFE],
                f"manual_review_status=CLEARED; reviewed_symbols={reviewed}; material_blocker_symbols=0; universe_source={universe}; PIT/survivorship still unresolved.",
            )
    if corp_verdict in {"PASS", "CLEARED", "DATA_OK"} and manual_review == 0 and universe == "PIT_CONFIRMED":
        return PASS, [], "Pool B corporate-action and PIT evidence is clear."
    return (
        FAIL if universe == "CURRENT_UNIVERSE_DERIVED" else WARN,
        [SPLIT_RISK, ADJUSTED_OHLCV_ASSUMPTION, SURVIVORSHIP_BIAS_RISK],
        f"corporate_action_verdict={corp_verdict}; manual_review_symbols={manual_review}; universe_source={universe}.",
    )


def pool_b_stress_evidence(
    stress_row: dict[str, Any] | None,
    stress_blockers: pd.DataFrame | None = None,
) -> tuple[str, list[str], str]:
    """Classify Pool B survivorship/PIT stress evidence for promotion gating."""
    if not stress_row:
        return UNKNOWN, [SURVIVORSHIP_BIAS_RISK, POINT_IN_TIME_UNSAFE], "Pool B survivorship/PIT stress summary missing."
    status = str(stress_row.get("updated_pool_b_health_recommendation", "UNKNOWN")).upper()
    pit = str(stress_row.get("pit_evidence_verdict", "UNKNOWN")).upper()
    promoted = str(stress_row.get("pool_b_promoted_to_active", "False")).lower() == "true"
    blockers = str(stress_row.get("data_integrity_remaining_blockers", ""))
    current_universe_blocker = ""
    if stress_blockers is not None and not stress_blockers.empty:
        rows = stress_blockers[stress_blockers.get("blocker", pd.Series(dtype=str)).astype(str).eq("PIT_universe_evidence")]
        if not rows.empty:
            current_universe_blocker = str(rows.iloc[0].get("evidence", ""))
    evidence = (
        f"stress_status={status}; pit_evidence={pit}; promoted_to_active={promoted}; "
        f"remaining_blockers={blockers}; {current_universe_blocker}"
    )
    reasons = [SURVIVORSHIP_BIAS_RISK, POINT_IN_TIME_UNSAFE, CLOSE_EXECUTION_NOT_PROVEN]
    if promoted:
        reasons.append(PROMOTION_BLOCKED_DATA_INTEGRITY)
    if status in {"WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS", "WATCH_BLOCKER"}:
        return FAIL, reasons, evidence
    if pit != "PIT_EVIDENCE_FOUND":
        return FAIL, reasons, evidence
    return PASS, [], evidence


def old_pool_a_stress_evidence(
    stress_row: dict[str, Any] | None,
    stress_blockers: pd.DataFrame | None = None,
) -> tuple[str, list[str], str]:
    """Classify Old Pool A survivorship/PIT stress evidence for promotion gating."""
    if not stress_row:
        return UNKNOWN, [SURVIVORSHIP_BIAS_RISK, POINT_IN_TIME_UNSAFE], "Old Pool A survivorship/PIT stress summary missing."
    decision = str(stress_row.get("updated_old_pool_a_benchmark_recommendation", "UNKNOWN")).upper()
    pit = str(stress_row.get("pit_evidence_verdict", "UNKNOWN")).upper()
    promoted = str(stress_row.get("old_pool_a_promoted", "False")).lower() == "true"
    blockers = str(stress_row.get("remaining_blockers", ""))
    static_universe_evidence = ""
    if stress_blockers is not None and not stress_blockers.empty:
        rows = stress_blockers[stress_blockers.get("blocker", pd.Series(dtype=str)).astype(str).eq("PIT_universe_evidence")]
        if not rows.empty:
            static_universe_evidence = str(rows.iloc[0].get("evidence", ""))
    evidence = (
        f"stress_decision={decision}; pit_evidence={pit}; promoted={promoted}; "
        f"remaining_blockers={blockers}; {static_universe_evidence}"
    )
    reasons = [
        SURVIVORSHIP_BIAS_RISK,
        POINT_IN_TIME_UNSAFE,
        SYMBOL_CHANGE_RISK,
        DELISTED_SYMBOL_RISK,
        ADJUSTED_OHLCV_ASSUMPTION,
        CLOSE_EXECUTION_NOT_PROVEN,
    ]
    if promoted:
        reasons.append(PROMOTION_BLOCKED_DATA_INTEGRITY)
    if "SURVIVORSHIP_WARNINGS" in decision or "WATCH_BLOCKER" in decision:
        return FAIL, reasons, evidence
    if pit != "PIT_EVIDENCE_FOUND":
        return FAIL, reasons, evidence
    if blockers and blockers.lower() not in {"none", "nan"}:
        return FAIL, reasons, evidence
    return PASS, [], evidence


def first_row(df: pd.DataFrame, column: str, value: str) -> dict[str, Any] | None:
    if df.empty or column not in df.columns:
        return None
    rows = df[df[column].astype(str).str.upper().eq(value.upper())]
    if rows.empty:
        return None
    return rows.iloc[0].to_dict()


def scalar(df: pd.DataFrame, column: str, value: str, target: str, default: Any = "") -> Any:
    row = first_row(df, column, value)
    if not row:
        return default
    return row.get(target, default)


def build_evidence_context() -> dict[str, Any]:
    return {
        "corp_by_engine": read_csv(CORP_BY_ENGINE),
        "corp_snapshot": read_csv(CORP_SNAPSHOT),
        "corp_review_queue": read_csv(CORP_REVIEW_QUEUE),
        "dividend_by_engine": read_csv(DIVIDEND_BY_ENGINE),
        "old_pool_a_summary": read_csv(OLD_POOL_A_SUMMARY),
        "old_pool_a_scorecard": read_csv(OLD_POOL_A_SCORECARD),
        "old_pool_a_missing_delisted": read_csv(OLD_POOL_A_MISSING_DELISTED),
        "old_pool_a_forensics": read_json(OLD_POOL_A_FORENSICS_JSON),
        "old_pool_a_forensics_findings": read_csv(OLD_POOL_A_FORENSICS_CSV),
        "old_pool_a_stress_summary": read_csv(OLD_POOL_A_STRESS_SUMMARY),
        "old_pool_a_stress_blocker_update": read_csv(OLD_POOL_A_STRESS_BLOCKER_UPDATE),
        "pool_b_summary": read_csv(POOL_B_SUMMARY),
        "pool_b_manual_review_summary": read_csv(POOL_B_MANUAL_REVIEW_SUMMARY),
        "pool_b_blocker_update": read_csv(POOL_B_BLOCKER_UPDATE),
        "pool_b_stress_summary": read_csv(POOL_B_STRESS_SUMMARY),
        "pool_b_stress_blocker_update": read_csv(POOL_B_STRESS_BLOCKER_UPDATE),
        "freshness": read_csv(FRESHNESS_SUMMARY),
        "strategy_health": read_csv(STRATEGY_HEALTH),
        "hmm_validation": read_json(HMM_VALIDATION_JSON),
    }


def freshness_status(module: str, context: dict[str, Any]) -> tuple[str, str]:
    area = FRESHNESS_AREA_MAP.get(module)
    if not area:
        return UNKNOWN, "No native freshness area mapped; central freshness coverage only or unguarded."
    row = first_row(context["freshness"], "strategy_area", area)
    if not row:
        return UNKNOWN, f"No freshness row for {area}."
    gate = str(row.get("freshness_gate", "UNKNOWN"))
    promotion = str(row.get("promotion_status", "UNKNOWN"))
    evidence = f"freshness_gate={gate}; freshness_status={row.get('freshness_status', '')}; promotion_status={promotion}; latest={row.get('latest_data_date', '')}."
    if str(row.get("promotable", "False")).lower() == "true" and gate == "PASS":
        return PASS, evidence
    return FAIL, evidence


def corp_engine_status(module: str, context: dict[str, Any]) -> tuple[str, str]:
    engine = ENGINE_MAP.get(module, module)
    row = first_row(context["corp_by_engine"], "engine", engine)
    if not row:
        return UNKNOWN, f"No corporate-action by-engine row for {engine}."
    status = normalize_status(row.get("overall_guard_status", UNKNOWN))
    return status, f"overall_guard_status={row.get('overall_guard_status')}; critical_blockers={row.get('critical_blockers', '')}."


def dividend_status(module: str, context: dict[str, Any]) -> tuple[str, str]:
    engine = ENGINE_MAP.get(module, module)
    if module == "HMM Regime Detector":
        engine = "HMM_3_TRAIN_EXPANDING"
    row = first_row(context["dividend_by_engine"], "engine", engine)
    if not row:
        if module in {"C466 Challenger", "Breakout Research Labs", "Valuation Research Labs", "Abnormal-Volume/Pattern Research Labs"}:
            return UNKNOWN, "No dividend/corporate-action replay evidence for this research lab."
        return WARN, "Dividend cashflows are not explicitly replayed or independently certified."
    status = normalize_status(row.get("status", UNKNOWN))
    return status, f"dividend_treatment={row.get('dividend_treatment')}; promotion_impact={row.get('promotion_impact')}."


def old_pool_a_evidence(context: dict[str, Any]) -> dict[str, Any]:
    summary = context["old_pool_a_summary"].iloc[0].to_dict() if not context["old_pool_a_summary"].empty else {}
    scorecard = context["old_pool_a_scorecard"]
    missing = context["old_pool_a_missing_delisted"]
    forensics = context.get("old_pool_a_forensics", {})
    stress = context["old_pool_a_stress_summary"].iloc[0].to_dict() if not context["old_pool_a_stress_summary"].empty else {}
    forensic_pit = str(forensics.get("pit_universe_status", "")).upper()
    forensic_survivorship = str(forensics.get("survivorship_status", "")).upper()
    pit_status = scalar(scorecard, "criterion", "Universe membership PIT proof", "status", "UNKNOWN")
    survivorship_status = scalar(scorecard, "criterion", "Survivorship risk", "status", "UNKNOWN")
    if forensic_pit == "POINT_IN_TIME_UNSAFE":
        pit_status = "FAIL"
    if forensic_survivorship == "SURVIVORSHIP_RISK":
        survivorship_status = "FAIL"
    return {
        "universe_source_verdict": summary.get("universe_source_verdict", "UNKNOWN"),
        "universe_source_evidence": summary.get("universe_source_evidence", ""),
        "oos_rows": summary.get("oos_rows", 0),
        "oos_range": f"{summary.get('oos_min_date', '')} to {summary.get('oos_max_date', '')}",
        "oos_unique_tickers": summary.get("oos_unique_tickers", 0),
        "traded_symbols_missing_from_current_approved": summary.get("traded_symbols_missing_from_current_approved", ""),
        "delisted_symbol_status": scalar(scorecard, "criterion", "Delisted/symbol-change representation", "status", "UNKNOWN"),
        "survivorship_status": survivorship_status,
        "pit_status": pit_status,
        "missing_delisted_rows": int(len(missing)) if not missing.empty else 0,
        "forensics_universe_source_classification": forensics.get("universe_source_classification", "UNKNOWN"),
        "forensics_survivorship_status": forensics.get("survivorship_status", "UNKNOWN"),
        "forensics_pit_universe_status": forensics.get("pit_universe_status", "UNKNOWN"),
        "stress_recommendation": stress.get("updated_old_pool_a_benchmark_recommendation", "UNKNOWN"),
        "stress_pit_evidence_verdict": stress.get("pit_evidence_verdict", "UNKNOWN"),
        "stress_remaining_blockers": stress.get("remaining_blockers", ""),
        "stress_top10_removed_return_pct": stress.get("top10_removed_return_pct", ""),
        "stress_random30_worst_return_pct": stress.get("random30_worst_return_pct", ""),
    }


def build_module_record(module: str, context: dict[str, Any]) -> dict[str, Any]:
    checks = {name: PASS for name in CHECK_COLUMNS}
    evidence_files: list[str] = []
    blockers: list[str] = []
    next_fix = "Close unresolved data-integrity blockers, then rerun this checklist."
    extra_reasons: list[str] = []

    fresh_status, fresh_evidence = freshness_status(module, context)
    checks["freshness"] = fresh_status
    evidence_files.append(rel(FRESHNESS_SUMMARY))
    if fresh_status != PASS:
        blockers.append(fresh_evidence)

    corp_status, corp_evidence = corp_engine_status(module, context)
    checks["split_adjustment"] = corp_status
    evidence_files.append(rel(CORP_BY_ENGINE))
    if corp_status != PASS:
        blockers.append(corp_evidence)

    div_status, div_evidence = dividend_status(module, context)
    checks["dividend_handling"] = div_status
    evidence_files.append(rel(DIVIDEND_BY_ENGINE))
    if div_status != PASS:
        blockers.append(div_evidence)

    checks["symbol_change_handling"] = WARN
    checks["delisted_symbol_handling"] = WARN
    checks["survivorship_bias"] = WARN
    checks["point_in_time_safe"] = WARN
    checks["close_execution_realism"] = WARN
    checks["cost_slippage_model"] = WARN
    checks["universe_reconstruction"] = WARN

    if module == "Old Pool A Champion":
        old = old_pool_a_evidence(context)
        stress_row = context["old_pool_a_stress_summary"].iloc[0].to_dict() if not context["old_pool_a_stress_summary"].empty else None
        stress_status, stress_reasons, stress_evidence = old_pool_a_stress_evidence(
            stress_row,
            context["old_pool_a_stress_blocker_update"],
        )
        checks["point_in_time_safe"] = normalize_status(old["pit_status"])
        checks["delisted_symbol_handling"] = normalize_status(old["delisted_symbol_status"])
        checks["survivorship_bias"] = normalize_status(old["survivorship_status"])
        checks["universe_reconstruction"] = FAIL if old.get("forensics_universe_source_classification") == "STATIC_APPROVED_UNIVERSE_FILTERED_HISTORY" else WARN
        if stress_status == FAIL:
            checks["symbol_change_handling"] = FAIL
            checks["delisted_symbol_handling"] = FAIL
            checks["close_execution_realism"] = FAIL
        extra_reasons.extend(stress_reasons)
        evidence_files.extend([
            rel(OLD_POOL_A_SUMMARY),
            rel(OLD_POOL_A_SCORECARD),
            rel(OLD_POOL_A_MISSING_DELISTED),
            rel(OLD_POOL_A_FORENSICS_JSON),
            rel(OLD_POOL_A_FORENSICS_CSV),
            rel(OLD_POOL_A_STRESS_SUMMARY),
            rel(OLD_POOL_A_STRESS_BLOCKER_UPDATE),
        ])
        blockers.append(
            "Old Pool A exact-replays archived OOS signals, but the parent master history is static-approved-universe filtered; PIT, delisted/symbol-change, and survivorship risks remain unresolved."
        )
        blockers.append(f"Old Pool A survivorship/PIT stress integration: {stress_evidence}")
        next_fix = "Build or source date-by-date historical universe membership and symbol-change mapping evidence for Old Pool A."
    elif module == "Pool B Recovery":
        pool_b_row = context["pool_b_summary"].iloc[0].to_dict() if not context["pool_b_summary"].empty else None
        manual_review_row = context["pool_b_manual_review_summary"].iloc[0].to_dict() if not context["pool_b_manual_review_summary"].empty else None
        split_status, split_reasons, split_evidence = pool_b_fake_split_like_dip_check(pool_b_row, manual_review_row)
        stress_row = context["pool_b_stress_summary"].iloc[0].to_dict() if not context["pool_b_stress_summary"].empty else None
        stress_status, stress_reasons, stress_evidence = pool_b_stress_evidence(stress_row, context["pool_b_stress_blocker_update"])
        checks["split_adjustment"] = split_status
        checks["symbol_change_handling"] = UNKNOWN
        checks["delisted_symbol_handling"] = UNKNOWN
        checks["survivorship_bias"] = FAIL
        checks["point_in_time_safe"] = FAIL
        checks["universe_reconstruction"] = FAIL
        if stress_status == FAIL:
            checks["close_execution_realism"] = FAIL
        extra_reasons.extend(split_reasons + stress_reasons)
        evidence_files.extend([
            rel(POOL_B_SUMMARY),
            rel(POOL_B_MANUAL_REVIEW_SUMMARY),
            rel(POOL_B_BLOCKER_UPDATE),
            rel(POOL_B_STRESS_SUMMARY),
            rel(POOL_B_STRESS_BLOCKER_UPDATE),
        ])
        blockers.append(f"Pool B fake split-like dip risk: {split_evidence}")
        blockers.append(f"Pool B survivorship/PIT stress integration: {stress_evidence}")
        next_fix = "Resolve Pool B PIT universe/survivorship evidence, close-fill realism, and B_RECOVERY_TREND vs A_BASELINE production-default blockers."
    elif module == "Defensive Sleeve":
        checks["symbol_change_handling"] = WARN
        checks["delisted_symbol_handling"] = WARN
        checks["survivorship_bias"] = WARN
        checks["point_in_time_safe"] = WARN
        checks["close_execution_realism"] = WARN
        checks["cost_slippage_model"] = WARN
        checks["universe_reconstruction"] = WARN
        blockers.append("Gold/Bharat Bond dividend/distribution handling is inherited from adjusted-price assumptions.")
        next_fix = "Document or model GOLDBEES and Bharat Bond distributions before promotion."
    elif module == "Low-Vol Sector Rotation":
        checks["point_in_time_safe"] = FAIL
        checks["universe_reconstruction"] = FAIL
        checks["survivorship_bias"] = FAIL
        blockers.append("Low-Vol sector membership is not point-in-time certified.")
        next_fix = "Build PIT sector constituent history or keep Low-Vol out of promotion path."
    elif module == "HMM Regime Detector":
        checks["point_in_time_safe"] = WARN
        checks["universe_reconstruction"] = PASS
        checks["survivorship_bias"] = WARN
        hmm_validation = context.get("hmm_validation", {})
        hmm_decision = hmm_validation.get("decision", {}) if isinstance(hmm_validation, dict) else {}
        hmm_freshness = hmm_validation.get("freshness", {}) if isinstance(hmm_validation, dict) else {}
        hmm_integrity = hmm_validation.get("integrity", {}) if isinstance(hmm_validation, dict) else {}
        evidence_files.append(rel(HMM_VALIDATION_JSON))
        blockers.append("HMM inherits Old Pool A/Defensive Sleeve assumptions and its persisted posture chain is stale.")
        if hmm_decision:
            blockers.append(
                "HMM validation decision: "
                f"{hmm_decision.get('final_role_decision', 'UNKNOWN')} / "
                f"{hmm_decision.get('hard_gate_status', 'HARD_GATE_BLOCKED')}; "
                f"freshness={hmm_freshness.get('freshness_status', 'UNKNOWN')}; "
                f"integrity={hmm_integrity.get('integrity_status', 'UNKNOWN')}."
            )
        next_fix = "Run focused HMM leakage/freshness approval checklist after refreshing posture."
    elif module in {"Full System v0.7", "Full System v0.8"}:
        checks["point_in_time_safe"] = WARN
        checks["universe_reconstruction"] = WARN
        checks["survivorship_bias"] = WARN
        blockers.append("Full-system router inherits component corporate-action, freshness, PIT, and dividend blockers.")
        next_fix = "Refresh/rebuild full-system chain and close component data-integrity blockers."
    elif module == "Strategy Health Monitor":
        checks["split_adjustment"] = WARN
        checks["dividend_handling"] = WARN
        checks["symbol_change_handling"] = WARN
        checks["delisted_symbol_handling"] = WARN
        checks["survivorship_bias"] = WARN
        checks["point_in_time_safe"] = WARN
        checks["close_execution_realism"] = PASS
        checks["cost_slippage_model"] = WARN
        checks["universe_reconstruction"] = WARN
        blockers.append("Strategy Health is a governance reader; it must display data-integrity failures but is not promotion evidence itself.")
        next_fix = "Keep Strategy Health labels wired to data-integrity/freshness failure codes."
    elif module == "Pre-execution Validator":
        checks["freshness"] = PASS
        checks["split_adjustment"] = WARN
        checks["dividend_handling"] = PASS
        checks["symbol_change_handling"] = WARN
        checks["delisted_symbol_handling"] = WARN
        checks["survivorship_bias"] = PASS
        checks["point_in_time_safe"] = PASS
        checks["close_execution_realism"] = WARN
        checks["cost_slippage_model"] = PASS
        checks["universe_reconstruction"] = PASS
        blockers.append("Validator blocks stale signals but does not independently verify corporate actions or NSE holiday calendar.")
        next_fix = "Feed data-integrity promotion checklist statuses into pre-execution validation."
    elif module == "C466 Challenger":
        checks["freshness"] = UNKNOWN
        checks["split_adjustment"] = UNKNOWN
        checks["dividend_handling"] = UNKNOWN
        checks["symbol_change_handling"] = UNKNOWN
        checks["delisted_symbol_handling"] = UNKNOWN
        checks["survivorship_bias"] = UNKNOWN
        checks["point_in_time_safe"] = UNKNOWN
        checks["close_execution_realism"] = WARN
        checks["cost_slippage_model"] = WARN
        checks["universe_reconstruction"] = UNKNOWN
        blockers.append("C466 has research evidence but not promotion-grade PIT/corporate-action certification.")
        next_fix = "Run C466-specific PIT/corporate-action/cost audit before any promotion comparison."
    else:
        checks = {name: UNKNOWN for name in CHECK_COLUMNS}
        checks["close_execution_realism"] = WARN
        checks["cost_slippage_model"] = WARN
        blockers.append("Older research lab lacks native data-integrity guard embedding.")
        next_fix = "Embed native guard or keep lab central-only/research-only."

    schema = evaluate_integrity_schema(checks, extra_reasons)
    module_status_label = dashboard_integrity_label(schema)
    return {
        "module": module,
        "engine_key": ENGINE_MAP.get(module, module),
        "integrity_status": schema["integrity_status"],
        "promotable": schema["promotable"],
        "module_status_label": module_status_label,
        "checks": schema["checks"],
        "reason_codes": schema["reason_codes"],
        "evidence_files": list(dict.fromkeys(evidence_files)),
        "unresolved_blockers": list(dict.fromkeys([b for b in blockers if b])),
        "next_required_fix": next_fix,
    }


def native_guard_coverage_gaps() -> list[dict[str, str]]:
    rows = [
        ("research/corporate_action_data_guard.py", "GUARDED", "Research-only corporate-action detector exists."),
        ("research/data_freshness_guard.py", "GUARDED", "Reusable freshness schema exists."),
        ("research/pre_execution_stale_signal_validator.py", "GUARDED", "Blocks stale/diagnostic scanner candidates; corporate action feed not native."),
        ("pool_b_scanner.py", "CENTRAL_ONLY", "Uses yfinance auto_adjust and symbol validation, but no native corporate-action guard before candidates."),
        ("archive/pool_a_daily_scanner_api.py", "CENTRAL_ONLY", "Diagnostic fallback and stale-signal validator exist; no native corporate-action promotion guard."),
        ("research/full_system_historical_replay_v0.py", "CENTRAL_ONLY", "Large replay reports caveats; consumes external guard outputs rather than native enforcement."),
        ("research/v0_8_promotion_path_audit.py", "CENTRAL_ONLY", "Reads freshness/corporate reports; not a detector."),
        ("research/hmm_current_posture_refresh.py", "CENTRAL_ONLY", "Regime refresh uses freshness context; not corporate-action aware."),
        ("research/low_vol_sector_rotation_daily_curve_builder.py", "CENTRAL_ONLY", "Daily MTM exists but PIT sector/corporate guard remains external."),
        ("research/breakout_shadow_tracker.py", "UNGUARDED", "Breakout highs can be corporate-action contaminated without native guard."),
        ("research/breakout_trade_plan_generator.py", "UNGUARDED", "Trade plans should block promotion when 52-week highs are integrity-unsafe."),
        ("research/valuation_reverse_dcf_mvp.py", "UNGUARDED", "Fundamental valuation lacks point-in-time fundamentals guard."),
        ("research/price_action_breakout_experiment.py", "UNGUARDED", "Pattern lab lacks native split/symbol-change guard."),
        ("advanced_tax_backtest.py", "ARCHIVE_ONLY", "Legacy root script; do not use for promotion without guard rewrite."),
        ("bear_dip_buyer.py / bear_dip_buyer_v3.py", "ARCHIVE_ONLY", "Legacy Pool B experiments; current scanner/replay supersedes them."),
    ]
    return [{"script": script, "coverage": coverage, "note": note} for script, coverage, note in rows]


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy() if max_rows is not None else df.copy()
    view = view.fillna("")
    headers = [str(col) for col in view.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for _, row in view.iterrows():
        values = [str(row[col]).replace("|", "\\|").replace("\n", " ") for col in view.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def module_rows_for_csv(records: list[dict[str, Any]]) -> pd.DataFrame:
    policy = benchmark_policy_metadata()
    rows = []
    for record in records:
        row = {
            "module": record["module"],
            "engine_key": record["engine_key"],
            "integrity_status": record["integrity_status"],
            "promotable": record["promotable"],
            "module_status_label": record["module_status_label"],
            "reason_codes": "|".join(record["reason_codes"]),
            "evidence_files": "|".join(record["evidence_files"]),
            "unresolved_blockers": " | ".join(record["unresolved_blockers"]),
            "next_required_fix": record["next_required_fix"],
            "benchmark_policy_version": policy.get("benchmark_policy_version", ""),
            "old_pool_a_status": policy.get("old_pool_a_status", ""),
            "old_pool_a_haircut_reference": policy.get("old_pool_a_haircut_reference", ""),
            "nifty_reference": policy.get("nifty_reference", ""),
            "data_integrity_promotable": record["promotable"],
        }
        for check_name in CHECK_COLUMNS:
            row[check_name] = record["checks"].get(check_name, UNKNOWN)
        rows.append(row)
    return pd.DataFrame(rows)


def build_markdown_report(records: list[dict[str, Any]], gaps: list[dict[str, str]], old_pool_a: dict[str, Any], pool_b: dict[str, Any]) -> str:
    summary = module_rows_for_csv(records)
    non_promotable = summary[summary["promotable"].astype(str).str.lower().ne("true")]
    fail_or_unknown = summary[summary["integrity_status"].isin([FAIL, UNKNOWN])]
    policy = benchmark_policy_metadata(summary, pd.DataFrame([old_pool_a]))
    lines = [
        "# Data Integrity Promotion Checklist",
        "",
        "Audit/report/checklist only. No live trading, order placement, broker/execution calls, production JSON mutation, Pool A/Pool B execution edits, or `approved_universe.json` edits were performed.",
        "",
        "## Executive Verdict",
        f"- Modules assessed: `{len(records)}`",
        f"- Non-promotable modules: `{len(non_promotable)}`",
        f"- FAIL/UNKNOWN modules: `{len(fail_or_unknown)}`",
        "- No strategy is marked production-ready from uncertain data.",
        "",
        "## Benchmark Governance Metadata",
        f"- benchmark_policy_version: `{policy.get('benchmark_policy_version')}`",
        f"- nifty_reference: `{policy.get('nifty_reference')}`",
        f"- old_pool_a_status: `{old_pool_a.get('stress_recommendation', policy.get('old_pool_a_status'))}`",
        f"- old_pool_a_haircut_reference: `{policy.get('old_pool_a_haircut_reference')}`",
        f"- data_integrity_promotable: `{policy.get('data_integrity_promotable')}`",
        "",
        "## Module-Level Status",
        markdown_table(summary[["module", "integrity_status", "promotable", "module_status_label", "reason_codes", "next_required_fix"]]),
        "",
        "## Old Pool A Delisted/Symbol-Change Evidence",
        f"- Universe source: `{old_pool_a.get('universe_source_verdict')}`",
        f"- Evidence: {old_pool_a.get('universe_source_evidence')}",
        f"- OOS rows/range: `{old_pool_a.get('oos_rows')}` rows, `{old_pool_a.get('oos_range')}`",
        f"- OOS unique tickers: `{old_pool_a.get('oos_unique_tickers')}`",
        f"- Traded symbols missing from current approved universe: `{old_pool_a.get('traded_symbols_missing_from_current_approved')}`",
        f"- Delisted/symbol-change status: `{old_pool_a.get('delisted_symbol_status')}`",
        f"- Survivorship status: `{old_pool_a.get('survivorship_status')}`",
        f"- PIT status: `{old_pool_a.get('pit_status')}`",
        f"- Survivorship/PIT stress recommendation: `{old_pool_a.get('stress_recommendation')}`",
        f"- Stress PIT evidence verdict: `{old_pool_a.get('stress_pit_evidence_verdict')}`",
        f"- Stress top-10 removal return: `{old_pool_a.get('stress_top10_removed_return_pct')}`%",
        f"- Stress random 30% removal worst return: `{old_pool_a.get('stress_random30_worst_return_pct')}`%",
        f"- Stress remaining blockers: `{old_pool_a.get('stress_remaining_blockers')}`",
        "- Blunt read: old walk-forward edge remains useful research evidence, but it is not promotion-safe until delisted/symbol-change representation is proven.",
        "",
        "## Pool B Corporate-Action/Split Safety",
        f"- Summary verdict: `{pool_b.get('status')}`",
        f"- Evidence: {pool_b.get('evidence')}",
        f"- Survivorship/PIT stress status: `{pool_b.get('stress_status')}`",
        f"- Stress evidence: {pool_b.get('stress_evidence')}",
        "- Blunt read: Pool B stays WATCH. Corporate-action overlap can be reduced by the manual review, but PIT universe, survivorship, close-fill realism, and native pre-candidate guard coverage still block promotion.",
        "",
        "## Native Guard Coverage Gaps",
        markdown_table(pd.DataFrame(gaps)),
        "",
        "## Promotion Blocking Rules",
        "- Unknown corporate-action handling blocks promotion.",
        "- Split risk blocks promotion.",
        "- Dividend/distribution assumptions block promotion where cashflows matter.",
        "- Point-in-time unsafe data blocks promotion.",
        "- Unresolved delisted/symbol-change handling blocks promotion.",
        "- Survivorship-bias risk blocks promotion.",
        "- Stale freshness guard status blocks promotion.",
        "",
        "## Required Next Fixes",
        "- Integrate corporate-action guard status into Pool B and breakout candidate generation before promotion.",
        "- Collect Old Pool A delisted/symbol-change evidence beyond current approved-universe overlap.",
        "- Build PIT sector-membership evidence for Low-Vol or keep it research-only.",
        "- Refresh HMM/v0.7/v0.8 stale chains and rerun freshness/integrity checks.",
        "- Add direct NSE/BSE corporate-action confirmation or clearly keep yfinance-adjusted assumptions as WARN.",
    ]
    return "\n".join(lines) + "\n"


def build_docs(records: list[dict[str, Any]], gaps: list[dict[str, str]]) -> str:
    summary = module_rows_for_csv(records)
    return "\n".join(
        [
            "# Corporate Action Data Integrity Promotion Checklist",
            "",
            "This checklist prevents strategy promotion from misleading adjusted OHLCV, split-distorted prices, stale symbols, survivorship-biased universes, and non-point-in-time data.",
            "",
            "## Standard Schema",
            "",
            "Each module receives `integrity_status`, `promotable`, a `checks` map, and `reason_codes`.",
            "",
            "Required check keys: `freshness`, `split_adjustment`, `dividend_handling`, `symbol_change_handling`, `delisted_symbol_handling`, `survivorship_bias`, `point_in_time_safe`, `close_execution_realism`, `cost_slippage_model`, and `universe_reconstruction`.",
            "",
            "Required reason codes include `DATA_INTEGRITY_PASS`, `CORPORATE_ACTION_UNKNOWN`, `SPLIT_RISK`, `DIVIDEND_NOT_REPLAYED`, `SYMBOL_CHANGE_RISK`, `DELISTED_SYMBOL_RISK`, `SURVIVORSHIP_BIAS_RISK`, `POINT_IN_TIME_UNSAFE`, `ADJUSTED_OHLCV_ASSUMPTION`, `CLOSE_EXECUTION_NOT_PROVEN`, `COST_MODEL_INCOMPLETE`, `PROMOTION_BLOCKED_DATA_INTEGRITY`, and `RESEARCH_ONLY_NOT_PROMOTABLE`.",
            "",
            "## Promotion Blocking Rules",
            "",
            "Any WARN, FAIL, or UNKNOWN in a blocking data-integrity check makes the module research-only. Do not convert WARN into PASS without evidence. Do not treat adjusted OHLCV as proof that dividends, splits, symbol changes, and delistings were handled correctly.",
            "",
            "## Current Module Statuses",
            markdown_table(summary[["module", "integrity_status", "promotable", "module_status_label"]]),
            "",
            "## Native Guard Coverage Gaps",
            markdown_table(pd.DataFrame(gaps)),
            "",
            "## Known Limitations",
            "",
            "- Existing corporate-action guard relies on yfinance metadata/adjusted prices and does not yet cross-check direct NSE/BSE feeds.",
            "- Old Pool A has archived OOS signal evidence, but delisted/symbol-change representation is still not proven.",
            "- Pool B is current-universe-derived and vulnerable to fake split-like dips unless the guard is wired before candidate approval.",
            "- Older breakout, valuation, abnormal-volume, and pattern labs remain central-only or unguarded.",
            "",
            "## Safe Verification",
            "",
            "```powershell",
            "python -m py_compile research/data_integrity_promotion_checklist.py",
            "python research/data_integrity_promotion_checklist.py",
            "pytest test_data_integrity_promotion_checklist.py -q",
            "git diff --check",
            "```",
            "",
            "No live trading, broker calls, production JSON mutation, or `approved_universe.json` edits are permitted.",
        ]
    ) + "\n"


def write_outputs(records: list[dict[str, Any]], gaps: list[dict[str, str]], context: dict[str, Any]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    old_pool_a = old_pool_a_evidence(context)
    pool_b_row = context["pool_b_summary"].iloc[0].to_dict() if not context["pool_b_summary"].empty else None
    manual_review_row = context["pool_b_manual_review_summary"].iloc[0].to_dict() if not context["pool_b_manual_review_summary"].empty else None
    pool_b_status, pool_b_reasons, pool_b_evidence = pool_b_fake_split_like_dip_check(pool_b_row, manual_review_row)
    stress_row = context["pool_b_stress_summary"].iloc[0].to_dict() if not context["pool_b_stress_summary"].empty else None
    pool_b_stress_status, pool_b_stress_reasons, pool_b_stress_detail = pool_b_stress_evidence(stress_row, context["pool_b_stress_blocker_update"])
    pool_b_summary = {
        "status": pool_b_status,
        "reason_codes": list(dict.fromkeys(pool_b_reasons + pool_b_stress_reasons)),
        "evidence": pool_b_evidence,
        "stress_status": pool_b_stress_status,
        "stress_evidence": pool_b_stress_detail,
    }
    benchmark_meta = benchmark_policy_metadata(
        module_rows_for_csv(records),
        context.get("old_pool_a_stress_summary"),
    )

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "schema_version": "2026-06-02",
        "benchmark_governance": benchmark_meta,
        "safety": {
            "live_trading_enabled": False,
            "broker_execution_called": False,
            "production_json_mutated": False,
            "approved_universe_modified": False,
        },
        "modules": records,
        "old_pool_a_delisted_symbol_evidence": old_pool_a,
        "pool_b_corporate_action_split_safety": pool_b_summary,
        "native_guard_coverage_gaps": gaps,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    module_rows_for_csv(records).to_csv(OUT_CSV, index=False)
    OUT_MD.write_text(build_markdown_report(records, gaps, old_pool_a, pool_b_summary), encoding="utf-8")
    DOC_PATH.write_text(build_docs(records, gaps), encoding="utf-8")


def build_records(context: dict[str, Any]) -> list[dict[str, Any]]:
    return [build_module_record(module, context) for module in MODULES]


def main() -> None:
    context = build_evidence_context()
    records = build_records(context)
    gaps = native_guard_coverage_gaps()
    write_outputs(records, gaps, context)
    summary = module_rows_for_csv(records)
    print(summary[["module", "integrity_status", "promotable", "module_status_label"]].to_string(index=False))
    print(f"Wrote {OUT_JSON}")
    print(f"Wrote {OUT_CSV}")
    print(f"Wrote {OUT_MD}")


if __name__ == "__main__":
    main()
