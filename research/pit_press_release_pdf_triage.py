from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path

import pandas as pd

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover
    PdfReader = None


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "pit_universe_raw"
PRESS_RELEASE_DIR = RAW_DIR / "niftyindices_press_releases"
OUT_DIR = ROOT / "reports" / "pit_universe"
SOURCE_INVENTORY_CSV = OUT_DIR / "pit_source_inventory.csv"

INVENTORY_OUT = OUT_DIR / "pit_press_release_pdf_inventory.csv"
RELEVANCE_OUT = OUT_DIR / "pit_press_release_relevance_audit.csv"
COVERAGE_OUT = OUT_DIR / "pit_press_release_coverage_matrix.csv"
MISSING_OUT = OUT_DIR / "pit_press_release_missing_periods.csv"
SHORTLIST_OUT = OUT_DIR / "pit_press_release_download_shortlist.csv"
MANIFEST_OUT = OUT_DIR / "pit_press_release_normalized_manifest.csv"
SNIPPETS_OUT = OUT_DIR / "pit_press_release_text_snippets.csv"
SELECTED_SOURCES_OUT = OUT_DIR / "pit_press_release_selected_sources.csv"
REPORT_OUT = OUT_DIR / "pit_press_release_triage_report.md"

CURRENT_DATE = date.today()
TARGET_YEARS = range(2020, 2027)
TARGET_INDEX_FAMILIES = ["NIFTY_50", "NIFTY_100", "NIFTY_200", "NIFTY_500"]
EXTENDED_INDEX_FAMILIES = [
    "NIFTY_NEXT_50",
    "NIFTY_MIDCAP",
    "NIFTY_SMALLCAP",
]

FILE_DATE_RE = re.compile(r"ind[_-]?prs(?P<dd>\d{2})(?P<mm>\d{2})(?P<yyyy>\d{4})", re.IGNORECASE)
GENERIC_YEAR_RE = re.compile(r"(20\d{2})")
EFFECTIVE_DATE_RE = re.compile(
    r"effective\s+from\s+(?P<month>[A-Za-z]+)\s+(?P<day>\d{1,2}),\s+(?P<year>\d{4})",
    re.IGNORECASE,
)

MONTH_NAME_TO_NUM = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

FAMILY_PATTERNS = {
    "NIFTY_50": [r"\bnifty\s*50\b", r"\bnifty50\b"],
    "NIFTY_100": [r"\bnifty\s*100\b", r"\bnifty100\b"],
    "NIFTY_200": [r"\bnifty\s*200\b", r"\bnifty200\b"],
    "NIFTY_500": [r"\bnifty\s*500\b", r"\bnifty500\b"],
    "NIFTY_NEXT_50": [r"\bnifty\s*next\s*50\b", r"\bniftynext50\b"],
    "NIFTY_MIDCAP": [r"\bnifty\s*midcap\b", r"\bniftymidcap\b"],
    "NIFTY_SMALLCAP": [r"\bnifty\s*smallcap\b", r"\bniftysmallcap\b"],
}

