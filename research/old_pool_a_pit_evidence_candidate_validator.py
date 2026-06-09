"""Validate candidate PIT evidence rows and audit trade-date overlap.

Research/data-integrity only. This script does not place orders, call broker or
execution modules, mutate runtime/production JSON state, or modify live
strategy logic.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
import sys
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research import build_pit_universe as pit


MANUAL_DIR = pit.MANUAL_EVIDENCE_DIR
CANDIDATE_CSV = MANUAL_DIR / "pit_symbol_evidence_candidates.csv"
TEMPLATE_CSV = MANUAL_DIR / "pit_symbol_evidence_candidates_template.csv"

OUT_DIR = pit.OUT_DIR
VALIDATION_OUT = OUT_DIR / "old_pool_a_pit_evidence_candidate_validation.csv"
OVERLAP_OUT = OUT_DIR / "old_pool_a_pit_trade_date_overlap_audit.csv"
IMPACT_OUT = OUT_DIR / "old_pool_a_pit_candidate_coverage_impact.csv"
PLAN_OUT = OUT_DIR / "old_pool_a_pit_candidate_acceptance_plan.csv"
REPORT_OUT = OUT_DIR / "old_pool_a_pit_evidence_candidate_report.md"

DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "OLD_POOL_A_PIT_EVIDENCE_CANDIDATE_VALIDATOR.md"

GAP_AUDIT = OUT_DIR / "old_pool_a_pit_gap_symbol_audit.csv"
COVERAGE_AUDIT = OUT_DIR / "old_pool_a_pit_coverage_audit.csv"
MISSING_AUDIT = OUT_DIR / "old_pool_a_pit_missing_membership.csv"
LINEAGE_PATH = OUT_DIR / "symbol_lineage.csv"
MEMBERSHIP_PATH = OUT_DIR / "pit_index_membership.csv"
MANUAL_TEMPLATE = MANUAL_DIR / "manual_pit_membership_evidence_template.csv"
TRADES_PATH = ROOT / "archive" / "walk_forward_trades.csv"
OOS_PARQUET = ROOT / "archive" / "walk_forward_oos_signals.parquet"
LOADER_SUMMARY = OUT_DIR / "old_pool_a_pit_loader_summary.csv"

FOCUS_SYMBOLS = [
    "HYUNDAI",
    "MEDANTA",
    "WAAREEENER",
    "PREMIERENE",
    "ETERNAL",
    "INDIGO",
    "MAZDOCK",
    "DIXON",
    "NESTLEIND",
    "GODFRYPHLP",
]

ANTIGRAVITY_HINTS: dict[str, dict[str, str]] = {
    "NESTLEIND": {"confidence": "HIGH_OFFICIAL", "hint": "Official evidence reportedly found; likely interval or broad-market review."},
    "JIOFIN": {"confidence": "HIGH_OFFICIAL", "hint": "Official evidence reportedly found; likely IPO/new index entry."},
    "HYUNDAI": {"confidence": "HIGH_OFFICIAL", "hint": "Listed Oct 2024; Nifty 500 added 2025-03-28 per search notes."},
    "MAXHEALTH": {"confidence": "HIGH_OFFICIAL", "hint": "Official evidence reportedly found; likely IPO/new index entry."},
    "MEDANTA": {"confidence": "HIGH_OFFICIAL", "hint": "Listed Nov 2022; Nifty 500 added 2024-09-30 per search notes."},
    "INDIGO": {"confidence": "HIGH_OFFICIAL", "hint": "Official evidence reportedly found; review trade dates versus entry window."},
    "ETERNAL": {"confidence": "HIGH_OFFICIAL", "hint": "Nifty 50 row reportedly found; still needs lineage-aware interval review."},
    "MAZDOCK": {"confidence": "MEDIUM_OFFICIAL_DERIVED", "hint": "Derived-official evidence reportedly found; verify interval dates."},
    "DIXON": {"confidence": "MEDIUM_OFFICIAL_DERIVED", "hint": "Derived-official evidence reportedly found; may need 2021 overlap review."},
    "LODHA": {"confidence": "MEDIUM_OFFICIAL_DERIVED", "hint": "Derived-official evidence reportedly found; lineage resolution still needed."},
    "WAAREEENER": {"confidence": "MEDIUM_OFFICIAL_DERIVED", "hint": "Listed Oct 2024; likely Nifty 500 around 2025-03-28."},
    "PREMIERENE": {"confidence": "MEDIUM_OFFICIAL_DERIVED", "hint": "Listed Sep 2024; likely Nifty 500 around 2025-03-28."},
    "AIIL": {"confidence": "MEDIUM_OFFICIAL_DERIVED", "hint": "Derived-official evidence reportedly found; likely IPO/new index entry."},
    "GODFRYPHLP": {"confidence": "MANUAL_REVIEW_NOTE", "hint": "Still needs IndexInclExcl or external evidence."},
    "APARINDS": {"confidence": "MANUAL_REVIEW_NOTE", "hint": "Still needs IndexInclExcl or external evidence."},
    "BLUESTARCO": {"confidence": "MANUAL_REVIEW_NOTE", "hint": "Still needs IndexInclExcl or external evidence."},
    "AIAENG": {"confidence": "MANUAL_REVIEW_NOTE", "hint": "Still needs IndexInclExcl or external evidence."},
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    return pd.read_csv(path)


def safe_read_parquet(path: Path) -> tuple[pd.DataFrame, str]:
    if not path.exists():
        return pd.DataFrame(), "MISSING_FILE"
    try:
        return pd.read_parquet(path), "PARSED"
    except Exception as exc:
        return pd.DataFrame(), f"UNREADABLE_{type(exc).__name__}"


def candidate_template() -> pd.DataFrame:
    gap = read_csv(GAP_AUDIT)
    if gap.empty:
        return pd.DataFrame(columns=pit.MANUAL_EVIDENCE_COLUMNS)
    rows: list[dict[str, Any]] = []
    for _, row in gap.sort_values(["trade_count", "symbol"], ascending=[False, True]).iterrows():
        symbol = pit.normalize_symbol(row.get("symbol"))
        first_date = str(row.get("first_old_pool_a_evidence_date", "") or "")
        needs_pdf = bool(row.get("needs_2020_2021_pdfs", False))
        hint = ANTIGRAVITY_HINTS.get(symbol, {})
        note_parts = [
            f"Required evidence type from gap audit: {row.get('required_evidence_type', 'UNKNOWN')}.",
        ]
        if first_date:
            note_parts.append(f"First Old Pool A evidence date={first_date}.")
        if needs_pdf:
            note_parts.append("2020/2021 broad-market PDF may help.")
        if hint.get("confidence"):
            note_parts.append(f"Antigravity hint confidence={hint['confidence']}.")
        if hint.get("hint"):
            note_parts.append(hint["hint"])
        rows.append(
            {
                "symbol": symbol,
                "index_name": "",
                "membership_start": "",
                "membership_end": "",
                "evidence_type": "",
                "source_name": "",
                "source_url_or_file": "",
                "source_date": "",
                "source_confidence": "",
                "notes": " ".join(note_parts),
            }
        )
    return pd.DataFrame(rows, columns=pit.MANUAL_EVIDENCE_COLUMNS)


def ensure_template() -> pd.DataFrame:
    MANUAL_DIR.mkdir(parents=True, exist_ok=True)
    template = candidate_template()
    template.to_csv(TEMPLATE_CSV, index=False)
    return template


def load_candidates() -> tuple[pd.DataFrame, str]:
    if CANDIDATE_CSV.exists():
        df = read_csv(CANDIDATE_CSV)
        return df.reindex(columns=pit.MANUAL_EVIDENCE_COLUMNS), "CANDIDATE_FILE_LOADED"
    template = ensure_template()
    return template, "TEMPLATE_CREATED_NO_CANDIDATES"


def old_pool_a_trade_windows() -> pd.DataFrame:
    gap = read_csv(GAP_AUDIT)
    cols = [
        "symbol",
        "old_pool_a_source_category",
        "first_old_pool_a_evidence_date",
        "last_old_pool_a_evidence_date",
        "trade_count",
    ]
    if gap.empty:
        return pd.DataFrame(columns=cols + ["first_trade_date", "last_trade_date"])
    base = gap[cols].copy()
    base["symbol"] = base["symbol"].map(pit.normalize_symbol)
    base["first_trade_date"] = ""
    base["last_trade_date"] = ""
    trades = read_csv(TRADES_PATH)
    if not trades.empty and {"ticker", "entry_date", "exit_date"}.issubset(trades.columns):
        trades = trades.copy()
        trades["symbol"] = trades["ticker"].map(pit.normalize_symbol)
        trades["entry_date"] = trades["entry_date"].map(pit.parse_date)
        trades["exit_date"] = trades["exit_date"].map(pit.parse_date)
        grouped = trades.groupby("symbol")
        for symbol, group in grouped:
            base.loc[base["symbol"] == symbol, "first_trade_date"] = group["entry_date"].replace("", pd.NA).dropna().min()
            base.loc[base["symbol"] == symbol, "last_trade_date"] = group["exit_date"].replace("", pd.NA).dropna().max()
    return base


def validate_candidates(candidates: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for idx, row in candidates.fillna("").iterrows():
        record = {col: str(row.get(col, "")).strip() for col in pit.MANUAL_EVIDENCE_COLUMNS}
        symbol = pit.normalize_symbol(record["symbol"])
        index_name_norm = pit.normalize_index(record["index_name"]) if record["index_name"] else ""
        membership_start = pit.parse_date(record["membership_start"])
        membership_end = pit.parse_date(record["membership_end"])
        source_date = pit.parse_date(record["source_date"])
        evidence_type = record["evidence_type"].strip().upper()
        source_conf = record["source_confidence"].strip().upper()
        source_ref = record["source_url_or_file"]
        source_ref_missing = source_ref in {"", "NEEDS_EXACT_SOURCE"}
        reasons: list[str] = []
        status = "INVALID"

        evidence_blank = not any(
            [
                record["index_name"],
                record["membership_start"],
                record["membership_end"],
                record["evidence_type"],
                record["source_name"],
                record["source_url_or_file"],
                record["source_date"],
                record["source_confidence"],
            ]
        )
        if symbol and evidence_blank:
            status = "PLACEHOLDER"
            reasons.append("TEMPLATE_AWAITING_EVIDENCE")
        else:
            if not symbol:
                reasons.append("SYMBOL_MISSING")
            if source_ref_missing:
                reasons.append("SOURCE_REFERENCE_MISSING")
            if source_conf and source_conf not in pit.ALLOWED_MANUAL_CONFIDENCE:
                reasons.append("SOURCE_CONFIDENCE_INVALID")
            if evidence_type and evidence_type not in pit.ALLOWED_MANUAL_EVIDENCE_TYPES:
                reasons.append("EVIDENCE_TYPE_INVALID")
            if record["index_name"] and index_name_norm in {"", "UNKNOWN_INDEX"}:
                reasons.append("INDEX_NAME_UNNORMALIZED")
            if record["membership_start"] and not membership_start:
                reasons.append("MEMBERSHIP_START_INVALID")
            if record["membership_end"] and not membership_end:
                reasons.append("MEMBERSHIP_END_INVALID")
            if record["source_date"] and not source_date:
                reasons.append("SOURCE_DATE_INVALID")

            if source_conf in {"LOW_UNVERIFIED", "REJECTED"}:
                status = "LOW_CONFIDENCE_NOT_ACCEPTED"
                reasons.append("LOW_CONFIDENCE_NOT_ACCEPTED")
            elif source_ref_missing:
                status = "NEEDS_SOURCE"
            elif evidence_type not in pit.MEMBERSHIP_ELIGIBLE_EVIDENCE_TYPES:
                status = "INVALID"
                reasons.append("STRICT_MEMBERSHIP_EVIDENCE_TYPE_NOT_ELIGIBLE")
            elif not membership_start and evidence_type in pit.MEMBERSHIP_ELIGIBLE_EVIDENCE_TYPES:
                status = "NEEDS_DATE"
                reasons.append("MEMBERSHIP_START_REQUIRED")
            elif reasons:
                status = "INVALID"
            elif source_conf in pit.ACCEPTED_MEMBERSHIP_CONFIDENCE:
                status = "ACCEPTABLE_FOR_MANUAL_TEMPLATE"
            else:
                status = "INVALID"
                reasons.append("STRICT_MEMBERSHIP_CONFIDENCE_NOT_MET")

        rows.append(
            {
                "row_number": idx + 1,
                "symbol": symbol,
                "index_name_input": record["index_name"],
                "index_name_normalized": index_name_norm,
                "membership_start": membership_start,
                "membership_end": membership_end,
                "evidence_type": evidence_type,
                "source_name": record["source_name"],
                "source_url_or_file": source_ref,
                "source_date": source_date,
                "source_confidence": source_conf,
                "candidate_status": status,
                "candidate_accepts_strict_membership": status == "ACCEPTABLE_FOR_MANUAL_TEMPLATE",
                "reason_codes": "|".join(reasons),
                "notes": record["notes"],
            }
        )
    return pd.DataFrame(rows)


def overlap_audit(validation: pd.DataFrame) -> pd.DataFrame:
    windows = old_pool_a_trade_windows()
    trades = read_csv(TRADES_PATH)
    if not trades.empty and {"ticker", "entry_date", "exit_date"}.issubset(trades.columns):
        trades = trades.copy()
        trades["symbol"] = trades["ticker"].map(pit.normalize_symbol)
        trades["entry_date"] = pd.to_datetime(trades["entry_date"], errors="coerce")
        trades["exit_date"] = pd.to_datetime(trades["exit_date"], errors="coerce")
    else:
        trades = pd.DataFrame(columns=["symbol", "entry_date", "exit_date"])

    oos_df, oos_status = safe_read_parquet(OOS_PARQUET)
    if not oos_df.empty:
        date_col = next((c for c in oos_df.columns if str(c).lower() in {"date", "entry_date", "signal_date"}), None)
        symbol_col = next((c for c in oos_df.columns if str(c).lower() in {"symbol", "ticker"}), None)
        if date_col and symbol_col:
            oos_df = oos_df[[symbol_col, date_col]].copy()
            oos_df["symbol"] = oos_df[symbol_col].map(pit.normalize_symbol)
            oos_df["signal_date"] = pd.to_datetime(oos_df[date_col], errors="coerce")
        else:
            oos_df = pd.DataFrame(columns=["symbol", "signal_date"])
    else:
        oos_df = pd.DataFrame(columns=["symbol", "signal_date"])

    rows: list[dict[str, Any]] = []
    for _, row in validation.iterrows():
        symbol = row["symbol"]
        meta = windows[windows["symbol"] == symbol]
        meta_row = meta.iloc[0].to_dict() if not meta.empty else {}
        trade_count = int(meta_row.get("trade_count", 0) or 0)
        trade_slice = trades[trades["symbol"] == symbol] if not trades.empty else pd.DataFrame()
        oos_slice = oos_df[oos_df["symbol"] == symbol] if not oos_df.empty else pd.DataFrame()
        start = pit.parse_datetime(row.get("membership_start"))
        end = pit.parse_datetime(row.get("membership_end"))

        pre_count = 0
        post_count = 0
        violation_dates: list[pd.Timestamp] = []
        if trade_count > 0 and not trade_slice.empty and not pd.isna(start):
            pre_count = int((trade_slice["entry_date"] < start).sum())
            violation_dates.extend(trade_slice.loc[trade_slice["entry_date"] < start, "entry_date"].dropna().tolist())
        if trade_count > 0 and not trade_slice.empty and not pd.isna(end):
            post_count = int((trade_slice["exit_date"] > end).sum())
            violation_dates.extend(trade_slice.loc[trade_slice["exit_date"] > end, "exit_date"].dropna().tolist())

        if trade_count == 0:
            status = "OOS_ONLY_NO_TRADES"
            all_inside = "unknown"
        elif pd.isna(start):
            status = "INSUFFICIENT_DATES"
            all_inside = "unknown"
        elif pre_count > 0:
            status = "POSSIBLE_PRE_MEMBERSHIP_VIOLATION"
            all_inside = "no"
        elif not pd.isna(end) and post_count > 0:
            status = "POSSIBLE_POST_MEMBERSHIP_VIOLATION"
            all_inside = "no"
        else:
            status = "NO_VIOLATION_FOUND"
            all_inside = "yes"

        first_violation = min(violation_dates).strftime("%Y-%m-%d") if violation_dates else ""
        rows.append(
            {
                "symbol": symbol,
                "candidate_status": row["candidate_status"],
                "source_confidence": row["source_confidence"],
                "index_name_normalized": row["index_name_normalized"],
                "membership_start": row["membership_start"],
                "membership_end": row["membership_end"],
                "first_old_pool_a_evidence_date": meta_row.get("first_old_pool_a_evidence_date", ""),
                "last_old_pool_a_evidence_date": meta_row.get("last_old_pool_a_evidence_date", ""),
                "first_trade_date": meta_row.get("first_trade_date", ""),
                "last_trade_date": meta_row.get("last_trade_date", ""),
                "trade_count": trade_count,
                "oos_signal_status": oos_status,
                "oos_signal_rows": int(len(oos_slice)),
                "all_trades_inside_membership_window": all_inside,
                "pre_membership_trade_count": pre_count,
                "post_membership_trade_count": post_count,
                "first_violation_date": first_violation,
                "violation_status": status,
                "focus_symbol": symbol in FOCUS_SYMBOLS,
            }
        )
    return pd.DataFrame(rows)


def coverage_impact(validation: pd.DataFrame) -> pd.DataFrame:
    loader = read_csv(LOADER_SUMMARY)
    current_strict = float(loader.iloc[0]["strict_pit_membership_coverage_pct"]) if not loader.empty else 0.0
    current_missing = int(loader.iloc[0]["missing_symbol_count"]) if not loader.empty else 0
    accepted = validation[validation["candidate_accepts_strict_membership"] == True].copy()  # noqa: E712
    accepted_symbols = accepted["symbol"].map(pit.normalize_symbol).replace("", pd.NA).dropna().unique().tolist()
    missing = read_csv(MISSING_AUDIT)
    current_missing_symbols = set(missing["symbol"].map(pit.normalize_symbol)) if not missing.empty else set()
    accepted_missing = sorted(current_missing_symbols.intersection(set(accepted_symbols)))
    old_cov = read_csv(COVERAGE_AUDIT)
    total_symbols = len(old_cov) if not old_cov.empty else 76
    accepted_count = len(accepted_missing)
    post_missing = max(current_missing - accepted_count, 0)
    post_strict = round(((total_symbols - post_missing) / total_symbols) * 100.0, 2) if total_symbols else 0.0
    still_missing = sorted(current_missing_symbols - set(accepted_missing))
    return pd.DataFrame(
        [
            {
                "current_strict_coverage_pct": current_strict,
                "candidate_accepted_strict_coverage_pct": post_strict,
                "coverage_delta_pct": round(post_strict - current_strict, 2),
                "current_missing_symbol_count": current_missing,
                "candidate_accepted_missing_symbol_count": post_missing,
                "accepted_candidate_symbol_count": accepted_count,
                "accepted_candidate_symbols": "|".join(accepted_missing),
                "symbols_still_missing": "|".join(still_missing),
                "gt_90pct_possible_if_accepted": post_strict > 90.0,
            }
        ]
    )


def acceptance_plan(validation: pd.DataFrame, overlap: pd.DataFrame) -> pd.DataFrame:
    accepted = validation[validation["candidate_accepts_strict_membership"] == True].copy()  # noqa: E712
    if accepted.empty:
        return pd.DataFrame(
            columns=[
                "symbol",
                "index_name_normalized",
                "membership_start",
                "membership_end",
                "source_name",
                "source_url_or_file",
                "source_date",
                "source_confidence",
                "candidate_status",
                "violation_status",
                "manual_copy_recommendation",
            ]
        )
    merged = accepted.merge(
        overlap[["symbol", "violation_status", "pre_membership_trade_count", "post_membership_trade_count"]],
        on="symbol",
        how="left",
    )
    merged["manual_copy_recommendation"] = merged["violation_status"].map(
        lambda x: "COPY_AFTER_REVIEW"
        if x in {"NO_VIOLATION_FOUND", "OOS_ONLY_NO_TRADES"}
        else "HOLD_FOR_REVIEW"
    )
    return merged[
        [
            "symbol",
            "index_name_normalized",
            "membership_start",
            "membership_end",
            "source_name",
            "source_url_or_file",
            "source_date",
            "source_confidence",
            "candidate_status",
            "violation_status",
            "manual_copy_recommendation",
        ]
    ].sort_values(["manual_copy_recommendation", "symbol"]).reset_index(drop=True)


def markdown_table(df: pd.DataFrame, max_rows: int = 30) -> str:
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


def write_doc() -> None:
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(
        """# Old Pool A PIT Evidence Candidate Validator

