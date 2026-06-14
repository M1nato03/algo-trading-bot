"""Research-only HMM/V0.8 freshness and cost recertification audit.

This script reads existing freshness, HMM, V0.8, full-system, and cost reports.
It writes governance audit outputs only. It does not enable live trading, place
orders, call broker/execution modules, mutate production JSON state, modify
runtime dashboard state, or change live Pool A/Pool B/router/scanner/executor
logic.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "governance"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "HMM_V0_8_FRESHNESS_COST_RECERTIFICATION.md"

INVENTORY_OUT = OUT_DIR / "hmm_v0_8_freshness_input_inventory.csv"
FRESHNESS_OUT = OUT_DIR / "hmm_v0_8_freshness_gate_audit.csv"
COST_OUT = OUT_DIR / "hmm_v0_8_verified_cost_application_audit.csv"
BLOCKERS_OUT = OUT_DIR / "hmm_v0_8_recertification_blocker_ledger.csv"
SUMMARY_OUT = OUT_DIR / "hmm_v0_8_freshness_cost_recertification_summary.csv"
REPORT_OUT = OUT_DIR / "hmm_v0_8_freshness_cost_recertification_report.md"

SIMPLE_RECERT_SUMMARY = OUT_DIR / "v0_8_simple_core_recertification_summary.csv"
SIMPLE_RECERT_FRESHNESS = OUT_DIR / "v0_8_simple_core_freshness_audit.csv"
SIMPLE_RECERT_COST = OUT_DIR / "v0_8_simple_core_cost_quality_audit.csv"
SYSTEM_GOVERNANCE_REPORT = OUT_DIR / "v0_8_system_governance_certification_report.md"
FRESHNESS_GATE = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"
HMM_VALIDATION = REPORTS / "hmm" / "hmm_regime_detector_validation_report.csv"
HMM_DAILY_POSTURE = REPORTS / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv"
HMM_CURRENT_POSTURE = REPORTS / "hmm_regime" / "hmm_current_posture.csv"
V08_DATA_CHAIN = REPORTS / "full_system_replay" / "full_system_v0_8_simple_core_data_chain.csv"
V08_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_summary.csv"
V08_COST_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_cost_adjusted_summary.csv"
V08_COST_INTEGRITY = REPORTS / "full_system_replay" / "full_system_v0_8_cost_integrity.csv"
SNAPSHOT_COST_COMPARISON = OUT_DIR / "v0_8_snapshot_cost_adjusted_performance_comparison.csv"
SNAPSHOT_COST_SUMMARY = OUT_DIR / "v0_8_snapshot_verified_component_cost_summary.csv"
SNAPSHOT_REPLAY_METRICS = OUT_DIR / "v0_8_snapshot_replay_order_intent_metrics.csv"
SNAPSHOT_READINESS = OUT_DIR / "v0_8_research_snapshot_refresh_readiness.csv"
ENGINE_COST_SUMMARY = REPORTS / "turnover_cost" / "consolidated_execution_cost_engine_summary.csv"
ORDER_INTENT_COST = REPORTS / "turnover_cost" / "order_intent_cost_estimate.csv"
FEE_ASSUMPTIONS = REPORTS / "turnover_cost" / "broker_fee_config_assumptions.csv"
FEE_VALIDATION = REPORTS / "turnover_cost" / "broker_fee_config_validation.csv"
OLD_POOL_A_CERT = REPORTS / "pit_universe" / "old_pool_a_shadow_baseline_certification_summary.csv"
POOL_B_FEE = REPORTS / "pool_b_certification" / "pool_b_fee_adjusted_canonical_summary.csv"
LOW_VOL_PIT = REPORTS / "sector_rotation_certification" / "low_vol_pit_sector_summary.csv"


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def first_row(df: pd.DataFrame) -> pd.Series:
    return df.iloc[0] if not df.empty else pd.Series(dtype=object)


def find_row(df: pd.DataFrame, column: str, value: str) -> pd.Series:
    if df.empty or column not in df.columns:
        return pd.Series(dtype=object)
    rows = df[df[column].astype(str) == value]
    return first_row(rows)


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def as_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "yes", "1"}


def file_modified(path: Path) -> str:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")
    except OSError:
        return ""


def latest_date_from_csv(path: Path) -> str:
    if not path.exists() or path.suffix.lower() != ".csv" or path.stat().st_size <= 2:
        return ""
    try:
        df = pd.read_csv(path)
    except Exception:
        return ""
    if df.empty:
        return ""
    candidates = [c for c in ("date", "Date", "latest_data_date", "max_date", "entry_date", "exit_date", "snapshot_date", "as_of_date") if c in df.columns]
    dates: list[pd.Timestamp] = []
    for col in candidates:
        parsed = pd.to_datetime(df[col], errors="coerce").dropna()
        if not parsed.empty:
            dates.append(parsed.max())
    return max(dates).strftime("%Y-%m-%d") if dates else ""


def expected_date() -> str:
    gate = read_csv(FRESHNESS_GATE)
    row = find_row(gate, "strategy_area", "FULL_SYSTEM_V0_8")
    return str(row.get("as_of_date", "")) if not row.empty else datetime.now().strftime("%Y-%m-%d")


def freshness_for_area(area: str) -> pd.Series:
    gate = read_csv(FRESHNESS_GATE)
    return find_row(gate, "strategy_area", area)


def build_inventory() -> pd.DataFrame:
    expected = expected_date()
    rows: list[dict[str, Any]] = []

    def add(path: Path, component: str, source_area: str, role: str, status_override: str = "") -> None:
        gate = freshness_for_area(source_area)
        status = status_override or str(gate.get("freshness_gate", gate.get("freshness_status", "UNKNOWN")) or "UNKNOWN")
        if not path.exists():
            status = "MISSING"
        latest = str(gate.get("latest_data_date", "")) if not gate.empty else latest_date_from_csv(path)
        if not latest or latest.lower() == "nan":
            latest = latest_date_from_csv(path)
        rows.append(
            {
                "file_path": rel(path),
                "component": component,
                "role": role,
                "latest_data_date": latest,
                "file_modified_date": file_modified(path),
                "expected_latest_market_date": expected,
                "freshness_status": status if status in {"FRESH", "PASS", "WARN_STALE", "BLOCK_STALE", "MISSING", "UNKNOWN", "STALE"} else status,
                "affects_shadow_only_display": status in {"WARN_STALE", "STALE", "BLOCK_STALE", "MISSING"},
                "blocks_tiny_paper": status != "PASS" and status != "FRESH",
                "source_area": source_area,
                "reason_codes": str(gate.get("reason_codes", "")) if not gate.empty else "",
            }
        )

    add(HMM_DAILY_POSTURE, "HMM_SCALER", "HMM_REGIME_DETECTOR", "Persisted HMM train-expanding posture.")
    add(HMM_CURRENT_POSTURE, "HMM_SCALER", "HMM_REGIME_DETECTOR", "Current HMM posture report.")
    add(HMM_VALIDATION, "HMM_SCALER", "HMM_REGIME_DETECTOR", "HMM validation report.")
    add(V08_DATA_CHAIN, "V0_8_SIMPLE_CORE", "FULL_SYSTEM_V0_8", "V0.8 Simple Core input chain.")
    add(V08_SUMMARY, "V0_8_SIMPLE_CORE", "FULL_SYSTEM_V0_8", "V0.8 research summary.")
    add(V08_COST_SUMMARY, "V0_8_SIMPLE_CORE", "TURNOVER_COST_REPORT", "V0.8 approximate cost summary.")
    add(SIMPLE_RECERT_SUMMARY, "V0_8_SIMPLE_CORE", "FULL_SYSTEM_V0_8", "Simple Core recertification summary.")
    add(SIMPLE_RECERT_FRESHNESS, "V0_8_SIMPLE_CORE", "FULL_SYSTEM_V0_8", "Simple Core recertification freshness detail.")
    add(REPORTS / "full_system_replay" / "full_system_v0_8_equity_curve.csv", "FULL_SYSTEM", "FULL_SYSTEM_V0_8", "Full-system V0.8 equity curve.")
    add(REPORTS / "full_system_replay" / "full_system_v0_8_drawdown.csv", "FULL_SYSTEM", "FULL_SYSTEM_V0_8", "Full-system V0.8 drawdown curve.")
    add(OLD_POOL_A_CERT, "OLD_POOL_A_REFERENCE", "OLD_POOL_A_CHAMPION", "Certified Old Pool A shadow baseline.")
    add(REPORTS / "full_system_replay" / "gold_benchmark_cache.csv", "DEFENSIVE_SLEEVE", "FULL_SYSTEM_V0_8", "Defensive sleeve gold cache.")
    add(REPORTS / "full_system_replay" / "bharat_bond_benchmark_cache.csv", "DEFENSIVE_SLEEVE", "FULL_SYSTEM_V0_8", "Defensive sleeve Bharat Bond cache.")
    add(REPORTS / "v0_8_simple_core_shadow" / "v0_8_simple_core_shadow_daily_mtm.csv", "DASHBOARD_SHADOW_DISPLAY", "FULL_SYSTEM_V0_8", "V0.8 shadow display MTM report.")
    return pd.DataFrame(rows)


def normalize_gate_status(area_row: pd.Series, component: str) -> tuple[str, str]:
    if area_row.empty:
        return "BLOCK", "Freshness gate row missing."
    gate = str(area_row.get("freshness_gate", area_row.get("freshness_status", "")))
    promo = as_bool(area_row.get("promotable", False))
    reason = str(area_row.get("reason_codes", ""))
    if gate == "PASS" and promo:
        return "PASS", f"Freshness gate PASS; {reason}"
    if gate in {"WARN_STALE", "STALE"}:
        return "WATCH", f"Freshness gate {gate}; {reason}"
    return "BLOCK", f"Freshness gate {gate}; {reason}"


def build_freshness_gate_audit() -> pd.DataFrame:
    mapping = [
        ("HMM_SCALER", "HMM_REGIME_DETECTOR"),
        ("V0_8_SIMPLE_CORE", "FULL_SYSTEM_V0_8"),
        ("FULL_SYSTEM", "FULL_SYSTEM_V0_8"),
        ("OLD_POOL_A_REFERENCE", "OLD_POOL_A_CHAMPION"),
        ("DEFENSIVE_SLEEVE", "FULL_SYSTEM_V0_8"),
        ("DASHBOARD_SHADOW_DISPLAY", "FULL_SYSTEM_V0_8"),
    ]
    rows = []
    for component, area in mapping:
        status, reason = normalize_gate_status(freshness_for_area(area), component)
        if component == "HMM_SCALER":
            reason += " HMM remains shadow/advisor only and cannot become a hard gate."
        if component == "OLD_POOL_A_REFERENCE":
            reason += " Old Pool A is reference-only despite exact archive replay."
        shadow_allowed = status in {"PASS", "WATCH"}
        rows.append(
            {
                "component": component,
                "gate_status": status,
                "reason": reason,
                "shadow_allowed": bool(shadow_allowed),
                "tiny_paper_allowed": False,
                "production_allowed": False,
            }
        )
    return pd.DataFrame(rows)


def engine_summary_row(engine: str) -> pd.Series:
    return find_row(read_csv(ENGINE_COST_SUMMARY), "engine", engine)


def available_verified_fee_model() -> bool:
    validation = read_csv(FEE_VALIDATION)
    assumptions = read_csv(FEE_ASSUMPTIONS)
    return (
        not validation.empty
        and not assumptions.empty
        and validation["status"].astype(str).str.contains("PASS").any()
        and assumptions["source_status"].astype(str).str.contains("VERIFIED_OFFICIAL_SOURCE").any()
    )


def build_cost_application_audit(use_snapshot: bool = False) -> pd.DataFrame:
    verified_available = available_verified_fee_model()
    order_intent = first_row(read_csv(ORDER_INTENT_COST))
    snapshot_cost = read_csv(SNAPSHOT_COST_SUMMARY) if use_snapshot else pd.DataFrame()
    snapshot_perf = read_csv(SNAPSHOT_COST_COMPARISON) if use_snapshot else pd.DataFrame()
    rows: list[dict[str, Any]] = []
    targets = [
        ("V0.8 Simple Core", "V0_8_SIMPLE_CORE", "reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_ledger.csv", "V0_8_SIMPLE_CORE"),
        ("Current Full-System Baseline", "V0_8_CORE_PLUS_LOWVOL_5", "reports/full_system_replay/full_system_v0_8_cost_adjusted_summary.csv", "V0_8_CORE_PLUS_LOWVOL_5"),
        ("Old Pool A Reference", "OLD_POOL_A_FREE_RUN", "reports/pool_a_champion_adapter/old_pool_a_champion_replay_trades.csv", "OLD_POOL_A_CHAMPION"),
        ("Pool B Canonical", "B_RECOVERY_TREND", "reports/pool_b_certification/pool_b_fee_adjusted_canonical_summary.csv", "POOL_B_RECOVERY"),
        ("Low-Vol Diagnostic", "LOW_VOL_SECTOR_ROTATION", "reports/sector_rotation_rebalance/low_vol_rebalance_turnover.csv", "LOW_VOL_SECTOR_ROTATION"),
    ]
    cost_summary = read_csv(V08_COST_SUMMARY)
    pool_b_fee = read_csv(POOL_B_FEE)
    for name, variant, ledger, engine in targets:
        engine_row = engine_summary_row(engine)
        current_quality = "MISSING"
        can_apply = False
        missing_fields = ""
        expected_output = "COST_VERIFICATION_BLOCKED_MISSING_FIELDS"
        if use_snapshot and variant in set(snapshot_cost.get("variant_name", pd.Series(dtype=str)).astype(str)):
            current_quality = "VERIFIED_COMPONENT_LEVEL_COST_MODEL"
            can_apply = True
            expected_output = "SNAPSHOT_VERIFIED_COMPONENT_COST_APPLIED_WITH_COMPONENT_CURVE_CAVEAT"
        elif name == "Pool B Canonical" and not pool_b_fee.empty:
            current_quality = "VERIFIED"
            can_apply = True
            expected_output = "ALREADY_APPLIED_IN_POOL_B_FEE_ADJUSTED_CANONICAL"
        elif not engine_row.empty and as_bool(engine_row.get("trade_level_data_exists", False)) and str(engine_row.get("cost_confidence", "")).upper() == "HIGH":
            current_quality = "VERIFIED_MODEL_AVAILABLE_NOT_REAPPLIED_HERE"
            can_apply = True
            expected_output = "CAN_APPLY_VERIFIED_FEES_WITH_ASSUMPTION_ONLY_SLIPPAGE"
        elif variant in set(cost_summary.get("variant", pd.Series(dtype=str)).astype(str)):
            current_quality = "APPROXIMATE"
            missing_fields = "trade-level date/symbol/side/quantity/price order-intent ledger"
        elif not engine_row.empty:
            current_quality = "APPROXIMATE" if str(engine_row.get("cost_confidence", "")).upper() in {"LOW", "MEDIUM"} else "MISSING"
            missing_fields = "verified trade-level order-intent fields" if not as_bool(engine_row.get("trade_level_data_exists", False)) else ""
        rows.append(
            {
                "target": name,
                "variant_or_engine": variant,
                "current_cost_quality": current_quality,
                "verified_cost_model_available": bool(verified_available),
                "can_apply_without_mutation": bool(can_apply and verified_available),
                "required_input_ledger": ledger,
                "missing_fields": missing_fields,
                "expected_output_if_applied": expected_output,
                "order_intent_reference_label": str(order_intent.get("final_label", "")),
                "verified_fee_cost_reference": order_intent.get("total_verified_fee_cost", ""),
                "assumption_only_slippage_reference": order_intent.get("total_assumption_cost", ""),
            }
        )
    return pd.DataFrame(rows)


def build_blocker_ledger(freshness: pd.DataFrame, costs: pd.DataFrame) -> pd.DataFrame:
    rows = [
        ("WARN_STALE_FRESHNESS", "HMM;V0_8_SIMPLE_CORE;FULL_SYSTEM", "BLOCKING_FOR_TINY_PAPER", "HMM and FULL_SYSTEM_V0_8 remain WARN_STALE.", "Refresh stale inputs and rerun freshness guard."),
        ("APPROXIMATE_V0_8_COSTS", "V0_8_SIMPLE_CORE;FULL_SYSTEM", "BLOCKING_FOR_TINY_PAPER", "V0.8 costs are approximate allocation/shadow-state costs.", "Build verified trade-level order-intent ledger for V0.8 variants."),
        ("HMM_HARD_GATE_BLOCKED", "HMM", "BLOCKING", "HMM validation keeps HMM shadow/advisor only.", "Do not hard-gate until freshness/leakage/stability are cleared."),
        ("POOL_B_SURVIVORSHIP_WARNING", "POOL_B", "WATCH", "Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS.", "Resolve PIT/current-universe/default-variant blockers."),
        ("LOW_VOL_PIT_SECTOR_BLOCKER", "LOW_VOL", "BLOCKING", "Low-Vol PIT sector blocker remains.", "Build PIT sector membership evidence."),
        ("OLD_POOL_A_REFERENCE_ONLY", "OLD_POOL_A", "BLOCKING_FOR_PROMOTION", "Old Pool A is ACCEPT_AS_SHADOW_BASELINE_ONLY.", "Use as reference only unless PIT/data-integrity blockers clear."),
        ("LIVE_BROKER_ROUTING_BLOCKED", "FULL_SYSTEM", "BLOCKING", "Research-only audit; no live authorization.", "Separate explicit approval and safety design required."),
    ]
    if (costs["expected_output_if_applied"] == "COST_VERIFICATION_BLOCKED_MISSING_FIELDS").any():
        rows.append(
            (
                "MISSING_ORDER_INTENT_FIELDS",
                "V0_8_SIMPLE_CORE;FULL_SYSTEM;LOW_VOL",
                "BLOCKING_FOR_TINY_PAPER",
                "At least one target lacks trade-level order-intent fields.",
                "Create date/symbol/side/quantity/price/notional order-intent ledger.",
            )
        )
    return pd.DataFrame(
        [
            {
                "blocker_id": blocker_id,
                "affected_component": component,
                "severity": severity,
                "current_evidence": evidence,
                "required_resolution": fix,
                "shadow_allowed": True,
                "tiny_paper_allowed": False,
                "production_allowed": False,
            }
            for blocker_id, component, severity, evidence, fix in rows
        ]
    )


def build_summary(gates: pd.DataFrame, costs: pd.DataFrame, blockers: pd.DataFrame, use_snapshot: bool = False) -> pd.DataFrame:
    has_stale = gates["gate_status"].eq("WATCH").any()
    v08_cost = find_row(costs, "target", "V0.8 Simple Core")
    full_cost = find_row(costs, "target", "Current Full-System Baseline")
    cost_gap = not as_bool(v08_cost.get("can_apply_without_mutation", False)) or not as_bool(full_cost.get("can_apply_without_mutation", False))
    if use_snapshot and not cost_gap:
        label = "SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_SNAPSHOT_VALIDATED_COMPONENT_CURVE_CAVEAT"
    elif cost_gap and has_stale:
        label = "SHADOW_ONLY_STALE_AND_APPROX_COST_WARNINGS"
    elif cost_gap:
        label = "BLOCKED_BY_COST_VERIFICATION_GAP"
    elif has_stale:
        label = "BLOCKED_BY_STALE_INPUTS"
    else:
        label = "FRESH_COST_VERIFIED_SHADOW_ONLY"
    return pd.DataFrame(
        [
            {
                "final_label": label,
                "freshness_status": "SNAPSHOT_VALIDATED_WITH_COMPONENT_CAVEAT" if use_snapshot and not cost_gap else ("WARN_STALE" if has_stale else "FRESH"),
                "verified_cost_status": "SNAPSHOT_VERIFIED_COMPONENT_COST_MODEL_APPLICABLE" if use_snapshot and not cost_gap else ("COST_VERIFICATION_GAP" if cost_gap else "VERIFIED_COST_MODEL_APPLICABLE"),
                "snapshot_replay_validated": bool(use_snapshot and not cost_gap),
                "component_curve_source_mode": "DEFAULT_COMPONENT_CURVES_WITH_SNAPSHOT_BENCHMARKS" if use_snapshot else "DEFAULT",
                "component_curve_caveat": bool(use_snapshot),
                "hmm_shadow_allowed": True,
                "hmm_hard_gate_allowed": False,
                "v0_8_dashboard_shadow_allowed": label in {"SHADOW_ONLY_STALE_AND_APPROX_COST_WARNINGS", "FRESH_COST_VERIFIED_SHADOW_ONLY"},
                "v0_8_tiny_paper_allowed": False,
                "full_system_tiny_paper_allowed": False,
                "production_allowed": False,
                "blocking_or_tiny_paper_blocker_count": int(blockers["severity"].astype(str).str.contains("BLOCKING").sum()),
                "watch_blocker_count": int((blockers["severity"] == "WATCH").sum()),
                "exact_next_task": "Build full component-snapshot rebuild or child-order execution ledger; keep HMM shadow-only and rerun recertification.",
                "hard_warning": "This does not authorize live trading, broker execution, tiny paper, or production routing.",
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )


def markdown_table(df: pd.DataFrame, max_rows: int = 80) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("")
    lines = ["| " + " | ".join(map(str, view.columns)) + " |", "| " + " | ".join(["---"] * len(view.columns)) + " |"]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[col]).replace("|", "/") for col in view.columns) + " |")
    return "\n".join(lines)


def write_report(summary: pd.DataFrame, inventory: pd.DataFrame, gates: pd.DataFrame, costs: pd.DataFrame, blockers: pd.DataFrame) -> str:
    s = first_row(summary)
    return f"""# HMM / V0.8 Freshness And Verified-Cost Recertification

