"""Supertrend Arena Adapter v2 with role profiling.

Research-only adapter. Uses report-local validated daily OHLCV, fixed
predeclared Supertrend parameters, next-bar fills, verified Zerodha equity
delivery fees, and explicit slippage. No broker-facing path is used.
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
DOCS = ROOT / "docs" / "strategy_dossiers"
OUT_DIR = REPORTS / "strategy_arena" / "supertrend_adapter_v2"
SNAPSHOT = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
EXTENDED = REPORTS / "strategy_arena" / "price_action_breakout_52w_data_upgrade" / "extended_ohlcv"
OLD_SCRIPT = ROOT / "research" / "supertrend_strategy_experiment.py"
OLD_DIR = REPORTS / "supertrend_experiments"
UNIVERSAL_COST = ROOT / "research" / "universal_child_order_execution_ledger.py"
REGISTRY = REPORTS / "strategy_arena" / "strategy_arena_candidate_registry.csv"
RANKINGS = REPORTS / "strategy_arena" / "strategy_arena_baseline_rankings.csv"

SOURCE_OUT = OUT_DIR / "supertrend_v2_source_inventory.csv"
CONTRACT_OUT = OUT_DIR / "supertrend_v2_strategy_contract.csv"
GRID_OUT = OUT_DIR / "supertrend_v2_variant_grid.csv"
TRADE_OUT = OUT_DIR / "supertrend_v2_trade_ledger.csv"
ORDER_OUT = OUT_DIR / "supertrend_v2_child_order_ledger.csv"
PERF_OUT = OUT_DIR / "supertrend_v2_performance_summary.csv"
OOS_OUT = OUT_DIR / "supertrend_v2_oos_performance.csv"
WF_OUT = OUT_DIR / "supertrend_v2_walkforward_summary.csv"
STRESS_OUT = OUT_DIR / "supertrend_v2_stress_summary.csv"
ROLE_OUT = OUT_DIR / "supertrend_v2_role_profile.csv"
READY_OUT = OUT_DIR / "supertrend_v2_arena_readiness.csv"
REPORT_OUT = OUT_DIR / "supertrend_v2_adapter_report.md"
DOC_OUT = DOCS / "SUPERTREND_ARENA_ADAPTER_V2.md"

START_DATE = pd.Timestamp("2020-01-01")
START_CAPITAL = 1_000_000.0
TRADE_NOTIONAL = 50_000.0
HARD_WARNING = "This does not authorize live trading, broker execution, tiny paper, or production routing."
VARIANTS = [
    ("ST_10_3", 10, 3.0),
    ("ST_10_2", 10, 2.0),
    ("ST_14_3", 14, 3.0),
    ("ST_7_3", 7, 3.0),
    ("ST_21_3", 21, 3.0),
    ("ST_10_4", 10, 4.0),
]
FILLS = ["NEXT_CLOSE", "NEXT_OPEN"]
EXCLUDED = {"NIFTY", "GOLDBEES", "EBBETF0430"}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def write_csv(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def markdown_table(frame: pd.DataFrame, max_rows: int = 40) -> str:
    if frame.empty:
        return "_No rows._"
    view = frame.head(max_rows).fillna("").copy()
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[col]).replace("|", "/") for col in view.columns) + " |")
    return "\n".join(lines)


def source_inventory() -> pd.DataFrame:
    specs = [
        ("prior_supertrend_script", OLD_SCRIPT, "HISTORICAL_CONTEXT"),
        ("prior_supertrend_summary", OLD_DIR / "supertrend_summary.csv", "HISTORICAL_CONTEXT"),
        ("prior_supertrend_trades", OLD_DIR / "supertrend_trades.csv", "HISTORICAL_CONTEXT"),
        ("snapshot_ohlcv", SNAPSHOT, "PRIMARY_REQUIRED_FOLDER"),
        ("extended_ohlcv", EXTENDED, "OPTIONAL_RESEARCH_FOLDER"),
        ("universal_cost_model", UNIVERSAL_COST, "REQUIRED_SCRIPT"),
        ("arena_registry", REGISTRY, "REQUIRED"),
        ("arena_rankings", RANKINGS, "REQUIRED"),
    ]
    rows = []
    for name, path, role in specs:
        if path.is_dir():
            count = len(list(path.glob("*.csv"))) if path.exists() else 0
        elif path.suffix.lower() == ".csv":
            count = len(read_csv(path))
        else:
            count = 1 if path.exists() else 0
        usable = bool(path.exists() and count > 0)
        caveat = ""
        if name.startswith("prior_"):
            caveat = "SIMPLIFIED_LEGACY_METRICS_CONTEXT_ONLY"
        elif name == "snapshot_ohlcv":
            caveat = "REPORT_LOCAL_VALIDATED_SNAPSHOT_PRIMARY; CURRENT_AVAILABLE_UNIVERSE_NOT_PIT_CERTIFIED"
        elif name == "extended_ohlcv":
            caveat = "REPORT_LOCAL_EXTENSION_ONLY; NOT_ROOT_DATA_CACHE"
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "exists": path.exists(),
                "row_count": count,
                "usable": usable,
                "caveat": caveat if usable else "MISSING_OR_EMPTY",
            }
        )
    return pd.DataFrame(rows)


def strategy_contract() -> pd.DataFrame:
    rows = []
    for variant, period, multiplier in VARIANTS:
        for fill in FILLS:
            rows.append(
                {
                    "strategy_id": "SUPERTREND_V2",
                    "variant_id": variant,
                    "atr_period": period,
                    "multiplier": multiplier,
                    "entry_rule": "Supertrend trend flips bearish-to-bullish at close.",
                    "exit_rule": "Supertrend trend flips bullish-to-bearish at close.",
                    "fill_scenario": fill,
                    "sizing_rule": "Fixed INR 50,000 notional; maximum 20 concurrent positions.",
                    "cost_model": "ZERODHA_EQUITY_DELIVERY_VERIFIED_FEES_2026_06_04",
                    "slippage_bps": 10.0,
                    "tunable": False,
                    "leakage_control": "Signal close uses current bar; fill uses next available daily bar only.",
                    "caveat": "Current locally available equity universe; not PIT-membership certified.",
                }
            )
    return pd.DataFrame(rows)


def variant_grid() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "variant_id": variant,
                "atr_period": period,
                "multiplier": multiplier,
                "fill_scenarios": "NEXT_CLOSE|NEXT_OPEN",
                "parameters_optimized": False,
                "promotion_eligible": False,
            }
            for variant, period, multiplier in VARIANTS
        ]
    )


def load_symbol(path: Path) -> pd.DataFrame:
    frame = adapter.normalize_ohlcv(path)
    if frame.empty:
        return frame
    frame["Date"] = pd.to_datetime(frame["Date"], errors="coerce")
    frame = frame.dropna(subset=["Date", "Open", "High", "Low", "Close"]).sort_values("Date")
    return frame.reset_index(drop=True)


def universe_paths() -> list[Path]:
    if not SNAPSHOT.exists():
        return []
    return [
        path
        for path in sorted(SNAPSHOT.glob("*.csv"))
        if path.stem.upper() not in EXCLUDED
    ]


def compute_supertrend(frame: pd.DataFrame, period: int, multiplier: float) -> pd.DataFrame:
    out = frame.copy()
    high = out["High"].to_numpy(float)
    low = out["Low"].to_numpy(float)
    close = out["Close"].to_numpy(float)
    count = len(out)
    tr = np.full(count, np.nan)
    if count == 0:
        out["supertrend"] = np.nan
        out["trend"] = 0
        return out
    tr[0] = high[0] - low[0]
    if count > 1:
        tr[1:] = np.maximum.reduce(
            [high[1:] - low[1:], np.abs(high[1:] - close[:-1]), np.abs(low[1:] - close[:-1])]
        )
    atr = pd.Series(tr).rolling(period, min_periods=period).mean().to_numpy()
    hl2 = (high + low) / 2.0
    basic_upper = hl2 + multiplier * atr
    basic_lower = hl2 - multiplier * atr
    final_upper = np.full(count, np.nan)
    final_lower = np.full(count, np.nan)
    st = np.full(count, np.nan)
    trend = np.zeros(count, dtype=int)
    first_valid = period - 1
    if count <= first_valid or not np.isfinite(atr[first_valid]):
        out["supertrend"] = st
        out["trend"] = trend
        return out
    final_upper[first_valid] = basic_upper[first_valid]
    final_lower[first_valid] = basic_lower[first_valid]
    st[first_valid] = final_lower[first_valid]
    trend[first_valid] = 1
    for idx in range(first_valid + 1, count):
        final_upper[idx] = (
            basic_upper[idx]
            if basic_upper[idx] < final_upper[idx - 1] or close[idx - 1] > final_upper[idx - 1]
            else final_upper[idx - 1]
        )
        final_lower[idx] = (
            basic_lower[idx]
            if basic_lower[idx] > final_lower[idx - 1] or close[idx - 1] < final_lower[idx - 1]
            else final_lower[idx - 1]
        )
        if st[idx - 1] == final_upper[idx - 1]:
            if close[idx] > final_upper[idx]:
                trend[idx], st[idx] = 1, final_lower[idx]
            else:
                trend[idx], st[idx] = -1, final_upper[idx]
        else:
            if close[idx] < final_lower[idx]:
                trend[idx], st[idx] = -1, final_upper[idx]
            else:
                trend[idx], st[idx] = 1, final_lower[idx]
    out["supertrend"] = st
    out["trend"] = trend
    return out


def build_symbol_trades(
    symbol: str,
    frame: pd.DataFrame,
    variant: str,
    period: int,
    multiplier: float,
    fill: str,
) -> list[dict[str, Any]]:
    work = frame.copy() if "trend" in frame.columns else compute_supertrend(frame, period, multiplier)
    rows: list[dict[str, Any]] = []
    in_position = False
    entry_idx = -1
    entry_signal_idx = -1
    field = "Close" if fill == "NEXT_CLOSE" else "Open"
    for idx in range(max(period, 1), len(work) - 1):
        prior = int(work.iloc[idx - 1]["trend"])
        current = int(work.iloc[idx]["trend"])
        bullish_flip = prior == -1 and current == 1
        bearish_flip = prior == 1 and current == -1
        if not in_position and bullish_flip:
            fill_idx = idx + 1
            if work.iloc[fill_idx]["Date"] < START_DATE:
                continue
            entry_idx = fill_idx
            entry_signal_idx = idx
            in_position = True
        elif in_position and bearish_flip:
            exit_idx = idx + 1
            if exit_idx <= entry_idx:
                continue
            entry_price = float(work.iloc[entry_idx][field])
            exit_price = float(work.iloc[exit_idx][field])
            if entry_price <= 0 or exit_price <= 0:
                in_position = False
                continue
            quantity = TRADE_NOTIONAL / entry_price
            entry_date = pd.Timestamp(work.iloc[entry_idx]["Date"])
            exit_date = pd.Timestamp(work.iloc[exit_idx]["Date"])
            rows.append(
                {
                    "strategy_id": "SUPERTREND_V2",
                    "symbol": symbol,
                    "variant_id": variant,
                    "fill_scenario": fill,
                    "atr_period": period,
                    "multiplier": multiplier,
                    "entry_signal_date": pd.Timestamp(work.iloc[entry_signal_idx]["Date"]).date().isoformat(),
                    "entry_date": entry_date.date().isoformat(),
                    "entry_price": round(entry_price, 4),
                    "exit_signal_date": pd.Timestamp(work.iloc[idx]["Date"]).date().isoformat(),
                    "exit_date": exit_date.date().isoformat(),
                    "exit_price": round(exit_price, 4),
                    "side": "LONG",
                    "shares_or_units": round(quantity, 6),
                    "gross_pnl": round((exit_price - entry_price) * quantity, 4),
                    "gross_return_pct": round((exit_price / entry_price - 1.0) * 100.0, 4),
                    "holding_days": int((exit_date - entry_date).days),
                    "trading_bars_held": int(exit_idx - entry_idx),
                    "exit_reason": "SUPERTREND_BEARISH_FLIP",
                    "caveat": "Research-only next-bar daily fill; no production authorization.",
                    "leakage_status": "PASS",
                }
            )
            in_position = False
    return rows


def apply_portfolio_cap(trades: pd.DataFrame, max_positions: int = 20) -> tuple[pd.DataFrame, int]:
    if trades.empty:
        return trades, 0
    accepted = []
    rejected = 0
    for (_variant, _fill), group in trades.groupby(["variant_id", "fill_scenario"], sort=False):
        active_exits: list[pd.Timestamp] = []
        ordered = group.assign(
            entry_dt=pd.to_datetime(group["entry_date"]),
            exit_dt=pd.to_datetime(group["exit_date"]),
        ).sort_values(["entry_dt", "symbol", "exit_dt"])
        for _, row in ordered.iterrows():
            entry_date = row["entry_dt"]
            active_exits = [date for date in active_exits if date > entry_date]
            if len(active_exits) >= max_positions:
                rejected += 1
                continue
            out = row.drop(labels=["entry_dt", "exit_dt"]).to_dict()
            out["portfolio_position_cap"] = max_positions
            accepted.append(out)
            active_exits.append(row["exit_dt"])
    return pd.DataFrame(accepted), rejected


def build_trades() -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = []
    coverage = []
    for path in universe_paths():
        symbol = path.stem
        frame = load_symbol(path)
        usable = not frame.empty and len(frame[frame["Date"] >= START_DATE]) >= 60
        coverage.append(
            {
                "symbol": symbol,
                "path": rel(path),
                "row_count": len(frame),
                "start_date": frame["Date"].min().date().isoformat() if not frame.empty else "",
                "end_date": frame["Date"].max().date().isoformat() if not frame.empty else "",
                "usable": usable,
            }
        )
        if not usable:
            continue
        for variant, period, multiplier in VARIANTS:
            computed = compute_supertrend(frame, period, multiplier)
            for fill in FILLS:
                rows.extend(build_symbol_trades(symbol, computed, variant, period, multiplier, fill))
    trades = pd.DataFrame(rows)
    if not trades.empty:
        trades, rejected = apply_portfolio_cap(trades, max_positions=20)
        trades = trades.sort_values(["variant_id", "fill_scenario", "entry_date", "symbol"]).reset_index(drop=True)
        trades.insert(1, "trade_id", [f"STV2-{idx:07d}" for idx in range(1, len(trades) + 1)])
        trades["capacity_rejected_signal_count_total"] = rejected
    return trades, pd.DataFrame(coverage)


def build_orders(trades: pd.DataFrame) -> pd.DataFrame:
    orders = adapter.build_child_orders(trades)
    if orders.empty:
        return orders
    mapping = trades[["trade_id", "variant_id", "fill_scenario"]]
    orders = orders.merge(mapping, on="trade_id", how="left")
    orders["strategy_id"] = "SUPERTREND_V2"
    orders["component"] = "SUPERTREND"
    orders["source_variant"] = orders["variant_id"]
    orders["data_source_mode"] = "VALIDATED_REPORT_LOCAL_SNAPSHOT"
    orders["caveat"] = "Research-only Supertrend v2 child order; no production authorization."
    return orders


def add_net_pnl(trades: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    out = trades.copy()
    costs = orders.groupby("trade_id")["total_execution_cost"].sum() if not orders.empty else pd.Series(dtype=float)
    out["execution_cost"] = out["trade_id"].map(costs).fillna(0.0)
    out["net_pnl"] = pd.to_numeric(out["gross_pnl"], errors="coerce").fillna(0.0) - out["execution_cost"]
    return out


def concentration_stats(trades: pd.DataFrame, orders: pd.DataFrame) -> dict[str, float]:
    work = add_net_pnl(trades, orders)
    positive = work["net_pnl"].clip(lower=0)
    total = float(positive.sum())
    if total <= 0:
        return {"top5_symbol": 0.0, "top5_trade": 0.0, "best_year": 0.0}
    symbol = work.assign(pos=positive).groupby("symbol")["pos"].sum().sort_values(ascending=False)
    years = work.assign(year=pd.to_datetime(work["exit_date"]).dt.year, pos=positive).groupby("year")["pos"].sum()
    return {
        "top5_symbol": round(float(symbol.head(5).sum() / total * 100.0), 4),
        "top5_trade": round(float(positive.nlargest(5).sum() / total * 100.0), 4),
        "best_year": round(float(years.max() / total * 100.0), 4),
    }


def performance_summary(trades: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (variant, fill), group in trades.groupby(["variant_id", "fill_scenario"]):
        group_orders = orders[orders["trade_id"].isin(group["trade_id"])]
        start = str(group["entry_date"].min())
        end = str(group["exit_date"].max())
        metric = oos.group_metrics(f"{variant}_{fill}", group, group_orders, start, end)
        conc = concentration_stats(group, group_orders)
        whipsaw = float((pd.to_numeric(group["trading_bars_held"]) <= 10).mean() * 100.0)
        rows.append(
            {
                "variant_id": variant,
                "fill_scenario": fill,
                **{key: value for key, value in metric.items() if key != "id"},
                "top_5_symbol_positive_pnl_share": conc["top5_symbol"],
                "top_5_trade_positive_pnl_share": conc["top5_trade"],
                "best_year_positive_pnl_share": conc["best_year"],
                "whipsaw_trade_pct": round(whipsaw, 4),
                "promotion_eligible": False,
            }
        )
    return pd.DataFrame(rows)


def oos_performance(trades: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (variant, fill), group in trades.groupby(["variant_id", "fill_scenario"]):
        for year in range(2022, 2027):
            selected = group[pd.to_datetime(group["entry_date"]).dt.year == year]
            selected_orders = orders[orders["trade_id"].isin(selected["trade_id"])]
            start = f"{year}-01-01"
            end = f"{year}-12-31" if year < 2026 else str(group["exit_date"].max())
            metric = oos.group_metrics(f"{variant}_{fill}_{year}", selected, selected_orders, start, end)
            net = float(metric["net_return_fees_slippage_pct"])
            count = int(metric["trade_count"])
            status = "PASS" if net > 0 and count >= 20 else ("WATCH" if net > -5 and count >= 5 else "BLOCK")
            rows.append(
                {
                    "variant_id": variant,
                    "fill_scenario": fill,
                    "window_id": f"OOS_{year}",
                    "net_return_fees_slippage_pct": net,
                    "max_drawdown_pct": metric["max_drawdown_pct"],
                    "trade_count": count,
                    "profitable_window": net > 0,
                    "status": status,
                    "caveat": "2026 is partial." if year == 2026 else "",
                }
            )
    return pd.DataFrame(rows)


def walkforward_summary(oos_frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (variant, fill), group in oos_frame.groupby(["variant_id", "fill_scenario"]):
        for _, row in group.iterrows():
            year = int(str(row["window_id"]).split("_")[-1])
            profitable = bool(row["profitable_window"])
            status = "PASS" if profitable and int(row["trade_count"]) >= 20 else (
                "WATCH" if float(row["net_return_fees_slippage_pct"]) > -5 else "BLOCK"
            )
            rows.append(
                {
                    "variant_id": variant,
                    "fill_scenario": fill,
                    "window_id": f"WF_{year}",
                    "train_context_start": "2020-01-01",
                    "train_context_end": f"{year - 1}-12-31",
                    "test_start": f"{year}-01-01",
                    "test_end": f"{year}-12-31" if year < 2026 else "LATEST_AVAILABLE",
                    "net_return_fees_slippage_pct": row["net_return_fees_slippage_pct"],
                    "max_drawdown_pct": row["max_drawdown_pct"],
                    "trade_count": row["trade_count"],
                    "status": status,
                    "parameters_optimized": False,
                }
            )
    return pd.DataFrame(rows)


def altered_cost_orders(orders: pd.DataFrame, bps: float) -> pd.DataFrame:
    out = orders.copy()
    out["slippage_bps"] = bps
    out["slippage_cost"] = pd.to_numeric(out["gross_turnover"], errors="coerce").fillna(0.0) * bps / 10_000.0
    out["total_execution_cost"] = pd.to_numeric(out["total_fees"], errors="coerce").fillna(0.0) + out["slippage_cost"]
    out["net_turnover"] = pd.to_numeric(out["gross_turnover"], errors="coerce").fillna(0.0) + out["total_execution_cost"]
    return out


def stress_summary(trades: pd.DataFrame, orders: pd.DataFrame, performance: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, perf in performance.iterrows():
        variant, fill = perf["variant_id"], perf["fill_scenario"]
        group = trades[(trades["variant_id"] == variant) & (trades["fill_scenario"] == fill)]
        group_orders = orders[orders["trade_id"].isin(group["trade_id"])]
        for bps in [20.0, 30.0, 50.0]:
            changed = altered_cost_orders(group_orders, bps)
            metric = oos.group_metrics(f"{variant}_{fill}_{int(bps)}BPS", group, changed, str(group["entry_date"].min()), str(group["exit_date"].max()))
            rows.append(
                {
                    "variant_id": variant, "fill_scenario": fill, "stress_case": f"SLIPPAGE_{int(bps)}BPS",
                    "net_return_fees_slippage_pct": metric["net_return_fees_slippage_pct"],
                    "max_drawdown_pct": metric["max_drawdown_pct"], "trade_count": metric["trade_count"],
                    "status": "PASS" if metric["net_return_fees_slippage_pct"] > 0 else "BLOCK",
                    "caveat": "",
                }
            )
        net = add_net_pnl(group, group_orders).sort_values("net_pnl", ascending=False)
        for count in [1, 3, 5]:
            removed = set(net[net["net_pnl"] > 0].head(count)["trade_id"])
            kept = group[~group["trade_id"].isin(removed)]
            kept_orders = group_orders[group_orders["trade_id"].isin(kept["trade_id"])]
            metric = oos.group_metrics(f"{variant}_{fill}_REMOVE{count}", kept, kept_orders, str(group["entry_date"].min()), str(group["exit_date"].max()))
            rows.append(
                {
                    "variant_id": variant, "fill_scenario": fill, "stress_case": f"REMOVE_TOP_{count}_WINNING_TRADES",
                    "net_return_fees_slippage_pct": metric["net_return_fees_slippage_pct"],
                    "max_drawdown_pct": metric["max_drawdown_pct"], "trade_count": metric["trade_count"],
                    "status": "PASS" if metric["net_return_fees_slippage_pct"] > 0 else "BLOCK",
                    "caveat": "No capital redeployment.",
                }
            )
        work = add_net_pnl(group, group_orders)
        work["year"] = pd.to_datetime(work["exit_date"]).dt.year
        positive_year = work.groupby("year")["net_pnl"].sum().sort_values(ascending=False)
        best_year = int(positive_year.index[0]) if not positive_year.empty else 0
        kept = group[pd.to_datetime(group["exit_date"]).dt.year != best_year]
        kept_orders = group_orders[group_orders["trade_id"].isin(kept["trade_id"])]
        metric = oos.group_metrics(f"{variant}_{fill}_BESTYEAR", kept, kept_orders, str(group["entry_date"].min()), str(group["exit_date"].max()))
        rows.append(
            {
                "variant_id": variant, "fill_scenario": fill, "stress_case": "REMOVE_BEST_YEAR",
                "net_return_fees_slippage_pct": metric["net_return_fees_slippage_pct"],
                "max_drawdown_pct": metric["max_drawdown_pct"], "trade_count": metric["trade_count"],
                "status": "PASS" if metric["net_return_fees_slippage_pct"] > 0 else "BLOCK",
                "caveat": f"Removed exit year {best_year}; no capital redeployment.",
            }
        )
        rows.append(
            {
                "variant_id": variant, "fill_scenario": fill, "stress_case": "SYMBOL_CONCENTRATION",
                "net_return_fees_slippage_pct": perf["net_return_fees_slippage_pct"],
                "max_drawdown_pct": perf["max_drawdown_pct"], "trade_count": perf["trade_count"],
                "status": "PASS" if perf["top_5_symbol_positive_pnl_share"] <= 35 else ("WATCH" if perf["top_5_symbol_positive_pnl_share"] <= 50 else "BLOCK"),
                "caveat": f"Top-five symbol positive-P&L share {perf['top_5_symbol_positive_pnl_share']}%.",
            }
        )
    close = performance[performance["fill_scenario"] == "NEXT_CLOSE"].set_index("variant_id")
    opened = performance[performance["fill_scenario"] == "NEXT_OPEN"].set_index("variant_id")
    for variant in sorted(set(close.index).intersection(opened.index)):
        delta = float(opened.loc[variant, "net_return_fees_slippage_pct"] - close.loc[variant, "net_return_fees_slippage_pct"])
        close_net = float(close.loc[variant, "net_return_fees_slippage_pct"])
        open_net = float(opened.loc[variant, "net_return_fees_slippage_pct"])
        preservation = open_net / close_net * 100.0 if close_net > 0 else 0.0
        dd_delta = float(opened.loc[variant, "max_drawdown_pct"] - close.loc[variant, "max_drawdown_pct"])
        fill_status = "PASS" if preservation >= 90 and dd_delta >= -3 else ("WATCH" if preservation >= 75 and dd_delta >= -7 else "BLOCK")
        rows.append(
            {
                "variant_id": variant, "fill_scenario": "COMPARISON", "stress_case": "NEXT_OPEN_VS_NEXT_CLOSE",
                "net_return_fees_slippage_pct": delta,
                "max_drawdown_pct": dd_delta,
                "trade_count": int(opened.loc[variant, "trade_count"]),
                "status": fill_status,
                "caveat": f"Next-open preserves {preservation:.2f}% of next-close net return; values are open-minus-close deltas.",
            }
        )
    return pd.DataFrame(rows)


def aggregate_status(frame: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows = []
    for keys, group in frame.groupby(group_cols):
        keys = keys if isinstance(keys, tuple) else (keys,)
        statuses = set(group["status"].astype(str))
        if "BLOCK" in statuses and (group["status"] == "BLOCK").mean() > 0.40:
            status = "BLOCK"
        elif "BLOCK" in statuses or "WATCH" in statuses:
            status = "WATCH"
        else:
            status = "PASS"
        rows.append({**dict(zip(group_cols, keys)), "aggregate_status": status})
    return pd.DataFrame(rows)


def role_profile(best: dict[str, Any], oos_status: str, wf_status: str, stress_status: str) -> pd.DataFrame:
    net = float(best.get("net_return_fees_slippage_pct", 0.0))
    dd = float(best.get("max_drawdown_pct", 0.0))
    whipsaw = float(best.get("whipsaw_trade_pct", 100.0))
    fill = str(best.get("fill_scenario", ""))
    standalone_score = np.clip(35 + net / 8 + min(dd + 40, 10) - whipsaw / 4, 0, 100)
    confirmation_score = np.clip(55 + max(0, 25 - whipsaw) * 0.5 + max(0, net) / 20, 0, 100)
    veto_score = np.clip(58 + max(0, 30 - whipsaw) * 0.4 + (8 if dd > -30 else 0), 0, 100)
    exit_score = np.clip(60 + max(0, 30 - whipsaw) * 0.3 + (8 if dd > -30 else 0), 0, 100)
    sizing_score = np.clip(52 + (10 if oos_status != "BLOCK" else -10) + (8 if stress_status != "BLOCK" else -8), 0, 100)
    payload = [
        ("STANDALONE_ALPHA", standalone_score, "Standalone flip-to-flip trend strategy.", "Arena standalone ranking if net/DD and OOS/WF survive."),
        ("CONFIRMATION_FILTER", confirmation_score, "Bullish Supertrend state may confirm persistent breakouts.", "Test as a causal Price Action entry confirmation."),
        ("VETO_FILTER", veto_score, "Bearish/choppy state may veto low-quality long entries.", "Test whether bearish state avoids Price Action losses."),
        ("EXIT_OVERLAY", exit_score, "Bearish flip may cap downside or truncate weak runners.", "Test as Price Action exit overlay with unchanged entries."),
        ("SIZING_OR_REGIME_HELPER", sizing_score, "Trend state may scale exposure without changing alpha.", "Test full/half size by Supertrend state."),
    ]
    rows = []
    for role_id, score, hypothesis, next_test in payload:
        if score >= 70:
            status = "PROMISING"
        elif score >= 55:
            status = "WATCH"
        elif score >= 35:
            status = "WEAK"
        else:
            status = "BLOCKED"
        rows.append(
            {
                "role_id": role_id,
                "role_hypothesis": hypothesis,
                "evidence_from_standalone_result": f"Best {best.get('variant_id')} {fill}: net {net:.4f}%, DD {dd:.4f}%, whipsaw {whipsaw:.2f}%.",
                "evidence_from_OOS_WF": f"OOS {oos_status}; walk-forward {wf_status}.",
                "evidence_from_stress": f"Stress {stress_status}.",
                "expected_best_use": next_test,
                "role_score_0_to_100": round(float(score), 2),
                "role_status": status,
                "exact_next_test": next_test,
                "validation_scope": "HYPOTHESIS_FROM_STANDALONE_DIAGNOSTICS_NOT_COMBINATION_PROOF",
            }
        )
    return pd.DataFrame(rows).sort_values("role_score_0_to_100", ascending=False).reset_index(drop=True)


def build_report(
    inventory: pd.DataFrame,
    performance: pd.DataFrame,
    roles: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    ready = readiness.iloc[0]
    best_variant, best_fill = [part.strip() for part in str(ready["best_standalone_variant"]).split("/", 1)]
    best = performance[
        (performance["variant_id"] == best_variant)
        & (performance["fill_scenario"] == best_fill)
    ].head(1)
    return f"""# Supertrend Arena Adapter v2

