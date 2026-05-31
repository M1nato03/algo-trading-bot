"""Centralized research data freshness rollout.

Research/reporting guard only. This script inventories major research outputs
and input caches, writes freshness diagnostics under reports/data_freshness/,
and does not import broker/execution modules, place orders, mutate production
JSON state, modify Pool A/Pool B execution, or change approved_universe.json.
"""

from __future__ import annotations

import json
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from data_freshness_guard import (
    DATA_MISSING,
    DATA_STALE,
    FRESH,
    MISSING,
    NEEDS_MARKET_CALENDAR,
    NOT_PROMOTABLE_DUE_TO_STALE_DATA,
    PROMOTION_BLOCKED_STALE_DATA,
    REPORT_ONLY_NOT_PROMOTABLE,
    STALE,
    UNKNOWN,
    not_promotable_label,
    standard_freshness_result,
)


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "data_freshness"
TODAY = pd.Timestamp.now().normalize()

SCAN_DIRS = [
    REPORTS / "full_system_replay",
    REPORTS / "hmm_regime",
    REPORTS / "pool_a_champion_adapter",
    REPORTS / "pool_b_production_replay",
    REPORTS / "pool_b_certification",
    REPORTS / "sector_rotation",
    REPORTS / "sector_rotation_daily",
    REPORTS / "sector_rotation_rebalance",
    REPORTS / "strategy_health",
    REPORTS / "turnover_cost",
    ROOT / "data",
    ROOT / "data_cache",
    ROOT / "extended_data_cache",
]

EXTRA_FILES = [
    ROOT / "archive" / "raw_nifty500_cache.csv",
    ROOT / "archive" / "nifty50_master_history.parquet",
]

EXTENSIONS = {".csv", ".json", ".parquet", ".pq", ".md"}

FRESHNESS_LIMITS = {
    "DAILY_MARKET_DATA": 5,
    "WEEKLY_RESEARCH": 14,
    "MONTHLY_REBALANCE": 45,
}

STATIC_FRESHNESS_CLASSES = {
    "STATIC_DESIGN_DOC",
    "HISTORICAL_BACKTEST_ARCHIVE",
    "HISTORICAL_REPLAY_STATIC",
    "RESEARCH_STATIC",
    "CERTIFICATION_REPORT_STATIC",
}

DATE_COLUMN_HINTS = [
    "date",
    "Date",
    "entry_date",
    "exit_date",
    "actual_exit_date",
    "planned_exit_date",
    "score_date",
    "rebalance_date",
    "created_at",
    "updated_at",
    "LastWriteTime",
]

