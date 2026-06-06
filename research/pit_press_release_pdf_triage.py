from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pandas as pd

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover - optional dependency
    PdfReader = None


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "pit_universe_raw"
PRESS_RELEASE_DIR = RAW_DIR / "niftyindices_press_releases"
OUT_DIR = ROOT / "reports" / "pit_universe"
SOURCE_INVENTORY_CSV = OUT_DIR / "pit_source_inventory.csv"
BUILD_PIT_UNIVERSE_PY = ROOT / "research" / "build_pit_universe.py"

INVENTORY_OUT = OUT_DIR / "pit_press_release_pdf_inventory.csv"
RELEVANCE_OUT = OUT_DIR / "pit_press_release_relevance_audit.csv"
COVERAGE_OUT = OUT_DIR / "pit_press_release_coverage_matrix.csv"
MISSING_OUT = OUT_DIR / "pit_press_release_missing_periods.csv"
SHORTLIST_OUT = OUT_DIR / "pit_press_release_download_shortlist.csv"
REPORT_OUT = OUT_DIR / "pit_press_release_triage_report.md"

CURRENT_DATE = date(2026, 6, 7)
TARGET_YEARS = range(2020, 2027)
INDEX_FAMILIES = ["NIFTY_50", "NIFTY_100", "NIFTY_200", "NIFTY_500"]

FILE_DATE_RE = re.compile(r"ind_prs(?P<dd>\d{2})(?P<mm>\d{2})(?P<yyyy>\d{4})", re.IGNORECASE)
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
}