Research-only Supertrend adapter and role profiler. No live trading, broker call, order placement, production-state mutation, archive overwrite, or root `data_cache` overwrite occurred.

## Executive Verdict
- Final label: `{ready['final_supertrend_v2_label']}`
- Best standalone: `{ready['best_standalone_variant']}`
- Net return / max DD: `{ready['best_standalone_net_return_fees_slippage_pct']}%` / `{ready['best_standalone_max_drawdown_pct']}%`
- OOS / WF / stress / fill realism: `{ready['oos_status']} / {ready['walkforward_status']} / {ready['stress_status']} / {ready['fill_realism_status']}`
- Standalone Arena rank eligible: `{ready['standalone_arena_rank_eligible']}`

## Why Supertrend Was Retested
Legacy Supertrend evidence used simplified aggregate returns and sequence drawdown. V2 rebuilds fixed parameter variants on report-local daily OHLCV with next-bar fills, synchronized portfolio accounting, verified delivery costs, and 10 bps slippage.

The v2 portfolio is capital-constrained to at most 20 simultaneous INR 50,000 positions. Same-day capacity ties are resolved deterministically by symbol; rejected signals are not redeployed later.

## Best Standalone Result
{markdown_table(best)}

## Full Standalone Grid
{markdown_table(performance.sort_values("net_return_fees_slippage_pct", ascending=False), 20)}