This validator creates a reviewable candidate intake sheet for external PIT evidence and audits whether candidate membership windows overlap cleanly with Old Pool A trade dates.

## Safety
- Data-integrity validation only
- No live trading
- No order placement
- No broker or execution-router calls
- No mutation of `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic

## Inputs
- Optional candidate CSV: `data/pit_universe_raw/manual_evidence/pit_symbol_evidence_candidates.csv`
- Template fallback: `data/pit_universe_raw/manual_evidence/pit_symbol_evidence_candidates_template.csv`

## Candidate Statuses
- `ACCEPTABLE_FOR_MANUAL_TEMPLATE`
- `NEEDS_DATE`
- `NEEDS_SOURCE`
- `LOW_CONFIDENCE_NOT_ACCEPTED`
- `INVALID`
- `PLACEHOLDER`

## Overlap Rule
Candidate evidence is not auto-accepted into PIT coverage. Trade dates must still be checked against the proposed membership window so post-listing additions are not backfilled into earlier trades.
""",
        encoding="utf-8",
    )


def write_report(
    source_mode: str,
    validation: pd.DataFrame,
    overlap: pd.DataFrame,
    impact: pd.DataFrame,
    plan: pd.DataFrame,
) -> None:
    accepted = validation[validation["candidate_status"] == "ACCEPTABLE_FOR_MANUAL_TEMPLATE"]
    focus = overlap[overlap["focus_symbol"] == True].copy()  # noqa: E712
    likely_violations = overlap[
        overlap["violation_status"].isin(
            ["POSSIBLE_PRE_MEMBERSHIP_VIOLATION", "POSSIBLE_POST_MEMBERSHIP_VIOLATION"]
        )
    ].copy()
    verdict = (
        "NO_CANDIDATE_EVIDENCE_LOADED"
        if source_mode != "CANDIDATE_FILE_LOADED"
        else "CANDIDATE_VALIDATION_COMPLETE"
    )
    report = f"""# Old Pool A PIT Evidence Candidate Validator Report

Research/data-integrity only. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic was modified.

## Executive Verdict
Verdict: **{verdict}**

- Candidate source mode: `{source_mode}`
- Candidate rows acceptable for strict manual template: `{len(accepted)}`
- Likely PIT window violations flagged: `{len(likely_violations)}`

## Candidate Validation
{markdown_table(validation, max_rows=40)}

## Trade-Date Overlap Audit
{markdown_table(overlap, max_rows=40)}

## Focus Symbols
{markdown_table(focus, max_rows=20)}

## Candidate Coverage Impact
{markdown_table(impact, max_rows=10)}

## Acceptance Plan
{markdown_table(plan, max_rows=40)}

## Exact Next Task
1. Populate `pit_symbol_evidence_candidates.csv` or copy the generated template and fill real source URLs/files and membership dates.
2. Re-run this validator and review `POSSIBLE_PRE_MEMBERSHIP_VIOLATION` rows before copying anything into the manual PIT template.
3. Only after review, manually copy `COPY_AFTER_REVIEW` rows into `manual_pit_membership_evidence_template.csv`.

Generated: {datetime.now().isoformat(timespec="seconds")}
"""
    REPORT_OUT.write_text(report, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MANUAL_DIR.mkdir(parents=True, exist_ok=True)

    candidates, source_mode = load_candidates()
    validation = validate_candidates(candidates)
    overlap = overlap_audit(validation)
    impact = coverage_impact(validation)
    plan = acceptance_plan(validation, overlap)

    validation.to_csv(VALIDATION_OUT, index=False)
    overlap.to_csv(OVERLAP_OUT, index=False)
    impact.to_csv(IMPACT_OUT, index=False)
    plan.to_csv(PLAN_OUT, index=False)
    write_report(source_mode, validation, overlap, impact, plan)
    write_doc()
    print(f"Wrote PIT evidence candidate validator outputs to {pit.rel(OUT_DIR)}")


if __name__ == "__main__":
    main()
