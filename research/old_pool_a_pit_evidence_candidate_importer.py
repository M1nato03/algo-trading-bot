"""Import and normalize PIT evidence candidate rows into validator schema.

Research/data-integrity only. This script does not place orders, call broker or
execution modules, mutate runtime/production JSON state, or modify live
strategy logic.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research import build_pit_universe as pit
from research import old_pool_a_pit_evidence_candidate_validator as validator


MANUAL_DIR = pit.MANUAL_EVIDENCE_DIR
ANTIGRAVITY_CSV = MANUAL_DIR / "pit_symbol_evidence_antigravity_rows.csv"
TEMPLATE_CSV = MANUAL_DIR / "pit_symbol_evidence_candidates_template.csv"
CANDIDATE_CSV = MANUAL_DIR / "pit_symbol_evidence_candidates.csv"

OUT_DIR = pit.OUT_DIR
AUDIT_OUT = OUT_DIR / "old_pool_a_pit_evidence_import_audit.csv"
REPORT_OUT = OUT_DIR / "old_pool_a_pit_evidence_import_report.md"

EXPECTED_SOURCE_COLUMNS = [
    "symbol",
    "index_name",
    "inclusion_date",
    "exclusion_date",
    "exit_reason",
    "source_file",
    "source_confidence",
    "notes",
]

REVIEW_MARKERS = ("verify", "likely", "approx", "~")
PUBLIC_SITE_MARKERS = ("wikipedia", "groww", "screener", "etmoney")
OFFICIAL_MARKERS = ("official", "nse", "niftyindices", "indexinclexcl", "index incl excl")


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    return pd.read_csv(path)


def normalize_source_confidence(raw: str) -> str:
    value = str(raw or "").strip().upper()
    if value in pit.ALLOWED_MANUAL_CONFIDENCE:
        return value
    if value == "MANUAL_REVIEW_NOTE":
        return "LOW_UNVERIFIED"
    if not value:
        return "LOW_UNVERIFIED"
    return "LOW_UNVERIFIED"


def exact_source_ref(raw: str) -> tuple[str, bool]:
    value = str(raw or "").strip()
    if not value:
        return "NEEDS_EXACT_SOURCE", False
    lower = value.lower()
    looks_exact = (
        lower.startswith("http://")
        or lower.startswith("https://")
        or "/" in value
        or "\\" in value
        or any(lower.endswith(ext) for ext in (".pdf", ".csv", ".xlsx", ".xls", ".txt", ".md", ".html"))
    )
    return (value if looks_exact else "NEEDS_EXACT_SOURCE"), looks_exact


def infer_evidence_type(exit_reason: str, has_start: bool, has_end: bool) -> tuple[str, str]:
    text = str(exit_reason or "").strip()
    lower = text.lower()
    if "rename" in lower or "lineage" in lower:
        return "SYMBOL_RENAME_LINEAGE", ""
    if "merger" in lower or "amalg" in lower:
        return "MERGER_LINEAGE", ""
    if "delist" in lower:
        return "DELISTING_PROOF", ""
    if "ipo" in lower or "new listing" in lower:
        return "IPO_INDEX_ENTRY", ""
    if has_start or has_end:
        return "INDEX_MEMBERSHIP_INTERVAL", text
    return "MANUAL_REVIEW_NOTE", text


def contains_marker(text: str, markers: tuple[str, ...]) -> bool:
    lower = str(text or "").lower()
    return any(marker in lower for marker in markers)


def import_rows(source: pd.DataFrame, template: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    template = template.reindex(columns=pit.MANUAL_EVIDENCE_COLUMNS).fillna("")
    if source.empty:
        audit_rows = []
        for idx, row in template.iterrows():
            audit_rows.append(
                {
                    "source_row_number": idx + 1,
                    "symbol": pit.normalize_symbol(row.get("symbol")),
                    "source_mode": "TEMPLATE_ONLY",
                    "source_confidence_input": "",
                    "source_confidence_output": "",
                    "membership_start_input": "",
                    "membership_start_output": "",
                    "membership_end_input": "",
                    "membership_end_output": "",
                    "source_name_output": "",
                    "source_url_or_file_output": "",
                    "import_status": "TEMPLATE_PLACEHOLDER",
                    "strict_ready_prevalidator": False,
                    "needs_source": True,
                    "needs_exact_date": True,
                    "needs_review": True,
                    "rejected": False,
                    "reason_codes": "SOURCE_FILE_MISSING|TEMPLATE_AWAITING_EVIDENCE",
                    "notes": str(row.get("notes", "")),
                }
            )
        return template, pd.DataFrame(audit_rows), "SOURCE_FILE_MISSING_TEMPLATE_ONLY"

    missing_cols = [col for col in EXPECTED_SOURCE_COLUMNS if col not in source.columns]
    if missing_cols:
        audit = pd.DataFrame(
            [
                {
                    "source_row_number": 0,
                    "symbol": "",
                    "source_mode": "SCHEMA_ERROR",
                    "source_confidence_input": "",
                    "source_confidence_output": "",
                    "membership_start_input": "",
                    "membership_start_output": "",
                    "membership_end_input": "",
                    "membership_end_output": "",
                    "source_name_output": "",
                    "source_url_or_file_output": "",
                    "import_status": "SOURCE_SCHEMA_MISMATCH",
                    "strict_ready_prevalidator": False,
                    "needs_source": False,
                    "needs_exact_date": False,
                    "needs_review": True,
                    "rejected": True,
                    "reason_codes": "MISSING_SOURCE_COLUMNS:" + "|".join(missing_cols),
                    "notes": "Importer expected Antigravity schema columns.",
                }
            ]
        )
        return template, audit, "SOURCE_SCHEMA_MISMATCH"

    imported_rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    covered_symbols: set[str] = set()

    for row_number, row in source.fillna("").iterrows():
        symbol = pit.normalize_symbol(row.get("symbol"))
        index_input = str(row.get("index_name", "")).strip()
        start_input = str(row.get("inclusion_date", "")).strip()
        end_input = str(row.get("exclusion_date", "")).strip()
        exit_reason = str(row.get("exit_reason", "")).strip()
        source_file = str(row.get("source_file", "")).strip()
        source_url_or_file_input = str(row.get("source_url_or_file", "")).strip()
        raw_confidence = str(row.get("source_confidence", "")).strip()
        raw_notes = str(row.get("notes", "")).strip()

        membership_start = pit.parse_date(start_input)
        membership_end = pit.parse_date(end_input)
        evidence_type, extra_note = infer_evidence_type(exit_reason, bool(start_input), bool(end_input))
        preferred_source_ref = source_url_or_file_input or source_file
        source_ref, has_exact_source = exact_source_ref(preferred_source_ref)
        source_confidence = normalize_source_confidence(raw_confidence)
        source_date = membership_start or membership_end
        note_parts = [part for part in [raw_notes, f"Imported exit_reason={exit_reason}" if exit_reason else "", extra_note] if part]
        reasons: list[str] = []
        needs_source = False
        needs_exact_date = False
        needs_review = False
        rejected = False

        if not symbol:
            reasons.append("SYMBOL_MISSING")
            rejected = True
        if source_ref == "NEEDS_EXACT_SOURCE":
            reasons.append("NEEDS_EXACT_SOURCE")
            needs_source = True
        if start_input == "2000-01-01":
            reasons.append("NEEDS_EXACT_START_DATE")
            needs_exact_date = True
            membership_start = ""
        if source_confidence == "LOW_UNVERIFIED":
            reasons.append("LOW_CONFIDENCE_NOT_STRICT")
            needs_review = True
        if contains_marker(raw_notes, REVIEW_MARKERS) or contains_marker(exit_reason, REVIEW_MARKERS):
            reasons.append("NEEDS_REVIEW")
            needs_review = True
        public_site_used = contains_marker(" ".join([source_file, raw_notes]), PUBLIC_SITE_MARKERS)
        official_logic_explicit = contains_marker(" ".join([source_file, raw_notes]), OFFICIAL_MARKERS)
        if public_site_used and not official_logic_explicit:
            reasons.append("PUBLIC_SITE_NEEDS_OFFICIAL_DERIVATION")
            needs_review = True
            if source_confidence in pit.ACCEPTED_MEMBERSHIP_CONFIDENCE:
                source_confidence = "MEDIUM_PUBLIC_ARCHIVE"
        if raw_confidence.strip().upper() == "MANUAL_REVIEW_NOTE":
            reasons.append("MANUAL_REVIEW_NOTE_NOT_STRICT")
            needs_review = True
        if evidence_type == "MANUAL_REVIEW_NOTE":
            needs_review = True
        if evidence_type in pit.MEMBERSHIP_ELIGIBLE_EVIDENCE_TYPES and not membership_start:
            reasons.append("MEMBERSHIP_START_REQUIRED")
            needs_exact_date = True
        if not pit.normalize_index(index_input) and evidence_type in pit.MEMBERSHIP_ELIGIBLE_EVIDENCE_TYPES:
            reasons.append("INDEX_NAME_UNNORMALIZED")
            needs_review = True

        strict_ready = (
            not rejected
            and not needs_source
            and not needs_exact_date
            and not needs_review
            and source_confidence in pit.ACCEPTED_MEMBERSHIP_CONFIDENCE
            and evidence_type in pit.MEMBERSHIP_ELIGIBLE_EVIDENCE_TYPES
        )

        if rejected:
            status = "IMPORTED_REJECTED"
        elif strict_ready:
            status = "IMPORTED_STRICT_READY"
        elif needs_source:
            status = "IMPORTED_NEEDS_SOURCE"
        elif needs_exact_date:
            status = "IMPORTED_NEEDS_EXACT_DATE"
        else:
            status = "IMPORTED_NEEDS_REVIEW"

        imported_rows.append(
            {
                "symbol": symbol,
                "index_name": index_input,
                "membership_start": membership_start,
                "membership_end": membership_end,
                "evidence_type": evidence_type,
                "source_name": source_file,
                "source_url_or_file": source_ref,
                "source_date": source_date,
                "source_confidence": source_confidence,
                "notes": " ".join(note_parts).strip(),
            }
        )
        audit_rows.append(
            {
                "source_row_number": row_number + 1,
                "symbol": symbol,
                "source_mode": "ANTIGRAVITY_ROW",
                "source_confidence_input": raw_confidence,
                "source_confidence_output": source_confidence,
                "membership_start_input": start_input,
                "membership_start_output": membership_start,
                "membership_end_input": end_input,
                "membership_end_output": membership_end,
                "source_name_output": source_file,
                "source_url_or_file_output": source_ref,
                "import_status": status,
                "strict_ready_prevalidator": strict_ready,
                "needs_source": needs_source,
                "needs_exact_date": needs_exact_date,
                "needs_review": needs_review,
                "rejected": rejected,
                "reason_codes": "|".join(reasons),
                "notes": " ".join(note_parts).strip(),
            }
        )
        if symbol:
            covered_symbols.add(symbol)

    placeholders = template[
        ~template["symbol"].map(pit.normalize_symbol).isin(covered_symbols)
    ].copy()
    combined = pd.concat([pd.DataFrame(imported_rows), placeholders], ignore_index=True)
    combined = combined.reindex(columns=pit.MANUAL_EVIDENCE_COLUMNS).fillna("")
    audit = pd.DataFrame(audit_rows)
    return combined, audit, "ANTIGRAVITY_IMPORTED"


def report_counts(audit: pd.DataFrame, impact: pd.DataFrame) -> dict[str, Any]:
    counts = {
        "rows_imported": int((audit["source_mode"] == "ANTIGRAVITY_ROW").sum()) if not audit.empty else 0,
        "rows_strict_ready": int((audit["strict_ready_prevalidator"] == True).sum()) if not audit.empty else 0,  # noqa: E712
        "rows_needing_source": int((audit["needs_source"] == True).sum()) if not audit.empty else 0,  # noqa: E712
        "rows_needing_exact_date": int((audit["needs_exact_date"] == True).sum()) if not audit.empty else 0,  # noqa: E712
        "rows_needing_review": int((audit["needs_review"] == True).sum()) if not audit.empty else 0,  # noqa: E712
        "rows_rejected": int((audit["rejected"] == True).sum()) if not audit.empty else 0,  # noqa: E712
    }
    if not impact.empty:
        counts["candidate_accepted_strict_coverage_pct"] = float(impact.iloc[0]["candidate_accepted_strict_coverage_pct"])
        counts["coverage_delta_pct"] = float(impact.iloc[0]["coverage_delta_pct"])
        counts["accepted_candidate_symbol_count"] = int(impact.iloc[0]["accepted_candidate_symbol_count"])
    else:
        counts["candidate_accepted_strict_coverage_pct"] = 0.0
        counts["coverage_delta_pct"] = 0.0
        counts["accepted_candidate_symbol_count"] = 0
    return counts


def write_report(source_mode: str, audit: pd.DataFrame, counts: dict[str, Any]) -> None:
    if audit.empty:
        audit_table = "_No rows._"
    else:
        view = audit.fillna("")
        lines = [
            "| " + " | ".join(map(str, view.columns)) + " |",
            "| " + " | ".join(["---"] * len(view.columns)) + " |",
        ]
        for _, row in view.iterrows():
            vals = [str(row[c]).replace("|", "/") for c in view.columns]
            lines.append("| " + " | ".join(vals) + " |")
        audit_table = "\n".join(lines)

    report = f"""# Old Pool A PIT Evidence Import Report

