"""Resolve PIT evidence source aliases to exact local files when confidence is strong.

Research/data-integrity only. This script does not place orders, call broker or
execution modules, mutate runtime/production JSON state, or modify live
strategy logic.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re
import shutil
import sys
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research import build_pit_universe as pit
from research import old_pool_a_pit_evidence_candidate_validator as validator


MANUAL_DIR = pit.MANUAL_EVIDENCE_DIR
CANDIDATES_IN = MANUAL_DIR / "pit_symbol_evidence_candidates.csv"
RESOLVED_OUT = MANUAL_DIR / "pit_symbol_evidence_candidates_resolved.csv"
BACKUP_PATTERN = "pit_symbol_evidence_candidates.backup_before_resolution_{stamp}.csv"

OUT_DIR = pit.OUT_DIR
SELECTED_SOURCES = OUT_DIR / "pit_press_release_selected_sources.csv"
NORMALIZED_MANIFEST = OUT_DIR / "pit_press_release_normalized_manifest.csv"
RELEVANCE_AUDIT = OUT_DIR / "pit_press_release_relevance_audit.csv"
TEXT_SNIPPETS = OUT_DIR / "pit_press_release_text_snippets.csv"

AUDIT_OUT = OUT_DIR / "old_pool_a_pit_evidence_source_resolution_audit.csv"
REPORT_OUT = OUT_DIR / "old_pool_a_pit_evidence_source_resolution_report.md"

MONTH_MAP = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    return pd.read_csv(path)


def safe_str(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def parse_alias_period(source_name: str) -> dict[str, Any]:
    lower = safe_str(source_name).lower()
    months = re.findall(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)(\d{4})", lower)
    if not months:
        return {"months": [], "year": None, "has_niftyindices": "niftyindices" in lower}
    parsed = [(MONTH_MAP[m], int(y)) for m, y in months]
    years = {year for _, year in parsed}
    return {
        "months": [month for month, _ in parsed],
        "year": parsed[0][1] if len(years) == 1 else None,
        "has_niftyindices": "niftyindices" in lower,
        "is_multi_month": len(parsed) > 1,
    }


def build_source_catalog() -> pd.DataFrame:
    selected = read_csv(SELECTED_SOURCES)
    relevance = read_csv(RELEVANCE_AUDIT)
    snippets = read_csv(TEXT_SNIPPETS)
    manifest = read_csv(NORMALIZED_MANIFEST)

    if selected.empty:
        return pd.DataFrame()

    work = selected.copy()
    if not relevance.empty:
        cols = [
            "file_name",
            "file_path",
            "relevance_class",
            "target_index_families_covered",
            "publish_date_inferred",
            "effective_date_extracted",
            "broad_market_scope_detected",
        ]
        avail = [c for c in cols if c in relevance.columns]
        work = work.merge(relevance[avail].drop_duplicates(), on=["file_name", "file_path"], how="left")
    if not snippets.empty:
        cols = [c for c in ["file_name", "inferred_date", "matched_keywords", "snippet"] if c in snippets.columns]
        work = work.merge(snippets[cols].drop_duplicates(), on="file_name", how="left")
    if not manifest.empty:
        cols = [c for c in ["original_file_name", "inferred_date_from_filename"] if c in manifest.columns]
        rename_map = {"original_file_name": "file_name"}
        work = work.merge(manifest[cols].rename(columns=rename_map).drop_duplicates(), on="file_name", how="left")

    work["publish_date_inferred"] = work.get("publish_date_inferred", "").map(pit.parse_date)
    work["effective_date_extracted"] = work.get("effective_date_extracted", "").map(pit.parse_date)
    work["inferred_date_from_filename"] = work.get("inferred_date_from_filename", "").map(pit.parse_date)
    work["target_index_families_covered"] = work.get("target_index_families_covered", "").fillna("")
    work["index_families_detected"] = work.get("index_families_detected", "").fillna("")
    work["relevance_class"] = work.get("relevance_class", work.get("relevance", "")).fillna("")
    work["matched_keywords"] = work.get("matched_keywords", "").fillna("")
    work["broad_market_scope_detected"] = work.get("broad_market_scope_detected", False).fillna(False)
    return work


def candidate_source_score(row: pd.Series, alias_info: dict[str, Any], membership_start: str, index_name: str) -> int:
    score = 0
    publish = safe_str(row.get("publish_date_inferred"))
    effective = safe_str(row.get("effective_date_extracted"))
    filename_date = safe_str(row.get("inferred_date_from_filename"))
    target_families = safe_str(row.get("target_index_families_covered"))
    relevance = safe_str(row.get("relevance_class") or row.get("relevance")).upper()
    matched_keywords = safe_str(row.get("matched_keywords")).lower()

    if membership_start and effective == membership_start:
        score += 40
    if membership_start and effective[:7] == membership_start[:7]:
        score += 15
    if index_name and index_name in target_families:
        score += 12
    if relevance.startswith("HIGH_RELEVANCE"):
        score += 12
    elif relevance.startswith("MEDIUM_RELEVANCE"):
        score += 6
    if bool(row.get("broad_market_scope_detected", False)):
        score += 8
    if "semi_annual_review" in matched_keywords or "periodic_review" in matched_keywords:
        score += 5

    year = alias_info.get("year")
    months = alias_info.get("months") or []
    dates_to_check = [publish, effective, filename_date]
    for date_value in dates_to_check:
        if not date_value:
            continue
        parsed = pit.parse_datetime(date_value)
        if pd.isna(parsed):
            continue
        if year and parsed.year == year:
            score += 3
        if months and (parsed.month in months or parsed.month in {max(1, months[0] - 1), min(12, months[0] + 1)}):
            score += 3
            break
    return score


def resolve_source(row: pd.Series, catalog: pd.DataFrame) -> dict[str, Any]:
    source_name = safe_str(row.get("source_name"))
    source_ref = safe_str(row.get("source_url_or_file"))
    index_name = safe_str(row.get("index_name"))
    membership_start = pit.parse_date(row.get("membership_start"))
    source_confidence = safe_str(row.get("source_confidence")).upper()

    if source_ref and source_ref != "NEEDS_EXACT_SOURCE":
        return {
            "resolved_source_url_or_file": source_ref,
            "resolution_status": "ALREADY_EXACT",
            "resolution_confidence": "AS_IS",
            "reason": "Candidate already had an exact path or URL.",
        }

    if not source_name:
        return {
            "resolved_source_url_or_file": "NEEDS_EXACT_SOURCE",
            "resolution_status": "UNRESOLVED_NO_SOURCE_NAME",
            "resolution_confidence": "NONE",
            "reason": "No source_name alias available.",
        }

    alias_info = parse_alias_period(source_name)
    lower = source_name.lower()

    if not alias_info.get("has_niftyindices"):
        return {
            "resolved_source_url_or_file": "NEEDS_EXACT_SOURCE",
            "resolution_status": "EXTERNAL_URL_REQUIRED",
            "resolution_confidence": "LOW",
            "reason": "Alias does not point cleanly to a local niftyindices official file.",
        }

    if alias_info.get("is_multi_month"):
        return {
            "resolved_source_url_or_file": "NEEDS_EXACT_SOURCE",
            "resolution_status": "EXTERNAL_URL_REQUIRED",
            "resolution_confidence": "LOW",
            "reason": "Multi-month or circular-style alias needs exact official circular/URL, not an inferred PDF match.",
        }

    if alias_info.get("year") is None or not alias_info.get("months"):
        return {
            "resolved_source_url_or_file": "NEEDS_EXACT_SOURCE",
            "resolution_status": "EXTERNAL_URL_REQUIRED",
            "resolution_confidence": "LOW",
            "reason": "Could not extract a single month/year resolution target from alias.",
        }

    if catalog.empty:
        return {
            "resolved_source_url_or_file": "NEEDS_EXACT_SOURCE",
            "resolution_status": "EXTERNAL_URL_REQUIRED",
            "resolution_confidence": "LOW",
            "reason": "Local PDF catalog unavailable.",
        }

    candidates = catalog.copy()
    candidates["score"] = candidates.apply(
        lambda r: candidate_source_score(r, alias_info, membership_start, index_name),
        axis=1,
    )
    candidates = candidates[candidates["score"] >= 25].copy()
    if membership_start:
        candidates = candidates[
            (candidates["effective_date_extracted"] == membership_start)
            | (candidates["effective_date_extracted"].astype(str).str[:7] == membership_start[:7])
        ].copy()

    if candidates.empty:
        return {
            "resolved_source_url_or_file": "NEEDS_EXACT_SOURCE",
            "resolution_status": "EXTERNAL_URL_REQUIRED",
            "resolution_confidence": "LOW",
            "reason": "No strong local PDF match met date/index/relevance thresholds.",
        }

    candidates = candidates.sort_values(
        ["score", "publish_date_inferred", "file_name"],
        ascending=[False, True, True],
    )
    best = candidates.iloc[0]
    best_path = safe_str(best.get("file_path"))
    if not best_path:
        return {
            "resolved_source_url_or_file": "NEEDS_EXACT_SOURCE",
            "resolution_status": "EXTERNAL_URL_REQUIRED",
            "resolution_confidence": "LOW",
            "reason": "Best local match did not contain an exact file path.",
        }

    # Keep public-archive rows conservative even if we found an official local PDF.
    if source_confidence not in pit.ACCEPTED_MEMBERSHIP_CONFIDENCE:
        confidence = "MEDIUM"
    else:
        confidence = "HIGH"

    reason = (
        f"Matched alias '{source_name}' to local PDF {best.get('file_name')} "
        f"with effective_date={best.get('effective_date_extracted')} and score={int(best.get('score', 0))}."
    )
    if "imsc_rule_change" in lower:
        reason += " Alias mentions additional rule-change context; local PDF only resolves the press-release portion."

    return {
        "resolved_source_url_or_file": best_path,
        "resolution_status": "RESOLVED_LOCAL_PDF",
        "resolution_confidence": confidence,
        "reason": reason,
    }


def write_report(audit: pd.DataFrame, validation: pd.DataFrame, impact: pd.DataFrame) -> None:
    resolved = audit[audit["resolution_status"] == "RESOLVED_LOCAL_PDF"]
    unresolved = audit[audit["resolved_source_url_or_file"] == "NEEDS_EXACT_SOURCE"]
    accepted = validation[validation["candidate_accepts_strict_membership"] == True].copy()  # noqa: E712
    violations = pd.read_csv(validator.OVERLAP_OUT)
    flagged = violations[
        violations["violation_status"].isin(
            ["POSSIBLE_PRE_MEMBERSHIP_VIOLATION", "POSSIBLE_POST_MEMBERSHIP_VIOLATION"]
        )
    ] if not violations.empty else pd.DataFrame()

    def table(df: pd.DataFrame, max_rows: int = 30) -> str:
        if df.empty:
            return "_No rows._"
        view = df.head(max_rows).fillna("")
        lines = [
            "| " + " | ".join(map(str, view.columns)) + " |",
            "| " + " | ".join(["---"] * len(view.columns)) + " |",
        ]
        for _, row in view.iterrows():
            vals = [str(row[c]).replace("|", "/") for c in view.columns]
            lines.append("| " + " | ".join(vals) + " |")
        return "\n".join(lines)

    impact_row = impact.iloc[0].to_dict() if not impact.empty else {}
    report = f"""# Old Pool A PIT Evidence Source Resolution Report

