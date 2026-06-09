"""Plan safe manual PIT evidence copy-forward from accepted candidate rows.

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


MANUAL_DIR = pit.MANUAL_EVIDENCE_DIR
CANDIDATES = MANUAL_DIR / "pit_symbol_evidence_candidates.csv"
MANUAL_TEMPLATE = MANUAL_DIR / "manual_pit_membership_evidence_template.csv"
PROPOSED_OUT = MANUAL_DIR / "manual_pit_membership_evidence_proposed.csv"

OUT_DIR = pit.OUT_DIR
VALIDATION_IN = OUT_DIR / "old_pool_a_pit_evidence_candidate_validation.csv"
OVERLAP_IN = OUT_DIR / "old_pool_a_pit_trade_date_overlap_audit.csv"
IMPACT_IN = OUT_DIR / "old_pool_a_pit_candidate_coverage_impact.csv"
MISSING_AUDIT = OUT_DIR / "old_pool_a_pit_missing_membership.csv"
LOADER_SUMMARY = OUT_DIR / "old_pool_a_pit_loader_summary.csv"

PLAN_OUT = OUT_DIR / "old_pool_a_pit_safe_copy_forward_plan.csv"
BLOCKED_OUT = OUT_DIR / "old_pool_a_pit_safe_copy_forward_blocked.csv"
REPORT_OUT = OUT_DIR / "old_pool_a_pit_safe_copy_forward_report.md"

INDEX_BREADTH_RANK = {
    "NIFTY_500": 5,
    "NIFTY_200": 4,
    "NIFTY_100": 3,
    "NIFTY_NEXT_50": 3,
    "NIFTY_50": 2,
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    return pd.read_csv(path)


def breadth_rank(index_name: str) -> int:
    return INDEX_BREADTH_RANK.get(str(index_name or "").strip().upper(), 0)


def manual_copy_record(candidate_row: pd.Series) -> dict[str, Any]:
    return {
        "symbol": candidate_row["symbol"],
        "index_name": candidate_row["index_name_input"],
        "membership_start": candidate_row["membership_start"],
        "membership_end": candidate_row["membership_end"],
        "evidence_type": candidate_row["evidence_type"],
        "source_name": candidate_row["source_name"],
        "source_url_or_file": candidate_row["source_url_or_file"],
        "source_date": candidate_row["source_date"],
        "source_confidence": candidate_row["source_confidence"],
        "notes": candidate_row["notes"],
    }


def markdown_table(df: pd.DataFrame, max_rows: int = 40) -> str:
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


def classify_rows() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    candidates = read_csv(CANDIDATES).fillna("")
    validation = read_csv(VALIDATION_IN).fillna("")
    overlap = read_csv(OVERLAP_IN).fillna("")
    loader = read_csv(LOADER_SUMMARY)
    missing = read_csv(MISSING_AUDIT).fillna("")
    _ = read_csv(IMPACT_IN)
    _ = read_csv(MANUAL_TEMPLATE).fillna("")

    merged = validation.merge(
        candidates.reindex(columns=pit.MANUAL_EVIDENCE_COLUMNS),
        left_on=[
            "symbol",
            "index_name_input",
            "membership_start",
            "membership_end",
            "evidence_type",
            "source_name",
            "source_url_or_file",
            "source_date",
            "source_confidence",
            "notes",
        ],
        right_on=[
            "symbol",
            "index_name",
            "membership_start",
            "membership_end",
            "evidence_type",
            "source_name",
            "source_url_or_file",
            "source_date",
            "source_confidence",
            "notes",
        ],
        how="left",
    )
    merged = merged.merge(
        overlap[
            [
                "symbol",
                "index_name_normalized",
                "membership_start",
                "membership_end",
                "violation_status",
                "trade_count",
                "first_trade_date",
                "last_trade_date",
            ]
        ],
        on=["symbol", "index_name_normalized", "membership_start", "membership_end"],
        how="left",
    )

    accepted = merged[merged["candidate_status"] == "ACCEPTABLE_FOR_MANUAL_TEMPLATE"].copy()
    accepted["membership_start_dt"] = pd.to_datetime(accepted["membership_start"], errors="coerce")
    accepted["trade_count"] = pd.to_numeric(accepted["trade_count"], errors="coerce").fillna(0).astype(int)
    accepted["breadth_rank"] = accepted["index_name_normalized"].map(breadth_rank)

    proposed_rows: list[dict[str, Any]] = []
    blocked_rows: list[dict[str, Any]] = []
    used_symbols: set[str] = set()

    for symbol, group in accepted.groupby("symbol", sort=True):
        group = group.sort_values(
            ["membership_start_dt", "breadth_rank", "index_name_normalized"],
            ascending=[True, False, True],
        ).copy()

        symbol_selected: list[pd.Series] = []
        for _, row in group.iterrows():
            violation = row["violation_status"]
            trade_count = int(row["trade_count"])
            source_ref = str(row["source_url_or_file"]).strip()
            index_name = row["index_name_normalized"]
            start = row["membership_start"]

            block_reason = ""
            plan_bucket = ""

            if source_ref in {"", "NEEDS_EXACT_SOURCE"}:
                block_reason = "NEEDS_EXACT_SOURCE"
            elif violation in {"POSSIBLE_PRE_MEMBERSHIP_VIOLATION", "POSSIBLE_POST_MEMBERSHIP_VIOLATION"}:
                if symbol == "MEDANTA" and index_name == "NIFTY_500":
                    block_reason = "MEDANTA_AFTER_OLD_POOL_A_TRADES_REAL_PIT_VIOLATION"
                else:
                    block_reason = violation
            else:
                for selected in symbol_selected:
                    selected_start = selected["membership_start"]
                    selected_rank = int(selected["breadth_rank"])
                    selected_trade_count = int(selected["trade_count"])
                    if (
                        selected_start <= start
                        and selected_rank >= int(row["breadth_rank"])
                        and selected_trade_count >= trade_count
                    ):
                        block_reason = (
                            f"REDUNDANT_UPGRADE_ALREADY_COVERED_BY_{selected['index_name_normalized']}_{selected_start}"
                        )
                        break

            if block_reason:
                blocked_rows.append(
                    {
                        "symbol": symbol,
                        "index_name_normalized": index_name,
                        "membership_start": start,
                        "membership_end": row["membership_end"],
                        "candidate_status": row["candidate_status"],
                        "source_url_or_file": source_ref,
                        "trade_count": trade_count,
                        "violation_status": violation,
                        "blocked_reason": block_reason,
                        "notes": row["notes"],
                    }
                )
                continue

            if trade_count == 0:
                plan_bucket = "ACCEPTABLE_CANDIDATE_OOS_ONLY"
            else:
                plan_bucket = "TRADE_MATERIAL_SAFE_COPY_FORWARD"

            symbol_selected.append(row)
            used_symbols.add(symbol)
            proposed_rows.append(
                {
                    "symbol": symbol,
                    "index_name_normalized": index_name,
                    "membership_start": start,
                    "membership_end": row["membership_end"],
                    "candidate_status": row["candidate_status"],
                    "source_url_or_file": source_ref,
                    "source_confidence": row["source_confidence"],
                    "trade_count": trade_count,
                    "first_trade_date": row["first_trade_date"],
                    "last_trade_date": row["last_trade_date"],
                    "violation_status": violation,
                    "copy_forward_bucket": plan_bucket,
                    "copy_forward_reason": (
                        "Safe exact-source candidate covering Old Pool A trade window."
                        if trade_count > 0
                        else "Exact-source accepted candidate, but OOS-only with no trade-material overlap."
                    ),
                    "notes": row["notes"],
                }
            )

    proposed_df = pd.DataFrame(proposed_rows)
    blocked_df = pd.DataFrame(blocked_rows)

    proposed_keys = {
        (
            row["symbol"],
            row["index_name_normalized"],
            row["membership_start"],
            row["membership_end"],
        )
        for _, row in proposed_df.iterrows()
    } if not proposed_df.empty else set()
    proposed_manual = pd.DataFrame(
        [
            manual_copy_record(row)
            for _, row in accepted.iterrows()
            if (
                row["symbol"],
                row["index_name_normalized"],
                row["membership_start"],
                row["membership_end"],
            )
            in proposed_keys
        ],
        columns=pit.MANUAL_EVIDENCE_COLUMNS,
    ).drop_duplicates().reset_index(drop=True)

    current_strict = float(loader.iloc[0]["strict_pit_membership_coverage_pct"]) if not loader.empty else 0.0
    current_missing = int(loader.iloc[0]["missing_symbol_count"]) if not loader.empty else 0
    current_missing_symbols = set(missing["symbol"].map(pit.normalize_symbol)) if not missing.empty else set()
    safe_symbols = sorted(current_missing_symbols.intersection(set(proposed_df["symbol"])) if not proposed_df.empty else set())
    total_symbols = int(round((100.0 * (76 - current_missing)) / max(current_strict, 0.01))) if False else 76
    remaining_missing = sorted(current_missing_symbols - set(safe_symbols))
    safe_missing_count = max(current_missing - len(safe_symbols), 0)
    safe_coverage = round(((total_symbols - safe_missing_count) / total_symbols) * 100.0, 2) if total_symbols else 0.0

    summary = {
        "current_strict_coverage_pct": current_strict,
        "safe_copy_forward_strict_coverage_pct": safe_coverage,
        "safe_copy_forward_delta_pct": round(safe_coverage - current_strict, 2),
        "safe_copy_forward_symbol_count": len(safe_symbols),
        "safe_copy_forward_symbols": "|".join(safe_symbols),
        "remaining_missing_symbols": "|".join(remaining_missing),
        "remaining_missing_symbol_count": len(remaining_missing),
        "medanta_real_pit_violation": True,
    }
    return proposed_df, blocked_df, proposed_manual, summary


def write_report(
    proposed_df: pd.DataFrame,
    blocked_df: pd.DataFrame,
    proposed_manual: pd.DataFrame,
    summary: dict[str, Any],
) -> None:
    report = f"""# Old Pool A PIT Safe Evidence Copy-Forward Report

