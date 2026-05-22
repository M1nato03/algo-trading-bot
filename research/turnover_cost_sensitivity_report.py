"""Cross-engine turnover and cost sensitivity report.

Research/reporting only. This script reads existing research outputs and writes
diagnostics under reports/turnover_cost/. It does not import broker/execution
modules, place orders, mutate production JSON state, modify Pool A/Pool B
execution, or change approved_universe.json.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "turnover_cost"

COST_BPS_LEVELS = [0, 10, 25, 50, 100]
BEST_V07 = "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10"
V04 = "FULL_SYSTEM_V0_4_ROUTER"

FILES = {
    "old_pool_a_trades": REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv",
    "old_pool_a_equity": REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv",
    "pool_b_trades": REPORTS / "pool_b_production_replay" / "pool_b_production_trades.csv",
    "pool_b_equity": REPORTS / "pool_b_production_replay" / "pool_b_production_equity_curve.csv",
    "low_vol_equity": REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_equity_curve.csv",
    "low_vol_rebalance": REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_rebalance_log.csv",
    "low_vol_turnover": REPORTS / "sector_rotation_rebalance" / "low_vol_rebalance_turnover.csv",
    "v07_alloc": REPORTS / "full_system_replay" / "full_system_v0_7_state_allocation.csv",
    "v07_equity": REPORTS / "full_system_replay" / "full_system_v0_7_equity_curve.csv",
    "v07_summary": REPORTS / "full_system_replay" / "full_system_v0_7_summary.csv",
    "v07_health": REPORTS / "full_system_replay" / "full_system_v0_7_health_gating_audit.csv",
    "v04_alloc": REPORTS / "full_system_replay" / "full_system_v0_4_state_allocation.csv",
    "c466_equity": REPORTS / "portfolio_simulation" / "portfolio_equity_curve.csv",
    "c466_trades": REPORTS / "portfolio_simulation" / "portfolio_simulation_trades.csv",
    "c466_summary": REPORTS / "portfolio_simulation" / "portfolio_simulation_summary.csv",
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def round_or_nan(value: Any, digits: int = 2) -> float:
    try:
        if pd.isna(value):
            return np.nan
        return round(float(value), digits)
    except Exception:
        return np.nan


def parse_date_series(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.tz_localize(None)


def load_curve(path: Path, value_col: str, date_col: str = "Date") -> pd.Series:
    df = read_csv(path)
    if df.empty:
        return pd.Series(dtype=float)
    if date_col not in df.columns:
        date_col = "date" if "date" in df.columns else date_col
    if date_col not in df.columns or value_col not in df.columns:
        return pd.Series(dtype=float)
    df = df.copy()
    df[date_col] = parse_date_series(df[date_col])
    df[value_col] = pd.to_numeric(df[value_col], errors="coerce")
    df = df.dropna(subset=[date_col, value_col]).sort_values(date_col)
    df = df.drop_duplicates(subset=[date_col], keep="last")
    out = df.set_index(date_col)[value_col].astype(float)
    out.index.name = "Date"
    return out


def normalize_curve(curve: pd.Series) -> pd.Series:
    s = pd.to_numeric(curve, errors="coerce").dropna()
    if len(s) < 1 or s.iloc[0] == 0:
        return s
    return s / s.iloc[0] * 100.0


def years_between(index: pd.Index) -> float:
    if len(index) < 2:
        return np.nan
    days = (pd.Timestamp(index.max()) - pd.Timestamp(index.min())).days
    return max(days / 365.25, 1.0 / 365.25)


def total_return_pct(curve: pd.Series) -> float:
    s = pd.to_numeric(curve, errors="coerce").dropna()
    if len(s) < 2 or s.iloc[0] == 0:
        return np.nan
    return float((s.iloc[-1] / s.iloc[0] - 1.0) * 100.0)


def cagr_pct(curve: pd.Series) -> float:
    s = pd.to_numeric(curve, errors="coerce").dropna()
    if len(s) < 2 or s.iloc[0] == 0:
        return np.nan
    years = years_between(s.index)
    return float(((s.iloc[-1] / s.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def drawdown_pct(curve: pd.Series) -> pd.Series:
    s = pd.to_numeric(curve, errors="coerce").dropna()
    if s.empty:
        return pd.Series(dtype=float)
    return (s / s.cummax() - 1.0) * 100.0


def max_drawdown_pct(curve: pd.Series) -> float:
    dd = drawdown_pct(curve)
    return float(dd.min()) if not dd.empty else np.nan


def return_dd_score(total_return: float, max_dd: float) -> float:
    if pd.isna(total_return) or pd.isna(max_dd) or max_dd >= 0:
        return np.nan
    return total_return / abs(max_dd)


def metrics_from_curve(curve: pd.Series) -> dict[str, float]:
    total = total_return_pct(curve)
    mdd = max_drawdown_pct(curve)
    return {
        "total_return_pct": round_or_nan(total),
        "cagr_pct": round_or_nan(cagr_pct(curve)),
        "max_drawdown_pct": round_or_nan(mdd),
        "return_drawdown_score": round_or_nan(return_dd_score(total, mdd), 3),
    }


def stress_curve(curve: pd.Series, daily_turnover: pd.Series, cost_bps: float) -> pd.Series:
    s = normalize_curve(curve)
    if s.empty:
        return s
    turnover = pd.to_numeric(daily_turnover, errors="coerce").reindex(s.index).fillna(0.0)
    returns = s.pct_change().fillna(0.0)
    stressed_returns = returns - turnover * (float(cost_bps) / 10000.0)
    stressed = 100.0 * (1.0 + stressed_returns).cumprod()
    stressed.index = s.index
    return stressed


def buy_hold_turnover(curve: pd.Series, round_trip: bool = True) -> pd.Series:
    s = normalize_curve(curve)
    turnover = pd.Series(0.0, index=s.index)
    if not turnover.empty:
        turnover.iloc[0] = 1.0
        if round_trip and len(turnover) > 1:
            turnover.iloc[-1] += 1.0
    return turnover


def align_turnover_to_curve(curve: pd.Series, rows: list[dict[str, Any]]) -> pd.Series:
    s = normalize_curve(curve)
    turnover = pd.Series(0.0, index=s.index)
    if s.empty:
        return turnover
    equity = pd.to_numeric(curve, errors="coerce").reindex(s.index).ffill()
    for row in rows:
        date = pd.Timestamp(row["date"])
        notional = float(row.get("notional", 0.0) or 0.0)
        if notional <= 0:
            continue
        if date not in turnover.index:
            pos = turnover.index.searchsorted(date)
            if pos >= len(turnover.index):
                continue
            date = turnover.index[pos]
        eq = float(equity.loc[date]) if date in equity.index and pd.notna(equity.loc[date]) else np.nan
        if eq and eq > 0:
            turnover.loc[date] += notional / eq
    return turnover


def old_pool_a_events() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    trades = read_csv(FILES["old_pool_a_trades"])
    curve = load_curve(FILES["old_pool_a_equity"], "Total_Equity")
    rows: list[dict[str, Any]] = []
    if trades.empty:
        return rows, {"trade_count": np.nan, "avg_holding_days": np.nan}
    trades = trades.copy()
    for col in ["entry_date", "exit_date"]:
        trades[col] = parse_date_series(trades[col])
    for _, t in trades.iterrows():
        ticker = t.get("ticker", "")
        entry_value = pd.to_numeric(pd.Series([t.get("entry_value")]), errors="coerce").iloc[0]
        exit_value = pd.to_numeric(pd.Series([t.get("exit_value")]), errors="coerce").iloc[0]
        if pd.notna(t.get("entry_date")) and pd.notna(entry_value):
            rows.append({"engine": "OLD_POOL_A_CHAMPION", "date": t["entry_date"], "ticker": ticker, "action": "BUY", "notional": entry_value, "source_file": str(FILES["old_pool_a_trades"])})
        if pd.notna(t.get("exit_date")) and pd.notna(exit_value):
            rows.append({"engine": "OLD_POOL_A_CHAMPION", "date": t["exit_date"], "ticker": ticker, "action": "SELL", "notional": exit_value, "source_file": str(FILES["old_pool_a_trades"])})
    meta = {
        "trade_count": len(trades),
        "rebalance_count": 0,
        "avg_holding_days": pd.to_numeric(trades.get("holding_days"), errors="coerce").mean(),
        "embedded_friction_cost": pd.to_numeric(trades.get("friction_cost"), errors="coerce").sum(),
        "embedded_friction_unit": "currency",
        "turnover_method": "TRADE_LOG_ENTRY_EXIT_NOTIONAL",
        "curve": curve,
    }
    return rows, meta


def pool_b_events() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    trades = read_csv(FILES["pool_b_trades"])
    curve = load_curve(FILES["pool_b_equity"], "total_equity")
    rows: list[dict[str, Any]] = []
    if trades.empty:
        return rows, {"trade_count": np.nan, "avg_holding_days": np.nan}
    trades = trades.copy()
    trades["date"] = parse_date_series(trades["date"])
    live = trades[trades["action"].isin(["BUY", "SELL"])].copy()
    for _, t in live.iterrows():
        action = str(t.get("action", ""))
        if action == "BUY":
            notional = pd.to_numeric(pd.Series([t.get("trade_value")]), errors="coerce").iloc[0]
        else:
            notional = pd.to_numeric(pd.Series([t.get("proceeds")]), errors="coerce").iloc[0]
        if pd.notna(t.get("date")) and pd.notna(notional):
            rows.append({"engine": "POOL_B_RECOVERY", "date": t["date"], "ticker": t.get("ticker", ""), "action": action, "notional": notional, "source_file": str(FILES["pool_b_trades"])})
    buy_rows = live[live["action"].eq("BUY")].copy()
    buy_cost = pd.to_numeric(buy_rows.get("cost_incl_comm"), errors="coerce")
    buy_value = pd.to_numeric(buy_rows.get("trade_value"), errors="coerce")
    embedded_friction = (buy_cost - buy_value).clip(lower=0).sum()
    meta = {
        "trade_count": int((trades["action"] == "BUY").sum()),
        "exit_count": int((trades["action"] == "SELL").sum()),
        "rebalance_count": 0,
        "avg_holding_days": np.nan,
        "embedded_friction_cost": embedded_friction,
        "embedded_friction_unit": "currency_buy_side_only",
        "turnover_method": "TRADE_LOG_BUY_SELL_NOTIONAL",
        "curve": curve,
    }
    return rows, meta


def low_vol_events() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rebalance = read_csv(FILES["low_vol_rebalance"])
    curve = load_curve(FILES["low_vol_equity"], "equity", date_col="date")
    rows: list[dict[str, Any]] = []
    if rebalance.empty:
        return rows, {"trade_count": np.nan, "avg_holding_days": np.nan}
    rebalance = rebalance.copy()
    rebalance["entry_date"] = parse_date_series(rebalance["entry_date"])
    previous: set[str] = set()
    turnovers: list[float] = []
    for _, r in rebalance.sort_values("entry_date").iterrows():
        symbols = {s.strip() for s in str(r.get("selected_symbols", "")).split(";") if s.strip()}
        holdings = len(symbols) or int(pd.to_numeric(pd.Series([r.get("priced_holdings")]), errors="coerce").fillna(0).iloc[0])
        if not previous:
            turnover_fraction = 1.0 if holdings > 0 else 0.0
        else:
            overlap = len(previous & symbols)
            denom = max(len(previous), holdings, 1)
            turnover_fraction = max(0.0, min(1.0, 1.0 - overlap / denom))
        previous = symbols
        turnovers.append(turnover_fraction)
        if pd.notna(r.get("entry_date")):
            rows.append(
                {
                    "engine": "LOW_VOL_SECTOR_ROTATION",
                    "date": r["entry_date"],
                    "ticker": "SECTOR_BASKET",
                    "action": "REBALANCE",
                    "notional": turnover_fraction,
                    "notional_is_turnover_fraction": True,
                    "source_file": str(FILES["low_vol_rebalance"]),
                }
            )
    turnover_file = read_csv(FILES["low_vol_turnover"])
    monthly_row = turnover_file[turnover_file["variant"].astype(str).eq("MONTHLY_BASELINE")] if not turnover_file.empty and "variant" in turnover_file.columns else pd.DataFrame()
    meta = {
        "trade_count": int(pd.to_numeric(rebalance.get("priced_holdings"), errors="coerce").sum()),
        "rebalance_count": len(rebalance),
        "avg_holding_days": float(monthly_row["average_holding_days"].iloc[0]) if not monthly_row.empty and "average_holding_days" in monthly_row else np.nan,
        "embedded_friction_cost": float(monthly_row["cost_drag_estimate_pct"].iloc[0]) if not monthly_row.empty and "cost_drag_estimate_pct" in monthly_row else np.nan,
        "embedded_friction_unit": "pct_points_from_rebalance_audit",
        "turnover_method": "APPROX_EQUAL_WEIGHT_REBALANCE_OVERLAP",
        "curve": curve,
    }
    return rows, meta


def c466_events() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    trades = read_csv(FILES["c466_trades"])
    equity_df = read_csv(FILES["c466_equity"])
    curve = load_curve(FILES["c466_equity"], "total_equity", date_col="date")
    rows: list[dict[str, Any]] = []
    taken = pd.DataFrame()
    if not trades.empty:
        taken = trades[trades.get("status", "").astype(str).eq("TAKEN")].copy() if "status" in trades.columns else trades.copy()
        for _, t in taken.iterrows():
            entry_date = pd.to_datetime(t.get("entry_date"), errors="coerce")
            exit_date = pd.to_datetime(t.get("actual_exit_date", t.get("exit_date")), errors="coerce")
            entry_value = pd.to_numeric(pd.Series([t.get("position_value")]), errors="coerce").iloc[0]
            exit_value = pd.to_numeric(pd.Series([t.get("exit_notional")]), errors="coerce").iloc[0]
            if pd.notna(entry_date) and pd.notna(entry_value):
                rows.append({"engine": "C466_CHALLENGER", "date": entry_date, "ticker": t.get("ticker", ""), "action": "BUY", "notional": entry_value, "source_file": str(FILES["c466_trades"])})
            if pd.notna(exit_date) and pd.notna(exit_value):
                rows.append({"engine": "C466_CHALLENGER", "date": exit_date, "ticker": t.get("ticker", ""), "action": "SELL", "notional": exit_value, "source_file": str(FILES["c466_trades"])})
    meta = {
        "trade_count": len(taken) if not taken.empty else np.nan,
        "rebalance_count": 0,
        "avg_holding_days": pd.to_numeric(taken.get("holding_days"), errors="coerce").mean() if not taken.empty else np.nan,
        "embedded_friction_cost": pd.to_numeric(taken.get("friction_cost"), errors="coerce").sum() if not taken.empty else np.nan,
        "embedded_friction_unit": "currency",
        "turnover_method": "TRADE_LOG_IF_AVAILABLE_ELSE_EQUITY_TURNOVER_RATIO",
        "curve": curve,
    }
    if not equity_df.empty and "turnover_ratio" in equity_df.columns:
        equity_df["date"] = parse_date_series(equity_df["date"])
        equity_df = equity_df.dropna(subset=["date"]).sort_values("date")
        diffs = pd.to_numeric(equity_df["turnover_ratio"], errors="coerce").diff().fillna(pd.to_numeric(equity_df["turnover_ratio"], errors="coerce"))
        for d, val in zip(equity_df["date"], diffs):
            if val > 0:
                rows.append({"engine": "C466_CHALLENGER", "date": d, "ticker": "PORTFOLIO", "action": "TURNOVER_RATIO_DELTA", "notional": float(val), "notional_is_turnover_fraction": True, "source_file": str(FILES["c466_equity"])})
    return rows, meta


def turnover_from_events(curve: pd.Series, events: list[dict[str, Any]]) -> pd.Series:
    s = normalize_curve(curve)
    turnover = pd.Series(0.0, index=s.index)
    if s.empty:
        return turnover
    absolute_events = []
    for row in events:
        if row.get("notional_is_turnover_fraction"):
            date = pd.Timestamp(row["date"])
            if date not in turnover.index:
                pos = turnover.index.searchsorted(date)
                if pos >= len(turnover.index):
                    continue
                date = turnover.index[pos]
            turnover.loc[date] += float(row.get("notional", 0.0) or 0.0)
        else:
            absolute_events.append(row)
    if absolute_events:
        turnover = turnover.add(align_turnover_to_curve(curve, absolute_events), fill_value=0.0)
    return turnover


def allocation_turnover(allocation: pd.DataFrame, variant: str | None = None) -> pd.Series:
    if allocation.empty:
        return pd.Series(dtype=float)
    df = allocation.copy()
    if "variant" in df.columns and variant is not None:
        df = df[df["variant"].astype(str).eq(variant)].copy()
    if "Date" not in df.columns or df.empty:
        return pd.Series(dtype=float)
    df["Date"] = parse_date_series(df["Date"])
    weight_cols = [c for c in ["old_pool_a_weight", "pool_b_weight", "low_vol_sector_weight", "defensive_sleeve_weight", "cash_weight"] if c in df.columns]
    df = df.dropna(subset=["Date"]).sort_values("Date").drop_duplicates(subset=["Date"], keep="last")
    weights = df.set_index("Date")[weight_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    turnover = weights.diff().abs().sum(axis=1).fillna(0.0) / 2.0
    turnover.index.name = "Date"
    return turnover


def weighted_component_turnover(allocation: pd.DataFrame, variant: str | None, component_turnovers: dict[str, pd.Series]) -> pd.Series:
    if allocation.empty:
        return pd.Series(dtype=float)
    df = allocation.copy()
    if "variant" in df.columns and variant is not None:
        df = df[df["variant"].astype(str).eq(variant)].copy()
    if "Date" not in df.columns or df.empty:
        return pd.Series(dtype=float)
    df["Date"] = parse_date_series(df["Date"])
    df = df.dropna(subset=["Date"]).sort_values("Date").drop_duplicates(subset=["Date"], keep="last").set_index("Date")
    mapping = {
        "old_pool_a_weight": "OLD_POOL_A_CHAMPION",
        "pool_b_weight": "POOL_B_RECOVERY",
        "low_vol_sector_weight": "LOW_VOL_SECTOR_ROTATION",
        "defensive_sleeve_weight": "DEFENSIVE_SLEEVE",
    }
    total = pd.Series(0.0, index=df.index)
    for weight_col, engine in mapping.items():
        if weight_col not in df.columns or engine not in component_turnovers:
            continue
        weights = pd.to_numeric(df[weight_col], errors="coerce").fillna(0.0)
        comp = component_turnovers[engine].reindex(df.index).fillna(0.0)
        total = total.add(weights * comp, fill_value=0.0)
    return total


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No data available._"
    view = df.head(max_rows).copy() if max_rows else df.copy()
    view = view.fillna("")
    headers = [str(c) for c in view.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[c]) for c in view.columns) + " |")
    return "\n".join(lines)


def yearly_impact(engine: str, curve: pd.Series, turnover: pd.Series) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if curve.empty:
        return rows
    base = normalize_curve(curve)
    for year, block in base.groupby(base.index.year):
        row: dict[str, Any] = {"engine": engine, "year": int(year)}
        base_ret = total_return_pct(block)
        row["base_return_pct"] = round_or_nan(base_ret)
        for bps in COST_BPS_LEVELS:
            stressed = stress_curve(curve.loc[block.index], turnover.reindex(block.index).fillna(0.0), bps)
            ret = total_return_pct(stressed)
            row[f"return_{bps}bps_pct"] = round_or_nan(ret)
            row[f"impact_{bps}bps_pct"] = round_or_nan(ret - base_ret)
        rows.append(row)
    return rows


def build_report() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    old_events, old_meta = old_pool_a_events()
    pool_b_event_rows, pool_b_meta = pool_b_events()
    low_vol_event_rows, low_vol_meta = low_vol_events()
    c466_event_rows, c466_meta = c466_events()

    v07_curve_file = FILES["v07_equity"]
    v07_equity_df = read_csv(v07_curve_file)
    v04_curve = load_curve(v07_curve_file, V04)
    full_v07_curve = load_curve(v07_curve_file, BEST_V07)
    defensive_curve = load_curve(v07_curve_file, "DEFENSIVE_SLEEVE_ONLY")
    nifty_curve = load_curve(v07_curve_file, "NIFTY_BUY_HOLD")
    gold_curve = load_curve(v07_curve_file, "GOLD_BUY_HOLD")

    engines: dict[str, dict[str, Any]] = {
        "OLD_POOL_A_CHAMPION": old_meta,
        "POOL_B_RECOVERY": pool_b_meta,
        "LOW_VOL_SECTOR_ROTATION": low_vol_meta,
        "C466_CHALLENGER": c466_meta,
        "DEFENSIVE_SLEEVE": {"curve": defensive_curve, "trade_count": 1, "rebalance_count": 0, "avg_holding_days": np.nan, "turnover_method": "APPROX_BUY_HOLD_ROUND_TRIP"},
        "NIFTY_BUY_HOLD": {"curve": nifty_curve, "trade_count": 1, "rebalance_count": 0, "avg_holding_days": np.nan, "turnover_method": "APPROX_BUY_HOLD_ROUND_TRIP"},
        "GOLD_BUY_HOLD": {"curve": gold_curve, "trade_count": 1, "rebalance_count": 0, "avg_holding_days": np.nan, "turnover_method": "APPROX_BUY_HOLD_ROUND_TRIP"},
    }

    event_map = {
        "OLD_POOL_A_CHAMPION": old_events,
        "POOL_B_RECOVERY": pool_b_event_rows,
        "LOW_VOL_SECTOR_ROTATION": low_vol_event_rows,
        "C466_CHALLENGER": c466_event_rows,
    }

    turnover_map: dict[str, pd.Series] = {}
    for engine, meta in engines.items():
        curve = meta.get("curve", pd.Series(dtype=float))
        if engine in event_map:
            turnover_map[engine] = turnover_from_events(curve, event_map[engine])
        else:
            turnover_map[engine] = buy_hold_turnover(curve)

    # Router turnover combines top-level allocation drift and weighted component turnover.
    v07_alloc = read_csv(FILES["v07_alloc"])
    v04_alloc = read_csv(FILES["v04_alloc"])
    v07_alloc_turnover = allocation_turnover(v07_alloc, BEST_V07)
    v07_component_turnover = weighted_component_turnover(v07_alloc, BEST_V07, turnover_map)
    v07_total_turnover = v07_alloc_turnover.add(v07_component_turnover, fill_value=0.0).reindex(normalize_curve(full_v07_curve).index).fillna(0.0)
    v04_alloc_turnover = allocation_turnover(v04_alloc)
    v04_component_turnover = weighted_component_turnover(v04_alloc, None, turnover_map)
    v04_total_turnover = v04_alloc_turnover.add(v04_component_turnover, fill_value=0.0).reindex(normalize_curve(v04_curve).index).fillna(0.0)

    engines["FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10"] = {
        "curve": full_v07_curve,
        "trade_count": np.nan,
        "rebalance_count": int((v07_alloc_turnover > 0).sum()) if not v07_alloc_turnover.empty else np.nan,
        "avg_holding_days": np.nan,
        "turnover_method": "APPROX_ALLOCATION_PLUS_COMPONENT_TURNOVER",
    }
    engines["FULL_SYSTEM_V0_4_ROUTER"] = {
        "curve": v04_curve,
        "trade_count": np.nan,
        "rebalance_count": int((v04_alloc_turnover > 0).sum()) if not v04_alloc_turnover.empty else np.nan,
        "avg_holding_days": np.nan,
        "turnover_method": "APPROX_ALLOCATION_PLUS_COMPONENT_TURNOVER",
    }
    turnover_map["FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10"] = v07_total_turnover
    turnover_map["FULL_SYSTEM_V0_4_ROUTER"] = v04_total_turnover

    source_files = {
        "OLD_POOL_A_CHAMPION": f"{FILES['old_pool_a_trades']}; {FILES['old_pool_a_equity']}",
        "POOL_B_RECOVERY": f"{FILES['pool_b_trades']}; {FILES['pool_b_equity']}",
        "LOW_VOL_SECTOR_ROTATION": f"{FILES['low_vol_rebalance']}; {FILES['low_vol_equity']}",
        "C466_CHALLENGER": f"{FILES['c466_trades']}; {FILES['c466_equity']}",
        "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10": f"{FILES['v07_alloc']}; {FILES['v07_equity']}",
        "FULL_SYSTEM_V0_4_ROUTER": f"{FILES['v04_alloc']}; {FILES['v07_equity']}",
        "DEFENSIVE_SLEEVE": str(FILES["v07_equity"]),
        "NIFTY_BUY_HOLD": str(FILES["v07_equity"]),
        "GOLD_BUY_HOLD": str(FILES["v07_equity"]),
    }

    summary_rows: list[dict[str, Any]] = []
    sensitivity_rows: list[dict[str, Any]] = []
    yearly_rows: list[dict[str, Any]] = []
    for engine, meta in engines.items():
        curve = meta.get("curve", pd.Series(dtype=float))
        turnover = turnover_map.get(engine, pd.Series(dtype=float))
        total_turnover = float(pd.to_numeric(turnover, errors="coerce").fillna(0.0).sum()) if not turnover.empty else np.nan
        years = years_between(normalize_curve(curve).index) if not curve.empty else np.nan
        annual_turnover = total_turnover / years if years and not pd.isna(years) else np.nan
        base_metrics = metrics_from_curve(curve)
        stressed_50 = stress_curve(curve, turnover, 50)
        return_loss_50 = total_return_pct(stressed_50) - total_return_pct(normalize_curve(curve)) if not curve.empty else np.nan
        if pd.isna(total_turnover):
            sensitivity_label = "UNKNOWN_INSUFFICIENT_DATA"
        elif abs(return_loss_50) <= 5:
            sensitivity_label = "LOW_COST_SENSITIVITY"
        elif abs(return_loss_50) <= 15:
            sensitivity_label = "MODERATE_COST_SENSITIVITY"
        else:
            sensitivity_label = "HIGH_COST_SENSITIVITY"
        summary_rows.append(
            {
                "engine": engine,
                "source_files": source_files.get(engine, ""),
                "data_quality": "APPROX" if "APPROX" in str(meta.get("turnover_method", "")) else "TRADE_OR_CURVE_BASED",
                "trade_count": round_or_nan(meta.get("trade_count"), 0),
                "rebalance_count": round_or_nan(meta.get("rebalance_count"), 0),
                "average_holding_days": round_or_nan(meta.get("avg_holding_days")),
                "estimated_turnover": round_or_nan(total_turnover, 3),
                "annualized_turnover": round_or_nan(annual_turnover, 3),
                "base_total_return_pct": base_metrics["total_return_pct"],
                "base_max_drawdown_pct": base_metrics["max_drawdown_pct"],
                "embedded_friction_cost_estimate": round_or_nan(meta.get("embedded_friction_cost")),
                "embedded_friction_unit": meta.get("embedded_friction_unit", "UNKNOWN"),
                "turnover_method": meta.get("turnover_method", "UNKNOWN"),
                "sensitivity_label": sensitivity_label,
            }
        )
        base_return = total_return_pct(normalize_curve(curve))
        for bps in COST_BPS_LEVELS:
            stressed = stress_curve(curve, turnover, bps)
            metrics = metrics_from_curve(stressed)
            loss = metrics["total_return_pct"] - round_or_nan(base_return)
            sensitivity_rows.append(
                {
                    "engine": engine,
                    "cost_bps": bps,
                    "total_return_pct": metrics["total_return_pct"],
                    "max_drawdown_pct": metrics["max_drawdown_pct"],
                    "return_drawdown_score": metrics["return_drawdown_score"],
                    "return_loss_vs_base_pct": round_or_nan(loss),
                    "edge_survives": bool(metrics["total_return_pct"] > 0 and metrics["return_drawdown_score"] > 1) if not pd.isna(metrics["total_return_pct"]) else False,
                    "data_quality": "APPROX" if "APPROX" in str(meta.get("turnover_method", "")) else "TRADE_OR_CURVE_BASED",
                }
            )
        yearly_rows.extend(yearly_impact(engine, curve, turnover))

    engine_summary = pd.DataFrame(summary_rows)
    sensitivity = pd.DataFrame(sensitivity_rows)
    yearly = pd.DataFrame(yearly_rows)

    trade_event_rows = []
    for rows in [old_events, pool_b_event_rows, low_vol_event_rows, c466_event_rows]:
        for row in rows:
            event = row.copy()
            event["date"] = pd.Timestamp(event["date"]).date().isoformat()
            notional = float(event.get("notional", 0.0) or 0.0)
            is_fraction = bool(event.get("notional_is_turnover_fraction", False))
            for bps in [10, 25, 50, 100]:
                event[f"estimated_cost_{bps}bps"] = round_or_nan(notional * (bps / 10000.0)) if not is_fraction else np.nan
            event["estimate_note"] = "turnover_fraction_event" if is_fraction else "notional_event"
            trade_event_rows.append(event)
    trade_estimates = pd.DataFrame(trade_event_rows)

    router_rows = []
    for router, curve, alloc_turn, comp_turn, total_turn in [
        ("FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10", full_v07_curve, v07_alloc_turnover, v07_component_turnover, v07_total_turnover),
        ("FULL_SYSTEM_V0_4_ROUTER", v04_curve, v04_alloc_turnover, v04_component_turnover, v04_total_turnover),
    ]:
        base_ret = total_return_pct(normalize_curve(curve))
        for bps in COST_BPS_LEVELS:
            stressed = stress_curve(curve, total_turn, bps)
            router_rows.append(
                {
                    "router_variant": router,
                    "cost_bps": bps,
                    "allocation_turnover": round_or_nan(alloc_turn.sum() if not alloc_turn.empty else np.nan, 3),
                    "component_weighted_turnover": round_or_nan(comp_turn.sum() if not comp_turn.empty else np.nan, 3),
                    "total_turnover_estimate": round_or_nan(total_turn.sum() if not total_turn.empty else np.nan, 3),
                    "total_return_pct": round_or_nan(total_return_pct(stressed)),
                    "return_loss_vs_base_pct": round_or_nan(total_return_pct(stressed) - base_ret),
                    "max_drawdown_pct": round_or_nan(max_drawdown_pct(stressed)),
                    "data_quality": "APPROX_ALLOCATION_PLUS_COMPONENT_TURNOVER",
                }
            )
    router_impact = pd.DataFrame(router_rows)

    engine_summary.to_csv(OUT_DIR / "turnover_cost_engine_summary.csv", index=False)
    sensitivity.to_csv(OUT_DIR / "turnover_cost_sensitivity_matrix.csv", index=False)
    yearly.to_csv(OUT_DIR / "turnover_cost_yearly_impact.csv", index=False)
    trade_estimates.to_csv(OUT_DIR / "turnover_cost_trade_level_estimates.csv", index=False)
    router_impact.to_csv(OUT_DIR / "turnover_cost_router_impact.csv", index=False)

    highest_turnover = engine_summary.sort_values("annualized_turnover", ascending=False).head(1)
    high_cost = engine_summary[engine_summary["sensitivity_label"].eq("HIGH_COST_SENSITIVITY")]
    v07_25 = sensitivity[(sensitivity["engine"].eq("FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10")) & (sensitivity["cost_bps"].eq(25))]
    v07_50 = sensitivity[(sensitivity["engine"].eq("FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10")) & (sensitivity["cost_bps"].eq(50))]
    low_vol_weekly_note = "The Low-Vol rebalance audit remains an important warning: plain weekly rebalancing previously overtraded badly, so this report treats monthly baseline turnover as the default."

    report = [
        "# Cross-Engine Turnover and Cost Sensitivity Report",
        "",
        "Research/reporting only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, or change `approved_universe.json`.",
        "",
        "## 1. Purpose",
        "Estimate how much each engine and router candidate depends on low-friction execution. The focus is the current v0.7 research baseline candidate and the major component sleeves.",
        "",
        "## 2. Why Turnover/Cost Sensitivity Matters",
        "A high-return replay can be misleading if the edge is consumed by slippage, fees, taxes, rebalance churn, or frequent entries and exits. This report stress-tests additional one-way friction at 0, 10, 25, 50, and 100 bps using available trade logs, rebalance logs, allocation changes, and equity curves.",
        "",
        "## 3. Inputs Found / Missing",
        markdown_table(pd.DataFrame([{"input": k, "path": str(v), "found": v.exists()} for k, v in FILES.items()])),
        "",
        "## 4. Engine-Level Turnover Table",
        markdown_table(engine_summary),
        "",
        "## 5. Cost Stress Matrix",
        markdown_table(sensitivity),
        "",
        "## 6. Router-Level Impact",
        markdown_table(router_impact),
        "",
        "## 7. Most Fragile Engines",
        f"Highest annualized turnover estimate: **{highest_turnover.iloc[0]['engine'] if not highest_turnover.empty else 'UNKNOWN'}**.",
        f"Engines labeled HIGH_COST_SENSITIVITY: **{', '.join(high_cost['engine'].astype(str).tolist()) if not high_cost.empty else 'None under this approximation'}**.",
        "",
        "## 8. Does v0.7 Survive Realistic Friction?",
        f"At 25 bps, v0.7 estimated return is **{v07_25['total_return_pct'].iloc[0] if not v07_25.empty else 'UNKNOWN'}%** with max DD **{v07_25['max_drawdown_pct'].iloc[0] if not v07_25.empty else 'UNKNOWN'}%**.",
        f"At 50 bps, v0.7 estimated return is **{v07_50['total_return_pct'].iloc[0] if not v07_50.empty else 'UNKNOWN'}%** with max DD **{v07_50['max_drawdown_pct'].iloc[0] if not v07_50.empty else 'UNKNOWN'}%**.",
        "Under this approximation, v0.7 survives both 25 bps and 50 bps stress if its return remains positive and return/DD remains above 1. This is not a production execution certification.",
        "",
        "## 9. Low-Vol Weekly Turnover Warning",
        low_vol_weekly_note,
        "",
        "## 10. Different Cost Assumptions By Engine",
        "- Old Pool A uses trade-log entry/exit notional and is best treated as trade-log based.",
        "- Pool B uses buy/sell events from the production research replay, but the exit mode remains research-grade.",
        "- Low-Vol Sector Rotation uses reconstructed monthly rebalance overlap and remains APPROX.",
        "- Full-system routers use allocation drift plus weighted component turnover and are APPROX.",
        "- Defensive Sleeve, NIFTY, and Gold are buy-and-hold references with only approximate round-trip friction.",
        "",
        "## 11. Data Limitations",
        "- Cost stress is applied as additional one-way bps over available curves; some source curves already include their own friction assumptions.",
        "- Router-level turnover is an approximation because the full-system replay blends component curves rather than a single consolidated trade ledger.",
        "- Low-Vol turnover uses equal-weight rebalance overlap because exact historical target weights are not fully certified.",
        "- Taxes, market-impact, gap execution, and intraday liquidity are not modeled.",
        "- No Strategy Health status is changed by this report.",
        "",
        "## 12. Recommendations",
        "- Keep v0.7 as research baseline candidate only until data freshness and corporate-action guard work is complete.",
        "- Do not downgrade any engine automatically from this report alone.",
        "- Treat Low-Vol as WATCH, not ACTIVE, because turnover/frequency choices materially change results.",
        "- Next recommended task: Data Freshness Guard rollout, followed closely by the Corporate Action/Data Guard promotion checklist.",
    ]
    (OUT_DIR / "turnover_cost_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"Wrote turnover/cost outputs to {OUT_DIR}")
    if not highest_turnover.empty:
        print(f"Highest turnover engine: {highest_turnover.iloc[0]['engine']}")
    print(f"High cost sensitivity engines: {', '.join(high_cost['engine'].astype(str).tolist()) if not high_cost.empty else 'None'}")
    if not v07_25.empty and not v07_50.empty:
        print(f"v0.7 25bps return: {v07_25['total_return_pct'].iloc[0]} maxDD: {v07_25['max_drawdown_pct'].iloc[0]}")
        print(f"v0.7 50bps return: {v07_50['total_return_pct'].iloc[0]} maxDD: {v07_50['max_drawdown_pct'].iloc[0]}")


if __name__ == "__main__":
    build_report()