Research/data-integrity only. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic was modified.

## Executive Summary
- Source mode: `{source_mode}`
- Rows imported from Antigravity schema: `{counts['rows_imported']}`
- Rows strict-ready before validator: `{counts['rows_strict_ready']}`
- Rows needing exact source: `{counts['rows_needing_source']}`
- Rows needing exact date: `{counts['rows_needing_exact_date']}`
- Rows needing review: `{counts['rows_needing_review']}`
- Rows rejected: `{counts['rows_rejected']}`
- Expected accepted-candidate strict coverage after validator: `{counts['candidate_accepted_strict_coverage_pct']:.2f}%`
- Coverage delta after validator: `{counts['coverage_delta_pct']:.2f}%`
- Accepted candidate symbols after validator: `{counts['accepted_candidate_symbol_count']}`

## Import Audit
{audit_table}

## Exact Next Task
1. Fill or correct exact source URLs/files for `NEEDS_EXACT_SOURCE` rows.
2. Replace placeholder or approximate dates before relying on membership intervals.
3. Re-check public-site-derived rows against official or official-derived evidence before copying into the manual PIT evidence template.

Generated: {datetime.now().isoformat(timespec="seconds")}
"""
    REPORT_OUT.write_text(report, encoding="utf-8")


def main() -> None:
    MANUAL_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    template = read_csv(TEMPLATE_CSV)
    if template.empty:
        template = validator.ensure_template()

    source = read_csv(ANTIGRAVITY_CSV)
    candidates, audit, source_mode = import_rows(source, template)
    candidates.to_csv(CANDIDATE_CSV, index=False)
    audit.to_csv(AUDIT_OUT, index=False)

    validator.main()
    impact = read_csv(validator.IMPACT_OUT)
    counts = report_counts(audit, impact)
    write_report(source_mode, audit, counts)
    print(f"Wrote PIT evidence candidate import outputs to {pit.rel(OUT_DIR)}")


if __name__ == "__main__":
    main()
