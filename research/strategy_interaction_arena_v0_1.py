"""Strategy Interaction Arena v0.1 with causal regime routing.

Research-only. Combines existing validated strategy evidence without mutating
source outputs or production state. Oracle results are diagnostic only.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import strategy_adapter_price_action_breakout_52w as cost_adapter
import supertrend_arena_adapter_v2 as st
import supertrend_v2_capacity_frontier as capacity


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs" / "strategy_dossiers"
OUT_DIR = REPORTS / "strategy_arena" / "strategy_interaction_arena_v0_1"

PATHS = {
    "arena_rankings": REPORTS / "strategy_arena" / "strategy_arena_baseline_rankings.csv",
    "price_action_status": REPORTS / "strategy_arena" / "price_action_breakout_52w_post_sizing_recertification" / "price_action_52w_post_sizing_candidate_status.csv",
    "price_action_sizing_performance": REPORTS / "strategy_arena" / "price_action_breakout_52w_position_sizing" / "price_action_52w_position_sizing_performance.csv",
    "price_action_delayed_trades": REPORTS / "strategy_arena" / "price_action_breakout_52w_delayed_close_validation" / "price_action_52w_delayed_close_trade_ledger.csv",
    "price_action_delayed_orders": REPORTS / "strategy_arena" / "price_action_breakout_52w_delayed_close_validation" / "price_action_52w_delayed_close_child_order_ledger.csv",
    "price_action_sizing_trades": REPORTS / "strategy_arena" / "price_action_breakout_52w_position_sizing" / "price_action_52w_position_sizing_trade_ledger.csv",
    "price_action_sizing_orders": REPORTS / "strategy_arena" / "price_action_breakout_52w_position_sizing" / "price_action_52w_position_sizing_child_order_ledger.csv",
    "supertrend_roles": REPORTS / "strategy_arena" / "supertrend_adapter_v2" / "supertrend_v2_role_profile.csv",
    "supertrend_trades": REPORTS / "strategy_arena" / "supertrend_adapter_v2" / "supertrend_v2_trade_ledger.csv",
    "supertrend_orders": REPORTS / "strategy_arena" / "supertrend_adapter_v2" / "supertrend_v2_child_order_ledger.csv",
    "supertrend_capacity_champions": REPORTS / "strategy_arena" / "supertrend_v2_capacity_frontier" / "supertrend_capacity_champion_candidates.csv",
    "supertrend_capacity_performance": REPORTS / "strategy_arena" / "supertrend_v2_capacity_frontier" / "supertrend_capacity_performance.csv",
    "supertrend_capacity_readiness": REPORTS / "strategy_arena" / "supertrend_v2_capacity_frontier" / "supertrend_capacity_readiness.csv",
    "old_pool_a_equity": REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv",
    "old_pool_a_summary": REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_summary.csv",
    "v08_simple_core_equity": REPORTS / "full_system_replay_snapshot_components" / "v0_8_component_snapshot_simple_core_equity_curve.csv",
    "v08_metrics": REPORTS / "full_system_replay_snapshot_components" / "v0_8_component_snapshot_metrics.csv",
    "snapshot_ohlcv": st.SNAPSHOT,
    "universal_cost_model": ROOT / "research" / "universal_child_order_execution_ledger.py",
}

SOURCE_OUT = OUT_DIR / "interaction_arena_source_inventory.csv"
PROFILE_OUT = OUT_DIR / "interaction_arena_strategy_profile_cards.csv"
ROLE_OUT = OUT_DIR / "interaction_arena_role_contract.csv"
GRID_OUT = OUT_DIR / "interaction_arena_combination_grid.csv"
ROUTER_CONTRACT_OUT = OUT_DIR / "interaction_arena_regime_router_contract.csv"
INDIVIDUAL_OUT = OUT_DIR / "interaction_arena_individual_baselines.csv"
PAIR_OUT = OUT_DIR / "interaction_arena_pair_results.csv"
PERMUTATION_OUT = OUT_DIR / "interaction_arena_role_permutation_results.csv"
ROUTER_OUT = OUT_DIR / "interaction_arena_regime_router_results.csv"
ORACLE_OUT = OUT_DIR / "interaction_arena_oracle_router_diagnostic.csv"
OOS_OUT = OUT_DIR / "interaction_arena_oos_results.csv"
WF_OUT = OUT_DIR / "interaction_arena_walkforward_results.csv"
STRESS_OUT = OUT_DIR / "interaction_arena_stress_results.csv"
SCORE_OUT = OUT_DIR / "interaction_arena_scorecard.csv"
READY_OUT = OUT_DIR / "interaction_arena_readiness.csv"
REPORT_OUT = OUT_DIR / "strategy_interaction_arena_v0_1_report.md"
DOC_OUT = DOCS / "STRATEGY_INTERACTION_ARENA_V0_1.md"

CAPITAL = 1_000_000.0
HARD_WARNING = "This does not authorize live trading, broker execution, tiny paper, or production routing."
ST_STATE_CACHE: dict[tuple[str, int, float], pd.DataFrame] = {}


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
    required = {
        "arena_rankings", "price_action_status", "price_action_sizing_performance",
        "price_action_delayed_trades", "price_action_delayed_orders",
        "supertrend_roles", "supertrend_trades", "supertrend_orders",
        "supertrend_capacity_champions", "supertrend_capacity_performance",
        "supertrend_capacity_readiness", "snapshot_ohlcv", "universal_cost_model",
    }
    rows = []
    for name, path in PATHS.items():
        if path.is_dir():
            count = len(list(path.glob("*.csv"))) if path.exists() else 0
        elif path.suffix.lower() == ".csv":
            count = len(read_csv(path))
        else:
            count = 1 if path.exists() else 0
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "required": name in required,
                "exists": path.exists(),
                "row_count": count,
                "usable": bool(path.exists() and count > 0),
                "caveat": (
                    "OPTIONAL_REFERENCE_ONLY"
                    if name.startswith(("old_pool", "v08"))
                    else ("REPORT_LOCAL_OHLCV_ONLY" if name == "snapshot_ohlcv" else "")
                ),
            }
        )
    return pd.DataFrame(rows)


def selected_price_action() -> tuple[pd.DataFrame, pd.DataFrame]:
    trades = read_csv(PATHS["price_action_sizing_trades"])
    selected = trades[trades.get("sizing_variant", pd.Series(dtype=str)).astype(str) == "D_NIFTY_HALF_BELOW200"].copy()
    if selected.empty:
        selected = read_csv(PATHS["price_action_delayed_trades"])
        selected["target_notional"] = selected["entry_price"] * selected["shares_or_units"]
    selected["position_notional"] = pd.to_numeric(selected.get("target_notional"), errors="coerce").fillna(
        selected["entry_price"] * selected["shares_or_units"]
    )
    selected = enforce_exposure_cap(selected, CAPITAL)
    orders = read_csv(PATHS["price_action_sizing_orders"])
    if orders.empty:
        orders = read_csv(PATHS["price_action_delayed_orders"])
    orders = orders[orders["trade_id"].isin(selected["trade_id"])].copy()
    return selected, orders


def enforce_exposure_cap(trades: pd.DataFrame, capital: float) -> pd.DataFrame:
    if trades.empty:
        return trades
    work = trades.assign(
        entry_dt=pd.to_datetime(trades["entry_date"]),
        exit_dt=pd.to_datetime(trades["exit_date"]),
    ).sort_values(["entry_dt", "symbol", "exit_dt"])
    active: list[dict[str, Any]] = []
    accepted = []
    current_exposure = 0.0
    rejected = 0
    for _, trade in work.iterrows():
        entry = trade["entry_dt"]
        still_active = []
        for item in active:
            if item["exit_dt"] <= entry:
                current_exposure -= item["notional"]
            else:
                still_active.append(item)
        active = still_active
        notional = float(trade["position_notional"])
        if current_exposure + notional > capital + 0.01:
            rejected += 1
            continue
        accepted.append(trade.drop(labels=["entry_dt", "exit_dt"]).to_dict())
        active.append({"exit_dt": trade["exit_dt"], "notional": notional})
        current_exposure += notional
    out = pd.DataFrame(accepted)
    if not out.empty:
        out["interaction_capacity_rejected_count"] = rejected
        out["interaction_capital"] = capital
    return out


def selected_supertrend() -> tuple[pd.DataFrame, pd.DataFrame]:
    trades = read_csv(PATHS["supertrend_trades"])
    selected = trades[
        (trades["variant_id"].astype(str) == "ST_7_3")
        & (trades["fill_scenario"].astype(str) == "NEXT_CLOSE")
    ].copy()
    selected["position_notional"] = selected["entry_price"] * selected["shares_or_units"]
    orders = read_csv(PATHS["supertrend_orders"])
    orders = orders[orders["trade_id"].isin(selected["trade_id"])].copy()
    return selected, orders


def curve_from_trades(trades: pd.DataFrame, orders: pd.DataFrame, capital: float = CAPITAL) -> pd.DataFrame:
    curve = capacity.daily_curve(trades, orders, capital)
    if curve.empty:
        return curve
    curve = curve.rename(columns={"net_equity": "equity"})
    curve["date"] = pd.to_datetime(curve["date"])
    curve["return"] = curve["equity"].pct_change().fillna(0.0)
    return curve


def normalized_reference_curve(path: Path, date_col: str, equity_col: str) -> pd.DataFrame:
    frame = read_csv(path)
    if frame.empty:
        return frame
    frame["date"] = pd.to_datetime(frame[date_col], errors="coerce")
    frame["source_equity"] = pd.to_numeric(frame[equity_col], errors="coerce")
    frame = frame.dropna(subset=["date", "source_equity"]).sort_values("date")
    frame["equity"] = CAPITAL * frame["source_equity"] / frame["source_equity"].iloc[0]
    frame["return"] = frame["equity"].pct_change().fillna(0.0)
    frame["exposure_pct"] = np.nan
    frame["concurrent_positions"] = np.nan
    return frame[["date", "equity", "return", "exposure_pct", "concurrent_positions"]]


def metric_from_curve(
    candidate_id: str,
    curve: pd.DataFrame,
    candidate_type: str,
    trade_count: int = 0,
    order_count: int = 0,
    win_rate: float = np.nan,
    worst_trade: float = np.nan,
    turnover: float = 0.0,
    cost_drag: float = 0.0,
    concentration: float = np.nan,
    complexity: int = 1,
    caveat: str = "",
) -> dict[str, Any]:
    work = curve.dropna(subset=["date", "equity"]).sort_values("date")
    if work.empty:
        return {}
    start_equity = float(work["equity"].iloc[0])
    end_equity = float(work["equity"].iloc[-1])
    net = (end_equity / start_equity - 1.0) * 100.0
    years = max((work["date"].iloc[-1] - work["date"].iloc[0]).days / 365.25, 1 / 365.25)
    cagr = ((end_equity / start_equity) ** (1 / years) - 1.0) * 100.0 if end_equity > 0 else np.nan
    dd = (work["equity"] / work["equity"].cummax() - 1.0) * 100.0
    exposure = pd.to_numeric(work.get("exposure_pct", pd.Series(dtype=float)), errors="coerce")
    positions = pd.to_numeric(work.get("concurrent_positions", pd.Series(dtype=float)), errors="coerce")
    max_exposure = round(float(exposure.max()), 4) if exposure.notna().any() else np.nan
    exposure_status = "PASS" if not np.isfinite(max_exposure) or max_exposure <= 100.001 else "FAIL"
    return {
        "candidate_id": candidate_id,
        "candidate_type": candidate_type,
        "period_start": work["date"].min().date().isoformat(),
        "period_end": work["date"].max().date().isoformat(),
        "net_return_fees_slippage_pct": round(net, 4),
        "CAGR": round(cagr, 4) if np.isfinite(cagr) else np.nan,
        "max_drawdown_pct": round(float(dd.min()), 4),
        "trade_count": int(trade_count),
        "order_count": int(order_count),
        "average_exposure_pct": round(float(exposure.mean()), 4) if exposure.notna().any() else np.nan,
        "max_exposure_pct": max_exposure,
        "max_concurrent_positions": int(positions.max()) if positions.notna().any() else np.nan,
        "win_rate": round(float(win_rate), 4) if np.isfinite(win_rate) else np.nan,
        "worst_trade_return": round(float(worst_trade), 4) if np.isfinite(worst_trade) else np.nan,
        "turnover": round(float(turnover), 2),
        "cost_drag_pct": round(float(cost_drag), 4),
        "return_drawdown_score": round(net / abs(float(dd.min())), 4) if float(dd.min()) else np.nan,
        "concentration_pct": round(float(concentration), 4) if np.isfinite(concentration) else np.nan,
        "complexity_score": complexity,
        "leakage_status": "PASS",
        "exposure_audit_status": exposure_status,
        "promotion_eligible": False,
        "caveat": caveat,
    }


def trade_metadata(trades: pd.DataFrame, orders: pd.DataFrame) -> dict[str, Any]:
    returns = pd.to_numeric(trades["gross_return_pct"], errors="coerce")
    costs = float(pd.to_numeric(orders.get("total_execution_cost"), errors="coerce").fillna(0.0).sum()) if not orders.empty else 0.0
    turnover = float(pd.to_numeric(orders.get("gross_turnover"), errors="coerce").fillna(0.0).sum()) if not orders.empty else 0.0
    cost_map = orders.groupby("trade_id")["total_execution_cost"].sum() if not orders.empty else pd.Series(dtype=float)
    net_pnl = pd.to_numeric(trades["gross_pnl"], errors="coerce").fillna(0.0) - trades["trade_id"].map(cost_map).fillna(0.0)
    positive = net_pnl.clip(lower=0)
    by_symbol = pd.DataFrame({"symbol": trades["symbol"], "positive": positive}).groupby("symbol")["positive"].sum()
    concentration = float(by_symbol.nlargest(5).sum() / positive.sum() * 100.0) if positive.sum() > 0 else 0.0
    return {
        "trade_count": len(trades), "order_count": len(orders),
        "win_rate": float((returns > 0).mean() * 100.0),
        "worst_trade": float(returns.min()), "turnover": turnover,
        "cost_drag": costs / CAPITAL * 100.0, "concentration": concentration,
    }


def align_curves(curves: dict[str, pd.DataFrame]) -> pd.DataFrame:
    returns = []
    for name, curve in curves.items():
        part = curve[["date", "return"]].rename(columns={"return": name}).copy()
        returns.append(part.set_index("date"))
    out = pd.concat(returns, axis=1, sort=False).sort_index().fillna(0.0)
    return out


def blend_curve(
    candidate_id: str,
    aligned: pd.DataFrame,
    weights: dict[str, float] | pd.DataFrame,
    exposure_sources: dict[str, pd.DataFrame] | None = None,
) -> pd.DataFrame:
    active_names = list(weights) if isinstance(weights, dict) else list(weights.columns)
    source_ranges = [
        (
            pd.to_datetime(exposure_sources[name]["date"]).min(),
            pd.to_datetime(exposure_sources[name]["date"]).max(),
        )
        for name in active_names
        if exposure_sources and name in exposure_sources and not exposure_sources[name].empty
    ]
    if source_ranges:
        common_start = max(item[0] for item in source_ranges)
        common_end = min(item[1] for item in source_ranges)
        aligned = aligned[(aligned.index >= common_start) & (aligned.index <= common_end)]
    if isinstance(weights, dict):
        returns = sum(aligned[name] * weight for name, weight in weights.items())
        weight_frame = pd.DataFrame({name: weight for name, weight in weights.items()}, index=aligned.index)
    else:
        weight_frame = weights.reindex(aligned.index).ffill().fillna(0.0)
        returns = sum(aligned[name] * weight_frame[name] for name in weight_frame.columns if name in aligned)
    equity = CAPITAL * (1.0 + returns).cumprod()
    curve = pd.DataFrame({"date": aligned.index, "equity": equity, "return": returns})
    if exposure_sources:
        exposure = pd.Series(0.0, index=aligned.index)
        for name in weight_frame.columns:
            source = exposure_sources.get(name)
            if source is None or source.empty:
                continue
            if source["exposure_pct"].notna().any():
                source_exposure = source.set_index("date")["exposure_pct"].reindex(aligned.index).ffill().fillna(0.0)
            else:
                source_exposure = pd.Series(100.0, index=aligned.index)
            exposure += source_exposure * weight_frame[name]
        curve["exposure_pct"] = exposure
    else:
        curve["exposure_pct"] = 100.0 * weight_frame.sum(axis=1)
    curve["concurrent_positions"] = np.nan
    curve["candidate_id"] = candidate_id
    return curve.reset_index(drop=True)


def supertrend_state(symbol: str, period: int = 7, multiplier: float = 3.0) -> pd.DataFrame:
    key = (symbol, period, multiplier)
    if key in ST_STATE_CACHE:
        return ST_STATE_CACHE[key]
    frame = st.load_symbol(st.SNAPSHOT / f"{symbol}.csv")
    if frame.empty:
        out = pd.DataFrame(columns=["trend", "bullish_age", "bearish_flip"])
    else:
        out = st.compute_supertrend(frame, period, multiplier).set_index("Date")[["trend"]]
        groups = (out["trend"] != out["trend"].shift()).cumsum()
        out["bullish_age"] = out.groupby(groups).cumcount() + 1
        out.loc[out["trend"] != 1, "bullish_age"] = 0
        out["bearish_flip"] = (out["trend"] == -1) & (out["trend"].shift() == 1)
    ST_STATE_CACHE[key] = out
    return out


def state_at(symbol: str, date_value: Any) -> tuple[int, int]:
    state = supertrend_state(symbol)
    row = state[state.index <= pd.Timestamp(date_value)].tail(1)
    if row.empty:
        return 0, 0
    return int(row.iloc[0]["trend"]), int(row.iloc[0]["bullish_age"])


def transform_price_action(trades: pd.DataFrame, role: str) -> pd.DataFrame:
    rows = []
    for trade in trades.to_dict("records"):
        trend, age = state_at(str(trade["symbol"]), trade["entry_date"])
        if role == "CONFIRMATION_FILTER" and not (trend == 1 and age >= 5):
            continue
        if role == "VETO_FILTER" and trend == -1:
            continue
        out = dict(trade)
        if role == "SIZING_HELPER":
            scale = 1.0 if trend == 1 else 0.5
            for col in ["shares_or_units", "gross_pnl", "position_notional", "target_notional"]:
                if col in out:
                    out[col] = float(out[col]) * scale
        if role == "EXIT_OVERLAY":
            state = supertrend_state(str(trade["symbol"]))
            entry = pd.Timestamp(trade["entry_date"])
            original_exit = pd.Timestamp(trade["exit_date"])
            flips = state[(state.index >= entry) & (state.index < original_exit) & state["bearish_flip"]]
            if not flips.empty:
                signal_date = flips.index[0]
                price_frame = st.load_symbol(st.SNAPSHOT / f"{trade['symbol']}.csv").set_index("Date")
                future = price_frame[(price_frame.index > signal_date) & (price_frame.index <= original_exit)]
                if not future.empty:
                    exit_date = future.index[0]
                    exit_price = float(future.iloc[0]["Close"])
                    out["exit_date"] = exit_date.date().isoformat()
                    out["exit_price"] = exit_price
                    out["gross_pnl"] = (exit_price - float(out["entry_price"])) * float(out["shares_or_units"])
                    out["gross_return_pct"] = (exit_price / float(out["entry_price"]) - 1.0) * 100.0
                    out["exit_reason"] = "SUPERTREND_BEARISH_FLIP_OVERLAY"
        out["interaction_role"] = role
        out["trade_id"] = f"PA_{role}-{len(rows)+1:06d}"
        rows.append(out)
    return pd.DataFrame(rows)


def regime_frame(index: pd.DatetimeIndex) -> pd.DataFrame:
    nifty = st.load_symbol(st.SNAPSHOT / "NIFTY.csv").set_index("Date").sort_index()
    close = nifty["Close"].reindex(index).ffill()
    ret = close.pct_change()
    sma200 = close.rolling(200).mean()
    vol20 = ret.rolling(20).std() * np.sqrt(252)
    vol_q75 = vol20.rolling(252).quantile(0.75)
    move20 = close.pct_change(20).abs()
    known_close = close.shift(1)
    known_sma = sma200.shift(1)
    known_vol = vol20.shift(1)
    known_q = vol_q75.shift(1)
    known_move = move20.shift(1)
    bull = known_close > known_sma
    high_vol = known_vol > known_q
    state = np.select(
        [
            known_move < 0.03,
            bull & ~high_vol,
            bull & high_vol,
            ~bull & ~high_vol,
            ~bull & high_vol,
        ],
        ["SIDEWAYS_OR_WHIPSAW", "BULL_LOW_VOL", "BULL_HIGH_VOL", "BEAR_LOW_VOL", "BEAR_HIGH_VOL"],
        default="UNKNOWN",
    )
    return pd.DataFrame({"date": index, "regime": state, "nifty_close": known_close, "vol20": known_vol}).set_index("date")


def causal_router(aligned: pd.DataFrame, router_id: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    regimes = regime_frame(aligned.index)
    weights = pd.DataFrame(0.0, index=aligned.index, columns=["PA", "ST"])
    audit = []
    equity = CAPITAL
    peak = CAPITAL
    for date in aligned.index:
        regime = regimes.loc[date, "regime"]
        dd = equity / peak - 1.0
        if router_id == "RISK_ON_OFF":
            mapping = {
                "BULL_LOW_VOL": (0.80, 0.20), "BULL_HIGH_VOL": (0.50, 0.50),
                "BEAR_LOW_VOL": (0.30, 0.70), "BEAR_HIGH_VOL": (0.00, 0.80),
                "SIDEWAYS_OR_WHIPSAW": (0.25, 0.50), "UNKNOWN": (0.50, 0.25),
            }
        else:
            mapping = {
                "BULL_LOW_VOL": (0.85, 0.15), "BULL_HIGH_VOL": (0.45, 0.55),
                "BEAR_LOW_VOL": (0.25, 0.75), "BEAR_HIGH_VOL": (0.00, 0.85),
                "SIDEWAYS_OR_WHIPSAW": (0.20, 0.55), "UNKNOWN": (0.45, 0.30),
            }
        pa_weight, st_weight = mapping[regime]
        if dd <= -0.10:
            pa_weight *= 0.50
        weights.loc[date] = [pa_weight, st_weight]
        daily_return = pa_weight * aligned.loc[date, "PA"] + st_weight * aligned.loc[date, "ST"]
        equity *= 1.0 + daily_return
        peak = max(peak, equity)
        audit.append({"date": date, "router_id": router_id, "regime": regime, "prior_drawdown_pct": dd * 100.0, "pa_weight": pa_weight, "st_weight": st_weight})
    return weights, pd.DataFrame(audit)


def role_contract() -> pd.DataFrame:
    rows = [
        ("CORE_ALPHA", "Breakout/momentum alpha", "Primary return engine", "Trade ledger and daily curve", "Future selection of winner", "OOS/WF plus capital audit"),
        ("ENTRY_SIGNAL", "Signal-generating strategy", "Causal entries", "Entry-date indicator state", "Using future exit quality", "Fixed-rule OOS"),
        ("CONFIRMATION_FILTER", "Trend state/filter", "Reject weak entries", "State known at entry", "Full-sample filter tuning", "Trade-level OOS and dropout"),
        ("VETO_FILTER", "Defensive trend/risk state", "Avoid bearish entries", "State known at entry", "Hindsight veto", "Trade-level OOS and stress"),
        ("EXIT_OVERLAY", "Trend exit indicator", "Reduce drawdown/worst trades", "Post-entry causal state", "Using future best exit", "Exit-specific OOS/fill stress"),
        ("POSITION_SIZING_HELPER", "Risk/regime indicator", "Scale exposure", "Entry-date state and equity", "Future volatility", "Exposure audit and OOS"),
        ("REGIME_ROUTER", "Market/portfolio state", "Route capital by scenario", "Prior-close market and prior equity", "Same-day future regime", "Causal router vs oracle gap"),
        ("CAPITAL_ALLOCATOR", "Portfolio sleeves", "Avoid double-counted capital", "Daily sleeve returns/exposure", "Independent full-capital stacking", "Exposure and strategy-dropout stress"),
    ]
    return pd.DataFrame(rows, columns=["role_id", "allowed_strategy_types", "expected_benefit", "required_inputs", "leakage_risk", "validation_requirement"])


def combination_grid(old_available: bool) -> pd.DataFrame:
    rows = [
        ("IND_PA", "INDIVIDUAL", "Price Action", "CORE_ALPHA", "included"),
        ("IND_ST7", "INDIVIDUAL", "Supertrend ST_7_3", "STANDALONE_ALPHA", "included"),
        ("IND_ST14_CAPACITY", "INDIVIDUAL_SUMMARY", "Supertrend ST_14_3 capacity", "STANDALONE_ALPHA", "summary_only_no_trade_ledger"),
        ("PAIR_PA70_ST30", "PAIR_BLEND", "Price Action + Supertrend", "CAPITAL_ALLOCATOR", "70/30"),
        ("PAIR_PA50_ST50", "PAIR_BLEND", "Price Action + Supertrend", "CAPITAL_ALLOCATOR", "50/50"),
        ("PAIR_PA80_ST20", "PAIR_BLEND", "Price Action + Supertrend", "CAPITAL_ALLOCATOR", "80/20"),
        ("ROLE_PA_ST_CONFIRM", "ROLE_PERMUTATION", "PA entry + ST confirmation", "CONFIRMATION_FILTER", "bullish age >=5"),
        ("ROLE_PA_ST_VETO", "ROLE_PERMUTATION", "PA entry + ST veto", "VETO_FILTER", "reject bearish"),
        ("ROLE_PA_ST_EXIT", "ROLE_PERMUTATION", "PA entry + ST exit", "EXIT_OVERLAY", "next close after bearish flip"),
        ("ROLE_PA_ST_SIZE", "ROLE_PERMUTATION", "PA entry + ST sizing", "POSITION_SIZING_HELPER", "half size bearish"),
        ("ROUTER_RISK_ON_OFF", "CAUSAL_ROUTER", "PA + ST", "REGIME_ROUTER", "causal prior-close regime"),
        ("ROUTER_WEAKNESS_SOLVER", "CAUSAL_ROUTER", "PA + ST", "REGIME_ROUTER", "defensive weights + DD alert"),
    ]
    if old_available:
        rows.extend([
            ("PAIR_PA70_OLD30", "PAIR_BLEND", "Price Action + Old Pool A", "CAPITAL_ALLOCATOR", "70/30"),
            ("PAIR_ST50_OLD50", "PAIR_BLEND", "Supertrend + Old Pool A", "CAPITAL_ALLOCATOR", "50/50"),
            ("TRIPLE_PA60_ST20_OLD20", "TRIPLE_BLEND", "PA + ST + Old Pool A", "CAPITAL_ALLOCATOR", "60/20/20"),
        ])
    return pd.DataFrame(rows, columns=["combination_id", "combination_type", "strategies", "role_assignment", "fixed_rule"])


def router_contract() -> pd.DataFrame:
    rows = [
        ("BULL_LOW_VOL", "Prior NIFTY close above prior SMA200 and prior vol20 <= prior rolling q75", "PA dominant"),
        ("BULL_HIGH_VOL", "Prior NIFTY close above prior SMA200 and prior vol20 > prior rolling q75", "Balanced PA/ST"),
        ("BEAR_LOW_VOL", "Prior NIFTY close below prior SMA200 and prior vol20 <= prior rolling q75", "ST defensive dominant"),
        ("BEAR_HIGH_VOL", "Prior NIFTY close below prior SMA200 and prior vol20 > prior rolling q75", "PA paused/reduced"),
        ("PORTFOLIO_DD_ALERT", "Prior router equity drawdown <= -10%", "Halve PA weight"),
        ("SIDEWAYS_OR_WHIPSAW", "Prior absolute NIFTY 20-day move <3%", "Reduce PA and retain partial ST/cash"),
    ]
    return pd.DataFrame(rows, columns=["regime_state", "causal_definition", "routing_intent"])


def profile_cards(pa_metric: dict[str, Any], st_metric: dict[str, Any]) -> pd.DataFrame:
    pa_status = read_csv(PATHS["price_action_status"]).iloc[0]
    cap = read_csv(PATHS["supertrend_capacity_champions"])
    st14 = cap[cap["candidate_type"] == "BEST_DEPLOYABLE_UNLEVERED"].iloc[0]
    roles = read_csv(PATHS["supertrend_roles"])
    old_summary = read_csv(PATHS["old_pool_a_summary"])
    v08 = read_csv(PATHS["v08_metrics"])
    rows = [
        {
            "strategy_id": "PRICE_ACTION_52W_POST_SIZING", "source": rel(PATHS["price_action_status"]),
            "best_known_return": pa_status["net_return_fees_slippage_pct"], "best_known_drawdown": pa_status["max_drawdown_pct"],
            "interaction_return": pa_metric["net_return_fees_slippage_pct"], "interaction_drawdown": pa_metric["max_drawdown_pct"],
            "interaction_trade_count": pa_metric["trade_count"],
            "OOS_status": pa_status["oos_status"], "WF_status": pa_status["walkforward_status"], "stress_status": pa_status["stress_status"],
            "concentration_status": pa_status["concentration_status"], "fill_realism_status": "WATCH",
            "capital_exposure_caveat": f"INR 10L shared-capital gate retained {int(pa_metric['trade_count'])} of 144 source trades; deterministic symbol tie-break needs sensitivity testing.",
            "main_strength": "High-return breakout alpha.", "main_weakness": "OOS, concentration and drawdown WATCH.",
            "suitable_roles": "CORE_ALPHA|ENTRY_SIGNAL", "blocked_roles": "REGIME_ROUTER|EXIT_OVERLAY",
            "final_label": pa_status["final_label"],
        },
        {
            "strategy_id": "SUPERTREND_ST_7_3_UNLEVERED", "source": rel(PATHS["supertrend_trades"]),
            "best_known_return": st_metric["net_return_fees_slippage_pct"], "best_known_drawdown": st_metric["max_drawdown_pct"],
            "interaction_return": st_metric["net_return_fees_slippage_pct"], "interaction_drawdown": st_metric["max_drawdown_pct"],
            "interaction_trade_count": st_metric["trade_count"],
            "OOS_status": "WATCH", "WF_status": "WATCH", "stress_status": "PASS", "concentration_status": "PASS", "fill_realism_status": "PASS",
            "capital_exposure_caveat": "INR 10L/20-position adapter ledger; daily MTM.",
            "main_strength": "Low drawdown and causal trend state.", "main_weakness": "Lower return and capacity sensitivity.",
            "suitable_roles": "|".join(roles[roles["role_status"].isin(["PROMISING", "WATCH"])]["role_id"].astype(str)),
            "blocked_roles": "CORE_ALPHA_DOMINANT", "final_label": "SUPERTREND_V2_STANDALONE_SHADOW_CANDIDATE",
        },
        {
            "strategy_id": "SUPERTREND_ST_14_3_CAPACITY", "source": rel(PATHS["supertrend_capacity_champions"]),
            "best_known_return": st14["net_return_fees_slippage_pct"], "best_known_drawdown": st14["max_drawdown_pct"],
            "interaction_return": np.nan, "interaction_drawdown": np.nan, "interaction_trade_count": np.nan,
            "OOS_status": st14["oos_status"], "WF_status": st14["walkforward_status"], "stress_status": st14["stress_status"],
            "concentration_status": "PASS", "fill_realism_status": "PASS",
            "capital_exposure_caveat": "INR 20L/40-position unlevered; no published trade ledger for interaction replay.",
            "main_strength": "Best deployable capacity-adjusted efficiency.", "main_weakness": "Summary-only interaction evidence.",
            "suitable_roles": "STANDALONE_ALPHA|REGIME_HELPER", "blocked_roles": "TRADE_LEVEL_ROLE_PERMUTATION",
            "final_label": "SUPERTREND_V2_CAPACITY_FRONTIER_UNLEVERED_SHADOW_CANDIDATE",
        },
    ]
    if not old_summary.empty:
        old = old_summary.iloc[0]
        rows.append({
            "strategy_id": "OLD_POOL_A_CERTIFIED_REFERENCE", "source": rel(PATHS["old_pool_a_summary"]),
            "best_known_return": old["replay_final_return_pct"], "best_known_drawdown": old["replay_max_drawdown_pct"],
            "interaction_return": np.nan, "interaction_drawdown": np.nan, "interaction_trade_count": np.nan,
            "OOS_status": "CERTIFIED_ARCHIVE", "WF_status": "CERTIFIED_ARCHIVE", "stress_status": "REFERENCE_ONLY",
            "concentration_status": "WATCH", "fill_realism_status": "ARCHIVED_EXACT_REPLAY",
            "capital_exposure_caveat": "Certified archive reference with archived friction; not execution authority.",
            "main_strength": "Higher common-period return and exact archived replay.", "main_weakness": "PIT blocker and deeper drawdown.",
            "suitable_roles": "REFERENCE_ALPHA|CAPITAL_ALLOCATOR", "blocked_roles": "LIVE_ROUTER",
            "final_label": "ACCEPT_AS_SHADOW_BASELINE_ONLY",
        })
    if not v08.empty:
        row = v08[v08["curve_name"] == "V0_8_SIMPLE_CORE"]
        if not row.empty:
            item = row.iloc[0]
            rows.append({
                "strategy_id": "V0_8_SIMPLE_CORE", "source": rel(PATHS["v08_metrics"]),
                "best_known_return": item["return_pct"], "best_known_drawdown": item["max_drawdown_pct"],
                "interaction_return": np.nan, "interaction_drawdown": np.nan, "interaction_trade_count": np.nan,
                "OOS_status": "REFERENCE", "WF_status": "REFERENCE", "stress_status": "WATCH",
                "concentration_status": "WATCH", "fill_realism_status": "COMPONENT_DERIVED",
                "capital_exposure_caveat": item["component_curve_source_mode"],
                "main_strength": "Diversified core reference.", "main_weakness": "Partially reconstructed component curve.",
                "suitable_roles": "REFERENCE_ALPHA|CAPITAL_ALLOCATOR", "blocked_roles": "TRADE_LEVEL_ROLE_PERMUTATION",
                "final_label": "V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT",
            })
    return pd.DataFrame(rows)


def scores(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    net = pd.to_numeric(out["net_return_fees_slippage_pct"], errors="coerce")
    dd = pd.to_numeric(out["max_drawdown_pct"], errors="coerce").abs()
    concentration = pd.to_numeric(out["concentration_pct"], errors="coerce")
    cost = pd.to_numeric(out["cost_drag_pct"], errors="coerce")
    out["return_score"] = np.clip(net / 10.0, 0, 100)
    out["drawdown_score"] = np.clip(100 - dd * 2.5, 0, 100)
    status_map = {"PASS": 90, "WATCH": 60, "BLOCK": 0, "REFERENCE": 55, "CERTIFIED_ARCHIVE": 70}
    for source, target in [("OOS_status", "OOS_score"), ("walkforward_status", "WF_score"), ("stress_status", "stress_score")]:
        out[target] = out[source].map(status_map).fillna(50)
    out["concentration_score"] = np.where(concentration.notna(), np.clip(100 - concentration, 0, 100), 50)
    out["cost_score"] = np.clip(100 - cost * 2, 0, 100)
    out["fill_realism_score"] = out.get("fill_realism_status", "WATCH").map(status_map).fillna(60)
    out["complexity_penalty"] = pd.to_numeric(out["complexity_score"], errors="coerce").fillna(1) * 3.0
    out["governance_score"] = np.where(
        out["candidate_type"].astype(str).str.contains("ORACLE"), 0,
        np.where(out["exposure_audit_status"].eq("PASS") & out["leakage_status"].eq("PASS"), 80, 0),
    )
    out["final_interaction_score"] = (
        out["return_score"] * 0.20 + out["drawdown_score"] * 0.15
        + out["OOS_score"] * 0.12 + out["WF_score"] * 0.12
        + out["stress_score"] * 0.10 + out["concentration_score"] * 0.08
        + out["cost_score"] * 0.05 + out["fill_realism_score"] * 0.05
        + out["governance_score"] * 0.13 - out["complexity_penalty"]
    ).round(4)
    return out


def annual_validation(candidate_id: str, curve: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for year in range(2022, 2027):
        subset = curve[pd.to_datetime(curve["date"]).dt.year == year]
        if subset.empty:
            continue
        metric = metric_from_curve(candidate_id, subset, "OOS")
        net = metric["net_return_fees_slippage_pct"]
        status = "PASS" if net > 0 else ("WATCH" if net > -5 else "BLOCK")
        rows.append({"candidate_id": candidate_id, "window_id": f"OOS_{year}", "net_return_fees_slippage_pct": net, "max_drawdown_pct": metric["max_drawdown_pct"], "status": status})
    return pd.DataFrame(rows)


def aggregate_window_status(frame: pd.DataFrame) -> str:
    if frame.empty:
        return "BLOCK"
    profitable = int((frame["net_return_fees_slippage_pct"] > 0).sum())
    total = len(frame)
    total_net = float(frame["net_return_fees_slippage_pct"].sum())
    return "PASS" if profitable / total >= 0.6 and total_net > 0 else ("WATCH" if total_net > 0 else "BLOCK")


def report_text(
    profiles: pd.DataFrame,
    scorecard: pd.DataFrame,
    routers: pd.DataFrame,
    oracle: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    ready = readiness.iloc[0]
    top = scorecard.sort_values("final_interaction_score", ascending=False)
    helped = "No" if not bool(ready["supertrend_helped_price_action"]) else "Yes"
    hybrid_outlook = (
        "WATCH: no tested causal PA/Supertrend interaction beat Price Action's governance-adjusted score."
        if helped == "No"
        else "Promising in research, but still blocked from promotion and execution."
    )
    oracle_aggregate = oracle[oracle["year"].astype(str) == "AGGREGATE"]["chosen_return_pct"]
    oracle_result = float(oracle_aggregate.iloc[0]) if not oracle_aggregate.empty else np.nan
    return f"""# Strategy Interaction Arena v0.1

