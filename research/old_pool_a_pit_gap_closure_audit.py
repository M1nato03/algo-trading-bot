from __future__ import annotations

import math
import re
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research import build_pit_universe as pit

OUT_DIR = ROOT / "reports" / "pit_universe"

SYMBOL_AUDIT_OUT = OUT_DIR / "old_pool_a_pit_gap_symbol_audit.csv"
SOURCE_SEARCH_OUT = OUT_DIR / "old_pool_a_pit_gap_source_search.csv"
TRADE_MATERIALITY_OUT = OUT_DIR / "old_pool_a_pit_gap_trade_materiality.csv"
DOWNLOAD_REQ_OUT = OUT_DIR / "old_pool_a_pit_gap_download_requirements.csv"
SUMMARY_OUT = OUT_DIR / "old_pool_a_pit_gap_closure_summary.csv"
REPORT_OUT = OUT_DIR / "old_pool_a_pit_gap_closure_report.md"

HIGH_TRADES = 10
MEDIUM_TRADES = 4

IPO_LIKE_SYMBOLS = {
    "AIIL",
    "DIXON",
    "ETERNAL",
    "HYUNDAI",
    "INDIGO",
    "JIOFIN",
    "LODHA",
    "MAXHEALTH",
    "MAZDOCK",
    "MEDANTA",
    "PREMIERENE",
    "WAAREEENER",
}
LEGACY_GAP_SYMBOLS = {"AIAENG", "APARINDS", "BLUESTARCO", "GODFRYPHLP", "NESTLEIND"}


def markdown_table(df: pd.DataFrame, max_rows: int = 25) -> str:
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


def load_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def safe_read_parquet(path: Path) -> tuple[pd.DataFrame, str]:
    if not path.exists():
        return pd.DataFrame(), "MISSING_FILE"
    try:
        return pd.read_parquet(path), "PARSED"
    except Exception as exc:
        return pd.DataFrame(), f"UNREADABLE_{type(exc).__name__}"


