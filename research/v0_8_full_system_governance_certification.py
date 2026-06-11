"""Research-only V0.8/full-system governance certification.

This script reads existing reports and docs, compares current V0.8/full-system
evidence against the certified Old Pool A shadow baseline, and writes governance
audit outputs. It does not enable live trading, place orders, call
broker/execution modules, mutate production JSON state, modify runtime dashboard
state, or change live strategy logic.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "governance"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_FULL_SYSTEM_GOVERNANCE_CERTIFICATION.md"

ARTIFACT_OUT = OUT_DIR / "v0_8_system_artifact_inventory.csv"
PERFORMANCE_OUT = OUT_DIR / "v0_8_system_performance_comparison.csv"
BLOCKERS_OUT = OUT_DIR / "v0_8_system_blocker_ledger.csv"
SUMMARY_OUT = OUT_DIR / "v0_8_system_shadow_readiness_summary.csv"
REPORT_OUT = OUT_DIR / "v0_8_system_governance_certification_report.md"

OLD_POOL_A_CERT = REPORTS / "pit_universe" / "old_pool_a_shadow_baseline_certification_summary.csv"
OLD_POOL_A_FULL_SPAN = REPORTS / "pit_universe" / "old_pool_a_pit_clean_full_span_metrics.csv"
V08_PROMOTION = REPORTS / "full_system_replay" / "full_system_v0_8_promotion_path_summary.csv"
V08_HARDENING = REPORTS / "full_system_replay" / "full_system_v0_8_simple_core_hardening_summary.csv"
V08_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_summary.csv"
LAST_6M_SUMMARY = REPORTS / "full_system_last_6m" / "full_system_last_6m_summary.csv"
POOL_B_FEE = REPORTS / "pool_b_certification" / "pool_b_fee_adjusted_canonical_summary.csv"
POOL_B_CERT = REPORTS / "pool_b_certification" / "pool_b_certification_summary.csv"
LOW_VOL_CERT = REPORTS / "sector_rotation_certification" / "low_vol_sector_certification_summary.csv"
LOW_VOL_PIT = REPORTS / "sector_rotation_certification" / "low_vol_pit_sector_summary.csv"
INTEGRITY_CHECKLIST = REPORTS / "data_integrity" / "data_integrity_promotion_checklist.csv"
STRATEGY_HEALTH = REPORTS / "strategy_health" / "strategy_health_snapshot.csv"

ARTIFACT_PATTERNS = (
    "v0_8",
    "full_system",
    "simple_core",
    "shadow_baseline",
    "pool_b",
    "low_vol",
    "strategy_health",
    "certification",
    "dashboard",
)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def as_float(value: Any, default: Any = "METRIC_NOT_FOUND") -> Any:
    try:
        if pd.isna(value):
            return default
        return round(float(value), 4)
    except (TypeError, ValueError):
        return default


def as_int(value: Any, default: Any = "METRIC_NOT_FOUND") -> Any:
    try:
        if pd.isna(value):
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def first_row(df: pd.DataFrame) -> pd.Series:
    return df.iloc[0] if not df.empty else pd.Series(dtype=object)


def find_row(df: pd.DataFrame, column: str, value: str) -> pd.Series:
    if df.empty or column not in df.columns:
        return pd.Series(dtype=object)
    rows = df[df[column].astype(str) == value]
    return first_row(rows)


def path_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".py":
        return "script"
    if suffix == ".md":
        return "doc" if "docs" in path.parts else "report"
    if suffix == ".csv":
        return "csv"
    if suffix == ".json":
        return "json"
    if suffix in {".png", ".jpg", ".jpeg", ".svg"}:
        return "image"
    if suffix in {".html"}:
        return "report"
    return suffix.lstrip(".") or "unknown"


def component_for(path: Path) -> str:
    text = str(path).lower()
    if "old_pool_a" in text or "pool_a" in text:
        return "OLD_POOL_A"
    if "v0_8" in text or "simple_core" in text:
        return "V0_8_SIMPLE_CORE"
    if "full_system" in text:
        return "FULL_SYSTEM"
    if "pool_b" in text:
        return "POOL_B"
    if "low_vol" in text or "sector_rotation" in text:
        return "LOW_VOL"
    if "defensive" in text or "gold" in text:
        return "DEFENSIVE_SLEEVE"
    if "hmm" in text:
        return "HMM"
    if "dashboard" in text:
        return "DASHBOARD"
    if "strategy_health" in text:
        return "STRATEGY_HEALTH"
    return "FULL_SYSTEM"


def storage_class(path: Path) -> str:
    if "reports" in path.parts:
        return "report"
    if "docs" in path.parts:
        return "source_doc"
    if path.suffix.lower() == ".py":
        return "source"
    if "archive" in path.parts or "data" in path.parts:
        return "raw_data"
    if path.suffix.lower() in {".json", ".log", ".txt", ".session"}:
        return "runtime"
    return "source"


def should_commit(path: Path) -> str:
    cls = storage_class(path)
    if cls in {"source", "source_doc"}:
        return "yes"
    return "no"


def artifact_inventory() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    roots = [ROOT / "research", ROOT / "docs" / "strategy_dossiers", ROOT / "reports", ROOT / "archive"]
    for base in roots:
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            rel = str(path.relative_to(ROOT))
            if not any(pattern in rel.lower() for pattern in ARTIFACT_PATTERNS):
                continue
            try:
                stat = path.stat()
                modified = datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds")
                size = stat.st_size
            except OSError:
                modified = ""
                size = 0
            rows.append(
                {
                    "file_path": rel,
                    "artifact_type": path_type(path),
                    "modified_date": modified,
                    "size_bytes": size,
                    "strategy_component": component_for(path),
                    "storage_class": storage_class(path),
                    "should_commit": should_commit(path),
                }
            )
    return pd.DataFrame(rows).sort_values(["strategy_component", "file_path"])


def old_pool_a_row(cert: pd.DataFrame, full_span: pd.DataFrame) -> dict[str, Any]:
    row = first_row(cert)
    original = find_row(full_span, "variant", "ORIGINAL_REPLAY_FULL_SPAN")
    return {
        "system_or_component": "Certified Old Pool A Shadow Baseline",
        "source_file": str(OLD_POOL_A_CERT.relative_to(ROOT)),
        "period": "2017-01-02 to 2026-04-30",
        "return_pct": as_float(row.get("archived_return")),
        "cagr_pct": as_float(original.get("cagr_pct")),
        "max_drawdown_pct": as_float(row.get("archived_max_dd")),
        "trade_count": as_int(row.get("archived_trade_count")),
        "cost_adjusted_return_pct": "not_applicable",
        "period_quality": "FULL_SPAN_EXACT_ARCHIVED_REPLAY",
        "reconstruction_replay_quality": str(row.get("archive_replay_match_status", "METRIC_NOT_FOUND")),
        "PIT_quality": str(row.get("pit_blocker_verdict", "METRIC_NOT_FOUND")),
        "cost_quality": "not_certified_for_execution",
        "survivorship_risk": "PIT_DATA_INTEGRITY_INCOMPLETE",
        "governance_label": str(row.get("final_governance_label", "ACCEPT_AS_SHADOW_BASELINE_ONLY")),
        "tiny_paper_allowed": False,
        "production_allowed": False,
        "notes": "Trusted historical reference, not execution authority.",
    }


def v08_row(
    label: str,
    row: pd.Series,
    source: Path,
    hardening: pd.Series | None = None,
    raw_summary: pd.Series | None = None,
) -> dict[str, Any]:
    hardening = hardening if hardening is not None else pd.Series(dtype=object)
    raw_summary = raw_summary if raw_summary is not None else pd.Series(dtype=object)
    return {
        "system_or_component": label,
        "source_file": str(source.relative_to(ROOT)),
        "period": "2021-02-01 to 2026-04-30",
        "return_pct": as_float(row.get("raw_return_pct", row.get("total_return_pct"))),
        "cagr_pct": as_float(raw_summary.get("cagr_pct")),
        "max_drawdown_pct": as_float(row.get("raw_max_drawdown_pct", row.get("max_drawdown_pct"))),
        "trade_count": "METRIC_NOT_FOUND",
        "cost_adjusted_return_pct": as_float(row.get("cost_adjusted_return_pct")),
        "period_quality": str(row.get("data_quality", "RESEARCH_REPLAY")),
        "reconstruction_replay_quality": "RESEARCH_REPLAY_NOT_EXECUTION_CERTIFIED",
        "PIT_quality": str(row.get("PIT_universe_status", hardening.get("pit_blocker_status", "WARN"))),
        "cost_quality": str(row.get("cost_status", "APPROX")),
        "survivorship_risk": str(row.get("survivorship_bias_status", "WARN")),
        "governance_label": str(row.get("recommended_role", hardening.get("readiness_status", "RESEARCH_OR_SHADOW_ONLY"))),
        "tiny_paper_allowed": False,
        "production_allowed": False,
        "notes": "Can be compared in dashboard/research; blocked for tiny paper and production until guards clear.",
    }


def last_6m_row(df: pd.DataFrame, variant: str) -> dict[str, Any] | None:
    row = find_row(df, "variant", variant)
    if row.empty:
        return None
    return {
        "system_or_component": f"Last 6M {variant}",
        "source_file": str(LAST_6M_SUMMARY.relative_to(ROOT)),
        "period": f"{row.get('start_date', '')} to {row.get('end_date', '')}",
        "return_pct": as_float(row.get("total_return_pct")),
        "cagr_pct": as_float(row.get("cagr_approx_pct")),
        "max_drawdown_pct": as_float(row.get("max_drawdown_pct")),
        "trade_count": as_int(row.get("number_of_trades")),
        "cost_adjusted_return_pct": "METRIC_NOT_FOUND",
        "period_quality": "LAST_6M_RESEARCH_BACKTEST",
        "reconstruction_replay_quality": str(row.get("notes", "")),
        "PIT_quality": str(row.get("data_integrity_status", "METRIC_NOT_FOUND")),
        "cost_quality": "estimated" if pd.notna(row.get("estimated_cost_slippage_drag_pct", pd.NA)) else "METRIC_NOT_FOUND",
        "survivorship_risk": str(row.get("old_pool_a_status", "")),
        "governance_label": "RESEARCH_ONLY_NOT_PROMOTABLE",
        "tiny_paper_allowed": False,
        "production_allowed": False,
        "notes": str(row.get("reason_codes", "")),
    }


def pool_b_row(fee: pd.DataFrame, cert: pd.DataFrame) -> dict[str, Any]:
    row = first_row(fee)
    cert_row = first_row(cert)
    return {
        "system_or_component": "Pool B Canonical B_RECOVERY_TREND",
        "source_file": str((POOL_B_FEE if not fee.empty else POOL_B_CERT).relative_to(ROOT)),
        "period": str(cert_row.get("period", "METRIC_NOT_FOUND")),
        "return_pct": as_float(row.get("raw_return_pct", cert_row.get("total_return_pct"))),
        "cagr_pct": as_float(cert_row.get("cagr_pct")),
        "max_drawdown_pct": as_float(row.get("raw_max_drawdown_pct", cert_row.get("max_drawdown_pct"))),
        "trade_count": as_int(cert_row.get("trade_count")),
        "cost_adjusted_return_pct": as_float(row.get("verified_fee_adjusted_return_pct", row.get("fee_adjusted_return_pct"))),
        "period_quality": "CANONICAL_RESEARCH_REPLAY",
        "reconstruction_replay_quality": "B_RECOVERY_TREND_CANONICAL",
        "PIT_quality": "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS",
        "cost_quality": "VERIFIED_FEES_SLIPPAGE_ASSUMPTION_ONLY" if not fee.empty else "METRIC_NOT_FOUND",
        "survivorship_risk": "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS",
        "governance_label": "WATCH",
        "tiny_paper_allowed": False,
        "production_allowed": False,
        "notes": "Pool B remains not ACTIVE and not tiny-paper approved.",
    }


def low_vol_row(cert: pd.DataFrame, pit: pd.DataFrame) -> dict[str, Any]:
    row = first_row(cert)
    pit_row = first_row(pit)
    return {
        "system_or_component": "Low-Vol Sector Rotation",
        "source_file": str((LOW_VOL_CERT if not cert.empty else LOW_VOL_PIT).relative_to(ROOT)),
        "period": str(row.get("period", "METRIC_NOT_FOUND")),
        "return_pct": as_float(row.get("total_return_pct", row.get("return_pct"))),
        "cagr_pct": as_float(row.get("cagr_pct")),
        "max_drawdown_pct": as_float(row.get("max_drawdown_pct")),
        "trade_count": as_int(row.get("trade_count")),
        "cost_adjusted_return_pct": "METRIC_NOT_FOUND",
        "period_quality": "RESEARCH_REPLAY",
        "reconstruction_replay_quality": str(row.get("data_quality", "DAILY_MTM_RECONSTRUCTED")),
        "PIT_quality": str(pit_row.get("pit_sector_status", pit_row.get("status", "FAIL"))),
        "cost_quality": "METRIC_NOT_FOUND",
        "survivorship_risk": "PIT_SECTOR_MEMBERSHIP_BLOCKER",
        "governance_label": "RESEARCH_ONLY",
        "tiny_paper_allowed": False,
        "production_allowed": False,
        "notes": "PIT sector membership blocker remains.",
    }


def build_performance() -> pd.DataFrame:
    cert = read_csv(OLD_POOL_A_CERT)
    old_pool_a_full_span = read_csv(OLD_POOL_A_FULL_SPAN)
    promotion = read_csv(V08_PROMOTION)
    hardening = read_csv(V08_HARDENING)
    raw_summary = read_csv(V08_SUMMARY)
    last6 = read_csv(LAST_6M_SUMMARY)
    rows: list[dict[str, Any]] = [old_pool_a_row(cert, old_pool_a_full_span)]

    simple = find_row(promotion, "variant", "V0_8_SIMPLE_CORE")
    simple_hard = find_row(hardening, "variant", "V0_8_SIMPLE_CORE")
    simple_raw = find_row(raw_summary, "variant", "V0_8_SIMPLE_CORE")
    if not simple.empty:
        rows.append(v08_row("V0.8 Simple Core", simple, V08_PROMOTION, simple_hard, simple_raw))
    else:
        rows.append({"system_or_component": "V0.8 Simple Core", "source_file": str(V08_PROMOTION.relative_to(ROOT)), "return_pct": "METRIC_NOT_FOUND", "governance_label": "NEEDS_CONFIRMATION"})

    full = find_row(promotion, "variant", "V0_8_CORE_PLUS_LOWVOL_5")
    full_raw = find_row(raw_summary, "variant", "V0_8_CORE_PLUS_LOWVOL_5")
    if not full.empty:
        rows.append(v08_row("Full System Current Research Baseline", full, V08_PROMOTION, raw_summary=full_raw))

    for variant in ("FULL_SYSTEM_CURRENT_GOVERNED", "NIFTY_ONLY", "OLD_POOL_A_RAW_REFERENCE"):
        item = last_6m_row(last6, variant)
        if item is not None:
            rows.append(item)

    rows.append(pool_b_row(read_csv(POOL_B_FEE), read_csv(POOL_B_CERT)))
    rows.append(low_vol_row(read_csv(LOW_VOL_CERT), read_csv(LOW_VOL_PIT)))
    return pd.DataFrame(rows)


def build_blockers() -> pd.DataFrame:
    rows = [
        {
            "blocker_id": "PIT_EVIDENCE_INCOMPLETE",
            "affected_component": "OLD_POOL_A;V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "severity": "BLOCKING",
            "current_evidence": "Old Pool A certification is shadow/reference only; PIT coverage incomplete.",
            "required_resolution": "Complete dated PIT universe/symbol-change/delisted evidence or keep as shadow baseline.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "OLD_POOL_A_NOT_EXECUTION_AUTHORITY",
            "affected_component": "V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "severity": "BLOCKING",
            "current_evidence": "Old Pool A label is ACCEPT_AS_SHADOW_BASELINE_ONLY.",
            "required_resolution": "Separate promotion approval and clean data-integrity evidence; certification alone is insufficient.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "FULL_SYSTEM_FRESHNESS_WARN_STALE",
            "affected_component": "V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "severity": "BLOCKING",
            "current_evidence": "v0.8 promotion path shows WARN_STALE freshness; last-6m reports are non-promotable when stale/integrity fail.",
            "required_resolution": "Refresh input chain and rerun freshness/data-integrity gates.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "COST_MODEL_APPROX",
            "affected_component": "V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "severity": "WATCH",
            "current_evidence": "v0.8 cost status is APPROX.",
            "required_resolution": "Use verified broker fee/order-intent model for candidate system before tiny paper.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "HMM_HARD_GATE_BLOCKED",
            "affected_component": "HMM;V0_8_SIMPLE_CORE",
            "severity": "BLOCKING",
            "current_evidence": "HMM remains SHADOW_ONLY / HARD_GATE_BLOCKED.",
            "required_resolution": "Keep HMM annotation/scaler research-only; do not make it a hard gate.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "POOL_B_SURVIVORSHIP_STRESS_WARNING",
            "affected_component": "POOL_B;FULL_SYSTEM",
            "severity": "WATCH",
            "current_evidence": "Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS and not ACTIVE.",
            "required_resolution": "Resolve PIT/current-universe/default-variant blockers before router inclusion.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "LOW_VOL_PIT_SECTOR_BLOCKER",
            "affected_component": "LOW_VOL;FULL_SYSTEM",
            "severity": "BLOCKING",
            "current_evidence": "Low-Vol PIT sector membership remains FAIL/blocking.",
            "required_resolution": "Build point-in-time sector membership/constituent history or keep Low-Vol research-only.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "DASHBOARD_RUNTIME_MISMATCH_RISK",
            "affected_component": "DASHBOARD",
            "severity": "WATCH",
            "current_evidence": "Recent dashboard reconciliation found derived runtime/cache mismatch risks.",
            "required_resolution": "Keep unified runtime views and source labels; do not present research-only modules as active.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "BROKER_LIVE_SAFETY_NOT_AUTHORIZED",
            "affected_component": "FULL_SYSTEM;ROUTER",
            "severity": "BLOCKING",
            "current_evidence": "This certification is research/reporting only.",
            "required_resolution": "Explicit manual approval, kill-switch/reconciliation design, and clean paper stability before live design.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
        {
            "blocker_id": "MANUAL_APPROVAL_REQUIRED",
            "affected_component": "V0_8_SIMPLE_CORE;FULL_SYSTEM",
            "severity": "BLOCKING",
            "current_evidence": "No separate approval for tiny paper or production.",
            "required_resolution": "Manual approval after blockers clear; certification alone cannot authorize capital routing.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
        },
    ]
    return pd.DataFrame(rows)


def build_shadow_summary(performance: pd.DataFrame, blockers: pd.DataFrame) -> pd.DataFrame:
    simple = performance[performance["system_or_component"] == "V0.8 Simple Core"]
    full = performance[performance["system_or_component"] == "Full System Current Research Baseline"]
    simple_label = "SHADOW_ONLY_DASHBOARD_COMPARATOR"
    full_label = "RESEARCH_OR_SHADOW_ONLY_NOT_PROMOTABLE"
    return pd.DataFrame(
        [
            {
                "certification_scope": "V0.8 / Current Full System Against Certified Old Pool A Shadow Baseline",
                "old_pool_a_label": "ACCEPT_AS_SHADOW_BASELINE_ONLY",
                "v0_8_simple_core_label": simple_label,
                "full_system_label": full_label,
                "dashboard_shadow_comparator_allowed": True,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "simple_core_return_pct": simple.iloc[0].get("return_pct", "METRIC_NOT_FOUND") if not simple.empty else "METRIC_NOT_FOUND",
                "simple_core_max_dd_pct": simple.iloc[0].get("max_drawdown_pct", "METRIC_NOT_FOUND") if not simple.empty else "METRIC_NOT_FOUND",
                "full_system_return_pct": full.iloc[0].get("return_pct", "METRIC_NOT_FOUND") if not full.empty else "METRIC_NOT_FOUND",
                "full_system_max_dd_pct": full.iloc[0].get("max_drawdown_pct", "METRIC_NOT_FOUND") if not full.empty else "METRIC_NOT_FOUND",
                "blocking_blocker_count": int((blockers["severity"] == "BLOCKING").sum()),
                "watch_blocker_count": int((blockers["severity"] == "WATCH").sum()),
                "next_highest_value_task": "Refresh v0.8/full-system input chain, rerun freshness/data-integrity gates, then recertify V0.8 Simple Core without Low-Vol/Pool B promotion blockers.",
                "hard_safety_warning": "This certification does not authorize live trading, production routing, or broker execution.",
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )


def markdown_table(df: pd.DataFrame, max_rows: int = 60) -> str:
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


def write_report(summary: pd.DataFrame, performance: pd.DataFrame, blockers: pd.DataFrame, artifacts: pd.DataFrame) -> str:
    s = first_row(summary)
    report = f"""# V0.8 / Full System Governance Certification

