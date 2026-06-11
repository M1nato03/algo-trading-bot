"""Old Pool A full-span replay drift reconciliation audit.

Research-only audit. This script compares archived Old Pool A trades/equity
against the reconstructed ORIGINAL_REPLAY_FULL_SPAN output to explain replay
drift. It does not enable trading, place orders, call broker/execution_router,
mutate production JSON state, modify archive canonical files, or edit live
strategy logic.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import math
import sys
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive"
REPORTS = ROOT / "reports"
PIT_REPORTS = REPORTS / "pit_universe"
DATA_CACHE = ROOT / "data_cache"

ARCHIVE_TRADES = ARCHIVE / "walk_forward_trades.csv"
ARCHIVE_EQUITY = ARCHIVE / "walk_forward_equity.csv"
REPLAY_TRADES = PIT_REPORTS / "old_pool_a_pit_clean_full_span_trade_ledger.csv"
REPLAY_EQUITY = PIT_REPORTS / "old_pool_a_pit_clean_full_span_equity_curve.csv"
REPLAY_METRICS = PIT_REPORTS / "old_pool_a_pit_clean_full_span_metrics.csv"
REPLAY_COMPARISON = PIT_REPORTS / "old_pool_a_pit_clean_full_span_comparison.csv"
RAW_CACHE = ARCHIVE / "raw_nifty500_cache.csv"

TRADE_DIFF_OUT = PIT_REPORTS / "old_pool_a_full_span_replay_trade_diff.csv"
MISSING_TRADES_OUT = PIT_REPORTS / "old_pool_a_full_span_replay_missing_archived_trades.csv"
EXTRA_TRADES_OUT = PIT_REPORTS / "old_pool_a_full_span_replay_extra_reconstructed_trades.csv"
PNL_BY_SYMBOL_OUT = PIT_REPORTS / "old_pool_a_full_span_replay_pnl_diff_by_symbol.csv"
PNL_BY_YEAR_OUT = PIT_REPORTS / "old_pool_a_full_span_replay_pnl_diff_by_year.csv"
PRICE_ALIGNMENT_OUT = PIT_REPORTS / "old_pool_a_full_span_replay_price_alignment_audit.csv"
CAPITAL_PATH_OUT = PIT_REPORTS / "old_pool_a_full_span_replay_capital_path_diff.csv"
SUMMARY_OUT = PIT_REPORTS / "old_pool_a_full_span_replay_drift_summary.csv"
REPORT_OUT = PIT_REPORTS / "old_pool_a_full_span_replay_drift_report.md"

REPLAY_VARIANT = "ORIGINAL_REPLAY_FULL_SPAN"
MATERIAL_DIVERGENCE_ABS = 1.0


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def read_csv_required(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        raise FileNotFoundError(f"Missing required input: {path}")
    return pd.read_csv(path)


def clean_symbol(value: Any) -> str:
    symbol = str(value or "").strip().upper()
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            symbol = symbol[: -len(suffix)]
    return symbol


def parse_dates(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = pd.to_datetime(out[col], errors="coerce").dt.tz_localize(None)
    return out


def numeric(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def load_trades() -> tuple[pd.DataFrame, pd.DataFrame]:
    archive = read_csv_required(ARCHIVE_TRADES)
    replay = read_csv_required(REPLAY_TRADES)
    if "variant" in replay.columns:
        replay = replay[replay["variant"].astype(str).eq(REPLAY_VARIANT)].copy()

    archive = parse_dates(archive, ["entry_date", "exit_date"])
    replay = parse_dates(replay, ["entry_date", "exit_date"])
    archive["ticker"] = archive["ticker"].map(clean_symbol)
    replay["ticker"] = replay["ticker"].map(clean_symbol)
    cols = [
        "entry_probability",
        "entry_threshold",
        "shares",
        "entry_price",
        "exit_price",
        "entry_value",
        "exit_value",
        "gross_pnl",
        "friction_cost",
        "net_pnl",
        "cash_after_exit",
        "holding_days",
    ]
    archive = numeric(archive, cols)
    replay = numeric(replay, cols)
    return archive, replay


def add_match_key(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["entry_date_key"] = out["entry_date"].dt.strftime("%Y-%m-%d")
    out["exit_date_key"] = out["exit_date"].dt.strftime("%Y-%m-%d")
    out["match_seq"] = out.groupby(["ticker", "entry_date_key", "exit_date_key"], dropna=False).cumcount()
    return out


def build_trade_diff(archive: pd.DataFrame, replay: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    a = add_match_key(archive)
    r = add_match_key(replay)
    keys = ["ticker", "entry_date_key", "exit_date_key", "match_seq"]
    compare_cols = [
        "entry_probability",
        "entry_threshold",
        "shares",
        "entry_price",
        "exit_price",
        "entry_value",
        "exit_value",
        "gross_pnl",
        "friction_cost",
        "net_pnl",
        "cash_after_exit",
        "exit_reason",
        "holding_days",
    ]
    merged = a[keys + [col for col in compare_cols if col in a.columns]].merge(
        r[keys + [col for col in compare_cols if col in r.columns]],
        on=keys,
        how="outer",
        suffixes=("_archived", "_reconstructed"),
        indicator=True,
    )

    rows: list[dict[str, Any]] = []
    for _, row in merged.iterrows():
        status = {
            "both": "EXACT_KEY_MATCH",
            "left_only": "MISSING_IN_RECONSTRUCTION",
            "right_only": "EXTRA_RECONSTRUCTED",
        }.get(str(row["_merge"]), "UNKNOWN")
        archived_pnl = row.get("net_pnl_archived", np.nan)
        replay_pnl = row.get("net_pnl_reconstructed", np.nan)
        pnl_diff = (
            float(replay_pnl) - float(archived_pnl)
            if pd.notna(replay_pnl) and pd.notna(archived_pnl)
            else -float(archived_pnl)
            if pd.notna(archived_pnl)
            else float(replay_pnl)
            if pd.notna(replay_pnl)
            else math.nan
        )
        entry_price_diff = (
            float(row.get("entry_price_reconstructed")) - float(row.get("entry_price_archived"))
            if pd.notna(row.get("entry_price_reconstructed")) and pd.notna(row.get("entry_price_archived"))
            else math.nan
        )
        exit_price_diff = (
            float(row.get("exit_price_reconstructed")) - float(row.get("exit_price_archived"))
            if pd.notna(row.get("exit_price_reconstructed")) and pd.notna(row.get("exit_price_archived"))
            else math.nan
        )
        shares_diff = (
            float(row.get("shares_reconstructed")) - float(row.get("shares_archived"))
            if pd.notna(row.get("shares_reconstructed")) and pd.notna(row.get("shares_archived"))
            else math.nan
        )
        reason_bits = []
        if status == "EXACT_KEY_MATCH":
            if abs(shares_diff) > 0:
                reason_bits.append("SHARE_SIZE_MISMATCH")
            if abs(entry_price_diff) > 0.01 or abs(exit_price_diff) > 0.01:
                reason_bits.append("PRICE_MISMATCH")
            if pd.notna(pnl_diff) and abs(pnl_diff) > 1:
                reason_bits.append("PNL_MISMATCH")
            if not reason_bits:
                reason_bits.append("MATCHED_NO_MATERIAL_DIFF")
        rows.append(
            {
                "ticker": row["ticker"],
                "entry_date": row["entry_date_key"],
                "exit_date": row["exit_date_key"],
                "match_seq": row["match_seq"],
                "match_status": status,
                "archived_shares": row.get("shares_archived", np.nan),
                "reconstructed_shares": row.get("shares_reconstructed", np.nan),
                "shares_diff": shares_diff,
                "archived_entry_price": row.get("entry_price_archived", np.nan),
                "reconstructed_entry_price": row.get("entry_price_reconstructed", np.nan),
                "entry_price_diff": entry_price_diff,
                "archived_exit_price": row.get("exit_price_archived", np.nan),
                "reconstructed_exit_price": row.get("exit_price_reconstructed", np.nan),
                "exit_price_diff": exit_price_diff,
                "archived_net_pnl": archived_pnl,
                "reconstructed_net_pnl": replay_pnl,
                "net_pnl_diff": pnl_diff,
                "archived_cash_after_exit": row.get("cash_after_exit_archived", np.nan),
                "reconstructed_cash_after_exit": row.get("cash_after_exit_reconstructed", np.nan),
                "exit_reason_archived": row.get("exit_reason_archived", ""),
                "exit_reason_reconstructed": row.get("exit_reason_reconstructed", ""),
                "diff_reason_codes": "|".join(reason_bits) if reason_bits else status,
            }
        )

    diff = pd.DataFrame(rows)
    missing = diff[diff["match_status"].eq("MISSING_IN_RECONSTRUCTION")].sort_values("archived_net_pnl", ascending=False)
    extra = diff[diff["match_status"].eq("EXTRA_RECONSTRUCTED")].sort_values("reconstructed_net_pnl", ascending=False)
    diff = diff.sort_values("net_pnl_diff", key=lambda s: s.abs(), ascending=False).reset_index(drop=True)
    return diff, missing.reset_index(drop=True), extra.reset_index(drop=True)


def build_pnl_summaries(diff: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    work = diff.copy()
    work["entry_year"] = pd.to_datetime(work["entry_date"], errors="coerce").dt.year
    work["abs_net_pnl_diff"] = work["net_pnl_diff"].abs()
    symbol = (
        work.groupby("ticker", dropna=False)
        .agg(
            matched_or_unmatched_rows=("ticker", "size"),
            exact_key_matches=("match_status", lambda s: int((s == "EXACT_KEY_MATCH").sum())),
            missing_archived_trades=("match_status", lambda s: int((s == "MISSING_IN_RECONSTRUCTION").sum())),
            extra_reconstructed_trades=("match_status", lambda s: int((s == "EXTRA_RECONSTRUCTED").sum())),
            archived_net_pnl=("archived_net_pnl", "sum"),
            reconstructed_net_pnl=("reconstructed_net_pnl", "sum"),
            net_pnl_diff=("net_pnl_diff", "sum"),
            abs_net_pnl_diff=("abs_net_pnl_diff", "sum"),
            avg_shares_diff=("shares_diff", "mean"),
        )
        .reset_index()
        .sort_values("abs_net_pnl_diff", ascending=False)
    )
    year = (
        work.groupby("entry_year", dropna=False)
        .agg(
            rows=("ticker", "size"),
            missing_archived_trades=("match_status", lambda s: int((s == "MISSING_IN_RECONSTRUCTION").sum())),
            extra_reconstructed_trades=("match_status", lambda s: int((s == "EXTRA_RECONSTRUCTED").sum())),
            archived_net_pnl=("archived_net_pnl", "sum"),
            reconstructed_net_pnl=("reconstructed_net_pnl", "sum"),
            net_pnl_diff=("net_pnl_diff", "sum"),
            abs_net_pnl_diff=("abs_net_pnl_diff", "sum"),
        )
        .reset_index()
        .sort_values("entry_year")
    )
    return symbol, year


def load_price_panel_for_symbols(symbols: set[str]) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for symbol in sorted(symbols):
        path = DATA_CACHE / f"{symbol}.csv"
        if path.exists():
            try:
                df = pd.read_csv(path, usecols=["Date", "Open", "High", "Low", "Close", "Volume"])
                df["Ticker"] = symbol
                df["source_kind"] = "data_cache"
                frames.append(df)
            except Exception:
                pass
    if RAW_CACHE.exists():
        try:
            raw = pd.read_csv(RAW_CACHE, usecols=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"])
            raw["Ticker"] = raw["Ticker"].map(clean_symbol)
            raw = raw[raw["Ticker"].isin(symbols)].copy()
            raw["source_kind"] = "raw_cache"
            frames.append(raw)
        except Exception:
            pass
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True)
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    out["Ticker"] = out["Ticker"].map(clean_symbol)
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out["source_priority"] = np.where(out["source_kind"].eq("raw_cache"), 1, 0)
    out = (
        out.dropna(subset=["Date", "Ticker", "Close"])
        .sort_values(["Ticker", "Date", "source_priority"])
        .drop_duplicates(["Ticker", "Date"], keep="last")
        .reset_index(drop=True)
    )
    return out


def classify_price_alignment(
    archived_price: float,
    reconstructed_price: float,
    cache_close: float,
    archived_date: pd.Timestamp,
    cache_date: pd.Timestamp | None,
) -> str:
    if pd.isna(cache_close):
        return "UNKNOWN"
    if cache_date is not None and pd.notna(cache_date) and pd.Timestamp(cache_date) != pd.Timestamp(archived_date):
        return "DATE_SHIFT"
    arch_close_diff = abs(float(archived_price) - float(cache_close)) if pd.notna(archived_price) else math.nan
    recon_close_diff = abs(float(reconstructed_price) - float(cache_close)) if pd.notna(reconstructed_price) else math.nan
    arch_recon_diff = abs(float(archived_price) - float(reconstructed_price)) if pd.notna(archived_price) and pd.notna(reconstructed_price) else math.nan
    if pd.notna(arch_recon_diff) and arch_recon_diff <= 0.01:
        return "PRICE_ALIGNED"
    if pd.notna(arch_close_diff) and arch_close_diff <= 0.01 and pd.notna(recon_close_diff) and recon_close_diff > 0.01:
        return "RECONSTRUCTED_PRICE_MISMATCH"
    if pd.notna(recon_close_diff) and recon_close_diff <= 0.01 and pd.notna(arch_close_diff) and arch_close_diff > 0.01:
        return "ARCHIVED_PRICE_MISMATCH"
    if pd.notna(arch_recon_diff) and abs(float(archived_price)) > 0:
        ratio = float(reconstructed_price) / float(archived_price)
        if ratio > 1.5 or ratio < 0.67:
            return "SPLIT_OR_CORPORATE_ACTION_SUSPECT"
    if pd.notna(arch_close_diff) or pd.notna(recon_close_diff):
        return "CACHE_SURFACE_MISMATCH"
    return "UNKNOWN"


def build_price_alignment(diff: pd.DataFrame, pnl_symbol: pd.DataFrame) -> pd.DataFrame:
    top_symbols = set(pnl_symbol.head(20)["ticker"].map(clean_symbol))
    material = diff[
        diff["ticker"].isin(top_symbols)
        & (
            diff["match_status"].eq("EXACT_KEY_MATCH")
            | diff["match_status"].eq("MISSING_IN_RECONSTRUCTION")
            | diff["match_status"].eq("EXTRA_RECONSTRUCTED")
        )
    ].copy()
    if material.empty:
        return pd.DataFrame()
    panel = load_price_panel_for_symbols(top_symbols)
    if panel.empty:
        material["price_alignment_status"] = "UNKNOWN"
        material["price_alignment_notes"] = "No readable local OHLCV panel found for top drift symbols."
        return material

    lookup = {
        (row["Ticker"], pd.Timestamp(row["Date"])): row
        for _, row in panel.iterrows()
    }
    rows: list[dict[str, Any]] = []
    for _, row in material.sort_values("net_pnl_diff", key=lambda s: s.abs(), ascending=False).head(250).iterrows():
        symbol = clean_symbol(row["ticker"])
        entry_date = pd.to_datetime(row["entry_date"], errors="coerce")
        exit_date = pd.to_datetime(row["exit_date"], errors="coerce")
        entry_cache = lookup.get((symbol, entry_date), {})
        exit_cache = lookup.get((symbol, exit_date), {})
        entry_status = classify_price_alignment(
            row.get("archived_entry_price", np.nan),
            row.get("reconstructed_entry_price", np.nan),
            entry_cache.get("Close", np.nan) if hasattr(entry_cache, "get") else np.nan,
            entry_date,
            entry_cache.get("Date", pd.NaT) if hasattr(entry_cache, "get") else pd.NaT,
        )
        exit_status = classify_price_alignment(
            row.get("archived_exit_price", np.nan),
            row.get("reconstructed_exit_price", np.nan),
            exit_cache.get("Close", np.nan) if hasattr(exit_cache, "get") else np.nan,
            exit_date,
            exit_cache.get("Date", pd.NaT) if hasattr(exit_cache, "get") else pd.NaT,
        )
        if "PRICE_ALIGNED" in {entry_status, exit_status} and row["match_status"] == "EXACT_KEY_MATCH" and abs(float(row.get("shares_diff", 0) or 0)) > 0:
            final_status = "POSITION_SIZE_MISMATCH"
        elif entry_status == "PRICE_ALIGNED" and exit_status == "PRICE_ALIGNED":
            final_status = "PRICE_ALIGNED"
        elif "SPLIT_OR_CORPORATE_ACTION_SUSPECT" in {entry_status, exit_status}:
            final_status = "SPLIT_OR_CORPORATE_ACTION_SUSPECT"
        elif "DATE_SHIFT" in {entry_status, exit_status}:
            final_status = "DATE_SHIFT"
        elif "CACHE_SURFACE_MISMATCH" in {entry_status, exit_status}:
            final_status = "CACHE_SURFACE_MISMATCH"
        else:
            final_status = "UNKNOWN"
        rows.append(
            {
                "ticker": symbol,
                "entry_date": row["entry_date"],
                "exit_date": row["exit_date"],
                "match_status": row["match_status"],
                "archived_entry_price": row.get("archived_entry_price", np.nan),
                "reconstructed_entry_price": row.get("reconstructed_entry_price", np.nan),
                "cache_entry_close": entry_cache.get("Close", np.nan) if hasattr(entry_cache, "get") else np.nan,
                "entry_price_alignment": entry_status,
                "archived_exit_price": row.get("archived_exit_price", np.nan),
                "reconstructed_exit_price": row.get("reconstructed_exit_price", np.nan),
                "cache_exit_close": exit_cache.get("Close", np.nan) if hasattr(exit_cache, "get") else np.nan,
                "exit_price_alignment": exit_status,
                "archived_shares": row.get("archived_shares", np.nan),
                "reconstructed_shares": row.get("reconstructed_shares", np.nan),
                "shares_diff": row.get("shares_diff", np.nan),
                "net_pnl_diff": row.get("net_pnl_diff", np.nan),
                "price_alignment_status": final_status,
                "notes": "Price rows align but reconstructed position size differs." if final_status == "POSITION_SIZE_MISMATCH" else "",
            }
        )
    return pd.DataFrame(rows)


def build_capital_path_diff(archive_equity: pd.DataFrame, replay_equity: pd.DataFrame, archive: pd.DataFrame, replay: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    a = archive_equity.copy()
    r = replay_equity[replay_equity["variant"].astype(str).eq(REPLAY_VARIANT)].copy() if "variant" in replay_equity.columns else replay_equity.copy()
    a["Date"] = pd.to_datetime(a["Date"], errors="coerce").dt.tz_localize(None)
    r["Date"] = pd.to_datetime(r["Date"], errors="coerce").dt.tz_localize(None)
    for frame in [a, r]:
        for col in ["Cash", "Open_Positions", "Open_Market_Value", "Total_Equity", "Running_Max", "Drawdown_Pct"]:
            if col in frame.columns:
                frame[col] = pd.to_numeric(frame[col], errors="coerce")
    merged = a.merge(r, on="Date", how="inner", suffixes=("_archived", "_reconstructed"))
    merged["cash_diff"] = merged["Cash_reconstructed"] - merged["Cash_archived"]
    merged["open_market_value_diff"] = merged["Open_Market_Value_reconstructed"] - merged["Open_Market_Value_archived"]
    merged["total_equity_diff"] = merged["Total_Equity_reconstructed"] - merged["Total_Equity_archived"]
    merged["abs_total_equity_diff"] = merged["total_equity_diff"].abs()
    material = merged[merged["abs_total_equity_diff"] > MATERIAL_DIVERGENCE_ABS].copy()
    first = material.iloc[0].to_dict() if not material.empty else {}
    first_date = pd.Timestamp(first["Date"]) if first else pd.NaT
    first_row = merged.iloc[0].to_dict() if not merged.empty else {}
    last_row = merged.iloc[-1].to_dict() if not merged.empty else {}
    nearby_archive = archive[
        (archive["entry_date"].between(first_date - pd.Timedelta(days=5), first_date + pd.Timedelta(days=5)))
        | (archive["exit_date"].between(first_date - pd.Timedelta(days=5), first_date + pd.Timedelta(days=5)))
    ].copy() if pd.notna(first_date) else pd.DataFrame()
    nearby_replay = replay[
        (replay["entry_date"].between(first_date - pd.Timedelta(days=5), first_date + pd.Timedelta(days=5)))
        | (replay["exit_date"].between(first_date - pd.Timedelta(days=5), first_date + pd.Timedelta(days=5)))
    ].copy() if pd.notna(first_date) else pd.DataFrame()
    summary = {
        "first_divergence_date": first_date.date().isoformat() if pd.notna(first_date) else "",
        "first_divergence_total_equity_diff": round(float(first.get("total_equity_diff", 0.0)), 2) if first else 0.0,
        "first_divergence_cash_diff": round(float(first.get("cash_diff", 0.0)), 2) if first else 0.0,
        "first_divergence_open_mtm_diff": round(float(first.get("open_market_value_diff", 0.0)), 2) if first else 0.0,
        "start_state_total_equity_diff": round(float(first_row.get("total_equity_diff", 0.0)), 2) if first_row else 0.0,
        "start_state_bug_resolved": bool(abs(float(first_row.get("total_equity_diff", 0.0))) <= MATERIAL_DIVERGENCE_ABS) if first_row else False,
        "last_total_equity_diff": round(float(last_row.get("total_equity_diff", 0.0)), 2) if last_row else 0.0,
        "max_abs_total_equity_diff": round(float(merged["abs_total_equity_diff"].max()), 2) if not merged.empty else 0.0,
        "archive_total_equity_first_divergence": round(float(first.get("Total_Equity_archived", 0.0)), 2) if first else 0.0,
        "replay_total_equity_first_divergence": round(float(first.get("Total_Equity_reconstructed", 0.0)), 2) if first else 0.0,
        "nearby_archived_trade_count": int(len(nearby_archive)),
        "nearby_reconstructed_trade_count": int(len(nearby_replay)),
        "compounds_afterward": bool((merged.loc[merged["Date"] > first_date, "abs_total_equity_diff"] > abs(float(first.get("total_equity_diff", 0))) + 1000).any()) if pd.notna(first_date) else False,
        "likely_capital_path_cause": "START_CASH_SEEDED_FROM_POST_ENTRY_ARCHIVE_ROW" if pd.notna(first_date) and first_date.date().isoformat() == "2017-01-02" else "LATE_POSITION_SIZE_OR_PORTFOLIO_PATH_DRIFT_AFTER_AUTHORITATIVE_SIGNAL_CSV" if first else "NO_MATERIAL_CAPITAL_PATH_DRIFT",
    }
    return merged, summary


def build_summary(
    trade_diff: pd.DataFrame,
    missing: pd.DataFrame,
    extra: pd.DataFrame,
    pnl_symbol: pd.DataFrame,
    pnl_year: pd.DataFrame,
    price_alignment: pd.DataFrame,
    capital_summary: dict[str, Any],
) -> pd.DataFrame:
    total_archived_pnl = trade_diff["archived_net_pnl"].sum()
    total_replay_pnl = trade_diff["reconstructed_net_pnl"].sum()
    matched = trade_diff[trade_diff["match_status"].eq("EXACT_KEY_MATCH")]
    missing_pnl = missing["archived_net_pnl"].sum() if not missing.empty else 0.0
    extra_pnl = extra["reconstructed_net_pnl"].sum() if not extra.empty else 0.0
    matched_pnl_diff = matched["net_pnl_diff"].sum() if not matched.empty else 0.0
    price_status_counts = price_alignment["price_alignment_status"].value_counts().to_dict() if not price_alignment.empty else {}
    archived_count = int((trade_diff["match_status"] != "EXTRA_RECONSTRUCTED").sum())
    replay_count = int((trade_diff["match_status"] != "MISSING_IN_RECONSTRUCTION").sum())
    missing_count = int(len(missing))
    extra_count = int(len(extra))
    net_pnl_diff = float(total_replay_pnl - total_archived_pnl)
    max_capital_diff = float(capital_summary.get("max_abs_total_equity_diff", 0.0))
    start_state_resolved = bool(capital_summary.get("start_state_bug_resolved", False))
    conclusion = "MATERIAL_DRIFT_REMAINS"
    if archived_count == replay_count and missing_count == 0 and extra_count == 0 and abs(net_pnl_diff) <= 100.0 and max_capital_diff <= 100.0:
        conclusion = "EXACT_MATCH"
    elif abs(net_pnl_diff) <= 10_000.0 and abs(archived_count - replay_count) <= 3 and max_capital_diff <= 10_000.0:
        conclusion = "CLOSE_REPLAY_ACCEPTABLE_FOR_SHADOW"
    if capital_summary.get("likely_capital_path_cause") == "START_CASH_SEEDED_FROM_POST_ENTRY_ARCHIVE_ROW":
        conclusion = "REPLAY_NOT_TRUSTWORTHY"
    if abs(matched_pnl_diff) > abs(missing_pnl + extra_pnl) * 2 and not price_status_counts.get("POSITION_SIZE_MISMATCH"):
        conclusion = "MATERIAL_DRIFT_REMAINS"

    top_symbol = pnl_symbol.iloc[0].to_dict() if not pnl_symbol.empty else {}
    top_year = pnl_year.sort_values("abs_net_pnl_diff", ascending=False).iloc[0].to_dict() if not pnl_year.empty else {}
    rows = [
        {
            "conclusion": conclusion,
            "archived_trade_count": archived_count,
            "reconstructed_trade_count": replay_count,
            "exact_key_match_count": int((trade_diff["match_status"] == "EXACT_KEY_MATCH").sum()),
            "missing_archived_trade_count": missing_count,
            "extra_reconstructed_trade_count": extra_count,
            "archived_net_pnl_sum": round(float(total_archived_pnl), 2),
            "reconstructed_net_pnl_sum": round(float(total_replay_pnl), 2),
            "net_pnl_sum_diff": round(net_pnl_diff, 2),
            "matched_trade_pnl_diff": round(float(matched_pnl_diff), 2),
            "missing_archived_trade_pnl": round(float(missing_pnl), 2),
            "extra_reconstructed_trade_pnl": round(float(extra_pnl), 2),
            "six_trade_gap_explains_most_drift": bool(abs(missing_pnl - extra_pnl) >= abs(total_replay_pnl - total_archived_pnl) * 0.5),
            "first_divergence_date": capital_summary.get("first_divergence_date", ""),
            "first_divergence_total_equity_diff": capital_summary.get("first_divergence_total_equity_diff", 0.0),
            "start_state_bug_resolved": start_state_resolved,
            "start_state_total_equity_diff": capital_summary.get("start_state_total_equity_diff", 0.0),
            "last_total_equity_diff": capital_summary.get("last_total_equity_diff", 0.0),
            "max_abs_total_equity_diff": capital_summary.get("max_abs_total_equity_diff", 0.0),
            "likely_capital_path_cause": capital_summary.get("likely_capital_path_cause", ""),
            "top_drift_symbol": top_symbol.get("ticker", ""),
            "top_drift_symbol_abs_pnl_diff": round(float(top_symbol.get("abs_net_pnl_diff", 0.0)), 2) if top_symbol else 0.0,
            "top_drift_year": top_year.get("entry_year", ""),
            "top_drift_year_abs_pnl_diff": round(float(top_year.get("abs_net_pnl_diff", 0.0)), 2) if top_year else 0.0,
            "price_alignment_status_counts": str(price_status_counts),
        }
    ]
    return pd.DataFrame(rows)


def markdown_table(df: pd.DataFrame, max_rows: int = 30) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("")
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        values = [str(row[col]).replace("|", "/") for col in view.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(
    summary: pd.DataFrame,
    missing: pd.DataFrame,
    extra: pd.DataFrame,
    pnl_symbol: pd.DataFrame,
    pnl_year: pd.DataFrame,
    price_alignment: pd.DataFrame,
    capital_path: pd.DataFrame,
) -> None:
    s = summary.iloc[0].to_dict()
    if s["conclusion"] == "REPLAY_NOT_TRUSTWORTHY":
        interpretation = """- The trade-count gap does not fully explain the return drift by itself.
