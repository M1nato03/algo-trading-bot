"""Old Pool A late signal and position-size drift reconciliation audit.

Research-only replay fidelity audit. This script does not enable trading,
place orders, call broker/execution_router, mutate production JSON state,
modify archive canonical files, or edit live strategy logic.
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
POOL_A_ADAPTER = REPORTS / "pool_a_champion_adapter"

ARCHIVE_TRADES = ARCHIVE / "walk_forward_trades.csv"
ARCHIVE_EQUITY = ARCHIVE / "walk_forward_equity.csv"
REPLAY_TRADES = PIT_REPORTS / "old_pool_a_pit_clean_full_span_trade_ledger.csv"
REPLAY_EQUITY = PIT_REPORTS / "old_pool_a_pit_clean_full_span_equity_curve.csv"
REPLAY_REJECTIONS = PIT_REPORTS / "old_pool_a_pit_clean_full_span_rejected_signals.csv"
TRADE_DIFF = PIT_REPORTS / "old_pool_a_full_span_replay_trade_diff.csv"
PRICE_ALIGNMENT = PIT_REPORTS / "old_pool_a_full_span_replay_price_alignment_audit.csv"
CAPITAL_PATH = PIT_REPORTS / "old_pool_a_full_span_replay_capital_path_diff.csv"
SIGNALS = PIT_REPORTS / "old_pool_a_archived_oos_signals_export.csv"

FIRST_WINDOW_OUT = PIT_REPORTS / "old_pool_a_late_drift_first_divergence_window.csv"
SIGNAL_RANK_OUT = PIT_REPORTS / "old_pool_a_late_drift_signal_rank_diff.csv"
POSITION_SIZE_OUT = PIT_REPORTS / "old_pool_a_late_drift_position_size_diff.csv"
PAIRING_DETAIL_OUT = PIT_REPORTS / "old_pool_a_late_drift_trade_pairing_detail.csv"
TOP_CONTRIBUTORS_OUT = PIT_REPORTS / "old_pool_a_late_drift_top_contributors.csv"
ROOT_CAUSE_OUT = PIT_REPORTS / "old_pool_a_late_drift_root_cause_summary.csv"
REPORT_OUT = PIT_REPORTS / "old_pool_a_late_drift_report.md"

REPLAY_VARIANT = "ORIGINAL_REPLAY_FULL_SPAN"
FIRST_DIVERGENCE_DATE = pd.Timestamp("2018-07-24")
SUBSTANTIVE_DIVERGENCE_ABS = 10_000.0
MATERIAL_SHARE_DIFF = 10
AUTHORITATIVE_SIGNAL_SOURCE = "reports/pit_universe/old_pool_a_archived_oos_signals_export.csv"


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def read_csv_required(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        raise FileNotFoundError(f"Missing required input: {rel(path)}")
    return pd.read_csv(path, **kwargs)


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


def load_authoritative_signal_context() -> pd.DataFrame:
    signals = read_csv_required(SIGNALS)
    required = ["archived_signal_row_id", "Date", "Ticker", "Probability"]
    missing = [col for col in required if col not in signals.columns]
    if missing:
        raise ValueError(f"Authoritative signal export missing columns: {missing}")
    out = signals[required].copy()
    out["date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    out["candidate_symbol"] = out["Ticker"].map(clean_symbol)
    out["probability_score"] = pd.to_numeric(out["Probability"], errors="coerce")
    out["archived_signal_row_id"] = pd.to_numeric(out["archived_signal_row_id"], errors="coerce")
    out["reason_codes"] = "AUTHORITATIVE_ARCHIVED_OOS_SIGNAL"
    out = out.dropna(subset=["date", "candidate_symbol", "probability_score", "archived_signal_row_id"])
    return out.sort_values(
        ["date", "probability_score", "archived_signal_row_id"],
        ascending=[True, False, True],
        kind="mergesort",
    ).reset_index(drop=True)


def symbols_join(values: pd.Series) -> str:
    cleaned = [clean_symbol(v) for v in values.dropna().tolist()]
    return ",".join(sorted(s for s in cleaned if s))


def load_inputs() -> dict[str, pd.DataFrame]:
    archive_trades = parse_dates(read_csv_required(ARCHIVE_TRADES), ["entry_date", "exit_date"])
    replay_trades = parse_dates(read_csv_required(REPLAY_TRADES), ["entry_date", "exit_date"])
    if "variant" in replay_trades.columns:
        replay_trades = replay_trades[replay_trades["variant"].astype(str).eq(REPLAY_VARIANT)].copy()

    for frame in (archive_trades, replay_trades):
        if "ticker" in frame.columns:
            frame["ticker"] = frame["ticker"].map(clean_symbol)

    numeric_cols = [
        "entry_probability",
        "entry_threshold",
        "risk_amount",
        "risk_per_share",
        "capital_cap",
        "shares",
        "entry_price",
        "exit_price",
        "entry_value",
        "exit_value",
        "gross_pnl",
        "friction_cost",
        "net_pnl",
        "cash_after_exit",
    ]
    archive_trades = numeric(archive_trades, numeric_cols)
    replay_trades = numeric(replay_trades, numeric_cols)

    archive_equity = parse_dates(read_csv_required(ARCHIVE_EQUITY), ["Date"])
    replay_equity = parse_dates(read_csv_required(REPLAY_EQUITY), ["Date"])
    if "variant" in replay_equity.columns:
        replay_equity = replay_equity[replay_equity["variant"].astype(str).eq(REPLAY_VARIANT)].copy()
    capital_path = parse_dates(read_csv_required(CAPITAL_PATH), ["Date"])
    trade_diff = parse_dates(read_csv_required(TRADE_DIFF), ["entry_date", "exit_date"])
    price_alignment = parse_dates(read_csv_required(PRICE_ALIGNMENT), ["entry_date", "exit_date"])
    rejections = parse_dates(read_csv_required(REPLAY_REJECTIONS), ["date"])
    if "variant" in rejections.columns:
        rejections = rejections[rejections["variant"].astype(str).eq(REPLAY_VARIANT)].copy()
    signals = load_authoritative_signal_context()

    return {
        "archive_trades": archive_trades,
        "replay_trades": replay_trades,
        "archive_equity": archive_equity,
        "replay_equity": replay_equity,
        "capital_path": capital_path,
        "trade_diff": trade_diff,
        "price_alignment": price_alignment,
        "rejections": rejections,
        "signals": signals,
    }


def open_positions_on(trades: pd.DataFrame, date_value: pd.Timestamp) -> pd.DataFrame:
    return trades[(trades["entry_date"] <= date_value) & (trades["exit_date"] >= date_value)].copy()


def selected_on(trades: pd.DataFrame, date_value: pd.Timestamp) -> pd.DataFrame:
    return trades[trades["entry_date"].eq(date_value)].copy()


def exits_on(trades: pd.DataFrame, date_value: pd.Timestamp) -> pd.DataFrame:
    return trades[trades["exit_date"].eq(date_value)].copy()


def candidate_context(signals: pd.DataFrame, date_value: pd.Timestamp) -> dict[str, Any]:
    day = signals[signals["date"].eq(date_value)].copy()
    if day.empty:
        return {
            "candidate_count": 0,
            "top_candidate": "",
            "top_probability": np.nan,
            "allowed_candidates": "",
            "allowed_count": 0,
        }
    sort_cols = ["probability_score", "archived_signal_row_id"] if "archived_signal_row_id" in day.columns else ["probability_score", "candidate_symbol"]
    day = day.sort_values(sort_cols, ascending=[False, True], kind="mergesort")
    allowed = day[day.get("entry_allowed", False).astype(bool)] if "entry_allowed" in day.columns else pd.DataFrame()
    return {
        "candidate_count": int(len(day)),
        "top_candidate": clean_symbol(day.iloc[0]["candidate_symbol"]),
        "top_probability": float(day.iloc[0]["probability_score"]) if pd.notna(day.iloc[0].get("probability_score")) else np.nan,
        "allowed_candidates": symbols_join(allowed["candidate_symbol"]) if not allowed.empty else "",
        "allowed_count": int(len(allowed)),
    }


def build_first_divergence_window(data: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, dict[str, Any]]:
    capital = data["capital_path"].sort_values("Date").copy()
    dates = capital["Date"].dropna().drop_duplicates().sort_values().reset_index(drop=True)
    idx = dates[dates.eq(FIRST_DIVERGENCE_DATE)].index
    if len(idx) == 0:
        material = capital[capital["abs_total_equity_diff"].abs() > 1.0]
        center = pd.Timestamp(material.iloc[0]["Date"]) if not material.empty else dates.iloc[0]
        idx_pos = int(dates[dates.eq(center)].index[0]) if len(dates[dates.eq(center)].index) else 0
    else:
        center = FIRST_DIVERGENCE_DATE
        idx_pos = int(idx[0])
    window_dates = set(dates.iloc[max(0, idx_pos - 20) : min(len(dates), idx_pos + 21)].tolist())

    rows: list[dict[str, Any]] = []
    archive_trades = data["archive_trades"]
    replay_trades = data["replay_trades"]
    signals = data["signals"]
    for _, cap in capital[capital["Date"].isin(window_dates)].iterrows():
        date_value = pd.Timestamp(cap["Date"])
        archive_open = open_positions_on(archive_trades, date_value)
        replay_open = open_positions_on(replay_trades, date_value)
        archive_entries = selected_on(archive_trades, date_value)
        replay_entries = selected_on(replay_trades, date_value)
        archive_exits = exits_on(archive_trades, date_value)
        replay_exits = exits_on(replay_trades, date_value)
        context = candidate_context(signals, date_value)
        rows.append(
            {
                "date": date_value.strftime("%Y-%m-%d"),
                "cash_archived": cap.get("Cash_archived", np.nan),
                "cash_reconstructed": cap.get("Cash_reconstructed", np.nan),
                "cash_diff": cap.get("cash_diff", np.nan),
                "open_positions_archived": cap.get("Open_Positions_archived", np.nan),
                "open_positions_reconstructed": cap.get("Open_Positions_reconstructed", np.nan),
                "total_equity_archived": cap.get("Total_Equity_archived", np.nan),
                "total_equity_reconstructed": cap.get("Total_Equity_reconstructed", np.nan),
                "total_equity_diff": cap.get("total_equity_diff", np.nan),
                "archive_open_symbols": symbols_join(archive_open["ticker"]),
                "replay_open_symbols": symbols_join(replay_open["ticker"]),
                "archive_entries": symbols_join(archive_entries["ticker"]),
                "replay_entries": symbols_join(replay_entries["ticker"]),
                "archive_exits": symbols_join(archive_exits["ticker"]),
                "replay_exits": symbols_join(replay_exits["ticker"]),
                **context,
            }
        )

    first_material = capital[capital["abs_total_equity_diff"].abs() > 1.0].head(1)
    first_substantive = capital[capital["abs_total_equity_diff"].abs() > SUBSTANTIVE_DIVERGENCE_ABS].head(1)
    first_info = {
        "first_material_date": pd.Timestamp(first_material.iloc[0]["Date"]).strftime("%Y-%m-%d") if not first_material.empty else "",
        "first_material_total_equity_diff": float(first_material.iloc[0]["total_equity_diff"]) if not first_material.empty else 0.0,
        "first_substantive_date": pd.Timestamp(first_substantive.iloc[0]["Date"]).strftime("%Y-%m-%d") if not first_substantive.empty else "",
        "first_substantive_total_equity_diff": float(first_substantive.iloc[0]["total_equity_diff"]) if not first_substantive.empty else 0.0,
    }
    return pd.DataFrame(rows), first_info


def nearest_candidate_rank(signals: pd.DataFrame, date_value: pd.Timestamp, symbol: str) -> tuple[int | None, float | float, str]:
    day = signals[signals["date"].eq(date_value)].copy()
    if day.empty:
        return None, np.nan, "NO_SIGNAL_ROWS_FOR_DATE"
    sort_cols = ["probability_score", "archived_signal_row_id"] if "archived_signal_row_id" in day.columns else ["probability_score", "candidate_symbol"]
    day = day.sort_values(sort_cols, ascending=[False, True], kind="mergesort").reset_index(drop=True)
    day["rank"] = np.arange(1, len(day) + 1)
    hit = day[day["candidate_symbol"].eq(clean_symbol(symbol))]
    if hit.empty:
        return None, np.nan, "SYMBOL_NOT_IN_CANDIDATE_EXPORT"
    row = hit.iloc[0]
    return int(row["rank"]), float(row["probability_score"]) if pd.notna(row["probability_score"]) else np.nan, str(row.get("reason_codes", ""))


def classify_pairing(row: pd.Series) -> str:
    status = str(row.get("match_status", ""))
    if status in {"MISSING_IN_RECONSTRUCTION", "EXTRA_RECONSTRUCTED"}:
        if pd.Timestamp(row.get("entry_date")).year >= 2025:
            return "PORTFOLIO_PATH_MISMATCH_AFTER_AUTHORITATIVE_SIGNAL_CSV"
        return "CASH_SLOT_STATE_MISMATCH"
    if abs(float(row.get("shares_diff", 0.0) or 0.0)) >= MATERIAL_SHARE_DIFF:
        if abs(float(row.get("entry_price_diff", 0.0) or 0.0)) <= 0.01 and abs(float(row.get("exit_price_diff", 0.0) or 0.0)) <= 0.01:
            return "POSITION_SIZE_MISMATCH"
        return "PRICE_CACHE_DATE_SHIFT"
    return "NO_MATERIAL_DRIFT"


def build_signal_rank_diff(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    diff = data["trade_diff"].copy()
    signals = data["signals"]
    rows: list[dict[str, Any]] = []
    focus = diff[diff["match_status"].isin(["MISSING_IN_RECONSTRUCTION", "EXTRA_RECONSTRUCTED"])].copy()
    focus = focus.sort_values("net_pnl_diff", key=lambda s: s.abs(), ascending=False)
    for _, row in focus.iterrows():
        date_value = pd.Timestamp(row["entry_date"])
        symbol = clean_symbol(row["ticker"])
        rank, score, reason_codes = nearest_candidate_rank(signals, date_value, symbol)
        day_entries_archive = symbols_join(data["archive_trades"].loc[data["archive_trades"]["entry_date"].eq(date_value), "ticker"])
        day_entries_replay = symbols_join(data["replay_trades"].loc[data["replay_trades"]["entry_date"].eq(date_value), "ticker"])
        rows.append(
            {
                "entry_date": date_value.strftime("%Y-%m-%d"),
                "ticker": symbol,
                "match_status": row["match_status"],
                "candidate_rank": rank if rank is not None else "",
                "candidate_score": score,
                "candidate_reason_codes": reason_codes,
                "archived_selected_symbols_same_day": day_entries_archive,
                "reconstructed_selected_symbols_same_day": day_entries_replay,
                "net_pnl_diff": row.get("net_pnl_diff", np.nan),
                "classification": classify_pairing(row),
                "explanation": "Symbol was in the candidate export but portfolio selection diverged after cash/slot or rank-surface differences." if rank is not None else "Archived/replay trade symbol was not recoverable from candidate export for that date.",
            }
        )
    return pd.DataFrame(rows)


def day_end_cash(equity: pd.DataFrame, date_value: pd.Timestamp) -> float:
    row = equity[equity["Date"].eq(date_value)]
    if row.empty or "Cash" not in row.columns:
        return np.nan
    return float(row.iloc[0]["Cash"])


def safe_floor_ratio(numerator: Any, denominator: Any) -> float:
    if pd.isna(numerator) or pd.isna(denominator):
        return np.nan
    numerator = float(numerator)
    denominator = float(denominator)
    if denominator <= 0:
        return np.nan
    return float(math.floor(numerator / denominator))


def build_position_size_diff(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    diff = data["trade_diff"].copy()
    archive = data["archive_trades"].copy()
    replay = data["replay_trades"].copy()
    archive_equity = data["archive_equity"].copy()
    replay_equity = data["replay_equity"].copy()
    archive["key"] = archive["ticker"] + "|" + archive["entry_date"].dt.strftime("%Y-%m-%d") + "|" + archive["exit_date"].dt.strftime("%Y-%m-%d")
    replay["key"] = replay["ticker"] + "|" + replay["entry_date"].dt.strftime("%Y-%m-%d") + "|" + replay["exit_date"].dt.strftime("%Y-%m-%d")
    diff["key"] = diff["ticker"] + "|" + diff["entry_date"].dt.strftime("%Y-%m-%d") + "|" + diff["exit_date"].dt.strftime("%Y-%m-%d")
    merged = diff[diff["match_status"].eq("EXACT_KEY_MATCH")].merge(
        archive.add_prefix("arch_"),
        left_on="key",
        right_on="arch_key",
        how="left",
    ).merge(
        replay.add_prefix("replay_"),
        left_on="key",
        right_on="replay_key",
        how="left",
    )
    rows: list[dict[str, Any]] = []
    for _, row in merged.iterrows():
        shares_diff = float(row.get("shares_diff", 0.0) or 0.0)
        pnl_diff = float(row.get("net_pnl_diff", 0.0) or 0.0)
        if abs(shares_diff) < MATERIAL_SHARE_DIFF and abs(pnl_diff) < 5_000:
            continue
        arch_risk = row.get("arch_risk_amount", np.nan)
        replay_risk = row.get("replay_risk_amount", np.nan)
        arch_cap = row.get("arch_capital_cap", np.nan)
        replay_cap = row.get("replay_capital_cap", np.nan)
        risk_ratio = float(replay_risk) / float(arch_risk) if pd.notna(arch_risk) and float(arch_risk) else np.nan
        cap_ratio = float(replay_cap) / float(arch_cap) if pd.notna(arch_cap) and float(arch_cap) else np.nan
        entry_date = pd.Timestamp(row["entry_date"])
        arch_risk_shares = safe_floor_ratio(row.get("arch_risk_amount", np.nan), row.get("arch_risk_per_share", np.nan))
        replay_risk_shares = safe_floor_ratio(row.get("replay_risk_amount", np.nan), row.get("replay_risk_per_share", np.nan))
        arch_cap_shares = safe_floor_ratio(row.get("arch_capital_cap", np.nan), row.get("arch_entry_price", np.nan))
        replay_cap_shares = safe_floor_ratio(row.get("replay_capital_cap", np.nan), row.get("replay_entry_price", np.nan))
        if pd.notna(risk_ratio) and (risk_ratio < 0.8 or risk_ratio > 1.2):
            cause = "CASH_PATH_DRIFT"
        elif abs(float(row.get("entry_price_diff", 0.0) or 0.0)) > 0.01:
            cause = "PRICE_CACHE_DATE_SHIFT"
        elif abs(shares_diff) >= MATERIAL_SHARE_DIFF:
            cause = "CAPITAL_ALLOCATION_RULE_OR_CASH_LIMIT_MISMATCH"
        else:
            cause = "ROUNDING_OR_LOT_RULE"
        rows.append(
            {
                "ticker": clean_symbol(row["ticker"]),
                "entry_date": entry_date.strftime("%Y-%m-%d"),
                "exit_date": pd.Timestamp(row["exit_date"]).strftime("%Y-%m-%d"),
                "cash_before_entry_available": False,
                "cash_before_entry_note": "Not present in archived/replay ledgers; day-end cash after entries is reported as nearest local proxy.",
                "archived_day_end_cash": day_end_cash(archive_equity, entry_date),
                "reconstructed_day_end_cash": day_end_cash(replay_equity, entry_date),
                "archived_shares": row.get("arch_shares", np.nan),
                "reconstructed_shares": row.get("replay_shares", np.nan),
                "shares_diff": shares_diff,
                "archived_entry_price": row.get("arch_entry_price", np.nan),
                "reconstructed_entry_price": row.get("replay_entry_price", np.nan),
                "archived_risk_shares": arch_risk_shares,
                "reconstructed_risk_shares": replay_risk_shares,
                "archived_cap_shares": arch_cap_shares,
                "reconstructed_cap_shares": replay_cap_shares,
                "archived_computed_pre_cash_shares": min(arch_risk_shares, arch_cap_shares) if pd.notna(arch_risk_shares) and pd.notna(arch_cap_shares) else np.nan,
                "reconstructed_computed_pre_cash_shares": min(replay_risk_shares, replay_cap_shares) if pd.notna(replay_risk_shares) and pd.notna(replay_cap_shares) else np.nan,
                "archived_risk_amount": arch_risk,
                "reconstructed_risk_amount": replay_risk,
                "risk_amount_ratio_replay_to_archive": risk_ratio,
                "archived_slot_budget_capital_cap": arch_cap,
                "reconstructed_slot_budget_capital_cap": replay_cap,
                "capital_cap_ratio_replay_to_archive": cap_ratio,
                "archived_entry_value": row.get("arch_entry_value", np.nan),
                "reconstructed_entry_value": row.get("replay_entry_value", np.nan),
                "net_pnl_diff": pnl_diff,
                "position_size_drift_cause": cause,
            }
        )
    out = pd.DataFrame(rows)
    return out.sort_values("net_pnl_diff", key=lambda s: s.abs(), ascending=False) if not out.empty else out


def build_pairing_detail(data: dict[str, pd.DataFrame], signal_rank: pd.DataFrame, position_size: pd.DataFrame) -> pd.DataFrame:
    diff = data["trade_diff"].copy()
    price = data["price_alignment"].copy()
    detail = diff.merge(
        price[["ticker", "entry_date", "exit_date", "match_status", "price_alignment_status"]],
        on=["ticker", "entry_date", "exit_date", "match_status"],
        how="left",
    )
    detail["entry_year"] = detail["entry_date"].dt.year
    detail["classification"] = detail.apply(classify_pairing, axis=1)
    large_size_keys = set(position_size["ticker"] + "|" + position_size["entry_date"] + "|" + position_size["exit_date"]) if not position_size.empty else set()
    detail["key"] = detail["ticker"] + "|" + detail["entry_date"].dt.strftime("%Y-%m-%d") + "|" + detail["exit_date"].dt.strftime("%Y-%m-%d")
    detail.loc[detail["key"].isin(large_size_keys), "classification"] = "POSITION_SIZE_MISMATCH"
    cols = [
        "ticker",
        "entry_date",
        "exit_date",
        "entry_year",
        "match_status",
        "classification",
        "price_alignment_status",
        "archived_shares",
        "reconstructed_shares",
        "shares_diff",
        "archived_entry_price",
        "reconstructed_entry_price",
        "archived_net_pnl",
        "reconstructed_net_pnl",
        "net_pnl_diff",
        "diff_reason_codes",
    ]
    return detail[cols].sort_values("net_pnl_diff", key=lambda s: s.abs(), ascending=False)


def build_top_contributors(pairing: pd.DataFrame) -> pd.DataFrame:
    if pairing.empty:
        return pd.DataFrame()
    grouped = (
        pairing.groupby(["ticker", "classification"], observed=True)
        .agg(
            affected_trade_rows=("ticker", "size"),
            net_pnl_diff=("net_pnl_diff", "sum"),
            abs_pnl_drift=("net_pnl_diff", lambda s: float(s.abs().sum())),
            first_affected_date=("entry_date", "min"),
            last_affected_date=("entry_date", "max"),
        )
        .reset_index()
        .sort_values("abs_pnl_drift", ascending=False)
    )
    grouped["first_affected_date"] = pd.to_datetime(grouped["first_affected_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    grouped["last_affected_date"] = pd.to_datetime(grouped["last_affected_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    return grouped


def build_root_cause_summary(
    first_info: dict[str, Any],
    pairing: pd.DataFrame,
    position_size: pd.DataFrame,
    signal_rank: pd.DataFrame,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    material = pairing[pairing["net_pnl_diff"].abs() > 1.0].copy()
    for cause, group in material.groupby("classification", observed=True):
        if cause == "NO_MATERIAL_DRIFT":
            continue
        confidence = "HIGH" if cause in {"POSITION_SIZE_MISMATCH", "PORTFOLIO_PATH_MISMATCH_AFTER_AUTHORITATIVE_SIGNAL_CSV"} else "MEDIUM"
        required_fix = {
            "POSITION_SIZE_MISMATCH": "Reconcile late-period current-equity/cash-before-entry and exact sizing fields against archived engine.",
            "PORTFOLIO_PATH_MISMATCH_AFTER_AUTHORITATIVE_SIGNAL_CSV": "Build a read-only archived simulator wrapper that emits pre-entry cash/open slots; authoritative OOS rows are now available, so remaining missing/extra trades likely follow prior path divergence.",
            "CASH_SLOT_STATE_MISMATCH": "Trace open-slot state before missing/extra trade dates.",
            "PRICE_CACHE_DATE_SHIFT": "Compare adjusted OHLCV close surface and date alignment for affected rows.",
        }.get(str(cause), "Needs manual engine artifact comparison.")
        rows.append(
            {
                "cause": cause,
                "affected_trade_count": int(len(group)),
                "affected_pnl_drift": round(float(group["net_pnl_diff"].sum()), 2),
                "abs_pnl_drift": round(float(group["net_pnl_diff"].abs().sum()), 2),
                "first_affected_date": pd.Timestamp(group["entry_date"].min()).strftime("%Y-%m-%d"),
                "confidence": confidence,
                "required_fix": required_fix,
            }
        )
    if not rows:
        rows.append(
            {
                "cause": "NO_MATERIAL_DRIFT",
                "affected_trade_count": 0,
                "affected_pnl_drift": 0.0,
                "abs_pnl_drift": 0.0,
                "first_affected_date": first_info.get("first_material_date", ""),
                "confidence": "HIGH",
                "required_fix": "No late signal or position-size drift remains after archived simulator loop adoption.",
            }
        )
    out = pd.DataFrame(rows)
    return out.sort_values("abs_pnl_drift", ascending=False) if not out.empty else out


def final_conclusion(root: pd.DataFrame, position_size: pd.DataFrame, signal_rank: pd.DataFrame) -> str:
    if root.empty:
        return "ORIGINAL_REPLAY_EXACT_MATCH_NO_LATE_DRIFT"
    top = str(root.iloc[0]["cause"])
    if top == "NO_MATERIAL_DRIFT":
        return "ORIGINAL_REPLAY_EXACT_MATCH_NO_LATE_DRIFT"
    unresolved_signal = not signal_rank.empty and (
        signal_rank["classification"] == "PORTFOLIO_PATH_MISMATCH_AFTER_AUTHORITATIVE_SIGNAL_CSV"
    ).any()
    large_size = not position_size.empty and position_size["net_pnl_diff"].abs().sum() > 100_000
    if top == "POSITION_SIZE_MISMATCH" and large_size and not unresolved_signal:
        return "CLEAR_PATCH_AVAILABLE_POSITION_SIZING"
    if top == "PORTFOLIO_PATH_MISMATCH_AFTER_AUTHORITATIVE_SIGNAL_CSV" and unresolved_signal:
        return "NEEDS_READ_ONLY_ARCHIVED_ENGINE_WRAPPER_FOR_CASH_SLOT_STATE"
    if large_size and unresolved_signal:
        return "NEEDS_ARCHIVED_ENGINE_WRAPPER"
    return "REPLAY_NOT_TRUSTWORTHY"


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
    *,
    first_window: pd.DataFrame,
    signal_rank: pd.DataFrame,
    position_size: pd.DataFrame,
    pairing: pd.DataFrame,
    top_contributors: pd.DataFrame,
    root_causes: pd.DataFrame,
    first_info: dict[str, Any],
    conclusion: str,
) -> None:
    top_cause = root_causes.iloc[0].to_dict() if not root_causes.empty else {}
    first_substantive = first_info.get("first_substantive_date", "")
    exact_match = conclusion == "ORIGINAL_REPLAY_EXACT_MATCH_NO_LATE_DRIFT"
    changed_notes = (
        "- The full-span original replay now uses the reproduced archived simulator loop and exact authoritative OOS signal ordering.\n"
        "- Archive and reconstructed trade keys, share counts, net PnL, and final equity match exactly within report precision.\n"
        "- The prior start-state, late signal, and position-size drift hypotheses are resolved for `ORIGINAL_REPLAY_FULL_SPAN`.\n"
        if exact_match
        else
        "- The 2017-01-02 start state is no longer the cause: archived and reconstructed first-day equity now align.\n"
        "- The authoritative archived OOS signal CSV is now available and used for rank context, so remaining late missing/extra trades should not be described as a missing signal-export problem.\n"
        "- The first `>1` rupee divergence is tiny and begins around 2018-07-24, consistent with accumulated rounding rather than the main 2025 return gap.\n"
        "- The economically material drift is late-period, concentrated in 2025/2026 missing/extra selections and large share-count mismatches.\n"
    )
    patch_plan = (
        "- No replay-fidelity patch is required for the original archived loop.\n"
        "- Continue to treat PIT-gated variants as research-only governance diagnostics until PIT evidence and data-integrity blockers clear.\n"
        if exact_match
        else
        "- Do not patch the replay engine yet from this audit alone.\n"
        "- First recover archived late-period selected-signal/rank details, or run a read-only archived-engine wrapper, so missing/extra 2025 selections can be compared at candidate-rank level.\n"
        "- Then reconcile cash-before-entry/current-equity sizing fields for exact-key rows with aligned prices but large share deltas.\n"
        "- Until those two artifacts exist, the full-span replay remains unsuitable as a trustworthy shadow baseline, though it is useful for directional research diagnostics.\n"
    )
    report = f"""# Old Pool A Late Signal And Position-Size Drift Audit

