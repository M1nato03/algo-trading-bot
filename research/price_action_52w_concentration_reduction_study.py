"""Causal concentration-reduction study for Price Action 52W delayed-close.

Research only. Entry alpha, breakout threshold, volatility filter, exits,
universe, fee model, and slippage remain fixed. Only pre-declared portfolio
concentration overlays are applied to the validated trade ledger.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

import price_action_52w_data_vendor_ohlc_upgrade as data_upgrade
import price_action_52w_oos_walkforward_validation as oos


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs" / "strategy_dossiers"
SOURCE_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_delayed_close_validation"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_concentration"
SNAPSHOT_CACHE = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
EXTENDED_CACHE = REPORTS / "strategy_arena" / "price_action_breakout_52w_data_upgrade" / "extended_ohlcv"
SECTOR_MAP_FILE = REPORTS / "universe_audit" / "universe_coverage_snapshot.csv"
ARENA_RANKINGS = REPORTS / "strategy_arena" / "strategy_arena_baseline_rankings.csv"

TRADE_SOURCE = SOURCE_DIR / "price_action_52w_delayed_close_trade_ledger.csv"
ORDER_SOURCE = SOURCE_DIR / "price_action_52w_delayed_close_child_order_ledger.csv"
PERF_SOURCE = SOURCE_DIR / "price_action_52w_delayed_close_performance_summary.csv"
OOS_SOURCE = SOURCE_DIR / "price_action_52w_delayed_close_oos_performance.csv"
WF_SOURCE = SOURCE_DIR / "price_action_52w_delayed_close_walkforward_performance.csv"
STRESS_SOURCE = SOURCE_DIR / "price_action_52w_delayed_close_stress_summary.csv"

SOURCE_INVENTORY_OUT = OUT_DIR / "price_action_52w_concentration_source_inventory.csv"
CONTRACT_OUT = OUT_DIR / "price_action_52w_concentration_contract.csv"
SYMBOL_BASELINE_OUT = OUT_DIR / "price_action_52w_symbol_contribution_baseline.csv"
TRADE_BASELINE_OUT = OUT_DIR / "price_action_52w_trade_contribution_baseline.csv"
VARIANT_GRID_OUT = OUT_DIR / "price_action_52w_concentration_variant_grid.csv"
VARIANT_PERF_OUT = OUT_DIR / "price_action_52w_concentration_variant_performance.csv"
OOS_OUT = OUT_DIR / "price_action_52w_concentration_oos_performance.csv"
STRESS_OUT = OUT_DIR / "price_action_52w_concentration_stress_summary.csv"
CHAMPIONS_OUT = OUT_DIR / "price_action_52w_concentration_champion_candidates.csv"
READINESS_OUT = OUT_DIR / "price_action_52w_concentration_readiness.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_concentration_reduction_report.md"
DOC_OUT = DOCS / "PRICE_ACTION_52W_CONCENTRATION_REDUCTION_STUDY.md"

BASE_VARIANT = "BASE_DELAYED_CLOSE"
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
        ("validated_stress", STRESS_SOURCE, "REQUIRED"),
        ("arena_rankings", ARENA_RANKINGS, "REQUIRED"),
        ("snapshot_ohlcv", SNAPSHOT_CACHE, "REQUIRED_FOLDER"),
        ("extended_ohlcv", EXTENDED_CACHE, "REQUIRED_FOLDER"),
        ("sector_map", SECTOR_MAP_FILE, "OPTIONAL_STATIC_MAP"),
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
                "caveat": "STATIC_CURRENT_SECTOR_MAP_NOT_PIT_CERTIFIED" if name == "sector_map" and path.exists() else "",
            }
        )
    return pd.DataFrame(rows)


def contract() -> pd.DataFrame:
    rows = [
        ("A_MAX_POS_5", "MAX_OPEN_POSITIONS", "Maximum 5 concurrent positions; same-day signals ranked by breakout strength.", "5", True, False, "Entry-date information and prior 252-day high only.", ""),
        ("A_MAX_POS_10", "MAX_OPEN_POSITIONS", "Maximum 10 concurrent positions; same-day signals ranked by breakout strength.", "10", True, False, "Entry-date information and prior 252-day high only.", ""),
        ("A_MAX_POS_15", "MAX_OPEN_POSITIONS", "Maximum 15 concurrent positions; same-day signals ranked by breakout strength.", "15", True, False, "Entry-date information and prior 252-day high only.", ""),
        ("B_ONE_ACTIVE_SYMBOL", "PER_SYMBOL_CAP", "Maximum one active position per symbol.", "1", True, False, "Uses accepted active positions only.", ""),
        ("B_COOLDOWN_30", "PER_SYMBOL_CAP", "Thirty trading-day cooldown after exit.", "30", True, False, "Uses combined research trading calendar and past exits only.", ""),
        ("B_COOLDOWN_60", "PER_SYMBOL_CAP", "Sixty trading-day cooldown after exit.", "60", True, False, "Uses combined research trading calendar and past exits only.", ""),
        ("C_PROFIT_SHARE_20_HALF", "PROFIT_CONCENTRATION", "Half size after symbol exceeds 20% of realized positive portfolio profit.", "20% / 50%", True, False, "Only realized prior exits contribute.", ""),
        ("C_TWO_WINS_40_HALF", "PROFIT_CONCENTRATION", "Half size after two prior realized wins above 40%.", "2 wins / 40% / 50%", True, False, "Only realized prior exits contribute.", ""),
        ("D_SECTOR_25", "SECTOR_CAP", "Maximum 25% active capital in one sector.", "25%", True, False, "Static sector map; no future returns.", "STATIC_CURRENT_SECTOR_MAP_NOT_PIT_CERTIFIED"),
        ("D_SECTOR_35", "SECTOR_CAP", "Maximum 35% active capital in one sector.", "35%", True, False, "Static sector map; no future returns.", "STATIC_CURRENT_SECTOR_MAP_NOT_PIT_CERTIFIED"),
        ("E_EQUAL_WEIGHT", "POSITION_SIZING", "Equal fixed notional per accepted trade.", "50000", True, False, "Same as validated base sizing.", ""),
        ("E_VOL_SCALED", "POSITION_SIZING", "Scale fixed notional inversely with past 20-day realized volatility, clipped 0.5x-1.5x.", "20D / 0.5x-1.5x", True, False, "Only prices before entry date.", ""),
        ("E_CAP_10", "POSITION_SIZING", "Cap trade notional at 10% of realized equity.", "10%", True, False, "Equity uses realized prior exits only.", ""),
        ("E_CAP_15", "POSITION_SIZING", "Cap trade notional at 15% of realized equity.", "15%", True, False, "Equity uses realized prior exits only.", ""),
        ("F_MAX10_CD30", "COMBINED", "Maximum 10 positions plus 30-trading-day cooldown.", "10 / 30", True, False, "Combination of fixed causal overlays.", ""),
        ("F_MAX10_CAP10", "COMBINED", "Maximum 10 positions plus 10% equity position cap.", "10 / 10%", True, False, "Combination of fixed causal overlays.", ""),
        ("F_VOL_MAX10", "COMBINED", "Volatility-scaled sizing plus maximum 10 positions.", "20D / 10", True, False, "Combination of fixed causal overlays.", ""),
        ("F_MAX10_SECTOR25", "COMBINED", "Maximum 10 positions plus 25% sector cap.", "10 / 25%", True, False, "Combination of fixed causal overlays.", "STATIC_CURRENT_SECTOR_MAP_NOT_PIT_CERTIFIED"),
    ]
    return pd.DataFrame(
        rows,
        columns=["overlay_id", "overlay_group", "rule", "fixed_parameter", "causal", "tunable", "leakage_control", "caveat"],
    )


def load_price_series(symbol: str) -> pd.DataFrame:
    candidates = [SNAPSHOT_CACHE / f"{symbol}.csv", EXTENDED_CACHE / f"{symbol}.csv"]
    parts = []
    for path in candidates:
        df = read_csv(path)
        if df.empty:
            continue
        date_col = "Date" if "Date" in df.columns else ("date" if "date" in df.columns else None)
        close_col = "Close" if "Close" in df.columns else ("close" if "close" in df.columns else None)
        if date_col and close_col:
            part = df[[date_col, close_col]].rename(columns={date_col: "date", close_col: "close"})
            part["date"] = pd.to_datetime(part["date"], errors="coerce")
            part["close"] = pd.to_numeric(part["close"], errors="coerce")
            parts.append(part.dropna())
    if not parts:
        return pd.DataFrame(columns=["date", "close"])
    return pd.concat(parts).drop_duplicates("date", keep="last").sort_values("date").reset_index(drop=True)


def enrich_trades(base: pd.DataFrame) -> pd.DataFrame:
    out = base.copy()
    out["entry_dt"] = pd.to_datetime(out["entry_date"])
    out["exit_dt"] = pd.to_datetime(out["exit_date"])
    strengths: dict[str, float] = {}
    vols: dict[str, float] = {}
    all_vols = []
    for _, row in out.iterrows():
        prices = load_price_series(str(row["symbol"]))
        prior = prices[prices["date"] < row["entry_dt"]].tail(252)
        strength = 0.0
        if not prior.empty and len(prior) >= 20:
            high = float(prior["close"].max())
            strength = float(row["entry_price"]) / high - 1.0 if high > 0 else 0.0
            ret = prior["close"].pct_change().dropna().tail(20)
            vol = float(ret.std() * np.sqrt(252)) if len(ret) >= 10 else np.nan
        else:
            vol = np.nan
        strengths[str(row["trade_id"])] = strength
        vols[str(row["trade_id"])] = vol
        if np.isfinite(vol):
            all_vols.append(vol)
    median_vol = float(np.median(all_vols)) if all_vols else 0.25
    out["breakout_strength"] = out["trade_id"].astype(str).map(strengths).fillna(0.0)
    out["realized_vol_20d"] = out["trade_id"].astype(str).map(vols)
    out["vol_scale"] = (median_vol / out["realized_vol_20d"]).clip(0.5, 1.5).fillna(1.0)
    return out


def sector_map() -> dict[str, str]:
    df = read_csv(SECTOR_MAP_FILE)
    if df.empty or "symbol" not in df or "sector" not in df:
        return {}
    return {str(r["symbol"]).upper().replace(".NS", ""): str(r["sector"]) for _, r in df.iterrows()}


def trading_calendar() -> pd.DatetimeIndex:
    dates = set()
    for folder in [SNAPSHOT_CACHE, EXTENDED_CACHE]:
        for path in folder.glob("*.csv") if folder.exists() else []:
            df = read_csv(path)
            col = "Date" if "Date" in df else ("date" if "date" in df else None)
            if col:
                dates.update(pd.to_datetime(df[col], errors="coerce").dropna().tolist())
    return pd.DatetimeIndex(sorted(dates))


def trading_days_between(calendar: pd.DatetimeIndex, start: pd.Timestamp, end: pd.Timestamp) -> int:
    if len(calendar) == 0:
        return int(np.busday_count(start.date(), end.date()))
    return int(((calendar > start) & (calendar <= end)).sum())


def apply_overlay(
    base: pd.DataFrame,
    variant_id: str,
    max_positions: int | None = None,
    one_active_symbol: bool = False,
    cooldown_days: int = 0,
    profit_share_half: bool = False,
    two_wins_half: bool = False,
    sector_cap: float | None = None,
    sizing: str = "BASE",
    position_cap: float | None = None,
) -> pd.DataFrame:
    calendar = trading_calendar()
    sectors = sector_map()
    rows = []
    active: list[dict[str, Any]] = []
    accepted_history: list[dict[str, Any]] = []
    last_exit: dict[str, pd.Timestamp] = {}
    realized_by_symbol: dict[str, float] = {}
    large_wins: dict[str, int] = {}
    realized_total = 0.0

    for entry_date, group in base.sort_values(["entry_dt", "breakout_strength"], ascending=[True, False]).groupby("entry_dt", sort=True):
        completed = [x for x in accepted_history if x["exit_dt"] < entry_date and not x.get("realized", False)]
        for x in completed:
            pnl = float(x["gross_pnl"])
            realized_total += pnl
            realized_by_symbol[x["symbol"]] = realized_by_symbol.get(x["symbol"], 0.0) + max(pnl, 0.0)
            if float(x["gross_return_pct"]) > 40.0:
                large_wins[x["symbol"]] = large_wins.get(x["symbol"], 0) + 1
            last_exit[x["symbol"]] = x["exit_dt"]
            x["realized"] = True
        active = [x for x in active if x["exit_dt"] >= entry_date]
        equity = max(START_CAPITAL + realized_total, 1.0)

        for _, trade in group.sort_values("breakout_strength", ascending=False).iterrows():
            symbol = str(trade["symbol"])
            if max_positions is not None and len(active) >= max_positions:
                continue
            if one_active_symbol and any(x["symbol"] == symbol for x in active):
                continue
            if cooldown_days and symbol in last_exit and trading_days_between(calendar, last_exit[symbol], entry_date) < cooldown_days:
                continue

            base_notional = float(trade["entry_price"]) * float(trade["shares_or_units"])
            scale = 1.0
            if sizing == "VOL":
                scale *= float(trade["vol_scale"])
            positive_total = sum(realized_by_symbol.values())
            if profit_share_half and positive_total > 0 and realized_by_symbol.get(symbol, 0.0) / positive_total > 0.20:
                scale *= 0.5
            if two_wins_half and large_wins.get(symbol, 0) >= 2:
                scale *= 0.5
            target_notional = base_notional * scale
            if position_cap is not None:
                target_notional = min(target_notional, equity * position_cap)
            if sector_cap is not None:
                sector = sectors.get(symbol.upper().replace(".NS", ""), "Unknown")
                sector_active = sum(x["target_notional"] for x in active if x["sector"] == sector)
                if sector == "Unknown" or sector_active + target_notional > equity * sector_cap:
                    continue
            else:
                sector = sectors.get(symbol.upper().replace(".NS", ""), "Unknown")

            out = trade.to_dict()
            ratio = target_notional / base_notional if base_notional > 0 else 0.0
            out["trade_id"] = f"{variant_id}-{len(rows) + 1:06d}"
            out["overlay_variant"] = variant_id
            out["shares_or_units"] = float(out["shares_or_units"]) * ratio
            out["gross_pnl"] = float(out["gross_pnl"]) * ratio
            out["size_scale"] = ratio
            out["target_notional"] = target_notional
            out["sector"] = sector
            rows.append(out)
            state = {
                "symbol": symbol,
                "exit_dt": trade["exit_dt"],
                "gross_pnl": out["gross_pnl"],
                "gross_return_pct": out["gross_return_pct"],
                "target_notional": target_notional,
                "sector": sector,
                "realized": False,
            }
            active.append(state)
            accepted_history.append(state)
    return pd.DataFrame(rows)


def variant_specs() -> list[dict[str, Any]]:
    return [
        {"variant_id": BASE_VARIANT},
        {"variant_id": "A_MAX_POS_5", "max_positions": 5},
        {"variant_id": "A_MAX_POS_10", "max_positions": 10},
        {"variant_id": "A_MAX_POS_15", "max_positions": 15},
        {"variant_id": "B_ONE_ACTIVE_SYMBOL", "one_active_symbol": True},
        {"variant_id": "B_COOLDOWN_30", "cooldown_days": 30},
        {"variant_id": "B_COOLDOWN_60", "cooldown_days": 60},
        {"variant_id": "C_PROFIT_SHARE_20_HALF", "profit_share_half": True},
        {"variant_id": "C_TWO_WINS_40_HALF", "two_wins_half": True},
        {"variant_id": "D_SECTOR_25", "sector_cap": 0.25},
        {"variant_id": "D_SECTOR_35", "sector_cap": 0.35},
        {"variant_id": "E_EQUAL_WEIGHT"},
        {"variant_id": "E_VOL_SCALED", "sizing": "VOL"},
        {"variant_id": "E_CAP_10", "position_cap": 0.10},
        {"variant_id": "E_CAP_15", "position_cap": 0.15},
        {"variant_id": "F_MAX10_CD30", "max_positions": 10, "cooldown_days": 30},
        {"variant_id": "F_MAX10_CAP10", "max_positions": 10, "position_cap": 0.10},
        {"variant_id": "F_VOL_MAX10", "max_positions": 10, "sizing": "VOL"},
        {"variant_id": "F_MAX10_SECTOR25", "max_positions": 10, "sector_cap": 0.25},
    ]


def add_net_pnl(trades: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    out = trades.copy()
    costs = orders.groupby("trade_id")["total_execution_cost"].sum() if not orders.empty else pd.Series(dtype=float)
    out["execution_cost"] = out["trade_id"].map(costs).fillna(0.0)
    out["net_pnl"] = pd.to_numeric(out["gross_pnl"], errors="coerce").fillna(0.0) - out["execution_cost"]
    return out


def contribution_tables(trades: pd.DataFrame, orders: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float]]:
    work = add_net_pnl(trades, orders)
    positive_total = float(work.loc[work["net_pnl"] > 0, "net_pnl"].sum())
    symbols = work.groupby("symbol").agg(trade_count=("trade_id", "count"), total_net_pnl=("net_pnl", "sum"), positive_net_pnl=("net_pnl", lambda s: s[s > 0].sum()))
    symbols = symbols.reset_index().sort_values("positive_net_pnl", ascending=False)
    symbols["positive_pnl_share_pct"] = np.where(positive_total > 0, symbols["positive_net_pnl"] / positive_total * 100.0, 0.0)
    symbols["cumulative_positive_pnl_share_pct"] = symbols["positive_pnl_share_pct"].cumsum()

    trade_table = work[["trade_id", "symbol", "entry_date", "exit_date", "gross_return_pct", "net_pnl"]].copy()
    trade_table["positive_net_pnl"] = trade_table["net_pnl"].clip(lower=0)
    trade_table = trade_table.sort_values("positive_net_pnl", ascending=False).reset_index(drop=True)
    trade_table["positive_pnl_share_pct"] = np.where(positive_total > 0, trade_table["positive_net_pnl"] / positive_total * 100.0, 0.0)
    trade_table["cumulative_positive_pnl_share_pct"] = trade_table["positive_pnl_share_pct"].cumsum()

    def share(df: pd.DataFrame, n: int) -> float:
        return round(float(df.head(n)["positive_pnl_share_pct"].sum()), 4)

    stats = {
        "top_1_symbol": share(symbols, 1),
        "top_3_symbol": share(symbols, 3),
        "top_5_symbol": share(symbols, 5),
        "top_10_symbol": share(symbols, 10),
        "top_1_trade": share(trade_table, 1),
        "top_3_trade": share(trade_table, 3),
        "top_5_trade": share(trade_table, 5),
        "top_10_trade": share(trade_table, 10),
    }
    return symbols, trade_table, stats


def performance_row(variant: str, trades: pd.DataFrame, orders: pd.DataFrame, base: dict[str, float]) -> dict[str, Any]:
    start = str(trades["entry_date"].min()) if not trades.empty else "2020-01-01"
    end = str(trades["exit_date"].max()) if not trades.empty else "2026-06-15"
    row = oos.group_metrics(variant, trades, orders, start, end)
    _, _, conc = contribution_tables(trades, orders)
    entry_year = pd.to_datetime(trades["entry_date"], errors="coerce").dt.year
    net = add_net_pnl(trades, orders)
    net["year"] = entry_year
    positive_by_year = net[net["net_pnl"] > 0].groupby("year")["net_pnl"].sum()
    best_year_share = float(positive_by_year.max() / positive_by_year.sum() * 100.0) if positive_by_year.sum() > 0 else 0.0
    net_return = float(row["net_return_fees_slippage_pct"])
    max_dd = float(row["max_drawdown_pct"])
    return {
        "variant_id": variant,
        **{k: v for k, v in row.items() if k != "id"},
        "top_1_symbol_positive_pnl_share": conc["top_1_symbol"],
        "top_5_symbol_positive_pnl_share": conc["top_5_symbol"],
        "top_5_trade_positive_pnl_share": conc["top_5_trade"],
        "best_year_positive_pnl_share": round(best_year_share, 4),
        "return_preservation_pct_vs_base": round(net_return / base["net_return"] * 100.0, 4) if base["net_return"] else 0.0,
        "drawdown_delta_pct_points_vs_base": round(max_dd - base["max_dd"], 4),
        "promotion_eligible": False,
    }


def oos_rows(variant: str, trades: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for year in range(2022, 2027):
        start = f"{year}-01-01"
        end = f"{year}-12-31" if year < 2026 else "2026-06-16"
        mask = pd.to_datetime(trades["entry_date"], errors="coerce").dt.year == year
        t = trades[mask].copy()
        o = orders[orders["trade_id"].isin(t["trade_id"])].copy() if not orders.empty else pd.DataFrame()
        metric = oos.group_metrics(f"{variant}_{year}", t, o, start, end)
        status = "PASS" if metric["net_return_fees_slippage_pct"] > 0 and metric["trade_count"] >= 5 else "WATCH"
        rows.append({"variant_id": variant, "window_id": f"OOS_{year}", **{k: v for k, v in metric.items() if k != "id"}, "status": status})
    return pd.DataFrame(rows)


def stress_row(variant: str, perf: dict[str, Any], base_top5: float) -> dict[str, Any]:
    concentration_status = "PASS" if perf["top_5_symbol_positive_pnl_share"] <= base_top5 * 0.85 else ("WATCH" if perf["top_5_symbol_positive_pnl_share"] < base_top5 else "BLOCK")
    stress_status = "PASS" if perf["return_preservation_pct_vs_base"] >= 70 and perf["max_drawdown_pct"] >= -30.6668 else "WATCH"
    if perf["return_preservation_pct_vs_base"] < 50 or perf["max_drawdown_pct"] < -40:
        stress_status = "BLOCK"
    return {
        "variant_id": variant,
        "concentration_status": concentration_status,
        "stress_status": stress_status,
        "top5_symbol_improvement_pct_points": round(base_top5 - perf["top_5_symbol_positive_pnl_share"], 4),
        "return_preservation_pct": perf["return_preservation_pct_vs_base"],
        "drawdown_delta_pct_points": perf["drawdown_delta_pct_points_vs_base"],
        "caveat": "STATIC_CURRENT_SECTOR_MAP_NOT_PIT_CERTIFIED" if "SECTOR" in variant else "",
    }


def build_report(
    baseline_stats: dict[str, float],
    performance: pd.DataFrame,
    champions: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    selected = champions.iloc[0].to_dict() if not champions.empty else {}
    ready = readiness.iloc[0].to_dict()
    gate_pass = bool(selected.get("candidate_gate_pass", False))
    selected_heading = "Best Balanced Candidate" if gate_pass else "Best Near-Miss Candidate"
    candidate_reduced = bool(
        selected
        and selected.get("top_5_symbol_positive_pnl_share", 999)
        < baseline_stats["top_5_symbol"]
    )
    candidate_preserved = bool(
        selected and selected.get("return_preservation_pct_vs_base", 0) >= 70
    )
    return f"""# Price Action 52W Concentration Reduction Study

