"""Supertrend v2 capital-capacity frontier and Old Pool A comparison.

Research-only. Rebuilds fixed Supertrend signals from report-local OHLCV,
applies explicit capital/exposure constraints, uses verified delivery costs,
and computes daily mark-to-market drawdown.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import strategy_adapter_price_action_breakout_52w as cost_adapter
import supertrend_arena_adapter_v2 as st


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs" / "strategy_dossiers"
SOURCE_DIR = REPORTS / "strategy_arena" / "supertrend_adapter_v2"
OUT_DIR = REPORTS / "strategy_arena" / "supertrend_v2_capacity_frontier"
OLD_POOL_DIR = REPORTS / "pool_a_champion_adapter"

INPUTS = {
    "supertrend_trade_ledger": SOURCE_DIR / "supertrend_v2_trade_ledger.csv",
    "supertrend_child_order_ledger": SOURCE_DIR / "supertrend_v2_child_order_ledger.csv",
    "supertrend_performance": SOURCE_DIR / "supertrend_v2_performance_summary.csv",
    "supertrend_oos": SOURCE_DIR / "supertrend_v2_oos_performance.csv",
    "supertrend_walkforward": SOURCE_DIR / "supertrend_v2_walkforward_summary.csv",
    "supertrend_stress": SOURCE_DIR / "supertrend_v2_stress_summary.csv",
    "old_pool_a_replay_summary": OLD_POOL_DIR / "old_pool_a_champion_replay_summary.csv",
    "old_pool_a_replay_trades": OLD_POOL_DIR / "old_pool_a_champion_replay_trades.csv",
    "old_pool_a_replay_equity": OLD_POOL_DIR / "old_pool_a_champion_replay_equity_curve.csv",
    "old_pool_a_certification": REPORTS / "pit_universe" / "old_pool_a_shadow_baseline_certification_summary.csv",
    "arena_rankings": REPORTS / "strategy_arena" / "strategy_arena_baseline_rankings.csv",
    "snapshot_ohlcv": st.SNAPSHOT,
    "universal_cost_model": ROOT / "research" / "universal_child_order_execution_ledger.py",
}

SOURCE_OUT = OUT_DIR / "supertrend_capacity_source_inventory.csv"
CONTRACT_OUT = OUT_DIR / "supertrend_capacity_contract.csv"
GRID_OUT = OUT_DIR / "supertrend_capacity_variant_grid.csv"
PERF_OUT = OUT_DIR / "supertrend_capacity_performance.csv"
EXPOSURE_OUT = OUT_DIR / "supertrend_capacity_exposure_audit.csv"
OOS_OUT = OUT_DIR / "supertrend_capacity_oos_performance.csv"
WF_OUT = OUT_DIR / "supertrend_capacity_walkforward_summary.csv"
STRESS_OUT = OUT_DIR / "supertrend_capacity_stress_summary.csv"
COMMON_OUT = OUT_DIR / "supertrend_old_pool_a_common_period_comparison.csv"
CHAMPIONS_OUT = OUT_DIR / "supertrend_capacity_champion_candidates.csv"
READY_OUT = OUT_DIR / "supertrend_capacity_readiness.csv"
REPORT_OUT = OUT_DIR / "supertrend_capacity_frontier_report.md"
DOC_OUT = DOCS / "SUPERTREND_V2_CAPACITY_FRONTIER.md"

FIXED_VARIANTS = [
    ("ST_7_3", 7, 3.0),
    ("ST_10_3", 10, 3.0),
    ("ST_10_4", 10, 4.0),
    ("ST_14_3", 14, 3.0),
]
HARD_WARNING = "This does not authorize live trading, broker execution, tiny paper, or production routing."
PRICE_CACHE: dict[str, pd.Series] = {}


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


def markdown_table(frame: pd.DataFrame, max_rows: int = 50) -> str:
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
    rows = []
    for name, path in INPUTS.items():
        if path.is_dir():
            count = len(list(path.glob("*.csv"))) if path.exists() else 0
        elif path.suffix.lower() == ".csv":
            count = len(read_csv(path))
        else:
            count = 1 if path.exists() else 0
        caveat = ""
        if name.startswith("old_pool_a"):
            caveat = "CERTIFIED_ARCHIVE_REFERENCE; ARCHIVED_0.15_PERCENT_FRICTION_NOT_CURRENT_VERIFIED_FEE_MODEL"
        elif name == "snapshot_ohlcv":
            caveat = "REPORT_LOCAL_CURRENT_AVAILABLE_UNIVERSE; NOT_PIT_MEMBERSHIP_CERTIFIED"
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "exists": path.exists(),
                "row_count": count,
                "usable": bool(path.exists() and count > 0),
                "caveat": caveat,
            }
        )
    return pd.DataFrame(rows)


def capacity_configs() -> list[dict[str, Any]]:
    return [
        {"config_id": "A_CAP10L_MAX20_50K", "capital": 1_000_000.0, "max_positions": 20, "notional": 50_000.0, "leverage": 1.0, "group": "VALID_BASELINE"},
        {"config_id": "B_CAP10L_MAX30_EQUAL", "capital": 1_000_000.0, "max_positions": 30, "notional": 1_000_000.0 / 30, "leverage": 1.0, "group": "SAME_CAPITAL_RESIZED"},
        {"config_id": "B_CAP10L_MAX40_EQUAL", "capital": 1_000_000.0, "max_positions": 40, "notional": 25_000.0, "leverage": 1.0, "group": "SAME_CAPITAL_RESIZED"},
        {"config_id": "B_CAP10L_MAX60_EQUAL", "capital": 1_000_000.0, "max_positions": 60, "notional": 1_000_000.0 / 60, "leverage": 1.0, "group": "SAME_CAPITAL_RESIZED"},
        {"config_id": "C_CAP15L_MAX30_50K", "capital": 1_500_000.0, "max_positions": 30, "notional": 50_000.0, "leverage": 1.0, "group": "HIGHER_CAPITAL_UNLEVERED"},
        {"config_id": "C_CAP20L_MAX40_50K", "capital": 2_000_000.0, "max_positions": 40, "notional": 50_000.0, "leverage": 1.0, "group": "HIGHER_CAPITAL_UNLEVERED"},
        {"config_id": "C_CAP30L_MAX60_50K", "capital": 3_000_000.0, "max_positions": 60, "notional": 50_000.0, "leverage": 1.0, "group": "HIGHER_CAPITAL_UNLEVERED"},
        {"config_id": "D_CAP10L_LEV1_5_MAX30", "capital": 1_000_000.0, "max_positions": 30, "notional": 50_000.0, "leverage": 1.5, "group": "LEVERAGE_DIAGNOSTIC"},
        {"config_id": "D_CAP10L_LEV2_0_MAX40", "capital": 1_000_000.0, "max_positions": 40, "notional": 50_000.0, "leverage": 2.0, "group": "LEVERAGE_DIAGNOSTIC"},
        {"config_id": "D_CAP10L_LEV3_0_MAX60", "capital": 1_000_000.0, "max_positions": 60, "notional": 50_000.0, "leverage": 3.0, "group": "LEVERAGE_DIAGNOSTIC"},
    ]


def capacity_contract() -> pd.DataFrame:
    rows = []
    for variant, _period, _multiplier in FIXED_VARIANTS:
        for cfg in capacity_configs():
            leveraged = cfg["leverage"] > 1.0
            rows.append(
                {
                    "capacity_variant_id": f"{variant}__{cfg['config_id']}",
                    "supertrend_variant": variant,
                    "fill_scenario": "NEXT_CLOSE",
                    "research_capital": cfg["capital"],
                    "max_positions": cfg["max_positions"],
                    "position_notional_rule": f"INR {cfg['notional']:.4f} fixed per accepted trade",
                    "max_exposure_cap": cfg["capital"] * cfg["leverage"],
                    "leverage_allowed": leveraged,
                    "deployable_unlevered": not leveraged,
                    "caveat": "RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE" if leveraged else "CURRENT_AVAILABLE_UNIVERSE_NOT_PIT_CERTIFIED",
                }
            )
    return pd.DataFrame(rows)


def variant_grid() -> pd.DataFrame:
    rows = []
    for variant, period, multiplier in FIXED_VARIANTS:
        for cfg in capacity_configs():
            rows.append(
                {
                    "capacity_variant_id": f"{variant}__{cfg['config_id']}",
                    "supertrend_variant": variant,
                    "atr_period": period,
                    "multiplier": multiplier,
                    "capacity_group": cfg["group"],
                    "research_capital": cfg["capital"],
                    "max_positions": cfg["max_positions"],
                    "position_notional": cfg["notional"],
                    "exposure_multiple_cap": cfg["leverage"],
                    "parameters_optimized": False,
                    "promotion_eligible": False,
                }
            )
    return pd.DataFrame(rows)


def build_raw_signals() -> pd.DataFrame:
    rows = []
    for path in st.universe_paths():
        symbol = path.stem
        frame = st.load_symbol(path)
        if frame.empty or len(frame[frame["Date"] >= st.START_DATE]) < 60:
            continue
        for variant, period, multiplier in FIXED_VARIANTS:
            computed = st.compute_supertrend(frame, period, multiplier)
            rows.extend(st.build_symbol_trades(symbol, computed, variant, period, multiplier, "NEXT_CLOSE"))
    raw = pd.DataFrame(rows)
    if raw.empty:
        return raw
    return raw.sort_values(["variant_id", "entry_date", "symbol", "exit_date"]).reset_index(drop=True)


def apply_capacity(raw: pd.DataFrame, variant: str, cfg: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
    group = raw[raw["variant_id"] == variant].copy()
    group["entry_dt"] = pd.to_datetime(group["entry_date"])
    group["exit_dt"] = pd.to_datetime(group["exit_date"])
    group = group.sort_values(["entry_dt", "symbol", "exit_dt"])
    active: list[dict[str, Any]] = []
    accepted = []
    rejected_positions = 0
    rejected_exposure = 0
    max_exposure_cap = float(cfg["capital"] * cfg["leverage"])
    current_exposure = 0.0
    for _, trade in group.iterrows():
        entry = trade["entry_dt"]
        still_active = []
        for item in active:
            if item["exit_dt"] <= entry:
                current_exposure -= item["notional"]
            else:
                still_active.append(item)
        active = still_active
        if len(active) >= int(cfg["max_positions"]):
            rejected_positions += 1
            continue
        notional = float(cfg["notional"])
        if current_exposure + notional > max_exposure_cap + 0.01:
            rejected_exposure += 1
            continue
        base_notional = float(trade["entry_price"]) * float(trade["shares_or_units"])
        ratio = notional / base_notional if base_notional > 0 else 0.0
        out = trade.drop(labels=["entry_dt", "exit_dt"]).to_dict()
        out["capacity_variant_id"] = f"{variant}__{cfg['config_id']}"
        out["research_capital"] = cfg["capital"]
        out["position_notional"] = notional
        out["max_positions"] = cfg["max_positions"]
        out["exposure_multiple_cap"] = cfg["leverage"]
        out["shares_or_units"] = float(out["shares_or_units"]) * ratio
        out["gross_pnl"] = float(out["gross_pnl"]) * ratio
        out["trade_id"] = f"{out['capacity_variant_id']}-{len(accepted) + 1:06d}"
        accepted.append(out)
        active.append({"exit_dt": trade["exit_dt"], "notional": notional})
        current_exposure += notional
    trades = pd.DataFrame(accepted)
    audit = {
        "capacity_variant_id": f"{variant}__{cfg['config_id']}",
        "candidate_signal_count": len(group),
        "accepted_trade_count": len(trades),
        "rejected_position_cap_count": rejected_positions,
        "rejected_exposure_cap_count": rejected_exposure,
    }
    return trades, audit


def build_orders(trades: pd.DataFrame) -> pd.DataFrame:
    orders = cost_adapter.build_child_orders(trades)
    if orders.empty:
        return orders
    mapping = trades[["trade_id", "capacity_variant_id"]]
    orders = orders.merge(mapping, on="trade_id", how="left")
    orders["strategy_id"] = "SUPERTREND_V2_CAPACITY_FRONTIER"
    orders["component"] = "SUPERTREND_CAPACITY"
    orders["source_variant"] = orders["capacity_variant_id"]
    return orders


def calendar() -> pd.DatetimeIndex:
    nifty = st.load_symbol(st.SNAPSHOT / "NIFTY.csv")
    dates = pd.to_datetime(nifty["Date"], errors="coerce").dropna()
    return pd.DatetimeIndex(dates[dates >= st.START_DATE].sort_values().unique())


def price_series(symbol: str, dates: pd.DatetimeIndex) -> pd.Series:
    key = f"{symbol}:{dates.min()}:{dates.max()}"
    if key in PRICE_CACHE:
        return PRICE_CACHE[key]
    frame = st.load_symbol(st.SNAPSHOT / f"{symbol}.csv")
    if frame.empty:
        series = pd.Series(index=dates, dtype=float)
    else:
        series = frame.set_index("Date")["Close"].reindex(dates).ffill()
    PRICE_CACHE[key] = series
    return series


def daily_curve(
    trades: pd.DataFrame,
    orders: pd.DataFrame,
    capital: float,
    start: str | None = None,
    end: str | None = None,
) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    cal = calendar()
    start_ts = pd.Timestamp(start or trades["entry_date"].min())
    end_ts = pd.Timestamp(end or trades["exit_date"].max())
    cal = cal[(cal >= start_ts) & (cal <= end_ts)]
    if len(cal) == 0:
        return pd.DataFrame()
    gross_change = pd.Series(0.0, index=cal)
    exposure = pd.Series(0.0, index=cal)
    positions = pd.Series(0, index=cal, dtype=int)
    for trade in trades.to_dict("records"):
        entry = pd.Timestamp(trade["entry_date"])
        exit_ = pd.Timestamp(trade["exit_date"])
        if entry < start_ts or exit_ > end_ts:
            continue
        mask = (cal >= entry) & (cal <= exit_)
        trade_dates = cal[mask]
        if len(trade_dates) == 0:
            continue
        closes = price_series(str(trade["symbol"]), cal).reindex(trade_dates).ffill()
        values = closes * float(trade["shares_or_units"])
        increments = values.diff()
        increments.iloc[0] = (float(closes.iloc[0]) - float(trade["entry_price"])) * float(trade["shares_or_units"])
        increments.iloc[-1] += (float(trade["exit_price"]) - float(closes.iloc[-1])) * float(trade["shares_or_units"])
        gross_change.loc[trade_dates] += increments.fillna(0.0)
        active_dates = trade_dates[trade_dates < exit_]
        exposure.loc[active_dates] += float(trade["position_notional"])
        positions.loc[active_dates] += 1
    fee_daily = pd.Series(0.0, index=cal)
    cost_daily = pd.Series(0.0, index=cal)
    if not orders.empty:
        order_dates = pd.to_datetime(orders["date"], errors="coerce")
        temp = orders.assign(date_dt=order_dates)
        fee = temp.groupby("date_dt")["total_fees"].sum()
        cost = temp.groupby("date_dt")["total_execution_cost"].sum()
        fee_daily = fee_daily.add(fee.reindex(cal).fillna(0.0), fill_value=0.0)
        cost_daily = cost_daily.add(cost.reindex(cal).fillna(0.0), fill_value=0.0)
    curve = pd.DataFrame({"date": cal})
    curve["gross_equity"] = capital + gross_change.cumsum().to_numpy()
    curve["fees_only_equity"] = capital + (gross_change - fee_daily).cumsum().to_numpy()
    curve["net_equity"] = capital + (gross_change - cost_daily).cumsum().to_numpy()
    curve["drawdown_pct"] = (curve["net_equity"] / curve["net_equity"].cummax() - 1.0) * 100.0
    curve["exposure"] = exposure.to_numpy()
    curve["exposure_pct"] = curve["exposure"] / capital * 100.0
    curve["concurrent_positions"] = positions.to_numpy()
    return curve


def cagr(start: str, end: str, capital: float, ending: float) -> float:
    years = max((pd.Timestamp(end) - pd.Timestamp(start)).days / 365.25, 1 / 365.25)
    if capital <= 0 or ending <= 0:
        return np.nan
    return ((ending / capital) ** (1 / years) - 1) * 100.0


def metrics(
    capacity_id: str,
    trades: pd.DataFrame,
    orders: pd.DataFrame,
    capital: float,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    selected = trades.copy()
    if start:
        selected = selected[pd.to_datetime(selected["entry_date"]) >= pd.Timestamp(start)]
    if end:
        selected = selected[pd.to_datetime(selected["exit_date"]) <= pd.Timestamp(end)]
    selected_orders = orders[orders["trade_id"].isin(selected["trade_id"])] if not orders.empty else pd.DataFrame()
    if selected.empty:
        return {
            "capacity_variant_id": capacity_id, "start_date": start or "", "end_date": end or "",
            "gross_return_pct": 0.0, "net_return_fees_only_pct": 0.0, "net_return_fees_slippage_pct": 0.0,
            "CAGR": 0.0, "max_drawdown_pct": 0.0, "trade_count": 0, "order_count": 0,
            "win_rate": np.nan, "average_trade_return": np.nan, "worst_trade_return": np.nan,
            "turnover": 0.0, "cost_drag_pct": 0.0, "average_exposure_pct": 0.0,
            "max_exposure_pct": 0.0, "max_concurrent_positions": 0, "return_drawdown_score": np.nan,
        }
    curve = daily_curve(selected, selected_orders, capital, start, end)
    actual_start = str(curve["date"].min().date())
    actual_end = str(curve["date"].max().date())
    gross_end = float(curve["gross_equity"].iloc[-1])
    fees_end = float(curve["fees_only_equity"].iloc[-1])
    net_end = float(curve["net_equity"].iloc[-1])
    net_return = (net_end / capital - 1.0) * 100.0
    dd = float(curve["drawdown_pct"].min())
    returns = pd.to_numeric(selected["gross_return_pct"], errors="coerce")
    return {
        "capacity_variant_id": capacity_id,
        "start_date": actual_start,
        "end_date": actual_end,
        "gross_return_pct": round((gross_end / capital - 1.0) * 100.0, 4),
        "net_return_fees_only_pct": round((fees_end / capital - 1.0) * 100.0, 4),
        "net_return_fees_slippage_pct": round(net_return, 4),
        "CAGR": round(cagr(actual_start, actual_end, capital, net_end), 4),
        "max_drawdown_pct": round(dd, 4),
        "trade_count": len(selected),
        "order_count": len(selected_orders),
        "win_rate": round(float((returns > 0).mean() * 100.0), 4),
        "average_trade_return": round(float(returns.mean()), 4),
        "worst_trade_return": round(float(returns.min()), 4),
        "turnover": round(float(selected_orders["gross_turnover"].sum()), 2),
        "cost_drag_pct": round((gross_end - net_end) / capital * 100.0, 4),
        "average_exposure_pct": round(float(curve["exposure_pct"].mean()), 4),
        "max_exposure_pct": round(float(curve["exposure_pct"].max()), 4),
        "max_concurrent_positions": int(curve["concurrent_positions"].max()),
        "return_drawdown_score": round(net_return / abs(dd), 4) if dd else np.nan,
    }


def dd_band(dd: float) -> str:
    value = abs(dd)
    if value < 10:
        return "DD_LT_10"
    if value < 15:
        return "DD_10_TO_15"
    if value < 20:
        return "DD_15_TO_20"
    if value < 25:
        return "DD_20_TO_25"
    return "DD_GT_25"


def aggregate_validation(rows: pd.DataFrame) -> str:
    if rows.empty:
        return "BLOCK"
    profitable = int((rows["net_return_fees_slippage_pct"] > 0).sum())
    total = len(rows)
    net = float(rows["net_return_fees_slippage_pct"].sum())
    if profitable / total >= 0.6 and net > 0:
        return "PASS"
    if profitable / total >= 0.4 and net > 0:
        return "WATCH"
    return "BLOCK"


def old_pool_common_period(super_row: dict[str, Any], trades: pd.DataFrame, orders: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    old_curve = read_csv(INPUTS["old_pool_a_replay_equity"])
    old_trades = read_csv(INPUTS["old_pool_a_replay_trades"])
    if old_curve.empty or old_trades.empty:
        return pd.DataFrame(), "OLD_POOL_A_COMMON_PERIOD_UNAVAILABLE"
    old_curve["Date"] = pd.to_datetime(old_curve["Date"])
    period_start = max(pd.Timestamp(super_row["start_date"]), pd.Timestamp("2020-01-01"), old_curve["Date"].min())
    period_end = min(pd.Timestamp(super_row["end_date"]), old_curve["Date"].max())
    old_window = old_curve[(old_curve["Date"] >= period_start) & (old_curve["Date"] <= period_end)].copy()
    if old_window.empty:
        return pd.DataFrame(), "OLD_POOL_A_COMMON_PERIOD_UNAVAILABLE"
    old_start_equity = float(old_window["Total_Equity"].iloc[0])
    old_end_equity = float(old_window["Total_Equity"].iloc[-1])
    old_return = (old_end_equity / old_start_equity - 1.0) * 100.0
    old_dd = float((old_window["Total_Equity"] / old_window["Total_Equity"].cummax() - 1.0).min() * 100.0)
    old_count = int(
        (
            (pd.to_datetime(old_trades["entry_date"]) >= period_start)
            & (pd.to_datetime(old_trades["exit_date"]) <= period_end)
        ).sum()
    )
    old_cagr = cagr(str(period_start.date()), str(period_end.date()), old_start_equity, old_end_equity)
    capacity_id = str(super_row["capacity_variant_id"])
    capital = float(super_row["research_capital"])
    super_metric = metrics(capacity_id, trades, orders, capital, str(period_start.date()), str(period_end.date()))
    comparison = pd.DataFrame(
        [
            {
                "strategy_id": "SUPERTREND_V2",
                "period_start": period_start.date().isoformat(),
                "period_end": period_end.date().isoformat(),
                "net_return_fees_slippage_pct": super_metric["net_return_fees_slippage_pct"],
                "CAGR": super_metric["CAGR"],
                "max_drawdown_pct": super_metric["max_drawdown_pct"],
                "trade_count": super_metric["trade_count"],
                "return_drawdown_score": super_metric["return_drawdown_score"],
                "caveat": "Current verified delivery fees plus 10 bps; daily MTM; current-available universe.",
            },
            {
                "strategy_id": "OLD_POOL_A_CERTIFIED_ARCHIVE",
                "period_start": period_start.date().isoformat(),
                "period_end": period_end.date().isoformat(),
                "net_return_fees_slippage_pct": round(old_return, 4),
                "CAGR": round(old_cagr, 4),
                "max_drawdown_pct": round(old_dd, 4),
                "trade_count": old_count,
                "return_drawdown_score": round(old_return / abs(old_dd), 4) if old_dd else np.nan,
                "caveat": "Exact certified archived daily MTM replay; archived 0.15% friction, not current verified fee model; reference only.",
            },
        ]
    )
    super_score = float(super_metric["return_drawdown_score"])
    old_score = float(old_return / abs(old_dd)) if old_dd else np.nan
    if super_metric["net_return_fees_slippage_pct"] > old_return and super_score > old_score:
        verdict = "SUPERTREND_BETTER_RETURN_AND_DRAWDOWN_EFFICIENCY"
    elif old_return > super_metric["net_return_fees_slippage_pct"] and super_score > old_score:
        verdict = "OLD_POOL_A_HIGHER_RETURN_SUPERTREND_BETTER_DRAWDOWN_EFFICIENCY"
    elif old_return > super_metric["net_return_fees_slippage_pct"]:
        verdict = "OLD_POOL_A_HIGHER_RETURN_AND_DRAWDOWN_EFFICIENCY"
    else:
        verdict = "MIXED_COMMON_PERIOD_RESULT"
    return comparison, verdict


def report_text(
    performance: pd.DataFrame,
    exposure: pd.DataFrame,
    champions: pd.DataFrame,
    common: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    ready = readiness.iloc[0]
    unlevered = champions[champions["candidate_type"] == "BEST_DEPLOYABLE_UNLEVERED"]
    leveraged = champions[champions["candidate_type"] == "BEST_LEVERAGE_DIAGNOSTIC"]
    higher = performance[
        (performance["capacity_group"] == "HIGHER_CAPITAL_UNLEVERED")
    ].sort_values("net_return_fees_slippage_pct", ascending=False).head(1)
    return f"""# Supertrend v2 Capital-Capacity Frontier