KEYWORD_PATTERNS = {
    "index_maintenance_sub_committee": r"index\s+maintenance\s+sub[\s-]?committee",
    "replacement_of_stock": r"replacement\s+of\s+stock\b",
    "replacement_of_stocks": r"replacement\s+of\s+stocks\b",
    "replacements_in_indices": r"replacements?\s+in\s+indices?",
    "exclusion": r"\bexclusion\b|\bexcluded\b|\bwill\s+be\s+excluded\b",
    "inclusion": r"\binclusion\b|\bincluded\b|\bwill\s+be\s+included\b",
    "change_in_constituents": r"change\s+in\s+constituents",
    "constituents": r"\bconstituents?\b",
    "indices": r"\bindices\b|\bindex\b",
    "index_reconstitution": r"index\s+reconstitution|reconstitution",
    "semi_annual_review": r"semi[\s-]?annual\s+review",
    "periodic_review": r"periodic\s+review",
    "equity_indices": r"equity\s+indices",
    "broad_market_indices": r"broad\s+market\s+indices",
    "effective_from": r"effective\s+from",
    "following_changes": r"following\s+changes",
    "revision_in_index_constituents": r"revision\s+in\s+index\s+constituents",
    "quarterly_review": r"quarterly\s+review",
    "monthly_review": r"monthly\s+review",
    "corporate_action_adjustment": r"corporate\s+action\s+adjustment|demerger",
}


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def markdown_table(df: pd.DataFrame, max_rows: int = 20) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("")
    headers = [str(c) for c in view.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in view.iterrows():
        vals = [str(row[c]).replace("|", "/") for c in view.columns]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def infer_date_from_filename(name: str) -> str:
    match = FILE_DATE_RE.search(name)
    if not match:
        return ""
    try:
        return date(
            int(match.group("yyyy")),
            int(match.group("mm")),
            int(match.group("dd")),
        ).isoformat()
    except ValueError:
        return ""


def infer_year_from_name(name: str) -> str:
    dated = infer_date_from_filename(name)
    if dated:
        return dated[:4]
    match = GENERIC_YEAR_RE.search(name)
    return match.group(1) if match else ""


def infer_half_from_date_str(date_str: str) -> str:
    if not date_str:
        return ""
    ts = pd.to_datetime(date_str, errors="coerce")
    if pd.isna(ts):
        return ""
    return "H1" if ts.month <= 6 else "H2"


def suggested_normalized_name(path: Path, inferred_date: str) -> str:
    stem = path.stem.lower()
    stem = re.sub(r"[^a-z0-9]+", "_", stem).strip("_")
    prefix = inferred_date if inferred_date else f"undated_{infer_year_from_name(path.name) or 'unknown'}"
    return f"{prefix}_{stem}.pdf"


def discover_pdf_paths() -> list[Path]:
    candidates = list(RAW_DIR.glob("*.pdf")) + list(PRESS_RELEASE_DIR.glob("*.pdf"))
    seen: set[Path] = set()
    ordered: list[Path] = []
    for path in sorted(candidates):
        resolved = path.resolve()
        if resolved not in seen:
            seen.add(resolved)
            ordered.append(path)
    return ordered


def extract_pdf_text(path: Path) -> tuple[str, str, int]:
    if PdfReader is None:
        return "", "TEXT_EXTRACTION_FAILED", 0
    try:
        reader = PdfReader(str(path))
        text = "\n".join((page.extract_text() or "") for page in reader.pages).strip()
        if not text:
            return "", "TEXT_EXTRACTION_FAILED", len(reader.pages)
        return text, "TEXT_EXTRACTED", len(reader.pages)
    except Exception:
        return "", "TEXT_EXTRACTION_FAILED", 0


def keyword_hits(text: str, file_name: str) -> dict[str, bool]:
    haystack = f"{file_name}\n{text}".lower()
    return {key: bool(re.search(pattern, haystack, re.IGNORECASE)) for key, pattern in KEYWORD_PATTERNS.items()}


def detect_index_families(text: str, file_name: str) -> list[str]:
    haystack = f"{file_name}\n{text}".lower()
    hits: list[str] = []
    for family, patterns in FAMILY_PATTERNS.items():
        if any(re.search(pattern, haystack, re.IGNORECASE) for pattern in patterns):
            hits.append(family)
    return hits


def infer_effective_date(text: str) -> str:
    match = EFFECTIVE_DATE_RE.search(text)
    if not match:
        return ""
    month_num = MONTH_NAME_TO_NUM.get(match.group("month").lower())
    if month_num is None:
        return ""
    try:
        return date(int(match.group("year")), month_num, int(match.group("day"))).isoformat()
    except ValueError:
        return ""


def infer_period_label(date_str: str) -> str:
    if not date_str:
        return ""
    ts = pd.to_datetime(date_str, errors="coerce")
    if pd.isna(ts):
        return ""
    return f"{ts.year}_{'H1' if ts.month <= 6 else 'H2'}"


def classify_relevance(
    hit_map: dict[str, bool],
    families: list[str],
    extraction_status: str,
    text: str,
) -> str:
    if extraction_status != "TEXT_EXTRACTED":
        return "TEXT_EXTRACTION_FAILED"

    target_family_count = len([f for f in families if f in TARGET_INDEX_FAMILIES])
    all_family_count = len(families)
    broad_review = hit_map["semi_annual_review"] or hit_map["periodic_review"] or hit_map["broad_market_indices"]
    change_language = any(
        hit_map[key]
        for key in [
            "replacement_of_stock",
            "replacement_of_stocks",
            "replacements_in_indices",
            "change_in_constituents",
            "index_reconstitution",
            "revision_in_index_constituents",
            "following_changes",
        ]
    )
    membership_language = any(
        hit_map[key]
        for key in [
            "inclusion",
            "exclusion",
            "constituents",
        ]
    )
    lower_text = text.lower()
    debt_context = any(
        phrase in lower_text
        for phrase in [
            "fixed income indices",
            "corporate bond indices",
            "bond index",
            "bond indices",
            "government bond",
            "debt (imsc)",
            "debt index",
            "bharat bond",
            "psu bond",
        ]
    )
    has_effective = hit_map["effective_from"]
    has_committee = hit_map["index_maintenance_sub_committee"]
    broad_equity_context = hit_map["equity_indices"] or hit_map["indices"]
    niche_only = any(
        phrase in lower_text
        for phrase in [
            "nifty ipo index",
            "nifty sme emerge index",
            "nifty shariah indices",
        ]
    )

    if debt_context and target_family_count <= 1 and not hit_map["broad_market_indices"]:
        return "LOW_RELEVANCE"

    if target_family_count >= 2 and broad_review and (change_language or membership_language):
        return "HIGH_RELEVANCE_RECONSTITUTION"
    if target_family_count >= 3 and (change_language or membership_language) and has_effective:
        return "HIGH_RELEVANCE_RECONSTITUTION"
    if target_family_count >= 1 and broad_review and has_committee and broad_equity_context:
        return "MEDIUM_RELEVANCE_INDEX_CHANGE"
    if target_family_count >= 1 and (change_language or membership_language) and has_effective and not niche_only:
        return "MEDIUM_RELEVANCE_INDEX_CHANGE"
    if all_family_count >= 1 and (change_language or membership_language or has_committee):
        return "POSSIBLE_RELEVANCE"
    if any(hit_map.values()):
        return "LOW_RELEVANCE"
    return "LOW_RELEVANCE"


def extract_snippet(text: str, matched_keywords: list[str]) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean:
        return ""
    for key in matched_keywords:
        pattern = KEYWORD_PATTERNS.get(key)
        if not pattern:
            continue
        match = re.search(pattern, clean, re.IGNORECASE)
        if match:
            start = max(0, match.start() - 160)
            end = min(len(clean), match.end() + 220)
            return clean[start:end].strip()
    return clean[:380]


def build_inventory_and_manifest(pdf_paths: list[Path]) -> tuple[pd.DataFrame, pd.DataFrame]:
    inventory_rows: list[dict] = []
    manifest_rows: list[dict] = []
    for path in pdf_paths:
        inferred_date = infer_date_from_filename(path.name)
        inferred_year = inferred_date[:4] if inferred_date else infer_year_from_name(path.name)
        inferred_half = infer_half_from_date_str(inferred_date)
        inventory_rows.append(
            {
                "file_name": path.name,
                "file_path": rel(path),
                "size_bytes": path.stat().st_size,
                "inferred_date_from_filename": inferred_date,
                "folder_location": rel(path.parent),
                "inside_correct_folder": path.parent.resolve() == PRESS_RELEASE_DIR.resolve(),
            }
        )
        manifest_rows.append(
            {
                "original_file_name": path.name,
                "original_path": rel(path),
                "inferred_date_from_filename": inferred_date,
                "inferred_year": inferred_year,
                "inferred_half": inferred_half,
                "suggested_normalized_name": suggested_normalized_name(path, inferred_date),
                "physical_rename_required": False,
            }
        )
    return pd.DataFrame(inventory_rows), pd.DataFrame(manifest_rows)


def build_relevance_and_snippets(inventory: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    audit_rows: list[dict] = []
    snippet_rows: list[dict] = []
    for _, record in inventory.iterrows():
        path = ROOT / str(record["file_path"]).replace("/", "\\")
        text, extraction_status, page_count = extract_pdf_text(path)
        hit_map = keyword_hits(text, str(record["file_name"]))
        families = detect_index_families(text, str(record["file_name"]))
        effective_date = infer_effective_date(text)
        publish_date = str(record["inferred_date_from_filename"] or "")
        coverage_period = infer_period_label(effective_date) or infer_period_label(publish_date)
        relevance = classify_relevance(hit_map, families, extraction_status, text)
        matched_keywords = [key for key, hit in hit_map.items() if hit]
        target_families = [f for f in families if f in TARGET_INDEX_FAMILIES]
        broad_market_scope = (
            hit_map["broad_market_indices"]
            or hit_map["semi_annual_review"]
            or hit_map["periodic_review"]
        )
        target_families_covered = TARGET_INDEX_FAMILIES if broad_market_scope and target_families else target_families
        audit_rows.append(
            {
                "file_name": record["file_name"],
                "file_path": record["file_path"],
                "page_count": page_count,
                "text_extraction_status": extraction_status,
                "relevance_class": relevance,
                "index_families_detected": ";".join(families),
                "target_index_families_covered": ";".join(target_families_covered),
                "matched_keywords": ";".join(matched_keywords),
                "publish_date_inferred": publish_date,
                "effective_date_extracted": effective_date,
                "coverage_period": coverage_period,
                "inside_correct_folder": record["inside_correct_folder"],
                "broad_market_scope_detected": bool(broad_market_scope),
                "sample_excerpt": re.sub(r"\s+", " ", text[:320]).strip(),
            }
        )
        if relevance in {"HIGH_RELEVANCE_RECONSTITUTION", "MEDIUM_RELEVANCE_INDEX_CHANGE"}:
            snippet_rows.append(
                {
                    "file_name": record["file_name"],
                    "inferred_date": effective_date or publish_date,
                    "relevance": relevance,
                    "matched_keywords": ";".join(matched_keywords),
                    "snippet": extract_snippet(text, matched_keywords),
                }
            )
    relevance = pd.DataFrame(audit_rows).sort_values(
        ["coverage_period", "relevance_class", "file_name"],
        ascending=[True, True, True],
    ).reset_index(drop=True)
    snippets = pd.DataFrame(snippet_rows)
    return relevance, snippets


def expected_period_rows() -> list[dict]:
    rows: list[dict] = []
    for year in TARGET_YEARS:
        for half in ("H1", "H2"):
            period = f"{year}_{half}"
            applicable = not (year > CURRENT_DATE.year or (year == CURRENT_DATE.year and half == "H2" and CURRENT_DATE.month < 7))
            rows.append(
                {
                    "expected_period": period,
                    "period_applicability": "APPLICABLE" if applicable else "NOT_APPLICABLE",
                }
            )
    return rows


def build_coverage_matrix(relevance: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    work = relevance.copy()
    work["covered_families"] = work["target_index_families_covered"].fillna("").map(
        lambda x: [p for p in str(x).split(";") if p]
    )
    for base in expected_period_rows():
        period = base["expected_period"]
        for family in TARGET_INDEX_FAMILIES:
            if base["period_applicability"] == "NOT_APPLICABLE":
                rows.append(
                    {
                        "expected_period": period,
                        "index_family": family,
                        "period_applicability": base["period_applicability"],
                        "coverage_status": "NOT_APPLICABLE",
                        "matching_files": "",
                        "highest_relevance_found": "",
                        "notes": "Future or not-yet-applicable period.",
                    }
                )
                continue

            candidates = work[
                (work["coverage_period"] == period)
                & work["covered_families"].map(lambda fams: family in fams)
            ]
            high = candidates[candidates["relevance_class"] == "HIGH_RELEVANCE_RECONSTITUTION"]
            medium = candidates[candidates["relevance_class"] == "MEDIUM_RELEVANCE_INDEX_CHANGE"]

            if not high.empty:
                status = "COVERED_BY_HIGH_RELEVANCE_PDF"
                matched = ";".join(sorted(high["file_name"].unique()))
                highest = "HIGH_RELEVANCE_RECONSTITUTION"
                notes = "Semiannual or broad-market change PDF available."
            elif not medium.empty:
                status = "POSSIBLY_COVERED_BY_MEDIUM_RELEVANCE_PDF"
                matched = ";".join(sorted(medium["file_name"].unique()))
                highest = "MEDIUM_RELEVANCE_INDEX_CHANGE"
                notes = "Index change PDF exists but broad-market coverage confidence is lower."
            else:
                status = "MISSING"
                matched = ""
                highest = ""
                notes = "No high/medium relevance PDF found for this period/index family."

            rows.append(
                {
                    "expected_period": period,
                    "index_family": family,
                    "period_applicability": base["period_applicability"],
                    "coverage_status": status,
                    "matching_files": matched,
                    "highest_relevance_found": highest,
                    "notes": notes,
                }
            )
    return pd.DataFrame(rows)


def suggested_search_terms(period: str) -> str:
    year_str, half = period.split("_")
    month_hint = "February March" if half == "H1" else "August September"
    return (
        "site:niftyindices.com "
        f"\"replacements in indices\" \"semi-annual review\" \"broad market indices\" {year_str} {month_hint} pdf"
    )


def build_missing_and_shortlist(coverage: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    missing = coverage[coverage["coverage_status"] == "MISSING"].copy()
    if missing.empty:
        return missing, pd.DataFrame(
            columns=[
                "expected_period",
                "expected_index_families",
                "reason_missing",
                "suggested_search_terms",
                "suggested_filename",
            ]
        )

    missing["reason_missing"] = "No high/medium relevance broad-market PDF found for this period/index family."

    shortlist_rows: list[dict] = []
    for period, group in missing.groupby("expected_period"):
        families = sorted(group["index_family"].unique())
        shortlist_rows.append(
            {
                "expected_period": period,
                "expected_index_families": ";".join(families),
                "reason_missing": "Broad-market reconstitution PDF missing for one or more target NIFTY families in this period.",
                "suggested_search_terms": suggested_search_terms(period),
                "suggested_filename": f"niftyindices_{period.lower()}_broad_market_review.pdf",
            }
        )
    shortlist = pd.DataFrame(shortlist_rows).sort_values("expected_period").reset_index(drop=True)
    return missing, shortlist


def build_selected_sources(relevance: pd.DataFrame) -> pd.DataFrame:
    selected = relevance[
        relevance["relevance_class"].isin(
            ["HIGH_RELEVANCE_RECONSTITUTION", "MEDIUM_RELEVANCE_INDEX_CHANGE"]
        )
    ].copy()
    if selected.empty:
        return pd.DataFrame(
            columns=[
                "period",
                "file_name",
                "file_path",
                "relevance",
                "confidence",
                "index_families_detected",
                "extraction_status",
            ]
        )
    confidence_map = {
        "HIGH_RELEVANCE_RECONSTITUTION": "HIGH",
        "MEDIUM_RELEVANCE_INDEX_CHANGE": "MEDIUM",
    }
    selected["period"] = selected["coverage_period"]
    selected["relevance"] = selected["relevance_class"]
    selected["confidence"] = selected["relevance"].map(confidence_map).fillna("LOW")
    selected["extraction_status"] = selected["text_extraction_status"]
    return selected[
        [
            "period",
            "file_name",
            "file_path",
            "relevance",
            "confidence",
            "index_families_detected",
            "extraction_status",
        ]
    ].sort_values(["period", "relevance", "file_name"]).reset_index(drop=True)


def write_report(
    inventory: pd.DataFrame,
    relevance: pd.DataFrame,
    coverage: pd.DataFrame,
    missing: pd.DataFrame,
    shortlist: pd.DataFrame,
    selected_sources: pd.DataFrame,
) -> None:
    text_extracted = int((relevance["text_extraction_status"] == "TEXT_EXTRACTED").sum()) if not relevance.empty else 0
    high_count = int((relevance["relevance_class"] == "HIGH_RELEVANCE_RECONSTITUTION").sum()) if not relevance.empty else 0
    medium_count = int((relevance["relevance_class"] == "MEDIUM_RELEVANCE_INDEX_CHANGE").sum()) if not relevance.empty else 0
    covered_periods = sorted(
        coverage[coverage["coverage_status"] == "COVERED_BY_HIGH_RELEVANCE_PDF"]["expected_period"].unique().tolist()
    )
    maybe_periods = sorted(
        coverage[coverage["coverage_status"] == "POSSIBLY_COVERED_BY_MEDIUM_RELEVANCE_PDF"]["expected_period"].unique().tolist()
    )
    missing_periods = sorted(missing["expected_period"].unique().tolist()) if not missing.empty else []
    source_inventory_note = (
        "Existing pit_source_inventory.csv was present."
        if SOURCE_INVENTORY_CSV.exists()
        else "No existing pit_source_inventory.csv was present."
    )

    lines = [
        "# PIT Press Release PDF Triage",
        "",
        "Data discovery / parser support only. This triage does not enable live trading, place orders, call broker/execution_router, mutate production JSON state, or modify live strategy logic.",
        "",
        "## Executive Summary",
        f"- PDFs found: **{len(inventory)}**",
        f"- Text extracted successfully: **{text_extracted}**",
        f"- High relevance PDFs: **{high_count}**",
        f"- Medium relevance PDFs: **{medium_count}**",
        f"- Manual renaming required: **No**",
        f"- Covered periods: **{', '.join(covered_periods) if covered_periods else 'None'}**",
        f"- Possibly covered periods: **{', '.join(maybe_periods) if maybe_periods else 'None'}**",
        f"- Missing periods: **{', '.join(missing_periods) if missing_periods else 'None'}**",
        f"- {source_inventory_note}",
        "",
        "## Highest-Value Selected Sources",
        markdown_table(selected_sources, max_rows=40),
        "",
        "## Coverage Matrix (covered or possible only)",
        markdown_table(
            coverage[
                coverage["coverage_status"].isin(
                    ["COVERED_BY_HIGH_RELEVANCE_PDF", "POSSIBLY_COVERED_BY_MEDIUM_RELEVANCE_PDF"]
                )
            ][["expected_period", "index_family", "coverage_status", "matching_files"]],
            max_rows=60,
        ),
        "",
        "## Missing Period Download Shortlist",
        markdown_table(shortlist, max_rows=40),
        "",
        "## PIT Loader Impact",
        "- This triage eliminates manual renaming by generating a normalized manifest only.",
        "- Selected-source handoff is machine-readable for `build_pit_universe.py`.",
        "- PIT membership rows are not invented here; table extraction may still require manual extraction.",
        "",
        "## Exact Next Task",
        "Use the selected-source manifest to attempt targeted table extraction from the high/medium relevance PDFs. If table structure is not reliably parseable, keep PIT membership rows at zero and mark `MANUAL_TABLE_EXTRACTION_REQUIRED` honestly.",
        "",
        "Generated: " + datetime.now().isoformat(timespec="seconds"),
    ]
    REPORT_OUT.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pdf_paths = discover_pdf_paths()
    inventory, manifest = build_inventory_and_manifest(pdf_paths)
    relevance, snippets = build_relevance_and_snippets(inventory)
    coverage = build_coverage_matrix(relevance)
    missing, shortlist = build_missing_and_shortlist(coverage)
    selected_sources = build_selected_sources(relevance)

    inventory.to_csv(INVENTORY_OUT, index=False)
    manifest.to_csv(MANIFEST_OUT, index=False)
    relevance.to_csv(RELEVANCE_OUT, index=False)
    coverage.to_csv(COVERAGE_OUT, index=False)
    missing.to_csv(MISSING_OUT, index=False)
    shortlist.to_csv(SHORTLIST_OUT, index=False)
    snippets.to_csv(SNIPPETS_OUT, index=False)
    selected_sources.to_csv(SELECTED_SOURCES_OUT, index=False)
    write_report(inventory, relevance, coverage, missing, shortlist, selected_sources)

    print("=" * 72)
    print(" PIT Press Release PDF Triage")
    print("=" * 72)
    print(f"PDFs inventoried: {len(inventory)}")
    print(f"High relevance PDFs: {(relevance['relevance_class'] == 'HIGH_RELEVANCE_RECONSTITUTION').sum() if not relevance.empty else 0}")
    print(f"Medium relevance PDFs: {(relevance['relevance_class'] == 'MEDIUM_RELEVANCE_INDEX_CHANGE').sum() if not relevance.empty else 0}")
    print(f"Outputs written to: {OUT_DIR}")
    print("=" * 72)


if __name__ == "__main__":
    main()
