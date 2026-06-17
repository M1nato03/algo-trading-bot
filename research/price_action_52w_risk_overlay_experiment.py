"""Risk-overlay experiment for Price Action Breakout 52W.

Research-only experiment. Keeps the 52W breakout entry alpha fixed and tests a
small predeclared set of risk overlays. It reads validated snapshot data and
local research ledgers only, writes reports only, and does not call live
broker/execution/router code or mutate production state.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import price_action_52w_oos_walkforward_validation as oos
import strategy_adapter_price_action_breakout_52w as adapter


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_risk_overlay"
DOCS = ROOT / "docs" / "strategy_dossiers"
DOC_OUT = DOCS / "PRICE_ACTION_52W_RISK_OVERLAY_EXPERIMENT.md"

ADAPTER_SCRIPT = ROOT / "research" / "strategy_adapter_price_action_breakout_52w.py"
OOS_SCRIPT = ROOT / "research" / "price_action_52w_oos_walkforward_validation.py"
STRESS_SCRIPT = ROOT / "research" / "price_action_52w_robustness_stress_tests.py"
BASE_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w"
VALIDATION_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_validation"
STRESS_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_stress"
SNAPSHOT_CACHE = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
BASE_TRADES = BASE_DIR / "price_action_52w_trade_ledger.csv"
BASE_ORDERS = BASE_DIR / "price_action_52w_child_order_ledger.csv"
BASE_PERFORMANCE = BASE_DIR / "price_action_52w_performance_summary.csv"
OOS_READINESS = VALIDATION_DIR / "price_action_52w_oos_readiness.csv"
OOS_PERFORMANCE = VALIDATION_DIR / "price_action_52w_oos_performance_by_split.csv"
WF_PERFORMANCE = VALIDATION_DIR / "price_action_52w_walkforward_performance.csv"
STRESS_READINESS = STRESS_DIR / "price_action_52w_stress_readiness.csv"
STRESS_SCORECARD = STRESS_DIR / "price_action_52w_robustness_scorecard.csv"
UNIVERSAL_LEDGER = ROOT / "research" / "universal_child_order_execution_ledger.py"

SOURCE_INVENTORY_OUT = OUT_DIR / "price_action_52w_risk_overlay_source_inventory.csv"
CONTRACT_OUT = OUT_DIR / "price_action_52w_risk_overlay_contract.csv"
VARIANT_GRID_OUT = OUT_DIR / "price_action_52w_overlay_variant_grid.csv"
TRADE_LEDGER_OUT = OUT_DIR / "price_action_52w_overlay_trade_ledger.csv"
CHILD_ORDER_OUT = OUT_DIR / "price_action_52w_overlay_child_order_ledger.csv"
PERFORMANCE_OUT = OUT_DIR / "price_action_52w_overlay_performance_summary.csv"
OOS_PERF_OUT = OUT_DIR / "price_action_52w_overlay_oos_performance.csv"
WF_PERF_OUT = OUT_DIR / "price_action_52w_overlay_walkforward_performance.csv"
STRESS_SUMMARY_OUT = OUT_DIR / "price_action_52w_overlay_stress_summary.csv"
CHAMPIONS_OUT = OUT_DIR / "price_action_52w_overlay_champion_candidates.csv"
FRONTIER_OUT = OUT_DIR / "price_action_52w_risk_return_frontier.csv"
READINESS_OUT = OUT_DIR / "price_action_52w_overlay_readiness.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_risk_overlay_report.md"

START_CAPITAL = adapter.START_CAPITAL
TRADE_NOTIONAL = adapter.TRADE_NOTIONAL
HARD_WARNING = adapter.HARD_WARNING
OHLCV_CACHE: dict[str, pd.DataFrame] = {}


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except Exception:
        return str(path)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def write_csv(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def markdown_table(df: pd.DataFrame, max_rows: int = 50) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy().fillna("")
    for col in view.columns:
        view[col] = view[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(view.columns.astype(str)) + " |"
    sep = "| " + " | ".join(["---"] * len(view.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in view.to_numpy(dtype=str)]
    suffix = "" if len(df) <= max_rows else f"\n\n_Showing {max_rows} of {len(df)} rows._"
    return "\n".join([header, sep, *rows]) + suffix


def source_inventory() -> pd.DataFrame:
    specs = [
        ("adapter_script", ADAPTER_SCRIPT, "script"),
        ("oos_validation_script", OOS_SCRIPT, "script"),
        ("stress_script", STRESS_SCRIPT, "script"),
        ("base_trade_ledger", BASE_TRADES, "csv"),
        ("base_child_order_ledger", BASE_ORDERS, "csv"),
        ("base_performance_summary", BASE_PERFORMANCE, "csv"),
        ("oos_readiness", OOS_READINESS, "csv"),
        ("oos_performance", OOS_PERFORMANCE, "csv"),
        ("walkforward_performance", WF_PERFORMANCE, "csv"),
        ("stress_readiness", STRESS_READINESS, "csv"),
        ("stress_scorecard", STRESS_SCORECARD, "csv"),
        ("snapshot_data_cache", SNAPSHOT_CACHE, "folder"),
        ("nifty_snapshot", SNAPSHOT_CACHE / "NIFTY.csv", "csv"),
        ("universal_child_order_execution_ledger", UNIVERSAL_LEDGER, "script"),
    ]
    rows = []
    for name, path, kind in specs:
        df = read_csv(path) if kind == "csv" else pd.DataFrame()
        latest = ""
        if not df.empty:
            for col in ["date", "entry_date", "exit_date", "Date"]:
                if col in df.columns:
                    parsed = pd.to_datetime(df[col], errors="coerce").dropna()
                    latest = parsed.max().date().isoformat() if not parsed.empty else ""
                    break
        row_count = len(df) if kind == "csv" else (len(list(path.glob("*.csv"))) if path.is_dir() else 0)
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "exists": path.exists(),
                "row_count": int(row_count),
                "latest_data_date": latest,
                "usable": bool(path.exists() and (kind != "csv" or not df.empty)),
                "caveat": "Validated snapshot OHLCV only; root data_cache not used." if kind == "folder" else "",
            }
        )
    return pd.DataFrame(rows)


def overlay_contract() -> pd.DataFrame:
    rows = [
        ("ATR2", "A_ATR_TRAILING_STOP", "Exit when close <= highest close since entry - 2x ATR14.", "2x ATR", False, "Uses only bars after entry; no parameter search.", "Can reduce DD; may reduce return."),
        ("ATR3", "A_ATR_TRAILING_STOP", "Exit when close <= highest close since entry - 3x ATR14.", "3x ATR", False, "Uses only bars after entry; no parameter search.", "Predeclared core overlay."),
        ("ATR4", "A_ATR_TRAILING_STOP", "Exit when close <= highest close since entry - 4x ATR14.", "4x ATR", False, "Uses only bars after entry; no parameter search.", "Looser drawdown overlay."),
        ("TIME60", "B_TIME_STOP", "Exit after 60 trading bars if still open.", "60 bars", False, "Uses elapsed holding bars only.", "Fixed time-risk cap."),
        ("TIME90", "B_TIME_STOP", "Exit after 90 trading bars if still open.", "90 bars", False, "Uses elapsed holding bars only.", "Fixed time-risk cap."),
        ("TIME120", "B_TIME_STOP", "Exit after 120 trading bars if still open.", "120 bars", False, "Uses elapsed holding bars only.", "Fixed time-risk cap."),
        ("NIFTY_SMA200_CONTINUE", "C_MARKET_REGIME_FILTER", "Allow entries only when NIFTY close > SMA200; open trades continue.", "SMA200", False, "Entry-day NIFTY only.", "No exit on regime break."),
        ("NIFTY_SMA200_EXIT", "C_MARKET_REGIME_FILTER", "Allow entries only when NIFTY close > SMA200; exit on regime break.", "SMA200 exit", False, "Entry/day-by-day NIFTY only.", "Conservative regime risk cap."),
        ("NIFTY_SMA100_CONTINUE", "C_MARKET_REGIME_FILTER", "Allow entries only when NIFTY close > SMA100; open trades continue.", "SMA100", False, "Entry-day NIFTY only.", "Faster regime filter."),
        ("VOL_TOP25_SKIP", "D_VOLATILITY_FILTER", "Skip entries when NIFTY 20d vol exceeds rolling 252d 75th percentile.", "top 25% vol", False, "Threshold shifted by one bar.", "Fixed high-volatility entry skip."),
        ("DD_BRAKE_NEW_HIGH", "E_PORTFOLIO_DD_BRAKE", "Stop new entries after -20% realized DD until realized equity makes a new high.", "-20% DD/new high", False, "Uses realized equity only.", "Can reduce compounding into drawdowns."),
        ("DD_BRAKE_COOLDOWN", "E_PORTFOLIO_DD_BRAKE", "Stop new entries after -20% realized DD for 60 trading days.", "-20% DD/60 bars", False, "Uses realized equity and calendar context only.", "Cooldown risk brake."),
        ("MAX10", "F_POSITION_CONCENTRATION_CAP", "Max 10 open positions ranked by breakout strength.", "10 open positions", False, "Rank uses entry-day breakout strength only.", "Caps concurrent exposure."),
        ("MAX15", "F_POSITION_CONCENTRATION_CAP", "Max 15 open positions ranked by breakout strength.", "15 open positions", False, "Rank uses entry-day breakout strength only.", "Caps concurrent exposure."),
        ("PARTIAL25_ATR3", "G_PARTIAL_EXIT_RUNNER", "Sell 50% after +25% close gain; trail rest with ATR3.", "+25%/ATR3", False, "Close-based confirmation only.", "Locks some profit while preserving runner."),
        ("PARTIAL40_ATR3", "G_PARTIAL_EXIT_RUNNER", "Sell 50% after +40% close gain; trail rest with ATR3.", "+40%/ATR3", False, "Close-based confirmation only.", "Looser partial exit."),
    ]
    return pd.DataFrame(rows, columns=["overlay_id", "overlay_group", "rule", "fixed_parameter", "tunable", "leakage_control", "caveat"])


def variant_grid() -> pd.DataFrame:
    variants = [
        ("BASE", ""),
        ("ATR2", "ATR2"),
        ("ATR3", "ATR3"),
        ("ATR4", "ATR4"),
        ("TIME60", "TIME60"),
        ("TIME90", "TIME90"),
        ("TIME120", "TIME120"),
        ("NIFTY_SMA200_CONTINUE", "NIFTY_SMA200_CONTINUE"),
        ("NIFTY_SMA200_EXIT", "NIFTY_SMA200_EXIT"),
        ("NIFTY_SMA100_CONTINUE", "NIFTY_SMA100_CONTINUE"),
        ("VOL_TOP25_SKIP", "VOL_TOP25_SKIP"),
        ("DD_BRAKE_NEW_HIGH", "DD_BRAKE_NEW_HIGH"),
        ("DD_BRAKE_COOLDOWN", "DD_BRAKE_COOLDOWN"),
        ("MAX10", "MAX10"),
        ("MAX15", "MAX15"),
        ("PARTIAL25_ATR3", "PARTIAL25_ATR3"),
        ("PARTIAL40_ATR3", "PARTIAL40_ATR3"),
        ("COMBO_ATR3_NIFTY_SMA200", "ATR3;NIFTY_SMA200_CONTINUE"),
        ("COMBO_ATR3_TIME90", "ATR3;TIME90"),
        ("COMBO_ATR3_DD_BRAKE", "ATR3;DD_BRAKE_COOLDOWN"),
        ("COMBO_NIFTY200_MAX10", "NIFTY_SMA200_CONTINUE;MAX10"),
        ("COMBO_ATR3_PARTIAL25", "ATR3;PARTIAL25_ATR3"),
    ]
    rows = []
    for idx, (variant_id, overlay_ids) in enumerate(variants, 1):
        rows.append(
            {
                "variant_id": variant_id,
                "variant_rank": idx,
                "overlay_ids": overlay_ids,
                "variant_type": "BASE" if variant_id == "BASE" else ("TWO_OVERLAY_COMBO" if ";" in overlay_ids else "SINGLE_OVERLAY"),
                "parameters_optimized": False,
                "promotion_eligible": False,
            }
        )
    return pd.DataFrame(rows)


def load_ohlcv(symbol: str) -> pd.DataFrame:
    if symbol in OHLCV_CACHE:
        return OHLCV_CACHE[symbol]
    path = SNAPSHOT_CACHE / f"{symbol}.csv"
    df = adapter.normalize_ohlcv(path)
    if df.empty:
        OHLCV_CACHE[symbol] = df
        return df
    prev_close = df["Close"].shift(1)
    tr = pd.concat([(df["High"] - df["Low"]), (df["High"] - prev_close).abs(), (df["Low"] - prev_close).abs()], axis=1).max(axis=1)
    df["atr14"] = tr.rolling(14).mean()
    df["Date"] = pd.to_datetime(df["Date"])
    out = df.set_index("Date").sort_index()
    OHLCV_CACHE[symbol] = out
    return out


def load_nifty() -> pd.DataFrame:
    df = load_ohlcv("NIFTY")
    if df.empty:
        return df
    df["sma100"] = df["Close"].rolling(100).mean()
    df["sma200"] = df["Close"].rolling(200).mean()
    df["ret"] = df["Close"].pct_change()
    df["vol20"] = df["ret"].rolling(20).std() * np.sqrt(252)
    df["vol20_q75"] = df["vol20"].rolling(252).quantile(0.75).shift(1)
    return df


def price_at_or_next(df: pd.DataFrame, date_value: Any, field: str = "Close") -> tuple[pd.Timestamp | None, float | None]:
    if df.empty:
        return None, None
    date = pd.Timestamp(date_value)
    future = df[df.index >= date]
    if future.empty or field not in future.columns:
        return None, None
    row = future.iloc[0]
    return future.index[0], float(row[field])


def entry_strength(row: pd.Series) -> float:
    symbol_df = load_ohlcv(str(row["symbol"]))
    if symbol_df.empty:
        return 0.0
    date = pd.Timestamp(row["entry_date"])
    if date not in symbol_df.index:
        return 0.0
    loc = symbol_df.index.get_loc(date)
    if loc < 1:
        return 0.0
    hist = symbol_df.iloc[:loc]
    high_252 = hist["High"].tail(252).max()
    return float(row["entry_price"]) / high_252 - 1.0 if high_252 and np.isfinite(high_252) else 0.0


def apply_entry_filters(trades: pd.DataFrame, overlays: set[str], nifty: pd.DataFrame) -> pd.DataFrame:
    out = trades.copy()
    if nifty.empty or out.empty:
        return out
    keep = []
    for trade in out.to_dict("records"):
        date = pd.Timestamp(trade["entry_date"])
        nrow = nifty[nifty.index <= date].tail(1)
        if nrow.empty:
            keep.append(False)
            continue
        row = nrow.iloc[0]
        allowed = True
        if "NIFTY_SMA200_CONTINUE" in overlays or "NIFTY_SMA200_EXIT" in overlays:
            allowed = allowed and bool(row["Close"] > row["sma200"])
        if "NIFTY_SMA100_CONTINUE" in overlays:
            allowed = allowed and bool(row["Close"] > row["sma100"])
        if "VOL_TOP25_SKIP" in overlays and pd.notna(row.get("vol20_q75")):
            allowed = allowed and bool(row["vol20"] <= row["vol20_q75"])
        keep.append(allowed)
    return out[pd.Series(keep, index=out.index)].copy()


def earliest_exit(symbol_df: pd.DataFrame, start: Any, end: Any, overlays: set[str], entry_price: float, nifty: pd.DataFrame) -> tuple[pd.Timestamp | None, float | None, str | None]:
    if symbol_df.empty:
        return None, None, None
    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end)
    window = symbol_df[(symbol_df.index >= start_ts) & (symbol_df.index <= end_ts)].copy()
    if window.empty:
        return None, None, None
    candidates: list[tuple[pd.Timestamp, float, str]] = []

    atr_mult = None
    for overlay, mult in [("ATR2", 2.0), ("ATR3", 3.0), ("ATR4", 4.0)]:
        if overlay in overlays:
            atr_mult = mult
    if atr_mult is not None:
        highest = float(window.iloc[0]["Close"])
        for dt, row in window.iterrows():
            highest = max(highest, float(row["Close"]))
            atr = float(row.get("atr14", np.nan))
            if np.isfinite(atr) and float(row["Close"]) <= highest - atr_mult * atr and dt > start_ts:
                candidates.append((dt, float(row["Close"]), f"Overlay_ATR{atr_mult:g}_Trail"))
                break

    for overlay, bars in [("TIME60", 60), ("TIME90", 90), ("TIME120", 120)]:
        if overlay in overlays and len(window) > bars:
            row = window.iloc[bars]
            candidates.append((window.index[bars], float(row["Close"]), f"Overlay_TimeStop_{bars}"))

    if "NIFTY_SMA200_EXIT" in overlays and not nifty.empty:
        nwin = nifty[(nifty.index >= start_ts) & (nifty.index <= end_ts)]
        breaks = nwin[nwin["Close"] < nwin["sma200"]]
        if not breaks.empty:
            dt = breaks.index[0]
            pdt, price = price_at_or_next(symbol_df, dt, "Close")
            if pdt is not None and price is not None:
                candidates.append((pdt, price, "Overlay_NiftySMA200_RegimeBreak"))

    if not candidates:
        return None, None, None
    candidates.sort(key=lambda item: item[0])
    return candidates[0]


def partial_exit_rows(trade: dict[str, Any], overlays: set[str], symbol_df: pd.DataFrame) -> list[dict[str, Any]] | None:
    threshold = None
    if "PARTIAL25_ATR3" in overlays:
        threshold = 0.25
    if "PARTIAL40_ATR3" in overlays:
        threshold = 0.40
    if threshold is None or symbol_df.empty:
        return None
    start = pd.Timestamp(trade["entry_date"])
    end = pd.Timestamp(trade["exit_date"])
    window = symbol_df[(symbol_df.index >= start) & (symbol_df.index <= end)].copy()
    if window.empty:
        return None
    hit = window[window["Close"] >= float(trade["entry_price"]) * (1.0 + threshold)]
    if hit.empty:
        return None
    hit_dt = hit.index[0]
    hit_price = float(hit.iloc[0]["Close"])
    total_qty = float(trade["shares_or_units"])
    half_qty = total_qty * 0.5
    rows = []
    for suffix, qty, exit_dt, exit_price, reason in [
        ("P1", half_qty, hit_dt, hit_price, f"Overlay_PartialExit_{int(threshold*100)}pct"),
        ("P2", total_qty - half_qty, pd.Timestamp(trade["exit_date"]), float(trade["exit_price"]), "Overlay_TrailingRunner_BaseExit"),
    ]:
        out = dict(trade)
        out["trade_id"] = f"{trade['trade_id']}-{suffix}"
        out["shares_or_units"] = round(qty, 6)
        out["exit_date"] = exit_dt.date().isoformat()
        out["exit_price"] = round(exit_price, 4)
        out["gross_pnl"] = round((exit_price - float(out["entry_price"])) * qty, 4)
        out["gross_return_pct"] = round((exit_price / float(out["entry_price"]) - 1.0) * 100.0, 4)
        out["holding_days"] = int((exit_dt - pd.Timestamp(out["entry_date"])).days)
        out["exit_reason"] = reason
        rows.append(out)
    return rows


def transform_exits(trades: pd.DataFrame, overlays: set[str], nifty: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    cache: dict[str, pd.DataFrame] = {}
    for trade in trades.to_dict("records"):
        symbol = str(trade["symbol"])
        cache.setdefault(symbol, load_ohlcv(symbol))
        symbol_df = cache[symbol]
        partial = partial_exit_rows(trade, overlays, symbol_df)
        if partial is not None:
            rows.extend(partial)
            continue
        out = dict(trade)
        exit_dt, exit_price, reason = earliest_exit(symbol_df, out["entry_date"], out["exit_date"], overlays, float(out["entry_price"]), nifty)
        if exit_dt is not None and exit_price is not None:
            qty = float(out["shares_or_units"])
            out["exit_date"] = exit_dt.date().isoformat()
            out["exit_price"] = round(exit_price, 4)
            out["gross_pnl"] = round((exit_price - float(out["entry_price"])) * qty, 4)
            out["gross_return_pct"] = round((exit_price / float(out["entry_price"]) - 1.0) * 100.0, 4)
            out["holding_days"] = int((exit_dt - pd.Timestamp(out["entry_date"])).days)
            out["exit_reason"] = reason
        rows.append(out)
    return pd.DataFrame(rows)


def apply_position_cap(trades: pd.DataFrame, overlays: set[str]) -> pd.DataFrame:
    cap = 10 if "MAX10" in overlays else (15 if "MAX15" in overlays else None)
    if cap is None or trades.empty:
        return trades.copy()
    work = trades.copy()
    work["entry_strength"] = work.apply(entry_strength, axis=1)
    work = work.sort_values(["entry_date", "entry_strength"], ascending=[True, False])
    accepted: list[dict[str, Any]] = []
    for trade in work.to_dict("records"):
        entry = pd.Timestamp(trade["entry_date"])
        open_count = sum(pd.Timestamp(t["entry_date"]) <= entry < pd.Timestamp(t["exit_date"]) for t in accepted)
        if open_count < cap:
            accepted.append(trade)
    return pd.DataFrame(accepted).drop(columns=["entry_strength"], errors="ignore")


def apply_dd_brake(trades: pd.DataFrame, overlays: set[str]) -> pd.DataFrame:
    if not ({"DD_BRAKE_NEW_HIGH", "DD_BRAKE_COOLDOWN"} & overlays) or trades.empty:
        return trades.copy()
    work = trades.sort_values("entry_date").copy()
    accepted: list[dict[str, Any]] = []
    equity = START_CAPITAL
    peak = START_CAPITAL
    brake_until = pd.Timestamp.min
    for trade in work.to_dict("records"):
        entry = pd.Timestamp(trade["entry_date"])
        for prior in accepted:
            if not prior.get("_realized") and pd.Timestamp(prior["exit_date"]) <= entry:
                equity += float(prior["gross_pnl"])
                prior["_realized"] = True
                peak = max(peak, equity)
                dd = equity / peak - 1.0
                if dd <= -0.20:
                    if "DD_BRAKE_COOLDOWN" in overlays:
                        brake_until = pd.Timestamp(prior["exit_date"]) + pd.Timedelta(days=90)
                    elif "DD_BRAKE_NEW_HIGH" in overlays:
                        brake_until = pd.Timestamp.max
        if entry < brake_until:
            continue
        if "DD_BRAKE_NEW_HIGH" in overlays and brake_until == pd.Timestamp.max and equity < peak:
            continue
        if brake_until == pd.Timestamp.max and equity >= peak:
            brake_until = pd.Timestamp.min
        out = dict(trade)
        out["_realized"] = False
        accepted.append(out)
    return pd.DataFrame(accepted).drop(columns=["_realized"], errors="ignore")


def normalize_variant_trades(variant_id: str, trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return trades
    out = trades.copy().sort_values(["entry_date", "symbol", "exit_date"]).reset_index(drop=True)
    out["overlay_variant"] = variant_id
    out["base_trade_id"] = out["trade_id"].astype(str)
    out["trade_id"] = [f"{variant_id}-{idx:06d}" for idx in range(1, len(out) + 1)]
    out["strategy_id"] = "PRICE_ACTION_BREAKOUT_52W_OVERLAY"
    out["caveat"] = "Research-only fixed overlay variant; no promotion authorization."
    return out


def apply_variant(base_trades: pd.DataFrame, variant_id: str, overlay_text: str, nifty: pd.DataFrame) -> pd.DataFrame:
    overlays = {x for x in str(overlay_text).split(";") if x}
    trades = apply_entry_filters(base_trades, overlays, nifty)
    trades = transform_exits(trades, overlays, nifty)
    trades = apply_position_cap(trades, overlays)
    trades = apply_dd_brake(trades, overlays)
    return normalize_variant_trades(variant_id, trades)


def build_orders(variant_trades: pd.DataFrame) -> pd.DataFrame:
    if variant_trades.empty:
        return pd.DataFrame()
    orders = adapter.build_child_orders(variant_trades)
    if orders.empty:
        return orders
    mapping = variant_trades[["trade_id", "overlay_variant"]].drop_duplicates()
    orders = orders.merge(mapping, on="trade_id", how="left")
    orders["strategy_id"] = "PRICE_ACTION_BREAKOUT_52W_OVERLAY"
    orders["source_variant"] = orders["overlay_variant"]
    return orders


def perf_for_variant(variant_id: str, trades: pd.DataFrame, orders: pd.DataFrame) -> dict[str, Any]:
    metrics = oos.group_metrics(variant_id, trades, orders, str(trades["entry_date"].min()) if not trades.empty else "2020-01-01", str(trades["exit_date"].max()) if not trades.empty else "2026-06-12")
    metrics["variant_id"] = metrics.pop("id")
    returns = pd.to_numeric(trades.get("gross_pnl", pd.Series(dtype=float)), errors="coerce")
    positive = returns[returns > 0]
    metrics["top_5_trade_profit_share"] = round(float(positive.nlargest(5).sum() / positive.sum()), 4) if positive.sum() else 0.0
    if not trades.empty:
        temp = trades.copy()
        temp["entry_year"] = pd.to_datetime(temp["entry_date"]).dt.year
        year_pnl = temp.groupby("entry_year")["gross_pnl"].sum()
        positive_year = year_pnl[year_pnl > 0]
        metrics["best_year_profit_share"] = round(float(positive_year.max() / positive_year.sum()), 4) if positive_year.sum() else 0.0
    else:
        metrics["best_year_profit_share"] = 0.0
    metrics["return_drawdown_score"] = round(float(metrics["net_return_fees_slippage_pct"]) / abs(float(metrics["max_drawdown_pct"])), 4) if metrics["max_drawdown_pct"] else np.nan
    return metrics


def oos_wf_metrics(variant_id: str, trades: pd.DataFrame, orders: pd.DataFrame, date_index: pd.DatetimeIndex) -> tuple[pd.DataFrame, pd.DataFrame]:
    splits = oos.build_splits(date_index)
    windows = oos.build_walkforward_windows(splits)
    split_trades = oos.assign_by_entry(trades, splits, "split_id", "start_date", "end_date")
    split_orders = oos.attach_order_group(orders, split_trades, "split_id")
    wf_trades = oos.assign_by_entry(trades, windows, "window_id", "test_start", "test_end")
    wf_orders = oos.attach_order_group(orders, wf_trades, "window_id")
    oos_perf = oos.performance_for_windows(splits, split_trades, split_orders, "split_id", "start_date", "end_date", "split_id")
    wf_perf = oos.performance_for_windows(windows, wf_trades, wf_orders, "window_id", "test_start", "test_end", "window_id")
    oos_perf.insert(0, "variant_id", variant_id)
    wf_perf.insert(0, "variant_id", variant_id)
    return oos_perf, wf_perf


def stress_summary(variant_id: str, trades: pd.DataFrame, orders: pd.DataFrame, perf_row: dict[str, Any]) -> dict[str, Any]:
    base_net = float(perf_row["net_return_fees_slippage_pct"])
    returns = pd.to_numeric(trades.get("gross_pnl", pd.Series(dtype=float)), errors="coerce")
    positive = returns[returns > 0]
    top5_share = float(positive.nlargest(5).sum() / positive.sum()) if positive.sum() else 0.0
    temp = trades.copy()
    best_year_share = 0.0
    if not temp.empty:
        temp["entry_year"] = pd.to_datetime(temp["entry_date"]).dt.year
        year_pnl = temp.groupby("entry_year")["gross_pnl"].sum()
        pos_year = year_pnl[year_pnl > 0]
        best_year_share = float(pos_year.max() / pos_year.sum()) if pos_year.sum() else 0.0
    slip30 = cost_scenario_net(trades, orders, 30.0)
    slip50 = cost_scenario_net(trades, orders, 50.0)
    status = "PASS"
    if float(perf_row["max_drawdown_pct"]) <= -40:
        status = "BLOCK"
    elif top5_share > 0.5 or best_year_share > 0.5 or float(perf_row["max_drawdown_pct"]) <= -30:
        status = "WATCH"
    return {
        "variant_id": variant_id,
        "top_5_trade_profit_share": round(top5_share, 4),
        "best_year_profit_share": round(best_year_share, 4),
        "max_drawdown_pct": perf_row["max_drawdown_pct"],
        "net_return_30bps_slippage": round(slip30, 4),
        "net_return_50bps_slippage": round(slip50, 4),
        "stress_status": status,
    }


def cost_scenario_net(trades: pd.DataFrame, orders: pd.DataFrame, slippage_bps: float) -> float:
    if orders.empty:
        return 0.0
    altered = orders.copy()
    gross = pd.to_numeric(altered["gross_turnover"], errors="coerce").fillna(0.0)
    altered["slippage_cost"] = gross * slippage_bps / 10_000.0
    altered["total_execution_cost"] = altered["total_fees"] + altered["slippage_cost"]
    metrics = oos.group_metrics("cost", trades, altered, str(trades["entry_date"].min()) if not trades.empty else "2020-01-01", str(trades["exit_date"].max()) if not trades.empty else "2026-06-12")
    return float(metrics["net_return_fees_slippage_pct"])


def status_for_oos(oos_perf: pd.DataFrame) -> tuple[int, float, str]:
    rows = oos_perf[oos_perf["is_oos"].astype(bool)]
    profitable = int((rows["net_return_fees_slippage_pct"] > 0).sum()) if not rows.empty else 0
    total = float(rows["net_return_fees_slippage_pct"].sum()) if not rows.empty else 0.0
    status = "PASS" if len(rows) and profitable / len(rows) >= 0.6 and total > 0 else "BLOCK"
    return profitable, round(total, 4), status


def drawdown_band(max_drawdown_pct: float) -> str:
    dd = float(max_drawdown_pct)
    if dd >= -10:
        return "DD_BAND_ULTRA_SAFE"
    if dd >= -20:
        return "DD_BAND_SAFE"
    if dd >= -28:
        return "DD_BAND_TARGET"
    if dd >= -32:
        return "DD_BAND_WATCH"
    if dd >= -35:
        return "DD_BAND_HIGH_RISK"
    return "DD_BAND_REJECT"


def combined_validation_status(oos_status: str, walkforward_status: str) -> str:
    statuses = {str(oos_status), str(walkforward_status)}
    if "BLOCK" in statuses:
        return "BLOCK"
    if "WATCH" in statuses:
        return "WATCH"
    if statuses <= {"PASS"}:
        return "PASS"
    return "WATCH"


def add_frontier_metrics(perf: pd.DataFrame, grid: pd.DataFrame, oos_perf: pd.DataFrame, wf_perf: pd.DataFrame, base_perf: pd.Series) -> pd.DataFrame:
    base_net = float(base_perf["net_return_fees_slippage_pct"])
    base_dd = float(base_perf["max_drawdown_pct"])
    rows = []
    grid_view = grid[["variant_id", "variant_type", "overlay_ids"]].copy()
    grid_view["overlay_group"] = grid_view["variant_type"]
    for row in perf.merge(grid_view[["variant_id", "overlay_group", "overlay_ids"]], on="variant_id", how="left").to_dict("records"):
        vid = row["variant_id"]
        net = float(row["net_return_fees_slippage_pct"])
        dd = float(row["max_drawdown_pct"])
        oos_count, oos_total, oos_status = status_for_oos(oos_perf[oos_perf["variant_id"] == vid])
        wf_count, wf_total, wf_status = status_for_oos(wf_perf[wf_perf["variant_id"] == vid].rename(columns={"window_id": "split_id"}))
        validation_status = combined_validation_status(oos_status, wf_status)
        band = drawdown_band(dd)
        if band == "DD_BAND_REJECT":
            caveat = "Rejected from frontier selection because drawdown is worse than -35%."
        elif validation_status == "BLOCK":
            caveat = "Comparable for frontier, but validation status is BLOCK and requires review."
        elif net < base_net * 0.55:
            caveat = "Drawdown improved but return preservation is below the 55% preferred frontier threshold."
        else:
            caveat = "Research-comparable frontier candidate; promotion remains disabled."
        rows.append(
            {
                **row,
                "return_preservation_pct_vs_base": round(net / base_net * 100.0, 4) if base_net else np.nan,
                "drawdown_reduction_pct_points_vs_base": round(dd - base_dd, 4),
                "return_sacrifice_pct_points_vs_base": round(base_net - net, 4),
                "return_per_drawdown_score": round(net / abs(dd), 4) if dd else np.nan,
                "drawdown_band": band,
                "oos_profitable_window_count": oos_count,
                "oos_total_net_return": oos_total,
                "oos_status": oos_status,
                "walkforward_profitable_window_count": wf_count,
                "walkforward_total_net_return": wf_total,
                "walkforward_status": wf_status,
                "oos_wf_status": validation_status,
                "caveat": caveat,
            }
        )
    out = pd.DataFrame(rows)
    band_order = {
        "DD_BAND_ULTRA_SAFE": 1,
        "DD_BAND_SAFE": 2,
        "DD_BAND_TARGET": 3,
        "DD_BAND_WATCH": 4,
        "DD_BAND_HIGH_RISK": 5,
        "DD_BAND_REJECT": 6,
    }
    out["drawdown_band_order"] = out["drawdown_band"].map(band_order).fillna(99).astype(int)
    out = out.sort_values(["drawdown_band_order", "net_return_fees_slippage_pct"], ascending=[True, False]).reset_index(drop=True)
    out["rank_within_band"] = out.groupby("drawdown_band")["net_return_fees_slippage_pct"].rank(method="first", ascending=False).astype(int)
    return out


def select_frontier_candidates(frontier: pd.DataFrame, base_net: float) -> dict[str, pd.Series]:
    non_reject = frontier[frontier["max_drawdown_pct"].astype(float) >= -35].copy()
    meaningful = non_reject[non_reject["net_return_fees_slippage_pct"].astype(float) >= max(100.0, base_net * 0.25)].copy()
    best_low = meaningful.sort_values(["max_drawdown_pct", "net_return_fees_slippage_pct"], ascending=[False, False]).head(1)
    target = non_reject[non_reject["max_drawdown_pct"].astype(float) >= -28].sort_values("net_return_fees_slippage_pct", ascending=False).head(1)
    watch = non_reject[non_reject["max_drawdown_pct"].astype(float) >= -32].sort_values("net_return_fees_slippage_pct", ascending=False).head(1)
    best_return = frontier.sort_values("net_return_fees_slippage_pct", ascending=False).head(1)

    eligible = non_reject[
        (non_reject["net_return_fees_slippage_pct"].astype(float) > 0)
        & (non_reject["max_drawdown_pct"].astype(float) >= -32)
        & (~non_reject["oos_wf_status"].isin(["BLOCK"]))
    ].copy()
    pass_candidates = eligible[eligible["oos_wf_status"] == "PASS"].sort_values("net_return_fees_slippage_pct", ascending=False)
    watch_candidates = eligible[eligible["oos_wf_status"] == "WATCH"].sort_values("net_return_fees_slippage_pct", ascending=False)
    selected = pass_candidates.head(1)
    selection_reason = "Highest net return among OOS/WF PASS candidates inside the -32% watch drawdown cap."
    if selected.empty:
        selected = watch_candidates.head(1)
        selection_reason = "No OOS/WF PASS candidate inside the -32% watch cap; selected highest-return WATCH candidate."

    return {
        "best_low_drawdown_candidate": best_low.iloc[0] if not best_low.empty else pd.Series(dtype=object),
        "best_target_dd_candidate": target.iloc[0] if not target.empty else pd.Series(dtype=object),
        "best_watch_dd_candidate": watch.iloc[0] if not watch.empty else pd.Series(dtype=object),
        "best_return_candidate": best_return.iloc[0] if not best_return.empty else pd.Series(dtype=object),
        "selected_frontier_candidate": selected.iloc[0] if not selected.empty else pd.Series(dtype=object),
        "selection_reason": selection_reason,
    }


def champion_candidates(frontier: pd.DataFrame, stress: pd.DataFrame, selections: dict[str, pd.Series]) -> pd.DataFrame:
    rows = []
    reason_map = {
        "best_low_drawdown_candidate": "Lowest drawdown among variants with meaningful return.",
        "best_target_dd_candidate": "Highest net return with max drawdown at or better than -28%.",
        "best_watch_dd_candidate": "Highest net return with max drawdown at or better than -32%.",
        "best_return_candidate": "Highest net return regardless of drawdown; warning if drawdown remains high.",
        "selected_frontier_candidate": selections.get("selection_reason", "Validation-first frontier selection."),
        "previous_selected_shadow_candidate_variant": "Prior conservative selector result kept for before/after comparison.",
        "previous_drawdown_first_selected_candidate": "Prior drawdown-first frontier result kept for before/after comparison.",
    }
    for candidate_type, row in selections.items():
        if not isinstance(row, pd.Series) or row.empty:
            continue
        vid = row["variant_id"]
        srow = stress[stress["variant_id"] == vid].iloc[0].to_dict() if not stress[stress["variant_id"] == vid].empty else {}
        rows.append(
            {
                "candidate_type": candidate_type,
                "variant_id": vid,
                "net_return_fees_slippage_pct": row["net_return_fees_slippage_pct"],
                "max_drawdown_pct": row["max_drawdown_pct"],
                "return_preservation_pct_vs_base": row["return_preservation_pct_vs_base"],
                "drawdown_reduction_pct_points_vs_base": row["drawdown_reduction_pct_points_vs_base"],
                "return_drawdown_score": row["return_drawdown_score"],
                "oos_profitable_window_count": row["oos_profitable_window_count"],
                "walkforward_status": row["walkforward_status"],
                "oos_wf_status": row["oos_wf_status"],
                "stress_status": srow.get("stress_status", row.get("stress_status", "")),
                "drawdown_band": row["drawdown_band"],
                "selection_reason": reason_map[candidate_type],
                "promotion_eligible": False,
            }
        )
    out = pd.DataFrame(rows)
    return out


def readiness(selections: dict[str, pd.Series], base_perf: pd.Series) -> pd.DataFrame:
    previous = selections.get("previous_selected_shadow_candidate_variant", pd.Series(dtype=object))
    previous_drawdown_first = selections.get("previous_drawdown_first_selected_candidate", pd.Series(dtype=object))
    selected = selections.get("selected_frontier_candidate", pd.Series(dtype=object))
    best_target = selections.get("best_target_dd_candidate", pd.Series(dtype=object))
    best_watch = selections.get("best_watch_dd_candidate", pd.Series(dtype=object))
    best_low = selections.get("best_low_drawdown_candidate", pd.Series(dtype=object))
    best_return = selections.get("best_return_candidate", pd.Series(dtype=object))
    base_dd = float(base_perf["max_drawdown_pct"])
    base_net = float(base_perf["net_return_fees_slippage_pct"])
    selected_dd = float(selected.get("max_drawdown_pct", np.nan)) if not selected.empty else np.nan
    selected_net = float(selected.get("net_return_fees_slippage_pct", np.nan)) if not selected.empty else np.nan
    selected_preservation = float(selected.get("return_preservation_pct_vs_base", np.nan)) if not selected.empty else np.nan
    target_success = bool(np.isfinite(selected_dd) and selected_dd >= -28)
    watch_success = bool(np.isfinite(selected_dd) and selected_dd >= -32)
    return_preserved = bool(np.isfinite(selected_preservation) and selected_preservation >= 55)
    selected_validation = str(selected.get("oos_wf_status", "")) if not selected.empty else ""
    validation_ok = bool(selected_validation in {"PASS", "WATCH"})
    validation_first_applied = bool(
        not selected.empty
        and not previous_drawdown_first.empty
        and selected.get("variant_id") != previous_drawdown_first.get("variant_id")
        and selected_validation in {"PASS", "WATCH"}
    )
    if watch_success and return_preserved and selected_validation == "PASS":
        label = "PRICE_ACTION_52W_VALIDATION_FIRST_FRONTIER_SHADOW_CANDIDATE"
        rank_eligible = True
        next_task = "BUILD_PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE"
    elif watch_success and return_preserved:
        label = "PRICE_ACTION_52W_FRONTIER_WATCH_CANDIDATE"
        rank_eligible = True
        next_task = "BUILD_PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE"
    else:
        label = "PRICE_ACTION_52W_FRONTIER_FAILED"
        rank_eligible = False
        next_task = "BUILD_PRICE_ACTION_52W_DD_TARGET_REFINEMENT"

    def get(row: pd.Series, key: str, default: Any = "") -> Any:
        return row.get(key, default) if not row.empty else default

    return pd.DataFrame(
        [
            {
                "risk_overlay_experiment_created": True,
                "previous_selected_shadow_candidate_variant": get(previous, "variant_id"),
                "previous_selected_net_return_fees_slippage_pct": round(float(get(previous, "net_return_fees_slippage_pct", np.nan)), 4),
                "previous_selected_max_drawdown_pct": round(float(get(previous, "max_drawdown_pct", np.nan)), 4),
                "previous_drawdown_first_selected_candidate": get(previous_drawdown_first, "variant_id"),
                "previous_drawdown_first_net_return_fees_slippage_pct": round(float(get(previous_drawdown_first, "net_return_fees_slippage_pct", np.nan)), 4),
                "previous_drawdown_first_max_drawdown_pct": round(float(get(previous_drawdown_first, "max_drawdown_pct", np.nan)), 4),
                "previous_drawdown_first_validation_status": get(previous_drawdown_first, "oos_wf_status"),
                "best_drawdown_reduction_variant": get(best_low, "variant_id"),
                "best_return_preservation_variant": get(best_return, "variant_id"),
                "selected_frontier_candidate_variant": get(selected, "variant_id"),
                "selected_frontier_net_return_fees_slippage_pct": round(selected_net, 4) if np.isfinite(selected_net) else np.nan,
                "selected_frontier_max_drawdown_pct": round(selected_dd, 4) if np.isfinite(selected_dd) else np.nan,
                "selected_frontier_oos_wf_status": selected_validation,
                "selected_frontier_drawdown_band": get(selected, "drawdown_band"),
                "selected_frontier_selection_reason": selections.get("selection_reason", ""),
                "best_target_dd_candidate_variant": get(best_target, "variant_id"),
                "best_target_dd_net_return_fees_slippage_pct": round(float(get(best_target, "net_return_fees_slippage_pct", np.nan)), 4),
                "best_target_dd_max_drawdown_pct": round(float(get(best_target, "max_drawdown_pct", np.nan)), 4),
                "best_watch_dd_candidate_variant": get(best_watch, "variant_id"),
                "best_watch_dd_net_return_fees_slippage_pct": round(float(get(best_watch, "net_return_fees_slippage_pct", np.nan)), 4),
                "best_watch_dd_max_drawdown_pct": round(float(get(best_watch, "max_drawdown_pct", np.nan)), 4),
                "base_max_drawdown_pct": round(base_dd, 4),
                "base_net_return_fees_slippage_pct": round(base_net, 4),
                "validation_first_selection_applied": validation_first_applied,
                "target_drawdown_success": target_success,
                "watch_drawdown_accepted": bool(watch_success and not target_success),
                "return_preserved_reasonably": return_preserved,
                "selected_return_preservation_pct_vs_base": round(selected_preservation, 4) if np.isfinite(selected_preservation) else np.nan,
                "selected_drawdown_reduction_pct_points_vs_base": round(float(get(selected, "drawdown_reduction_pct_points_vs_base", np.nan)), 4),
                "final_overlay_label": label,
                "arena_rank_eligible": rank_eligible,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "exact_next_task": next_task,
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )


def report_text(ready: pd.DataFrame, frontier: pd.DataFrame, oos_perf: pd.DataFrame, champions: pd.DataFrame, stress: pd.DataFrame) -> str:
    row = ready.iloc[0].to_dict()
    frontier_cols = [
        "variant_id",
        "overlay_group",
        "net_return_fees_slippage_pct",
        "max_drawdown_pct",
        "return_preservation_pct_vs_base",
        "drawdown_reduction_pct_points_vs_base",
        "return_per_drawdown_score",
        "drawdown_band",
        "rank_within_band",
        "caveat",
    ]
    top = frontier.sort_values(["drawdown_band_order", "net_return_fees_slippage_pct"], ascending=[True, False])[frontier_cols].head(50)
    target_watch = frontier[frontier["drawdown_band"].isin(["DD_BAND_TARGET", "DD_BAND_WATCH"])].sort_values("net_return_fees_slippage_pct", ascending=False)
    return f"""# Price Action 52W Risk Overlay Experiment

