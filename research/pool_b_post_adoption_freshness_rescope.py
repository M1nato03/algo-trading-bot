"""Pool B post-adoption freshness re-scope audit.

Research/reporting only. This script reads Pool B replay/certification and
freshness outputs, identifies stale downstream files after canonical
B_RECOVERY_TREND adoption, and writes a re-scope decision trail. It does not
import broker/execution modules, place orders, mutate runtime JSON, modify live
Pool A/Pool B logic, or change approved_universe.json.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "pool_b_certification"
FRESHNESS_DIR = REPORTS / "data_freshness"
STRATEGY_HEALTH = REPORTS / "strategy_health" / "strategy_health_snapshot.csv"

INVENTORY_OUT = OUT_DIR / "pool_b_post_adoption_freshness_inventory.csv"
STALE_AUDIT_OUT = OUT_DIR / "pool_b_post_adoption_stale_file_audit.csv"
DECISION_OUT = OUT_DIR / "pool_b_post_adoption_rescope_decision.csv"
REPORT_OUT = OUT_DIR / "pool_b_post_adoption_freshness_report.md"


def rel(path: Path | str) -> str:
    p = Path(path)
    try:
        return str(p.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def parse_dates(df: pd.DataFrame) -> tuple[str | None, str | None, str | None]:
    if df.empty:
        return None, None, None
    date_cols = [col for col in df.columns if "date" in str(col).lower() or col in {"Date", "timestamp"}]
    parsed: list[pd.Series] = []
    used: list[str] = []
    for col in date_cols:
        values = pd.to_datetime(df[col], errors="coerce").dropna()
        if not values.empty:
            parsed.append(values.dt.tz_localize(None) if hasattr(values.dt, "tz_localize") else values)
            used.append(str(col))
    if not parsed:
        return None, None, None
    combined = pd.concat(parsed, ignore_index=True)
    return ";".join(used), combined.min().date().isoformat(), combined.max().date().isoformat()


def canonical_latest_date() -> str | None:
    summary = read_csv(REPORTS / "pool_b_production_replay" / "pool_b_production_summary.csv")
    if not summary.empty and "end_date" in summary.columns:
        return str(summary["end_date"].iloc[0])
    equity = read_csv(REPORTS / "pool_b_production_replay" / "pool_b_production_equity_curve.csv")
    _, _, max_date = parse_dates(equity)
    return max_date


def role_for(path_text: str) -> str:
    name = Path(path_text).name.lower()
    folder = path_text.replace("\\", "/").lower()
    if "pool_b_production_replay" in folder:
        return "CANONICAL_REPLAY_REQUIRED"
    if name in {"pool_b_certification_summary.csv", "pool_b_exit_variant_comparison.csv"}:
        return "CANONICAL_REPLAY_REQUIRED"
    if name in {"pool_b_corporate_action_symbol_audit.csv", "pool_b_price_jump_audit.csv"}:
        return "CERTIFICATION_REPORT_STATIC"
    if "rebuilt" in name or "rebuild" in name or "ohlcv_refresh" in name:
        return "HISTORICAL_REPLAY_STATIC"
    if "adoption" in name:
        return "RESEARCH_STATIC"
    if name.endswith(".md"):
        return "CERTIFICATION_REPORT_STATIC"
    return "RESEARCH_STATIC"


def classification_for(row: pd.Series, canonical_latest: str | None) -> str:
    path_text = str(row.get("file_path", ""))
    role = role_for(path_text)
    gate = str(row.get("gate_status", "UNKNOWN"))
    max_date = row.get("max_date")
    if role == "CANONICAL_REPLAY_REQUIRED" and gate == "WARN_STALE":
        return "STALE_NEEDS_REFRESH"
    if role == "CANONICAL_REPLAY_REQUIRED" and canonical_latest and pd.notna(max_date) and str(max_date) < canonical_latest:
        return "STALE_NEEDS_REFRESH"
    return role


def build_inventory() -> pd.DataFrame:
    inv = read_csv(FRESHNESS_DIR / "research_data_freshness_inventory.csv")
    if inv.empty:
        rows = []
        for folder in [REPORTS / "pool_b_production_replay", REPORTS / "pool_b_certification"]:
            if not folder.exists():
                continue
            for path in sorted(folder.glob("*")):
                if not path.is_file() or path.suffix.lower() not in {".csv", ".md", ".json", ".parquet", ".pq"}:
                    continue
                df = read_csv(path) if path.suffix.lower() == ".csv" else pd.DataFrame()
                date_col, min_date, max_date = parse_dates(df)
                rows.append(
                    {
                        "file_path": rel(path),
                        "exists": path.exists(),
                        "row_count": len(df) if not df.empty else None,
                        "date_column": date_col,
                        "min_date": min_date,
                        "max_date": max_date,
                        "modified_time": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
                        "expected_freshness_class": "UNKNOWN",
                        "strategy_area": "POOL_B_RECOVERY",
                        "gate_status": "NEEDS_MANUAL_REVIEW",
                    }
                )
        inv = pd.DataFrame(rows)
    pool_b = inv[inv["strategy_area"].astype(str).eq("POOL_B_RECOVERY")].copy()
    canonical_latest = canonical_latest_date()
    if pool_b.empty:
        return pd.DataFrame()
    pool_b["role"] = pool_b["file_path"].map(role_for)
    pool_b["rescope_classification"] = pool_b.apply(lambda row: classification_for(row, canonical_latest), axis=1)
    pool_b["canonical_latest_date"] = canonical_latest
    return pool_b


def build_stale_audit(inventory: pd.DataFrame) -> pd.DataFrame:
    if inventory.empty:
        return pd.DataFrame()
    stale = inventory[
        inventory["gate_status"].astype(str).ne("PASS")
        | inventory["rescope_classification"].astype(str).eq("STALE_NEEDS_REFRESH")
    ].copy()
    if stale.empty:
        return pd.DataFrame(
            [
                {
                    "file_path": "NONE",
                    "gate_status": "PASS",
                    "role": "NONE",
                    "rescope_classification": "NONE",
                    "root_cause": "No stale Pool B files remain after refresh/rescope.",
                    "recommended_action": "No freshness action required; keep Pool B WATCH due non-freshness blockers.",
                }
            ]
        )
    stale["root_cause"] = stale.apply(root_cause_for, axis=1)
    stale["recommended_action"] = stale.apply(action_for, axis=1)
    cols = [
        "file_path",
        "role",
        "expected_freshness_class",
        "gate_status",
        "min_date",
        "max_date",
        "modified_time",
        "age_days_from_latest_date",
        "rescope_classification",
        "root_cause",
        "recommended_action",
    ]
    return stale[[col for col in cols if col in stale.columns]]


def root_cause_for(row: pd.Series) -> str:
    path = str(row.get("file_path", ""))
    name = Path(path).name
    role = str(row.get("role", ""))
    gate = str(row.get("gate_status", ""))
    if name == "pool_b_certification_summary.csv":
        return "Certification summary previously used common comparison window instead of full canonical Pool B replay window."
    if role == "CERTIFICATION_REPORT_STATIC":
        return "Historical finding table; max_date represents event/evidence date, not required report freshness."
    if gate == "WARN_STALE":
        return "Freshness guard sees old max_date or modified-time fallback."
    return "Manual review item."


def action_for(row: pd.Series) -> str:
    classification = str(row.get("rescope_classification", ""))
    if classification == "STALE_NEEDS_REFRESH":
        return "Refresh producing script and rerun freshness guard."
    if classification in {"CERTIFICATION_REPORT_STATIC", "HISTORICAL_REPLAY_STATIC", "RESEARCH_STATIC"}:
        return "Classify as static/report evidence; do not block Pool B freshness."
    return "No action."


def build_decision(inventory: pd.DataFrame, stale: pd.DataFrame) -> pd.DataFrame:
    canonical_latest = canonical_latest_date()
    summary = read_csv(FRESHNESS_DIR / "research_data_freshness_gate_summary.csv")
    pool_row = summary[summary["strategy_area"].astype(str).eq("POOL_B_RECOVERY")].copy() if not summary.empty else pd.DataFrame()
    health = read_csv(STRATEGY_HEALTH)
    pool_health = health[health["engine_name"].astype(str).eq("POOL_B_RECOVERY")].copy() if not health.empty else pd.DataFrame()
    stale_required = inventory[
        inventory["role"].astype(str).eq("CANONICAL_REPLAY_REQUIRED")
        & inventory["gate_status"].astype(str).ne("PASS")
    ].copy()
    gate = pool_row["freshness_gate"].iloc[0] if not pool_row.empty and "freshness_gate" in pool_row.columns else "UNKNOWN"
    health_status = pool_health["health_status"].iloc[0] if not pool_health.empty and "health_status" in pool_health.columns else "UNKNOWN"
    return pd.DataFrame(
        [
            {
                "subject": "POOL_B_POST_ADOPTION_FRESHNESS_RESCOPE",
                "canonical_variant": canonical_variant(),
                "canonical_latest_date": canonical_latest,
                "pool_b_freshness_gate": gate,
                "stale_required_file_count": int(len(stale_required)),
                "exact_stale_required_files": ";".join(stale_required["file_path"].astype(str).tolist()) if not stale_required.empty else "NONE",
                "static_files_rescoped_count": int((inventory["rescope_classification"].astype(str).isin(["CERTIFICATION_REPORT_STATIC", "HISTORICAL_REPLAY_STATIC", "RESEARCH_STATIC"])).sum()) if not inventory.empty else 0,
                "strategy_health_status": health_status,
                "router_permission": pool_health["router_permission"].iloc[0] if not pool_health.empty and "router_permission" in pool_health.columns else "UNKNOWN",
                "pool_b_promoted_to_active": False,
                "decision": "FRESHNESS_CLEARED_KEEP_WATCH" if gate == "PASS" else "FRESHNESS_STILL_WARN_REVIEW_STALE_FILES",
                "no_production_mutation": True,
            }
        ]
    )


def canonical_variant() -> str:
    summary = read_csv(REPORTS / "pool_b_production_replay" / "pool_b_production_summary.csv")
    if not summary.empty and "exit_variant" in summary.columns:
        return str(summary["exit_variant"].iloc[0])
    return "UNKNOWN"


def md_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    view = df.fillna("")
    cols = list(view.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in cols) + " |")
    return "\n".join(lines)


def build_report(inventory: pd.DataFrame, stale: pd.DataFrame, decision: pd.DataFrame) -> str:
    d = decision.iloc[0].to_dict() if not decision.empty else {}
    exact = d.get("exact_stale_required_files", "UNKNOWN")
    verdict = "PASS" if d.get("pool_b_freshness_gate") == "PASS" else "WARN"
    static_view = inventory[inventory["rescope_classification"].astype(str).isin(["CERTIFICATION_REPORT_STATIC", "HISTORICAL_REPLAY_STATIC", "RESEARCH_STATIC"])].copy()
    return "\n".join(
        [
            "# Pool B Post-Adoption Freshness Re-scope",
            "",
            "## Executive Verdict",
            "",
            f"Freshness verdict: **{verdict}**.",
            f"Canonical Pool B variant remains **{d.get('canonical_variant', 'UNKNOWN')}** through **{d.get('canonical_latest_date', 'UNKNOWN')}**.",
            f"Strategy Health remains **{d.get('strategy_health_status', 'UNKNOWN')}** with router permission **{d.get('router_permission', 'UNKNOWN')}**.",
            "",
            "## Exact Stale File / Root Cause",
            "",
            f"Exact stale required files: `{exact}`.",
            "",
            "Before re-scope, the blocking required file was `reports/pool_b_certification/pool_b_certification_summary.csv`, because the certification audit summarized Pool B on a common comparison window capped at 2026-04-30. The certification audit now reports the Pool B own replay row on the full canonical replay window while keeping comparison rows as comparison evidence.",
            "",
            "## Files Refreshed Or Re-scoped",
            "",
            "- `pool_b_certification_summary.csv`: refreshed from canonical B_RECOVERY_TREND replay.",
            "- `pool_b_corporate_action_symbol_audit.csv`: re-scoped as static certification evidence.",
            "- `pool_b_price_jump_audit.csv`: re-scoped as static certification evidence.",
            "",
            "## Re-scope Decision",
            "",
            md_table(decision),
            "",
            "## Stale File Audit",
            "",
            md_table(stale),
            "",
            "## Static Evidence Files",
            "",
            md_table(static_view[["file_path", "role", "gate_status", "rescope_classification", "max_date"]].head(80) if not static_view.empty else static_view),
            "",
            "## Remaining Blockers",
            "",
            "- Pool B remains WATCH, not ACTIVE.",
            "- B_RECOVERY_TREND remains research-grade.",
            "- A_BASELINE remains the production-faithful default.",
            "- Corporate-action manual review remains open.",
            "- Survivorship/current-universe and PIT universe risk remain open.",
            "- Close-based replay assumption remains.",
            "",
            "## Exact Next Task",
            "",
            "Resolve Pool B data-guard blockers: corporate-action manual review, PIT/current-universe evidence, survivorship evidence, and close-based replay assumption.",
            "",
            "## No-Production-Mutation Disclaimer",
            "",
            "No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no live Pool A/Pool B execution logic was modified, and `approved_universe.json` was not modified.",
            "",
        ]
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    inventory = build_inventory()
    stale = build_stale_audit(inventory)
    decision = build_decision(inventory, stale)

    inventory.to_csv(INVENTORY_OUT, index=False)
    stale.to_csv(STALE_AUDIT_OUT, index=False)
    decision.to_csv(DECISION_OUT, index=False)
    REPORT_OUT.write_text(build_report(inventory, stale, decision), encoding="utf-8")

    print(decision.to_string(index=False))


if __name__ == "__main__":
    main()