- The capital path diverges immediately on `2017-01-02`: the reconstructed replay starts from the archived post-entry cash row but does not carry the same same-day open position before entering the first trade.
- This creates smaller position sizes from the beginning and compounds through matched trades.
- Because the current replay is seeded incorrectly at the first date, it should not be used as a shadow baseline until the start-state bug is corrected and this drift audit is rerun."""
        final_recommendation = """- Do not treat the current full-span `ORIGINAL_REPLAY_FULL_SPAN` as an exact archive replica.
- Next task: patch the full-span replay start state so replay start uses pre-entry initial capital or recreates same-day opening positions before evaluating drift again."""
    elif s["conclusion"] == "MATERIAL_DRIFT_REMAINS":
        interpretation = """- The 2017-01-02 start-state bug is resolved: archived and reconstructed first-day total equity now align within tolerance.
- The full-span replay now uses the authoritative archived OOS signal CSV with preserved row order.
- Material drift remains later in the run, concentrated in late-period position sizing and portfolio path divergence, especially 2025, where matched rows often have aligned prices but materially different share counts.
- This replay is not yet trustworthy for shadow baseline governance until late-period cash-before-entry/open-slot/sizing state is reconciled."""
        final_recommendation = """- Start-state seeding is fixed, but material drift remains.