Research-only replay fidelity audit. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, archive canonical files, or live strategy logic was modified.

## Executive Verdict
- Final conclusion: `{conclusion}`
- First small/material divergence date: `{first_info.get('first_material_date', '')}`
- First small/material divergence equity diff: `{first_info.get('first_material_total_equity_diff', 0.0):.2f}`
- First substantive divergence date over `{SUBSTANTIVE_DIVERGENCE_ABS:.0f}` rupees: `{first_substantive}`
- First substantive divergence equity diff: `{first_info.get('first_substantive_total_equity_diff', 0.0):.2f}`
- Top root cause: `{top_cause.get('cause', '')}`
- Top root-cause absolute PnL drift: `{top_cause.get('abs_pnl_drift', 0.0)}`
- Signal source for rank context: `{AUTHORITATIVE_SIGNAL_SOURCE}`
- Rank tie-break: `Probability descending, archived_signal_row_id ascending`

## What Changed After Start-State Fix
{changed_notes}

## Root Cause Summary
{markdown_table(root_causes, max_rows=20)}

## First Divergence Window
{markdown_table(first_window, max_rows=50)}

## Signal Rank / Selection Diff
{markdown_table(signal_rank, max_rows=50)}

## Position Size Diff
{markdown_table(position_size, max_rows=50)}

