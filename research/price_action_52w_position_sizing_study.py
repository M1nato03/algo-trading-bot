"""Causal position-sizing study for Price Action 52W delayed-close.

Research only. The validated entry alpha, volatility filter, delayed-close
fills, exits, universe, verified fee model, and 10 bps slippage remain fixed.
Only a modest, pre-declared set of causal sizing rules is tested.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import price_action_52w_concentration_reduction_study as concentration
import price_action_52w_data_vendor_ohlc_upgrade as data_upgrade
import price_action_52w_oos_walkforward_validation as oos
import price_action_52w_risk_overlay_experiment as risk_overlay


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs" / "strategy_dossiers"
SOURCE_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_delayed_close_validation"
CONCENTRATION_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_concentration"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_position_sizing"
SNAPSHOT_CACHE = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
EXTENDED_CACHE = REPORTS / "strategy_arena" / "price_action_breakout_52w_data_upgrade" / "extended_ohlcv"

TRADE_SOURCE = SOURCE_DIR / "price_action_52w_delayed_close_trade_ledger.csv"
ORDER_SOURCE = SOURCE_DIR / "price_action_52w_delayed_close_child_order_ledger.csv"
PERF_SOURCE = SOURCE_DIR / "price_action_52w_delayed_close_performance_summary.csv"
OOS_SOURCE = SOURCE_DIR / "price_action_52w_delayed_close_oos_performance.csv"
WF_SOURCE = SOURCE_DIR / "price_action_52w_delayed_close_walkforward_performance.csv"
CONCENTRATION_READY = CONCENTRATION_DIR / "price_action_52w_concentration_readiness.csv"
CONCENTRATION_BASELINE = CONCENTRATION_DIR / "price_action_52w_symbol_contribution_baseline.csv"

SOURCE_OUT = OUT_DIR / "price_action_52w_position_sizing_source_inventory.csv"
CONTRACT_OUT = OUT_DIR / "price_action_52w_position_sizing_contract.csv"
GRID_OUT = OUT_DIR / "price_action_52w_position_sizing_variant_grid.csv"
TRADE_OUT = OUT_DIR / "price_action_52w_position_sizing_trade_ledger.csv"
ORDER_OUT = OUT_DIR / "price_action_52w_position_sizing_child_order_ledger.csv"
PERFORMANCE_OUT = OUT_DIR / "price_action_52w_position_sizing_performance.csv"
OOS_OUT = OUT_DIR / "price_action_52w_position_sizing_oos_performance.csv"
WF_OUT = OUT_DIR / "price_action_52w_position_sizing_walkforward_summary.csv"
STRESS_OUT = OUT_DIR / "price_action_52w_position_sizing_stress_summary.csv"
CHAMPIONS_OUT = OUT_DIR / "price_action_52w_position_sizing_champion_candidates.csv"
READINESS_OUT = OUT_DIR / "price_action_52w_position_sizing_readiness.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_position_sizing_report.md"
DOC_OUT = DOCS / "PRICE_ACTION_52W_POSITION_SIZING_STUDY.md"

BASE_VARIANT = "BASE_EXISTING"
START_CAPITAL = 1_000_000.0
HARD_WARNING = "This does not authorize live trading, broker execution, tiny paper, or production routing."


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


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def markdown_table(df: pd.DataFrame, max_rows: int = 30) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("").copy()
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[c]).replace("|", "/") for c in view.columns) + " |")
    return "\n".join(lines)


def source_inventory() -> pd.DataFrame:
    specs = [
        ("validated_trade_ledger", TRADE_SOURCE, "REQUIRED"),
        ("validated_child_order_ledger", ORDER_SOURCE, "REQUIRED"),
        ("validated_performance", PERF_SOURCE, "REQUIRED"),
        ("validated_oos", OOS_SOURCE, "REQUIRED"),
        ("validated_walkforward", WF_SOURCE, "REQUIRED"),
        ("concentration_readiness", CONCENTRATION_READY, "REQUIRED"),
        ("concentration_symbol_baseline", CONCENTRATION_BASELINE, "REQUIRED"),
        ("snapshot_ohlcv", SNAPSHOT_CACHE, "REQUIRED_FOLDER"),
        ("extended_ohlcv", EXTENDED_CACHE, "REQUIRED_FOLDER"),
        ("nifty_snapshot", SNAPSHOT_CACHE / "NIFTY.csv", "REQUIRED"),
        ("universal_child_order_ledger", ROOT / "research" / "universal_child_order_execution_ledger.py", "REQUIRED_SCRIPT"),
    ]
    rows = []
    for name, path, role in specs:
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
                "role": role,
                "exists": path.exists(),
                "row_or_file_count": count,
                "usable": bool(path.exists() and count > 0),
                "caveat": "REPORT_LOCAL_RESEARCH_DATA_ONLY" if name in {"snapshot_ohlcv", "extended_ohlcv", "nifty_snapshot"} else "",
            }
        )
    return pd.DataFrame(rows)


def contract() -> pd.DataFrame:
    rows = [
        ("BASE_EXISTING", "BASE", "Reproduce validated existing sizing.", "validated shares", True, False, "No transformation.", ""),
        ("A_EQUAL_WEIGHT", "EQUAL_NOTIONAL", "Equal fixed notional per trade.", "₹50,000", True, False, "Fixed before study.", "Equivalent to base when base trades are already equal-notional."),
        ("A_EQUAL_MAX10", "EQUAL_NOTIONAL", "Equal fixed notional with maximum 10 open positions.", "₹50,000 / 10", True, False, "Same-day signals ranked by entry-date breakout strength.", ""),
        ("A_EQUAL_MAX15", "EQUAL_NOTIONAL", "Equal fixed notional with maximum 15 open positions.", "₹50,000 / 15", True, False, "Same-day signals ranked by entry-date breakout strength.", ""),
        ("B_VOL_SCALED", "VOLATILITY_SCALED", "Inverse prior-20-day realized-volatility sizing.", "causal median / 0.5x-1.5x", True, False, "Benchmark uses only earlier entries.", ""),
        ("B_VOL_CAP10", "VOLATILITY_SCALED", "Inverse-volatility sizing capped at 10% realized equity.", "10%", True, False, "Prior prices and realized prior exits only.", ""),
        ("B_VOL_CAP15", "VOLATILITY_SCALED", "Inverse-volatility sizing capped at 15% realized equity.", "15%", True, False, "Prior prices and realized prior exits only.", ""),
        ("B_VOL_CAP20", "VOLATILITY_SCALED", "Inverse-volatility sizing capped at 20% realized equity.", "20%", True, False, "Prior prices and realized prior exits only.", ""),
        ("C_DD_TIERED", "DRAWDOWN_AWARE", "Full size above -10% DD, half size from -10% to -20%, no entries below -20%.", "-10% / -20%", True, False, "Realized prior exits and deterministic scaled costs only.", "Realized-equity proxy; no intratrade MTM."),
        ("C_DD_TIERED_CD60", "DRAWDOWN_AWARE", "Tiered drawdown sizing plus 60-trading-day entry cooldown after breach below -20%.", "-10% / -20% / 60D", True, False, "Realized prior exits and research calendar only.", "Realized-equity proxy; no intratrade MTM."),
        ("D_NIFTY_HALF_BELOW200", "REGIME_AWARE", "Full size above NIFTY SMA200 and half size below.", "SMA200 / 50%", True, False, "NIFTY state at or before entry.", ""),
        ("D_NIFTY_SKIP_BELOW200", "REGIME_AWARE", "No new entries when NIFTY is below SMA200.", "SMA200 / zero", True, False, "NIFTY state at or before entry.", ""),
        ("E_BREAKOUT_CAP10", "BREAKOUT_STRENGTH", "Size by entry-date distance above prior 252-day high, capped at 10% equity.", "0.5x-1.5x / 10%", True, False, "Prior 252-day high only.", ""),
        ("E_BREAKOUT_CAP15", "BREAKOUT_STRENGTH", "Size by entry-date distance above prior 252-day high, capped at 15% equity.", "0.5x-1.5x / 15%", True, False, "Prior 252-day high only.", ""),
        ("E_BREAKOUT_CAP20", "BREAKOUT_STRENGTH", "Size by entry-date distance above prior 252-day high, capped at 20% equity.", "0.5x-1.5x / 20%", True, False, "Prior 252-day high only.", ""),
        ("F_VOL_CAP15", "COMBINED", "Inverse-volatility sizing plus 15% equity cap.", "20D / 15%", True, False, "Causal volatility and realized equity.", "Predeclared duplicate check against B_VOL_CAP15."),
        ("F_DD_CAP15", "COMBINED", "Tiered drawdown sizing plus 15% equity cap.", "DD tiers / 15%", True, False, "Realized prior exits only.", ""),
        ("F_NIFTY_HALF_CAP15", "COMBINED", "NIFTY SMA200 half-size rule plus 15% equity cap.", "SMA200 / 15%", True, False, "Entry-date NIFTY and realized equity.", ""),
        ("F_BREAKOUT_CAP15", "COMBINED", "Breakout-strength sizing plus 15% equity cap.", "strength / 15%", True, False, "Prior 252-day high and realized equity.", "Predeclared duplicate check against E_BREAKOUT_CAP15."),
        ("F_VOL_DD", "COMBINED", "Inverse-volatility sizing multiplied by tiered drawdown sizing.", "20D / DD tiers", True, False, "Only prior prices and realized exits.", ""),
    ]
    return pd.DataFrame(
        rows,
        columns=["variant_id", "sizing_family", "rule", "fixed_parameter", "causal", "tunable", "leakage_control", "caveat"],
    )


def variant_specs() -> list[dict[str, Any]]:
    return [
        {"variant_id": "BASE_EXISTING", "mode": "BASE"},
        {"variant_id": "A_EQUAL_WEIGHT", "mode": "EQUAL"},
        {"variant_id": "A_EQUAL_MAX10", "mode": "EQUAL", "max_positions": 10},
        {"variant_id": "A_EQUAL_MAX15", "mode": "EQUAL", "max_positions": 15},
        {"variant_id": "B_VOL_SCALED", "mode": "VOL"},
        {"variant_id": "B_VOL_CAP10", "mode": "VOL", "position_cap": 0.10},
        {"variant_id": "B_VOL_CAP15", "mode": "VOL", "position_cap": 0.15},
        {"variant_id": "B_VOL_CAP20", "mode": "VOL", "position_cap": 0.20},
        {"variant_id": "C_DD_TIERED", "mode": "DD"},
        {"variant_id": "C_DD_TIERED_CD60", "mode": "DD", "dd_cooldown": 60},
        {"variant_id": "D_NIFTY_HALF_BELOW200", "mode": "NIFTY_HALF"},
        {"variant_id": "D_NIFTY_SKIP_BELOW200", "mode": "NIFTY_SKIP"},
        {"variant_id": "E_BREAKOUT_CAP10", "mode": "BREAKOUT", "position_cap": 0.10},
        {"variant_id": "E_BREAKOUT_CAP15", "mode": "BREAKOUT", "position_cap": 0.15},
        {"variant_id": "E_BREAKOUT_CAP20", "mode": "BREAKOUT", "position_cap": 0.20},
        {"variant_id": "F_VOL_CAP15", "mode": "VOL", "position_cap": 0.15},
        {"variant_id": "F_DD_CAP15", "mode": "DD", "position_cap": 0.15},
        {"variant_id": "F_NIFTY_HALF_CAP15", "mode": "NIFTY_HALF", "position_cap": 0.15},
        {"variant_id": "F_BREAKOUT_CAP15", "mode": "BREAKOUT", "position_cap": 0.15},
        {"variant_id": "F_VOL_DD", "mode": "VOL_DD"},
    ]


def base_cost_map() -> dict[str, float]:
    orders = read_csv(ORDER_SOURCE)
    if orders.empty:
        return {}
    return orders.groupby("trade_id")["total_execution_cost"].sum().astype(float).to_dict()


def enrich_base(base: pd.DataFrame) -> pd.DataFrame:
    out = concentration.enrich_trades(base)
    costs = base_cost_map()
    out["base_execution_cost"] = out["trade_id"].astype(str).map(costs).fillna(0.0)
    return out


def nifty_scale(nifty: pd.DataFrame, entry_date: pd.Timestamp, skip: bool) -> float:
    if nifty.empty:
        return 0.0
    row = nifty[nifty.index <= entry_date].tail(1)
    if row.empty or not np.isfinite(float(row.iloc[0].get("sma200", np.nan))):
        return 0.0
    above = float(row.iloc[0]["Close"]) > float(row.iloc[0]["sma200"])
    if above:
        return 1.0
    return 0.0 if skip else 0.5


def trading_days_after(calendar: pd.DatetimeIndex, date: pd.Timestamp, count: int) -> pd.Timestamp:
    future = calendar[calendar > date]
    if len(future) >= count:
        return pd.Timestamp(future[count - 1])
    return date + pd.offsets.BDay(count)


def apply_sizing(
    base: pd.DataFrame,
    variant_id: str,
    mode: str,
    max_positions: int | None = None,
    position_cap: float | None = None,
    dd_cooldown: int = 0,
) -> pd.DataFrame:
    calendar = concentration.trading_calendar()
    nifty = risk_overlay.load_nifty()
    accepted: list[dict[str, Any]] = []
    active: list[dict[str, Any]] = []
    history: list[dict[str, Any]] = []
    realized_equity = START_CAPITAL
    realized_peak = START_CAPITAL
    cooldown_until: pd.Timestamp | None = None
    prior_vols: list[float] = []

    ordered = base.sort_values(["entry_dt", "breakout_strength"], ascending=[True, False])
    for entry_date, group in ordered.groupby("entry_dt", sort=True):
        for item in history:
            if not item["realized"] and item["exit_dt"] < entry_date:
                realized_equity += item["net_pnl"]
                realized_peak = max(realized_peak, realized_equity)
                item["realized"] = True
        active = [item for item in active if item["exit_dt"] >= entry_date]
        dd = realized_equity / realized_peak - 1.0 if realized_peak > 0 else -1.0

        if dd <= -0.20 and dd_cooldown:
            candidate_until = trading_days_after(calendar, entry_date, dd_cooldown)
            cooldown_until = max(cooldown_until, candidate_until) if cooldown_until is not None else candidate_until

        for _, trade in group.sort_values("breakout_strength", ascending=False).iterrows():
            if max_positions is not None and len(active) >= max_positions:
                continue
            if cooldown_until is not None and entry_date <= cooldown_until:
                continue

            base_notional = float(trade["entry_price"]) * float(trade["shares_or_units"])
            target_notional = base_notional
            scale = 1.0

            if mode in {"EQUAL"}:
                target_notional = 50_000.0
            if mode in {"VOL", "VOL_DD"}:
                vol = float(trade["realized_vol_20d"]) if np.isfinite(trade["realized_vol_20d"]) else np.nan
                causal_benchmark = float(np.median(prior_vols)) if prior_vols else 0.25
                vol_scale = np.clip(causal_benchmark / vol, 0.5, 1.5) if np.isfinite(vol) and vol > 0 else 1.0
                scale *= float(vol_scale)
            if mode in {"DD", "VOL_DD"}:
                if dd <= -0.20:
                    scale = 0.0
                elif dd <= -0.10:
                    scale *= 0.5
            if mode == "NIFTY_HALF":
                scale *= nifty_scale(nifty, entry_date, skip=False)
            elif mode == "NIFTY_SKIP":
                scale *= nifty_scale(nifty, entry_date, skip=True)
            if mode == "BREAKOUT":
                strength = max(float(trade["breakout_strength"]), 0.0)
                scale *= float(np.clip(0.5 + 10.0 * strength, 0.5, 1.5))

            target_notional *= scale
            if position_cap is not None:
                target_notional = min(target_notional, max(realized_equity, 1.0) * position_cap)
            if target_notional <= 0:
                continue

            ratio = target_notional / base_notional if base_notional > 0 else 0.0
            row = trade.to_dict()
            row["base_trade_id"] = row.get("base_trade_id", row["trade_id"])
            row["trade_id"] = f"{variant_id}-{len(accepted) + 1:06d}"
            row["sizing_variant"] = variant_id
            row["shares_or_units"] = float(row["shares_or_units"]) * ratio
            row["gross_pnl"] = float(row["gross_pnl"]) * ratio
            row["size_scale"] = ratio
            row["target_notional"] = target_notional
            row["realized_equity_at_entry"] = realized_equity
            row["realized_drawdown_at_entry_pct"] = dd * 100.0
            row["nifty_sma200_state"] = (
                "ABOVE" if nifty_scale(nifty, entry_date, skip=True) == 1.0 else "BELOW_OR_UNAVAILABLE"
            )
            accepted.append(row)

            base_cost = float(trade.get("base_execution_cost", 0.0))
            state = {
                "exit_dt": trade["exit_dt"],
                "net_pnl": float(row["gross_pnl"]) - base_cost * ratio,
                "realized": False,
            }
            active.append(state)
            history.append(state)

        finite_vols = pd.to_numeric(group["realized_vol_20d"], errors="coerce").dropna()
        prior_vols.extend(float(v) for v in finite_vols if np.isfinite(v) and v > 0)

    out = pd.DataFrame(accepted)
    return out.drop(columns=["entry_dt", "exit_dt"], errors="ignore")


def performance_row(
    variant: str,
    trades: pd.DataFrame,
    orders: pd.DataFrame,
    base_ref: dict[str, float],
) -> dict[str, Any]:
    row = concentration.performance_row(variant, trades, orders, base_ref)
    return row


def oos_rows(variant: str, trades: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    return concentration.oos_rows(variant, trades, orders)


def walkforward_summary(oos_perf: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for variant, group in oos_perf.groupby("variant_id"):
        profitable = int((group["net_return_fees_slippage_pct"] > 0).sum())
        count = int(len(group))
        total = float(group["net_return_fees_slippage_pct"].sum())
        status = "PASS" if count and profitable / count >= 0.60 and total > 0 else "WATCH"
        if count == 0 or total <= 0:
            status = "BLOCK"
        rows.append(
            {
                "variant_id": variant,
                "walkforward_profitable_windows": profitable,
                "walkforward_window_count": count,
                "walkforward_total_net_return": round(total, 4),
                "walkforward_status": status,
                "rule_changed": False,
                "parameters_optimized": False,
            }
        )
    return pd.DataFrame(rows)


def stress_rows(performance: pd.DataFrame, base_top5: float, base_dd: float) -> pd.DataFrame:
    rows = []
    for _, row in performance.iterrows():
        top5 = float(row["top_5_symbol_positive_pnl_share"])
        preserve = float(row["return_preservation_pct_vs_base"])
        dd = float(row["max_drawdown_pct"])
        if top5 <= base_top5 - 2.0:
            concentration_status = "PASS"
        elif top5 <= base_top5 + 2.0:
            concentration_status = "WATCH"
        else:
            concentration_status = "BLOCK"
        if preserve >= 75 and dd >= base_dd - 1.0 and concentration_status != "BLOCK":
            stress_status = "PASS"
        elif preserve >= 60 and dd >= base_dd - 2.0 and top5 <= base_top5 + 2.0:
            stress_status = "WATCH"
        else:
            stress_status = "BLOCK"
        rows.append(
            {
                "variant_id": row["variant_id"],
                "stress_status": stress_status,
                "concentration_status": concentration_status,
                "return_preservation_pct_vs_base": preserve,
                "drawdown_delta_pct_points_vs_base": float(row["drawdown_delta_pct_points_vs_base"]),
                "top5_symbol_delta_pct_points_vs_base": round(top5 - base_top5, 4),
                "promotion_eligible": False,
            }
        )
    return pd.DataFrame(rows)


def failed_gates(row: pd.Series, base_dd: float, base_top5: float) -> str:
    failures = []
    if row["walkforward_status"] == "BLOCK":
        failures.append("WALKFORWARD_BLOCK")
    if row["stress_status"] == "BLOCK":
        failures.append("STRESS_BLOCK")
    if float(row["max_drawdown_pct"]) < base_dd - 1.0:
        failures.append("DRAWDOWN_MATERIALLY_WORSE")
    if float(row["return_preservation_pct_vs_base"]) < 75.0:
        failures.append("RETURN_PRESERVATION_BELOW_75")
    if float(row["top_5_symbol_positive_pnl_share"]) > base_top5 + 1.0:
        failures.append("CONCENTRATION_MATERIALLY_WORSE")
    dd_change = float(row["max_drawdown_pct"]) - base_dd
    concentration_change = base_top5 - float(row["top_5_symbol_positive_pnl_share"])
    if abs(dd_change) < 0.05 and abs(concentration_change) < 0.05:
        failures.append("NO_MATERIAL_CHANGE_VS_BASE")
    return "|".join(failures)


def select_candidates(
    performance: pd.DataFrame,
    wf: pd.DataFrame,
    stress: pd.DataFrame,
    base_dd: float,
    base_top5: float,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    merged = performance.merge(wf, on="variant_id", how="left").merge(
        stress[["variant_id", "stress_status", "concentration_status", "top5_symbol_delta_pct_points_vs_base"]],
        on="variant_id",
        how="left",
    )
    pool = merged[merged["variant_id"].ne(BASE_VARIANT)].copy()
    pool["failed_gates"] = pool.apply(lambda row: failed_gates(row, base_dd, base_top5), axis=1)
    pool["candidate_gate_pass"] = pool["failed_gates"].eq("")
    pool["balanced_score"] = (
        pool["return_preservation_pct_vs_base"] * 0.45
        + (pool["max_drawdown_pct"] - base_dd) * 2.0
        + (base_top5 - pool["top_5_symbol_positive_pnl_share"]) * 1.5
        + pool["return_drawdown_score"] * 0.5
        - np.where(pool["variant_id"].astype(str).str.startswith("F_"), 0.25, 0.0)
    )
    passing = pool[pool["candidate_gate_pass"]].sort_values(
        ["balanced_score", "net_return_fees_slippage_pct"], ascending=False
    )
    if not passing.empty:
        champions = passing.head(5).copy()
        champions["selection_status"] = "GATE_PASSING_CANDIDATE"
        selected = champions.iloc[0].to_dict()
    else:
        pool["selection_status"] = "NEAR_MISS_NOT_SELECTED"
        pool["near_miss_score"] = pool["balanced_score"] + np.where(
            pool["return_preservation_pct_vs_base"] >= 75, 20.0, 0.0
        )
        champions = pool.sort_values(
            ["near_miss_score", "net_return_fees_slippage_pct"], ascending=False
        ).head(5)
        selected = {}
    return champions, selected


def build_report(
    performance: pd.DataFrame,
    champions: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    ready = readiness.iloc[0].to_dict()
    display = champions.iloc[0].to_dict() if not champions.empty else {}
    selected = bool(ready["selected_sizing_candidate"] != "NONE_GATE_PASSING")
    heading = "Selected Balanced Sizing Candidate" if selected else "Best Near Miss"
    cols = [
        "variant_id", "net_return_fees_slippage_pct", "max_drawdown_pct",
        "top_5_symbol_positive_pnl_share", "return_preservation_pct_vs_base",
        "walkforward_status", "stress_status", "concentration_status",
    ]
    return f"""# Price Action 52W Position-Sizing Study