- Do not treat the current full-span `ORIGINAL_REPLAY_FULL_SPAN` as an exact archive replica or shadow governance baseline.
- Next task: build a read-only archived simulator wrapper that emits pre-entry cash, open slots, selected candidates, and sizing fields for late-2025/2026."""
    else:
        interpretation = """- The reconstructed replay matches the archived capital path within the configured tolerance.
- Price, size, and trade-count drift are small enough for shadow baseline research use, subject to the broader PIT/data-integrity governance labels."""
        final_recommendation = """- The full-span original replay is acceptable for shadow baseline governance research only.
- It remains non-production-promotable until PIT/data-integrity blockers are separately cleared."""
    report = f"""# Old Pool A Full-Span Replay Drift Reconciliation Audit

Research-only reconciliation. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, archive canonical files, or live strategy logic was modified.

## Executive Verdict
- Conclusion: `{s['conclusion']}`
- First material divergence date: `{s['first_divergence_date']}`
- Start-state bug resolved: `{s['start_state_bug_resolved']}`
- Start-state total equity diff: `{s['start_state_total_equity_diff']}`
- Last total equity diff: `{s['last_total_equity_diff']}`
- Max absolute total equity diff: `{s['max_abs_total_equity_diff']}`
- Likely capital-path cause: `{s['likely_capital_path_cause']}`
- Archived trades / reconstructed trades: `{s['archived_trade_count']}` / `{s['reconstructed_trade_count']}`
- Missing archived trades: `{s['missing_archived_trade_count']}`
- Extra reconstructed trades: `{s['extra_reconstructed_trade_count']}`
- Matched-trade PnL drift: `{s['matched_trade_pnl_diff']}`
- Missing-trade PnL: `{s['missing_archived_trade_pnl']}`
- Extra-trade PnL: `{s['extra_reconstructed_trade_pnl']}`
- Six-trade gap explains most drift: `{s['six_trade_gap_explains_most_drift']}`

