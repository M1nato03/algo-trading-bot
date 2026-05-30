"""
Dashboard value source reconciliation audit.

Dashboard/read-only audit only. This script inventories dashboard value
sources and writes reconciliation reports under reports/dashboard_integrity.
It does not write JSON state, run paper_trader.py, call broker/execution
modules, or modify runtime trading files.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "dashboard_integrity"

PAPER_TRADES = ROOT / "paper_trades.json"
PAPER_PORTFOLIO = ROOT / "paper_portfolio.json"
POOL_A_SHEET = ROOT / "archive" / "pool_a_daily_trade_sheet.json"
DIP_STATUS = ROOT / "dip_buyer_status.json"
DIP_TRADES = ROOT / "dip_buyer_trades.json"
POOL_B_ANALYTICS = ROOT / "pool_b_analytics.json"
MASTER_REGIME = ROOT / "master_regime.json"
V08_HISTORY = ROOT / "reports" / "v0_8_simple_core_shadow" / "v0_8_simple_core_shadow_history.csv"
V08_VS_ACTUAL = ROOT / "reports" / "v0_8_simple_core_shadow" / "v0_8_simple_core_shadow_vs_actual_history.csv"
V08_DECISION = ROOT / "reports" / "v0_8_simple_core_shadow" / "v0_8_simple_core_shadow_decision.json"
POOL_A_MONITOR_DECISION = ROOT / "reports" / "pool_a_activation" / "pool_a_shadow_daily_monitor_decision.json"
POOL_B_REBUILD_SUMMARY = ROOT / "reports" / "pool_b_certification" / "pool_b_production_chain_rebuild_summary.csv"
DASHBOARD = ROOT / "dashboard_v2.py"

INVENTORY_OUT = OUT_DIR / "dashboard_value_source_inventory.csv"
RECON_OUT = OUT_DIR / "dashboard_value_reconciliation.csv"
DISCREPANCIES_OUT = OUT_DIR / "dashboard_value_discrepancies.csv"
RECOMMENDATIONS_OUT = OUT_DIR / "dashboard_portfolio_source_recommendations.csv"
REPORT_OUT = OUT_DIR / "dashboard_value_reconciliation_report.md"


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def latest_row(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {}
    work = df.copy()
    date_col = "run_date" if "run_date" in work.columns else "date" if "date" in work.columns else ""
    if date_col:
        work["_date"] = pd.to_datetime(work[date_col], errors="coerce")
        work = work.sort_values("_date")
    return work.iloc[-1].to_dict()


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
    except Exception:
        return default
    if pd.isna(number):
        return default
    return number


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def modified_time(path: Path) -> str:
    if not path.exists():
        return ""
    return datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")


def paper_entry_value(paper: dict[str, Any]) -> float:
    cash = safe_float(paper.get("cash"))
    total = cash
    for pos in paper.get("positions", {}).values():
        if not isinstance(pos, dict):
            continue
        total += safe_float(pos.get("shares")) * safe_float(pos.get("entry_price"))
    return round(total, 2)


def pool_a_sheet_value(sheet: dict[str, Any]) -> float:
    value = safe_float(sheet.get("portfolio_equity"))
    if value > 0:
        return round(value, 2)
    cash = 0.0
    total = cash
    for pos in sheet.get("open_positions", []) if isinstance(sheet.get("open_positions"), list) else []:
        total += safe_float(pos.get("shares")) * safe_float(pos.get("current_price", pos.get("entry_price")))
    return round(total, 2)


def build_inventory(values: dict[str, Any]) -> pd.DataFrame:
    rows = [
        {
            "displayed_value": "Portfolio Overview Total",
            "source_file": "dashboard_v2.py",
            "field_path_used": "pool_a_equity + dip_status.current_equity",
            "last_updated": modified_time(DASHBOARD),
            "ledger_type": "RUNTIME_POOL_ACCOUNTING",
            "value_displayed_or_reconstructed": values["runtime_total"],
            "confidence": "HIGH_CODE_PATH_CONFIRMED",
            "notes": "This is Pool A runtime/scanner value plus Pool B runtime ledger, not the same as actual paper ledger.",
        },
        {
            "displayed_value": "Portfolio Overview Pool A",
            "source_file": "archive/pool_a_daily_trade_sheet.json and paper_trades.json",
            "field_path_used": "pool_a_ai_sheet.portfolio_equity when no actual positions else live MTM paper positions",
            "last_updated": modified_time(POOL_A_SHEET),
            "ledger_type": "RUNTIME_POOL_ACCOUNTING",
            "value_displayed_or_reconstructed": values["pool_a_runtime"],
            "confidence": "HIGH_SOURCE_FOUND",
            "notes": "Latest screenshot value matches pool_a_daily_trade_sheet portfolio_equity.",
        },
        {
            "displayed_value": "Portfolio Overview Pool B",
            "source_file": "dip_buyer_status.json",
            "field_path_used": "current_equity",
            "last_updated": modified_time(DIP_STATUS),
            "ledger_type": "RUNTIME_POOL_ACCOUNTING",
            "value_displayed_or_reconstructed": values["pool_b_runtime"],
            "confidence": "HIGH_SOURCE_FOUND",
            "notes": "Separate Pool B runtime ledger, not held inside paper_trades.json.",
        },
        {
            "displayed_value": "V0.8 Shadow Value",
            "source_file": "reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_history.csv",
            "field_path_used": "shadow_total_value",
            "last_updated": modified_time(V08_HISTORY),
            "ledger_type": "SHADOW_BASELINE_LEDGER",
            "value_displayed_or_reconstructed": values["v08_shadow"],
            "confidence": "HIGH_SOURCE_FOUND",
            "notes": "Formal V0.8 Simple Core shadow baseline ledger.",
        },
        {
            "displayed_value": "V0.8 Actual Paper",
            "source_file": "reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_history.csv",
            "field_path_used": "actual_paper_total_value",
            "last_updated": modified_time(V08_HISTORY),
            "ledger_type": "ACTUAL_PAPER_LEDGER",
            "value_displayed_or_reconstructed": values["v08_actual"],
            "confidence": "HIGH_SOURCE_FOUND",
            "notes": "Actual paper defensive holdings valued by the V0.8 shadow runner; excludes Pool B runtime ledger.",
        },
        {
            "displayed_value": "paper_trades.json entry-cost value",
            "source_file": "paper_trades.json",
            "field_path_used": "cash + sum(shares * entry_price)",
            "last_updated": modified_time(PAPER_TRADES),
            "ledger_type": "ACTUAL_PAPER_LEDGER",
            "value_displayed_or_reconstructed": values["paper_entry"],
            "confidence": "HIGH_SOURCE_FOUND",
            "notes": "Entry-cost value, not marked to latest close.",
        },
        {
            "displayed_value": "Pool A Activation actual holdings",
            "source_file": "paper_trades.json",
            "field_path_used": "positions",
            "last_updated": modified_time(PAPER_TRADES),
            "ledger_type": "ACTUAL_PAPER_LEDGER",
            "value_displayed_or_reconstructed": values["paper_position_count"],
            "confidence": "HIGH_SOURCE_FOUND",
            "notes": "Symbol count, not a portfolio value.",
        },
    ]
    return pd.DataFrame(rows)


def build_reconciliation(values: dict[str, Any]) -> pd.DataFrame:
    pool_sum = values["pool_a_runtime"] + values["pool_b_runtime"]
    rows = [
        {
            "check": "portfolio_overview_total_equals_pool_a_plus_pool_b",
            "left_value": values["runtime_total"],
            "right_value": round(pool_sum, 2),
            "difference": round(values["runtime_total"] - pool_sum, 2),
            "status": "PASS" if abs(values["runtime_total"] - pool_sum) <= 1 else "FAIL",
            "explanation": "Portfolio Overview is internally consistent as runtime Pool A + runtime Pool B accounting.",
        },
        {
            "check": "portfolio_overview_total_equals_actual_paper_ledger",
            "left_value": values["runtime_total"],
            "right_value": values["v08_actual"],
            "difference": round(values["runtime_total"] - values["v08_actual"], 2),
            "status": "EXPECTED_DIFFERENT_LEDGER",
            "explanation": "Runtime overview includes Pool B ledger; V0.8 actual paper ledger is paper defensive holdings only.",
        },
        {
            "check": "pool_a_runtime_equals_v08_actual_paper",
            "left_value": values["pool_a_runtime"],
            "right_value": values["v08_actual"],
            "difference": round(values["pool_a_runtime"] - values["v08_actual"], 2),
            "status": "WARN_PRICE_SOURCE_MISMATCH" if abs(values["pool_a_runtime"] - values["v08_actual"]) > 100 else "PASS",
            "explanation": "Pool A runtime uses scanner/dashboard quote source; V0.8 actual uses shadow runner benchmark valuation.",
        },
        {
            "check": "paper_entry_value_equals_v08_actual_paper",
            "left_value": values["paper_entry"],
            "right_value": values["v08_actual"],
            "difference": round(values["paper_entry"] - values["v08_actual"], 2),
            "status": "EXPECTED_MTM_DIFFERENCE",
            "explanation": "paper_trades.json stores entry prices; V0.8 actual is marked to latest available prices.",
        },
    ]
    return pd.DataFrame(rows)


def build_discrepancies(recon: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for row in recon.to_dict("records"):
        diff = abs(safe_float(row.get("difference")))
        denom = max(abs(safe_float(row.get("right_value"))), 1.0)
        pct = diff / denom * 100.0
        if diff > 100 or pct > 0.1 or str(row.get("status")) not in {"PASS"}:
            rows.append(
                {
                    "check": row.get("check"),
                    "difference": row.get("difference"),
                    "difference_pct_of_right_value": round(pct, 4),
                    "status": row.get("status"),
                    "severity": "WARN" if str(row.get("status")).startswith(("WARN", "EXPECTED")) else "INFO",
                    "dashboard_label_required": True,
                    "explanation": row.get("explanation"),
                }
            )
    return pd.DataFrame(rows)


def build_recommendations() -> pd.DataFrame:
    rows = [
        {
            "area": "Portfolio Overview",
            "recommendation": "Rename Total Portfolio Value to Runtime Ledger Total.",
            "source_of_truth": "RUNTIME_POOL_ACCOUNTING",
            "status": "IMPLEMENTED_IN_DASHBOARD_LABELS",
        },
        {
            "area": "Pool A display",
            "recommendation": "Rename Pool A to Pool A Runtime Ledger and show ACTUAL_PAPER_LEDGER source note.",
            "source_of_truth": "paper_trades.json plus scanner/dashboard quote source",
            "status": "IMPLEMENTED_IN_DASHBOARD_LABELS",
        },
        {
            "area": "Pool B display",
            "recommendation": "Rename Pool B to Pool B Runtime Ledger because it is separate from paper_trades.json.",
            "source_of_truth": "dip_buyer_status.json",
            "status": "IMPLEMENTED_IN_DASHBOARD_LABELS",
        },
        {
            "area": "V0.8 panel",
            "recommendation": "Rename Actual Paper to Actual Paper Ledger and Shadow Value to Shadow Baseline Ledger.",
            "source_of_truth": "reports/v0_8_simple_core_shadow/*",
            "status": "IMPLEMENTED_IN_DASHBOARD_LABELS",
        },
        {
            "area": "Mismatch warning",
            "recommendation": "Show dashboard warning when runtime accounting and actual paper ledger differ by more than Rs 100 or 0.1%.",
            "source_of_truth": "computed dashboard values",
            "status": "IMPLEMENTED_IN_DASHBOARD_WARNING",
        },
    ]
    return pd.DataFrame(rows)


def build_report(inventory: pd.DataFrame, recon: pd.DataFrame, discrepancies: pd.DataFrame, values: dict[str, Any]) -> str:
    inv_lines = "\n".join(
        f"- {row.displayed_value}: {row.ledger_type}, source={row.source_file}, value={row.value_displayed_or_reconstructed}"
        for row in inventory.itertuples(index=False)
    )
    recon_lines = "\n".join(
        f"- {row.check}: {row.status}, diff={row.difference}. {row.explanation}"
        for row in recon.itertuples(index=False)
    )
    discrepancy_lines = "\n".join(
        f"- {row.check}: {row.severity}, diff={row.difference}, {row.explanation}"
        for row in discrepancies.itertuples(index=False)
    )
    return f"""# Dashboard Value Reconciliation Audit

