"""Pool B Recovery research/certification chain refresh audit.

Research/certification reporting only. This script inventories existing Pool B
research outputs, summarizes refreshed certification evidence, and writes
reports under reports/pool_b_certification. It does not enable live trading,
place orders, call broker/execution_router, mutate runtime JSON, modify Pool A
or Pool B live execution logic, or change approved_universe.json.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "pool_b_certification"

INVENTORY_OUT = OUT_DIR / "pool_b_recovery_chain_inventory.csv"
AUDIT_OUT = OUT_DIR / "pool_b_recovery_chain_refresh_audit.csv"
SUMMARY_OUT = OUT_DIR / "pool_b_recovery_refreshed_summary.csv"
BLOCKERS_OUT = OUT_DIR / "pool_b_recovery_refreshed_blockers.csv"
REPORT_OUT = OUT_DIR / "pool_b_recovery_chain_refresh_report.md"

POOL_B_FILES = {
    "production_equity_curve": REPORTS / "pool_b_production_replay" / "pool_b_production_equity_curve.csv",
    "production_trades": REPORTS / "pool_b_production_replay" / "pool_b_production_trades.csv",
    "production_positions": REPORTS / "pool_b_production_replay" / "pool_b_production_positions.csv",
    "production_summary": REPORTS / "pool_b_production_replay" / "pool_b_production_summary.csv",
    "production_yearly": REPORTS / "pool_b_production_replay" / "pool_b_production_yearly_returns.csv",
    "assumption_replay_summary": REPORTS / "pool_b_replay" / "pool_b_replay_summary.csv",
    "assumption_replay_yearly": REPORTS / "pool_b_replay" / "pool_b_yearly_returns.csv",
    "assumption_replay_equity": REPORTS / "pool_b_replay" / "pool_b_equity_curve.csv",
    "certification_summary": OUT_DIR / "pool_b_certification_summary.csv",
    "certification_yearly": OUT_DIR / "pool_b_certification_yearly_returns.csv",
    "trade_quality": OUT_DIR / "pool_b_certification_trade_quality.csv",
    "regime_performance": OUT_DIR / "pool_b_certification_regime_performance.csv",
    "variant_comparison": OUT_DIR / "pool_b_exit_variant_comparison.csv",
    "cap_sweep": OUT_DIR / "pool_b_health_cap_sweep.csv",
    "cap_sweep_yearly": OUT_DIR / "pool_b_cap_sweep_yearly_returns.csv",
    "swing_low_stop_summary": REPORTS / "pool_b_swing_low_stop" / "pool_b_swing_low_stop_summary.csv",
    "swing_low_shadow_summary": REPORTS / "pool_b_swing_low_shadow_review" / "swing_low_shadow_summary.csv",
    "swing_low_shadow_report": REPORTS / "pool_b_swing_low_shadow_review" / "swing_low_shadow_review.md",
    "data_freshness_gate_summary": REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv",
    "strategy_health_snapshot": REPORTS / "strategy_health" / "strategy_health_snapshot.csv",
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def first_row(df: pd.DataFrame) -> pd.Series | None:
    if df.empty:
        return None
    return df.iloc[0]


def text(row: pd.Series | None, col: str, default: str = "UNKNOWN") -> str:
    if row is None or col not in row or pd.isna(row[col]):
        return default
    return str(row[col])


def number(row: pd.Series | None, col: str) -> float | None:
    if row is None or col not in row or pd.isna(row[col]):
        return None
    try:
        return float(row[col])
    except Exception:
        return None


def date_coverage(df: pd.DataFrame) -> tuple[str, str, str]:
    if df.empty:
        return "", "", ""
    date_cols = [
        col
        for col in df.columns
        if str(col).lower() in {"date", "datetime", "timestamp", "entry_date", "exit_date"}
        or str(col).lower().endswith("_date")
    ]
    for col in date_cols:
        parsed = pd.to_datetime(df[col], errors="coerce").dropna()
        if not parsed.empty:
            return parsed.min().date().isoformat(), parsed.max().date().isoformat(), str(col)
    return "", "", ""


def days_since(date_text: str) -> int | None:
    if not date_text:
        return None
    parsed = pd.to_datetime(date_text, errors="coerce")
    if pd.isna(parsed):
        return None
    today = pd.Timestamp.today().normalize()
    return int((today - parsed.normalize()).days)


def freshness_label(max_date: str, file_key: str) -> str:
    if not max_date:
        return "UNKNOWN_NO_DATE"
    age = days_since(max_date)
    if age is None:
        return "UNKNOWN_NO_DATE"
    if file_key in {"production_equity_curve", "production_trades", "production_positions"}:
        if age <= 14:
            return "FRESH"
        if age <= 30:
            return "WARN_STALE"
        return "STALE"
    return "RESEARCH_ARCHIVE"


def build_inventory() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for key, path in POOL_B_FILES.items():
        df = read_csv(path) if path.suffix.lower() == ".csv" else pd.DataFrame()
        min_date, max_date, date_col = date_coverage(df)
        rows.append(
            {
                "file_key": key,
                "file_path": rel(path),
                "exists": path.exists(),
                "size_bytes": path.stat().st_size if path.exists() else 0,
                "modified_time": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds") if path.exists() else "",
                "row_count": int(len(df)) if not df.empty else 0,
                "date_column": date_col,
                "min_date": min_date,
                "max_date": max_date,
                "age_days_from_latest_date": days_since(max_date),
                "freshness_label": freshness_label(max_date, key),
            }
        )
    return pd.DataFrame(rows)


def row_by_value(df: pd.DataFrame, col: str, value: str) -> pd.Series | None:
    if df.empty or col not in df.columns:
        return None
    rows = df[df[col].astype(str).eq(value)]
    return first_row(rows)


def build_summary(inventory: pd.DataFrame) -> pd.DataFrame:
    cert = read_csv(POOL_B_FILES["certification_summary"])
    variants = read_csv(POOL_B_FILES["variant_comparison"])
    cap_sweep = read_csv(POOL_B_FILES["cap_sweep"])
    prod = read_csv(POOL_B_FILES["production_summary"])
    freshness = read_csv(POOL_B_FILES["data_freshness_gate_summary"])
    health = read_csv(POOL_B_FILES["strategy_health_snapshot"])

    pool_b_cert = row_by_value(cert, "variant", "POOL_B_RECOVERY")
    b_recovery = row_by_value(variants, "variant", "B_RECOVERY_TREND")
    a_baseline = row_by_value(variants, "variant", "A_BASELINE")
    c_hybrid = row_by_value(variants, "variant", "C_HYBRID_PARTIAL")
    best_variant = ""
    if not variants.empty and "total_return_pct" in variants.columns:
        work = variants.copy()
        work["total_return_pct"] = pd.to_numeric(work["total_return_pct"], errors="coerce")
        if work["total_return_pct"].notna().any():
            best_variant = str(work.sort_values("total_return_pct").iloc[-1].get("variant", "UNKNOWN"))

    pool_b_freshness = row_by_value(freshness, "strategy_area", "POOL_B_RECOVERY")
    pool_b_health = row_by_value(health, "engine_name", "POOL_B_RECOVERY")
    prod_row = first_row(prod)
    latest_prod = row_by_value(inventory, "file_key", "production_equity_curve")

    return pd.DataFrame(
        [
            {
                "subject": "POOL_B_RECOVERY",
                "latest_production_curve_date": text(latest_prod, "max_date", ""),
                "production_curve_freshness": text(latest_prod, "freshness_label", "UNKNOWN"),
                "data_freshness_gate": text(pool_b_freshness, "freshness_gate", "UNKNOWN"),
                "strategy_health_status": text(pool_b_health, "health_status", "UNKNOWN"),
                "strategy_health_permission": text(pool_b_health, "router_permission", "UNKNOWN"),
                "certification_recommendation": text(pool_b_cert, "recommended_health_status", "WATCH_CONTINUE"),
                "certification_status": text(pool_b_cert, "certification_status", "UNKNOWN"),
                "pool_b_return_pct": number(pool_b_cert, "total_return_pct") or number(b_recovery, "total_return_pct"),
                "pool_b_max_drawdown_pct": number(pool_b_cert, "max_drawdown_pct") or number(b_recovery, "max_drawdown_pct"),
                "pool_b_win_rate_pct": number(pool_b_cert, "win_rate_pct") or number(b_recovery, "win_rate_pct"),
                "pool_b_profit_factor": number(pool_b_cert, "profit_factor") or number(b_recovery, "profit_factor"),
                "a_baseline_return_pct": number(a_baseline, "total_return_pct"),
                "a_baseline_max_drawdown_pct": number(a_baseline, "max_drawdown_pct"),
                "b_recovery_trend_return_pct": number(b_recovery, "total_return_pct"),
                "b_recovery_trend_max_drawdown_pct": number(b_recovery, "max_drawdown_pct"),
                "c_hybrid_partial_return_pct": number(c_hybrid, "total_return_pct"),
                "c_hybrid_partial_max_drawdown_pct": number(c_hybrid, "max_drawdown_pct"),
                "best_research_variant_by_return": best_variant or "UNKNOWN",
                "production_faithful_default": "A_BASELINE",
                "cap_policy_status": "WATCH_CAP_RESEARCH_ONLY",
                "pool_b_in_v0_8_simple_core": "NO_NOT_APPLICABLE",
                "production_summary_rows": len(prod),
                "production_summary_warning_count": number(prod_row, "warning_count"),
            }
        ]
    )


def build_blockers(summary: pd.DataFrame, inventory: pd.DataFrame) -> pd.DataFrame:
    s = first_row(summary)
    prod_fresh = text(s, "production_curve_freshness")
    freshness_gate = text(s, "data_freshness_gate")
    swing_shadow = row_by_value(inventory, "file_key", "swing_low_shadow_summary")
    swing_stop = row_by_value(inventory, "file_key", "swing_low_stop_summary")
    variant = text(s, "best_research_variant_by_return")

    rows = [
        {
            "blocker": "freshness",
            "classification": "CLEARED" if freshness_gate == "PASS" else "WATCH_BLOCKER",
            "evidence": f"production_curve={prod_fresh}; freshness_gate={freshness_gate}; latest_curve_date={text(s, 'latest_production_curve_date', '')}",
            "impact": "Pool B remains WATCH if stale production replay/cache files are present.",
            "next_fix": "Refresh production replay inputs or document replay-static status in freshness guard.",
        },
        {
            "blocker": "corporate_action_data_guard",
            "classification": "WATCH_BLOCKER",
            "evidence": "Partial corporate-action/data-guard handling remains from prior certification.",
            "impact": "Blocks ACTIVE promotion.",
            "next_fix": "Run symbol-level corporate-action and adjusted-price checks for Pool B trade universe.",
        },
        {
            "blocker": "survivorship_current_universe",
            "classification": "WATCH_BLOCKER",
            "evidence": "Current-universe/survivorship bias remains documented for Pool B research outputs.",
            "impact": "Blocks ACTIVE promotion.",
            "next_fix": "Add PIT universe/delisted-symbol evidence for Pool B replay universe.",
        },
        {
            "blocker": "PIT_universe",
            "classification": "UNKNOWN",
            "evidence": "Point-in-time Pool B universe proof is not established in this refresh.",
            "impact": "Blocks ACTIVE promotion until reduced by evidence.",
            "next_fix": "Inventory Pool B symbol source history and compare against current approved universe.",
        },
        {
            "blocker": "close_based_replay_assumption",
            "classification": "WATCH_BLOCKER",
            "evidence": "Production replay remains close-based research replay; stress/gap execution mismatch not cleared.",
            "impact": "Pool B can remain WATCH, not ACTIVE.",
            "next_fix": "Add open/next-bar/gap stress sensitivity for Pool B exits and entries.",
        },
        {
            "blocker": "swing_low_guard_proof",
            "classification": "REDUCED_TO_WARN" if text(swing_shadow, "exists") == "True" or text(swing_stop, "exists") == "True" else "UNKNOWN",
            "evidence": f"swing_shadow={text(swing_shadow, 'file_path', 'missing')}; swing_stop={text(swing_stop, 'file_path', 'missing')}",
            "impact": "Swing-low guard remains shadow/review-only.",
            "next_fix": "Keep swing-low guard in shadow until multi-period effect is proven.",
        },
        {
            "blocker": "production_faithful_exit_mode",
            "classification": "WATCH_BLOCKER" if variant == "B_RECOVERY_TREND" else "UNKNOWN",
            "evidence": f"best_research_variant={variant}; production_default=A_BASELINE",
            "impact": "B_RECOVERY_TREND is stronger but research-grade; A_BASELINE remains production-faithful default.",
            "next_fix": "Bridge production default and recovery-trend exits with explicit rule certification.",
        },
        {
            "blocker": "cap_policy",
            "classification": "REDUCED_TO_WARN",
            "evidence": "Pool B cap sweep exists; Pool B remains WATCH and capped in router research.",
            "impact": "Does not justify ACTIVE promotion.",
            "next_fix": "Keep cap policy research-only; do not add Pool B to V0.8 Simple Core.",
        },
    ]
    return pd.DataFrame(rows)


def build_audit(inventory: pd.DataFrame, summary: pd.DataFrame, blockers: pd.DataFrame) -> pd.DataFrame:
    required = [
        "production_equity_curve",
        "production_trades",
        "production_summary",
        "certification_summary",
        "variant_comparison",
        "cap_sweep",
    ]
    missing = inventory[inventory["file_key"].isin(required) & ~inventory["exists"].astype(bool)]
    stale = inventory[inventory["freshness_label"].astype(str).isin(["WARN_STALE", "STALE"])]
    blocking = blockers[blockers["classification"].astype(str).isin(["WATCH_BLOCKER", "BLOCKING", "UNKNOWN"])]
    s = first_row(summary)
    return pd.DataFrame(
        [
            {
                "audit_item": "required_files",
                "status": "PASS" if missing.empty else "FAIL_MISSING",
                "evidence": f"missing_required_files={len(missing)}",
            },
            {
                "audit_item": "freshness",
                "status": text(s, "data_freshness_gate", "UNKNOWN"),
                "evidence": f"stale_or_warn_files={len(stale)}; latest_production_curve={text(s, 'latest_production_curve_date', '')}",
            },
            {
                "audit_item": "health_status",
                "status": text(s, "strategy_health_status", "UNKNOWN"),
                "evidence": f"permission={text(s, 'strategy_health_permission', 'UNKNOWN')}; recommendation={text(s, 'certification_recommendation', 'UNKNOWN')}",
            },
            {
                "audit_item": "best_research_variant",
                "status": text(s, "best_research_variant_by_return", "UNKNOWN"),
                "evidence": f"B_RECOVERY_TREND={text(s, 'b_recovery_trend_return_pct', 'UNKNOWN')}%; A_BASELINE={text(s, 'a_baseline_return_pct', 'UNKNOWN')}%",
            },
            {
                "audit_item": "production_faithful_default",
                "status": text(s, "production_faithful_default", "UNKNOWN"),
                "evidence": "A_BASELINE remains the production-faithful/default exit mode; B_RECOVERY_TREND remains research-grade.",
            },
            {
                "audit_item": "watch_blockers",
                "status": "WATCH_CONTINUE" if not blocking.empty else "NO_BLOCKERS_FOUND",
                "evidence": f"remaining_watch_or_unknown_blockers={len(blocking)}",
            },
        ]
    )


def md_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows available._"
    work = df.copy()
    if max_rows is not None:
        work = work.head(max_rows)
    work = work.fillna("")
    lines = [
        "| " + " | ".join(work.columns.astype(str)) + " |",
        "| " + " | ".join(["---"] * len(work.columns)) + " |",
    ]
    for _, row in work.iterrows():
        lines.append("| " + " | ".join(str(row[col]) for col in work.columns) + " |")
    return "\n".join(lines)


def write_report(inventory: pd.DataFrame, audit: pd.DataFrame, summary: pd.DataFrame, blockers: pd.DataFrame) -> None:
    s = first_row(summary)
    freshness = text(s, "data_freshness_gate", "UNKNOWN")
    health = text(s, "strategy_health_status", "UNKNOWN")
    best = text(s, "best_research_variant_by_return", "UNKNOWN")
    verdict = "WATCH_CONTINUE"
    lines = [
        "# Pool B Recovery Chain Refresh",
        "",
        "## Executive Verdict",
        f"Pool B remains **{verdict}**. This refresh does not promote Pool B to ACTIVE, does not add it to V0.8 Simple Core, and does not touch live execution logic.",
        "",
        "## What Was Refreshed",
        "- Pool B production replay/certification inventory.",
        "- Existing certification and variant/cap audit outputs.",
        "- Freshness and Strategy Health context when available.",
        "- Swing-low guard research artifact presence.",
        "",
        "## Updated Pool B Metrics",
        md_table(summary),
        "",
        "## Freshness Status",
        f"- Data Freshness Guard status for Pool B: `{freshness}`.",
        f"- Latest production curve date: `{text(s, 'latest_production_curve_date', '')}`.",
        "",
        "## Current Pool B Health Status",
        f"- Strategy Health status: `{health}`.",
        f"- Router permission: `{text(s, 'strategy_health_permission', 'UNKNOWN')}`.",
        "",
        "## Variant Status",
        f"- Best research candidate by return: `{best}`.",
        "- Production-faithful default remains `A_BASELINE`.",
        "- `C_HYBRID_PARTIAL` remains assumption-based/research-only.",
        "",
        "## Chain Audit",
        md_table(audit),
        "",
        "## Remaining Blockers",
        md_table(blockers),
        "",
        "## Inventory",
        md_table(inventory, max_rows=30),
        "",
        "## Exact Next Task",
        "Run a Pool B PIT universe/survivorship and corporate-action data-guard audit, then add replay-static freshness classification if the production replay is intentionally historical.",
        "",
        "## No-Production-Mutation Disclaimer",
        "This refresh is research/certification reporting only. It does not enable live trading, place orders, call broker/execution_router, mutate production JSON state, modify paper_trades.json, modify master_regime.json, modify Pool A or Pool B live execution logic, or modify approved_universe.json.",
    ]
    REPORT_OUT.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    inventory = build_inventory()
    summary = build_summary(inventory)
    blockers = build_blockers(summary, inventory)
    audit = build_audit(inventory, summary, blockers)

    inventory.to_csv(INVENTORY_OUT, index=False)
    audit.to_csv(AUDIT_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    blockers.to_csv(BLOCKERS_OUT, index=False)
    write_report(inventory, audit, summary, blockers)

    print(f"Wrote {INVENTORY_OUT}")
    print(f"Wrote {AUDIT_OUT}")
    print(f"Wrote {SUMMARY_OUT}")
    print(f"Wrote {BLOCKERS_OUT}")
    print(f"Wrote {REPORT_OUT}")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