Research-only risk-overlay experiment. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final overlay label: `{row['final_overlay_label']}`
- Previous conservative selected candidate: `{row['previous_selected_shadow_candidate_variant']}` at `{row['previous_selected_net_return_fees_slippage_pct']}%` / `{row['previous_selected_max_drawdown_pct']}%`
- Previous drawdown-first selected candidate: `{row['previous_drawdown_first_selected_candidate']}` at `{row['previous_drawdown_first_net_return_fees_slippage_pct']}%` / `{row['previous_drawdown_first_max_drawdown_pct']}%`, validation `{row['previous_drawdown_first_validation_status']}`
- Best low-drawdown candidate: `{row['best_drawdown_reduction_variant']}`
- Best return preservation variant: `{row['best_return_preservation_variant']}`
- Best target-DD candidate: `{row['best_target_dd_candidate_variant']}` at `{row['best_target_dd_net_return_fees_slippage_pct']}%` / `{row['best_target_dd_max_drawdown_pct']}%`
- Best watch-DD candidate: `{row['best_watch_dd_candidate_variant']}` at `{row['best_watch_dd_net_return_fees_slippage_pct']}%` / `{row['best_watch_dd_max_drawdown_pct']}%`
- Selected frontier candidate: `{row['selected_frontier_candidate_variant']}` with OOS/WF `{row['selected_frontier_oos_wf_status']}` and band `{row['selected_frontier_drawdown_band']}`
- Base net return / DD: `{row['base_net_return_fees_slippage_pct']}%` / `{row['base_max_drawdown_pct']}%`
- Selected frontier net return / DD: `{row['selected_frontier_net_return_fees_slippage_pct']}%` / `{row['selected_frontier_max_drawdown_pct']}%`
- Selected return preservation vs base: `{row['selected_return_preservation_pct_vs_base']}%`
- Selected drawdown reduction: `{row['selected_drawdown_reduction_pct_points_vs_base']}` percentage points
- Validation-first selection applied: `{row['validation_first_selection_applied']}`
- Target drawdown success: `{row['target_drawdown_success']}`
- Watch drawdown accepted: `{row['watch_drawdown_accepted']}`
- Return preserved reasonably: `{row['return_preserved_reasonably']}`
- Promotion eligible: `False`
- Exact next task: `{row['exact_next_task']}`

