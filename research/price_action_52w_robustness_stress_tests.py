"""Robustness stress tests for Price Action Breakout 52W.

Research-only stress layer. Uses the existing fixed-rule Price Action 52W trade
ledger and child-order ledger, applies non-optimizing stress scenarios, and
writes local reports only.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import strategy_adapter_price_action_breakout_52w as adapter
import price_action_52w_oos_walkforward_validation as oos


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_stress"
DOCS = ROOT / "docs" / "strategy_dossiers"
DOC_OUT = DOCS / "PRICE_ACTION_52W_ROBUSTNESS_STRESS_TESTS.md"

ADAPTER_SCRIPT = ROOT / "research" / "strategy_adapter_price_action_breakout_52w.py"
OOS_SCRIPT = ROOT / "research" / "price_action_52w_oos_walkforward_validation.py"
ADAPTER_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w"
VALIDATION_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_validation"
TRADE_LEDGER = ADAPTER_DIR / "price_action_52w_trade_ledger.csv"
CHILD_ORDER_LEDGER = ADAPTER_DIR / "price_action_52w_child_order_ledger.csv"
PERFORMANCE_SUMMARY = ADAPTER_DIR / "price_action_52w_performance_summary.csv"
ARENA_ROW = ADAPTER_DIR / "price_action_52w_arena_candidate_row.csv"
OOS_READINESS = VALIDATION_DIR / "price_action_52w_oos_readiness.csv"
OOS_PERFORMANCE = VALIDATION_DIR / "price_action_52w_oos_performance_by_split.csv"
WF_PERFORMANCE = VALIDATION_DIR / "price_action_52w_walkforward_performance.csv"
OOS_FLAGS = VALIDATION_DIR / "price_action_52w_robustness_flags.csv"
SNAPSHOT_CACHE = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
CHILD_ORDER_CONTRACT = REPORTS / "execution_cost_ledger" / "child_order_schema_contract.csv"
UNIVERSAL_LEDGER = ROOT / "research" / "universal_child_order_execution_ledger.py"

SOURCE_INVENTORY_OUT = OUT_DIR / "price_action_52w_stress_source_inventory.csv"
STRESS_CONTRACT_OUT = OUT_DIR / "price_action_52w_stress_contract.csv"
TOP_TRADE_REMOVAL_OUT = OUT_DIR / "price_action_52w_top_trade_removal_stress.csv"
TOP_YEAR_REMOVAL_OUT = OUT_DIR / "price_action_52w_top_year_removal_stress.csv"
COST_SENSITIVITY_OUT = OUT_DIR / "price_action_52w_cost_sensitivity_stress.csv"
SLIPPAGE_SENSITIVITY_OUT = OUT_DIR / "price_action_52w_slippage_sensitivity_stress.csv"
FILL_TIMING_OUT = OUT_DIR / "price_action_52w_fill_timing_stress.csv"
SYMBOL_CONCENTRATION_OUT = OUT_DIR / "price_action_52w_symbol_concentration_stress.csv"
DRAWDOWN_SUMMARY_OUT = OUT_DIR / "price_action_52w_drawdown_stress_summary.csv"
SCORECARD_OUT = OUT_DIR / "price_action_52w_robustness_scorecard.csv"
READINESS_OUT = OUT_DIR / "price_action_52w_stress_readiness.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_robustness_stress_report.md"

START_CAPITAL = adapter.START_CAPITAL
STRATEGY_ID = adapter.STRATEGY_ID
HARD_WARNING = adapter.HARD_WARNING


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


def markdown_table(df: pd.DataFrame, max_rows: int = 80) -> str:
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
        ("trade_ledger", TRADE_LEDGER, "csv"),
        ("child_order_ledger", CHILD_ORDER_LEDGER, "csv"),
        ("performance_summary", PERFORMANCE_SUMMARY, "csv"),
        ("arena_candidate_row", ARENA_ROW, "csv"),
        ("oos_readiness", OOS_READINESS, "csv"),
        ("oos_performance", OOS_PERFORMANCE, "csv"),
        ("walkforward_performance", WF_PERFORMANCE, "csv"),
        ("oos_robustness_flags", OOS_FLAGS, "csv"),
        ("snapshot_data_cache", SNAPSHOT_CACHE, "folder"),
        ("child_order_schema_contract", CHILD_ORDER_CONTRACT, "csv"),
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


def stress_contract() -> pd.DataFrame:
    rows = [
        ("TOP_TRADE_REMOVAL", "concentration", "Remove top 1/3/5/10 winning trades by gross PnL.", "1,3,5,10", False, "Tests dependence on lucky trades.", "PASS positive after top 5; WATCH positive with heavy collapse; BLOCK if negative."),
        ("TOP_YEAR_REMOVAL", "concentration", "Remove best calendar year and each individual year.", "calendar years", False, "Tests year concentration.", "PASS if remaining return positive and multiple years profitable; WATCH if concentrated; BLOCK if negative."),
        ("COST_SENSITIVITY", "cost", "Baseline, double verified fees, and higher slippage scenarios.", "10/20/30/50 bps; double fees", False, "Tests friction sensitivity.", "PASS if still positive at 50 bps; WATCH if edge shrinks; BLOCK if killed."),
        ("SLIPPAGE_SENSITIVITY", "slippage", "Reprice slippage assumption only.", "10/20/30/50 bps", False, "Separates assumption-only slippage risk.", "PASS if 50 bps stays positive."),
        ("FILL_TIMING", "execution realism", "Existing close, same-date open, one-bar delayed close, worse-of open/close proxy.", "fixed fill variants", False, "Tests conservative fill timing.", "PASS if all available variants positive; WATCH if materially degraded; BLOCK if missing/negative."),
        ("SYMBOL_CONCENTRATION", "concentration", "Remove top 1/3/5 symbols by gross PnL.", "1,3,5 symbols", False, "Tests symbol dependence.", "PASS positive after top symbol; WATCH if heavily concentrated; BLOCK if one symbol carries."),
        ("DRAWDOWN_STRESS", "risk", "Summarize original, OOS, and stress drawdowns against -35/-40/-45 bands.", "drawdown bands", False, "Tests loss tolerance.", "PASS better than -30; WATCH -30 to -40; BLOCK worse than -40."),
    ]
    return pd.DataFrame(rows, columns=["stress_name", "stress_type", "exact_method", "parameters", "tunable", "purpose", "pass_watch_block_logic"])


def orders_for_trades(orders: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    if orders.empty or trades.empty:
        return pd.DataFrame()
    return orders[orders["trade_id"].isin(trades["trade_id"])].copy()


def metric_row(label: str, trades: pd.DataFrame, orders: pd.DataFrame, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    if trades.empty:
        start = start or ""
        end = end or ""
    else:
        start = start or str(pd.to_datetime(trades["entry_date"]).min().date())
        end = end or str(pd.to_datetime(trades["exit_date"]).max().date())
    row = oos.group_metrics(label, trades, orders, start or "2020-01-01", end or "2026-06-12")
    row.pop("id", None)
    return row


def scenario_status(net_return: float, baseline_net: float, pass_if_positive: bool = True) -> str:
    if net_return <= 0:
        return "BLOCK"
    drop = baseline_net - net_return
    if pass_if_positive and drop <= max(0.6 * abs(baseline_net), 100.0):
        return "PASS"
    return "WATCH"


def top_trade_removal(trades: pd.DataFrame, orders: pd.DataFrame, baseline_net: float) -> pd.DataFrame:
    winners = trades[pd.to_numeric(trades["gross_pnl"], errors="coerce") > 0].sort_values("gross_pnl", ascending=False)
    rows = []
    for n in [1, 3, 5, 10]:
        if len(winners) < n:
            continue
        removed_ids = set(winners.head(n)["trade_id"])
        remaining = trades[~trades["trade_id"].isin(removed_ids)].copy()
        remaining_orders = orders_for_trades(orders, remaining)
        metrics = metric_row(f"REMOVE_TOP_{n}_TRADES", remaining, remaining_orders)
        net = float(metrics["net_return_fees_slippage_pct"])
        rows.append(
            {
                "stress_case": f"REMOVE_TOP_{n}_WINNING_TRADES",
                "removed_trade_count": n,
                "net_return_fees_slippage_pct_after_removal": round(net, 4),
                "return_drop_pct_points": round(baseline_net - net, 4),
                "CAGR": metrics["CAGR"],
                "max_drawdown_pct": metrics["max_drawdown_pct"],
                "trade_count_remaining": metrics["trade_count"],
                "status": scenario_status(net, baseline_net),
            }
        )
    return pd.DataFrame(rows)


def top_year_removal(trades: pd.DataFrame, orders: pd.DataFrame, baseline_net: float) -> pd.DataFrame:
    work = trades.copy()
    work["entry_year"] = pd.to_datetime(work["entry_date"]).dt.year
    yearly = work.groupby("entry_year")["gross_pnl"].sum().sort_values(ascending=False)
    rows = []
    remove_years = []
    if not yearly.empty:
        remove_years.append(("REMOVE_BEST_YEAR", int(yearly.index[0])))
    remove_years.extend((f"REMOVE_{year}", int(year)) for year in sorted(work["entry_year"].unique()))
    seen: set[tuple[str, int]] = set()
    for label, year in remove_years:
        if (label, year) in seen:
            continue
        seen.add((label, year))
        remaining = work[work["entry_year"] != year].drop(columns=["entry_year"]).copy()
        remaining_orders = orders_for_trades(orders, remaining)
        metrics = metric_row(label, remaining, remaining_orders)
        net = float(metrics["net_return_fees_slippage_pct"])
        remaining_years = work[~work["entry_year"].eq(year)].copy()
        profitable_years = int((remaining_years.groupby("entry_year")["gross_pnl"].sum() > 0).sum()) if not remaining_years.empty else 0
        rows.append(
            {
                "stress_case": label,
                "removed_year": year,
                "net_return_after_removing_year": round(net, 4),
                "return_drop_pct_points": round(baseline_net - net, 4),
                "max_drawdown_pct": metrics["max_drawdown_pct"],
                "remaining_profitable_years": profitable_years,
                "status": scenario_status(net, baseline_net),
            }
        )
    return pd.DataFrame(rows)


def scenario_cost_metrics(label: str, trades: pd.DataFrame, orders: pd.DataFrame, slippage_bps: float, fee_multiplier: float = 1.0) -> dict[str, Any]:
    altered = orders.copy()
    gross = pd.to_numeric(altered["gross_turnover"], errors="coerce").fillna(0.0)
    altered["total_fees"] = pd.to_numeric(altered["total_fees"], errors="coerce").fillna(0.0) * fee_multiplier
    altered["slippage_bps"] = slippage_bps
    altered["slippage_cost"] = gross * slippage_bps / 10_000.0
    altered["total_execution_cost"] = altered["total_fees"] + altered["slippage_cost"]
    metrics = metric_row(label, trades, altered)
    metrics["stress_case"] = label
    metrics["slippage_bps"] = slippage_bps
    metrics["fee_multiplier"] = fee_multiplier
    return metrics


def cost_sensitivity(trades: pd.DataFrame, orders: pd.DataFrame, baseline_net: float) -> pd.DataFrame:
    specs = [
        ("BASELINE_FEES_PLUS_10BPS", 10.0, 1.0),
        ("SLIPPAGE_20BPS", 20.0, 1.0),
        ("SLIPPAGE_30BPS", 30.0, 1.0),
        ("SLIPPAGE_50BPS", 50.0, 1.0),
        ("DOUBLE_VERIFIED_FEES_10BPS", 10.0, 2.0),
    ]
    rows = []
    for label, slip, fee_mult in specs:
        metrics = scenario_cost_metrics(label, trades, orders, slip, fee_mult)
        net = float(metrics["net_return_fees_slippage_pct"])
        rows.append(
            {
                "stress_case": label,
                "slippage_bps": slip,
                "fee_multiplier": fee_mult,
                "net_return_pct": round(net, 4),
                "CAGR": metrics["CAGR"],
                "max_drawdown_pct": metrics["max_drawdown_pct"],
                "cost_drag_pct": metrics["cost_drag_pct"],
                "status": scenario_status(net, baseline_net),
            }
        )
    return pd.DataFrame(rows)


def slippage_sensitivity(trades: pd.DataFrame, orders: pd.DataFrame, baseline_net: float) -> pd.DataFrame:
    rows = []
    for slip in [10.0, 20.0, 30.0, 50.0]:
        metrics = scenario_cost_metrics(f"SLIPPAGE_{int(slip)}BPS", trades, orders, slip, 1.0)
        net = float(metrics["net_return_fees_slippage_pct"])
        rows.append(
            {
                "stress_case": f"SLIPPAGE_{int(slip)}BPS",
                "slippage_bps": slip,
                "net_return_pct": round(net, 4),
                "CAGR": metrics["CAGR"],
                "max_drawdown_pct": metrics["max_drawdown_pct"],
                "cost_drag_pct": metrics["cost_drag_pct"],
                "status": "PASS" if net > 0 else "BLOCK",
            }
        )
    return pd.DataFrame(rows)


def load_symbol_ohlcv(symbol: str) -> pd.DataFrame:
    path = SNAPSHOT_CACHE / f"{symbol}.csv"
    df = adapter.normalize_ohlcv(path)
    return df.set_index("Date") if not df.empty else pd.DataFrame()


def next_close(df: pd.DataFrame, date_value: Any) -> float | None:
    if df.empty:
        return None
    date = pd.Timestamp(date_value)
    future = df[df.index > date]
    if future.empty:
        return None
    return float(future.iloc[0]["Close"])


def row_price(df: pd.DataFrame, date_value: Any, field: str) -> float | None:
    if df.empty:
        return None
    date = pd.Timestamp(date_value)
    if date not in df.index or field not in df.columns:
        return None
    return float(df.loc[date, field])


def alternate_fill_trades(trades: pd.DataFrame, mode: str) -> tuple[pd.DataFrame, str]:
    rows = []
    missing = 0
    cache: dict[str, pd.DataFrame] = {}
    for trade in trades.to_dict("records"):
        symbol = str(trade["symbol"])
        cache.setdefault(symbol, load_symbol_ohlcv(symbol))
        df = cache[symbol]
        if mode == "EXISTING_NEXT_CLOSE":
            entry_price = float(trade["entry_price"])
            exit_price = float(trade["exit_price"])
        elif mode == "SAME_DATE_OPEN":
            entry_price = row_price(df, trade["entry_date"], "Open")
            exit_price = row_price(df, trade["exit_date"], "Open")
        elif mode == "ONE_BAR_DELAYED_CLOSE":
            entry_price = next_close(df, trade["entry_date"])
            exit_price = next_close(df, trade["exit_date"])
        elif mode == "WORSE_OF_OPEN_CLOSE":
            entry_open = row_price(df, trade["entry_date"], "Open")
            entry_close = row_price(df, trade["entry_date"], "Close")
            exit_open = row_price(df, trade["exit_date"], "Open")
            exit_close = row_price(df, trade["exit_date"], "Close")
            entry_price = max(entry_open, entry_close) if entry_open is not None and entry_close is not None else None
            exit_price = min(exit_open, exit_close) if exit_open is not None and exit_close is not None else None
        else:
            entry_price = exit_price = None
        if entry_price is None or exit_price is None or entry_price <= 0:
            missing += 1
            continue
        out = dict(trade)
        shares = adapter.TRADE_NOTIONAL / entry_price
        out["entry_price"] = round(entry_price, 4)
        out["exit_price"] = round(exit_price, 4)
        out["shares_or_units"] = round(shares, 6)
        out["gross_pnl"] = round((exit_price - entry_price) * shares, 4)
        out["gross_return_pct"] = round((exit_price / entry_price - 1.0) * 100.0, 4)
        rows.append(out)
    status = "OK" if missing == 0 else "BLOCKED_MISSING_OHLC_FIELDS"
    return pd.DataFrame(rows), status


def fill_timing_stress(trades: pd.DataFrame, baseline_net: float) -> pd.DataFrame:
    rows = []
    for mode in ["EXISTING_NEXT_CLOSE", "SAME_DATE_OPEN", "ONE_BAR_DELAYED_CLOSE", "WORSE_OF_OPEN_CLOSE"]:
        alt_trades, fill_status = alternate_fill_trades(trades, mode)
        alt_orders = adapter.build_child_orders(alt_trades) if not alt_trades.empty else pd.DataFrame()
        metrics = metric_row(mode, alt_trades, alt_orders)
        net = float(metrics["net_return_fees_slippage_pct"])
        status = "BLOCK" if fill_status != "OK" or net <= 0 else scenario_status(net, baseline_net)
        rows.append(
            {
                "stress_case": mode,
                "fill_status": fill_status,
                "net_return_pct": round(net, 4),
                "CAGR": metrics["CAGR"],
                "max_drawdown_pct": metrics["max_drawdown_pct"],
                "trade_count": metrics["trade_count"],
                "status": status,
            }
        )
    return pd.DataFrame(rows)


def symbol_concentration(trades: pd.DataFrame, orders: pd.DataFrame, baseline_net: float) -> pd.DataFrame:
    symbol_pnl = trades.groupby("symbol")["gross_pnl"].sum().sort_values(ascending=False)
    positive = symbol_pnl[symbol_pnl > 0]
    total_positive = float(positive.sum()) if not positive.empty else 0.0
    top5_share = float(positive.head(5).sum() / total_positive) if total_positive else 0.0
    top10_share = float(positive.head(10).sum() / total_positive) if total_positive else 0.0
    rows = [
        {
            "stress_case": "SYMBOL_PROFIT_SHARE",
            "removed_symbol_count": 0,
            "removed_symbols": "",
            "top_5_symbols_profit_share": round(top5_share, 4),
            "top_10_symbols_profit_share": round(top10_share, 4),
            "net_return_after_removal": baseline_net,
            "max_drawdown_pct": read_csv(PERFORMANCE_SUMMARY).get("max_drawdown_pct", pd.Series([np.nan])).iloc[0],
            "status": "WATCH" if top5_share > 0.45 else "PASS",
        }
    ]
    for n in [1, 3, 5]:
        remove_symbols = list(symbol_pnl.head(n).index)
        remaining = trades[~trades["symbol"].isin(remove_symbols)].copy()
        remaining_orders = orders_for_trades(orders, remaining)
        metrics = metric_row(f"REMOVE_TOP_{n}_SYMBOLS", remaining, remaining_orders)
        net = float(metrics["net_return_fees_slippage_pct"])
        rows.append(
            {
                "stress_case": f"REMOVE_TOP_{n}_SYMBOLS_BY_GROSS_PNL",
                "removed_symbol_count": n,
                "removed_symbols": ";".join(map(str, remove_symbols)),
                "top_5_symbols_profit_share": round(top5_share, 4),
                "top_10_symbols_profit_share": round(top10_share, 4),
                "net_return_after_removal": round(net, 4),
                "max_drawdown_pct": metrics["max_drawdown_pct"],
                "status": "BLOCK" if net <= 0 else ("WATCH" if baseline_net - net > 0.5 * baseline_net else "PASS"),
            }
        )
    return pd.DataFrame(rows)


def drawdown_summary(perf: pd.DataFrame, oos_perf: pd.DataFrame, top_trade: pd.DataFrame, cost: pd.DataFrame, fill: pd.DataFrame, symbol: pd.DataFrame) -> pd.DataFrame:
    original_dd = float(pd.to_numeric(perf.get("max_drawdown_pct", pd.Series([np.nan])), errors="coerce").iloc[0])
    oos_dd = float(pd.to_numeric(oos_perf["max_drawdown_pct"], errors="coerce").min()) if not oos_perf.empty else np.nan
    stress_dds = []
    for df in [top_trade, cost, fill, symbol]:
        for col in ["max_drawdown_pct"]:
            if col in df.columns:
                stress_dds.extend(pd.to_numeric(df[col], errors="coerce").dropna().tolist())
    worst_stress = min(stress_dds) if stress_dds else np.nan
    worst = np.nanmin([original_dd, oos_dd, worst_stress])
    status = "PASS" if worst > -30 else ("WATCH" if worst > -40 else "BLOCK")
    return pd.DataFrame(
        [
            {
                "original_max_dd": round(original_dd, 4),
                "oos_worst_window_dd": round(oos_dd, 4),
                "worst_stress_dd": round(worst_stress, 4) if np.isfinite(worst_stress) else np.nan,
                "breaches_minus_35": bool(worst <= -35),
                "breaches_minus_40": bool(worst <= -40),
                "breaches_minus_45": bool(worst <= -45),
                "drawdown_status": status,
                "caveat": "Full adapter drawdown remains a risk even when annual OOS reset-window drawdowns are milder.",
            }
        ]
    )


def aggregate_status(statuses: pd.Series) -> str:
    values = set(statuses.dropna().astype(str))
    if "BLOCK" in values:
        return "BLOCK"
    if "WATCH" in values:
        return "WATCH"
    return "PASS"


def scorecard(
    top_trade: pd.DataFrame,
    top_year: pd.DataFrame,
    cost: pd.DataFrame,
    slippage: pd.DataFrame,
    fill: pd.DataFrame,
    symbol: pd.DataFrame,
    drawdown: pd.DataFrame,
) -> pd.DataFrame:
    rows = [
        ("TOP_TRADE_REMOVAL", aggregate_status(top_trade["status"]), f"Top-5 removal net {top_trade[top_trade['stress_case'].eq('REMOVE_TOP_5_WINNING_TRADES')]['net_return_fees_slippage_pct_after_removal'].iloc[0]:.4f}%", "Tests lucky-trade dependence.", "Review top-trade contribution."),
        ("TOP_YEAR_REMOVAL", aggregate_status(top_year["status"]), f"Best-year removal net {top_year.iloc[0]['net_return_after_removing_year']:.4f}%", "Tests year concentration.", "Validate across more regimes."),
        ("COST_SENSITIVITY", aggregate_status(cost["status"]), f"50 bps slippage net {cost[cost['stress_case'].eq('SLIPPAGE_50BPS')]['net_return_pct'].iloc[0]:.4f}%", "Tests friction risk.", "Keep costs conservative."),
        ("SLIPPAGE_SENSITIVITY", aggregate_status(slippage["status"]), f"50 bps slippage net {slippage[slippage['stress_case'].eq('SLIPPAGE_50BPS')]['net_return_pct'].iloc[0]:.4f}%", "Assumption-only slippage check.", "Retest with liquidity data."),
        ("FILL_TIMING", aggregate_status(fill["status"]), f"Worst fill net {fill['net_return_pct'].min():.4f}%", "Tests fill realism.", "Investigate execution timing."),
        ("SYMBOL_CONCENTRATION", aggregate_status(symbol["status"]), f"Top-5 symbol profit share {symbol.iloc[0]['top_5_symbols_profit_share']:.2%}", "Tests symbol dependence.", "Stress universe/PIT evidence."),
        ("DRAWDOWN", drawdown.iloc[0]["drawdown_status"], f"Worst stress drawdown {drawdown.iloc[0]['worst_stress_dd']}%", "Tests drawdown tolerance.", "Risk overlay required if WATCH/BLOCK."),
    ]
    return pd.DataFrame(rows, columns=["stress_category", "status", "key_metric", "caveat", "action_needed"])


def readiness(score: pd.DataFrame) -> pd.DataFrame:
    statuses = set(score["status"].astype(str))
    if "BLOCK" in statuses:
        label = "PRICE_ACTION_52W_STRESS_BLOCKED"
        rank_eligible = False
        next_task = "BUILD_PRICE_ACTION_52W_RISK_OVERLAY_EXPERIMENT"
    elif "WATCH" in statuses:
        label = "PRICE_ACTION_52W_ROBUSTNESS_WATCH_SHADOW_CANDIDATE"
        rank_eligible = True
        next_task = "RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS"
    else:
        label = "PRICE_ACTION_52W_ROBUST_SHADOW_CHAMPION_CANDIDATE"
        rank_eligible = True
        next_task = "RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS"
    status_map = dict(zip(score["stress_category"], score["status"]))
    return pd.DataFrame(
        [
            {
                "stress_tests_created": True,
                "top_trade_removal_status": status_map.get("TOP_TRADE_REMOVAL", "BLOCK"),
                "top_year_removal_status": status_map.get("TOP_YEAR_REMOVAL", "BLOCK"),
                "cost_sensitivity_status": status_map.get("COST_SENSITIVITY", "BLOCK"),
                "slippage_sensitivity_status": status_map.get("SLIPPAGE_SENSITIVITY", "BLOCK"),
                "fill_timing_status": status_map.get("FILL_TIMING", "BLOCK"),
                "symbol_concentration_status": status_map.get("SYMBOL_CONCENTRATION", "BLOCK"),
                "drawdown_status": status_map.get("DRAWDOWN", "BLOCK"),
                "final_stress_label": label,
                "arena_rank_eligible_after_stress": rank_eligible,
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


def report_text(ready: pd.DataFrame, score: pd.DataFrame, top_trade: pd.DataFrame, top_year: pd.DataFrame, cost: pd.DataFrame, slippage: pd.DataFrame, fill: pd.DataFrame, symbol: pd.DataFrame, drawdown: pd.DataFrame) -> str:
    row = ready.iloc[0].to_dict()
    return f"""# Price Action 52W Robustness Stress Tests

