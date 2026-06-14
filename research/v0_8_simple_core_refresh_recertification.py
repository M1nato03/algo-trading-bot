"""Research-only V0.8 Simple Core refresh recertification audit.

This script reads existing V0.8 Simple Core, Old Pool A, HMM, Defensive Sleeve,
freshness, and cost reports. It writes governance recertification reports only.
It does not enable live trading, place orders, call broker/execution modules,
mutate production JSON state, modify runtime dashboard state, or change live
Pool A/Pool B/router/scanner/executor logic.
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
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_SIMPLE_CORE_REFRESH_RECERTIFICATION.md"

INPUT_INVENTORY_OUT = OUT_DIR / "v0_8_simple_core_input_inventory.csv"
FRESHNESS_OUT = OUT_DIR / "v0_8_simple_core_freshness_audit.csv"
COMPONENT_OUT = OUT_DIR / "v0_8_simple_core_component_gate_audit.csv"
COST_OUT = OUT_DIR / "v0_8_simple_core_cost_quality_audit.csv"
SUMMARY_OUT = OUT_DIR / "v0_8_simple_core_recertification_summary.csv"
REPORT_OUT = OUT_DIR / "v0_8_simple_core_refresh_recertification_report.md"

DATA_CHAIN = REPORTS / "full_system_replay" / "full_system_v0_8_simple_core_data_chain.csv"
HARDENING = REPORTS / "full_system_replay" / "full_system_v0_8_simple_core_hardening_summary.csv"
BLOCKERS = REPORTS / "full_system_replay" / "full_system_v0_8_simple_core_blockers.csv"
COST_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_cost_adjusted_summary.csv"
COST_INTEGRITY = REPORTS / "full_system_replay" / "full_system_v0_8_cost_integrity.csv"
VERIFIED_COST_SUMMARY = OUT_DIR / "v0_8_verified_component_cost_summary.csv"
VERIFIED_COST_COMPARISON = OUT_DIR / "v0_8_cost_adjusted_performance_comparison.csv"
VERIFIED_COST_BLOCKER = OUT_DIR / "v0_8_verified_component_cost_blocker_update.csv"
POST_COST_GOVERNANCE = OUT_DIR / "v0_8_post_cost_governance_summary.csv"
POST_REFRESH_INVENTORY = OUT_DIR / "v0_8_stale_input_inventory_after.csv"
POST_REFRESH_SUMMARY = OUT_DIR / "v0_8_post_refresh_recertification_summary.csv"
SNAPSHOT_READINESS = OUT_DIR / "v0_8_research_snapshot_refresh_readiness.csv"
SNAPSHOT_SUMMARY = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_summary.csv"
SNAPSHOT_DATA_CHAIN = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_data_chain.csv"
SNAPSHOT_COST_SUMMARY = OUT_DIR / "v0_8_snapshot_verified_component_cost_summary.csv"
SNAPSHOT_COST_COMPARISON = OUT_DIR / "v0_8_snapshot_cost_adjusted_performance_comparison.csv"
SNAPSHOT_COST_BLOCKER = OUT_DIR / "v0_8_snapshot_verified_component_cost_blocker_update.csv"
FRESHNESS_GATE = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"
HMM_VALIDATION = REPORTS / "hmm" / "hmm_regime_detector_validation_report.csv"
OLD_POOL_A_CERT = REPORTS / "pit_universe" / "old_pool_a_shadow_baseline_certification_summary.csv"
GOVERNANCE_CERT = REPORTS / "governance" / "v0_8_system_shadow_readiness_summary.csv"
SHADOW_DIR = REPORTS / "v0_8_simple_core_shadow"

SIMPLE_CORE_COMPONENTS = {
    "OLD_POOL_A_REFERENCE",
    "HMM_SCALER",
    "DEFENSIVE_SLEEVE",
    "SIMPLE_CORE_COMBINER",
    "DASHBOARD_SHADOW_DISPLAY",
}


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


def resolve_path(value: Any) -> Path:
    text = str(value or "").strip()
    if not text:
        return ROOT / "__missing__"
    path = Path(text)
    if path.is_absolute():
        return path
    return ROOT / path


def parse_latest_date(path: Path, date_column: str | None = None) -> str:
    if not path.exists() or path.suffix.lower() != ".csv" or path.stat().st_size <= 2:
        return ""
    try:
        df = pd.read_csv(path)
    except Exception:
        return ""
    if df.empty:
        return ""
    candidates = []
    if date_column and date_column in df.columns:
        candidates.append(date_column)
    candidates.extend(
        col
        for col in ("date", "Date", "entry_date", "exit_date", "timestamp", "snapshot_date", "as_of_date", "max_date", "latest_data_date")
        if col in df.columns and col not in candidates
    )
    latest_values: list[pd.Timestamp] = []
    for col in candidates:
        values = pd.to_datetime(df[col], errors="coerce").dropna()
        if not values.empty:
            latest_values.append(values.max())
    if not latest_values:
        return ""
    return max(latest_values).strftime("%Y-%m-%d")


def artifact_type(path: Path) -> str:
    suffix = path.suffix.lower()
    return {
        ".csv": "csv",
        ".json": "json",
        ".md": "markdown_report",
        ".py": "script",
    }.get(suffix, suffix.lstrip(".") or "unknown")


def input_role(component: str) -> str:
    text = component.upper()
    if "OLD_POOL_A" in text:
        return "signal/equity/trade input"
    if "HMM" in text:
        return "regime/HMM input"
    if "DEFENSIVE" in text or "GOLD" in text or "BHARAT" in text:
        return "defensive sleeve input"
    if "COST" in text:
        return "cost model input"
    if "NIFTY" in text:
        return "benchmark input"
    return "simple core support input"


def simple_component(component: str, source_file: str = "") -> str:
    text = f"{component} {source_file}".upper()
    if "OLD_POOL_A" in text or "POOL_A_CHAMPION" in text:
        return "OLD_POOL_A_REFERENCE"
    if "HMM" in text:
        return "HMM_SCALER"
    if "DEFENSIVE" in text or "GOLD" in text or "BHARAT" in text:
        return "DEFENSIVE_SLEEVE"
    if "SHADOW" in text or "DASHBOARD" in text:
        return "DASHBOARD_SHADOW_DISPLAY"
    return "SIMPLE_CORE_COMBINER"


def build_input_inventory() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    data_chain = read_csv(DATA_CHAIN)
    for _, row in data_chain.iterrows():
        source_file = str(row.get("source_file", ""))
        path = resolve_path(source_file)
        rows.append(
            {
                "component": row.get("component", ""),
                "simple_core_component": simple_component(str(row.get("component", "")), source_file),
                "file_path": rel(path),
                "input_role": input_role(str(row.get("component", ""))),
                "artifact_type": artifact_type(path),
                "file_status": "FOUND" if path.exists() else "MISSING",
                "date_column": row.get("date_column", ""),
                "min_date": row.get("min_date", ""),
                "max_date": row.get("max_date", ""),
                "row_count": row.get("row_count", ""),
                "guard_status": row.get("guard_status", ""),
                "blocker_status": row.get("blocker_status", ""),
                "notes": row.get("notes", ""),
                "should_commit": "no" if "reports" in path.parts else "yes",
            }
        )

    post_refresh = read_csv(POST_REFRESH_INVENTORY)
    for _, row in post_refresh.iterrows():
        component = str(row.get("component", ""))
        if component not in {"V0_8_SIMPLE_CORE", "HMM_SCALER", "OLD_POOL_A_REFERENCE", "DEFENSIVE_SLEEVE"}:
            continue
        path = resolve_path(row.get("file_path", ""))
        simple = simple_component(component, str(row.get("file_path", "")))
        if component == "V0_8_SIMPLE_CORE":
            simple = "SIMPLE_CORE_COMBINER"
        rows.append(
            {
                "component": component,
                "simple_core_component": simple,
                "file_path": rel(path),
                "input_role": row.get("role", "post-refresh freshness evidence"),
                "artifact_type": artifact_type(path),
                "file_status": "FOUND" if path.exists() else "MISSING",
                "date_column": "",
                "min_date": "",
                "max_date": row.get("latest_data_date", ""),
                "row_count": "",
                "guard_status": row.get("post_refresh_freshness_label", row.get("current_freshness_label", "")),
                "blocker_status": "BLOCKING" if str(row.get("post_refresh_freshness_label", "")).upper() == "BLOCK_STALE" else "PARTIAL",
                "notes": f"{row.get('reason', '')} {row.get('post_refresh_note', '')}".strip(),
                "should_commit": "no",
            }
        )

    extra_paths = [
        OLD_POOL_A_CERT,
        HMM_VALIDATION,
        HARDENING,
        BLOCKERS,
        COST_SUMMARY,
        COST_INTEGRITY,
        VERIFIED_COST_SUMMARY,
        VERIFIED_COST_COMPARISON,
        VERIFIED_COST_BLOCKER,
        POST_COST_GOVERNANCE,
        POST_REFRESH_SUMMARY,
        SNAPSHOT_READINESS,
        FRESHNESS_GATE,
        GOVERNANCE_CERT,
        ROOT / "docs" / "strategy_dossiers" / "V0_8_SIMPLE_CORE_SHADOW_BASELINE.md",
        ROOT / "docs" / "strategy_dossiers" / "V0_8_SIMPLE_CORE_PROMOTION_HARDENING.md",
    ]
    if SHADOW_DIR.exists():
        extra_paths.extend(sorted(SHADOW_DIR.glob("*")))
    seen = {row["file_path"] for row in rows}
    for path in extra_paths:
        file_path = rel(path)
        if file_path in seen:
            continue
        component = "DASHBOARD_SHADOW_DISPLAY" if SHADOW_DIR in path.parents else "SIMPLE_CORE_COMBINER"
        if "hmm" in file_path.lower():
            component = "HMM_SCALER"
        elif "old_pool_a" in file_path.lower():
            component = "OLD_POOL_A_REFERENCE"
        elif "cost" in file_path.lower() or "broker_fee" in file_path.lower():
            component = "SIMPLE_CORE_COMBINER"
        rows.append(
            {
                "component": path.stem,
                "simple_core_component": component,
                "file_path": file_path,
                "input_role": "shadow baseline state/report file" if SHADOW_DIR in path.parents else "governance evidence file",
                "artifact_type": artifact_type(path),
                "file_status": "FOUND" if path.exists() else "MISSING",
                "date_column": "",
                "min_date": "",
                "max_date": parse_latest_date(path),
                "row_count": "",
                "guard_status": "",
                "blocker_status": "",
                "notes": "Additional recertification evidence.",
                "should_commit": "no" if "reports" in path.parts else "yes",
            }
        )
    return pd.DataFrame(rows)


def expected_market_date() -> str:
    post = read_csv(POST_REFRESH_INVENTORY)
    if not post.empty and "expected_latest_market_date" in post.columns:
        values = post["expected_latest_market_date"].dropna().astype(str)
        values = values[values.str.len() > 0]
        if not values.empty:
            return sorted(values.unique())[-1]
    snapshot = first_row(read_csv(SNAPSHOT_READINESS))
    if not snapshot.empty:
        value = str(snapshot.get("expected_latest_market_date", "") or "")
        if value and value.lower() != "nan":
            return value
    gate = read_csv(FRESHNESS_GATE)
    row = find_row(gate, "strategy_area", "FULL_SYSTEM_V0_8")
    if not row.empty:
        as_of = str(row.get("as_of_date", "") or "")
        if as_of:
            return as_of
    return datetime.now().strftime("%Y-%m-%d")


def status_from_guard(row: pd.Series, latest: str) -> str:
    if str(row.get("file_status", "")) == "MISSING":
        return "MISSING"
    guard = str(row.get("guard_status", "")).upper()
    blocker = str(row.get("blocker_status", "")).upper()
    if blocker == "BLOCKING" or guard == "BLOCK_STALE":
        return "BLOCK_STALE"
    if guard in {"PASS", "FRESH"}:
        return "FRESH"
    if guard in {"WARN", "WARN_STALE", "STALE"}:
        return "WARN_STALE"
    if latest:
        return "FRESHNESS_NOT_APPLICABLE"
    return "WARN_STALE"


def build_freshness_audit(inventory: pd.DataFrame) -> pd.DataFrame:
    expected = expected_market_date()
    gate = read_csv(FRESHNESS_GATE)
    full_system = find_row(gate, "strategy_area", "FULL_SYSTEM_V0_8")
    rows: list[dict[str, Any]] = []
    for _, row in inventory.iterrows():
        path = resolve_path(row.get("file_path", ""))
        latest = str(row.get("max_date", "") or "")
        if latest.lower() == "nan":
            latest = ""
        if not latest:
            latest = parse_latest_date(path, str(row.get("date_column", "") or None))
        status = status_from_guard(row, latest)
        role = str(row.get("input_role", ""))
        if not latest and ("governance evidence file" in role or "curated" in role or row.get("artifact_type") == "markdown_report"):
            status = "FRESHNESS_NOT_APPLICABLE"
        affects_shadow = status in {"WARN_STALE", "BLOCK_STALE", "MISSING"}
        blocks_recert = status in {"BLOCK_STALE", "MISSING"}
        if str(row.get("simple_core_component", "")) == "HMM_SCALER" and status == "WARN_STALE":
            # HMM is allowed only as shadow/advisor annotation, so stale posture is a warning for display.
            blocks_recert = False
        if str(row.get("input_role", "")).startswith("shadow baseline") and status == "WARN_STALE":
            blocks_recert = False
        rows.append(
            {
                "component": row.get("component", ""),
                "simple_core_component": row.get("simple_core_component", ""),
                "file_path": row.get("file_path", ""),
                "latest_data_date": latest,
                "expected_latest_market_date": expected,
                "freshness_status": status,
                "stale_affects_shadow_only_display": bool(affects_shadow),
                "stale_blocks_recertification": bool(blocks_recert),
                "source_gate": str(full_system.get("freshness_gate", "")) if not full_system.empty else "",
                "source_reason_codes": str(full_system.get("reason_codes", "")) if not full_system.empty else "",
                "notes": row.get("notes", ""),
            }
        )
    return pd.DataFrame(rows)


def build_component_gate_audit(freshness: pd.DataFrame) -> pd.DataFrame:
    blockers = read_csv(BLOCKERS)
    hmm = read_csv(HMM_VALIDATION)
    old_cert = read_csv(OLD_POOL_A_CERT)
    hardening = read_csv(HARDENING)
    hard = find_row(hardening, "variant", "V0_8_SIMPLE_CORE")

    def component_status(component: str) -> tuple[str, str]:
        comp_rows = freshness[freshness["simple_core_component"] == component]
        has_missing = (comp_rows["freshness_status"] == "MISSING").any() if not comp_rows.empty else False
        has_block = comp_rows["stale_blocks_recertification"].astype(bool).any() if not comp_rows.empty else False
        has_warn = comp_rows["freshness_status"].astype(str).str.contains("WARN|STALE", regex=True).any() if not comp_rows.empty else False
        if component == "OLD_POOL_A_REFERENCE":
            label = str(first_row(old_cert).get("final_governance_label", ""))
            return "WATCH", f"Old Pool A is certified as {label}; trusted reference only, not execution authority."
        if component == "HMM_SCALER":
            stale = not hmm.empty and (hmm["value"].astype(str).str.contains("STALE|WARN_STALE", regex=True).any())
            return "WATCH", "HMM remains SHADOW_ONLY / HARD_GATE_BLOCKED; stale/leakage warnings keep it advisory only." if stale else "HMM allowed as shadow/advisor only."
        if component == "DEFENSIVE_SLEEVE":
            if has_missing or has_block:
                return "BLOCK", "Defensive Sleeve required input is missing or blocked stale."
            return "WATCH", "Defensive Sleeve files exist, but adjusted-price/dividend handling remains a warning."
        if component == "SIMPLE_CORE_COMBINER":
            if str(hard.get("can_mutate_paper_trades", "False")) == "True":
                return "BLOCK", "Unexpected paper mutation permission found; manual review required."
            return "WATCH", "Simple Core can combine research inputs for shadow display only; costs and PIT remain restricted."
        if component == "DASHBOARD_SHADOW_DISPLAY":
            if has_missing:
                return "BLOCK", "Dashboard shadow output evidence missing."
            return "PASS" if not has_warn else "WATCH", "Dashboard shadow display evidence exists; keep warning labels visible."
        return ("BLOCK" if has_block else "WATCH", "Derived from freshness and governance evidence.")

    rows = []
    for component in ["OLD_POOL_A_REFERENCE", "HMM_SCALER", "DEFENSIVE_SLEEVE", "SIMPLE_CORE_COMBINER", "DASHBOARD_SHADOW_DISPLAY"]:
        status, reason = component_status(component)
        related = blockers[blockers.apply(lambda r: component.split("_")[0] in " ".join(map(str, r.values)).upper(), axis=1)] if not blockers.empty else pd.DataFrame()
        rows.append(
            {
                "component": component,
                "status": status,
                "reason": reason,
                "blocks_dashboard_shadow": status == "BLOCK",
                "blocks_tiny_paper": True,
                "blocks_production": True,
                "related_blocker_count": int(len(related)),
            }
        )
    return pd.DataFrame(rows)


def build_cost_quality_audit() -> pd.DataFrame:
    verified = read_csv(VERIFIED_COST_SUMMARY)
    verified_perf = read_csv(VERIFIED_COST_COMPARISON)
    blocker = read_csv(VERIFIED_COST_BLOCKER)
    verified_rows = verified[verified.get("variant_name", pd.Series(dtype=str)).astype(str) == "V0_8_SIMPLE_CORE"] if not verified.empty else pd.DataFrame()
    perf_rows = verified_perf[verified_perf.get("variant_name", pd.Series(dtype=str)).astype(str) == "V0_8_SIMPLE_CORE"] if not verified_perf.empty else pd.DataFrame()
    blocker_row = find_row(blocker, "variant_name", "V0_8_SIMPLE_CORE")
    if not verified_rows.empty:
        fee_only = find_row(verified_rows, "scenario", "VERIFIED_FEES_ONLY")
        slip = find_row(verified_rows, "scenario", "VERIFIED_FEES_PLUS_10BPS_SLIPPAGE")
        perf_fee_only = find_row(perf_rows, "scenario", "VERIFIED_FEES_ONLY")
        quality_label = str(fee_only.get("cost_quality_label", "VERIFIED_COMPONENT_LEVEL_COST_MODEL"))
        return pd.DataFrame(
            [
                {
                    "variant": "V0_8_SIMPLE_CORE",
                    "cost_quality": "VERIFIED_BROKER_FEE_MODEL",
                    "cost_quality_detail": quality_label,
                    "cost_model": "ZERODHA_VERIFIED_FEES_COMPONENT_LEVEL_ORDER_INTENT",
                    "cost_bps": fee_only.get("effective_cost_bps", ""),
                    "verified_fee_cost": fee_only.get("total_verified_fees", ""),
                    "assumption_only_slippage": slip.get("total_slippage", "") if not slip.empty else "",
                    "raw_return_pct": perf_fee_only.get("gross_return_pct", ""),
                    "cost_adjusted_return_pct": perf_fee_only.get("net_return_pct", ""),
                    "raw_max_drawdown_pct": perf_fee_only.get("gross_max_drawdown_pct", ""),
                    "cost_adjusted_max_drawdown_pct": perf_fee_only.get("net_max_drawdown_pct", ""),
                    "net_equity_method": fee_only.get("net_equity_method", ""),
                    "remaining_caveat": fee_only.get("remaining_caveat", ""),
                    "tiny_paper_blocked_by_cost_quality": True,
                    "production_blocked_by_cost_quality": True,
                    "notes": (
                        "Verified broker-fee assumptions are applied at component/order-intent level, "
                        "but child-order execution proof is still missing; this does not authorize tiny paper."
                    ),
                }
            ]
        )

    summary = read_csv(COST_SUMMARY)
    integrity = read_csv(COST_INTEGRITY)
    row = find_row(summary, "variant", "V0_8_SIMPLE_CORE")
    quality = "MISSING_COST_MODEL"
    if not row.empty:
        data_quality = str(row.get("data_quality", "")).upper()
        if "VERIFIED" in data_quality:
            quality = "VERIFIED_BROKER_FEE_MODEL"
        elif "APPROX" in data_quality or "CONSERVATIVE" in str(row.get("cost_model", "")).upper():
            quality = "APPROXIMATE_COST_MODEL"
    checks = integrity[integrity.get("variant", pd.Series(dtype=str)).astype(str) == "V0_8_SIMPLE_CORE"] if not integrity.empty else pd.DataFrame()
    return pd.DataFrame(
        [
            {
                "variant": "V0_8_SIMPLE_CORE",
                "cost_quality": quality,
                "cost_model": str(row.get("cost_model", "")) if not row.empty else "",
                "cost_bps": row.get("cost_bps", "") if not row.empty else "",
                "raw_return_pct": row.get("raw_return_pct", "") if not row.empty else "",
                "cost_adjusted_return_pct": row.get("cost_adjusted_return_pct", "") if not row.empty else "",
                "raw_max_drawdown_pct": row.get("raw_max_drawdown_pct", "") if not row.empty else "",
                "cost_adjusted_max_drawdown_pct": row.get("cost_adjusted_max_drawdown_pct", "") if not row.empty else "",
                "net_equity_method": "",
                "remaining_caveat": str(blocker_row.get("child_order_blocker", "")) if not blocker_row.empty else "",
                "integrity_check_rows": int(len(checks)),
                "tiny_paper_blocked_by_cost_quality": quality != "VERIFIED_BROKER_FEE_MODEL",
                "production_blocked_by_cost_quality": True,
                "notes": "V0.8 Simple Core cost model remains approximate; do not fabricate verified costs.",
            }
        ]
    )


def snapshot_context() -> dict[str, Any]:
    summary = read_csv(SNAPSHOT_SUMMARY)
    data_chain = read_csv(SNAPSHOT_DATA_CHAIN)
    readiness = first_row(read_csv(SNAPSHOT_READINESS))
    validated = (
        not summary.empty
        and "snapshot_validation_status" in summary.columns
        and summary["snapshot_validation_status"].astype(str).eq("SNAPSHOT_VALIDATED").any()
        and not data_chain.empty
        and "status" in data_chain.columns
        and data_chain["status"].astype(str).eq("OK").all()
    )
    source_mode = "UNKNOWN"
    caveat = True
    if not data_chain.empty and "data_source_mode" in data_chain.columns:
        modes = set(data_chain["data_source_mode"].dropna().astype(str))
        if "DEFAULT_COMPONENT_CURVES_WITH_SNAPSHOT_BENCHMARKS" in modes:
            source_mode = "DEFAULT_COMPONENT_CURVES_WITH_SNAPSHOT_BENCHMARKS"
            caveat = True
        elif "RESEARCH_SNAPSHOT" in modes:
            source_mode = "FULL_SNAPSHOT_REBUILT"
            caveat = False
    latest = ""
    if not summary.empty and "latest_data_date_used" in summary.columns:
        values = summary["latest_data_date_used"].dropna().astype(str)
        latest = max([value for value in values if value and value.lower() != "nan"], default="")
    if not latest and not readiness.empty:
        latest = str(readiness.get("latest_data_date_reached", ""))
    return {
        "snapshot_replay_validated": bool(validated),
        "snapshot_latest_data_date": latest,
        "component_curve_source_mode": source_mode,
        "component_curve_caveat": bool(caveat),
    }


def build_snapshot_cost_quality_audit() -> pd.DataFrame:
    verified = read_csv(SNAPSHOT_COST_SUMMARY)
    verified_perf = read_csv(SNAPSHOT_COST_COMPARISON)
    ctx = snapshot_context()
    verified_rows = verified[verified.get("variant_name", pd.Series(dtype=str)).astype(str) == "V0_8_SIMPLE_CORE"] if not verified.empty else pd.DataFrame()
    perf_rows = verified_perf[verified_perf.get("variant_name", pd.Series(dtype=str)).astype(str) == "V0_8_SIMPLE_CORE"] if not verified_perf.empty else pd.DataFrame()
    if verified_rows.empty:
        return build_cost_quality_audit()
    fee_only = find_row(verified_rows, "scenario", "VERIFIED_FEES_ONLY")
    slip = find_row(verified_rows, "scenario", "VERIFIED_FEES_PLUS_10BPS_SLIPPAGE")
    perf_fee_only = find_row(perf_rows, "scenario", "VERIFIED_FEES_ONLY")
    return pd.DataFrame(
        [
            {
                "variant": "V0_8_SIMPLE_CORE",
                "cost_quality": "VERIFIED_BROKER_FEE_MODEL",
                "cost_quality_detail": str(fee_only.get("cost_quality_label", "VERIFIED_COMPONENT_LEVEL_COST_MODEL")),
                "cost_model": "SNAPSHOT_ZERODHA_VERIFIED_FEES_COMPONENT_LEVEL_ORDER_INTENT",
                "cost_bps": fee_only.get("effective_cost_bps", ""),
                "verified_fee_cost": fee_only.get("total_verified_fees", ""),
                "assumption_only_slippage": slip.get("total_slippage", "") if not slip.empty else "",
                "raw_return_pct": perf_fee_only.get("gross_return_pct", ""),
                "cost_adjusted_return_pct": perf_fee_only.get("net_return_pct", ""),
                "raw_max_drawdown_pct": perf_fee_only.get("gross_max_drawdown_pct", ""),
                "cost_adjusted_max_drawdown_pct": perf_fee_only.get("net_max_drawdown_pct", ""),
                "net_equity_method": fee_only.get("net_equity_method", ""),
                "remaining_caveat": fee_only.get("remaining_caveat", "CHILD_ORDER_EXECUTION_COST_PROOF_MISSING"),
                "snapshot_replay_validated": ctx["snapshot_replay_validated"],
                "snapshot_latest_data_date": ctx["snapshot_latest_data_date"],
                "component_curve_source_mode": ctx["component_curve_source_mode"],
                "component_curve_caveat": ctx["component_curve_caveat"],
                "tiny_paper_blocked_by_cost_quality": True,
                "production_blocked_by_cost_quality": True,
                "notes": "Snapshot-aware verified costs use component-level order-intent rows; component curve caveat remains unless full component rebuild is proven.",
            }
        ]
    )


def final_label(freshness: pd.DataFrame, components: pd.DataFrame, cost: pd.DataFrame) -> str:
    cost_row = first_row(cost)
    if str(cost_row.get("cost_quality", "")) == "VERIFIED_BROKER_FEE_MODEL" and bool(cost_row.get("snapshot_replay_validated", False)):
        if bool(cost_row.get("component_curve_caveat", True)):
            return "SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_SNAPSHOT_VALIDATED_COMPONENT_CURVE_CAVEAT"
        return "SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_FRESH"
    if freshness["freshness_status"].eq("MISSING").any() or components["status"].eq("BLOCK").any():
        return "BLOCKED_BY_STALE_INPUTS"
    if freshness["freshness_status"].astype(str).str.contains("WARN_STALE|BLOCK_STALE|STALE", regex=True).any():
        return "SHADOW_ONLY_WITH_STALE_WARNING"
    if first_row(cost).get("cost_quality") == "VERIFIED_BROKER_FEE_MODEL":
        return "FRESH_SHADOW_COMPARATOR"
    return "SHADOW_ONLY_WITH_STALE_WARNING"


def build_summary(freshness: pd.DataFrame, components: pd.DataFrame, cost: pd.DataFrame) -> pd.DataFrame:
    label = final_label(freshness, components, cost)
    dashboard_shadow_allowed = label in {"FRESH_SHADOW_COMPARATOR", "SHADOW_ONLY_WITH_STALE_WARNING"}
    dashboard_shadow_allowed = dashboard_shadow_allowed or label.startswith("SHADOW_ONLY_VERIFIED_COMPONENT_COSTS")
    snapshot = first_row(read_csv(SNAPSHOT_READINESS))
    cost_row = first_row(cost)
    snapshot_can_rerun = bool(snapshot.get("v0_8_can_rerun_from_snapshot", False)) if not snapshot.empty else False
    if label == "BLOCKED_BY_STALE_INPUTS":
        next_task = "Fix missing/block-stale Simple Core inputs, then rerun this recertification."
    elif label == "SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_SNAPSHOT_VALIDATED_COMPONENT_CURVE_CAVEAT":
        next_task = "Build full component-snapshot rebuild or child-order execution ledger; keep tiny paper and production blocked."
    elif snapshot_can_rerun and freshness["freshness_status"].astype(str).str.contains("WARN_STALE|BLOCK_STALE|STALE", regex=True).any():
        next_task = "Rerun V0.8 Simple Core from the validated research snapshot, then rerun freshness/data-integrity recertification."
    elif first_row(cost).get("remaining_caveat"):
        next_task = "Build child-order execution proof for the verified component-level cost model before any tiny-paper discussion."
    else:
        next_task = "Keep V0.8 Simple Core as dashboard shadow comparator and continue production-readiness gates."
    return pd.DataFrame(
        [
            {
                "scope": "V0.8 Simple Core only; Pool B, Low-Vol, full-system aggregate, live router, and tiny paper excluded.",
                "final_label": label,
                "dashboard_shadow_allowed": bool(dashboard_shadow_allowed),
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "freshness_result": (
                    "SNAPSHOT_VALIDATED_WITH_COMPONENT_CAVEAT"
                    if label == "SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_SNAPSHOT_VALIDATED_COMPONENT_CURVE_CAVEAT"
                    else ("FRESH" if label == "SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_FRESH" else ("WARN_STALE" if label == "SHADOW_ONLY_WITH_STALE_WARNING" else ("BLOCK_STALE" if label == "BLOCKED_BY_STALE_INPUTS" else "FRESH")))
                ),
                "freshness_warning_count": int(freshness["freshness_status"].astype(str).str.contains("WARN_STALE|BLOCK_STALE|STALE", regex=True).sum()),
                "freshness_block_count": int(freshness["stale_blocks_recertification"].astype(bool).sum()),
                "component_pass_count": int((components["status"] == "PASS").sum()),
                "component_watch_count": int((components["status"] == "WATCH").sum()),
                "component_block_count": int((components["status"] == "BLOCK").sum()),
                "cost_quality": first_row(cost).get("cost_quality", "MISSING_COST_MODEL"),
                "cost_quality_detail": first_row(cost).get("cost_quality_detail", ""),
                "remaining_cost_caveat": first_row(cost).get("remaining_caveat", ""),
                "snapshot_replay_validated": bool(cost_row.get("snapshot_replay_validated", False)),
                "snapshot_can_rerun": snapshot_can_rerun,
                "snapshot_latest_data_date": cost_row.get("snapshot_latest_data_date", snapshot.get("latest_data_date_reached", "") if not snapshot.empty else ""),
                "component_curve_source_mode": cost_row.get("component_curve_source_mode", ""),
                "component_curve_caveat": bool(cost_row.get("component_curve_caveat", False)),
                "exact_next_task": next_task,
                "hard_warning": "This does not authorize live trading, broker execution, tiny paper, or production routing.",
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )


def markdown_table(df: pd.DataFrame, max_rows: int = 80) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("")
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        values = [str(row[col]).replace("|", "/") for col in view.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(summary: pd.DataFrame, freshness: pd.DataFrame, components: pd.DataFrame, cost: pd.DataFrame, inventory: pd.DataFrame) -> str:
    row = first_row(summary)
    return f"""# V0.8 Simple Core Refresh Recertification