## Trade Pairing Detail
{markdown_table(pairing, max_rows=50)}

## Top Contributors
{markdown_table(top_contributors, max_rows=30)}

## Patch Plan
{patch_plan}

Generated: {datetime.now().isoformat(timespec='seconds')}
"""
    REPORT_OUT.write_text(report, encoding="utf-8")


def main() -> None:
    configure_stdout()
    PIT_REPORTS.mkdir(parents=True, exist_ok=True)
    data = load_inputs()
    first_window, first_info = build_first_divergence_window(data)
    signal_rank = build_signal_rank_diff(data)
    position_size = build_position_size_diff(data)
    pairing = build_pairing_detail(data, signal_rank, position_size)
    top_contributors = build_top_contributors(pairing)
    root_causes = build_root_cause_summary(first_info, pairing, position_size, signal_rank)
    conclusion = final_conclusion(root_causes, position_size, signal_rank)

    first_window.to_csv(FIRST_WINDOW_OUT, index=False)
    signal_rank.to_csv(SIGNAL_RANK_OUT, index=False)
    position_size.to_csv(POSITION_SIZE_OUT, index=False)
    pairing.to_csv(PAIRING_DETAIL_OUT, index=False)
    top_contributors.to_csv(TOP_CONTRIBUTORS_OUT, index=False)
    root_causes.to_csv(ROOT_CAUSE_OUT, index=False)
    write_report(
        first_window=first_window,
        signal_rank=signal_rank,
        position_size=position_size,
        pairing=pairing,
        top_contributors=top_contributors,
        root_causes=root_causes,
        first_info=first_info,
        conclusion=conclusion,
    )
    print(f"Wrote late drift audit outputs to {rel(PIT_REPORTS)}")


if __name__ == "__main__":
    main()