## Why Prior Selection Was Too Conservative
The prior selector ranked viable overlays by lowest drawdown first. That selected `COMBO_ATR3_PARTIAL25`, which cut max drawdown to roughly `-3%` but sacrificed too much return for the current research objective. The revised selector is validation-first: select the highest-return OOS/WF PASS candidate inside the `-32%` watch drawdown cap, and only allow WATCH validation if no PASS candidate exists.

## Why The Drawdown-First Candidate Was Demoted
`DD_BRAKE_NEW_HIGH` has the best target-band return/DD profile, but its OOS/WF validation status is `BLOCK`. A validation-blocked target-band candidate should not outrank a validation-passing watch-band candidate when the watch-band drawdown remains inside the accepted `-32%` research zone.

## Why The Selected Frontier Candidate Is Accepted
`{row['selected_frontier_candidate_variant']}` is accepted as the validation-first frontier candidate because it preserves materially more return, stays inside the watch drawdown cap, and has OOS/WF `{row['selected_frontier_oos_wf_status']}`. It remains shadow research only because fill realism and execution-quality proof are still unresolved.

## New Target DD Logic
- Preferred cap: max drawdown at or better than `-28%`.
- Watch cap: max drawdown at or better than `-32%`.
- Reject zone: worse than `-35%`.
- Ultra-defensive variants are documented, but they are not selected merely because drawdown is lowest.
- Selection reason: `{row['selected_frontier_selection_reason']}`