Research-only freshness/data-integrity recertification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, runtime dashboard state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final label: `{row.get('final_label', '')}`
- Dashboard shadow allowed: `{row.get('dashboard_shadow_allowed', False)}`
- Tiny paper allowed: `{row.get('tiny_paper_allowed', False)}`
- Production allowed: `{row.get('production_allowed', False)}`
- Live router allowed: `{row.get('live_router_allowed', False)}`
- Snapshot replay validated: `{row.get('snapshot_replay_validated', False)}`
- Snapshot latest data date: `{row.get('snapshot_latest_data_date', '')}`
- Component curve source mode: `{row.get('component_curve_source_mode', '')}`
- Component curve caveat: `{row.get('component_curve_caveat', False)}`
- Hard warning: `{row.get('hard_warning', '')}`

## What Changed Since V0.8 Governance Certification
This recertification narrows the scope to V0.8 Simple Core only. Pool B, Low-Vol, full-system aggregate promotion effects, live router, executor, and tiny paper are explicitly excluded. The prior governance label is refined to a Simple Core shadow-display decision based on the latest local evidence. Verified broker-fee assumptions now exist at component/order-intent level, but child-order execution proof and stale replay inputs still block tiny paper or promotion.

## Freshness Status
- Result: `{row.get('freshness_result', '')}`
- Warning rows: `{row.get('freshness_warning_count', 0)}`
- Blocking rows: `{row.get('freshness_block_count', 0)}`