Research-only capacity study. No live trading, broker call, order placement, production-state mutation, archive overwrite, or root `data_cache` overwrite occurred.

## Executive Verdict
- Final label: `{ready['final_capacity_label']}`
- Best unlevered: `{ready['best_unlevered_candidate']}` at `{ready['best_unlevered_net_return_fees_slippage_pct']}%` net / `{ready['best_unlevered_max_drawdown_pct']}%` DD
- Best leverage diagnostic: `{ready['best_leverage_diagnostic_candidate']}` at `{ready['best_leverage_diagnostic_net_return_fees_slippage_pct']}%` net
- Old Pool A verdict: `{ready['supertrend_vs_old_pool_a_verdict']}`

## Why 400% Appeared
The original unconstrained diagnostic measured roughly 31L-33.5L exposure against 10L capital. Its return percentage therefore embedded approximately 3x exposure. The frontier separates position count, position notional, capital, and leverage explicitly.

## Was 400% Pure Leverage Artifact?
The 400% percentage return is not deployable at 10L without leverage. Higher unlevered capital can accept more signals and scale absolute profit, but return is divided by the larger capital base. Persistent positive unlevered returns indicate genuine trend edge; retaining approximately 400% on a 10L denominator requires leverage and remains non-deployable.

## Best Deployable Unlevered Candidate
{markdown_table(unlevered)}