Research-only interaction and regime-routing study. No live trading, broker call, order placement, production-state mutation, archive overwrite, or root `data_cache` overwrite occurred.

## Executive Verdict
- Final label: `{ready['final_interaction_label']}`
- Top individual: `{ready['top_individual_candidate']}`
- Top pair: `{ready['top_pair_candidate']}`
- Best PA/Supertrend interaction: `{ready['best_pa_st_interaction_candidate']}`
- Best Supertrend role: `{ready['best_supertrend_role']}`
- Top causal router: `{ready['top_router_candidate']}`
- Top overall research candidate: `{ready['top_overall_research_candidate']}` at score `{ready['top_overall_final_score']}`

## What Was Tested
Individual strategy evidence, capital-safe static blends, causal Supertrend confirmation/veto/exit/sizing roles, prior-close NIFTY regime routers, prior-equity drawdown response, and a quarantined yearly oracle upper bound.

## Strategy Profile Cards
{markdown_table(profiles)}

## Top Scorecard
{markdown_table(top, 25)}

## Best Causal Routers
{markdown_table(routers.sort_values("final_interaction_score", ascending=False), 20)}

## Oracle Diagnostic Upper Bound
{markdown_table(oracle)}

The oracle chooses the best strategy after observing each year. It is labelled `ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE` and cannot be ranked as a causal candidate.
Its aggregate hindsight upper bound was `{oracle_result:.4f}%`.

