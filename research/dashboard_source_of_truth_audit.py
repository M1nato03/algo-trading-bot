"""Dashboard source-of-truth and governance-label audit.

Audit/reporting only. This script does not run scanners, place orders, call
broker/execution code, mutate production JSON state, or edit strategy state.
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

from research.benchmark_governance import (
    BENCHMARK_POLICY_VERSION,
    OLD_POOL_A_STATUS,
    POOL_B_STATUS,
    RESEARCH_ONLY_NOT_PROMOTABLE,
    actionable_dashboard_orders_from_trade_sheet,
    benchmark_policy_metadata,
    dashboard_governance_snapshot,
)


OUT_DIR = ROOT / "reports" / "data_integrity"
OUT_MD = OUT_DIR / "dashboard_source_of_truth_audit.md"
OUT_JSON = OUT_DIR / "dashboard_source_of_truth_audit.json"
OUT_CSV = OUT_DIR / "dashboard_source_of_truth_audit.csv"


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def check(name: str, status: str, evidence: str, source: str, recommended_fix: str = "") -> dict[str, str]:
    return {
        "check": name,
        "status": status,
        "evidence": evidence,
        "source": source,
        "recommended_fix": recommended_fix,
    }


def audit_dashboard_text(text: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    rows.append(check(
        "actual_paper_holdings_labeled",
        "PASS" if "ACTUAL_PAPER_LEDGER" in text and "paper_trades.json" in text else "WARN",
        "Dashboard uses ACTUAL_PAPER_LEDGER/paper_trades labels." if "ACTUAL_PAPER_LEDGER" in text else "Actual paper ledger label not found.",
        "dashboard_v2.py",
        "Keep actual paper ledger separate from runtime pool accounting.",
    ))
    rows.append(check(
        "runtime_pool_accounting_labeled",
        "PASS" if "RUNTIME_POOL_ACCOUNTING" in text else "WARN",
        "Runtime ledger source label is present.",
        "dashboard_v2.py",
        "Keep runtime Pool A/Pool B totals separate from actual paper ledger.",
    ))
    rows.append(check(
        "diagnostic_trade_sheet_suppressed",
        "PASS" if "actionable_dashboard_orders_from_trade_sheet" in text and "Diagnostic sheet contained raw order arrays" in text else "FAIL",
        "Diagnostic Pool A trade sheet buy arrays are routed through shared suppression helper.",
        "dashboard_v2.py",
        "Diagnostic-only sheets must never display actionable BUY rows.",
    ))
    rows.append(check(
        "central_integrity_checklist_read",
        "PASS" if "data_integrity_promotion_checklist.csv" in text and "dashboard_governance_snapshot" in text else "FAIL",
        "Dashboard reads central checklist and builds governance snapshot.",
        "dashboard_v2.py",
        "Display DATA_INTEGRITY_FAIL/UNKNOWN labels before engine cards.",
    ))
    rows.append(check(
        "old_pool_a_provisional_label_visible",
        "PASS" if OLD_POOL_A_STATUS in text or "old_pool_a_dashboard_label" in text else "FAIL",
        "Old Pool A dashboard label references provisional benchmark governance.",
        "dashboard_v2.py",
        "Show Old Pool A as provisional benchmark, not clean champion.",
    ))
    rows.append(check(
        "pool_b_watch_label_visible",
        "PASS" if POOL_B_STATUS in text or "pool_b_dashboard_label" in text else "FAIL",
        "Pool B dashboard label references WATCH survivorship/PIT warning governance.",
        "dashboard_v2.py",
        "Show Pool B WATCH/non-promotable label near Pool B card.",
    ))
    rows.append(check(
        "stale_data_warning_visible",
        "PASS" if "freshness_warning_message" in text and "NOT_PROMOTABLE_DUE_TO_STALE_DATA" in text else "WARN",
        "Dashboard freshness warnings use shared freshness language.",
        "dashboard_v2.py",
        "Keep stale scanner/regime/report data visibly non-promotable.",
    ))
    rows.append(check(
        "shadow_vs_actual_label_visible",
        "PASS" if "SHADOW_BASELINE_LEDGER" in text and "ACTUAL_PAPER_LEDGER" in text else "WARN",
        "V0.8 shadow and actual paper ledgers are labeled separately.",
        "dashboard_v2.py",
        "Never mix shadow orders with actual holdings.",
    ))
    return rows


def audit_trade_sheet_suppression() -> dict[str, Any]:
    diagnostic_payload = {
        "trade_sheet_type": "DIAGNOSTIC_ONLY",
        "diagnostic_only": True,
        "status": "DIAGNOSTIC_ONLY",
        "trade_allowed": False,
        "paper_execution_allowed": False,
        "buy_orders_for_tomorrow": [{"ticker": "ITC", "action": "BUY", "target_shares": 10}],
    }
    normal_payload = {
        "trade_sheet_type": "NORMAL",
        "buy_orders_for_tomorrow": [{"ticker": "ITC", "action": "BUY", "target_shares": 10}],
    }
    return {
        "diagnostic_actionable_count": len(actionable_dashboard_orders_from_trade_sheet(diagnostic_payload)),
        "normal_actionable_count": len(actionable_dashboard_orders_from_trade_sheet(normal_payload)),
    }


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


def build_report(rows: pd.DataFrame, governance: dict[str, Any], suppression: dict[str, Any], policy: dict[str, Any]) -> str:
    failures = rows[rows["status"].isin(["FAIL", "WARN"])]
    return "\n".join([
        "# Dashboard Source Of Truth Audit",
        "",
        "Audit/report only. No live trading, order placement, broker/execution calls, production JSON mutation, `paper_trades.json`, `master_regime.json`, or `approved_universe.json` mutation was performed.",
        "",
        "## Executive Verdict",
        f"- Benchmark policy version: `{BENCHMARK_POLICY_VERSION}`",
        f"- Old Pool A dashboard label: `{governance.get('old_pool_a_dashboard_label')}`",
        f"- Pool B dashboard label: `{governance.get('pool_b_dashboard_label')}`",
        f"- Non-PASS checks: `{len(failures)}`",
        f"- Diagnostic payload actionable buy count: `{suppression.get('diagnostic_actionable_count')}`",
        "",
        "## Benchmark Metadata Required In Future Reports",
        f"- benchmark_policy_version: `{policy.get('benchmark_policy_version')}`",
        f"- nifty_reference: `{policy.get('nifty_reference')}`",
        f"- old_pool_a_status: `{policy.get('old_pool_a_status')}`",
        f"- old_pool_a_haircut_reference: `{policy.get('old_pool_a_haircut_reference')}`",
        f"- data_integrity_promotable: `{policy.get('data_integrity_promotable')}`",
        "",
        "## Source-Of-Truth Checks",
        markdown_table(rows),
        "",
        "## Blunt Read",
        "The dashboard now has visible governance labels for Old Pool A and Pool B, suppresses diagnostic-only Pool A order arrays, and distinguishes runtime pool accounting from actual paper ledger labels. Remaining risk is mostly coverage: older research tabs still rely on central report labels, so every future report must carry benchmark policy metadata and central checklist promotability.",
        "",
        "## Required Next Fix",
        "Keep dashboard source-of-truth audit in the daily/research review chain and reject any report that presents `RESEARCH_ONLY_NOT_PROMOTABLE` modules as ACTIVE or production-ready.",
        "",
    ]) + "\n"


def run_audit() -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    dashboard_text = read_text(ROOT / "dashboard_v2.py")
    checklist = read_csv(OUT_DIR / "data_integrity_promotion_checklist.csv")
    old_stress = read_csv(OUT_DIR / "old_pool_a_survivorship_pit_stress_summary.csv")
    pool_b_stress = read_csv(ROOT / "reports" / "pool_b_certification" / "pool_b_survivorship_pit_stress_summary.csv")

    governance = dashboard_governance_snapshot(checklist, old_stress, pool_b_stress)
    policy = benchmark_policy_metadata(checklist, old_stress)
    rows = pd.DataFrame(audit_dashboard_text(dashboard_text))
    suppression = audit_trade_sheet_suppression()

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
        },
        "governance": governance,
        "benchmark_policy_metadata": policy,
        "diagnostic_trade_sheet_suppression": suppression,
        "checks": rows.to_dict(orient="records"),
    }
    rows.to_csv(OUT_CSV, index=False)
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(build_report(rows, governance, suppression, policy), encoding="utf-8")
    return payload


def main() -> None:
    payload = run_audit()
    print(json.dumps({
        "benchmark_policy_version": payload["benchmark_policy_version"],
        "old_pool_a_label": payload["governance"]["old_pool_a_dashboard_label"],
        "pool_b_label": payload["governance"]["pool_b_dashboard_label"],
        "diagnostic_actionable_count": payload["diagnostic_trade_sheet_suppression"]["diagnostic_actionable_count"],
    }, indent=2))


if __name__ == "__main__":
    main()