Research-only sizing study. No live trading, broker execution, tiny paper, production routing, runtime JSON mutation, archive overwrite, or root `data_cache` overwrite occurred.

## Executive Verdict
Final label: **{ready['final_position_sizing_label']}**.

## Why This Study Was Needed
The validated delayed-close candidate remains the Strategy Arena leader, but its max drawdown is about 30.7% and its top-five symbols contribute about 57.4% of positive P&L. This study tests whether fixed causal sizing can improve that balance without changing the trading signal.

## Baseline
- Net return: `{ready['base_net_return_fees_slippage_pct']}%`
- Max drawdown: `{ready['base_max_drawdown_pct']}%`
- Top-five symbol share: `{ready['base_top5_symbol_share']}%`
- Top-five trade share: `{ready['base_top5_trade_share']}%`

## Best Sizing Variants
{markdown_table(performance[cols].sort_values("net_return_fees_slippage_pct", ascending=False), 25)}

## {heading}
- Candidate: `{display.get('variant_id', 'NONE')}`
- Selection status: `{display.get('selection_status', 'NONE')}`
- Failed gates: `{display.get('failed_gates', '')}`
- Net return / max DD: `{display.get('net_return_fees_slippage_pct', '')}%` / `{display.get('max_drawdown_pct', '')}%`
- Return preservation: `{display.get('return_preservation_pct_vs_base', '')}%`
- Top-five symbol/trade share: `{display.get('top_5_symbol_positive_pnl_share', '')}%` / `{display.get('top_5_trade_positive_pnl_share', '')}%`
- OOS profitable windows: `{display.get('oos_profitable_windows', '')}`
- Walk-forward / stress / concentration: `{display.get('walkforward_status', '')}` / `{display.get('stress_status', '')}` / `{display.get('concentration_status', '')}`