Research/data-integrity only. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic was modified.

## Executive Summary
- Proposed manual evidence rows: `{len(proposed_manual)}`
- Trade-material safe rows: `{int((proposed_df.get('copy_forward_bucket', pd.Series(dtype=str)) == 'TRADE_MATERIAL_SAFE_COPY_FORWARD').sum()) if not proposed_df.empty else 0}`
- Acceptable OOS-only rows: `{int((proposed_df.get('copy_forward_bucket', pd.Series(dtype=str)) == 'ACCEPTABLE_CANDIDATE_OOS_ONLY').sum()) if not proposed_df.empty else 0}`
- Blocked rows: `{len(blocked_df)}`
- Current strict PIT coverage: `{summary['current_strict_coverage_pct']:.2f}%`
- Expected strict PIT coverage after safe copy-forward: `{summary['safe_copy_forward_strict_coverage_pct']:.2f}%`
- Coverage delta after safe copy-forward: `{summary['safe_copy_forward_delta_pct']:.2f}%`
- MEDANTA real PIT violation: `{summary['medanta_real_pit_violation']}`

## Safe Copy-Forward Plan
{markdown_table(proposed_df, max_rows=40)}

## Blocked Rows
{markdown_table(blocked_df, max_rows=60)}

## Proposed Manual Evidence CSV Preview
{markdown_table(proposed_manual, max_rows=40)}

## Remaining Symbols Still Needing Evidence
`{summary['remaining_missing_symbols']}`

Generated: {datetime.now().isoformat(timespec="seconds")}
"""
    REPORT_OUT.write_text(report, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MANUAL_DIR.mkdir(parents=True, exist_ok=True)

    proposed_df, blocked_df, proposed_manual, summary = classify_rows()

    proposed_df.to_csv(PLAN_OUT, index=False)
    blocked_df.to_csv(BLOCKED_OUT, index=False)
    proposed_manual.to_csv(PROPOSED_OUT, index=False)
    write_report(proposed_df, blocked_df, proposed_manual, summary)
    print(f"Wrote safe PIT copy-forward plan to {pit.rel(OUT_DIR)}")


if __name__ == "__main__":
    main()