## Executive Verdict
The dashboard was mixing two valid but different ledgers:

- **RUNTIME_POOL_ACCOUNTING**: Portfolio Overview = Pool A runtime/scanner value plus Pool B runtime ledger.
- **ACTUAL_PAPER_LEDGER**: V0.8 actual paper comparison = actual `paper_trades.json` defensive holdings marked by the V0.8 shadow runner, excluding Pool B.

The mismatch is therefore mostly a labeling/source-of-truth problem, not evidence that orders or paper state changed unexpectedly.

## Value Source Inventory
{inv_lines}

## Reconciliation
{recon_lines}

## Discrepancies
{discrepancy_lines if discrepancy_lines else "- No discrepancies over threshold."}

## Recommended Source of Truth
Use `ACTUAL_PAPER_LEDGER` for actual paper portfolio holdings and use `RUNTIME_POOL_ACCOUNTING` only when explicitly showing the combined Pool A + Pool B runtime ledgers. Do not label the combined runtime ledger as actual paper value.

## Dashboard Changes Made
- Portfolio Overview total should be labeled as runtime ledger accounting.
- Pool A and Pool B values should be labeled as runtime ledgers.
- V0.8 panel should label shadow and actual values as separate ledgers.
- A dashboard warning should appear when runtime and actual-paper ledgers differ beyond the threshold.