{markdown_table(freshness)}

## Component Gate Status
{markdown_table(components)}

## Cost Quality
{markdown_table(cost)}

## Input Inventory
{markdown_table(inventory)}

## What Is Allowed Now
- V0.8 Simple Core may remain a dashboard shadow comparator if all warning labels are shown.
- Old Pool A may be used as a certified historical shadow/reference baseline.
- HMM may be used only as shadow/advisor context, not as a hard gate.

## What Remains Blocked
- Tiny paper remains blocked.
- Production remains blocked.
- Live router and broker/execution use remain blocked.
- Pool B and Low-Vol promotion effects remain excluded from this recertification.
- Child-order execution proof remains missing even though component-level broker-fee costs are now verified.
- Stale Simple Core/HMM/defensive inputs must be rerun from the validated research snapshot before any fresh-shadow label.

## Exact Next Task
{row.get('exact_next_task', '')}

Generated: {datetime.now().isoformat(timespec='seconds')}
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Recertify V0.8 Simple Core shadow status.")
    parser.add_argument("--use-snapshot", action="store_true", help="Prefer snapshot replay/cost outputs when available.")
    args = parser.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    inventory = build_input_inventory()
    freshness = build_freshness_audit(inventory)
    components = build_component_gate_audit(freshness)
    cost = build_snapshot_cost_quality_audit() if args.use_snapshot else build_cost_quality_audit()
    summary = build_summary(freshness, components, cost)
    report = write_report(summary, freshness, components, cost, inventory)

    inventory.to_csv(INPUT_INVENTORY_OUT, index=False)
    freshness.to_csv(FRESHNESS_OUT, index=False)
    components.to_csv(COMPONENT_OUT, index=False)
    cost.to_csv(COST_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    print(f"Wrote input inventory to {rel(INPUT_INVENTORY_OUT)}")
    print(f"Wrote freshness audit to {rel(FRESHNESS_OUT)}")
    print(f"Wrote component gate audit to {rel(COMPONENT_OUT)}")
    print(f"Wrote cost quality audit to {rel(COST_OUT)}")
    print(f"Wrote recertification summary to {rel(SUMMARY_OUT)}")
    print(f"Wrote report to {rel(REPORT_OUT)}")
    print(f"Wrote dossier to {rel(DOC_PATH)}")


if __name__ == "__main__":
    main()