REQUIRED_BY_STRATEGY = {
    "OLD_POOL_A_CHAMPION": [
        REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv",
        REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv",
        REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_summary.csv",
    ],
    "POOL_B_RECOVERY": [
        REPORTS / "pool_b_production_replay" / "pool_b_production_equity_curve.csv",
        REPORTS / "pool_b_production_replay" / "pool_b_production_trades.csv",
        REPORTS / "pool_b_certification" / "pool_b_certification_summary.csv",
        REPORTS / "pool_b_certification" / "pool_b_exit_variant_comparison.csv",
    ],
    "LOW_VOL_SECTOR_ROTATION": [
        REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_equity_curve.csv",
        REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_rebalance_log.csv",
        REPORTS / "sector_rotation_rebalance" / "low_vol_rebalance_summary.csv",
        REPORTS / "sector_rotation_rebalance" / "low_vol_rebalance_turnover.csv",
    ],
    "HMM_REGIME_DETECTOR": [
        REPORTS / "hmm_regime" / "hmm_regime_states.csv",
        REPORTS / "hmm_regime" / "hmm_regime_features.csv",
        REPORTS / "hmm_regime" / "hmm_bull_tuning_candidate_scorecard.csv",
        REPORTS / "hmm_regime" / "hmm_bull_tuning_robustness_summary.csv",
    ],
    "FULL_SYSTEM_V0_7": [
        REPORTS / "full_system_replay" / "full_system_v0_7_equity_curve.csv",
        REPORTS / "full_system_replay" / "full_system_v0_7_state_allocation.csv",
        REPORTS / "full_system_replay" / "full_system_v0_7_summary.csv",
        REPORTS / "full_system_replay" / "full_system_v0_7_sanity_checks.csv",
    ],
    "FULL_SYSTEM_V0_8": [
        REPORTS / "full_system_replay" / "full_system_v0_8_equity_curve.csv",
        REPORTS / "full_system_replay" / "full_system_v0_8_summary.csv",
        REPORTS / "full_system_replay" / "full_system_v0_8_promotion_path_summary.csv",
        REPORTS / "full_system_replay" / "full_system_v0_8_simple_core_hardening_summary.csv",
    ],
    "TURNOVER_COST_REPORT": [
        REPORTS / "turnover_cost" / "turnover_cost_engine_summary.csv",
        REPORTS / "turnover_cost" / "turnover_cost_sensitivity_matrix.csv",
        REPORTS / "turnover_cost" / "turnover_cost_model_sanity_checks.csv",
        REPORTS / "turnover_cost" / "turnover_cost_model_scenarios.csv",
    ],
    "STRATEGY_HEALTH_MONITOR": [
        REPORTS / "strategy_health" / "strategy_health_snapshot.csv",
        REPORTS / "strategy_health" / "strategy_health_history.csv",
        REPORTS / "strategy_health" / "strategy_health_report.md",
    ],
}


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def read_csv_safely(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def read_parquet_safely(path: Path) -> pd.DataFrame:
    try:
        return pd.read_parquet(path)
    except Exception:
        return pd.DataFrame()


def json_row_count(path: Path) -> int | None:
    try:
        with path.open("r", encoding="utf-8") as fh:
            obj = json.load(fh)
    except Exception:
        return None
    if isinstance(obj, list):
        return len(obj)
    if isinstance(obj, dict):
        return len(obj)
    return 1


def parse_any_dates(df: pd.DataFrame) -> tuple[str | None, str | None, str | None]:
    if df.empty:
        return None, None, None
    candidates = [col for col in df.columns if col in DATE_COLUMN_HINTS or "date" in str(col).lower()]
    used_cols: list[str] = []
    parsed_frames: list[pd.Series] = []
    for col in candidates:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            parsed = pd.to_datetime(df[col], errors="coerce").dt.tz_localize(None)
        valid = parsed.dropna()
        if not valid.empty:
            used_cols.append(str(col))
            parsed_frames.append(valid)
    if not parsed_frames:
        return None, None, None
    all_dates = pd.concat(parsed_frames, ignore_index=True)
    return ";".join(used_cols), all_dates.min().date().isoformat(), all_dates.max().date().isoformat()


def strategy_area_for(path: Path) -> str:
    text = rel(path).replace("\\", "/")
    if "pool_a_champion_adapter" in text:
        return "OLD_POOL_A_CHAMPION"
    if "pool_b_production_replay" in text or "pool_b_certification" in text:
        return "POOL_B_RECOVERY"
    if "sector_rotation" in text:
        return "LOW_VOL_SECTOR_ROTATION"
    if "hmm_regime" in text:
        return "HMM_REGIME_DETECTOR"
    if "full_system_replay" in text and "v0_8" in path.name:
        return "FULL_SYSTEM_V0_8"
    if "full_system_replay" in text and "v0_7" in path.name:
        return "FULL_SYSTEM_V0_7"
    if "full_system_replay" in text:
        return "FULL_SYSTEM_REPLAY_OTHER"
    if "strategy_health" in text:
        return "STRATEGY_HEALTH_MONITOR"
    if "turnover_cost" in text:
        return "TURNOVER_COST_REPORT"
    if text.startswith("data") or text.startswith("data_cache") or text.startswith("extended_data_cache") or "raw_nifty500_cache" in text:
        return "MARKET_DATA_CACHE"
    return "UNKNOWN"


def freshness_class_for(path: Path, area: str) -> str:
    suffix = path.suffix.lower()
    name = path.name.lower()
    if area == "POOL_B_RECOVERY" and name in {
        "pool_b_corporate_action_symbol_audit.csv",
        "pool_b_price_jump_audit.csv",
    }:
        return "CERTIFICATION_REPORT_STATIC"
    if suffix == ".md":
        if "report" in name and area not in {"UNKNOWN", "MARKET_DATA_CACHE"}:
            return "WEEKLY_RESEARCH"
        return "STATIC_DESIGN_DOC"
    if area == "MARKET_DATA_CACHE":
        return "DAILY_MARKET_DATA"
    if area in {"STRATEGY_HEALTH_MONITOR"}:
        return "DAILY_MARKET_DATA"
    if area in {"LOW_VOL_SECTOR_ROTATION"}:
        return "MONTHLY_REBALANCE"
    if area in {"OLD_POOL_A_CHAMPION"}:
        return "HISTORICAL_BACKTEST_ARCHIVE"
    if area in {"POOL_B_RECOVERY", "HMM_REGIME_DETECTOR", "FULL_SYSTEM_V0_7", "FULL_SYSTEM_V0_8", "TURNOVER_COST_REPORT"}:
        return "WEEKLY_RESEARCH"
    if "v0_7" in name:
        return "WEEKLY_RESEARCH"
    if suffix in {".csv", ".json", ".parquet", ".pq"}:
        return "UNKNOWN"
    return "UNKNOWN"


def file_gate_status(
    exists: bool,
    file_size: int,
    row_count: int | None,
    min_date: str | None,
    max_date: str | None,
    modified_age_days: int | None,
    freshness_class: str,
) -> tuple[str, str, int | None]:
    if not exists:
        return "FAIL_MISSING", "MISSING_FILE", None
    if file_size == 0:
        return "FAIL_EMPTY", "EMPTY_FILE", None
    if row_count == 0:
        return "FAIL_EMPTY", "ZERO_ROWS", None
    if freshness_class in STATIC_FRESHNESS_CLASSES:
        return "PASS", "STATIC_DOC_NO_FRESHNESS_REQUIRED", None
    limit = FRESHNESS_LIMITS.get(freshness_class)
    if max_date:
        age_days = int((TODAY - pd.Timestamp(max_date).normalize()).days)
        if limit is not None and age_days > limit:
            return "WARN_STALE", f"MAX_DATE_OLDER_THAN_{limit}_DAYS", age_days
        return "PASS", "MAX_DATE_WITHIN_LIMIT", age_days
    if limit is not None and modified_age_days is not None:
        if modified_age_days > limit:
            return "WARN_STALE", f"MODIFIED_TIME_OLDER_THAN_{limit}_DAYS_NO_DATE_COLUMN", None
        return "PASS", "MODIFIED_TIME_FALLBACK_NO_DATE_COLUMN", None
    if freshness_class == "UNKNOWN":
        return "NEEDS_MANUAL_REVIEW", "UNKNOWN_FRESHNESS_CLASS", None
    return "FAIL_DATE_PARSE", "NO_PARSEABLE_DATE", None


def inspect_file(path: Path) -> dict[str, Any]:
    exists = path.exists()
    area = strategy_area_for(path)
    freshness_class = freshness_class_for(path, area)
    suffix = path.suffix.lower()
    modified_time = None
    modified_age_days = None
    row_count: int | None = None
    date_column = None
    min_date = None
    max_date = None
    file_size = 0
    if exists:
        stat = path.stat()
        file_size = int(stat.st_size)
        modified_ts = pd.Timestamp(datetime.fromtimestamp(stat.st_mtime))
        modified_time = modified_ts.isoformat(timespec="seconds")
        modified_age_days = int((TODAY - modified_ts.normalize()).days)
        if suffix == ".csv":
            df = read_csv_safely(path)
            row_count = int(len(df)) if not df.empty else 0
            date_column, min_date, max_date = parse_any_dates(df)
        elif suffix in {".parquet", ".pq"}:
            df = read_parquet_safely(path)
            row_count = int(len(df)) if not df.empty else 0
            date_column, min_date, max_date = parse_any_dates(df)
        elif suffix == ".json":
            row_count = json_row_count(path)
        elif suffix == ".md":
            row_count = None
    gate_status, reason, age_days = file_gate_status(
        exists,
        file_size,
        row_count,
        min_date,
        max_date,
        modified_age_days,
        freshness_class,
    )
    latest_for_schema = max_date
    if latest_for_schema is None and modified_time and freshness_class not in STATIC_FRESHNESS_CLASSES:
        latest_for_schema = pd.Timestamp(modified_time).date().isoformat()
    schema = standard_freshness_result(
        latest_for_schema,
        TODAY.date().isoformat(),
        max_allowed_lag_days=FRESHNESS_LIMITS.get(freshness_class, 1),
        point_in_time_safe=freshness_class != "UNKNOWN",
        report_only=freshness_class in STATIC_FRESHNESS_CLASSES,
    )
    if gate_status.startswith("FAIL"):
        schema = standard_freshness_result(
            None,
            TODAY.date().isoformat(),
            max_allowed_lag_days=FRESHNESS_LIMITS.get(freshness_class, 1),
            point_in_time_safe=False,
            report_only=True,
        )
    return {
        "file_path": rel(path),
        "file_type": suffix.lstrip(".") or "unknown",
        "exists": exists,
        "file_size": file_size if exists else None,
        "modified_time": modified_time,
        "modified_age_days": modified_age_days,
        "row_count": row_count,
        "date_column": date_column,
        "min_date": min_date,
        "max_date": max_date,
        "age_days_from_latest_date": age_days,
        "expected_freshness_class": freshness_class,
        "strategy_area": area,
        "gate_status": gate_status,
        "reason_code": reason,
        "freshness_status": schema["freshness_status"],
        "latest_data_date": schema["latest_data_date"],
        "as_of_date": schema["as_of_date"],
        "max_allowed_lag_days": schema["max_allowed_lag_days"],
        "is_trading_day_assumed": schema["is_trading_day_assumed"],
        "promotable": schema["promotable"],
        "standard_reason_codes": "|".join(schema["reason_codes"]),
        "promotion_status": not_promotable_label(schema),
    }


def collect_paths() -> list[Path]:
    paths: set[Path] = set()
    for directory in SCAN_DIRS:
        if not directory.exists():
            continue
        for path in directory.rglob("*"):
            if path.is_file() and path.suffix.lower() in EXTENSIONS:
                paths.add(path)
    for path in EXTRA_FILES:
        paths.add(path)
    for required in REQUIRED_BY_STRATEGY.values():
        for path in required:
            paths.add(path)
    return sorted(paths, key=lambda p: rel(p).lower())


def strategy_summary(inventory: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for area, required in REQUIRED_BY_STRATEGY.items():
        area_files = inventory[inventory["strategy_area"].eq(area)].copy()
        required_rel = {rel(path) for path in required}
        required_rows = inventory[inventory["file_path"].isin(required_rel)].copy()
        gate_rows = required_rows.copy() if not required_rows.empty else area_files.copy()
        missing = [rel(path) for path in required if not path.exists()]
        stale = gate_rows[gate_rows["gate_status"].eq("WARN_STALE")]
        failed = gate_rows[gate_rows["gate_status"].isin(["FAIL_MISSING", "FAIL_EMPTY", "FAIL_DATE_PARSE"])]
        date_source = gate_rows["latest_data_date"] if "latest_data_date" in gate_rows.columns else gate_rows["max_date"]
        max_dates = pd.to_datetime(date_source, errors="coerce").dropna()
        latest = max_dates.max().date().isoformat() if not max_dates.empty else None
        class_limits = [
            FRESHNESS_LIMITS[str(value)]
            for value in gate_rows.get("expected_freshness_class", pd.Series(dtype=object)).dropna().astype(str)
            if str(value) in FRESHNESS_LIMITS
        ]
        max_allowed_lag_days = max(class_limits) if class_limits else None
        if missing or not failed.empty:
            gate = "FAIL"
        elif not stale.empty:
            gate = "WARN_STALE"
        elif area_files.empty:
            gate = "NEEDS_MANUAL_REVIEW"
        else:
            gate = "PASS"
        if gate == "PASS":
            freshness_status = FRESH
            promotable = True
        elif gate == "WARN_STALE":
            freshness_status = STALE
            promotable = False
        elif gate == "FAIL":
            freshness_status = MISSING
            promotable = False
        elif TODAY.weekday() >= 5:
            freshness_status = NEEDS_MARKET_CALENDAR
            promotable = False
        else:
            freshness_status = UNKNOWN
            promotable = False
        reason_codes = []
        if missing:
            reason_codes.append("MISSING_REQUIRED_FILES")
            reason_codes.append(DATA_MISSING)
        if not stale.empty:
            reason_codes.append("STALE_FILES_PRESENT")
            reason_codes.append(DATA_STALE)
        if not failed.empty:
            reason_codes.append("FAILED_FILE_GATES_PRESENT")
            reason_codes.append(DATA_MISSING)
        if not promotable:
            reason_codes.append(PROMOTION_BLOCKED_STALE_DATA)
            reason_codes.append(REPORT_ONLY_NOT_PROMOTABLE)
        if not reason_codes:
            reason_codes.append("REQUIRED_FILES_FOUND")
            reason_codes.append("DATA_FRESH")
        rows.append(
            {
                "strategy_area": area,
                "required_files_found": int(len(required_rows[required_rows["exists"].astype(bool)])),
                "required_files_total": len(required),
                "stale_files": int(len(stale)),
                "missing_files": int(len(missing)),
                "latest_data_date": latest,
                "freshness_gate": gate,
                "freshness_status": freshness_status,
                "as_of_date": TODAY.date().isoformat(),
                "max_allowed_lag_days": max_allowed_lag_days,
                "is_trading_day_assumed": bool(TODAY.weekday() < 5),
                "promotable": bool(promotable),
                "promotion_status": "PROMOTABLE" if promotable else NOT_PROMOTABLE_DUE_TO_STALE_DATA,
                "reason_codes": ";".join(reason_codes),
            }
        )
    return pd.DataFrame(rows)


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy() if max_rows else df.copy()
    view = view.fillna("")
    headers = [str(col) for col in view.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[col]) for col in view.columns) + " |")
    return "\n".join(lines)


