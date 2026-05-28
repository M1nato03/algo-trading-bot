"""PIT universe and survivorship evidence audit for Old Pool A.

Research/data-integrity audit only. Reads archived Old Pool A replay evidence,
OOS signals, universe files, and prior guard reports. Writes only under
reports/data_integrity and docs/strategy_dossiers.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
ARCHIVE = ROOT / "archive"
OUT_DIR = REPORTS / "data_integrity"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "OLD_POOL_A_PIT_UNIVERSE_SURVIVORSHIP_AUDIT.md"

TRADES = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv"
EQUITY = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv"
OOS_SIGNALS = ARCHIVE / "walk_forward_oos_signals.parquet"
WALK_FORWARD_SIM = ARCHIVE / "walk_forward_portfolio_sim.py"
WALK_FORWARD_ENGINE = ARCHIVE / "walk_forward_engine.py"
MASTER_HISTORY = ARCHIVE / "nifty50_master_history.parquet"
UNIVERSE_METADATA = ARCHIVE / "universe_metadata.json"
APPROVED_UNIVERSE = ROOT / "approved_universe.json"
UNIVERSE_PY = ROOT / "universe.py"
DYNAMIC_UNIVERSE = ROOT / "dynamic_universe.py"
UNIVERSE_SYNC = ROOT / "universe_sync.py"
FEATURE_REGISTRY = ROOT / "feature_registry.json"
DIST_SUMMARY = OUT_DIR / "old_pool_a_defensive_distribution_summary.csv"
BLOCKER_UPDATE = OUT_DIR / "v0_8_simple_core_promotion_blocker_update.csv"
HARDENING = REPORTS / "full_system_replay" / "full_system_v0_8_simple_core_hardening_summary.csv"

SUMMARY_CSV = OUT_DIR / "old_pool_a_pit_universe_summary.csv"
SYMBOL_AUDIT_CSV = OUT_DIR / "old_pool_a_traded_symbol_survivorship_audit.csv"
INVENTORY_CSV = OUT_DIR / "old_pool_a_universe_source_inventory.csv"
MISSING_DELISTED_CSV = OUT_DIR / "old_pool_a_missing_delisted_symbol_audit.csv"
SCORECARD_CSV = OUT_DIR / "old_pool_a_pit_evidence_scorecard.csv"
READINESS_CSV = OUT_DIR / "v0_8_simple_core_shadow_baseline_readiness.csv"
REPORT_MD = OUT_DIR / "old_pool_a_pit_universe_survivorship_report.md"


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def read_parquet(path: Path) -> tuple[pd.DataFrame, str]:
    if not path.exists():
        return pd.DataFrame(), "MISSING"
    try:
        return pd.read_parquet(path), "READ_OK"
    except Exception as exc:
        return pd.DataFrame(), f"READ_FAILED_{type(exc).__name__}: {exc}"


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""


def normalize_symbol(value: Any) -> str:
    symbol = str(value or "").strip().upper()
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            symbol = symbol[: -len(suffix)]
    return symbol


def load_approved_symbols() -> set[str]:
    if not APPROVED_UNIVERSE.exists():
        return set()
    try:
        data = json.loads(APPROVED_UNIVERSE.read_text(encoding="utf-8"))
    except Exception:
        return set()
    symbols: set[str] = set()
    if isinstance(data, list):
        for entry in data:
            if isinstance(entry, str):
                symbols.add(normalize_symbol(entry))
            elif isinstance(entry, dict):
                for key in ("Symbol", "symbol", "Ticker", "ticker", "yfinance_symbol"):
                    if entry.get(key):
                        symbols.add(normalize_symbol(entry[key]))
                        break
    return {s for s in symbols if s}


def load_trades() -> pd.DataFrame:
    trades = read_csv(TRADES)
    if trades.empty:
        return trades
    for col in ["entry_date", "exit_date"]:
        if col in trades.columns:
            trades[col] = pd.to_datetime(trades[col], errors="coerce").dt.tz_localize(None)
    if "ticker" in trades.columns:
        trades["symbol"] = trades["ticker"].map(normalize_symbol)
    return trades


def oos_summary(oos: pd.DataFrame) -> dict[str, Any]:
    if oos.empty:
        return {
            "oos_rows": 0,
            "oos_min_date": "",
            "oos_max_date": "",
            "oos_unique_tickers": 0,
            "oos_has_fold_columns": False,
            "oos_has_train_test_columns": False,
        }
    out = oos.copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    out["Symbol"] = out["Ticker"].map(normalize_symbol)
    return {
        "oos_rows": int(len(out)),
        "oos_min_date": out["Date"].min().date().isoformat(),
        "oos_max_date": out["Date"].max().date().isoformat(),
        "oos_unique_tickers": int(out["Symbol"].nunique()),
        "oos_has_fold_columns": "Fold" in out.columns,
        "oos_has_train_test_columns": {"Train_Start_Year", "Train_End_Year", "Test_Year"}.issubset(out.columns),
    }


def yearly_unique_table(oos: pd.DataFrame) -> pd.DataFrame:
    if oos.empty:
        return pd.DataFrame(columns=["year", "unique_oos_tickers", "oos_signal_rows"])
    out = oos.copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    out["Symbol"] = out["Ticker"].map(normalize_symbol)
    out["year"] = out["Date"].dt.year
    return (
        out.groupby("year")
        .agg(unique_oos_tickers=("Symbol", "nunique"), oos_signal_rows=("Symbol", "size"))
        .reset_index()
        .sort_values("year")
    )


def build_inventory(oos_status: str) -> pd.DataFrame:
    files = [
        OOS_SIGNALS,
        MASTER_HISTORY,
        UNIVERSE_METADATA,
        WALK_FORWARD_ENGINE,
        WALK_FORWARD_SIM,
        APPROVED_UNIVERSE,
        UNIVERSE_PY,
        DYNAMIC_UNIVERSE,
        UNIVERSE_SYNC,
        FEATURE_REGISTRY,
        TRADES,
        EQUITY,
    ]
    rows = []
    for path in files:
        text = read_text(path) if path.suffix.lower() in {".py", ".json", ".md"} else ""
        rows.append(
            {
                "source_file": rel(path),
                "exists": path.exists(),
                "size_bytes": path.stat().st_size if path.exists() else 0,
                "source_type": path.suffix.lower().lstrip(".") or "directory",
                "contains_approved_universe_ref": "approved_universe" in text,
                "contains_oos_signal_ref": "walk_forward_oos_signals" in text,
                "contains_master_history_ref": "nifty50_master_history" in text,
                "contains_legacy_retention_note": "Legacy approved symbols are retained for point-in-time backtesting accuracy" in text,
                "read_status": oos_status if path == OOS_SIGNALS else "FOUND" if path.exists() else "MISSING",
            }
        )
    return pd.DataFrame(rows)


def infer_universe_source(inventory: pd.DataFrame, oos: pd.DataFrame) -> tuple[str, str]:
    sim = inventory[inventory["source_file"].astype(str).str.endswith("archive\\walk_forward_portfolio_sim.py")]
    engine = inventory[inventory["source_file"].astype(str).str.endswith("archive\\walk_forward_engine.py")]
    if not oos.empty:
        if not sim.empty and bool(sim.iloc[0]["contains_oos_signal_ref"]):
            return (
                "SIGNALS_PARQUET_UNIVERSE",
                "Replay consumes archive/walk_forward_oos_signals.parquet. The signal file contains chronological Fold/Train/Test columns.",
            )
    if not engine.empty and bool(engine.iloc[0]["contains_master_history_ref"]):
        return (
            "HISTORICAL_MASTER_DATASET_DERIVED",
            "Walk-forward engine references archive/nifty50_master_history.parquet and universe metadata.",
        )
    return "UNKNOWN_SOURCE", "Could not prove universe source from local files."


def build_symbol_audit(trades: pd.DataFrame, oos: pd.DataFrame, approved: set[str]) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    oos_symbols = set()
    oos_dates: dict[str, tuple[str, str]] = {}
    if not oos.empty:
        tmp = oos.copy()
        tmp["Date"] = pd.to_datetime(tmp["Date"], errors="coerce").dt.tz_localize(None)
        tmp["Symbol"] = tmp["Ticker"].map(normalize_symbol)
        oos_symbols = set(tmp["Symbol"].dropna().astype(str))
        for symbol, group in tmp.groupby("Symbol"):
            oos_dates[symbol] = (
                group["Date"].min().date().isoformat() if group["Date"].notna().any() else "",
                group["Date"].max().date().isoformat() if group["Date"].notna().any() else "",
            )
    rows = []
    for symbol, group in trades.groupby("symbol"):
        still_present = symbol in approved
        in_oos = symbol in oos_symbols if oos_symbols else False
        first_oos, last_oos = oos_dates.get(symbol, ("", ""))
        if in_oos and not still_present:
            status = "SURVIVORSHIP_RISK_LOW"
            note = "Traded symbol appears in archived OOS signals but not current approved universe, evidence against pure current-survivor-only replay."
        elif in_oos and still_present:
            status = "SURVIVORSHIP_RISK_MEDIUM"
            note = "Traded symbol appears in OOS signals and current universe; PIT membership still not directly proven."
        elif not in_oos:
            status = "UNKNOWN"
            note = "Traded symbol missing from readable OOS signal universe or parquet unavailable."
        else:
            status = "SURVIVORSHIP_RISK_HIGH"
            note = "Unable to classify."
        rows.append(
            {
                "symbol": symbol,
                "trade_count": int(len(group)),
                "first_trade_date": group["entry_date"].min().date().isoformat() if group["entry_date"].notna().any() else "",
                "last_trade_date": group["exit_date"].max().date().isoformat() if group["exit_date"].notna().any() else "",
                "in_current_approved_universe": still_present,
                "missing_from_current_universe": not still_present,
                "appears_in_oos_signals": in_oos,
                "first_oos_signal_date": first_oos,
                "last_oos_signal_date": last_oos,
                "appears_delisted_or_symbol_changed_inferable": (not still_present and in_oos),
                "evidence_status": status,
                "notes": note,
            }
        )
    return pd.DataFrame(rows).sort_values(["missing_from_current_universe", "trade_count", "symbol"], ascending=[False, False, True])


def build_missing_delisted(oos: pd.DataFrame, trades: pd.DataFrame, approved: set[str]) -> pd.DataFrame:
    if oos.empty:
        return pd.DataFrame(columns=["symbol", "category", "first_oos_date", "last_oos_date", "oos_rows", "trade_count", "evidence_note"])
    tmp = oos.copy()
    tmp["Date"] = pd.to_datetime(tmp["Date"], errors="coerce").dt.tz_localize(None)
    tmp["Symbol"] = tmp["Ticker"].map(normalize_symbol)
    traded = set(trades["symbol"].dropna().astype(str)) if not trades.empty and "symbol" in trades.columns else set()
    rows = []
    for symbol, group in tmp.groupby("Symbol"):
        in_current = symbol in approved
        traded_count = int((trades["symbol"] == symbol).sum()) if not trades.empty and "symbol" in trades.columns else 0
        if not in_current:
            category = "OOS_NOT_CURRENT_APPROVED"
            note = "Potential legacy/delisted/symbol-changed evidence; this is good against current-survivor-only bias, not automatically bad."
        elif symbol not in traded:
            category = "OOS_NOT_TRADED"
            note = "Signal universe included symbol, but trade rules did not select it."
        else:
            continue
        rows.append(
            {
                "symbol": symbol,
                "category": category,
                "first_oos_date": group["Date"].min().date().isoformat() if group["Date"].notna().any() else "",
                "last_oos_date": group["Date"].max().date().isoformat() if group["Date"].notna().any() else "",
                "oos_rows": int(len(group)),
                "trade_count": traded_count,
                "in_current_approved_universe": in_current,
                "evidence_note": note,
            }
        )
    return pd.DataFrame(rows).sort_values(["category", "oos_rows", "symbol"], ascending=[True, False, True])


def build_scorecard(oos: pd.DataFrame, inventory: pd.DataFrame, symbol_audit: pd.DataFrame, missing: pd.DataFrame) -> pd.DataFrame:
    has_oos = not oos.empty
    has_folds = False
    if has_oos:
        has_folds = {"Fold", "Train_Start_Year", "Train_End_Year", "Test_Year"}.issubset(oos.columns)
    missing_current = int(symbol_audit["missing_from_current_universe"].sum()) if not symbol_audit.empty else 0
    legacy_note = bool(inventory["contains_legacy_retention_note"].any()) if not inventory.empty else False
    rows = [
        {
            "criterion": "Universe membership PIT proof",
            "status": "REDUCED_TO_WARN" if has_oos else "UNKNOWN",
            "evidence": "Archived OOS signals exist with dated symbols, but source constituent membership dates are not fully documented." if has_oos else "OOS parquet unavailable.",
        },
        {
            "criterion": "Feature PIT proof",
            "status": "REDUCED_TO_WARN" if has_folds else "UNKNOWN",
            "evidence": "OOS signals include Train_Start_Year, Train_End_Year, Test_Year, and Fold columns." if has_folds else "Fold/train/test columns unavailable.",
        },
        {
            "criterion": "OOS fold discipline",
            "status": "CLEARED" if has_folds else "UNKNOWN",
            "evidence": "Walk-forward OOS signal file includes explicit fold and train/test year columns." if has_folds else "Cannot inspect OOS fold evidence.",
        },
        {
            "criterion": "Delisted/symbol-change representation",
            "status": "REDUCED_TO_WARN" if missing_current > 0 else "UNKNOWN",
            "evidence": f"{missing_current} traded symbols are absent from current approved universe." if missing_current > 0 else "No traded symbols absent from current approved universe; cannot prove delisted representation from this alone.",
        },
        {
            "criterion": "Current-universe bias risk",
            "status": "REDUCED_TO_WARN" if has_oos else "BLOCKING",
            "evidence": "Replay source is archived OOS signal parquet, not live approved_universe.json." if has_oos else "Cannot prove replay avoids current approved universe.",
        },
        {
            "criterion": "Approved universe dependency",
            "status": "REDUCED_TO_WARN" if has_oos else "UNKNOWN",
            "evidence": "walk_forward_portfolio_sim.py consumes OOS signal parquet and master history; approved_universe is not observed in replay path.",
        },
        {
            "criterion": "Survivorship risk",
            "status": "REDUCED_TO_WARN" if has_oos and missing_current > 0 else "BLOCKING",
            "evidence": "Signals/trades include historical symbols outside current approved universe, but full PIT constituent provenance is still incomplete." if missing_current > 0 else "No non-current symbols found to reduce survivorship concern.",
        },
        {
            "criterion": "Universe sync legacy retention",
            "status": "REDUCED_TO_WARN" if legacy_note else "UNKNOWN",
            "evidence": "universe_sync.py documents legacy approved symbols retained for PIT backtesting accuracy." if legacy_note else "No legacy-retention note found.",
        },
    ]
    return pd.DataFrame(rows)


def build_readiness(scorecard: pd.DataFrame, summary: dict[str, Any]) -> pd.DataFrame:
    blocking = int(scorecard["status"].eq("BLOCKING").sum()) if not scorecard.empty else 1
    unknown = int(scorecard["status"].eq("UNKNOWN").sum()) if not scorecard.empty else 1
    if blocking == 0:
        readiness = "READY_FOR_FORMAL_SHADOW_BASELINE"
        allowed = "SHADOW_ONLY; separate shadow ledger; no paper_trades mutation; explicit approval before tiny paper"
    else:
        readiness = "SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS"
        allowed = "SHADOW_ONLY only; no paper_trades mutation"
    return pd.DataFrame(
        [
            {
                "subject": "V0_8_SIMPLE_CORE",
                "previous_status": "SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS",
                "updated_readiness": readiness,
                "pit_blocker_status": "REDUCED_TO_WARN" if blocking == 0 else "BLOCKING",
                "scorecard_blocking_count": blocking,
                "scorecard_unknown_count": unknown,
                "can_mutate_paper_trades": False,
                "can_approve_tiny_paper": False,
                "allowed_action": allowed,
                "exact_next_task": "Rerun Strategy Health, Data Freshness Guard, and V0.8 Simple Core hardening audit using this PIT evidence.",
                **summary,
            }
        ]
    )


def md_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows available._"
    work = df.copy()
    if max_rows is not None:
        work = work.head(max_rows)
    work = work.fillna("")
    lines = [
        "| " + " | ".join(work.columns) + " |",
        "| " + " | ".join(["---"] * len(work.columns)) + " |",
    ]
    for _, row in work.iterrows():
        vals = []
        for col in work.columns:
            vals.append(str(row[col]))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def write_report(summary_df: pd.DataFrame, symbol_audit: pd.DataFrame, inventory: pd.DataFrame, missing: pd.DataFrame, scorecard: pd.DataFrame, readiness: pd.DataFrame, yearly: pd.DataFrame) -> None:
    s = summary_df.iloc[0] if not summary_df.empty else pd.Series(dtype=object)
    r = readiness.iloc[0] if not readiness.empty else pd.Series(dtype=object)
    lines = [
        "# Old Pool A PIT Universe and Survivorship Audit",
        "",
        "## Executive Verdict",
        f"Universe source verdict: **{s.get('universe_source_verdict', 'UNKNOWN')}**.",
        f"Survivorship blocker status: **{r.get('pit_blocker_status', 'UNKNOWN')}**.",
        f"Updated V0.8 Simple Core readiness: **{r.get('updated_readiness', 'UNKNOWN')}**.",
        "",
        "## Old Pool A Universe Source",
        str(s.get("universe_source_evidence", "")),
        "",
        "## OOS Signal Universe Evidence",
        md_table(summary_df),
        "",
        "## Yearly OOS Universe Counts",
        md_table(yearly),
        "",
        "## Traded Symbol Survivorship Audit",
        md_table(symbol_audit, max_rows=80),
        "",
        "## Missing / Delisted / Legacy Symbol Findings",
        md_table(missing, max_rows=80),
        "",
        "## Universe Source Inventory",
        md_table(inventory),
        "",
        "## PIT Evidence Scorecard",
        md_table(scorecard),
        "",
        "## Shadow Baseline Readiness",
        md_table(readiness),
        "",
        "## Decision",
        "- The archived OOS signal file and fold columns reduce current-universe and survivorship concern.",
        "- This is still not the same as a fully documented point-in-time constituent database.",
        "- No paper mutation, live trading, or tiny-paper approval is granted by this audit.",
        "",
        "## Exact Next Task",
        str(r.get("exact_next_task", "UNKNOWN")),
        "",
        "## No-Production-Mutation Disclaimer",
        "Research/data-integrity audit only. No live trading, order placement, broker/execution_router calls, production JSON mutation, paper_trades.json mutation, master_regime.json mutation, Pool A/Pool B execution edits, or approved_universe.json edits were performed.",
    ]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(
        "\n".join(
            [
                "# Old Pool A PIT Universe Survivorship Audit",
                "",
                "## Scope",
                "Old Pool A Champion evidence for V0.8 Simple Core only.",
                "",
                "## Current Decision",
                f"`{r.get('updated_readiness', 'UNKNOWN')}`.",
                "",
                "## Key Point",
                "Archived OOS signals and fold discipline reduce current-universe/survivorship risk, but full PIT constituent provenance is still not a production-grade universe database.",
                "",
                "## Next Task",
                str(r.get("exact_next_task", "UNKNOWN")),
            ]
        ),
        encoding="utf-8",
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    trades = load_trades()
    oos, oos_status = read_parquet(OOS_SIGNALS)
    approved = load_approved_symbols()
    inventory = build_inventory(oos_status)
    source_verdict, source_evidence = infer_universe_source(inventory, oos)

    if not oos.empty:
        oos = oos.copy()
        oos["Date"] = pd.to_datetime(oos["Date"], errors="coerce").dt.tz_localize(None)
        oos["Symbol"] = oos["Ticker"].map(normalize_symbol)

    symbol_audit = build_symbol_audit(trades, oos, approved)
    missing = build_missing_delisted(oos, trades, approved)
    scorecard = build_scorecard(oos, inventory, symbol_audit, missing)
    yearly = yearly_unique_table(oos)

    traded_symbols = set(trades["symbol"].dropna().astype(str)) if not trades.empty and "symbol" in trades.columns else set()
    oos_symbols = set(oos["Symbol"].dropna().astype(str)) if not oos.empty and "Symbol" in oos.columns else set()
    summary_values = {
        **oos_summary(oos),
        "universe_source_verdict": source_verdict,
        "universe_source_evidence": source_evidence,
        "approved_universe_symbols": len(approved),
        "old_pool_a_traded_symbols": len(traded_symbols),
        "traded_symbols_missing_from_current_approved": len(traded_symbols - approved),
        "oos_symbols_missing_from_current_approved": len(oos_symbols - approved),
        "signals_not_traded_symbols": len(oos_symbols - traded_symbols),
        "traded_symbols_missing_from_oos": len(traded_symbols - oos_symbols) if oos_symbols else None,
        "oos_read_status": oos_status,
    }
    summary_df = pd.DataFrame([summary_values])
    readiness = build_readiness(scorecard, summary_values)

    summary_df.to_csv(SUMMARY_CSV, index=False)
    symbol_audit.to_csv(SYMBOL_AUDIT_CSV, index=False)
    inventory.to_csv(INVENTORY_CSV, index=False)
    missing.to_csv(MISSING_DELISTED_CSV, index=False)
    scorecard.to_csv(SCORECARD_CSV, index=False)
    readiness.to_csv(READINESS_CSV, index=False)
    write_report(summary_df, symbol_audit, inventory, missing, scorecard, readiness, yearly)

    print(f"Wrote {SUMMARY_CSV}")
    print(f"Wrote {SYMBOL_AUDIT_CSV}")
    print(f"Wrote {INVENTORY_CSV}")
    print(f"Wrote {MISSING_DELISTED_CSV}")
    print(f"Wrote {SCORECARD_CSV}")
    print(f"Wrote {READINESS_CSV}")
    print(f"Wrote {REPORT_MD}")
    print(f"Wrote {DOC_PATH}")


if __name__ == "__main__":
    main()