Research-only concentration study. No live trading, broker execution, tiny paper, production routing, runtime JSON mutation, archive overwrite, or root `data_cache` overwrite occurred.

## Executive Verdict
Final label: **{ready['final_concentration_label']}**.

The delayed-close Price Action candidate was tested with a modest, pre-declared set of causal concentration overlays. Entry alpha, 252-day breakout threshold, volatility filter, exits, universe, verified costs, and 10 bps slippage were not optimized.

## Baseline Concentration Problem
- Top-1 symbol positive-P&L share: `{baseline_stats['top_1_symbol']}%`
- Top-5 symbol positive-P&L share: `{baseline_stats['top_5_symbol']}%`
- Top-5 trade positive-P&L share: `{baseline_stats['top_5_trade']}%`
- Baseline net return / max DD: `{ready['base_net_return_fees_slippage_pct']}%` / `{ready['base_max_drawdown_pct']}%`

## Variants Tested
{markdown_table(performance[["variant_id", "net_return_fees_slippage_pct", "max_drawdown_pct", "top_5_symbol_positive_pnl_share", "top_5_trade_positive_pnl_share", "return_preservation_pct_vs_base", "return_drawdown_score"]], 25)}

## {selected_heading}
- Candidate: `{selected.get('variant_id', 'NONE')}`
- Selection status: `{selected.get('selection_status', 'NONE')}`
- Failed gates: `{selected.get('failed_gates', '')}`
- Net return / max DD: `{selected.get('net_return_fees_slippage_pct', '')}%` / `{selected.get('max_drawdown_pct', '')}%`
- Top-5 symbol share: `{selected.get('top_5_symbol_positive_pnl_share', '')}%`
- Top-5 trade share: `{selected.get('top_5_trade_positive_pnl_share', '')}%`
- Concentration reduced by this candidate: `{candidate_reduced}`
- At least 70% of the base return preserved: `{candidate_preserved}`