Research-only freshness and cost-quality audit. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, runtime dashboard state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final label: `{s.get('final_label', '')}`
- Freshness status: `{s.get('freshness_status', '')}`
- Verified cost status: `{s.get('verified_cost_status', '')}`
- Snapshot replay validated: `{s.get('snapshot_replay_validated', False)}`
- Component curve source mode: `{s.get('component_curve_source_mode', '')}`
- Component curve caveat: `{s.get('component_curve_caveat', False)}`
- HMM shadow allowed: `{s.get('hmm_shadow_allowed', False)}`
- HMM hard gate allowed: `{s.get('hmm_hard_gate_allowed', False)}`
- V0.8 dashboard shadow allowed: `{s.get('v0_8_dashboard_shadow_allowed', False)}`
- V0.8 tiny paper allowed: `{s.get('v0_8_tiny_paper_allowed', False)}`
- Full-system tiny paper allowed: `{s.get('full_system_tiny_paper_allowed', False)}`
- Production allowed: `{s.get('production_allowed', False)}`
- Hard warning: `{s.get('hard_warning', '')}`

## Freshness Results
{markdown_table(gates)}

## Cost Verification Status
{markdown_table(costs)}

## Blocker Ledger
{markdown_table(blockers)}

## Input Inventory
{markdown_table(inventory)}