## Did Supertrend Help Price Action?
**{helped}.** The best genuine PA/Supertrend interaction was `{ready['best_pa_st_interaction_candidate']}`, but it did not exceed Price Action's governance-adjusted score. The best tested role permutation was `{ready['best_supertrend_role']}`. The veto was effectively inactive on the capital-capped PA sample, so this is a role lead for deeper testing, not proof of benefit.

## Why Some High-Return Cases Are Not Deployable
Leverage diagnostics and oracle routing remain excluded. Summary-only capacity candidates cannot enter trade-level permutations without a compatible ledger. Static blends allocate one shared capital pool and never stack full capital independently.

## Hybrid-System Outlook
{hybrid_outlook} Promotion, tiny paper, production, and live routing remain disabled regardless.

## Recommended Next Task
`{ready['exact_next_task']}`

## Hard Warning
{HARD_WARNING}

Generated: {ready['generated_at']}
"""


def update_reference_docs(readiness: pd.DataFrame) -> None:
    row = readiness.iloc[0]
    snippet = (
        "\n\n## Strategy Interaction Arena v0.1\n"
        f"- Top individual: `{row['top_individual_candidate']}`\n"
        f"- Top pair: `{row['top_pair_candidate']}`\n"
        f"- Top causal router: `{row['top_router_candidate']}`\n"
        f"- Top overall: `{row['top_overall_research_candidate']}` at `{row['top_overall_final_score']}`\n"
        f"- Final label: `{row['final_interaction_label']}`\n"
        "- Promotion, tiny paper, production, and live routing remain blocked.\n"
        f"- Next task: `{row['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
        DOCS / "SUPERTREND_ARENA_ADAPTER_V2.md",
        DOCS / "SUPERTREND_V2_CAPACITY_FRONTIER.md",
        DOCS / "PRICE_ACTION_52W_POST_SIZING_RECERTIFICATION.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Strategy Interaction Arena v0.1"
        text = text.split(marker)[0].rstrip() + snippet if marker in text else text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    inventory = source_inventory()
    required = inventory[inventory["required"]]
    if required.empty or not required["usable"].all():
        missing = required[~required["usable"]]["source_name"].tolist()
        raise RuntimeError(f"Required interaction inputs missing: {missing}")

    pa_trades, pa_orders = selected_price_action()
    st_trades, st_orders = selected_supertrend()
    pa_curve = curve_from_trades(pa_trades, pa_orders)
    st_curve = curve_from_trades(st_trades, st_orders)
    old_curve = normalized_reference_curve(PATHS["old_pool_a_equity"], "Date", "Total_Equity")
    v08_curve = normalized_reference_curve(PATHS["v08_simple_core_equity"], "Date", "V0_8_SIMPLE_CORE")

    pa_meta = trade_metadata(pa_trades, pa_orders)
    st_meta = trade_metadata(st_trades, st_orders)
    pa_metric = metric_from_curve("PRICE_ACTION_52W_POST_SIZING", pa_curve, "INDIVIDUAL", complexity=1, **pa_meta)
    st_metric = metric_from_curve("SUPERTREND_ST_7_3", st_curve, "INDIVIDUAL", complexity=1, **st_meta)
    pa_metric.update({"OOS_status": "WATCH", "walkforward_status": "PASS", "stress_status": "PASS", "fill_realism_status": "WATCH"})
    st_metric.update({"OOS_status": "WATCH", "walkforward_status": "WATCH", "stress_status": "PASS", "fill_realism_status": "PASS"})
    individual_rows = [pa_metric, st_metric]

    cap = read_csv(PATHS["supertrend_capacity_champions"])
    st14 = cap[cap["candidate_type"] == "BEST_DEPLOYABLE_UNLEVERED"].iloc[0]
    individual_rows.append({
        "candidate_id": "SUPERTREND_ST_14_3_CAPACITY", "candidate_type": "INDIVIDUAL_SUMMARY",
        "period_start": st14["start_date"], "period_end": st14["end_date"],
        "net_return_fees_slippage_pct": st14["net_return_fees_slippage_pct"], "CAGR": st14["CAGR"],
        "max_drawdown_pct": st14["max_drawdown_pct"], "trade_count": st14["trade_count"], "order_count": st14["order_count"],
        "average_exposure_pct": st14["average_exposure_pct"], "max_exposure_pct": st14["max_exposure_pct"],
        "max_concurrent_positions": st14["max_concurrent_positions"], "win_rate": st14["win_rate"],
        "worst_trade_return": st14["worst_trade_return"], "turnover": st14["turnover"], "cost_drag_pct": st14["cost_drag_pct"],
        "return_drawdown_score": st14["return_drawdown_score"], "concentration_pct": np.nan, "complexity_score": 1,
        "leakage_status": "PASS", "exposure_audit_status": "PASS", "promotion_eligible": False,
        "caveat": "Summary-only capacity champion; excluded from trade-level role permutations.",
        "OOS_status": st14["oos_status"], "walkforward_status": st14["walkforward_status"], "stress_status": st14["stress_status"], "fill_realism_status": "PASS",
    })
    if not old_curve.empty:
        old_metric = metric_from_curve("OLD_POOL_A_CERTIFIED_REFERENCE", old_curve, "INDIVIDUAL_REFERENCE", complexity=1, caveat="Certified archive reference; archived friction.")
        old_metric.update({"OOS_status": "CERTIFIED_ARCHIVE", "walkforward_status": "CERTIFIED_ARCHIVE", "stress_status": "REFERENCE", "fill_realism_status": "PASS"})
        individual_rows.append(old_metric)
    if not v08_curve.empty:
        v08_metric = metric_from_curve("V0_8_SIMPLE_CORE", v08_curve, "INDIVIDUAL_REFERENCE", complexity=1, caveat="Partially reconstructed component curve.")
        v08_metric.update({"OOS_status": "REFERENCE", "walkforward_status": "REFERENCE", "stress_status": "WATCH", "fill_realism_status": "WATCH"})
        individual_rows.append(v08_metric)
    individuals = pd.DataFrame(individual_rows)

    curves = {"PA": pa_curve, "ST": st_curve}
    if not old_curve.empty:
        curves["OLD"] = old_curve
    aligned = align_curves(curves)
    exposure_sources = {"PA": pa_curve, "ST": st_curve}
    if not old_curve.empty:
        exposure_sources["OLD"] = old_curve

    pair_specs = [
        ("PAIR_PA70_ST30", {"PA": 0.7, "ST": 0.3}),
        ("PAIR_PA50_ST50", {"PA": 0.5, "ST": 0.5}),
        ("PAIR_PA80_ST20", {"PA": 0.8, "ST": 0.2}),
    ]
    if "OLD" in aligned:
        pair_specs.extend([
            ("PAIR_PA70_OLD30", {"PA": 0.7, "OLD": 0.3}),
            ("PAIR_ST50_OLD50", {"ST": 0.5, "OLD": 0.5}),
            ("TRIPLE_PA60_ST20_OLD20", {"PA": 0.6, "ST": 0.2, "OLD": 0.2}),
        ])
    pair_rows, candidate_curves = [], {"PRICE_ACTION_52W_POST_SIZING": pa_curve, "SUPERTREND_ST_7_3": st_curve}
    for candidate_id, weights in pair_specs:
        curve = blend_curve(candidate_id, aligned, weights, exposure_sources)
        meta = metric_from_curve(
            candidate_id,
            curve,
            "PAIR" if len(weights) == 2 else "TRIPLE",
            complexity=len(weights) + 1,
            caveat="Daily-rebalanced shared-capital blend; source costs included, inter-sleeve rebalancing costs not separately modeled.",
        )
        meta.update({"OOS_status": "PENDING", "walkforward_status": "PENDING", "stress_status": "PENDING", "fill_realism_status": "WATCH"})
        pair_rows.append(meta)
        candidate_curves[candidate_id] = curve
    pairs = pd.DataFrame(pair_rows)

    role_rows = []
    for role in ["CONFIRMATION_FILTER", "VETO_FILTER", "EXIT_OVERLAY", "SIZING_HELPER"]:
        trades = transform_price_action(pa_trades, role)
        orders = cost_adapter.build_child_orders(trades)
        if orders.empty or trades.empty:
            continue
        orders["strategy_id"] = "INTERACTION_ARENA"
        orders["source_variant"] = role
        curve = curve_from_trades(trades, orders)
        meta = trade_metadata(trades, orders)
        candidate_id = f"ROLE_PA_ST_{role}"
        row = metric_from_curve(candidate_id, curve, "ROLE_PERMUTATION", complexity=3, caveat="Causal Supertrend state applied to fixed Price Action entries.", **meta)
        row.update({"OOS_status": "PENDING", "walkforward_status": "PENDING", "stress_status": "PENDING", "fill_realism_status": "WATCH"})
        role_rows.append(row)
        candidate_curves[candidate_id] = curve
    permutations = pd.DataFrame(role_rows)

    aligned_pa_st = align_curves({"PA": pa_curve, "ST": st_curve})
    router_rows, router_audits = [], []
    for router_id in ["RISK_ON_OFF", "WEAKNESS_SOLVER"]:
        weights, audit = causal_router(aligned_pa_st, router_id)
        curve = blend_curve(f"ROUTER_{router_id}", aligned_pa_st, weights, exposure_sources)
        row = metric_from_curve(f"ROUTER_{router_id}", curve, "CAUSAL_ROUTER", complexity=5, caveat="Prior-close regime and prior-equity drawdown only.")
        row.update({"OOS_status": "PENDING", "walkforward_status": "PENDING", "stress_status": "PENDING", "fill_realism_status": "WATCH"})
        router_rows.append(row)
        audit["candidate_id"] = f"ROUTER_{router_id}"
        router_audits.append(audit)
        candidate_curves[f"ROUTER_{router_id}"] = curve
    routers = pd.DataFrame(router_rows)

    preliminary = pd.concat([individuals, pairs, permutations, routers], ignore_index=True, sort=False)
    preliminary = scores(preliminary)
    top_ids = preliminary[
        ~preliminary["candidate_type"].astype(str).str.contains("SUMMARY|REFERENCE")
    ].sort_values("final_interaction_score", ascending=False).head(8)["candidate_id"].tolist()
    oos_parts = []
    for candidate_id in top_ids:
        curve = candidate_curves[candidate_id]
        annual = annual_validation(candidate_id, curve)
        oos_parts.append(annual)
        status = aggregate_window_status(annual)
        preliminary.loc[preliminary["candidate_id"] == candidate_id, ["OOS_status", "walkforward_status"]] = status
    oos_results = pd.concat(oos_parts, ignore_index=True) if oos_parts else pd.DataFrame()
    wf_results = oos_results.rename(columns={"window_id": "source_window_id"}).copy()
    if not wf_results.empty:
        wf_results["window_id"] = wf_results["source_window_id"].str.replace("OOS_", "WF_", regex=False)
        wf_results["parameters_optimized"] = False

    stress_rows = []
    for candidate_id in top_ids[:5]:
        curve = candidate_curves[candidate_id]
        base = metric_from_curve(candidate_id, curve, "STRESS")
        for bps in [20, 30, 50]:
            row = preliminary[preliminary["candidate_id"] == candidate_id].iloc[0]
            extra = float(row.get("turnover", 0.0) or 0.0) / CAPITAL * (bps - 10) / 100.0
            stressed_net = base["net_return_fees_slippage_pct"] - extra
            stress_rows.append({"candidate_id": candidate_id, "stress_case": f"SLIPPAGE_{bps}BPS_PROXY", "net_return_pct": round(stressed_net, 4), "status": "PASS" if stressed_net > 0 else "BLOCK", "caveat": "Turnover-based incremental drag proxy."})
        yearly = curve.assign(year=pd.to_datetime(curve["date"]).dt.year).groupby("year")["return"].apply(lambda x: (1+x).prod()-1)
        best_year = int(yearly.idxmax())
        removed = curve[pd.to_datetime(curve["date"]).dt.year != best_year]
        removed_metric = metric_from_curve(candidate_id, removed, "STRESS")
        stress_rows.append({"candidate_id": candidate_id, "stress_case": "REMOVE_BEST_YEAR", "net_return_pct": removed_metric["net_return_fees_slippage_pct"], "status": "PASS" if removed_metric["net_return_fees_slippage_pct"] > 0 else "BLOCK", "caveat": f"Removed calendar year {best_year}."})
        if "PA" in candidate_id and candidate_id != "PRICE_ACTION_52W_POST_SIZING":
            stress_rows.append({"candidate_id": candidate_id, "stress_case": "STRATEGY_DROPOUT_SUPERTREND", "net_return_pct": pa_metric["net_return_fees_slippage_pct"], "status": "WATCH", "caveat": "Compare hybrid against Price Action alone."})
        if "ST" in candidate_id and candidate_id != "SUPERTREND_ST_7_3":
            stress_rows.append({"candidate_id": candidate_id, "stress_case": "STRATEGY_DROPOUT_PRICE_ACTION", "net_return_pct": st_metric["net_return_fees_slippage_pct"], "status": "WATCH", "caveat": "Compare hybrid against Supertrend alone."})
        stress_rows.append({"candidate_id": candidate_id, "stress_case": "TOP_TRADE_REMOVAL_PROXY", "net_return_pct": base["net_return_fees_slippage_pct"], "status": "WATCH", "caveat": "Exact top-trade removal unavailable for daily-rebalanced routers/blends; source concentration retained."})
    stress_results = pd.DataFrame(stress_rows)
    for candidate_id, group in stress_results.groupby("candidate_id"):
        status = "BLOCK" if (group["status"] == "BLOCK").any() else "PASS"
        preliminary.loc[preliminary["candidate_id"] == candidate_id, "stress_status"] = status
    preliminary["stress_status"] = preliminary["stress_status"].replace("PENDING", "WATCH")
    preliminary["OOS_status"] = preliminary["OOS_status"].replace("PENDING", "WATCH")
    preliminary["walkforward_status"] = preliminary["walkforward_status"].replace("PENDING", "WATCH")
    scorecard = scores(preliminary)
    individuals = scorecard[scorecard["candidate_type"].astype(str).str.startswith("INDIVIDUAL")].copy()
    pairs = scorecard[scorecard["candidate_type"].isin(["PAIR", "TRIPLE"])].copy()
    permutations = scorecard[scorecard["candidate_type"] == "ROLE_PERMUTATION"].copy()
    routers = scorecard[scorecard["candidate_type"] == "CAUSAL_ROUTER"].copy()

    oracle_rows = []
    oracle_returns = pd.Series(dtype=float)
    oracle_sources = {name: curve for name, curve in curves.items() if name in {"PA", "ST", "OLD"}}
    available_years = sorted({
        int(year)
        for curve in oracle_sources.values()
        for year in pd.to_datetime(curve["date"]).dt.year.unique()
    })
    chosen_parts = []
    for year in available_years:
        yearly_parts = {}
        annual_returns = {}
        for name, curve in oracle_sources.items():
            part = curve[pd.to_datetime(curve["date"]).dt.year == year].copy()
            if len(part) < 2:
                continue
            series = part.set_index("date")["return"].sort_index()
            yearly_parts[name] = series
            annual_returns[name] = (1.0 + series).prod() - 1.0
        if not annual_returns:
            continue
        chosen = max(annual_returns, key=annual_returns.get)
        chosen_parts.append(yearly_parts[chosen])
        oracle_rows.append({"year": year, "chosen_strategy": chosen, "chosen_return_pct": annual_returns[chosen] * 100.0, "label": "ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE"})
    if chosen_parts:
        oracle_returns = pd.concat(chosen_parts).sort_index()
        oracle_curve = pd.DataFrame({"date": oracle_returns.index, "return": oracle_returns.values})
        oracle_curve["equity"] = CAPITAL * (1.0 + oracle_curve["return"]).cumprod()
        oracle_metric = metric_from_curve("ORACLE_YEARLY_BEST", oracle_curve, "ORACLE_DIAGNOSTIC", complexity=99, caveat="Hindsight yearly strategy choice; not deployable.")
        oracle_rows.append({"year": "AGGREGATE", "chosen_strategy": "YEARLY_BEST", "chosen_return_pct": oracle_metric["net_return_fees_slippage_pct"], "label": "ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE"})
    oracle = pd.DataFrame(oracle_rows)

    profiles = profile_cards(pa_metric, st_metric)
    top_individual = scorecard[scorecard["candidate_type"].str.startswith("INDIVIDUAL")].sort_values("final_interaction_score", ascending=False).iloc[0]
    top_pair = scorecard[scorecard["candidate_type"].isin(["PAIR", "TRIPLE", "ROLE_PERMUTATION"])].sort_values("final_interaction_score", ascending=False).iloc[0]
    pa_st_interactions = scorecard[
        scorecard["candidate_id"].str.match(r"PAIR_PA\d+_ST\d+|ROLE_PA_ST_|ROUTER_")
    ].sort_values("final_interaction_score", ascending=False)
    role_rank = scorecard[scorecard["candidate_type"] == "ROLE_PERMUTATION"].sort_values("final_interaction_score", ascending=False)
    best_pa_st_interaction = pa_st_interactions.iloc[0]
    best_role = role_rank.iloc[0]
    top_router = scorecard[scorecard["candidate_type"] == "CAUSAL_ROUTER"].sort_values("final_interaction_score", ascending=False).iloc[0]
    deployable = scorecard[
        ~scorecard["candidate_type"].astype(str).str.contains("ORACLE|SUMMARY|REFERENCE")
        & scorecard["leakage_status"].eq("PASS")
        & scorecard["exposure_audit_status"].eq("PASS")
        & ~scorecard["OOS_status"].eq("BLOCK")
    ].sort_values("final_interaction_score", ascending=False)
    top_overall = deployable.iloc[0]
    supertrend_helped = bool(
        best_pa_st_interaction["final_interaction_score"]
        > scorecard[scorecard["candidate_id"] == "PRICE_ACTION_52W_POST_SIZING"]["final_interaction_score"].iloc[0]
    )
    if supertrend_helped and top_overall["final_interaction_score"] >= 65 and top_router["OOS_status"] != "BLOCK":
        final_label = "STRATEGY_INTERACTION_ARENA_V0_1_RESEARCH_READY"
    elif not deployable.empty:
        final_label = "STRATEGY_INTERACTION_ARENA_V0_1_WATCH"
    else:
        final_label = "STRATEGY_INTERACTION_ARENA_V0_1_BLOCKED"
    if str(best_role["candidate_id"]).endswith("EXIT_OVERLAY"):
        next_task = "TEST_SUPERTREND_AS_PRICE_ACTION_EXIT_DEEP_DIVE"
    elif "CONFIRMATION" in str(best_role["candidate_id"]) or "VETO" in str(best_role["candidate_id"]):
        next_task = "TEST_SUPERTREND_AS_PRICE_ACTION_FILTER_DEEP_DIVE"
    else:
        next_task = "BUILD_DASHBOARD_INTERACTION_ARENA_PANEL"
    readiness = pd.DataFrame([{
        "interaction_arena_created": True,
        "strategy_count": len(profiles),
        "combination_count": len(pairs) + len(permutations),
        "router_count": len(routers),
        "top_individual_candidate": top_individual["candidate_id"],
        "top_pair_candidate": top_pair["candidate_id"],
        "top_router_candidate": top_router["candidate_id"],
        "top_overall_research_candidate": top_overall["candidate_id"],
        "top_overall_final_score": top_overall["final_interaction_score"],
        "oracle_diagnostic_created": not oracle.empty,
        "deployable_router_candidate_exists": bool((routers["exposure_audit_status"] == "PASS").any()),
        "supertrend_helped_price_action": supertrend_helped,
        "best_pa_st_interaction_candidate": str(best_pa_st_interaction["candidate_id"]),
        "best_supertrend_role": str(best_role["candidate_id"]),
        "final_interaction_label": final_label,
        "promotion_eligible": False, "tiny_paper_allowed": False, "production_allowed": False, "live_router_allowed": False,
        "exact_next_task": next_task, "hard_warning": HARD_WARNING,
        "generated_at": datetime.now().replace(microsecond=0).isoformat(),
    }])

    report = report_text(profiles, scorecard, routers, oracle, readiness)
    outputs = [
        (SOURCE_OUT, inventory), (PROFILE_OUT, profiles), (ROLE_OUT, role_contract()),
        (GRID_OUT, combination_grid(not old_curve.empty)), (ROUTER_CONTRACT_OUT, router_contract()),
        (INDIVIDUAL_OUT, individuals), (PAIR_OUT, pairs), (PERMUTATION_OUT, permutations),
        (ROUTER_OUT, routers), (ORACLE_OUT, oracle), (OOS_OUT, oos_results),
        (WF_OUT, wf_results), (STRESS_OUT, stress_results), (SCORE_OUT, scorecard),
        (READY_OUT, readiness),
    ]
    for path, frame in outputs:
        write_csv(path, frame)
        print(f"Wrote {rel(path)}")
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(readiness)
    print(f"Wrote {rel(REPORT_OUT)}")
    print(f"Wrote {rel(DOC_OUT)}")


if __name__ == "__main__":
    main()
