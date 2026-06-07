"""Build a research-only PIT universe loader and Old Pool A coverage audit.

The loader is deliberately conservative: it inventories raw PIT sources, parses
only formats it can read reliably, and marks missing/unsupported inputs instead
of inventing membership evidence. It does not modify approved_universe.json or
any trading/runtime state.
"""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Iterable

import pandas as pd

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover - optional dependency
    PdfReader = None


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "pit_universe_raw"
PRESS_RELEASE_DIR = RAW_DIR / "niftyindices_press_releases"
OUT_DIR = ROOT / "reports" / "pit_universe"
DOC_PATH = ROOT / "docs" / "ops" / "OLD_POOL_A_DATA_FORENSICS_AUDIT.md"
SELECTED_PDF_SOURCES = OUT_DIR / "pit_press_release_selected_sources.csv"
PIT_RELEVANCE_AUDIT = OUT_DIR / "pit_press_release_relevance_audit.csv"

INDEX_WORKBOOK_PATH = RAW_DIR / "IndexInclExcl.xlsx"
FIGSHARE_PATH = RAW_DIR / "figshare_nifty50_weights.csv"
SYMBOL_CHANGES_PATH = RAW_DIR / "nse_symbol_changes.csv"
NAME_CHANGES_PATH = RAW_DIR / "nse_company_name_changes.csv"
DELISTED_PATH = RAW_DIR / "nse_delisted_companies.csv"

EXPECTED_SOURCES = [
    ("index_incl_excl", INDEX_WORKBOOK_PATH, "xlsx", "NSE index inclusion/exclusion workbook"),
    ("figshare_nifty50_weights", FIGSHARE_PATH, "csv", "Figshare Nifty 50 weights"),
    ("nse_symbol_changes", SYMBOL_CHANGES_PATH, "csv", "NSE symbol changes"),
    ("nse_company_name_changes", NAME_CHANGES_PATH, "csv", "NSE company name changes"),
    ("nse_delisted_companies", DELISTED_PATH, "csv", "NSE delisted companies"),
    ("niftyindices_press_releases", PRESS_RELEASE_DIR, "pdf_folder", "Nifty Indices press releases"),
]

PIT_COLUMNS = [
    "symbol",
    "company_name_raw",
    "index_name",
    "inclusion_date",
    "exclusion_date",
    "membership_start",
    "membership_end",
    "source_id",
    "source_sheet_or_file",
    "source_confidence",
    "symbol_resolution_status",
    "symbol_resolution_candidates",
    "notes",
]

LINEAGE_COLUMNS = [
    "old_symbol",
    "new_symbol",
    "effective_date",
    "change_type",
    "company_name_before",
    "company_name_after",
    "source_id",
    "source_confidence",
    "notes",
]

DELISTED_COLUMNS = [
    "symbol",
    "company_name",
    "delisting_date",
    "delisting_reason",
    "source_id",
    "source_confidence",
    "notes",
]

PROVENANCE_COLUMNS = [
    "source_id",
    "source_name",
    "file_path",
    "source_type",
    "coverage_start",
    "coverage_end",
    "indices_covered",
    "reliability_score",
    "parser_status",
    "notes",
]

SHEET_INVENTORY_COLUMNS = [
    "sheet_name",
    "standardized_index_name",
    "row_count",
    "columns",
    "sample_rows",
    "event_date_col",
    "scrip_name_col",
    "description_col",
    "parser_status",
    "notes",
]

PARSER_DEBUG_COLUMNS = [
    "parser_name",
    "subsource",
    "index_name",
    "rows_input",
    "rows_output",
    "parser_status",
    "inferred_date_columns",
    "inferred_symbol_columns",
    "sample_rows",
    "notes",
]

FIGSHARE_AUDIT_COLUMNS = [
    "file_name",
    "delimiter",
    "row_count",
    "column_count",
    "columns",
    "format_guess",
    "date_column_candidates",
    "ticker_column_candidates",
    "weight_column_candidates",
    "non_zero_weight_rows",
    "parser_status",
    "notes",
]

PDF_AUDIT_COLUMNS = [
    "file_name",
    "file_path",
    "period",
    "relevance",
    "extraction_status",
    "page_count",
    "index_families_detected",
    "matched_keywords",
    "table_extraction_status",
    "notes",
]

NAME_STOPWORDS = {
    "LIMITED",
    "LTD",
    "LTD.",
    "INDIA",
    "INDIAN",
    "CORPORATION",
    "COMPANY",
    "CO",
    "INDUSTRIES",
    "INDUSTRY",
    "SERVICES",
    "SERVICE",
    "ENTERPRISES",
    "ENTERPRISE",
    "HOLDINGS",
    "HOLDING",
    "THE",
    "OF",
    "PVT",
    "PRIVATE",
    "PLC",
}