## What Moved
- Verified Zerodha/Kite equity-delivery fee config exists and is source-labeled.
- Pool B canonical already has a verified-fee adjusted replay.
- Old Pool A has enough trade-level cost inputs to apply verified fees in research.

## What Remains Blocked
- HMM/full-system freshness remains `WARN_STALE`.
- V0.8 Simple Core and current full-system costs remain approximate because verified trade-level order-intent ledgers are missing or not separable.
- HMM remains shadow/advisor only and cannot become a hard gate.
- Tiny paper, production, live router, and broker execution remain blocked.

## Exact Next Task
{s.get('exact_next_task', '')}

Generated: {datetime.now().isoformat(timespec='seconds')}
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Recertify HMM/V0.8 freshness and cost status.")
    parser.add_argument("--use-snapshot", action="store_true", help="Use snapshot verified-cost outputs when available.")
    args = parser.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    inventory = build_inventory()
    gates = build_freshness_gate_audit()
    costs = build_cost_application_audit(use_snapshot=args.use_snapshot)
    blockers = build_blocker_ledger(gates, costs)
    summary = build_summary(gates, costs, blockers, use_snapshot=args.use_snapshot)
    report = write_report(summary, inventory, gates, costs, blockers)

    inventory.to_csv(INVENTORY_OUT, index=False)
    gates.to_csv(FRESHNESS_OUT, index=False)
    costs.to_csv(COST_OUT, index=False)
    blockers.to_csv(BLOCKERS_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    print(f"Wrote input inventory to {rel(INVENTORY_OUT)}")
    print(f"Wrote freshness gate audit to {rel(FRESHNESS_OUT)}")
    print(f"Wrote cost application audit to {rel(COST_OUT)}")
    print(f"Wrote blocker ledger to {rel(BLOCKERS_OUT)}")
    print(f"Wrote summary to {rel(SUMMARY_OUT)}")
    print(f"Wrote report to {rel(REPORT_OUT)}")
    print(f"Wrote dossier to {rel(DOC_PATH)}")


if __name__ == "__main__":
    main()