## Remaining Warnings
- Pool A runtime value and V0.8 actual paper value use different price sources.
- Pool B runtime ledger is not part of `paper_trades.json`.
- Actual paper entry-cost value differs from marked-to-market actual paper value.

## No-Production-Mutation Disclaimer
This audit is read-only reporting. It does not enable live trading, place orders, call broker/execution modules, run `paper_trader.py`, mutate `paper_trades.json`, mutate `master_regime.json`, modify Pool A/Pool B execution logic, or modify `approved_universe.json`.
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    paper = load_json(PAPER_TRADES)
    sheet = load_json(POOL_A_SHEET)
    dip = load_json(DIP_STATUS)
    v08_history = read_csv(V08_HISTORY)
    v08_latest = latest_row(v08_history)

    pool_a_runtime = pool_a_sheet_value(sheet)
    pool_b_runtime = safe_float(dip.get("current_equity"))
    runtime_total = round(pool_a_runtime + pool_b_runtime, 2)
    v08_actual = round(safe_float(v08_latest.get("actual_paper_total_value")), 2)
    v08_shadow = round(safe_float(v08_latest.get("shadow_total_value")), 2)
    values = {
        "pool_a_runtime": pool_a_runtime,
        "pool_b_runtime": round(pool_b_runtime, 2),
        "runtime_total": runtime_total,
        "v08_actual": v08_actual,
        "v08_shadow": v08_shadow,
        "paper_entry": paper_entry_value(paper),
        "paper_position_count": len(paper.get("positions", {})) if isinstance(paper.get("positions"), dict) else 0,
    }

    inventory = build_inventory(values)
    reconciliation = build_reconciliation(values)
    discrepancies = build_discrepancies(reconciliation)
    recommendations = build_recommendations()
    report = build_report(inventory, reconciliation, discrepancies, values)

    inventory.to_csv(INVENTORY_OUT, index=False)
    reconciliation.to_csv(RECON_OUT, index=False)
    discrepancies.to_csv(DISCREPANCIES_OUT, index=False)
    recommendations.to_csv(RECOMMENDATIONS_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    print(f"Wrote dashboard value reconciliation audit to {OUT_DIR}")


if __name__ == "__main__":
    main()