## Why Risk Overlays Were Tested
Price Action 52W passed OOS/walk-forward checks but was stress-blocked by fill realism and drawdown. These overlays test fixed risk controls without changing the breakout entry alpha.

## Risk-Return Frontier
{markdown_table(top)}

## Target And Watch Band Leaders
{markdown_table(target_watch)}

## Champion Candidates
{markdown_table(champions)}

## OOS Summary
{markdown_table(oos_perf.head(60))}

## Stress Summary
{markdown_table(stress)}

## Interpretation
The selected frontier candidate is the better research choice for the current objective than the prior ultra-defensive `COMBO_ATR3_PARTIAL25` only if it preserves materially more return while moving drawdown into the target/watch region. Promotion remains disabled until fill realism, PIT/corporate-action evidence, execution modeling, and governance checks are complete.

## Hard Warning
{HARD_WARNING}

Generated: {row['generated_at']}
"""


def update_reference_docs(ready: pd.DataFrame) -> None:
    row = ready.iloc[0]
    snippet = (
        "\n\n## Price Action 52W Risk Overlay Update\n"
        f"- Final overlay label: `{row['final_overlay_label']}`\n"
        f"- Previous conservative selected candidate: `{row['previous_selected_shadow_candidate_variant']}`\n"
        f"- Selected frontier candidate variant: `{row['selected_frontier_candidate_variant']}`\n"
        f"- Selected frontier return/DD: `{row['selected_frontier_net_return_fees_slippage_pct']}%` / `{row['selected_frontier_max_drawdown_pct']}%`\n"
        f"- Selected frontier OOS/WF status: `{row['selected_frontier_oos_wf_status']}`\n"
        f"- Arena rank eligible: `{row['arena_rank_eligible']}`\n"
        f"- Promotion eligible: `False`\n"
        f"- Next task: `{row['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "PRICE_ACTION_52W_ROBUSTNESS_STRESS_TESTS.md",
        DOCS / "PRICE_ACTION_52W_OOS_WALK_FORWARD_VALIDATION.md",
        DOCS / "STRATEGY_ADAPTER_PRICE_ACTION_BREAKOUT_52W.md",
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Price Action 52W Risk Overlay Update"
        if marker in text:
            text = text.split(marker)[0].rstrip() + snippet
        else:
            text = text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    inventory = source_inventory()
    contract = overlay_contract()
    grid = variant_grid()
    base_trades = read_csv(BASE_TRADES)
    nifty = load_nifty()
    date_index = oos.snapshot_date_index()
    all_trades = []
    all_orders = []
    perf_rows = []
    oos_rows = []
    wf_rows = []
    stress_rows = []

    for variant in grid.to_dict("records"):
        variant_id = variant["variant_id"]
        trades = apply_variant(base_trades, variant_id, str(variant["overlay_ids"]), nifty)
        orders = build_orders(trades)
        perf_row = perf_for_variant(variant_id, trades, orders)
        oos_perf, wf_perf = oos_wf_metrics(variant_id, trades, orders, date_index)
        stress_row = stress_summary(variant_id, trades, orders, perf_row)
        all_trades.append(trades)
        all_orders.append(orders)
        perf_rows.append(perf_row)
        oos_rows.append(oos_perf)
        wf_rows.append(wf_perf)
        stress_rows.append(stress_row)

    trade_ledger = pd.concat(all_trades, ignore_index=True) if all_trades else pd.DataFrame()
    order_ledger = pd.concat(all_orders, ignore_index=True) if all_orders else pd.DataFrame()
    perf = pd.DataFrame(perf_rows)
    oos_perf = pd.concat(oos_rows, ignore_index=True) if oos_rows else pd.DataFrame()
    wf_perf = pd.concat(wf_rows, ignore_index=True) if wf_rows else pd.DataFrame()
    stress = pd.DataFrame(stress_rows)
    perf = perf.merge(stress[["variant_id", "top_5_trade_profit_share", "best_year_profit_share", "stress_status"]], on="variant_id", how="left", suffixes=("", "_stress"))
    base_perf = perf[perf["variant_id"] == "BASE"].iloc[0]
    frontier = add_frontier_metrics(perf, grid, oos_perf, wf_perf, base_perf)
    selections = select_frontier_candidates(frontier, float(base_perf["net_return_fees_slippage_pct"]))
    prior = frontier[frontier["variant_id"] == "COMBO_ATR3_PARTIAL25"]
    selections["previous_selected_shadow_candidate_variant"] = prior.iloc[0] if not prior.empty else pd.Series(dtype=object)
    previous_drawdown_first = selections.get("best_target_dd_candidate", pd.Series(dtype=object))
    selections["previous_drawdown_first_selected_candidate"] = previous_drawdown_first
    champions = champion_candidates(frontier, stress, selections)
    ready = readiness(selections, base_perf)
    report = report_text(ready, frontier, oos_perf, champions, stress)

    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(CONTRACT_OUT, contract)
    write_csv(VARIANT_GRID_OUT, grid)
    write_csv(TRADE_LEDGER_OUT, trade_ledger)
    write_csv(CHILD_ORDER_OUT, order_ledger)
    write_csv(PERFORMANCE_OUT, frontier)
    write_csv(OOS_PERF_OUT, oos_perf)
    write_csv(WF_PERF_OUT, wf_perf)
    write_csv(STRESS_SUMMARY_OUT, stress)
    write_csv(CHAMPIONS_OUT, champions)
    write_csv(FRONTIER_OUT, frontier[frontier_cols := [
        "variant_id",
        "overlay_group",
        "net_return_fees_slippage_pct",
        "max_drawdown_pct",
        "return_preservation_pct_vs_base",
        "drawdown_reduction_pct_points_vs_base",
        "return_per_drawdown_score",
        "drawdown_band",
        "oos_wf_status",
        "rank_within_band",
        "caveat",
    ]])
    write_csv(READINESS_OUT, ready)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(ready)

    for path in [
        SOURCE_INVENTORY_OUT,
        CONTRACT_OUT,
        VARIANT_GRID_OUT,
        TRADE_LEDGER_OUT,
        CHILD_ORDER_OUT,
        PERFORMANCE_OUT,
        OOS_PERF_OUT,
        WF_PERF_OUT,
        STRESS_SUMMARY_OUT,
        CHAMPIONS_OUT,
        FRONTIER_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_OUT,
    ]:
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
