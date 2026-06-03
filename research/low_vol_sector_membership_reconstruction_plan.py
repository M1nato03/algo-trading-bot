"""Low-Vol dated sector membership reconstruction plan.

Research/data-discovery and planning only. This script searches local project
files for dated sector membership evidence and builds a reconstruction plan for
Low-Vol Sector Rotation. It does not rebuild Low-Vol selections, call
broker/execution modules, mutate production JSON state, modify live strategy
logic, or change approved_universe.json.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "sector_rotation_certification"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "LOW_VOL_SECTOR_MEMBERSHIP_RECONSTRUCTION_PLAN.md"

PIT_AUDIT_SUMMARY = OUT_DIR / "low_vol_pit_sector_summary.csv"
PIT_AUDIT_BLOCKERS = OUT_DIR / "low_vol_pit_sector_blocker_update.csv"
DAILY_REBALANCE = REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_rebalance_log.csv"
DAILY_POSITIONS = REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_positions.csv"
SECTOR_TRADES = REPORTS / "sector_rotation" / "sector_rotation_trades.csv"
FUNDAMENTAL_SCORECARD = REPORTS / "fundamental_scorecard" / "fundamental_scorecard_v2.csv"

SOURCE_DISCOVERY_OUT = OUT_DIR / "low_vol_sector_membership_source_discovery.csv"
OPTIONS_OUT = OUT_DIR / "low_vol_sector_membership_reconstruction_options.csv"
DATA_GAP_OUT = OUT_DIR / "low_vol_sector_membership_data_gap_audit.csv"
REBUILD_PLAN_OUT = OUT_DIR / "low_vol_sector_membership_rebuild_plan.csv"
REPORT_OUT = OUT_DIR / "low_vol_sector_membership_reconstruction_report.md"


KEYWORDS = (
    "sector",
    "industry",
    "constituent",
    "membership",
    "universe",
    "nifty",
    "index",
    "sector_map",
    "classification",
    "metadata",
    "approved",
)
IGNORED_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules"}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def read_table_probe(path: Path) -> tuple[int | str, str, str, str]:
    """Return row count, min date, max date, and compact column list for simple local tables."""
    suffix = path.suffix.lower()
    try:
        if suffix == ".csv":
            df = pd.read_csv(path)
        elif suffix == ".parquet":
            df = pd.read_parquet(path)
        elif suffix in {".json"}:
            df = pd.read_json(path)
        else:
            return "", "", "", ""
    except Exception:
        return "READ_ERROR", "", "", ""
    date_cols = [
        col
        for col in df.columns
        if str(col).lower() in {"date", "as_of_date", "effective_date", "rebalance_date", "score_date", "entry_date", "exit_date"}
        or str(col).lower().endswith("_date")
    ]
    min_date = max_date = ""
    if date_cols:
        dates = pd.to_datetime(df[date_cols[0]], errors="coerce").dropna()
        if not dates.empty:
            min_date = dates.min().date().isoformat()
            max_date = dates.max().date().isoformat()
    cols = ",".join(str(col) for col in list(df.columns)[:12])
    return len(df), min_date, max_date, cols


def discover_files() -> list[Path]:
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS]
        current = Path(dirpath)
        for filename in filenames:
            rel = str((current / filename).relative_to(ROOT)).lower()
            if any(keyword in rel for keyword in KEYWORDS):
                files.append(current / filename)
    required = [
        FUNDAMENTAL_SCORECARD,
        SECTOR_TRADES,
        DAILY_REBALANCE,
        DAILY_POSITIONS,
        ROOT / "sector_map.py",
        ROOT / "archive" / "universe_metadata.json",
        ROOT / "approved_universe.json",
    ]
    return sorted(set(files + required), key=lambda p: str(p.relative_to(ROOT)).lower())


def classify_source(path: Path, columns: str) -> tuple[str, str, str]:
    rel = str(path.relative_to(ROOT)).replace("\\", "/").lower()
    name = path.name.lower()
    col_text = columns.lower()
    has_date = any(token in col_text for token in ("date", "year", "effective"))
    has_sector = any(token in col_text for token in ("sector", "industry", "classification"))
    has_symbol = any(token in col_text for token in ("ticker", "symbol", "yf_symbol"))

    if "fundamental_scorecard_v2" in rel or name == "sector_map.py":
        return (
            "STATIC_CURRENT_SECTOR_MAP",
            "MEDIUM",
            "Static/current sector metadata. Useful as a fallback map, not PIT membership proof.",
        )
    if "sector_rotation_certification/low_vol_" in rel:
        return (
            "PARTIAL_DATED_UNIVERSE_ONLY",
            "MEDIUM",
            "Low-Vol audit/certification output. It records dated selections or findings, but it is not an independent PIT sector source.",
        )
    if "low_vol_sector_daily_rebalance_log" in rel or "sector_rotation_trades" in rel or "low_vol_sector_daily_positions" in rel:
        return (
            "PARTIAL_DATED_UNIVERSE_ONLY",
            "MEDIUM",
            "Dated Low-Vol selected symbols/sectors exist as outputs, but they do not prove source sector membership was PIT.",
        )
    if has_date and has_sector and has_symbol and any(token in rel for token in ("history", "snapshot", "constituent", "membership")):
        if "universe_audit/universe_coverage_snapshot" in rel:
            return (
                "SYMBOL_METADATA_ONLY",
                "LOW",
                "Universe coverage snapshot has current symbol metadata and sector labels, but no dated sector membership history.",
            )
        return (
            "DATED_PIT_SECTOR_SOURCE",
            "HIGH",
            "Potential dated symbol-sector membership source; must be manually linked to Low-Vol rebalance dates.",
        )
    if has_date and has_symbol and not has_sector:
        return (
            "PARTIAL_DATED_UNIVERSE_ONLY",
            "MEDIUM",
            "Dated universe/symbol evidence, but no sector classification history.",
        )
    if has_sector and has_symbol and not has_date:
        return (
            "SYMBOL_METADATA_ONLY",
            "LOW",
            "Symbol metadata has sector/industry labels but no dated membership.",
        )
    if any(token in rel for token in ("universe", "approved", "metadata")):
        return (
            "SYMBOL_METADATA_ONLY",
            "LOW",
            "Universe/metadata support file; not enough for dated sector membership.",
        )
    if any(token in rel for token in ("sector", "industry", "classification", "index", "nifty")):
        return (
            "UNKNOWN",
            "LOW",
            "Possibly related by filename, but table structure does not prove PIT sector membership.",
        )
    return ("NOT_USEFUL", "LOW", "Not useful for Low-Vol PIT sector reconstruction.")


def build_source_discovery() -> pd.DataFrame:
    rows = []
    for path in discover_files():
        rows_count, min_date, max_date, columns = read_table_probe(path)
        classification, evidence_quality, note = classify_source(path, str(columns))
        rows.append(
            {
                "file_path": str(path.relative_to(ROOT)),
                "file_type": path.suffix.lower().lstrip(".") or "no_extension",
                "exists": path.exists(),
                "rows": rows_count,
                "min_date": min_date,
                "max_date": max_date,
                "detected_columns": columns,
                "candidate_classification": classification,
                "evidence_quality": evidence_quality,
                "useful_for_low_vol": classification
                in {"DATED_PIT_SECTOR_SOURCE", "PARTIAL_DATED_UNIVERSE_ONLY", "STATIC_CURRENT_SECTOR_MAP", "SYMBOL_METADATA_ONLY"},
                "notes": note,
            }
        )
    return pd.DataFrame(rows)


def build_gap_audit(discovery: pd.DataFrame) -> pd.DataFrame:
    dated_pit_count = int(discovery["candidate_classification"].eq("DATED_PIT_SECTOR_SOURCE").sum()) if not discovery.empty else 0
    partial_count = int(discovery["candidate_classification"].eq("PARTIAL_DATED_UNIVERSE_ONLY").sum()) if not discovery.empty else 0
    static_count = int(discovery["candidate_classification"].eq("STATIC_CURRENT_SECTOR_MAP").sum()) if not discovery.empty else 0
    gaps = [
        (
            "dated_symbol_to_sector_membership",
            "MISSING" if dated_pit_count == 0 else "PARTIAL",
            f"dated_pit_sector_sources_found={dated_pit_count}",
            "Required to clear PIT sector blocker.",
        ),
        (
            "rebalance_date_constituent_list",
            "PARTIAL" if partial_count > 0 else "MISSING",
            f"partial_dated_low_vol_outputs_found={partial_count}",
            "Low-Vol selected symbols are dated outputs, but source membership is not proven.",
        ),
        (
            "sector_classification_history",
            "MISSING" if dated_pit_count == 0 else "PARTIAL",
            "No linked sector classification history found for every rebalance date.",
            "Required for promotion-path rebuild.",
        ),
        (
            "symbol_lifecycle_delisting_information",
            "MISSING",
            "No local lifecycle/delisting map is linked to Low-Vol selected constituents.",
            "Required to reduce survivorship/data-bias risk.",
        ),
        (
            "corporate_action_consistency",
            "PARTIAL",
            "Prior Low-Vol audit keeps corporate-action/data guard as WATCH_BLOCKER.",
            "Needs symbol-level guard before promotion.",
        ),
        (
            "sector_index_membership_history",
            "MISSING",
            "No sector index constituent history is linked to Low-Vol sector definitions.",
            "Useful if sector baskets depend on index membership.",
        ),
        (
            "static_current_sector_map_available",
            "AVAILABLE" if static_count > 0 else "MISSING",
            f"static_current_sector_maps_found={static_count}",
            "Useful for research-only hybrid sensitivity, not enough for promotion.",
        ),
    ]
    return pd.DataFrame(
        [
            {
                "data_gap": gap,
                "status": status,
                "evidence": evidence,
                "promotion_impact": impact,
            }
            for gap, status, evidence, impact in gaps
        ]
    )


def build_options(discovery: pd.DataFrame) -> pd.DataFrame:
    dated_pit_count = int(discovery["candidate_classification"].eq("DATED_PIT_SECTOR_SOURCE").sum()) if not discovery.empty else 0
    partial_count = int(discovery["candidate_classification"].eq("PARTIAL_DATED_UNIVERSE_ONLY").sum()) if not discovery.empty else 0
    return pd.DataFrame(
        [
            {
                "option_id": "A",
                "option": "Local PIT reconstruction from existing dated snapshots",
                "local_evidence_status": "NOT_READY" if dated_pit_count == 0 else "POSSIBLE",
                "effort": "MEDIUM" if dated_pit_count else "LOW_TO_ASSESS_HIGH_TO_COMPLETE",
                "expected_bias_reduction": "HIGH if true dated sector snapshots exist; currently unproven.",
                "implementation_risk": "HIGH",
                "enough_for_promotion_path": dated_pit_count > 0,
                "enough_for_research_only_improvement": dated_pit_count > 0,
                "notes": f"dated_pit_sector_sources_found={dated_pit_count}",
            },
            {
                "option_id": "B",
                "option": "Hybrid reconstruction using current sector map + dated universe snapshots",
                "local_evidence_status": "PARTIAL_POSSIBLE" if partial_count > 0 else "NOT_READY",
                "effort": "MEDIUM",
                "expected_bias_reduction": "MEDIUM for universe bias; LOW for sector classification bias.",
                "implementation_risk": "MEDIUM",
                "enough_for_promotion_path": False,
                "enough_for_research_only_improvement": partial_count > 0,
                "notes": "Can produce sensitivity labels, not PIT sector proof.",
            },
            {
                "option_id": "C",
                "option": "Manual sector membership archive",
                "local_evidence_status": "BUILD_REQUIRED",
                "effort": "HIGH",
                "expected_bias_reduction": "HIGH if dates and sources are recorded.",
                "implementation_risk": "MEDIUM",
                "enough_for_promotion_path": True,
                "enough_for_research_only_improvement": True,
                "notes": "Requires human-curated dated membership with audit trail.",
            },
            {
                "option_id": "D",
                "option": "External data vendor / NSE/BSE/index provider",
                "local_evidence_status": "RECOMMENDED_IF_LOCAL_PIT_ABSENT",
                "effort": "MEDIUM_TO_HIGH",
                "expected_bias_reduction": "HIGH",
                "implementation_risk": "LOW_TO_MEDIUM",
                "enough_for_promotion_path": True,
                "enough_for_research_only_improvement": True,
                "notes": "Best route if local dated sector membership is unavailable.",
            },
            {
                "option_id": "E",
                "option": "Keep Low-Vol research-only permanently",
                "local_evidence_status": "ALWAYS_AVAILABLE",
                "effort": "LOW",
                "expected_bias_reduction": "NONE",
                "implementation_risk": "LOW",
                "enough_for_promotion_path": False,
                "enough_for_research_only_improvement": False,
                "notes": "Accepts Low-Vol as research baseline satellite only.",
            },
        ]
    )


def decide(discovery: pd.DataFrame) -> str:
    dated_pit_count = int(discovery["candidate_classification"].eq("DATED_PIT_SECTOR_SOURCE").sum()) if not discovery.empty else 0
    partial_count = int(discovery["candidate_classification"].eq("PARTIAL_DATED_UNIVERSE_ONLY").sum()) if not discovery.empty else 0
    if dated_pit_count > 0:
        return "LOCAL_REBUILD_READY"
    if partial_count > 0:
        return "PARTIAL_REBUILD_POSSIBLE"
    return "EXTERNAL_DATA_REQUIRED"


def build_rebuild_plan(decision: str) -> pd.DataFrame:
    if decision == "LOCAL_REBUILD_READY":
        rows = [
            ("P0", "Validate local dated PIT sector source", "Confirm source dates, symbol keys, sector taxonomy, and coverage.", "ready_to_validate"),
            ("P0", "Create research/low_vol_sector_membership_rebuild.py", "Rebuild selections with dated sector membership labels.", "ready_after_validation"),
            ("P0", "Compare old vs PIT membership selections", "Quantify return, DD, sector and constituent changes.", "pending"),
            ("P1", "Rerun v0.8 research-only sensitivity", "Only after PIT rebuild outputs exist; do not change live logic.", "pending"),
        ]
    elif decision == "PARTIAL_REBUILD_POSSIBLE":
        rows = [
            ("P0", "Do not rebuild promotion selections yet", "Local evidence is partial: dated Low-Vol outputs exist, but PIT sector source is absent.", "blocked_for_promotion"),
            ("P0", "Build hybrid sensitivity design", "Use dated selected constituents/current sector map only as research sensitivity, labeled non-PIT.", "optional_research_only"),
            ("P0", "Source historical sector membership data", "Find vendor/index/NSE/BSE or curated dated sector classifications.", "required"),
            ("P1", "Create low_vol_sector_membership_rebuild.py after source approval", "Only after true dated sector membership evidence is acquired.", "waiting_on_data"),
        ]
    else:
        rows = [
            ("P0", "Do not rebuild Low-Vol selections", "No sufficient local PIT sector source was found.", "blocked"),
            ("P0", "Keep Low-Vol WATCH_WITH_PIT_SECTOR_WARNINGS", "Preserve research-only governance scope.", "active_governance"),
            ("P0", "Acquire historical sector membership data", "External vendor/NSE/BSE/index provider or manually curated dated archive required.", "required"),
            ("P1", "Define sector taxonomy compatibility", "Map current sector names to historical vendor taxonomy before rebuild.", "pending"),
            ("P1", "Create low_vol_sector_membership_rebuild.py after data acquisition", "Rebuild only after dated membership proof exists.", "waiting_on_data"),
        ]
    return pd.DataFrame(
        [
            {"priority": priority, "task": task, "purpose": purpose, "status": status}
            for priority, task, purpose, status in rows
        ]
    )


def md_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("") if max_rows else df.fillna("")
    cols = list(view.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in cols) + " |")
    return "\n".join(lines)


def build_report(discovery: pd.DataFrame, gaps: pd.DataFrame, options: pd.DataFrame, plan: pd.DataFrame, decision: str) -> str:
    dated = int(discovery["candidate_classification"].eq("DATED_PIT_SECTOR_SOURCE").sum()) if not discovery.empty else 0
    partial = int(discovery["candidate_classification"].eq("PARTIAL_DATED_UNIVERSE_ONLY").sum()) if not discovery.empty else 0
    static = int(discovery["candidate_classification"].eq("STATIC_CURRENT_SECTOR_MAP").sum()) if not discovery.empty else 0
    local_exists = dated > 0
    return "\n".join(
        [
            "# Low-Vol Sector Membership Reconstruction Plan",
            "",
            "## Executive Verdict",
            "",
            f"Reconstruction decision: **{decision}**.",
            f"Local dated PIT sector data exists: **{local_exists}**.",
            f"Detected source counts: dated PIT sector={dated}, partial dated universe/outputs={partial}, static current sector map={static}.",
            "",
            "Low-Vol should remain `WATCH_WITH_PIT_SECTOR_WARNINGS`. Do not rebuild selections or rerun v0.8 with changed Low-Vol baskets until true dated sector membership data is acquired and approved.",
            "",
            "## Discovered Data Sources",
            "",
            md_table(discovery, 50),
            "",
            "## Data Gaps",
            "",
            md_table(gaps),
            "",
            "## Reconstruction Options",
            "",
            md_table(options),
            "",
            "## Recommended Rebuild Plan",
            "",
            md_table(plan),
            "",
            "## Recommended Path",
            "",
            "Use local files only for research-only sensitivity unless a true `DATED_PIT_SECTOR_SOURCE` is found. For promotion-path work, source historical sector membership from an external data vendor, index provider archive, NSE/BSE data, or a manually curated dated archive with source notes.",
            "",
            "## Exact Next Task",
            "",
            "Source historical symbol-to-sector membership data for 2020-12-31 through 2026-04-30 and define a sector taxonomy compatibility map before creating `research/low_vol_sector_membership_rebuild.py`.",
            "",
            "## No-Production-Mutation Disclaimer",
            "",
            "No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no `paper_trades.json`, `master_regime.json`, Pool A/Pool B/Low-Vol live execution logic, or `approved_universe.json` was modified.",
            "",
        ]
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    discovery = build_source_discovery()
    gaps = build_gap_audit(discovery)
    options = build_options(discovery)
    decision = decide(discovery)
    plan = build_rebuild_plan(decision)
    report = build_report(discovery, gaps, options, plan, decision)

    discovery.to_csv(SOURCE_DISCOVERY_OUT, index=False)
    options.to_csv(OPTIONS_OUT, index=False)
    gaps.to_csv(DATA_GAP_OUT, index=False)
    plan.to_csv(REBUILD_PLAN_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(report, encoding="utf-8")
    print(pd.DataFrame([{"decision": decision, "dated_pit_sources": int(discovery["candidate_classification"].eq("DATED_PIT_SECTOR_SOURCE").sum())}]).to_string(index=False))


if __name__ == "__main__":
    main()