INDEX_STANDARDIZATION = [
    ("NIFTY LARGEMIDCAP 250", "NIFTY_LARGEMIDCAP_250"),
    ("NIFTY MIDCAP LIQUID 15", "NIFTY_MIDCAP_LIQUID_15"),
    ("NIFTY100 LIQUID 15", "NIFTY100_LIQUID_15"),
    ("NIFTY DIVIDEND OPPORTUNITIES 50", "NIFTY_DIVIDEND_OPPORTUNITIES_50"),
    ("NIFTY LOW VOLATILITY 50", "NIFTY_LOW_VOLATILITY_50"),
    ("NIFTY HIGH BETA 50", "NIFTY_HIGH_BETA_50"),
    ("NIFTY GROWTH SECTORS 15", "NIFTY_GROWTH_SECTORS_15"),
    ("NIFTY QUALITY 30", "NIFTY_QUALITY_30"),
    ("NIFTY NEXT 50", "NIFTY_NEXT_50"),
    ("NIFTY SMALLCAP 100", "NIFTY_SMALLCAP_100"),
    ("NIFTY SMALLCAP 50", "NIFTY_SMALLCAP_50"),
    ("NIFTY MIDCAP 100", "NIFTY_MIDCAP_100"),
    ("NIFTY MIDCAP 50", "NIFTY_MIDCAP_50"),
    ("NIFTY 500", "NIFTY_500"),
    ("NIFTY 200", "NIFTY_200"),
    ("NIFTY 100", "NIFTY_100"),
    ("NIFTY 50", "NIFTY_50"),
]


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def normalize_symbol(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    text = str(value).strip().upper()
    for suffix in (".NS", ".BO"):
        if text.endswith(suffix):
            text = text[: -len(suffix)]
    return text.replace(" ", "")


def normalize_index(value: object) -> str:
    if value is None or pd.isna(value):
        return "UNKNOWN_INDEX"
    raw = re.sub(r"\s+", " ", str(value).strip().upper())
    raw = raw.replace("&", "AND")
    for pattern, replacement in INDEX_STANDARDIZATION:
        if pattern in raw:
            return replacement
    text = raw.replace("FREE FLOAT ", "")
    text = re.sub(r"[^A-Z0-9]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    return text or "UNKNOWN_INDEX"


def normalize_company_name(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    text = str(value).upper().replace("&", " AND ")
    text = re.sub(r"[^A-Z0-9 ]+", " ", text)
    tokens = [t for t in text.split() if t and t not in NAME_STOPWORDS]
    return " ".join(tokens)


def parse_datetime(value: object) -> pd.Timestamp:
    if value is None or pd.isna(value):
        return pd.NaT
    if isinstance(value, pd.Timestamp):
        return value
    text = str(value).strip()
    if not text:
        return pd.NaT
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return pd.to_datetime(text, errors="coerce", format="%Y-%m-%d")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}", text):
        return pd.to_datetime(text, errors="coerce", format="%Y-%m-%d %H:%M:%S")
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", text):
        return pd.to_datetime(text, errors="coerce", format="%m/%d/%Y")
    if re.fullmatch(r"\d{2}-[A-Za-z]{3}-\d{4}", text):
        return pd.to_datetime(text, errors="coerce", format="%d-%b-%Y")
    if re.fullmatch(r"\d{2}-\d{2}-\d{4}", text):
        return pd.to_datetime(text, errors="coerce", format="%d-%m-%Y")
    parsed = pd.to_datetime(text, errors="coerce", dayfirst=True)
    if pd.isna(parsed):
        parsed = pd.to_datetime(text, errors="coerce", dayfirst=False)
    return parsed


def parse_date(value: object) -> str:
    parsed = parse_datetime(value)
    if pd.isna(parsed):
        return ""
    return parsed.strftime("%Y-%m-%d")


def first_col(columns: Iterable[str], candidates: Iterable[str]) -> str | None:
    lower = {str(c).strip().lower(): c for c in columns}
    for cand in candidates:
        if cand.lower() in lower:
            return lower[cand.lower()]
    for cand in candidates:
        needle = cand.lower()
        for key, original in lower.items():
            if needle in key:
                return original
    return None


def safe_read_csv(path: Path, **kwargs) -> tuple[pd.DataFrame, str]:
    try:
        return pd.read_csv(path, **kwargs), "PARSED"
    except Exception as exc:
        return pd.DataFrame(), f"ERROR: {type(exc).__name__}: {exc}"


def markdown_table(df: pd.DataFrame, max_rows: int = 20) -> str:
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


def read_text_snippet(path: Path, max_chars: int = 500) -> str:
    if PdfReader is None or not path.exists():
        return ""
    try:
        reader = PdfReader(str(path))
        text = "\n".join((page.extract_text() or "") for page in reader.pages[:3])
        text = re.sub(r"\s+", " ", text).strip()
        return text[:max_chars]
    except Exception:
        return ""


def inventory_sources() -> pd.DataFrame:
    rows: list[dict] = []
    for source_id, path, source_type, source_name in EXPECTED_SOURCES:
        exists = path.exists()
        row_count = ""
        coverage_start = ""
        coverage_end = ""
        parser_available = True
        status = "MISSING_FILE"
        notes = ""

        if exists and source_type == "xlsx":
            try:
                xl = pd.ExcelFile(path, engine="openpyxl")
                row_count = len(xl.sheet_names)
                status = "PARSED"
                notes = f"Workbook sheets={len(xl.sheet_names)}."
            except Exception as exc:
                status = f"ERROR: {type(exc).__name__}: {exc}"
        elif exists and source_type == "csv":
            df, status = safe_read_csv(path)
            row_count = len(df) if not df.empty else 0
            date_cols = [c for c in df.columns if "date" in str(c).lower()]
            if date_cols and not df.empty:
                dates = df[date_cols[0]].map(parse_datetime).dropna()
                if not dates.empty:
                    coverage_start = dates.min().strftime("%Y-%m-%d")
                    coverage_end = dates.max().strftime("%Y-%m-%d")
        elif exists and source_type == "pdf_folder":
            pdfs = sorted(path.glob("*.pdf"))
            row_count = len(pdfs)
            parser_available = PdfReader is not None
            status = "PARTIAL_PARSE" if pdfs else "MISSING_FILE"
            notes = "PDFs inventoried; membership extraction is triage-gated."
        elif exists:
            status = "UNSUPPORTED_FORMAT"
            parser_available = False

        rows.append(
            {
                "source_id": source_id,
                "source_name": source_name,
                "file_path": rel(path),
                "exists": bool(exists),
                "parser_available": bool(parser_available),
                "row_or_page_count": row_count,
                "coverage_start": coverage_start,
                "coverage_end": coverage_end,
                "source_confidence": "HIGH" if exists and status == "PARSED" else "LOW",
                "parser_status": status,
                "notes": notes,
            }
        )
    return pd.DataFrame(rows)


def read_current_company_metadata() -> pd.DataFrame:
    candidates = [
        ROOT / "reports" / "fundamental_scorecard" / "fundamental_scorecard_v2.csv",
        ROOT / "reports" / "fundamental_scorecard" / "fundamental_scorecard_report.csv",
    ]
    for path in candidates:
        if path.exists():
            try:
                df = pd.read_csv(path)
                if {"ticker", "company_name"}.issubset(df.columns):
                    return df[["ticker", "company_name"]].copy()
            except Exception:
                pass
    return pd.DataFrame(columns=["ticker", "company_name"])


def read_approved_universe_symbols() -> set[str]:
    path = ROOT / "approved_universe.json"
    if not path.exists():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return set()
    symbols: set[str] = set()
    if isinstance(data, list):
        iterable = data
    elif isinstance(data, dict):
        iterable = data.values()
    else:
        iterable = []
    for item in iterable:
        if isinstance(item, str):
            symbols.add(normalize_symbol(item))
        elif isinstance(item, dict):
            for key in ("symbol", "ticker", "tradingsymbol"):
                if key in item:
                    symbols.add(normalize_symbol(item[key]))
    return {s for s in symbols if s}


def build_name_symbol_aliases() -> tuple[dict[str, set[str]], dict[str, set[str]], list[dict]]:
    alias_to_symbols: dict[str, set[str]] = {}
    symbol_to_aliases: dict[str, set[str]] = {}
    debug_rows: list[dict] = []

    def add_alias(symbol: object, name: object, source_note: str) -> None:
        sym = normalize_symbol(symbol)
        alias = normalize_company_name(name)
        if not sym or not alias:
            return
        alias_to_symbols.setdefault(alias, set()).add(sym)
        symbol_to_aliases.setdefault(sym, set()).add(alias)
        debug_rows.append(
            {
                "parser_name": "name_symbol_alias_builder",
                "subsource": source_note,
                "index_name": "",
                "rows_input": "",
                "rows_output": "",
                "parser_status": "ALIAS_ADDED",
                "inferred_date_columns": "",
                "inferred_symbol_columns": sym,
                "sample_rows": f"{alias} -> {sym}",
                "notes": "",
            }
        )

    approved = read_approved_universe_symbols()
    for symbol in sorted(approved):
        add_alias(symbol, symbol, "approved_universe_symbol_self_alias")

    metadata = read_current_company_metadata()
    for _, row in metadata.iterrows():
        add_alias(row.get("ticker"), row.get("company_name"), "current_company_metadata")

    symbol_changes, _ = safe_read_csv(
        SYMBOL_CHANGES_PATH,
        header=None,
        names=["company_name", "old_symbol", "new_symbol", "effective_date"],
    )
    for _, row in symbol_changes.iterrows():
        add_alias(row.get("old_symbol"), row.get("company_name"), "nse_symbol_changes_old")
        add_alias(row.get("new_symbol"), row.get("company_name"), "nse_symbol_changes_new")

    name_changes, _ = safe_read_csv(NAME_CHANGES_PATH)
    if not name_changes.empty:
        symbol_col = first_col(name_changes.columns, ["NCH_SYMBOL", "symbol"])
        prev_name_col = first_col(name_changes.columns, ["NCH_PREV_NAME", "prev_name", "old_name"])
        new_name_col = first_col(name_changes.columns, ["NCH_NEW_NAME", "new_name"])
        for _, row in name_changes.iterrows():
            add_alias(row.get(symbol_col), row.get(prev_name_col), "nse_company_name_changes_prev")
            add_alias(row.get(symbol_col), row.get(new_name_col), "nse_company_name_changes_new")

    delisted, _ = safe_read_csv(DELISTED_PATH)
    if not delisted.empty:
        symbol_col = first_col(delisted.columns, ["Symbol", "symbol"])
        name_col = first_col(delisted.columns, ["Company Name", "company_name", "name"])
        for _, row in delisted.iterrows():
            add_alias(row.get(symbol_col), row.get(name_col), "nse_delisted_companies")

    return alias_to_symbols, symbol_to_aliases, debug_rows


def resolve_symbol_candidates(name: object, alias_to_symbols: dict[str, set[str]]) -> tuple[str, list[str], str]:
    alias = normalize_company_name(name)
    if not alias:
        return "", [], "EMPTY_COMPANY_NAME"
    candidates = sorted(alias_to_symbols.get(alias, set()))
    if not candidates:
        return "", [], "NO_LOCAL_SYMBOL_MATCH"
    if len(candidates) == 1:
        return candidates[0], candidates, "UNIQUE_LOCAL_MATCH"
    approved = read_approved_universe_symbols()
    approved_hits = [sym for sym in candidates if sym in approved]
    if len(approved_hits) == 1:
        return approved_hits[0], candidates, "PREFERRED_APPROVED_UNIVERSE_MATCH"
    return candidates[0], candidates, "AMBIGUOUS_LOCAL_MATCH_FIRST_SYMBOL_USED"


def parse_event_type(value: object) -> str:
    text = str(value or "").strip().lower()
    if "inclusion" in text or "include" in text or "addition" in text or "added" in text:
        return "INCLUSION"
    if "exclusion" in text or "exclude" in text or "deletion" in text or "removed" in text:
        return "EXCLUSION"
    return "UNKNOWN"


def infer_sheet_index(sheet_name: str, df: pd.DataFrame) -> str:
    if "Index Name" in df.columns and not df["Index Name"].dropna().empty:
        return normalize_index(df["Index Name"].dropna().iloc[0])
    return normalize_index(sheet_name)


def pair_membership_intervals(events: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for (symbol, company_name_raw, index_name, source_sheet_or_file, status, candidates), group in events.groupby(
        [
            "symbol",
            "company_name_raw",
            "index_name",
            "source_sheet_or_file",
            "symbol_resolution_status",
            "symbol_resolution_candidates",
        ],
        dropna=False,
    ):
        if not symbol:
            continue
        work = group.sort_values("event_ts").reset_index(drop=True)
        used_exclusions: set[int] = set()
        for _, row in work[work["event_type"] == "INCLUSION"].iterrows():
            end_date = ""
            exclusion_date = ""
            for idx, ex_row in work[work["event_type"] == "EXCLUSION"].iterrows():
                if idx in used_exclusions:
                    continue
                if ex_row["event_ts"] >= row["event_ts"]:
                    used_exclusions.add(idx)
                    end_date = ex_row["event_date"]
                    exclusion_date = ex_row["event_date"]
                    break
            rows.append(
                {
                    "symbol": symbol,
                    "company_name_raw": company_name_raw,
                    "index_name": index_name,
                    "inclusion_date": row["event_date"],
                    "exclusion_date": exclusion_date,
                    "membership_start": row["event_date"],
                    "membership_end": end_date,
                    "source_id": "index_incl_excl",
                    "source_sheet_or_file": source_sheet_or_file,
                    "source_confidence": "HIGH",
                    "symbol_resolution_status": status,
                    "symbol_resolution_candidates": candidates,
                    "notes": "Interval built from workbook inclusion/exclusion event sequence.",
                }
            )
    return pd.DataFrame(rows, columns=PIT_COLUMNS)


def parse_index_incl_excl(
    path: Path,
    alias_to_symbols: dict[str, set[str]],
) -> tuple[pd.DataFrame, dict, pd.DataFrame, pd.DataFrame]:
    sheet_inventory_rows: list[dict] = []
    parser_debug_rows: list[dict] = []

    if not path.exists():
        return (
            pd.DataFrame(columns=PIT_COLUMNS),
            {"status": "MISSING_FILE", "notes": f"{path.name} not found."},
            pd.DataFrame(columns=SHEET_INVENTORY_COLUMNS),
            pd.DataFrame(columns=PARSER_DEBUG_COLUMNS),
        )

    try:
        workbook = pd.ExcelFile(path, engine="openpyxl")
    except Exception as exc:
        return (
            pd.DataFrame(columns=PIT_COLUMNS),
            {"status": f"ERROR: {type(exc).__name__}: {exc}", "notes": "Workbook unreadable."},
            pd.DataFrame(columns=SHEET_INVENTORY_COLUMNS),
            pd.DataFrame(columns=PARSER_DEBUG_COLUMNS),
        )

    event_rows: list[dict] = []
    parsed_sheet_count = 0

    for sheet_name in workbook.sheet_names:
        try:
            df = pd.read_excel(path, sheet_name=sheet_name, engine="openpyxl")
        except Exception as exc:
            sheet_inventory_rows.append(
                {
                    "sheet_name": sheet_name,
                    "standardized_index_name": normalize_index(sheet_name),
                    "row_count": 0,
                    "columns": "",
                    "sample_rows": "",
                    "event_date_col": "",
                    "scrip_name_col": "",
                    "description_col": "",
                    "parser_status": f"ERROR: {type(exc).__name__}",
                    "notes": str(exc),
                }
            )
            continue

        std_index = infer_sheet_index(sheet_name, df)
        event_date_col = first_col(df.columns, ["Event Date", "event_date", "date"])
        scrip_col = first_col(df.columns, ["Scrip Name", "scrip_name", "company_name", "security"])
        desc_col = first_col(df.columns, ["Description", "remarks", "action"])
        sample = df.head(5).to_dict("records")
        parser_status = "PARSED"
        notes = ""

        if not (event_date_col and scrip_col and desc_col):
            parser_status = "MISSING_REQUIRED_COLUMNS"
            notes = "Expected Event Date, Scrip Name, and Description columns were not all present."
        else:
            work = df.copy()
            work["event_date"] = work[event_date_col].map(parse_date)
            work["event_ts"] = work[event_date_col].map(parse_datetime)
            work["company_name_raw"] = work[scrip_col].astype(str).str.strip()
            work["event_type"] = work[desc_col].map(parse_event_type)
            work["index_name"] = work["Index Name"].map(normalize_index) if "Index Name" in work.columns else std_index
            work["index_name"] = work["index_name"].replace("", std_index).fillna(std_index)
            work = work[(work["event_ts"].notna()) & (work["company_name_raw"] != "")]
            resolved = work["company_name_raw"].map(lambda x: resolve_symbol_candidates(x, alias_to_symbols))
            work["symbol"] = resolved.map(lambda x: x[0])
            work["symbol_candidates"] = resolved.map(lambda x: "|".join(x[1]))
            work["resolution_status"] = resolved.map(lambda x: x[2])
            unresolved_count = int((work["symbol"] == "").sum())
            parsed_sheet_count += 1
            notes = f"Resolved {len(work) - unresolved_count}/{len(work)} event rows to symbols."
            for _, row in work.iterrows():
                event_rows.append(
                    {
                        "symbol": row["symbol"],
                        "company_name_raw": row["company_name_raw"],
                        "index_name": row["index_name"],
                        "event_date": row["event_date"],
                        "event_ts": row["event_ts"],
                        "event_type": row["event_type"],
                        "source_sheet_or_file": sheet_name,
                        "symbol_resolution_status": row["resolution_status"],
                        "symbol_resolution_candidates": row["symbol_candidates"],
                    }
                )
            parser_debug_rows.append(
                {
                    "parser_name": "index_incl_excl",
                    "subsource": sheet_name,
                    "index_name": std_index,
                    "rows_input": len(df),
                    "rows_output": len(work),
                    "parser_status": parser_status,
                    "inferred_date_columns": event_date_col or "",
                    "inferred_symbol_columns": scrip_col or "",
                    "sample_rows": json.dumps(sample[:2], default=str)[:500],
                    "notes": notes,
                }
            )

        sheet_inventory_rows.append(
            {
                "sheet_name": sheet_name,
                "standardized_index_name": std_index,
                "row_count": len(df),
                "columns": "|".join(map(str, df.columns)),
                "sample_rows": json.dumps(sample[:2], default=str)[:500],
                "event_date_col": event_date_col or "",
                "scrip_name_col": scrip_col or "",
                "description_col": desc_col or "",
                "parser_status": parser_status,
                "notes": notes,
            }
        )

    events_df = pd.DataFrame(event_rows)
    membership = pair_membership_intervals(events_df) if not events_df.empty else pd.DataFrame(columns=PIT_COLUMNS)
    summary = {
        "status": "PARSED" if not membership.empty else "PARTIAL_PARSE",
        "notes": (
            f"Parsed {parsed_sheet_count}/{len(workbook.sheet_names)} sheets; "
            f"built {len(membership)} membership intervals from workbook events."
        ),
    }
    return (
        membership,
        summary,
        pd.DataFrame(sheet_inventory_rows, columns=SHEET_INVENTORY_COLUMNS),
        pd.DataFrame(parser_debug_rows, columns=PARSER_DEBUG_COLUMNS),
    )


def sniff_delimiter(path: Path) -> str:
    try:
        sample = path.read_text(encoding="utf-8", errors="ignore")[:4096]
        return csv.Sniffer().sniff(sample).delimiter
    except Exception:
        return ","


def parse_figshare_weights(path: Path) -> tuple[pd.DataFrame, dict, pd.DataFrame, pd.DataFrame]:
    audit_rows: list[dict] = []
    parser_debug_rows: list[dict] = []

    if not path.exists():
        audit = pd.DataFrame(
            [
                {
                    "file_name": path.name,
                    "delimiter": "",
                    "row_count": 0,
                    "column_count": 0,
                    "columns": "",
                    "format_guess": "MISSING_FILE",
                    "date_column_candidates": "",
                    "ticker_column_candidates": "",
                    "weight_column_candidates": "",
                    "non_zero_weight_rows": 0,
                    "parser_status": "MISSING_FILE",
                    "notes": f"{path.name} not found.",
                }
            ],
            columns=FIGSHARE_AUDIT_COLUMNS,
        )
        return pd.DataFrame(columns=PIT_COLUMNS), {"status": "MISSING_FILE", "notes": f"{path.name} not found."}, audit, pd.DataFrame(columns=PARSER_DEBUG_COLUMNS)

    delimiter = sniff_delimiter(path)
    df, status = safe_read_csv(path, sep=delimiter)
    if df.empty:
        audit = pd.DataFrame(
            [
                {
                    "file_name": path.name,
                    "delimiter": delimiter,
                    "row_count": 0,
                    "column_count": 0,
                    "columns": "",
                    "format_guess": "UNREADABLE",
                    "date_column_candidates": "",
                    "ticker_column_candidates": "",
                    "weight_column_candidates": "",
                    "non_zero_weight_rows": 0,
                    "parser_status": status,
                    "notes": "CSV could not be read into a non-empty frame.",
                }
            ],
            columns=FIGSHARE_AUDIT_COLUMNS,
        )
        return pd.DataFrame(columns=PIT_COLUMNS), {"status": status, "notes": "CSV unreadable."}, audit, pd.DataFrame(columns=PARSER_DEBUG_COLUMNS)

    columns = [str(c) for c in df.columns]
    lower_columns = [c.lower() for c in columns]
    date_candidates = [c for c in columns if any(token in c.lower() for token in ["date", "month", "period", "as_of"])]
    ticker_candidates = [c for c in columns if any(token in c.lower() for token in ["symbol", "ticker", "constituent", "security", "stock"])]
    weight_candidates = [c for c in columns if "weight" in c.lower() or c.lower() == "wt"]
    html_like = any("<b>" in c.lower() for c in columns)
    format_guess = "UNKNOWN"
    parser_status = "PARTIAL_PARSE"
    notes = ""
    membership_rows: list[dict] = []

    if date_candidates and weight_candidates and ticker_candidates:
        format_guess = "LONG_WEIGHT_TABLE"
        date_col = date_candidates[0]
        ticker_col = ticker_candidates[0]
        weight_col = weight_candidates[0]
        work = df.copy()
        work["_date"] = work[date_col].map(parse_datetime)
        work["_symbol"] = work[ticker_col].map(normalize_symbol)
        work["_weight"] = pd.to_numeric(work[weight_col], errors="coerce")
        work = work[(work["_date"].notna()) & (work["_symbol"] != "") & (work["_weight"].fillna(0).gt(0))]
        for symbol, group in work.groupby("_symbol"):
            membership_rows.append(
                {
                    "symbol": symbol,
                    "company_name_raw": "",
                    "index_name": "NIFTY_50",
                    "inclusion_date": group["_date"].min().strftime("%Y-%m-%d"),
                    "exclusion_date": "",
                    "membership_start": group["_date"].min().strftime("%Y-%m-%d"),
                    "membership_end": group["_date"].max().strftime("%Y-%m-%d"),
                    "source_id": "figshare_nifty50_weights",
                    "source_sheet_or_file": path.name,
                    "source_confidence": "HIGH",
                    "symbol_resolution_status": "DIRECT_SYMBOL_FROM_FILE",
                    "symbol_resolution_candidates": symbol,
                    "notes": "Long-format weight table; non-zero weights compressed to interval.",
                }
            )
        parser_status = "PARSED" if membership_rows else "PARTIAL_PARSE"
        notes = f"Parsed long-format weights with {len(membership_rows)} membership rows."
    elif date_candidates and len(columns) > 2:
        format_guess = "WIDE_WEIGHT_MATRIX"
        date_col = date_candidates[0]
        work = df.copy()
        work["_date"] = work[date_col].map(parse_datetime)
        for col in columns:
            if col == date_col:
                continue
            weights = pd.to_numeric(work[col], errors="coerce")
            member_dates = work.loc[work["_date"].notna() & weights.fillna(0).gt(0), "_date"]
            symbol = normalize_symbol(col)
            if symbol and not member_dates.empty:
                membership_rows.append(
                    {
                        "symbol": symbol,
                        "company_name_raw": "",
                        "index_name": "NIFTY_50",
                        "inclusion_date": member_dates.min().strftime("%Y-%m-%d"),
                        "exclusion_date": "",
                        "membership_start": member_dates.min().strftime("%Y-%m-%d"),
                        "membership_end": member_dates.max().strftime("%Y-%m-%d"),
                        "source_id": "figshare_nifty50_weights",
                        "source_sheet_or_file": path.name,
                        "source_confidence": "HIGH",
                        "symbol_resolution_status": "DIRECT_SYMBOL_FROM_HEADER",
                        "symbol_resolution_candidates": symbol,
                        "notes": "Wide-format weight matrix; non-zero weights compressed to interval.",
                    }
                )
        parser_status = "PARSED" if membership_rows else "PARTIAL_PARSE"
        notes = f"Parsed wide-format weights with {len(membership_rows)} membership rows."
    else:
        format_guess = "UNRELATED_NON_WEIGHT_TABLE" if html_like else "UNKNOWN_NON_WEIGHT_TABLE"
        parser_status = "WRONG_FORMAT_UNRELATED_TABLE" if html_like else "PARTIAL_PARSE"
        notes = (
            "CSV structure looks unrelated to index weights. "
            "It contains HTML-like headers and no usable date/ticker/weight schema."
            if html_like
            else "No reliable long or wide weight schema inferred."
        )

    non_zero_weight_rows = 0
    if not df.empty:
        numeric = df.apply(pd.to_numeric, errors="coerce")
        non_zero_weight_rows = int(numeric.fillna(0).ne(0).any(axis=1).sum())

    audit_rows.append(
        {
            "file_name": path.name,
            "delimiter": delimiter,
            "row_count": len(df),
            "column_count": len(df.columns),
            "columns": "|".join(columns),
            "format_guess": format_guess,
            "date_column_candidates": "|".join(date_candidates),
            "ticker_column_candidates": "|".join(ticker_candidates),
            "weight_column_candidates": "|".join(weight_candidates),
            "non_zero_weight_rows": non_zero_weight_rows,
            "parser_status": parser_status,
            "notes": notes,
        }
    )
    parser_debug_rows.append(
        {
            "parser_name": "figshare_nifty50_weights",
            "subsource": path.name,
            "index_name": "NIFTY_50",
            "rows_input": len(df),
            "rows_output": len(membership_rows),
            "parser_status": parser_status,
            "inferred_date_columns": "|".join(date_candidates),
            "inferred_symbol_columns": "|".join(ticker_candidates),
            "sample_rows": json.dumps(df.head(2).to_dict("records"), default=str)[:500],
            "notes": notes,
        }
    )
    return (
        pd.DataFrame(membership_rows, columns=PIT_COLUMNS),
        {"status": parser_status, "notes": notes},
        pd.DataFrame(audit_rows, columns=FIGSHARE_AUDIT_COLUMNS),
        pd.DataFrame(parser_debug_rows, columns=PARSER_DEBUG_COLUMNS),
    )


def parse_symbol_changes(path: Path, source_id: str, change_type: str) -> tuple[pd.DataFrame, dict]:
    if not path.exists():
        return pd.DataFrame(columns=LINEAGE_COLUMNS), {"status": "MISSING_FILE", "notes": f"{path.name} not found."}

    if source_id == "nse_symbol_changes":
        df, status = safe_read_csv(path, header=None, names=["company_name", "old_symbol", "new_symbol", "effective_date"])
        cols = list(df.columns)
        old_col, new_col, date_col = "old_symbol", "new_symbol", "effective_date"
        before_col, after_col = "company_name", "company_name"
    else:
        df, status = safe_read_csv(path)
        cols = list(df.columns)
        old_col = first_col(cols, ["old_symbol", "old symbol", "symbol_old", "previous_symbol", "from_symbol", "symbol", "NCH_SYMBOL"])
        new_col = first_col(cols, ["new_symbol", "new symbol", "symbol_new", "to_symbol", "NCH_SYMBOL"])
        date_col = first_col(cols, ["effective_date", "date", "change_date", "NCH_DT"])
        before_col = first_col(cols, ["company_name_before", "old_name", "old company name", "previous_name", "NCH_PREV_NAME"])
        after_col = first_col(cols, ["company_name_after", "new_name", "new company name", "NCH_NEW_NAME"])

    if df.empty:
        return pd.DataFrame(columns=LINEAGE_COLUMNS), {"status": status, "notes": "No readable rows."}

    rows: list[dict] = []
    for _, row in df.iterrows():
        old_symbol = normalize_symbol(row.get(old_col)) if old_col else ""
        new_symbol = normalize_symbol(row.get(new_col)) if new_col else ""
        if not old_symbol and not new_symbol:
            continue
        rows.append(
            {
                "old_symbol": old_symbol,
                "new_symbol": new_symbol,
                "effective_date": parse_date(row.get(date_col)) if date_col else "",
                "change_type": change_type,
                "company_name_before": row.get(before_col, "") if before_col else "",
                "company_name_after": row.get(after_col, "") if after_col else "",
                "source_id": source_id,
                "source_confidence": "MEDIUM",
                "notes": "Parsed from local change-map CSV without inventing lineage.",
            }
        )

    parser_status = "PARSED" if rows else "PARTIAL_PARSE"
    return pd.DataFrame(rows, columns=LINEAGE_COLUMNS), {"status": parser_status, "notes": f"Parsed {len(rows)} lineage rows."}


def parse_delisted(path: Path) -> tuple[pd.DataFrame, dict]:
    if not path.exists():
        return pd.DataFrame(columns=DELISTED_COLUMNS), {"status": "MISSING_FILE", "notes": f"{path.name} not found."}
    df, status = safe_read_csv(path)
    if df.empty:
        return pd.DataFrame(columns=DELISTED_COLUMNS), {"status": status, "notes": "No readable rows."}
    symbol_col = first_col(df.columns, ["Symbol", "symbol", "ticker"])
    name_col = first_col(df.columns, ["Company Name", "company_name", "name"])
    date_col = first_col(df.columns, ["Delisted Date", "delisting_date", "date"])
    reason_col = first_col(df.columns, ["Type of Delisting", "delisting_reason", "reason"])
    rows: list[dict] = []
    for _, row in df.iterrows():
        symbol = normalize_symbol(row.get(symbol_col)) if symbol_col else ""
        if not symbol:
            continue
        rows.append(
            {
                "symbol": symbol,
                "company_name": row.get(name_col, "") if name_col else "",
                "delisting_date": parse_date(row.get(date_col)) if date_col else "",
                "delisting_reason": row.get(reason_col, "") if reason_col else "",
                "source_id": "nse_delisted_companies",
                "source_confidence": "MEDIUM",
                "notes": "Parsed from local delisted-companies CSV.",
            }
        )
    parser_status = "PARSED" if rows else "PARTIAL_PARSE"
    return pd.DataFrame(rows, columns=DELISTED_COLUMNS), {"status": parser_status, "notes": f"Parsed {len(rows)} delisted rows."}


def parse_press_releases() -> tuple[pd.DataFrame, list[dict], pd.DataFrame]:
    pdf_audit_rows: list[dict] = []
    provenance_rows: list[dict] = []

    if not SELECTED_PDF_SOURCES.exists():
        return pd.DataFrame(columns=PIT_COLUMNS), provenance_rows, pd.DataFrame(columns=PDF_AUDIT_COLUMNS)

    try:
        selected = pd.read_csv(SELECTED_PDF_SOURCES)
    except Exception as exc:
        note = f"Could not read selected-source manifest: {type(exc).__name__}: {exc}"
        pdf_audit = pd.DataFrame(
            [
                {
                    "file_name": SELECTED_PDF_SOURCES.name,
                    "file_path": rel(SELECTED_PDF_SOURCES),
                    "period": "",
                    "relevance": "",
                    "extraction_status": "ERROR",
                    "page_count": 0,
                    "index_families_detected": "",
                    "matched_keywords": "",
                    "table_extraction_status": "MANIFEST_UNREADABLE",
                    "notes": note,
                }
            ],
            columns=PDF_AUDIT_COLUMNS,
        )
        return pd.DataFrame(columns=PIT_COLUMNS), provenance_rows, pdf_audit

    relevance_lookup: dict[str, dict] = {}
    if PIT_RELEVANCE_AUDIT.exists():
        try:
            relevance = pd.read_csv(PIT_RELEVANCE_AUDIT)
            for _, row in relevance.iterrows():
                relevance_lookup[str(row.get("file_path", ""))] = row.to_dict()
        except Exception:
            relevance_lookup = {}

    for _, row in selected.iterrows():
        file_path = ROOT / str(row.get("file_path", "")).replace("/", "\\")
        relevance_row = relevance_lookup.get(str(row.get("file_path", "")), {})
        extraction_status = str(row.get("extraction_status", "")) or str(relevance_row.get("text_extraction_status", "UNKNOWN"))
        matched_keywords = str(relevance_row.get("matched_keywords", ""))
        page_count = 0
        snippet = ""
        if PdfReader is not None and file_path.exists():
            try:
                reader = PdfReader(str(file_path))
                page_count = len(reader.pages)
                snippet = read_text_snippet(file_path)
            except Exception:
                extraction_status = "TEXT_EXTRACTION_FAILED"
        table_status = "MANUAL_TABLE_EXTRACTION_REQUIRED"
        notes = (
            "Selected by triage manifest. Text is readable, but no reliable local PDF table extractor "
            "is available in the bundled runtime, so membership rows are not invented."
        )
        pdf_audit_rows.append(
            {
                "file_name": row.get("file_name", ""),
                "file_path": row.get("file_path", ""),
                "period": row.get("period", ""),
                "relevance": row.get("relevance", ""),
                "extraction_status": extraction_status,
                "page_count": page_count,
                "index_families_detected": row.get("index_families_detected", ""),
                "matched_keywords": matched_keywords,
                "table_extraction_status": table_status,
                "notes": f"{notes} snippet={snippet[:240]}",
            }
        )
        provenance_rows.append(
            {
                "source_id": f"press_release_{Path(str(row.get('file_name', 'unknown'))).stem}",
                "source_name": "Nifty Indices press release PDF",
                "file_path": row.get("file_path", ""),
                "source_type": "pdf",
                "coverage_start": "",
                "coverage_end": "",
                "indices_covered": row.get("index_families_detected", ""),
                "reliability_score": 0.35,
                "parser_status": table_status,
                "notes": notes,
            }
        )

    return pd.DataFrame(columns=PIT_COLUMNS), provenance_rows, pd.DataFrame(pdf_audit_rows, columns=PDF_AUDIT_COLUMNS)


def build_source_provenance(inventory: pd.DataFrame, parser_notes: dict[str, dict], extra_rows: list[dict]) -> pd.DataFrame:
    rows: list[dict] = []
    for _, record in inventory.iterrows():
        source_id = record["source_id"]
        note = parser_notes.get(source_id, {})
        status = note.get("status", record.get("parser_status", "UNKNOWN"))
        rows.append(
            {
                "source_id": source_id,
                "source_name": record.get("source_name", ""),
                "file_path": record.get("file_path", ""),
                "source_type": "raw_source",
                "coverage_start": record.get("coverage_start", ""),
                "coverage_end": record.get("coverage_end", ""),
                "indices_covered": note.get("indices_covered", "UNKNOWN"),
                "reliability_score": 0.9 if status == "PARSED" else 0.3,
                "parser_status": status,
                "notes": note.get("notes", record.get("notes", "")),
            }
        )
    rows.extend(extra_rows)
    return pd.DataFrame(rows, columns=PROVENANCE_COLUMNS)


def old_pool_a_symbols() -> pd.DataFrame:
    records: dict[str, dict] = {}

    missing_audit = ROOT / "reports" / "data_integrity" / "old_pool_a_missing_delisted_symbol_audit.csv"
    if missing_audit.exists():
        df = pd.read_csv(missing_audit)
        for _, row in df.iterrows():
            symbol = normalize_symbol(row.get("symbol"))
            if not symbol:
                continue
            records.setdefault(
                symbol,
                {"symbol": symbol, "source_categories": set(), "first_date": "", "last_date": "", "trade_count": 0},
            )
            records[symbol]["source_categories"].add(str(row.get("category", "OOS_AUDIT")))
            records[symbol]["first_date"] = row.get("first_oos_date", records[symbol]["first_date"])
            records[symbol]["last_date"] = row.get("last_oos_date", records[symbol]["last_date"])
            records[symbol]["trade_count"] = max(int(row.get("trade_count", 0) or 0), records[symbol]["trade_count"])

    trades_path = ROOT / "archive" / "walk_forward_trades.csv"
    if trades_path.exists():
        trades = pd.read_csv(trades_path)
        if "ticker" in trades.columns:
            for symbol, group in trades.groupby(trades["ticker"].map(normalize_symbol)):
                if not symbol:
                    continue
                records.setdefault(
                    symbol,
                    {"symbol": symbol, "source_categories": set(), "first_date": "", "last_date": "", "trade_count": 0},
                )
                records[symbol]["source_categories"].add("TRADED")
                if "entry_date" in group.columns:
                    records[symbol]["first_date"] = records[symbol]["first_date"] or parse_date(group["entry_date"].min())
                if "exit_date" in group.columns:
                    records[symbol]["last_date"] = records[symbol]["last_date"] or parse_date(group["exit_date"].max())
                records[symbol]["trade_count"] = max(int(len(group)), records[symbol]["trade_count"])

    rows: list[dict] = []
    for record in records.values():
        rows.append(
            {
                "symbol": record["symbol"],
                "source_categories": "|".join(sorted(record["source_categories"])),
                "first_evidence_date": record["first_date"],
                "last_evidence_date": record["last_date"],
                "trade_count": record["trade_count"],
            }
        )
    if not rows:
        return pd.DataFrame(columns=["symbol", "source_categories", "first_evidence_date", "last_evidence_date", "trade_count"])
    return pd.DataFrame(rows).sort_values("symbol").reset_index(drop=True)


def build_coverage_audit(membership: pd.DataFrame, lineage: pd.DataFrame, delisted: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, float, float]:
    symbols = old_pool_a_symbols()
    approved = read_approved_universe_symbols()
    if symbols.empty:
        return pd.DataFrame(), pd.DataFrame(), 0.0, 0.0

    mem_symbols = set(membership["symbol"].map(normalize_symbol)) if not membership.empty else set()
    lineage_old = set(lineage["old_symbol"].map(normalize_symbol)) if not lineage.empty else set()
    lineage_new = set(lineage["new_symbol"].map(normalize_symbol)) if not lineage.empty else set()
    delisted_symbols = set(delisted["symbol"].map(normalize_symbol)) if not delisted.empty else set()

    rows: list[dict] = []
    for _, row in symbols.iterrows():
        symbol = row["symbol"]
        mem = membership[membership["symbol"].map(normalize_symbol) == symbol] if not membership.empty else pd.DataFrame()
        in_lineage = symbol in lineage_old or symbol in lineage_new
        in_delisted = symbol in delisted_symbols
        if not mem.empty:
            status = "TRUE_PIT_MEMBERSHIP_COVERED"
        elif in_lineage:
            status = "LINEAGE_ONLY_NOT_MEMBERSHIP"
        elif in_delisted:
            status = "DELISTED_ONLY_NOT_MEMBERSHIP"
        else:
            status = "MISSING_FROM_PIT"
        rows.append(
            {
                "symbol": symbol,
                "old_pool_a_source_categories": row.get("source_categories", ""),
                "first_old_pool_a_evidence_date": row.get("first_evidence_date", ""),
                "last_old_pool_a_evidence_date": row.get("last_evidence_date", ""),
                "trade_count": row.get("trade_count", 0),
                "appears_in_current_approved_universe": symbol in approved,
                "appears_in_pit_membership": not mem.empty,
                "matched_symbol": symbol if not mem.empty or in_lineage or in_delisted else "",
                "index_names": "|".join(sorted(set(mem["index_name"].astype(str)))) if not mem.empty else "",
                "first_membership_date": mem["membership_start"].replace("", pd.NA).dropna().min() if not mem.empty else "",
                "last_membership_date": mem["membership_end"].replace("", pd.NA).dropna().max() if not mem.empty else "",
                "appears_in_symbol_lineage": in_lineage,
                "appears_in_delisted_map": in_delisted,
                "coverage_status": status,
            }
        )
    audit = pd.DataFrame(rows)
    missing = audit[audit["coverage_status"] != "TRUE_PIT_MEMBERSHIP_COVERED"].copy()
    strict_pct = round((audit["coverage_status"] == "TRUE_PIT_MEMBERSHIP_COVERED").mean() * 100.0, 2) if not audit.empty else 0.0
    loose_pct = round((audit["coverage_status"] != "MISSING_FROM_PIT").mean() * 100.0, 2) if not audit.empty else 0.0
    return audit, missing, strict_pct, loose_pct


def final_verdict(
    inventory: pd.DataFrame,
    membership: pd.DataFrame,
    strict_coverage_pct: float,
    missing_pdf_periods: list[str],
) -> tuple[str, str]:
    missing_required = inventory[inventory["exists"] == False]  # noqa: E712
    if not missing_required.empty:
        return "PIT_BLOCKER_UNCHANGED_MISSING_SOURCES", "Required raw PIT source files are missing."
    if membership.empty or strict_coverage_pct <= 0:
        return "PIT_BLOCKER_UNCHANGED_MISSING_MEMBERSHIP_PARSE", "Raw sources were present, but strict PIT membership coverage is still zero."
    if strict_coverage_pct < 85:
        return (
            "PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION",
            "Meaningful strict PIT membership coverage exists, but it remains incomplete and should not clear the Old Pool A PIT blocker.",
        )
    if missing_pdf_periods:
        return (
            "PIT_BLOCKER_REDUCED_TO_WARN",
            "Strict PIT coverage is high, but 2020/2021 press-release gaps and unresolved symbol mappings still block full clearance.",
        )
    return (
        "PIT_BLOCKER_CANNOT_CLEAR_YET_NEAR_COMPLETE_NOT_PROVEN",
        "Coverage is high, but this loader alone still does not prove near-complete PIT membership across the entire Old Pool A period.",
    )


def write_doc() -> None:
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(
        """# Old Pool A Data Forensics Audit

This file is updated by the PIT loader to document the current status of point-in-time universe reconstruction.

## Scope
- Research-only PIT membership extraction
- Old Pool A coverage audit
- Source-provenance tracking

## Safety
- No live trading.
- No order placement.
- No broker or execution-router calls.
- No mutation of `approved_universe.json`, `paper_trades.json`, `master_regime.json`, or live strategy logic.

## Current Rule
Lineage or delisted evidence may help explain a symbol, but it does **not** count as true PIT membership coverage.
""",
        encoding="utf-8",
    )


def write_report(
    inventory: pd.DataFrame,
    sheet_inventory: pd.DataFrame,
    figshare_audit: pd.DataFrame,
    pdf_audit: pd.DataFrame,
    parser_debug: pd.DataFrame,
    coverage: pd.DataFrame,
    missing: pd.DataFrame,
    summary: pd.DataFrame,
    verdict: str,
    reason: str,
    strict_pct: float,
    loose_pct: float,
    missing_pdf_periods: list[str],
) -> None:
    membership_by_source = summary[["parsed_membership_rows", "workbook_membership_rows", "figshare_membership_rows", "pdf_membership_rows"]]
    report = f"""# Old Pool A PIT Universe Loader Report

Research/data-integrity loader only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic.

## Executive Verdict
Verdict: **{verdict}**

Reason: {reason}

## Membership Rows Parsed By Source
{markdown_table(membership_by_source)}

## Strict vs Loose Coverage
- Strict PIT membership coverage: **{strict_pct:.2f}%**
- Loose any-evidence coverage (membership or lineage or delisted): **{loose_pct:.2f}%**

## Raw Source Inventory
{markdown_table(inventory)}

## Index Workbook Sheet Inventory
{markdown_table(sheet_inventory, max_rows=60)}

## Figshare Format Audit
{markdown_table(figshare_audit)}

## PDF Table Extraction Audit
{markdown_table(pdf_audit, max_rows=50)}

## Parser Debug
{markdown_table(parser_debug, max_rows=80)}

## Old Pool A PIT Coverage
{markdown_table(coverage, max_rows=40)}

## Missing Strict Membership Coverage
{markdown_table(missing[['symbol', 'old_pool_a_source_categories', 'trade_count', 'coverage_status']], max_rows=80)}

## Whether More Downloads Are Needed
- 2020/2021 PDFs still needed: **{"Yes" if missing_pdf_periods else "No"}**
- Missing PDF periods: **{", ".join(missing_pdf_periods) if missing_pdf_periods else "None"}**

## Exact Next Task
1. Download the missing 2020/2021 broad-market review PDFs identified by the triage shortlist.
2. Add manual or semi-structured table extraction for selected high-value PDFs only if it can be done reliably.
3. Improve symbol resolution for unresolved modern names like ETERNAL, HYUNDAI, JIOFIN, and WAAREEENER without inventing historical membership.

## No-Production-Mutation Disclaimer
No live trading was enabled. No orders were placed. No broker/execution router was called. No production JSON state, `paper_trades.json`, `master_regime.json`, live strategy logic, or `approved_universe.json` was modified.

Generated: {datetime.now().isoformat(timespec="seconds")}
"""
    (OUT_DIR / "old_pool_a_pit_universe_loader_report.md").write_text(report, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    inventory = inventory_sources()
    alias_to_symbols, _, alias_debug_rows = build_name_symbol_aliases()

    parser_notes: dict[str, dict] = {}
    membership_parts: list[pd.DataFrame] = []
    lineage_parts: list[pd.DataFrame] = []
    delisted_parts: list[pd.DataFrame] = []
    parser_debug_parts: list[pd.DataFrame] = []

    workbook_membership, parser_notes["index_incl_excl"], sheet_inventory, workbook_debug = parse_index_incl_excl(
        INDEX_WORKBOOK_PATH,
        alias_to_symbols,
    )
    membership_parts.append(workbook_membership)
    parser_debug_parts.append(workbook_debug)

    figshare_membership, parser_notes["figshare_nifty50_weights"], figshare_audit, figshare_debug = parse_figshare_weights(FIGSHARE_PATH)
    membership_parts.append(figshare_membership)
    parser_debug_parts.append(figshare_debug)

    symbol_changes, parser_notes["nse_symbol_changes"] = parse_symbol_changes(SYMBOL_CHANGES_PATH, "nse_symbol_changes", "SYMBOL_CHANGE")
    lineage_parts.append(symbol_changes)

    company_changes, parser_notes["nse_company_name_changes"] = parse_symbol_changes(NAME_CHANGES_PATH, "nse_company_name_changes", "COMPANY_NAME_CHANGE")
    lineage_parts.append(company_changes)

    delisted, parser_notes["nse_delisted_companies"] = parse_delisted(DELISTED_PATH)
    delisted_parts.append(delisted)

    pdf_membership, pdf_provenance, pdf_audit = parse_press_releases()
    membership_parts.append(pdf_membership)
    parser_notes["niftyindices_press_releases"] = {
        "status": "MANUAL_TABLE_EXTRACTION_REQUIRED" if not pdf_audit.empty else "MISSING_FILE",
        "notes": (
            f"Selected manifest present={SELECTED_PDF_SOURCES.exists()}; "
            "selected PDFs are inventoried for provenance but no membership rows are invented without reliable table extraction."
        ),
    }

    membership = pd.concat(membership_parts, ignore_index=True) if membership_parts else pd.DataFrame(columns=PIT_COLUMNS)
    membership = membership.drop_duplicates().reindex(columns=PIT_COLUMNS)
    lineage = pd.concat(lineage_parts, ignore_index=True) if lineage_parts else pd.DataFrame(columns=LINEAGE_COLUMNS)
    lineage = lineage.drop_duplicates().reindex(columns=LINEAGE_COLUMNS)
    delisted_map = pd.concat(delisted_parts, ignore_index=True) if delisted_parts else pd.DataFrame(columns=DELISTED_COLUMNS)
    delisted_map = delisted_map.drop_duplicates().reindex(columns=DELISTED_COLUMNS)

    parser_debug = pd.concat(
        [
            pd.DataFrame(alias_debug_rows, columns=PARSER_DEBUG_COLUMNS),
            *parser_debug_parts,
        ],
        ignore_index=True,
    ) if (alias_debug_rows or parser_debug_parts) else pd.DataFrame(columns=PARSER_DEBUG_COLUMNS)
    parser_debug = parser_debug.reindex(columns=PARSER_DEBUG_COLUMNS)

    provenance = build_source_provenance(inventory, parser_notes, pdf_provenance)
    coverage, missing, strict_pct, loose_pct = build_coverage_audit(membership, lineage, delisted_map)

    missing_pdf_periods: list[str] = []
    shortlist_path = OUT_DIR / "pit_press_release_download_shortlist.csv"
    if shortlist_path.exists():
        try:
            shortlist = pd.read_csv(shortlist_path)
            missing_pdf_periods = sorted(shortlist["expected_period"].dropna().astype(str).unique().tolist()) if not shortlist.empty else []
        except Exception:
            missing_pdf_periods = []

    verdict, reason = final_verdict(inventory, membership, strict_pct, missing_pdf_periods)

    total_symbols = len(coverage)
    strict_covered_symbols = int((coverage["coverage_status"] == "TRUE_PIT_MEMBERSHIP_COVERED").sum()) if not coverage.empty else 0
    loose_covered_symbols = int((coverage["coverage_status"] != "MISSING_FROM_PIT").sum()) if not coverage.empty else 0

    summary = pd.DataFrame(
        [
            {
                "verdict": verdict,
                "reason": reason,
                "raw_sources_expected": len(EXPECTED_SOURCES),
                "raw_sources_found": int(inventory["exists"].sum()),
                "parsed_membership_rows": len(membership),
                "workbook_membership_rows": len(workbook_membership),
                "figshare_membership_rows": len(figshare_membership),
                "pdf_membership_rows": len(pdf_membership),
                "parsed_lineage_rows": len(lineage),
                "parsed_delisted_rows": len(delisted_map),
                "selected_press_release_manifest_present": SELECTED_PDF_SOURCES.exists(),
                "old_pool_a_symbols_audited": total_symbols,
                "strict_pit_membership_symbols_covered": strict_covered_symbols,
                "loose_any_evidence_symbols_covered": loose_covered_symbols,
                "strict_pit_membership_coverage_pct": strict_pct,
                "loose_any_evidence_coverage_pct": loose_pct,
                "missing_symbol_count": len(missing),
                "missing_pdf_periods": "|".join(missing_pdf_periods),
                "tiny_paper_approved": False,
                "production_mutation": False,
            }
        ]
    )

    inventory.to_csv(OUT_DIR / "pit_source_inventory.csv", index=False)
    membership.to_csv(OUT_DIR / "pit_index_membership.csv", index=False)
    lineage.to_csv(OUT_DIR / "symbol_lineage.csv", index=False)
    delisted_map.to_csv(OUT_DIR / "delisted_symbol_map.csv", index=False)
    provenance.to_csv(OUT_DIR / "source_provenance.csv", index=False)
    coverage.to_csv(OUT_DIR / "old_pool_a_pit_coverage_audit.csv", index=False)
    missing.to_csv(OUT_DIR / "old_pool_a_pit_missing_membership.csv", index=False)
    summary.to_csv(OUT_DIR / "old_pool_a_pit_loader_summary.csv", index=False)
    parser_debug.to_csv(OUT_DIR / "pit_membership_parser_debug.csv", index=False)
    sheet_inventory.to_csv(OUT_DIR / "pit_indexincl_excl_sheet_inventory.csv", index=False)
    figshare_audit.to_csv(OUT_DIR / "pit_figshare_weights_format_audit.csv", index=False)
    pdf_audit.to_csv(OUT_DIR / "pit_pdf_table_extraction_audit.csv", index=False)

    write_report(
        inventory=inventory,
        sheet_inventory=sheet_inventory,
        figshare_audit=figshare_audit,
        pdf_audit=pdf_audit,
        parser_debug=parser_debug,
        coverage=coverage,
        missing=missing,
        summary=summary,
        verdict=verdict,
        reason=reason,
        strict_pct=strict_pct,
        loose_pct=loose_pct,
        missing_pdf_periods=missing_pdf_periods,
    )
    write_doc()
    print(f"Wrote PIT universe loader outputs to {rel(OUT_DIR)}")


if __name__ == "__main__":
    main()