def normalize_text(text: str) -> str:
    text = (text or "").upper()
    text = re.sub(r"[^A-Z0-9 ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def materiality_label(trade_count: int) -> str:
    if trade_count <= 0:
        return "OOS_ONLY"
    if trade_count >= HIGH_TRADES:
        return "HIGH_TRADED"
    if trade_count >= MEDIUM_TRADES:
        return "MEDIUM_TRADED"
    return "LOW_TRADED"


def likely_gap_reason(symbol: str, row: pd.Series, pdf_hit: bool) -> str:
    if bool(row.get("appears_in_symbol_lineage")) and not bool(row.get("appears_in_pit_membership")):
        return "LINEAGE_FOUND_BUT_NO_TRUE_INDEX_MEMBERSHIP_INTERVAL"
    if symbol in {"HYUNDAI", "JIOFIN", "PREMIERENE", "WAAREEENER", "MEDANTA"}:
        return "NEW_LISTING_OR_POST_2022_ENTRY_NOT_CAPTURED_IN_LOCAL_WORKBOOK"
    if symbol in {"ETERNAL", "LODHA", "MAXHEALTH"}:
        return "RENAMED_OR_RELISTED_ENTITY_NEEDS_SYMBOL_SPECIFIC_MEMBERSHIP_PROOF"
    if symbol in {"AIIL", "DIXON", "INDIGO", "MAZDOCK"}:
        return "LIKELY_INDEX_ENTRY_AFTER_WORKBOOK_COVERAGE_REQUIRES_PDF_OR_EXTERNAL_MEMBERSHIP"
    if symbol in LEGACY_GAP_SYMBOLS:
        return "LEGACY_NAME_NOT_RESOLVED_IN_CURRENT_PIT_WORKBOOK_REQUIRES_BROAD_MARKET_OR_EXTERNAL_SOURCE"
    if pdf_hit:
        return "PDF_TEXT_MENTION_FOUND_BUT_TABLE_EXTRACTION_NOT_DONE"
    return "NO_MEMBERSHIP_EVIDENCE_IN_CURRENT_LOCAL_SOURCES"


def required_evidence_type(symbol: str, row: pd.Series, pdf_hit: bool) -> str:
    if bool(row.get("appears_in_symbol_lineage")) and not pdf_hit:
        return "SYMBOL_LINEAGE_RESOLUTION"
    if pdf_hit:
        return "PDF_TABLE_EXTRACTION"
    if symbol in {
        "HYUNDAI",
        "JIOFIN",
        "PREMIERENE",
        "WAAREEENER",
        "MEDANTA",
        "MAXHEALTH",
        "MAZDOCK",
        "DIXON",
        "INDIGO",
        "AIIL",
    }:
        return "IPO_OR_NEW_LISTING_MEMBERSHIP"
    if symbol in LEGACY_GAP_SYMBOLS:
        return "EXTERNAL_SOURCE_REQUIRED"
    return "INDEX_MEMBERSHIP_INTERVAL"


def years_2020_2021_help(first_date: str, symbol: str) -> bool:
    if not first_date:
        return False
    year = int(str(first_date)[:4])
    return year <= 2021


def build_trade_materiality(missing: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    total_net = float(trades["net_pnl"].sum()) if not trades.empty and "net_pnl" in trades.columns else 0.0
    trade_map: dict[str, dict] = {}
    if not trades.empty and "ticker" in trades.columns:
        for ticker, group in trades.groupby("ticker"):
            sym = pit.normalize_symbol(ticker)
            trade_map[sym] = {
                "trade_count_actual": int(len(group)),
                "approx_net_pnl": float(group["net_pnl"].sum()) if "net_pnl" in group.columns else math.nan,
                "approx_gross_pnl": float(group["gross_pnl"].sum()) if "gross_pnl" in group.columns else math.nan,
                "avg_net_pnl": float(group["net_pnl"].mean()) if "net_pnl" in group.columns else math.nan,
            }
    for _, row in missing.iterrows():
        sym = row["symbol"]
        info = trade_map.get(sym, {})
        approx_net = info.get("approx_net_pnl", 0.0)
        trade_count = int(info.get("trade_count_actual", row.get("trade_count", 0) or 0))
        pct = (approx_net / total_net * 100.0) if total_net else math.nan
        materiality = materiality_label(trade_count)
        rows.append(
            {
                "symbol": sym,
                "trade_count": trade_count,
                "approx_net_pnl": approx_net,
                "approx_gross_pnl": info.get("approx_gross_pnl", math.nan),
                "avg_net_pnl": info.get("avg_net_pnl", math.nan),
                "approx_pct_of_total_net_pnl": pct,
                "materiality_level": materiality,
                "survivorship_blocker_materiality": "MATERIAL"
                if materiality in {"HIGH_TRADED", "MEDIUM_TRADED"}
                else "LOWER_MATERIALITY",
            }
        )
    return (
        pd.DataFrame(rows)
        .sort_values(["trade_count", "approx_net_pnl"], ascending=[False, False])
        .reset_index(drop=True)
    )


def build_pdf_search(missing: pd.DataFrame, snippets: pd.DataFrame, symbol_to_aliases: dict[str, set[str]]) -> pd.DataFrame:
    rows: list[dict] = []
    if snippets.empty:
        return pd.DataFrame(
            columns=[
                "symbol",
                "alias_checked",
                "file_name",
                "period",
                "relevance",
                "snippet_match",
                "match_type",
                "snippet",
            ]
        )
    work = snippets.copy()
    work["snippet_norm"] = work["snippet"].fillna("").map(normalize_text)
    for _, row in missing.iterrows():
        sym = row["symbol"]
        aliases = sorted(symbol_to_aliases.get(sym, set()) | {pit.normalize_company_name(sym)})
        for alias in aliases:
            if not alias:
                continue
            pattern = re.escape(alias)
            hit_df = work[work["snippet_norm"].str.contains(pattern, na=False)]
            for _, hit in hit_df.iterrows():
                rows.append(
                    {
                        "symbol": sym,
                        "alias_checked": alias,
                        "file_name": hit.get("file_name", ""),
                        "period": hit.get("inferred_date", ""),
                        "relevance": hit.get("relevance", ""),
                        "snippet_match": True,
                        "match_type": "ALIAS_SNIPPET_MATCH",
                        "snippet": hit.get("snippet", ""),
                    }
                )
    if not rows:
        return pd.DataFrame(
            columns=[
                "symbol",
                "alias_checked",
                "file_name",
                "period",
                "relevance",
                "snippet_match",
                "match_type",
                "snippet",
            ]
        )
    return pd.DataFrame(rows).drop_duplicates().reset_index(drop=True)


def build_download_requirements(symbol_audit: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    early_symbols = symbol_audit.loc[symbol_audit["needs_2020_2021_pdfs"], "symbol"].astype(str).tolist()
    for period in ["2020_H1", "2020_H2", "2021_H1", "2021_H2"]:
        rows.append(
            {
                "requirement_type": "BROAD_MARKET_PDF_DOWNLOAD",
                "requirement_key": period,
                "symbols_affected": ";".join(early_symbols),
                "reason": "Missing broad-market PIT review PDF for historical periods that may explain early-era missing symbols.",
                "priority": "HIGH" if early_symbols else "MEDIUM",
            }
        )
    pdf_table_symbols = symbol_audit.loc[symbol_audit["appears_in_selected_pdf_text"], "symbol"].astype(str).tolist()
    if pdf_table_symbols:
        rows.append(
            {
                "requirement_type": "MANUAL_TABLE_EXTRACTION_FROM_EXISTING_PDFS",
                "requirement_key": "SELECTED_PDF_TABLE_EXTRACTION",
                "symbols_affected": ";".join(pdf_table_symbols),
                "reason": "Symbols are already mentioned in downloaded selected PDF text snippets but still need explicit constituent table extraction.",
                "priority": "HIGH",
            }
        )
    external_symbols = symbol_audit.loc[
        symbol_audit["required_evidence_type"] == "EXTERNAL_SOURCE_REQUIRED", "symbol"
    ].astype(str).tolist()
    if external_symbols:
        rows.append(
            {
                "requirement_type": "EXTERNAL_SYMBOL_SPECIFIC_EVIDENCE",
                "requirement_key": "SYMBOL_SPECIFIC_EXTERNAL_MEMBERSHIP_PROOF",
                "symbols_affected": ";".join(external_symbols),
                "reason": "Current local workbook and selected PDFs do not contain enough clean PIT membership evidence for these legacy symbols.",
                "priority": "HIGH",
            }
        )
    ipo_symbols = symbol_audit.loc[
        symbol_audit["required_evidence_type"] == "IPO_OR_NEW_LISTING_MEMBERSHIP", "symbol"
    ].astype(str).tolist()
    if ipo_symbols:
        rows.append(
            {
                "requirement_type": "NEW_LISTING_MEMBERSHIP_EVIDENCE",
                "requirement_key": "IPO_OR_NEW_LISTING_PROOF",
                "symbols_affected": ";".join(ipo_symbols),
                "reason": "These names likely require post-listing index entry proof outside the current workbook coverage.",
                "priority": "HIGH",
            }
        )
    lineage_symbols = symbol_audit.loc[
        symbol_audit["required_evidence_type"] == "SYMBOL_LINEAGE_RESOLUTION", "symbol"
    ].astype(str).tolist()
    if lineage_symbols:
        rows.append(
            {
                "requirement_type": "LINEAGE_TO_MEMBERSHIP_RESOLUTION",
                "requirement_key": "SYMBOL_LINEAGE_TO_INDEX_INTERVAL",
                "symbols_affected": ";".join(lineage_symbols),
                "reason": "Lineage exists, but true PIT membership intervals are still missing.",
                "priority": "MEDIUM",
            }
        )
    return pd.DataFrame(rows).drop_duplicates().reset_index(drop=True)


def choose_recommendation(symbol_audit: pd.DataFrame) -> str:
    need_external = (symbol_audit["required_evidence_type"] == "EXTERNAL_SOURCE_REQUIRED").any()
    need_pdf_table = symbol_audit["appears_in_selected_pdf_text"].any()
    need_old_pdfs = symbol_audit["needs_2020_2021_pdfs"].any()
    if need_external:
        return "EXTERNAL_DATA_REQUIRED"
    if need_pdf_table:
        return "NEEDS_PDF_TABLE_EXTRACTION"
    if need_old_pdfs:
        return "GAP_CLOSURE_READY_AFTER_4_PDFS"
    return "BLOCKER_REMAINS"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    missing = load_csv(OUT_DIR / "old_pool_a_pit_missing_membership.csv")
    snippets = load_csv(OUT_DIR / "pit_press_release_text_snippets.csv")
    trades = load_csv(ROOT / "archive" / "walk_forward_trades.csv")
    _, parquet_status = safe_read_parquet(ROOT / "archive" / "walk_forward_oos_signals.parquet")

    _, symbol_to_aliases, _ = pit.build_name_symbol_aliases()
    pdf_search = build_pdf_search(missing, snippets, symbol_to_aliases)
    trade_materiality = build_trade_materiality(missing, trades)
    trade_materiality_map = trade_materiality.set_index("symbol").to_dict("index") if not trade_materiality.empty else {}

    symbol_rows: list[dict] = []
    for _, row in missing.iterrows():
        sym = row["symbol"]
        pdf_hits = pdf_search[pdf_search["symbol"] == sym]
        pdf_hit = not pdf_hits.empty
        trade_info = trade_materiality_map.get(sym, {})
        first_date = str(row.get("first_old_pool_a_evidence_date", "") or "")
        needs_early = years_2020_2021_help(first_date, sym)
        materiality = trade_info.get("materiality_level", materiality_label(int(row.get("trade_count", 0) or 0)))
        req_type = required_evidence_type(sym, row, pdf_hit)
        symbol_rows.append(
            {
                "symbol": sym,
                "old_pool_a_source_category": row.get("old_pool_a_source_categories", ""),
                "first_old_pool_a_evidence_date": first_date,
                "last_old_pool_a_evidence_date": row.get("last_old_pool_a_evidence_date", ""),
                "trade_count": int(row.get("trade_count", 0) or 0),
                "approx_net_pnl": trade_info.get("approx_net_pnl", math.nan),
                "approx_pct_of_total_net_pnl": trade_info.get("approx_pct_of_total_net_pnl", math.nan),
                "appears_in_lineage": bool(row.get("appears_in_symbol_lineage")),
                "appears_in_delisted_map": bool(row.get("appears_in_delisted_map")),
                "appears_in_selected_pdf_text": pdf_hit,
                "likely_gap_reason": likely_gap_reason(sym, row, pdf_hit),
                "materiality_level": materiality,
                "required_evidence_type": req_type,
                "needs_2020_2021_pdfs": needs_early,
                "can_2020_2021_pdfs_help": "YES" if needs_early else "NO",
                "selected_pdf_match_files": ";".join(sorted(pdf_hits["file_name"].astype(str).unique().tolist())) if pdf_hit else "",
                "selected_pdf_match_snippets": len(pdf_hits),
                "oos_signal_parquet_status": parquet_status,
            }
        )
    symbol_audit = pd.DataFrame(symbol_rows).sort_values(["trade_count", "symbol"], ascending=[False, True]).reset_index(drop=True)

    source_search_rows = pdf_search.to_dict("records") if not pdf_search.empty else []
    for _, row in symbol_audit.iterrows():
        if not row["appears_in_selected_pdf_text"]:
            source_search_rows.append(
                {
                    "symbol": row["symbol"],
                    "alias_checked": ";".join(sorted(symbol_to_aliases.get(row["symbol"], set()))[:5]),
                    "file_name": "",
                    "period": "",
                    "relevance": "",
                    "snippet_match": False,
                    "match_type": "NO_SELECTED_PDF_TEXT_MATCH",
                    "snippet": "",
                }
            )
    source_search = pd.DataFrame(source_search_rows).reset_index(drop=True)

    download_requirements = build_download_requirements(symbol_audit)
    recommendation = choose_recommendation(symbol_audit)
    current_strict = 77.63
    best_case_strict = round(
        (59 + min(4, int(symbol_audit["needs_2020_2021_pdfs"].sum())) + int(symbol_audit["appears_in_selected_pdf_text"].sum()))
        / 76
        * 100.0,
        2,
    )
    realistic_gt_90 = best_case_strict > 90 and not (symbol_audit["required_evidence_type"] == "EXTERNAL_SOURCE_REQUIRED").any()

    summary = pd.DataFrame(
        [
            {
                "current_strict_coverage_pct": current_strict,
                "missing_symbol_count": len(symbol_audit),
                "high_materiality_missing_symbols": int((symbol_audit["materiality_level"] == "HIGH_TRADED").sum()),
                "medium_materiality_missing_symbols": int((symbol_audit["materiality_level"] == "MEDIUM_TRADED").sum()),
                "symbols_helped_by_2020_2021_pdfs": int(symbol_audit["needs_2020_2021_pdfs"].sum()),
                "symbols_needing_existing_pdf_table_extraction": int(symbol_audit["appears_in_selected_pdf_text"].sum()),
                "symbols_needing_external_evidence": int((symbol_audit["required_evidence_type"] == "EXTERNAL_SOURCE_REQUIRED").sum()),
                "strict_coverage_realistically_gt_90_pct": realistic_gt_90,
                "best_case_strict_coverage_pct_directional": best_case_strict,
                "final_recommendation": recommendation,
                "pit_blocker_status": "PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION",
                "oos_signal_parquet_status": parquet_status,
                "production_mutation": False,
            }
        ]
    )

    report = f"""# Old Pool A PIT Gap Closure Audit

Data-integrity audit only. This report does not enable live trading, place orders, call broker/execution_router, mutate production JSON state, modify `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic.

## Executive Verdict
Recommendation: **{recommendation}**

PIT blocker status remains: **PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION**

## 17-Symbol Gap Table
{markdown_table(symbol_audit[['symbol', 'trade_count', 'materiality_level', 'appears_in_lineage', 'appears_in_selected_pdf_text', 'needs_2020_2021_pdfs', 'required_evidence_type', 'likely_gap_reason']], max_rows=30)}

## Which Gaps Likely Resolve With 2020/2021 PDFs
{markdown_table(symbol_audit[symbol_audit['needs_2020_2021_pdfs']][['symbol', 'first_old_pool_a_evidence_date', 'trade_count', 'materiality_level']], max_rows=30)}

## Which Gaps Need Existing PDF Table Extraction
{markdown_table(symbol_audit[symbol_audit['appears_in_selected_pdf_text']][['symbol', 'selected_pdf_match_files', 'required_evidence_type']], max_rows=30)}

## Which Gaps Need External Symbol Evidence
{markdown_table(symbol_audit[symbol_audit['required_evidence_type'] == 'EXTERNAL_SOURCE_REQUIRED'][['symbol', 'trade_count', 'materiality_level', 'likely_gap_reason']], max_rows=30)}

## Trade Materiality
{markdown_table(trade_materiality[['symbol', 'trade_count', 'approx_net_pnl', 'approx_pct_of_total_net_pnl', 'materiality_level', 'survivorship_blocker_materiality']], max_rows=30)}

## Download / Evidence Requirements
{markdown_table(download_requirements, max_rows=30)}

## Can Strict PIT Coverage Realistically Exceed 90%?
- Current strict coverage: **{current_strict:.2f}%**
- Directional best case from currently identified closure paths: **{best_case_strict:.2f}%**
- Realistically >90% with current evidence path: **{'Yes' if realistic_gt_90 else 'No'}**

## Exact Next Task
1. Download the four missing broad-market PDFs for `2020_H1`, `2020_H2`, `2021_H1`, `2021_H2`.
2. Run manual table extraction on any symbol already mentioned in selected PDF text.
3. For residual legacy or renamed names, gather symbol-specific external membership proof instead of guessing.

## No-Production-Mutation Disclaimer
No live trading was enabled. No orders were placed. No broker/execution router was called. No production JSON state, `paper_trades.json`, `master_regime.json`, live strategy logic, or `approved_universe.json` was modified.
"""

    symbol_audit.to_csv(SYMBOL_AUDIT_OUT, index=False)
    source_search.to_csv(SOURCE_SEARCH_OUT, index=False)
    trade_materiality.to_csv(TRADE_MATERIALITY_OUT, index=False)
    download_requirements.to_csv(DOWNLOAD_REQ_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    print(f"Wrote PIT gap-closure audit outputs to {OUT_DIR}")


if __name__ == "__main__":
    main()
