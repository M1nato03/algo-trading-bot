"""Build a research-only PIT universe loader and Old Pool A coverage audit.

The loader is deliberately conservative: it inventories raw PIT sources, parses
only formats it can read reliably, and marks missing/unsupported inputs instead
of inventing membership evidence. It does not modify approved_universe.json or
any trading/runtime state.
"""

from __future__ import annotations

import json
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
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "OLD_POOL_A_PIT_UNIVERSE_LOADER.md"
SELECTED_PDF_SOURCES = OUT_DIR / "pit_press_release_selected_sources.csv"

EXPECTED_SOURCES = [
    ("index_incl_excl", RAW_DIR / "IndexInclExcl.xls", "xls", "NSE index inclusion/exclusion workbook"),
    ("figshare_nifty50_weights", RAW_DIR / "figshare_nifty50_weights.csv", "csv", "Figshare Nifty 50 weights"),
    ("nse_symbol_changes", RAW_DIR / "nse_symbol_changes.csv", "csv", "NSE symbol changes"),
    ("nse_company_name_changes", RAW_DIR / "nse_company_name_changes.csv", "csv", "NSE company name changes"),
    ("nse_delisted_companies", RAW_DIR / "nse_delisted_companies.csv", "csv", "NSE delisted companies"),
    ("niftyindices_press_releases", PRESS_RELEASE_DIR, "pdf_folder", "Nifty Indices press releases"),
]