Research-only robustness stress-test task. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final stress label: `{row['final_stress_label']}`
- Arena rank eligible after stress: `{row['arena_rank_eligible_after_stress']}`
- Promotion eligible: `False`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `{row['exact_next_task']}`

## Robustness Scorecard
{markdown_table(score)}

## Top-Trade Removal Stress
{markdown_table(top_trade)}

## Top-Year Removal Stress
{markdown_table(top_year)}

## Cost Sensitivity Stress
{markdown_table(cost)}

## Slippage Sensitivity Stress
{markdown_table(slippage)}

## Fill Timing Stress
{markdown_table(fill)}

## Symbol Concentration Stress
{markdown_table(symbol)}

## Drawdown Stress Summary
{markdown_table(drawdown)}

## Interpretation
Price Action 52W remains a serious shadow research candidate if rank eligibility is retained, but promotion remains disabled. Concentration and drawdown stress results must be resolved before any tiny-paper or production discussion.

## Hard Warning
{HARD_WARNING}

Generated: {row['generated_at']}
"""


def update_reference_docs(ready: pd.DataFrame) -> None:
    row = ready.iloc[0]
    snippet = (
        "\n\n## Price Action 52W Robustness Stress Update\n"
        f"- Final stress label: `{row['final_stress_label']}`\n"
        f"- Arena rank eligible after stress: `{row['arena_rank_eligible_after_stress']}`\n"
        f"- Promotion eligible: `False`\n"
        f"- Next task: `{row['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "PRICE_ACTION_52W_OOS_WALK_FORWARD_VALIDATION.md",
        DOCS / "STRATEGY_ADAPTER_PRICE_ACTION_BREAKOUT_52W.md",
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Price Action 52W Robustness Stress Update"
        if marker in text:
            text = text.split(marker)[0].rstrip() + snippet
        else:
            text = text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    inventory = source_inventory()
    contract = stress_contract()
    trades = read_csv(TRADE_LEDGER)
    orders = read_csv(CHILD_ORDER_LEDGER)
    perf = read_csv(PERFORMANCE_SUMMARY)
    oos_perf = read_csv(OOS_PERFORMANCE)
    baseline_net = float(pd.to_numeric(perf["net_return_fees_slippage_pct"], errors="coerce").iloc[0]) if not perf.empty else 0.0

    top_trade = top_trade_removal(trades, orders, baseline_net)
    top_year = top_year_removal(trades, orders, baseline_net)
    cost = cost_sensitivity(trades, orders, baseline_net)
    slippage = slippage_sensitivity(trades, orders, baseline_net)
    fill = fill_timing_stress(trades, baseline_net)
    symbol = symbol_concentration(trades, orders, baseline_net)
    drawdown = drawdown_summary(perf, oos_perf, top_trade, cost, fill, symbol)
    score = scorecard(top_trade, top_year, cost, slippage, fill, symbol, drawdown)
    ready = readiness(score)
    report = report_text(ready, score, top_trade, top_year, cost, slippage, fill, symbol, drawdown)

    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(STRESS_CONTRACT_OUT, contract)
    write_csv(TOP_TRADE_REMOVAL_OUT, top_trade)
    write_csv(TOP_YEAR_REMOVAL_OUT, top_year)
    write_csv(COST_SENSITIVITY_OUT, cost)
    write_csv(SLIPPAGE_SENSITIVITY_OUT, slippage)
    write_csv(FILL_TIMING_OUT, fill)
    write_csv(SYMBOL_CONCENTRATION_OUT, symbol)
    write_csv(DRAWDOWN_SUMMARY_OUT, drawdown)
    write_csv(SCORECARD_OUT, score)
    write_csv(READINESS_OUT, ready)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(ready)

    for path in [
        SOURCE_INVENTORY_OUT,
        STRESS_CONTRACT_OUT,
        TOP_TRADE_REMOVAL_OUT,
        TOP_YEAR_REMOVAL_OUT,
        COST_SENSITIVITY_OUT,
        SLIPPAGE_SENSITIVITY_OUT,
        FILL_TIMING_OUT,
        SYMBOL_CONCENTRATION_OUT,
        DRAWDOWN_SUMMARY_OUT,
        SCORECARD_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_OUT,
    ]:
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