Research-only governance certification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, runtime dashboard state, archive canonical files, or live strategy logic was modified.

## Executive Verdict
- Old Pool A baseline: `{s.get('old_pool_a_label', '')}`
- V0.8 Simple Core label: `{s.get('v0_8_simple_core_label', '')}`
- Full System label: `{s.get('full_system_label', '')}`
- Dashboard shadow comparator allowed: `{s.get('dashboard_shadow_comparator_allowed', False)}`
- Tiny paper allowed: `{s.get('tiny_paper_allowed', False)}`
- Production allowed: `{s.get('production_allowed', False)}`
- Hard safety warning: `{s.get('hard_safety_warning', '')}`

## What Old Pool A Certification Means
Old Pool A is now a trusted historical shadow/reference baseline because the full-span replay exact-matches the archived simulator and late drift is `NO_MATERIAL_DRIFT`. It is not execution authority, not production-promotable, and not sufficient to approve tiny paper.

## Current V0.8 / Full-System Status
V0.8 Simple Core has strong research performance versus the certified Old Pool A reference, but still carries stale/freshness, approximate-cost, PIT, survivorship, HMM, and manual-approval blockers. Full System variants that include Pool B or Low-Vol inherit additional WATCH/BLOCKING evidence.

## Performance Comparison
{markdown_table(performance)}