PIT_COLUMNS = [
    "symbol",
    "index_name",
    "inclusion_date",
    "exclusion_date",
    "membership_start",
    "membership_end",
    "source_id",
    "source_confidence",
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
    text = str(value).strip().upper()
    text = text.replace("&", "AND").replace(" ", "_").replace("-", "_")
    while "__" in text:
        text = text.replace("__", "_")
    return text or "UNKNOWN_INDEX"


def parse_date(value: object) -> str:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return ""
    return parsed.strftime("%Y-%m-%d")


def first_col(columns: Iterable[str], candidates: Iterable[str]) -> str | None:
    lower = {str(c).strip().lower(): c for c in columns}
    for cand in candidates:
        if cand.lower() in lower:
            return lower[cand.lower()]
    for cand in candidates:
        c = cand.lower()
        for key, orig in lower.items():
            if c in key:
                return orig
    return None


def safe_read_csv(path: Path) -> tuple[pd.DataFrame, str]:
    try:
        return pd.read_csv(path), "PARSED"
    except Exception as exc:
        return pd.DataFrame(), f"ERROR: {type(exc).__name__}: {exc}"


def inventory_sources() -> pd.DataFrame:
    rows: list[dict] = []
    for source_id, path, source_type, source_name in EXPECTED_SOURCES:
        exists = path.exists()
        parser_available = source_type == "csv" or (source_type == "pdf_folder" and PdfReader is not None)
        row_count = ""
        coverage_start = ""
        coverage_end = ""
        status = "MISSING_FILE"
        notes = ""

        if exists and source_type == "csv":
            df, status = safe_read_csv(path)
            parser_available = True
            row_count = len(df) if not df.empty else 0
            date_cols = [c for c in df.columns if "date" in str(c).lower()]
            if date_cols:
                dates = pd.to_datetime(df[date_cols[0]], errors="coerce", dayfirst=True).dropna()
                if not dates.empty:
                    coverage_start = dates.min().strftime("%Y-%m-%d")
                    coverage_end = dates.max().strftime("%Y-%m-%d")
        elif exists and source_type == "xls":
            parser_available = False
            status = "UNSUPPORTED_FORMAT"
            notes = "Legacy .xls requires xlrd, which is not available in the bundled runtime."
        elif exists and source_type == "pdf_folder":
            pdfs = sorted(path.glob("*.pdf"))
            row_count = len(pdfs)
            parser_available = PdfReader is not None
            status = "PARTIAL_PARSE" if pdfs else "MISSING_FILE"
            notes = "PDFs inventoried; table extraction requires manual review."
        elif exists:
            status = "UNSUPPORTED_FORMAT"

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


def parse_index_incl_excl(path: Path) -> tuple[pd.DataFrame, dict]:
    if not path.exists():
        return pd.DataFrame(columns=PIT_COLUMNS), {"status": "MISSING_FILE", "notes": "IndexInclExcl.xls not found."}
    return pd.DataFrame(columns=PIT_COLUMNS), {
        "status": "UNSUPPORTED_FORMAT",
        "notes": "Legacy .xls parsing requires xlrd; no reliable parser available in bundled runtime.",
    }


def parse_figshare_weights(path: Path) -> tuple[pd.DataFrame, dict]:
    if not path.exists():
        return pd.DataFrame(columns=PIT_COLUMNS), {"status": "MISSING_FILE", "notes": "Figshare weights CSV not found."}
    df, status = safe_read_csv(path)
    if df.empty:
        return pd.DataFrame(columns=PIT_COLUMNS), {"status": status, "notes": "No readable rows."}

    columns = list(df.columns)
    symbol_col = first_col(columns, ["symbol", "ticker", "constituent", "stock", "security"])
    date_col = first_col(columns, ["date", "month", "period", "as_of_date"])
    weight_col = first_col(columns, ["weight", "weights", "index_weight", "wt"])
    rows: list[dict] = []

    if symbol_col and date_col and weight_col:
        work = df.copy()
        work["_symbol"] = work[symbol_col].map(normalize_symbol)
        work["_date"] = pd.to_datetime(work[date_col], errors="coerce", dayfirst=True)
        work["_weight"] = pd.to_numeric(work[weight_col], errors="coerce")
        work = work[(work["_symbol"] != "") & work["_date"].notna() & work["_weight"].fillna(0).ne(0)]
        for symbol, g in work.groupby("_symbol"):
            rows.append(
                {
                    "symbol": symbol,
                    "index_name": "NIFTY_50",
                    "inclusion_date": g["_date"].min().strftime("%Y-%m-%d"),
                    "exclusion_date": "",
                    "membership_start": g["_date"].min().strftime("%Y-%m-%d"),
                    "membership_end": g["_date"].max().strftime("%Y-%m-%d"),
                    "source_id": "figshare_nifty50_weights",
                    "source_confidence": "HIGH",
                    "notes": "Long-format non-zero weight membership interval.",
                }
            )
        return pd.DataFrame(rows, columns=PIT_COLUMNS), {"status": "PARSED", "notes": "Parsed long-format weights."}

    # Wide format: one date column plus ticker columns.
    if date_col and len(columns) > 2:
        work = df.copy()
        work["_date"] = pd.to_datetime(work[date_col], errors="coerce", dayfirst=True)
        ticker_cols = [c for c in columns if c != date_col]
        for col in ticker_cols:
            weights = pd.to_numeric(work[col], errors="coerce")
            dates = work.loc[work["_date"].notna() & weights.fillna(0).ne(0), "_date"]
            symbol = normalize_symbol(col)
            if symbol and not dates.empty:
                rows.append(
                    {
                        "symbol": symbol,
                        "index_name": "NIFTY_50",
                        "inclusion_date": dates.min().strftime("%Y-%m-%d"),
                        "exclusion_date": "",
                        "membership_start": dates.min().strftime("%Y-%m-%d"),
                        "membership_end": dates.max().strftime("%Y-%m-%d"),
                        "source_id": "figshare_nifty50_weights",
                        "source_confidence": "HIGH",
                        "notes": "Wide-format non-zero weight membership interval.",
                    }
                )
        if rows:
            return pd.DataFrame(rows, columns=PIT_COLUMNS), {"status": "PARSED", "notes": "Parsed wide-format weights."}

    return pd.DataFrame(columns=PIT_COLUMNS), {
        "status": "PARTIAL_PARSE",
        "notes": f"Could not infer weights format. Columns: {columns}",
    }


def parse_symbol_changes(path: Path, source_id: str, change_type: str) -> tuple[pd.DataFrame, dict]:
    if not path.exists():
        return pd.DataFrame(columns=LINEAGE_COLUMNS), {"status": "MISSING_FILE", "notes": f"{path.name} not found."}
    df, status = safe_read_csv(path)
    if df.empty:
        return pd.DataFrame(columns=LINEAGE_COLUMNS), {"status": status, "notes": "No readable rows."}
    cols = list(df.columns)
    old_col = first_col(cols, ["old_symbol", "old symbol", "symbol_old", "previous_symbol", "from_symbol", "symbol"])
    new_col = first_col(cols, ["new_symbol", "new symbol", "symbol_new", "new name", "to_symbol"])
    date_col = first_col(cols, ["effective_date", "date", "change_date"])
    before_col = first_col(cols, ["company_name_before", "old_name", "old company name", "previous_name"])
    after_col = first_col(cols, ["company_name_after", "new_name", "new company name"])
    rows: list[dict] = []

    for _, r in df.iterrows():
        old_symbol = normalize_symbol(r.get(old_col)) if old_col else ""
        new_symbol = normalize_symbol(r.get(new_col)) if new_col else ""
        if not old_symbol and not new_symbol:
            continue
        rows.append(
            {
                "old_symbol": old_symbol,
                "new_symbol": new_symbol,
                "effective_date": parse_date(r.get(date_col)) if date_col else "",
                "change_type": change_type,
                "company_name_before": r.get(before_col, "") if before_col else "",
                "company_name_after": r.get(after_col, "") if after_col else "",
                "source_id": source_id,
                "source_confidence": "MEDIUM",
                "notes": "Parsed from source CSV without inventing mappings.",
            }
        )
    parser_status = "PARSED" if rows else "PARTIAL_PARSE"
    return pd.DataFrame(rows, columns=LINEAGE_COLUMNS), {"status": parser_status, "notes": f"Parsed {len(rows)} lineage rows."}


def parse_delisted(path: Path) -> tuple[pd.DataFrame, dict]:
    if not path.exists():
        return pd.DataFrame(columns=DELISTED_COLUMNS), {"status": "MISSING_FILE", "notes": "Delisted companies CSV not found."}
    df, status = safe_read_csv(path)
    if df.empty:
        return pd.DataFrame(columns=DELISTED_COLUMNS), {"status": status, "notes": "No readable rows."}
    cols = list(df.columns)
    symbol_col = first_col(cols, ["symbol", "ticker", "security"])
    name_col = first_col(cols, ["company_name", "company", "name", "security name"])
    date_col = first_col(cols, ["delisting_date", "date", "delisted_date"])
    reason_col = first_col(cols, ["delisting_reason", "reason", "remarks"])
    rows: list[dict] = []
    for _, r in df.iterrows():
        symbol = normalize_symbol(r.get(symbol_col)) if symbol_col else ""
        if not symbol:
            continue
        rows.append(
            {
                "symbol": symbol,
                "company_name": r.get(name_col, "") if name_col else "",
                "delisting_date": parse_date(r.get(date_col)) if date_col else "",
                "delisting_reason": r.get(reason_col, "") if reason_col else "",
                "source_id": "nse_delisted_companies",
                "source_confidence": "MEDIUM",
                "notes": "Parsed from source CSV; dates left blank if unavailable.",
            }
        )
    parser_status = "PARSED" if rows else "PARTIAL_PARSE"
    return pd.DataFrame(rows, columns=DELISTED_COLUMNS), {"status": parser_status, "notes": f"Parsed {len(rows)} delisted rows."}


def parse_press_releases() -> tuple[pd.DataFrame, list[dict]]:
    provenance_rows: list[dict] = []
    candidate_paths: list[Path] = []
    if PRESS_RELEASE_DIR.exists():
        candidate_paths.extend(sorted(PRESS_RELEASE_DIR.glob("*.pdf")))
    candidate_paths.extend(sorted(RAW_DIR.glob("*.pdf")))
    deduped: list[Path] = []
    seen: set[Path] = set()
    for pdf in candidate_paths:
        resolved = pdf.resolve()
        if resolved not in seen:
            seen.add(resolved)
            deduped.append(pdf)

    selected_lookup: dict[str, dict] = {}
    if SELECTED_PDF_SOURCES.exists():
        try:
            selected_df = pd.read_csv(SELECTED_PDF_SOURCES)
            for _, row in selected_df.iterrows():
                selected_lookup[str(row.get("file_path", ""))] = row.to_dict()
        except Exception:
            selected_lookup = {}

    if not deduped:
        return pd.DataFrame(columns=PIT_COLUMNS), provenance_rows

    for pdf in deduped:
        page_count = ""
        rel_path = rel(pdf)
        selected = selected_lookup.get(rel_path)
        selected_relevance = str(selected.get("relevance", "")) if selected else ""
        selected_period = str(selected.get("period", "")) if selected else ""
        indices_covered = str(selected.get("index_families_detected", "")) if selected else "UNKNOWN"
        if selected:
            status = "MANUAL_TABLE_EXTRACTION_REQUIRED"
            notes = (
                f"Selected by triage manifest with relevance={selected_relevance} "
                f"period={selected_period}; no table parser implemented yet."
            )
        else:
            status = "IGNORED_NOT_SELECTED_BY_TRIAGE"
            notes = "PDF exists but is not selected by the triage manifest."
        if PdfReader is not None:
            try:
                reader = PdfReader(str(pdf))
                page_count = len(reader.pages)
                if selected and status == "MANUAL_TABLE_EXTRACTION_REQUIRED":
                    notes = (
                        f"PDF readable ({page_count} pages). Selected by triage manifest with "
                        f"relevance={selected_relevance}; manual table extraction still required."
                    )
                elif not selected:
                    notes = f"PDF readable ({page_count} pages) but not selected by triage manifest."
            except Exception as exc:
                status = "ERROR"
                notes = f"{type(exc).__name__}: {exc}"
        provenance_rows.append(
            {
                "source_id": f"press_release_{pdf.stem}",
                "source_name": "Nifty Indices press release PDF",
                "file_path": rel_path,
                "source_type": "pdf",
                "coverage_start": "",
                "coverage_end": "",
                "indices_covered": indices_covered or "UNKNOWN",
                "reliability_score": 0.7 if selected else 0.2,
                "parser_status": status,
                "notes": f"pages={page_count}; {notes}",
            }
        )
    return pd.DataFrame(columns=PIT_COLUMNS), provenance_rows


def build_source_provenance(inventory: pd.DataFrame, parser_notes: dict[str, dict], extra_rows: list[dict]) -> pd.DataFrame:
    rows: list[dict] = []
    for _, r in inventory.iterrows():
        source_id = r["source_id"]
        note = parser_notes.get(source_id, {})
        status = note.get("status", r.get("parser_status", "UNKNOWN"))
        rows.append(
            {
                "source_id": source_id,
                "source_name": r.get("source_name", ""),
                "file_path": r.get("file_path", ""),
                "source_type": "raw_source",
                "coverage_start": r.get("coverage_start", ""),
                "coverage_end": r.get("coverage_end", ""),
                "indices_covered": "NIFTY_50" if "nifty50" in source_id else "UNKNOWN",
                "reliability_score": 0.9 if status == "PARSED" else 0.2,
                "parser_status": status,
                "notes": note.get("notes", r.get("notes", "")),
            }
        )
    rows.extend(extra_rows)
    return pd.DataFrame(rows, columns=PROVENANCE_COLUMNS)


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


def old_pool_a_symbols() -> pd.DataFrame:
    records: dict[str, dict] = {}
    missing_audit = ROOT / "reports" / "data_integrity" / "old_pool_a_missing_delisted_symbol_audit.csv"
    if missing_audit.exists():
        df = pd.read_csv(missing_audit)
        for _, r in df.iterrows():
            symbol = normalize_symbol(r.get("symbol"))
            if not symbol:
                continue
            records.setdefault(symbol, {"symbol": symbol, "source_categories": set(), "first_date": "", "last_date": "", "trade_count": 0})
            records[symbol]["source_categories"].add(str(r.get("category", "OOS_AUDIT")))
            records[symbol]["first_date"] = r.get("first_oos_date", records[symbol]["first_date"])
            records[symbol]["last_date"] = r.get("last_oos_date", records[symbol]["last_date"])
            records[symbol]["trade_count"] = max(int(r.get("trade_count", 0) or 0), records[symbol]["trade_count"])

    trades_path = ROOT / "archive" / "walk_forward_trades.csv"
    if trades_path.exists():
        trades = pd.read_csv(trades_path)
        if "ticker" in trades.columns:
            for symbol, g in trades.groupby(trades["ticker"].map(normalize_symbol)):
                if not symbol:
                    continue
                records.setdefault(symbol, {"symbol": symbol, "source_categories": set(), "first_date": "", "last_date": "", "trade_count": 0})
                records[symbol]["source_categories"].add("TRADED")
                records[symbol]["first_date"] = records[symbol]["first_date"] or parse_date(g["entry_date"].min() if "entry_date" in g else "")
                records[symbol]["last_date"] = records[symbol]["last_date"] or parse_date(g["exit_date"].max() if "exit_date" in g else "")
                records[symbol]["trade_count"] = max(int(len(g)), records[symbol]["trade_count"])

    rows = []
    for rec in records.values():
        rows.append(
            {
                "symbol": rec["symbol"],
                "source_categories": "|".join(sorted(rec["source_categories"])),
                "first_evidence_date": rec["first_date"],
                "last_evidence_date": rec["last_date"],
                "trade_count": rec["trade_count"],
            }
        )
    return pd.DataFrame(rows).sort_values("symbol").reset_index(drop=True) if rows else pd.DataFrame(columns=["symbol", "source_categories", "first_evidence_date", "last_evidence_date", "trade_count"])


def build_coverage_audit(membership: pd.DataFrame, lineage: pd.DataFrame, delisted: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    symbols = old_pool_a_symbols()
    approved = read_approved_universe_symbols()
    rows: list[dict] = []
    if symbols.empty:
        return pd.DataFrame(), pd.DataFrame()

    mem_symbols = set(membership["symbol"].map(normalize_symbol)) if not membership.empty else set()
    lineage_old = set(lineage["old_symbol"].map(normalize_symbol)) if not lineage.empty else set()
    lineage_new = set(lineage["new_symbol"].map(normalize_symbol)) if not lineage.empty else set()
    delisted_symbols = set(delisted["symbol"].map(normalize_symbol)) if not delisted.empty else set()

    for _, r in symbols.iterrows():
        symbol = r["symbol"]
        mem = membership[membership["symbol"].map(normalize_symbol) == symbol] if not membership.empty else pd.DataFrame()
        in_lineage = symbol in lineage_old or symbol in lineage_new
        in_delisted = symbol in delisted_symbols
        if not mem.empty:
            status = "PIT_COVERED"
        elif in_lineage:
            status = "LINEAGE_MAPPED"
        elif in_delisted:
            status = "DELISTED_MAPPED"
        else:
            status = "MISSING_FROM_PIT"
        rows.append(
            {
                "symbol": symbol,
                "old_pool_a_source_categories": r.get("source_categories", ""),
                "first_old_pool_a_evidence_date": r.get("first_evidence_date", ""),
                "last_old_pool_a_evidence_date": r.get("last_evidence_date", ""),
                "trade_count": r.get("trade_count", 0),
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
    missing = audit[audit["coverage_status"] == "MISSING_FROM_PIT"].copy()
    return audit, missing


def final_verdict(inventory: pd.DataFrame, membership: pd.DataFrame, coverage: pd.DataFrame) -> tuple[str, str]:
    missing_required = inventory[inventory["exists"] == False]  # noqa: E712 - explicit pandas comparison
    if not missing_required.empty:
        return "PIT_BLOCKER_UNCHANGED_MISSING_SOURCES", "Required raw PIT source files are missing."
    if membership.empty:
        return "PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION", "Sources were present but no dated membership rows were produced."
    if coverage.empty:
        return "PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION", "No Old Pool A symbols were available for coverage comparison."
    covered = coverage["coverage_status"].isin(["PIT_COVERED", "LINEAGE_MAPPED", "DELISTED_MAPPED"]).mean()
    only_nifty50 = set(membership["index_name"].dropna().astype(str)) <= {"NIFTY_50"}
    if covered >= 1.0 and not only_nifty50:
        return "PIT_BLOCKER_CLEARED", "All symbols covered by dated PIT membership/lineage/delisting evidence."
    if covered >= 0.8:
        return "PIT_BLOCKER_REDUCED_TO_WARN", "Most symbols covered, but coverage is incomplete or too narrow."
    return "PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION", "Coverage remains insufficient to clear the blocker."


def write_doc() -> None:
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(
        """# Old Pool A PIT Universe Loader

This dossier documents the research-only PIT universe loader in `research/build_pit_universe.py`.

## Scope
The loader inventories external PIT universe files, parses reliable CSV sources, records source provenance, and audits Old Pool A ticker coverage against parsed membership, lineage, and delisting evidence.

## Safety
- No live trading.
- No order placement.
- No broker or execution-router calls.
- No mutation of `approved_universe.json`, `paper_trades.json`, `master_regime.json`, or live strategy logic.

## Current Limitation
If raw PIT sources are missing or unsupported, the loader writes schema-correct empty tables and leaves the PIT blocker unchanged with documentation.

## Promotion Rule
V0.8 Simple Core cannot move beyond restricted shadow baseline on this loader alone unless dated PIT membership/lineage coverage is complete enough to clear the Old Pool A survivorship blocker.
""",
        encoding="utf-8",
    )


def markdown_table(df: pd.DataFrame, max_rows: int = 20) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("")
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, r in view.iterrows():
        lines.append("| " + " | ".join(str(r[c]).replace("|", "/") for c in view.columns) + " |")
    return "\n".join(lines)


def write_report(inventory: pd.DataFrame, coverage: pd.DataFrame, missing: pd.DataFrame, summary: pd.DataFrame, verdict: str, reason: str) -> None:
    report = f"""# Old Pool A PIT Universe Loader Report

Research/data-integrity loader only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic.

## Executive Verdict
Verdict: **{verdict}**.

Reason: {reason}

## Raw Source Inventory
{markdown_table(inventory)}

## Loader Summary
{markdown_table(summary)}

## Old Pool A PIT Coverage
{markdown_table(coverage, max_rows=30)}

## Missing Symbols
{markdown_table(missing[["symbol", "old_pool_a_source_categories", "trade_count", "appears_in_current_approved_universe", "coverage_status"]] if not missing.empty else missing, max_rows=50)}

## Whether PIT Blocker Cleared
The PIT blocker is not automatically cleared by this loader. It can only clear when dated PIT membership, lineage, or delisting evidence covers the Old Pool A OOS/traded universe with enough breadth for the original replay universe.

## Exact Next Task
Add the missing raw PIT source files under `data/pit_universe_raw/`, preferably dated index constituent/weight files plus symbol-change and delisting maps, then rerun `research/build_pit_universe.py`.

## No-Production-Mutation Disclaimer
No live trading was enabled. No orders were placed. No broker/execution router was called. No production JSON state, `paper_trades.json`, `master_regime.json`, live strategy logic, or `approved_universe.json` was modified.

Generated: {datetime.now().isoformat(timespec="seconds")}
"""
    (OUT_DIR / "old_pool_a_pit_universe_loader_report.md").write_text(report, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    inventory = inventory_sources()

    parser_notes: dict[str, dict] = {}
    membership_parts: list[pd.DataFrame] = []
    lineage_parts: list[pd.DataFrame] = []
    delisted_parts: list[pd.DataFrame] = []

    idx, parser_notes["index_incl_excl"] = parse_index_incl_excl(RAW_DIR / "IndexInclExcl.xls")
    membership_parts.append(idx)
    fig, parser_notes["figshare_nifty50_weights"] = parse_figshare_weights(RAW_DIR / "figshare_nifty50_weights.csv")
    membership_parts.append(fig)
    sym, parser_notes["nse_symbol_changes"] = parse_symbol_changes(RAW_DIR / "nse_symbol_changes.csv", "nse_symbol_changes", "SYMBOL_CHANGE")
    lineage_parts.append(sym)
    names, parser_notes["nse_company_name_changes"] = parse_symbol_changes(RAW_DIR / "nse_company_name_changes.csv", "nse_company_name_changes", "COMPANY_NAME_CHANGE")
    lineage_parts.append(names)
    dels, parser_notes["nse_delisted_companies"] = parse_delisted(RAW_DIR / "nse_delisted_companies.csv")
    delisted_parts.append(dels)
    pdf_membership, pdf_prov = parse_press_releases()
    membership_parts.append(pdf_membership)
    parser_notes["niftyindices_press_releases"] = {
        "status": "MANUAL_TABLE_EXTRACTION_REQUIRED" if pdf_prov else "MISSING_FILE",
        "notes": (
            f"PDF provenance rows: {len(pdf_prov)}; "
            f"selected manifest present={SELECTED_PDF_SOURCES.exists()}; "
            "membership rows are not invented from PDFs without reliable table extraction."
        ),
    }

    membership = pd.concat(membership_parts, ignore_index=True) if membership_parts else pd.DataFrame(columns=PIT_COLUMNS)
    membership = membership.drop_duplicates().reindex(columns=PIT_COLUMNS)
    lineage = pd.concat(lineage_parts, ignore_index=True) if lineage_parts else pd.DataFrame(columns=LINEAGE_COLUMNS)
    lineage = lineage.drop_duplicates().reindex(columns=LINEAGE_COLUMNS)
    delisted = pd.concat(delisted_parts, ignore_index=True) if delisted_parts else pd.DataFrame(columns=DELISTED_COLUMNS)
    delisted = delisted.drop_duplicates().reindex(columns=DELISTED_COLUMNS)
    provenance = build_source_provenance(inventory, parser_notes, pdf_prov)
    coverage, missing = build_coverage_audit(membership, lineage, delisted)
    verdict, reason = final_verdict(inventory, membership, coverage)

    total_symbols = len(coverage)
    covered_symbols = int(coverage["coverage_status"].isin(["PIT_COVERED", "LINEAGE_MAPPED", "DELISTED_MAPPED"]).sum()) if not coverage.empty else 0
    coverage_pct = round(covered_symbols / total_symbols * 100.0, 2) if total_symbols else 0.0
    summary = pd.DataFrame(
        [
            {
                "verdict": verdict,
                "reason": reason,
                "raw_sources_expected": len(EXPECTED_SOURCES),
                "raw_sources_found": int(inventory["exists"].sum()),
                "parsed_membership_rows": len(membership),
                "parsed_lineage_rows": len(lineage),
                "parsed_delisted_rows": len(delisted),
                "selected_press_release_manifest_present": SELECTED_PDF_SOURCES.exists(),
                "old_pool_a_symbols_audited": total_symbols,
                "old_pool_a_symbols_covered": covered_symbols,
                "old_pool_a_pit_coverage_pct": coverage_pct,
                "missing_symbol_count": len(missing),
                "tiny_paper_approved": False,
                "production_mutation": False,
            }
        ]
    )

    inventory.to_csv(OUT_DIR / "pit_source_inventory.csv", index=False)
    membership.to_csv(OUT_DIR / "pit_index_membership.csv", index=False)
    lineage.to_csv(OUT_DIR / "symbol_lineage.csv", index=False)
    delisted.to_csv(OUT_DIR / "delisted_symbol_map.csv", index=False)
    provenance.to_csv(OUT_DIR / "source_provenance.csv", index=False)
    coverage.to_csv(OUT_DIR / "old_pool_a_pit_coverage_audit.csv", index=False)
    missing.to_csv(OUT_DIR / "old_pool_a_pit_missing_membership.csv", index=False)
    summary.to_csv(OUT_DIR / "old_pool_a_pit_loader_summary.csv", index=False)
    write_report(inventory, coverage, missing, summary, verdict, reason)
    write_doc()
    print(f"Wrote PIT universe loader outputs to {rel(OUT_DIR)}")


if __name__ == "__main__":
    main()