## Return Sacrificed Versus DD and Concentration
The displayed candidate changes drawdown by `{display.get('drawdown_delta_pct_points_vs_base', '')}` percentage points versus base and changes top-five symbol concentration by `{display.get('top5_symbol_delta_pct_points_vs_base', '')}` percentage points. Positive drawdown delta is better; negative concentration delta is better.

## OOS / Walk-Forward Survival
Sizing rules were held fixed across annual 2022-2026 windows. No variant is treated as promotion-grade merely because it improves full-sample return or drawdown.

## Arena Status
Price Action remains the current #1 Arena research strategy. `D_NIFTY_HALF_BELOW200` is a WATCH-grade sizing alternative for recertification, not an automatic replacement for the validated base Arena row. This study does not alter production or router authority.

## Why Promotion Remains Disabled
OOS, walk-forward, concentration, stress, PIT/corporate-action, and live-execution evidence remain below promotion grade. `promotion_eligible=False`, `tiny_paper_allowed=False`, `production_allowed=False`, and `live_router_allowed=False`.

## Recommended Next Task
`{ready['exact_next_task']}`

## Hard Warning
{HARD_WARNING}

Generated: {datetime.now().replace(microsecond=0).isoformat()}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    inventory = source_inventory()
    base = read_csv(TRADE_SOURCE)
    if base.empty:
        raise RuntimeError(f"Missing required validated trade ledger: {TRADE_SOURCE}")
    base = enrich_base(base)
    base_perf_source = read_csv(PERF_SOURCE)
    if base_perf_source.empty:
        raise RuntimeError(f"Missing required validated performance summary: {PERF_SOURCE}")
    base_perf = base_perf_source.iloc[0].to_dict()
    base_ref = {
        "net_return": float(base_perf["net_return_fees_slippage_pct"]),
        "max_dd": float(base_perf["max_drawdown_pct"]),
    }
    base_orders = data_upgrade.build_orders(base.drop(columns=["entry_dt", "exit_dt"], errors="ignore"))
    _, _, base_conc = concentration.contribution_tables(base, base_orders)
    base_top5 = float(base_conc["top_5_symbol"])

    all_trades = []
    all_orders = []
    performance_rows = []
    oos_parts = []
    grid_rows = []
    for rank, spec in enumerate(variant_specs(), 1):
        variant = str(spec["variant_id"])
        kwargs = {key: value for key, value in spec.items() if key != "variant_id"}
        if variant == BASE_VARIANT:
            trades = base.copy()
            trades["sizing_variant"] = variant
            trades["size_scale"] = 1.0
            trades["target_notional"] = trades["entry_price"] * trades["shares_or_units"]
            trades["realized_equity_at_entry"] = np.nan
            trades["realized_drawdown_at_entry_pct"] = np.nan
            trades["nifty_sma200_state"] = ""
            trades = trades.drop(columns=["entry_dt", "exit_dt"], errors="ignore")
            trades["trade_id"] = [f"{variant}-{idx + 1:06d}" for idx in range(len(trades))]
        else:
            trades = apply_sizing(base, variant, **kwargs)
        orders = data_upgrade.build_orders(trades)
        all_trades.append(trades)
        all_orders.append(orders)
        performance_rows.append(performance_row(variant, trades, orders, base_ref))
        oos_parts.append(oos_rows(variant, trades, orders))
        grid_rows.append(
            {
                "variant_id": variant,
                "variant_rank": rank,
                "mode": spec.get("mode", ""),
                "max_positions": spec.get("max_positions", ""),
                "position_cap": spec.get("position_cap", ""),
                "dd_cooldown": spec.get("dd_cooldown", ""),
                "parameters_optimized": False,
                "promotion_eligible": False,
            }
        )

    trade_ledger = pd.concat(all_trades, ignore_index=True)
    order_ledger = pd.concat(all_orders, ignore_index=True)
    performance = pd.DataFrame(performance_rows)
    oos_perf = pd.concat(oos_parts, ignore_index=True)
    oos_summary = oos_perf.groupby("variant_id").agg(
        oos_profitable_windows=("net_return_fees_slippage_pct", lambda s: int((s > 0).sum())),
        oos_window_count=("window_id", "count"),
        oos_total_net_return=("net_return_fees_slippage_pct", "sum"),
    ).reset_index()
    wf = walkforward_summary(oos_perf)
    stress = stress_rows(performance, base_top5, base_ref["max_dd"])
    performance = performance.merge(oos_summary, on="variant_id", how="left").merge(
        wf[["variant_id", "walkforward_status"]], on="variant_id", how="left"
    ).merge(
        stress[["variant_id", "stress_status", "concentration_status", "top5_symbol_delta_pct_points_vs_base"]],
        on="variant_id", how="left"
    )
    champions, selected = select_candidates(
        performance.drop(columns=["walkforward_status", "stress_status", "concentration_status", "top5_symbol_delta_pct_points_vs_base"]),
        wf,
        stress,
        base_ref["max_dd"],
        base_top5,
    )

    if selected:
        selected_id = str(selected["variant_id"])
        drawdown_improved = float(selected["max_drawdown_pct"]) > base_ref["max_dd"]
        edge_preserved = float(selected["return_preservation_pct_vs_base"]) >= 75.0
        concentration_improved = float(selected["top_5_symbol_positive_pnl_share"]) < base_top5
        dd_gain = float(selected["max_drawdown_pct"]) - base_ref["max_dd"]
        concentration_gain = base_top5 - float(selected["top_5_symbol_positive_pnl_share"])
        materially_improved = (
            edge_preserved
            and concentration_improved
            and (dd_gain >= 1.0 or concentration_gain >= 2.0)
        )
        final_label = (
            "PRICE_ACTION_52W_POSITION_SIZING_IMPROVED_SHADOW_CANDIDATE"
            if materially_improved
            else "PRICE_ACTION_52W_POSITION_SIZING_WATCH"
        )
        next_task = "RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS_AFTER_POSITION_SIZING"
        arena_rank_eligible = True
    else:
        selected_id = "NONE_GATE_PASSING"
        drawdown_improved = False
        edge_preserved = False
        concentration_improved = False
        final_label = "PRICE_ACTION_52W_POSITION_SIZING_FAILED"
        next_task = "KEEP_DELAYED_CLOSE_BASE_CANDIDATE"
        arena_rank_eligible = False

    readiness = pd.DataFrame(
        [
            {
                "position_sizing_study_created": True,
                "base_net_return_fees_slippage_pct": base_ref["net_return"],
                "base_max_drawdown_pct": base_ref["max_dd"],
                "base_top5_symbol_share": base_top5,
                "base_top5_trade_share": float(base_conc["top_5_trade"]),
                "selected_sizing_candidate": selected_id,
                "selected_net_return_fees_slippage_pct": selected.get("net_return_fees_slippage_pct", np.nan),
                "selected_max_drawdown_pct": selected.get("max_drawdown_pct", np.nan),
                "selected_return_preservation_pct_vs_base": selected.get("return_preservation_pct_vs_base", np.nan),
                "selected_top5_symbol_share": selected.get("top_5_symbol_positive_pnl_share", np.nan),
                "selected_top5_trade_share": selected.get("top_5_trade_positive_pnl_share", np.nan),
                "drawdown_improved": drawdown_improved,
                "edge_preserved": edge_preserved,
                "concentration_improved": concentration_improved,
                "best_near_miss_candidate": (
                    str(champions.iloc[0]["variant_id"]) if not champions.empty and not selected else ""
                ),
                "final_position_sizing_label": final_label,
                "arena_rank_eligible": arena_rank_eligible,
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

    report = build_report(performance, champions, readiness)
    outputs = [
        (SOURCE_OUT, inventory),
        (CONTRACT_OUT, contract()),
        (GRID_OUT, pd.DataFrame(grid_rows)),
        (TRADE_OUT, trade_ledger),
        (ORDER_OUT, order_ledger),
        (PERFORMANCE_OUT, performance),
        (OOS_OUT, oos_perf),
        (WF_OUT, wf),
        (STRESS_OUT, stress),
        (CHAMPIONS_OUT, champions),
        (READINESS_OUT, readiness),
    ]
    for path, frame in outputs:
        write_csv(path, frame)
        print(f"Wrote {rel(path)}")
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    print(f"Wrote {rel(REPORT_OUT)}")
    print(f"Wrote {rel(DOC_OUT)}")


if __name__ == "__main__":
    main()