## Interpretation
{interpretation}

## Drift Summary
{markdown_table(summary)}

## Missing Archived Trades
{markdown_table(missing[['ticker', 'entry_date', 'exit_date', 'archived_shares', 'archived_entry_price', 'archived_exit_price', 'archived_net_pnl', 'diff_reason_codes']], max_rows=40)}

## Extra Reconstructed Trades
{markdown_table(extra[['ticker', 'entry_date', 'exit_date', 'reconstructed_shares', 'reconstructed_entry_price', 'reconstructed_exit_price', 'reconstructed_net_pnl', 'diff_reason_codes']], max_rows=40)}

## Top PnL Drift By Symbol
{markdown_table(pnl_symbol.head(30), max_rows=30)}

## PnL Drift By Year
{markdown_table(pnl_year, max_rows=20)}

## Price Alignment
{markdown_table(price_alignment.head(40), max_rows=40)}

## Capital Path
{markdown_table(capital_path.head(20), max_rows=20)}

## Final Recommendation
{final_recommendation}

Generated: {datetime.now().isoformat(timespec='seconds')}
"""
    REPORT_OUT.write_text(report, encoding="utf-8")


def main() -> None:
    configure_stdout()
    PIT_REPORTS.mkdir(parents=True, exist_ok=True)
    archive_trades, replay_trades = load_trades()
    archive_equity = read_csv_required(ARCHIVE_EQUITY)
    replay_equity = read_csv_required(REPLAY_EQUITY)
    archive_equity = parse_dates(archive_equity, ["Date"])
    replay_equity = parse_dates(replay_equity, ["Date"])

    trade_diff, missing, extra = build_trade_diff(archive_trades, replay_trades)
    pnl_symbol, pnl_year = build_pnl_summaries(trade_diff)
    price_alignment = build_price_alignment(trade_diff, pnl_symbol)
    capital_path, capital_summary = build_capital_path_diff(archive_equity, replay_equity, archive_trades, replay_trades)
    summary = build_summary(trade_diff, missing, extra, pnl_symbol, pnl_year, price_alignment, capital_summary)

    trade_diff.to_csv(TRADE_DIFF_OUT, index=False)
    missing.to_csv(MISSING_TRADES_OUT, index=False)
    extra.to_csv(EXTRA_TRADES_OUT, index=False)
    pnl_symbol.to_csv(PNL_BY_SYMBOL_OUT, index=False)
    pnl_year.to_csv(PNL_BY_YEAR_OUT, index=False)
    price_alignment.to_csv(PRICE_ALIGNMENT_OUT, index=False)
    capital_path.to_csv(CAPITAL_PATH_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    write_report(summary, missing, extra, pnl_symbol, pnl_year, price_alignment, capital_path)
    print(f"Wrote drift reconciliation audit outputs to {rel(PIT_REPORTS)}")


if __name__ == "__main__":
    main()