def build_report(inventory: pd.DataFrame, issues: pd.DataFrame, summary: pd.DataFrame) -> str:
    blocked = summary[summary["freshness_gate"].isin(["FAIL", "WARN_STALE", "NEEDS_MANUAL_REVIEW"])]
    v07_row = summary[summary["strategy_area"].eq("FULL_SYSTEM_V0_7")]
    v07_gate = v07_row["freshness_gate"].iloc[0] if not v07_row.empty else "UNKNOWN"
    issue_view = issues[["file_path", "strategy_area", "expected_freshness_class", "gate_status", "reason_code", "max_date", "modified_age_days"]].head(50)
    return "\n".join(
        [
            "# Research Data Freshness Rollout",
            "",
            "Research/reporting guard only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, or change `approved_universe.json`.",
            "",
            "## Purpose",
            "Create a centralized freshness inventory for major research reports and input caches so future promotion, router, and strategy-health decisions do not rely on stale or incomplete data.",
            "",
            "## Why Freshness Guard Matters",
            "A stale cache can make a strategy look safer than it is, hide missing forward windows, or cause a router to make decisions from an old regime. Historical archives are allowed to have fixed coverage, but current research reports need explicit freshness gates.",
            "",
            "## Files Inspected",
            f"- Files inventoried: `{len(inventory)}`",
            f"- Issue rows: `{len(issues)}`",
            "",
            "## Strategy-Level Freshness Table",
            markdown_table(summary),
            "",
            "## Standard Promotion Schema",
            "`freshness_status` is one of `FRESH`, `STALE`, `MISSING`, `NEEDS_MARKET_CALENDAR`, or `UNKNOWN`. Any non-fresh status, point-in-time unsafe chain, or report-only chain is marked `NOT_PROMOTABLE_DUE_TO_STALE_DATA` and carries `PROMOTION_BLOCKED_STALE_DATA` plus `REPORT_ONLY_NOT_PROMOTABLE` reason codes.",
            "",
            "## Issues Requiring Attention",
            markdown_table(issue_view),
            "",
            "## Reports That Should Not Be Trusted If Stale",
            markdown_table(blocked),
            "",
            "## v0.7 Input Chain Freshness",
            f"`FULL_SYSTEM_V0_7` gate: **{v07_gate}**. If this gate is `WARN_STALE` or `FAIL`, v0.7 remains a research baseline candidate but should not be promoted without refreshing/rebuilding its input chain.",
            "",
            "## Recommended Freshness Gate Before Future Promotion",
            "- `FULL_SYSTEM_V0_7`, `HMM_REGIME_DETECTOR`, `STRATEGY_HEALTH_MONITOR`, and `TURNOVER_COST_REPORT` should be `PASS` before promotion decisions.",
            "- `OLD_POOL_A_CHAMPION` may remain `HISTORICAL_BACKTEST_ARCHIVE`, but its coverage window must be documented.",
            "- `LOW_VOL_SECTOR_ROTATION` may use `MONTHLY_REBALANCE`, but stale monthly rebalance outputs should block status upgrades.",
            "- `POOL_B_RECOVERY` should not move beyond WATCH if its production replay or certification files are stale.",
            "",
            "## Limitations",
            "- Markdown reports without parseable dates use modified-time fallback or static-doc classification.",
            "- JSON files are counted but not deeply mined for nested dates.",
            "- Freshness is a reporting gate, not a data-quality or corporate-action certification.",
            "- This script does not rewrite any strategy report automatically.",
            "",
            "## Next Task",
            "Corporate Action/Data Guard promotion checklist.",
        ]
    ) + "\n"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    paths = collect_paths()
    inventory = pd.DataFrame([inspect_file(path) for path in paths])
    issues = inventory[~inventory["gate_status"].eq("PASS")].copy()
    priority = {
        "FULL_SYSTEM_V0_7": 1,
        "POOL_B_RECOVERY": 2,
        "LOW_VOL_SECTOR_ROTATION": 3,
        "HMM_REGIME_DETECTOR": 4,
        "STRATEGY_HEALTH_MONITOR": 5,
        "TURNOVER_COST_REPORT": 6,
        "MARKET_DATA_CACHE": 7,
        "UNKNOWN": 8,
    }
    if not issues.empty:
        issues["issue_priority"] = issues["strategy_area"].map(priority).fillna(9).astype(int)
        issues = issues.sort_values(["issue_priority", "gate_status", "file_path"]).reset_index(drop=True)
    summary = strategy_summary(inventory)

    inventory.to_csv(OUT_DIR / "research_data_freshness_inventory.csv", index=False)
    issues.to_csv(OUT_DIR / "research_data_freshness_issues.csv", index=False)
    summary.to_csv(OUT_DIR / "research_data_freshness_by_strategy.csv", index=False)
    summary.to_csv(OUT_DIR / "research_data_freshness_gate_summary.csv", index=False)
    (OUT_DIR / "research_data_freshness_report.md").write_text(build_report(inventory, issues, summary), encoding="utf-8")

    print(f"Wrote freshness rollout outputs to {OUT_DIR}")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