Research/data-integrity only. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic was modified.

## Executive Summary
- Candidate rows with exact source resolved: `{len(resolved)}`
- Candidate rows still needing exact source: `{len(unresolved)}`
- Accepted candidate rows after validator: `{len(accepted)}`
- PIT violation flags after validator: `{len(flagged)}`
- Candidate accepted strict coverage after validator: `{impact_row.get('candidate_accepted_strict_coverage_pct', 0.0)}%`
- Coverage delta after validator: `{impact_row.get('coverage_delta_pct', 0.0)}%`

## Source Resolution Audit
{table(audit, max_rows=60)}

## Accepted Candidate Rows
{table(accepted, max_rows=40)}

## Violation Flags
{table(flagged, max_rows=20)}

Generated: {datetime.now().isoformat(timespec="seconds")}
"""
    REPORT_OUT.write_text(report, encoding="utf-8")


def main() -> None:
    MANUAL_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    candidates = read_csv(CANDIDATES_IN)
    if candidates.empty:
        raise FileNotFoundError(f"Candidate CSV missing or empty: {pit.rel(CANDIDATES_IN)}")
    candidates = candidates.reindex(columns=pit.MANUAL_EVIDENCE_COLUMNS)

    catalog = build_source_catalog()
    audit_rows: list[dict[str, Any]] = []
    resolved_rows: list[dict[str, Any]] = []

    for row_number, row in candidates.fillna("").iterrows():
        resolution = resolve_source(row, catalog)
        resolved_row = row.to_dict()
        resolved_row["source_url_or_file"] = resolution["resolved_source_url_or_file"]
        resolved_rows.append(resolved_row)
        audit_rows.append(
            {
                "row_number": row_number + 1,
                "symbol": pit.normalize_symbol(row.get("symbol")),
                "index_name": safe_str(row.get("index_name")),
                "membership_start": pit.parse_date(row.get("membership_start")),
                "source_confidence": safe_str(row.get("source_confidence")),
                "original_source_name": safe_str(row.get("source_name")),
                "original_source_url_or_file": safe_str(row.get("source_url_or_file")),
                "resolved_source_url_or_file": resolution["resolved_source_url_or_file"],
                "resolution_status": resolution["resolution_status"],
                "resolution_confidence": resolution["resolution_confidence"],
                "reason": resolution["reason"],
            }
        )

    resolved_df = pd.DataFrame(resolved_rows, columns=pit.MANUAL_EVIDENCE_COLUMNS).fillna("")
    audit_df = pd.DataFrame(audit_rows)
    resolved_df.to_csv(RESOLVED_OUT, index=False)
    audit_df.to_csv(AUDIT_OUT, index=False)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = MANUAL_DIR / BACKUP_PATTERN.format(stamp=stamp)
    shutil.copy2(CANDIDATES_IN, backup_path)

    try:
        shutil.copy2(RESOLVED_OUT, CANDIDATES_IN)
        validator.main()
    except Exception:
        shutil.copy2(backup_path, CANDIDATES_IN)
        raise

    validation = read_csv(validator.VALIDATION_OUT)
    impact = read_csv(validator.IMPACT_OUT)
    write_report(audit_df, validation, impact)
    print(f"Wrote PIT source resolution outputs to {pit.rel(OUT_DIR)}")


if __name__ == "__main__":
    main()