## Best Higher-Capital Candidate
{markdown_table(higher)}

## Research-Only Leverage Diagnostic
{markdown_table(leveraged)}

## Exposure Audit
{markdown_table(exposure.sort_values("max_exposure_pct", ascending=False), 25)}

## Old Pool A Common-Period Comparison
{markdown_table(common)}

The comparison uses the exact overlapping dates and daily MTM curves. Old Pool A uses its certified archived 0.15% friction model, while Supertrend uses current verified delivery fees plus 10 bps, so it is fair on time and drawdown but not perfectly cost-model-identical.

## Can Drawdown Be Relaxed Safely?
Drawdown bands are descriptive, not permission. A higher-capital or resized unlevered configuration may accept more signals without leverage, but any relaxation still requires OOS/WF and stress not BLOCK. Leverage diagnostics cannot become deployable candidates.

## Standalone Arena and Future Role
The best unlevered candidate may remain standalone Arena-eligible if exposure, OOS/WF, and stress gates pass. The strongest interaction hypothesis remains Supertrend as a Price Action exit overlay.

## Why Promotion, Tiny Paper, and Live Remain Blocked
PIT universe membership, common cost-model parity, interaction proof, and live execution proof remain incomplete. All permissions remain false.

## Exact Next Task
`{ready['exact_next_task']}`