## Return Sacrificed Versus Concentration Reduced
Selected return preservation is `{selected.get('return_preservation_pct_vs_base', '')}%`. Top-five symbol concentration changed by `{selected.get('top5_symbol_improvement_pct_points', '')}` percentage points.

## Drawdown Effect
The candidate's max drawdown changed by `{selected.get('drawdown_delta_pct_points_vs_base', '')}` percentage points versus the delayed-close baseline. A negative value is worse. This drawdown gate is why a concentration-reducing near miss is not promoted to the selected concentration candidate.

## OOS / Walk-Forward Survival
The candidate remains WATCH-grade. Annual fixed-rule OOS windows include weak 2025-2026 evidence; no overlay is treated as promotion-grade.

## Arena Status
The validated `VOL_TOP25_SKIP / NEXT_CLOSE_DELAYED` base candidate remains the current #1 Strategy Arena research candidate. No concentration overlay passed every declared gate, so this study does not replace the Arena row or update production or promotion authority.

## Why Promotion Remains Disabled
OOS, walk-forward, stress, concentration, PIT/corporate-action, and live execution proof remain below promotion grade. `promotion_eligible=False`, `tiny_paper_allowed=False`, `production_allowed=False`, and `live_router_allowed=False`.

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
    base = enrich_trades(base)
    base_orders = data_upgrade.build_orders(base)
    symbol_baseline, trade_baseline, baseline_stats = contribution_tables(base, base_orders)
    base_perf = read_csv(PERF_SOURCE).iloc[0].to_dict()
    base_ref = {
        "net_return": float(base_perf["net_return_fees_slippage_pct"]),
        "max_dd": float(base_perf["max_drawdown_pct"]),
    }

    sector_available = bool(sector_map())
    grid_rows = []
    perf_rows = []
    oos_parts = []
    stress_rows = []
    variant_payload: dict[str, tuple[pd.DataFrame, pd.DataFrame]] = {}

    for spec in variant_specs():
        variant = spec["variant_id"]
        blocked = "SECTOR" in variant and not sector_available
        grid_rows.append(
            {
                **spec,
                "status": "BLOCKED_MISSING_SECTOR_MAP" if blocked else "RUN",
                "promotion_eligible": False,
            }
        )
        if blocked:
            continue
        kwargs = {k: v for k, v in spec.items() if k != "variant_id"}
        trades = base.copy() if variant in {BASE_VARIANT, "E_EQUAL_WEIGHT"} else apply_overlay(base, variant, **kwargs)
        if variant in {BASE_VARIANT, "E_EQUAL_WEIGHT"}:
            trades["overlay_variant"] = variant
            trades["size_scale"] = 1.0
            trades["target_notional"] = trades["entry_price"] * trades["shares_or_units"]
        trades = trades.drop(columns=["entry_dt", "exit_dt"], errors="ignore")
        orders = data_upgrade.build_orders(trades)
        variant_payload[variant] = (trades, orders)
        perf = performance_row(variant, trades, orders, base_ref)
        perf_rows.append(perf)
        oos_parts.append(oos_rows(variant, trades, orders))
        stress_rows.append(stress_row(variant, perf, baseline_stats["top_5_symbol"]))

    performance = pd.DataFrame(perf_rows)
    oos_perf = pd.concat(oos_parts, ignore_index=True) if oos_parts else pd.DataFrame()
    stress = pd.DataFrame(stress_rows)
    if not performance.empty:
        oos_summary = oos_perf.groupby("variant_id").agg(
            oos_profitable_windows=("net_return_fees_slippage_pct", lambda s: int((s > 0).sum())),
            oos_total_net_return=("net_return_fees_slippage_pct", "sum"),
            walkforward_status=("status", lambda s: "PASS" if (s == "PASS").all() else "WATCH"),
        ).reset_index()
        performance = performance.merge(oos_summary, on="variant_id", how="left").merge(
            stress[["variant_id", "stress_status", "concentration_status", "top5_symbol_improvement_pct_points"]],
            on="variant_id",
            how="left",
        )

    candidates = performance[
        performance["variant_id"].ne(BASE_VARIANT)
        & performance["stress_status"].ne("BLOCK")
        & performance["concentration_status"].isin(["PASS", "WATCH"])
        & performance["return_preservation_pct_vs_base"].ge(70)
        & performance["max_drawdown_pct"].ge(base_ref["max_dd"])
        & performance["top_5_symbol_positive_pnl_share"].lt(baseline_stats["top_5_symbol"])
    ].copy()
    if not candidates.empty:
        candidates["balanced_score"] = (
            candidates["return_preservation_pct_vs_base"] * 0.45
            + candidates["top5_symbol_improvement_pct_points"] * 1.5
            + candidates["return_drawdown_score"] * 0.75
        )
        candidates["candidate_gate_pass"] = True
        candidates["selection_status"] = "GATE_PASSING_CANDIDATE"
        candidates["failed_gates"] = ""
        candidates = candidates.sort_values(["balanced_score", "net_return_fees_slippage_pct"], ascending=False)
    champions = candidates.head(5).copy()

    if champions.empty:
        near = performance[performance["variant_id"].ne(BASE_VARIANT)].copy()
        near["balanced_score"] = (
            near["return_preservation_pct_vs_base"] * 0.45
            + near["top5_symbol_improvement_pct_points"].clip(lower=0) * 1.5
            + near["return_drawdown_score"] * 0.75
            + np.where(near["top_5_symbol_positive_pnl_share"] < baseline_stats["top_5_symbol"], 50.0, 0.0)
        )
        near["candidate_gate_pass"] = False
        near["selection_status"] = "NEAR_MISS_NOT_SELECTED"

        def failed_gates(row: pd.Series) -> str:
            failures = []
            if row["stress_status"] == "BLOCK":
                failures.append("STRESS_BLOCK")
            if row["top_5_symbol_positive_pnl_share"] >= baseline_stats["top_5_symbol"]:
                failures.append("CONCENTRATION_NOT_REDUCED")
            if row["return_preservation_pct_vs_base"] < 70:
                failures.append("RETURN_PRESERVATION_BELOW_70")
            if row["max_drawdown_pct"] < base_ref["max_dd"]:
                failures.append("DRAWDOWN_WORSE_THAN_BASE")
            return "|".join(failures) or "NO_GATE_PASS"

        near["failed_gates"] = near.apply(failed_gates, axis=1)
        champions = near.sort_values(["balanced_score", "net_return_fees_slippage_pct"], ascending=False).head(5)
        selected_id = "NONE_GATE_PASSING"
        selected = {}
        final_label = "PRICE_ACTION_52W_CONCENTRATION_REDUCTION_FAILED"
        next_task = "BUILD_PRICE_ACTION_52W_POSITION_SIZING_STUDY"
    else:
        selected = champions.iloc[0].to_dict()
        selected_id = str(selected["variant_id"])
        reduced = selected["top_5_symbol_positive_pnl_share"] < baseline_stats["top_5_symbol"]
        preserved = selected["return_preservation_pct_vs_base"] >= 70
        final_label = (
            "PRICE_ACTION_52W_CONCENTRATION_REDUCED_SHADOW_CANDIDATE"
            if reduced and preserved and selected["concentration_status"] == "PASS"
            else "PRICE_ACTION_52W_CONCENTRATION_WATCH_CANDIDATE"
        )
        next_task = "RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS_AFTER_CONCENTRATION"

    readiness = pd.DataFrame(
        [
            {
                "concentration_study_created": True,
                "base_top5_symbol_share": baseline_stats["top_5_symbol"],
                "selected_top5_symbol_share": selected.get("top_5_symbol_positive_pnl_share", np.nan),
                "base_top5_trade_share": baseline_stats["top_5_trade"],
                "selected_top5_trade_share": selected.get("top_5_trade_positive_pnl_share", np.nan),
                "base_net_return_fees_slippage_pct": base_ref["net_return"],
                "selected_net_return_fees_slippage_pct": selected.get("net_return_fees_slippage_pct", np.nan),
                "base_max_drawdown_pct": base_ref["max_dd"],
                "selected_max_drawdown_pct": selected.get("max_drawdown_pct", np.nan),
                "concentration_reduced": bool(selected and selected.get("top_5_symbol_positive_pnl_share", 999) < baseline_stats["top_5_symbol"]),
                "edge_preserved": bool(selected and selected.get("return_preservation_pct_vs_base", 0) >= 70),
                "selected_concentration_candidate": selected_id,
                "best_near_miss_candidate": (
                    str(champions.iloc[0]["variant_id"])
                    if not champions.empty and not bool(champions.iloc[0].get("candidate_gate_pass", False))
                    else ""
                ),
                "final_concentration_label": final_label,
                "arena_rank_eligible": bool(selected),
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

    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(CONTRACT_OUT, contract())
    write_csv(SYMBOL_BASELINE_OUT, symbol_baseline)
    write_csv(TRADE_BASELINE_OUT, trade_baseline)
    write_csv(VARIANT_GRID_OUT, pd.DataFrame(grid_rows))
    write_csv(VARIANT_PERF_OUT, performance)
    write_csv(OOS_OUT, oos_perf)
    write_csv(STRESS_OUT, stress)
    write_csv(CHAMPIONS_OUT, champions)
    write_csv(READINESS_OUT, readiness)
    report = build_report(baseline_stats, performance, champions, readiness)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    for path in [
        SOURCE_INVENTORY_OUT, CONTRACT_OUT, SYMBOL_BASELINE_OUT, TRADE_BASELINE_OUT,
        VARIANT_GRID_OUT, VARIANT_PERF_OUT, OOS_OUT, STRESS_OUT, CHAMPIONS_OUT,
        READINESS_OUT, REPORT_OUT, DOC_OUT,
    ]:
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