KEYWORD_PATTERNS = {
    "index_reconstitution": r"index\s+reconstitution|reconstitution",
    "replacement_of_stocks": r"replacement\s+of\s+stocks|replacements\s+in\s+indices|replacement\s+in\s+indices",
    "change_in_constituents": r"change\s+in\s+constituents",
    "inclusion": r"\binclusion\b|\bincluded\b",
    "exclusion": r"\bexclusion\b|\bexcluded\b",
    "addition": r"\baddition\b|\badditions\b",
    "deletion": r"\bdeletion\b|\bdeletions\b",
    "semi_annual_review": r"semi[\s-]?annual\s+review",
    "index_maintenance_sub_committee": r"index\s+maintenance\s+sub[\s-]?committee",
    "broad_market_indices": r"broad\s+market\s+indices",
    "periodic_review": r"periodic\s+review",
    "quarterly_review": r"quarterly\s+review",
    "monthly_review": r"monthly\s+review",
    "corporate_action_adjustment": r"corporate\s+action\s+adjustment|demerger",
    "continued_eligibility": r"continued\s+eligibility",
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
    dd = int(match.group("dd"))
    mm = int(match.group("mm"))
    yyyy = int(match.group("yyyy"))
    try:
        return date(yyyy, mm, dd).isoformat()
    except ValueError:
        return ""


def extract_pdf_text(path: Path) -> tuple[str, str, int]:
    if PdfReader is None:
        return "", "TEXT_EXTRACTION_FAILED", 0
    try:
        reader = PdfReader(str(path))
        page_count = len(reader.pages)
        text_parts: list[str] = []
        for page in reader.pages:
            text_parts.append(page.extract_text() or "")
        text = "\n".join(text_parts).strip()
        if not text:
            return "", "TEXT_EXTRACTION_FAILED", page_count
        return text, "TEXT_EXTRACTED", page_count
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
    month_name = match.group("month").lower()
    mm = MONTH_NAME_TO_NUM.get(month_name)
    if mm is None:
        return ""
    dd = int(match.group("day"))
    yyyy = int(match.group("year"))
    try:
        return date(yyyy, mm, dd).isoformat()
    except ValueError:
        return ""


def infer_period_label(candidate_date: str) -> str:
    if not candidate_date:
        return ""
    ts = pd.to_datetime(candidate_date, errors="coerce")
    if pd.isna(ts):
        return ""
    half = "H1" if ts.month <= 6 else "H2"
    return f"{ts.year}_{half}"


def classify_relevance(hit_map: dict[str, bool], families: list[str], extraction_status: str, text: str) -> str:
    if extraction_status != "TEXT_EXTRACTED":
        return "TEXT_EXTRACTION_FAILED"

    broad_review = hit_map["semi_annual_review"] and hit_map["broad_market_indices"]
    family_count = len([f for f in families if f in INDEX_FAMILIES])
    has_membership_language = any(
        hit_map[key]
        for key in [
            "index_reconstitution",
            "replacement_of_stocks",
            "change_in_constituents",
            "inclusion",
            "exclusion",
            "addition",
            "deletion",
        ]
    )
    lower_text = text.lower()
    mentions_equal_weight_only = "equal weight" in lower_text and family_count == 1 and "nifty 50" in lower_text and "broad market indices" not in lower_text

    if broad_review and family_count >= 1:
        return "HIGH_RELEVANCE_RECONSTITUTION"
    if family_count >= 3 and has_membership_language and (
        hit_map["semi_annual_review"] or hit_map["periodic_review"]
    ):
        return "HIGH_RELEVANCE_RECONSTITUTION"
    if family_count >= 1 and (hit_map["corporate_action_adjustment"] or hit_map["continued_eligibility"]):
        return "POSSIBLE_RELEVANCE"
    if family_count >= 1 and has_membership_language and not mentions_equal_weight_only:
        return "POSSIBLE_RELEVANCE"
    if any(hit_map.values()):
        return "LOW_RELEVANCE_GENERAL_PRESS_RELEASE"
    return "UNKNOWN"


def inventory_pdfs() -> pd.DataFrame:
    pdf_paths = sorted(RAW_DIR.rglob("*.pdf"))
    rows: list[dict] = []
    for path in pdf_paths:
        inferred = infer_date_from_filename(path.name)
        rows.append(
            {
                "file_name": path.name,
                "file_path": rel(path),
                "size_bytes": path.stat().st_size,
                "inferred_date_from_filename": inferred,
                "folder_location": rel(path.parent),
                "inside_correct_folder": path.parent.resolve() == PRESS_RELEASE_DIR.resolve(),
            }
        )
    return pd.DataFrame(rows)


def build_relevance_audit(inventory: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for _, record in inventory.iterrows():
        path = ROOT / str(record["file_path"]).replace("/", "\\")
        text, extraction_status, page_count = extract_pdf_text(path)
        hit_map = keyword_hits(text, str(record["file_name"]))
        families = detect_index_families(text, str(record["file_name"]))
        effective_date = infer_effective_date(text)
        publish_date = str(record["inferred_date_from_filename"] or "")
        period_from_effective = infer_period_label(effective_date)
        period_from_publish = infer_period_label(publish_date)
        chosen_period = period_from_effective or period_from_publish
        relevance = classify_relevance(hit_map, families, extraction_status, text)
        keyword_list = [key for key, hit in hit_map.items() if hit]
        rows.append(
            {
                "file_name": record["file_name"],
                "file_path": record["file_path"],
                "page_count": page_count,
                "text_extraction_status": extraction_status,
                "relevance_class": relevance,
                "index_families_detected": ";".join(families),
                "keyword_hits": ";".join(keyword_list),
                "publish_date_inferred": publish_date,
                "effective_date_extracted": effective_date,
                "coverage_period": chosen_period,
                "inside_correct_folder": record["inside_correct_folder"],
                "sample_excerpt": re.sub(r"\s+", " ", text[:280]).strip(),
            }
        )
    return pd.DataFrame(rows).sort_values(["coverage_period", "file_name"]).reset_index(drop=True)


def expected_period_rows() -> list[dict]:
    rows: list[dict] = []
    for year in TARGET_YEARS:
        for half in ("H1", "H2"):
            period = f"{year}_{half}"
            if year > CURRENT_DATE.year or (year == CURRENT_DATE.year and half == "H2" and CURRENT_DATE.month < 7):
                applicability = "NOT_APPLICABLE"
            else:
                applicability = "APPLICABLE"
            for family in INDEX_FAMILIES:
                rows.append(
                    {
                        "expected_period": period,
                        "index_family": family,
                        "period_applicability": applicability,
                    }
                )
    return rows


def build_coverage_matrix(relevance: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    relevant = relevance.copy()
    relevant["families"] = relevant["index_families_detected"].fillna("").map(
        lambda x: [part for part in str(x).split(";") if part]
    )

    for base in expected_period_rows():
        period = base["expected_period"]
        family = base["index_family"]
        if base["period_applicability"] == "NOT_APPLICABLE":
            rows.append(
                {
                    **base,
                    "coverage_status": "NOT_APPLICABLE",
                    "matching_files": "",
                    "highest_relevance_found": "",
                    "notes": "Future or not-yet-applicable review period.",
                }
            )
            continue

        candidates = relevant[
            (relevant["coverage_period"] == period)
            & (
                relevant["families"].map(lambda fams: family in fams)
                | (
                    relevant["relevance_class"].eq("HIGH_RELEVANCE_RECONSTITUTION")
                    & relevant["families"].map(lambda fams: len(fams) == 0)
                )
            )
        ].copy()

        high = candidates[candidates["relevance_class"] == "HIGH_RELEVANCE_RECONSTITUTION"]
        possible = candidates[candidates["relevance_class"] == "POSSIBLE_RELEVANCE"]

        if not high.empty:
            status = "COVERED_BY_EXISTING_PDF"
            matched = ";".join(high["file_name"].tolist())
            highest = "HIGH_RELEVANCE_RECONSTITUTION"
            notes = "Broad-market or multi-family reconstitution PDF found."
        elif not possible.empty:
            status = "POSSIBLY_COVERED"
            matched = ";".join(possible["file_name"].tolist())
            highest = "POSSIBLE_RELEVANCE"
            notes = "Only possible-relevance or event-specific broad index PDF found."
        else:
            status = "MISSING"
            matched = ""
            highest = ""
            notes = "No existing PDF clearly covers this semiannual broad-market review period."

        rows.append(
            {
                **base,
                "coverage_status": status,
                "matching_files": matched,
                "highest_relevance_found": highest,
                "notes": notes,
            }
        )
    return pd.DataFrame(rows)


def shortlist_search_terms(period: str, family: str) -> str:
    year_str, half = period.split("_")
    month_hint = "February March" if half == "H1" else "August September"
    family_display = family.replace("_", " ")
    return (
        f"site:niftyindices.com press release replacements in indices "
        f"semi-annual review broad market indices {family_display} {year_str} {month_hint} pdf"
    )


def suggested_filename(period: str, family: str) -> str:
    return f"niftyindices_{period.lower()}_{family.lower()}_broad_market_review.pdf"


def build_missing_and_shortlist(coverage: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    missing = coverage[coverage["coverage_status"] == "MISSING"].copy()
    if missing.empty:
        missing["reason_missing"] = []
        missing["suggested_search_terms"] = []
        missing["suggested_filename"] = []
        return missing, missing

    missing["reason_missing"] = "No high-confidence broad-market reconstitution PDF found for this period/index family."
    missing["suggested_search_terms"] = missing.apply(
        lambda row: shortlist_search_terms(str(row["expected_period"]), str(row["index_family"])),
        axis=1,
    )
    missing["suggested_filename"] = missing.apply(
        lambda row: suggested_filename(str(row["expected_period"]), str(row["index_family"])),
        axis=1,
    )

    shortlist = missing[
        ["expected_period", "index_family", "reason_missing", "suggested_search_terms", "suggested_filename"]
    ].copy()
    return missing, shortlist


def write_report(
    inventory: pd.DataFrame,
    relevance: pd.DataFrame,
    coverage: pd.DataFrame,
    missing: pd.DataFrame,
    shortlist: pd.DataFrame,
) -> None:
    high_count = int((relevance["relevance_class"] == "HIGH_RELEVANCE_RECONSTITUTION").sum())
    possible_count = int((relevance["relevance_class"] == "POSSIBLE_RELEVANCE").sum())
    covered = coverage[coverage["coverage_status"] == "COVERED_BY_EXISTING_PDF"]
    possible_cov = coverage[coverage["coverage_status"] == "POSSIBLY_COVERED"]
    source_inventory_note = (
        "Existing PIT source inventory found."
        if SOURCE_INVENTORY_CSV.exists()
        else "No prior pit_source_inventory.csv found; triage operated directly on raw files."
    )
    lines = [
        "# PIT Press Release PDF Triage",
        "",
        "Data discovery / parser support only. This triage does not enable live trading, place orders, call broker/execution_router, mutate production JSON state, or modify live strategy logic.",
        "",
        "## Executive Summary",
        f"- PDFs found: **{len(inventory)}**",
        f"- High relevance reconstitution PDFs: **{high_count}**",
        f"- Possible relevance PDFs: **{possible_count}**",
        f"- Covered period/index combinations: **{len(covered)}**",
        f"- Possibly covered combinations: **{len(possible_cov)}**",
        f"- Missing period/index combinations: **{len(missing)}**",
        f"- {source_inventory_note}",
        "",
        "## Covered Semiannual Broad-Market Review Periods",
        markdown_table(
            coverage[coverage["coverage_status"].isin(["COVERED_BY_EXISTING_PDF", "POSSIBLY_COVERED"])][
                ["expected_period", "index_family", "coverage_status", "matching_files"]
            ],
            max_rows=40,
        ),
        "",
        "## Missing Periods",
        markdown_table(
            missing[["expected_period", "index_family", "reason_missing"]] if not missing.empty else missing,
            max_rows=40,
        ),
        "",
        "## Download Shortlist",
        markdown_table(shortlist, max_rows=40),
        "",
        "## Highest-Relevance PDFs",
        markdown_table(
            relevance[relevance["relevance_class"] == "HIGH_RELEVANCE_RECONSTITUTION"][
                ["file_name", "coverage_period", "index_families_detected", "effective_date_extracted", "keyword_hits"]
            ],
            max_rows=40,
        ),
        "",
        "## Notes",
        "- Text extraction is lightweight PDF parsing only; no OCR was performed.",
        "- Semiannual broad-market review PDFs are prioritized because they matter most for PIT constituent reconstruction of NIFTY 50/100/200/500.",
        "- Event-specific corporate action or demerger notices are retained as possible relevance but do not replace the need for core semiannual review coverage.",
    ]
    REPORT_OUT.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _ = BUILD_PIT_UNIVERSE_PY.exists()  # Explicit context touch; no mutation in this task.
    inventory = inventory_pdfs()
    relevance = build_relevance_audit(inventory)
    coverage = build_coverage_matrix(relevance)
    missing, shortlist = build_missing_and_shortlist(coverage)

    inventory.to_csv(INVENTORY_OUT, index=False)
    relevance.to_csv(RELEVANCE_OUT, index=False)
    coverage.to_csv(COVERAGE_OUT, index=False)
    missing.to_csv(MISSING_OUT, index=False)
    shortlist.to_csv(SHORTLIST_OUT, index=False)
    write_report(inventory, relevance, coverage, missing, shortlist)

    print("=" * 72)
    print(" PIT Press Release PDF Triage")
    print("=" * 72)
    print(f"PDFs inventoried: {len(inventory)}")
    print(
        "High relevance PDFs:",
        int((relevance["relevance_class"] == "HIGH_RELEVANCE_RECONSTITUTION").sum()),
    )
    print("Outputs written to:", OUT_DIR)
    print("=" * 72)


if __name__ == "__main__":
    main()