## Hard Warning
{HARD_WARNING}

Generated: {ready['generated_at']}
"""


def update_reference_docs(readiness: pd.DataFrame) -> None:
    row = readiness.iloc[0]
    snippet = (
        "\n\n## Supertrend v2 Capacity Frontier\n"
        f"- Best unlevered: `{row['best_unlevered_candidate']}` at `{row['best_unlevered_net_return_fees_slippage_pct']}%` net / `{row['best_unlevered_max_drawdown_pct']}%` DD\n"
        f"- Best leverage diagnostic: `{row['best_leverage_diagnostic_candidate']}` at `{row['best_leverage_diagnostic_net_return_fees_slippage_pct']}%` net; not deployable.\n"
        f"- Old Pool A common-period verdict: `{row['supertrend_vs_old_pool_a_verdict']}`\n"
        f"- Final label: `{row['final_capacity_label']}`\n"
        "- Promotion, tiny paper, production, and live routing remain blocked.\n"
        f"- Next task: `{row['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "SUPERTREND_ARENA_ADAPTER_V2.md",
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Supertrend v2 Capacity Frontier"
        if marker in text:
            text = text.split(marker)[0].rstrip() + snippet
        else:
            text = text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    inventory = source_inventory()
    required = inventory[inventory["source_name"].isin(["snapshot_ohlcv", "universal_cost_model", "supertrend_performance"])]
    if required.empty or not required["usable"].all():
        raise RuntimeError("Required Supertrend capacity sources are unavailable.")
    raw = build_raw_signals()
    if raw.empty:
        raise RuntimeError("No raw Supertrend signals rebuilt.")

    payload: dict[str, tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]] = {}
    performance_rows = []
    exposure_rows = []
    audit_rows = []
    for variant, _period, _multiplier in FIXED_VARIANTS:
        for cfg in capacity_configs():
            trades, audit = apply_capacity(raw, variant, cfg)
            orders = build_orders(trades)
            capacity_id = f"{variant}__{cfg['config_id']}"
            metric = metrics(capacity_id, trades, orders, cfg["capital"])
            max_cap = cfg["capital"] * cfg["leverage"]
            exposure_pass = metric["max_exposure_pct"] <= cfg["leverage"] * 100.0 + 0.001
            implied_leverage = metric["max_exposure_pct"] / 100.0
            deployable = cfg["leverage"] == 1.0 and exposure_pass
            metric.update(
                {
                    "supertrend_variant": variant,
                    "capacity_group": cfg["group"],
                    "research_capital": cfg["capital"],
                    "position_notional": cfg["notional"],
                    "max_positions_rule": cfg["max_positions"],
                    "exposure_multiple_cap": cfg["leverage"],
                    "deployable_unlevered": deployable,
                    "leverage_diagnostic": cfg["leverage"] > 1.0,
                    "drawdown_budget_band": dd_band(metric["max_drawdown_pct"]),
                    "promotion_eligible": False,
                }
            )
            performance_rows.append(metric)
            exposure_rows.append(
                {
                    "capacity_variant_id": capacity_id,
                    "average_exposure_pct": metric["average_exposure_pct"],
                    "max_exposure_pct": metric["max_exposure_pct"],
                    "max_concurrent_positions": metric["max_concurrent_positions"],
                    "exposure_pass": exposure_pass,
                    "max_exposure_exceeded": metric["max_exposure_pct"] > 100.001,
                    "implied_leverage": round(implied_leverage, 4),
                    "capital_required": round(cfg["notional"] * metric["max_concurrent_positions"], 2),
                    "research_capital": cfg["capital"],
                    "reason_if_invalid": (
                        "MAX_EXPOSURE_CAP_EXCEEDED"
                        if not exposure_pass
                        else ("EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY" if metric["max_exposure_pct"] > 100.001 else "")
                    ),
                    "caveat": "RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE" if cfg["leverage"] > 1 else "",
                }
            )
            audit_rows.append(audit)
            payload[capacity_id] = (trades, orders, cfg)

    performance = pd.DataFrame(performance_rows)
    exposure = pd.DataFrame(exposure_rows).merge(pd.DataFrame(audit_rows), on="capacity_variant_id", how="left")

    oos_rows = []
    for _, perf in performance.iterrows():
        capacity_id = perf["capacity_variant_id"]
        trades, orders, cfg = payload[capacity_id]
        for year in range(2022, 2027):
            end = f"{year}-12-31" if year < 2026 else str(perf["end_date"])
            metric = metrics(capacity_id, trades, orders, cfg["capital"], f"{year}-01-01", end)
            status = "PASS" if metric["net_return_fees_slippage_pct"] > 0 and metric["trade_count"] >= 20 else (
                "WATCH" if metric["net_return_fees_slippage_pct"] > -5 and metric["trade_count"] >= 5 else "BLOCK"
            )
            oos_rows.append(
                {
                    "capacity_variant_id": capacity_id,
                    "window_id": f"OOS_{year}",
                    "net_return_fees_slippage_pct": metric["net_return_fees_slippage_pct"],
                    "max_drawdown_pct": metric["max_drawdown_pct"],
                    "trade_count": metric["trade_count"],
                    "status": status,
                    "caveat": "2026 partial." if year == 2026 else "",
                }
            )
    oos_frame = pd.DataFrame(oos_rows)
    validation = oos_frame.groupby("capacity_variant_id").apply(
        lambda group: pd.Series({"oos_status": aggregate_validation(group)})
    ).reset_index()
    performance = performance.merge(validation, on="capacity_variant_id", how="left")

    wf_rows = []
    for _, row in oos_frame.iterrows():
        year = int(str(row["window_id"]).split("_")[-1])
        wf_rows.append(
            {
                "capacity_variant_id": row["capacity_variant_id"],
                "window_id": f"WF_{year}",
                "train_context_start": "2020-01-01",
                "train_context_end": f"{year - 1}-12-31",
                "test_start": f"{year}-01-01",
                "test_end": f"{year}-12-31" if year < 2026 else "LATEST_AVAILABLE",
                "net_return_fees_slippage_pct": row["net_return_fees_slippage_pct"],
                "max_drawdown_pct": row["max_drawdown_pct"],
                "trade_count": row["trade_count"],
                "status": row["status"],
                "parameters_optimized": False,
            }
        )
    wf_frame = pd.DataFrame(wf_rows)
    wf_status = wf_frame.groupby("capacity_variant_id").apply(
        lambda group: pd.Series({"walkforward_status": aggregate_validation(group)})
    ).reset_index()
    performance = performance.merge(wf_status, on="capacity_variant_id", how="left")

    eligible_unlevered = performance[
        performance["deployable_unlevered"]
        & ~performance["oos_status"].eq("BLOCK")
        & ~performance["walkforward_status"].eq("BLOCK")
    ].copy()
    eligible_unlevered["selection_score"] = (
        eligible_unlevered["return_drawdown_score"]
        + eligible_unlevered["net_return_fees_slippage_pct"] * 0.01
    )
    best_unlevered = eligible_unlevered.sort_values(
        ["selection_score", "net_return_fees_slippage_pct"], ascending=False
    ).iloc[0].to_dict()
    leverage_pool = performance[performance["leverage_diagnostic"]].copy()
    best_leverage = leverage_pool.sort_values("net_return_fees_slippage_pct", ascending=False).iloc[0].to_dict()

    stress_rows = []
    stress_ids = [best_unlevered["capacity_variant_id"], best_leverage["capacity_variant_id"]]
    for capacity_id in stress_ids:
        trades, orders, cfg = payload[capacity_id]
        base = performance[performance["capacity_variant_id"] == capacity_id].iloc[0]
        for bps in [20.0, 30.0, 50.0]:
            changed = orders.copy()
            changed["slippage_bps"] = bps
            changed["slippage_cost"] = changed["gross_turnover"] * bps / 10_000.0
            changed["total_execution_cost"] = changed["total_fees"] + changed["slippage_cost"]
            metric = metrics(capacity_id, trades, changed, cfg["capital"])
            stress_rows.append(
                {
                    "capacity_variant_id": capacity_id, "stress_case": f"SLIPPAGE_{int(bps)}BPS",
                    "net_return_fees_slippage_pct": metric["net_return_fees_slippage_pct"],
                    "max_drawdown_pct": metric["max_drawdown_pct"],
                    "status": "PASS" if metric["net_return_fees_slippage_pct"] > 0 else "BLOCK",
                    "caveat": "",
                }
            )
        cost_map = orders.groupby("trade_id")["total_execution_cost"].sum()
        net = trades.assign(net_pnl=trades["gross_pnl"] - trades["trade_id"].map(cost_map).fillna(0.0))
        for count in [1, 3, 5]:
            removed = set(net.nlargest(count, "net_pnl")["trade_id"])
            kept = trades[~trades["trade_id"].isin(removed)]
            kept_orders = orders[orders["trade_id"].isin(kept["trade_id"])]
            metric = metrics(capacity_id, kept, kept_orders, cfg["capital"])
            stress_rows.append(
                {
                    "capacity_variant_id": capacity_id, "stress_case": f"REMOVE_TOP_{count}_TRADES",
                    "net_return_fees_slippage_pct": metric["net_return_fees_slippage_pct"],
                    "max_drawdown_pct": metric["max_drawdown_pct"],
                    "status": "PASS" if metric["net_return_fees_slippage_pct"] > 0 else "BLOCK",
                    "caveat": "No capital redeployment.",
                }
            )
        net["year"] = pd.to_datetime(net["exit_date"]).dt.year
        best_year = int(net.groupby("year")["net_pnl"].sum().idxmax())
        kept = trades[pd.to_datetime(trades["exit_date"]).dt.year != best_year]
        kept_orders = orders[orders["trade_id"].isin(kept["trade_id"])]
        metric = metrics(capacity_id, kept, kept_orders, cfg["capital"])
        stress_rows.append(
            {
                "capacity_variant_id": capacity_id, "stress_case": "REMOVE_BEST_YEAR",
                "net_return_fees_slippage_pct": metric["net_return_fees_slippage_pct"],
                "max_drawdown_pct": metric["max_drawdown_pct"],
                "status": "PASS" if metric["net_return_fees_slippage_pct"] > 0 else "BLOCK",
                "caveat": f"Removed exit year {best_year}; no capital redeployment.",
            }
        )
    stress = pd.DataFrame(stress_rows)
    stress_status_map = {
        capacity_id: ("BLOCK" if (group["status"] == "BLOCK").any() else "PASS")
        for capacity_id, group in stress.groupby("capacity_variant_id")
    }
    best_unlevered["stress_status"] = stress_status_map.get(best_unlevered["capacity_variant_id"], "BLOCK")
    best_leverage["stress_status"] = stress_status_map.get(best_leverage["capacity_variant_id"], "BLOCK")

    common, old_verdict = old_pool_common_period(
        best_unlevered,
        payload[best_unlevered["capacity_variant_id"]][0],
        payload[best_unlevered["capacity_variant_id"]][1],
    )
    champions = pd.DataFrame(
        [
            {"candidate_type": "BEST_DEPLOYABLE_UNLEVERED", **best_unlevered},
            {"candidate_type": "BEST_LEVERAGE_DIAGNOSTIC", **best_leverage},
        ]
    )
    scalable_unlevered = bool(
        performance[
            (performance["capacity_group"] == "HIGHER_CAPITAL_UNLEVERED")
            & (performance["net_return_fees_slippage_pct"] > 0)
        ].shape[0]
    )
    leverage_artifact = float(best_leverage["net_return_fees_slippage_pct"]) >= 300 and float(best_unlevered["net_return_fees_slippage_pct"]) < 300
    if best_unlevered["stress_status"] != "BLOCK" and best_unlevered["oos_status"] != "BLOCK":
        final_label = "SUPERTREND_V2_CAPACITY_FRONTIER_UNLEVERED_SHADOW_CANDIDATE"
        arena_eligible = True
    elif leverage_artifact and not scalable_unlevered:
        final_label = "SUPERTREND_V2_CAPACITY_FRONTIER_LEVERAGE_ARTIFACT"
        arena_eligible = False
    elif scalable_unlevered:
        final_label = "SUPERTREND_V2_CAPACITY_FRONTIER_WATCH"
        arena_eligible = False
    else:
        final_label = "SUPERTREND_V2_CAPACITY_FRONTIER_BLOCKED"
        arena_eligible = False
    readiness = pd.DataFrame(
        [
            {
                "capacity_frontier_created": True,
                "best_unlevered_candidate": best_unlevered["capacity_variant_id"],
                "best_unlevered_net_return_fees_slippage_pct": best_unlevered["net_return_fees_slippage_pct"],
                "best_unlevered_max_drawdown_pct": best_unlevered["max_drawdown_pct"],
                "best_unlevered_cagr": best_unlevered["CAGR"],
                "best_unlevered_exposure_pass": True,
                "best_leverage_diagnostic_candidate": best_leverage["capacity_variant_id"],
                "best_leverage_diagnostic_net_return_fees_slippage_pct": best_leverage["net_return_fees_slippage_pct"],
                "leverage_diagnostic_not_deployable": True,
                "old_pool_a_common_period_comparison_created": not common.empty,
                "supertrend_vs_old_pool_a_verdict": old_verdict,
                "final_capacity_label": final_label,
                "arena_rank_eligible": arena_eligible,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "exact_next_task": "BUILD_STRATEGY_INTERACTION_ARENA_V0_1",
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )
    report = report_text(performance, exposure, champions, common, readiness)
    for path, frame in [
        (SOURCE_OUT, inventory),
        (CONTRACT_OUT, capacity_contract()),
        (GRID_OUT, variant_grid()),
        (PERF_OUT, performance),
        (EXPOSURE_OUT, exposure),
        (OOS_OUT, oos_frame),
        (WF_OUT, wf_frame),
        (STRESS_OUT, stress),
        (COMMON_OUT, common),
        (CHAMPIONS_OUT, champions),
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