## Role Profile
{markdown_table(roles)}

## Best-Suited Role
The leading role hypothesis is `{ready['best_role_hypothesis']}` with status `{ready['best_role_status']}`. This is an inferred interaction hypothesis, not proof that combining Supertrend with Price Action improves results.

## Arena and Interaction Decision
Standalone Supertrend earns Arena ranking only if its net return is positive, drawdown acceptable, and OOS/WF/stress are not BLOCK. Interaction testing is appropriate when a filter, veto, exit, or sizing role is at least WATCH even if standalone alpha is weak.

## Why Promotion, Tiny Paper, and Live Remain Blocked
The universe is current-available rather than PIT-certified; role hypotheses have not been tested in combination; and no live execution proof exists. All permissions remain false.

## Source Inventory
{markdown_table(inventory)}

## Exact Next Task
`{ready['exact_next_task']}`

## Hard Warning
{HARD_WARNING}

Generated: {ready['generated_at']}
"""


def update_reference_docs(readiness: pd.DataFrame) -> None:
    row = readiness.iloc[0]
    snippet = (
        "\n\n## Supertrend Adapter v2\n"
        f"- Best standalone: `{row['best_standalone_variant']}` at `{row['best_standalone_net_return_fees_slippage_pct']}%` net / `{row['best_standalone_max_drawdown_pct']}%` DD\n"
        f"- OOS / WF / stress / fill: `{row['oos_status']} / {row['walkforward_status']} / {row['stress_status']} / {row['fill_realism_status']}`\n"
        f"- Best role hypothesis: `{row['best_role_hypothesis']}` (`{row['best_role_status']}`)\n"
        f"- Final label: `{row['final_supertrend_v2_label']}`\n"
        "- Promotion, tiny paper, production, and live routing remain blocked.\n"
        f"- Next task: `{row['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
        DOCS / "STRATEGY_ADAPTER_PRICE_ACTION_BREAKOUT_52W.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Supertrend Adapter v2"
        if marker in text:
            text = text.split(marker)[0].rstrip() + snippet
        else:
            text = text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    inventory = source_inventory()
    required = inventory[inventory["source_name"].isin(["snapshot_ohlcv", "universal_cost_model", "arena_registry", "arena_rankings"])]
    if required.empty or not required["usable"].all():
        raise RuntimeError("Required report-local Supertrend v2 sources are missing.")

    trades, coverage = build_trades()
    if trades.empty:
        raise RuntimeError("No completed Supertrend trades could be built from report-local OHLCV.")
    orders = build_orders(trades)
    performance = performance_summary(trades, orders)
    oos_frame = oos_performance(trades, orders)
    wf_frame = walkforward_summary(oos_frame)
    stress = stress_summary(trades, orders, performance)

    oos_agg = aggregate_status(oos_frame, ["variant_id", "fill_scenario"])
    wf_agg = aggregate_status(wf_frame, ["variant_id", "fill_scenario"])
    stress_agg = aggregate_status(stress, ["variant_id", "fill_scenario"])
    scored = performance.merge(oos_agg, on=["variant_id", "fill_scenario"]).rename(columns={"aggregate_status": "oos_status"})
    scored = scored.merge(wf_agg, on=["variant_id", "fill_scenario"]).rename(columns={"aggregate_status": "walkforward_status"})
    non_compare_stress = stress_agg[stress_agg["fill_scenario"] != "COMPARISON"]
    scored = scored.merge(non_compare_stress, on=["variant_id", "fill_scenario"]).rename(columns={"aggregate_status": "stress_status"})
    eligible = scored[
        (scored["net_return_fees_slippage_pct"] > 0)
        & (scored["max_drawdown_pct"] >= -40)
        & ~scored["oos_status"].eq("BLOCK")
        & ~scored["walkforward_status"].eq("BLOCK")
        & ~scored["stress_status"].eq("BLOCK")
    ].copy()
    selection_pool = eligible if not eligible.empty else scored.copy()
    selection_pool["selection_score"] = (
        selection_pool["return_drawdown_score"].fillna(-999)
        - selection_pool["top_5_symbol_positive_pnl_share"] * 0.03
        - selection_pool["whipsaw_trade_pct"] * 0.02
    )
    best = selection_pool.sort_values(["selection_score", "net_return_fees_slippage_pct"], ascending=False).iloc[0].to_dict()
    fill_rows = stress[(stress["variant_id"] == best["variant_id"]) & (stress["stress_case"] == "NEXT_OPEN_VS_NEXT_CLOSE")]
    fill_status = str(fill_rows.iloc[0]["status"]) if not fill_rows.empty else "BLOCK"
    roles = role_profile(best, str(best["oos_status"]), str(best["walkforward_status"]), str(best["stress_status"]))
    best_role = roles.iloc[0].to_dict()
    standalone_eligible = bool(
        float(best["net_return_fees_slippage_pct"]) > 0
        and float(best["max_drawdown_pct"]) >= -40
        and str(best["oos_status"]) != "BLOCK"
        and str(best["walkforward_status"]) != "BLOCK"
        and str(best["stress_status"]) != "BLOCK"
        and fill_status != "BLOCK"
    )
    if standalone_eligible:
        final_label = "SUPERTREND_V2_STANDALONE_SHADOW_CANDIDATE"
        next_task = "BUILD_STRATEGY_INTERACTION_ARENA_V0_1"
    elif best_role["role_status"] in {"PROMISING", "WATCH"}:
        final_label = "SUPERTREND_V2_ROLE_CANDIDATE_WATCH"
        if best_role["role_id"] == "EXIT_OVERLAY":
            next_task = "TEST_SUPERTREND_AS_PRICE_ACTION_EXIT"
        elif best_role["role_id"] in {"CONFIRMATION_FILTER", "VETO_FILTER"}:
            next_task = "TEST_SUPERTREND_AS_PRICE_ACTION_FILTER"
        else:
            next_task = "BUILD_STRATEGY_INTERACTION_ARENA_V0_1"
    elif float(best["net_return_fees_slippage_pct"]) > 0:
        final_label = "SUPERTREND_V2_WEAK_STANDALONE_ROLE_TEST_REQUIRED"
        next_task = "TEST_SUPERTREND_AS_PRICE_ACTION_FILTER"
    else:
        final_label = "SUPERTREND_V2_BLOCKED"
        next_task = "KEEP_SUPERTREND_ARCHIVE_ONLY"

    readiness = pd.DataFrame(
        [
            {
                "adapter_created": True,
                "best_standalone_variant": f"{best['variant_id']} / {best['fill_scenario']}",
                "best_standalone_net_return_fees_slippage_pct": best["net_return_fees_slippage_pct"],
                "best_standalone_max_drawdown_pct": best["max_drawdown_pct"],
                "oos_status": best["oos_status"],
                "walkforward_status": best["walkforward_status"],
                "stress_status": best["stress_status"],
                "fill_realism_status": fill_status,
                "standalone_arena_rank_eligible": standalone_eligible,
                "role_profile_created": True,
                "best_role_hypothesis": best_role["role_id"],
                "best_role_status": best_role["role_status"],
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_supertrend_v2_label": final_label,
                "exact_next_task": next_task,
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
                "universe_symbol_count": int(coverage["usable"].sum()),
            }
        ]
    )
    report = build_report(inventory, scored, roles, readiness)
    for path, frame in [
        (SOURCE_OUT, inventory),
        (CONTRACT_OUT, strategy_contract()),
        (GRID_OUT, variant_grid()),
        (TRADE_OUT, trades),
        (ORDER_OUT, orders),
        (PERF_OUT, scored),
        (OOS_OUT, oos_frame),
        (WF_OUT, wf_frame),
        (STRESS_OUT, stress),
        (ROLE_OUT, roles),
        (READY_OUT, readiness),
    ]:
        write_csv(path, frame)
        print(f"Wrote {rel(path)}")
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(readiness)
    print(f"Wrote {rel(REPORT_OUT)}")
    print(f"Wrote {rel(DOC_OUT)}")


if __name__ == "__main__":
    main()