## Blocker Ledger
{markdown_table(blockers)}

## What Is Allowed Now
- Use V0.8 Simple Core as a dashboard shadow comparator.
- Use certified Old Pool A as a trusted historical reference baseline.
- Continue research-only comparisons against NIFTY, raw Old Pool A, haircut Old Pool A, Pool B, Low-Vol, and defensive sleeve variants.

## What Is Not Allowed
- No tiny paper trading from this certification.
- No production trading.
- No broker/execution routing.
- No HMM hard gate.
- No capital routing based on PIT-safe or V0.8 outperformance alone.
- No dashboard label may present research-only modules as production-ready.

## Next Recommended Task
{s.get('next_highest_value_task', '')}

## Artifact Inventory Summary
- Relevant artifacts inventoried: `{len(artifacts)}`
- Report/generated artifacts should remain local/ignored unless explicitly approved.
- Curated source/docs may be committed intentionally.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""
    return report


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    artifacts = artifact_inventory()
    performance = build_performance()
    blockers = build_blockers()
    summary = build_shadow_summary(performance, blockers)
    report = write_report(summary, performance, blockers, artifacts)

    artifacts.to_csv(ARTIFACT_OUT, index=False)
    performance.to_csv(PERFORMANCE_OUT, index=False)
    blockers.to_csv(BLOCKERS_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    print(f"Wrote artifact inventory to {ARTIFACT_OUT.relative_to(ROOT)}")
    print(f"Wrote performance comparison to {PERFORMANCE_OUT.relative_to(ROOT)}")
    print(f"Wrote blocker ledger to {BLOCKERS_OUT.relative_to(ROOT)}")
    print(f"Wrote readiness summary to {SUMMARY_OUT.relative_to(ROOT)}")
    print(f"Wrote governance report to {REPORT_OUT.relative_to(ROOT)}")
    print(f"Wrote governance dossier to {DOC_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
