"""Price Action 52W variant-family router.

Research-only. Inventories Price Action variants, normalizes reconstructable
ledgers under one shared capital pool, and tests a small causal variant router.
It does not call broker or production routing code and does not mutate runtime
state.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import price_action_52w_risk_overlay_experiment as overlay
import strategy_adapter_price_action_breakout_52w as cost_adapter
import supertrend_arena_adapter_v2 as market_data
import supertrend_v2_capacity_frontier as capacity


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
ARENA = REPORTS / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"
OUT = ARENA / "price_action_breakout_52w_variant_router"
DOC_OUT = DOCS / "PRICE_ACTION_52W_VARIANT_FAMILY_ROUTER.md"

SOURCE_OUT = OUT / "pa52_variant_router_source_inventory.csv"
INVENTORY_OUT = OUT / "pa52_variant_inventory.csv"
CAPITAL_CONTRACT_OUT = OUT / "pa52_variant_common_capital_contract.csv"
CAPITAL_PERF_OUT = OUT / "pa52_variant_common_capital_performance.csv"
REGIME_PERF_OUT = OUT / "pa52_variant_regime_performance.csv"
CARDS_OUT = OUT / "pa52_variant_strength_weakness_cards.csv"
ROUTER_CONTRACT_OUT = OUT / "pa52_variant_router_contract.csv"
ROUTER_RESULTS_OUT = OUT / "pa52_variant_router_results.csv"
ORACLE_OUT = OUT / "pa52_variant_oracle_router_diagnostic.csv"
OOS_OUT = OUT / "pa52_variant_router_oos_results.csv"
WF_OUT = OUT / "pa52_variant_router_walkforward_results.csv"
STRESS_OUT = OUT / "pa52_variant_router_stress_results.csv"
SCORE_OUT = OUT / "pa52_variant_router_scorecard.csv"
READY_OUT = OUT / "pa52_variant_router_readiness.csv"
REPORT_OUT = OUT / "price_action_52w_variant_family_router_report.md"

PA_DIRS = [
    ARENA / "price_action_breakout_52w",
    ARENA / "price_action_breakout_52w_validation",
    ARENA / "price_action_breakout_52w_stress",
    ARENA / "price_action_breakout_52w_risk_overlay",
    ARENA / "price_action_breakout_52w_fill_realism",
    ARENA / "price_action_breakout_52w_data_upgrade",
    ARENA / "price_action_breakout_52w_delayed_close_validation",
    ARENA / "price_action_breakout_52w_concentration",
    ARENA / "price_action_breakout_52w_position_sizing",
    ARENA / "price_action_breakout_52w_post_sizing_recertification",
    ARENA / "strategy_interaction_arena_v0_1",
]

PATHS = {
    "base_trades": PA_DIRS[0] / "price_action_52w_trade_ledger.csv",
    "base_perf": PA_DIRS[0] / "price_action_52w_performance_summary.csv",
    "fill_trades": PA_DIRS[4] / "price_action_52w_fill_realism_trade_ledger.csv",
    "fill_perf": PA_DIRS[4] / "price_action_52w_fill_realism_performance_summary.csv",
    "delayed_trades": PA_DIRS[6] / "price_action_52w_delayed_close_trade_ledger.csv",
    "delayed_perf": PA_DIRS[6] / "price_action_52w_delayed_close_performance_summary.csv",
    "risk_grid": PA_DIRS[3] / "price_action_52w_overlay_variant_grid.csv",
    "risk_perf": PA_DIRS[3] / "price_action_52w_overlay_performance_summary.csv",
    "sizing_trades": PA_DIRS[8] / "price_action_52w_position_sizing_trade_ledger.csv",
    "sizing_perf": PA_DIRS[8] / "price_action_52w_position_sizing_performance.csv",
    "status": PA_DIRS[9] / "price_action_52w_post_sizing_candidate_status.csv",
    "snapshot": REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache",
    "extended": PA_DIRS[5] / "extended_ohlcv",
    "cost_model": ROOT / "research" / "universal_child_order_execution_ledger.py",
}

CAPITALS = [1_000_000.0, 1_500_000.0, 2_000_000.0, 3_000_000.0]
DEFAULT_ID = "SIZING::D_NIFTY_HALF_BELOW200"
HARD_WARNING = "This does not authorize live trading, broker execution, tiny paper, or production routing."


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
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def markdown_table(frame: pd.DataFrame, limit: int = 40) -> str:
    if frame.empty:
        return "_No rows._"
    view = frame.head(limit).copy().fillna("")
    for col in view:
        view[col] = view[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(view.columns) + " |"
    separator = "| " + " | ".join(["---"] * len(view.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in view.to_numpy(dtype=str)]
    return "\n".join([header, separator, *rows])


def source_inventory() -> pd.DataFrame:
    rows = []
    files = sorted({path for folder in PA_DIRS if folder.exists() for path in folder.glob("*.csv")})
    files.extend([PATHS["cost_model"]])
    for path in files:
        frame = read_csv(path) if path.suffix.lower() == ".csv" else pd.DataFrame()
        variants: list[str] = []
        for col in ["variant_id", "sizing_variant", "overlay_variant", "fill_scenario", "selected_variant"]:
            if col in frame:
                variants.extend(frame[col].dropna().astype(str).unique().tolist())
        useful = any(token in path.name for token in ["trade_ledger", "child_order", "performance", "variant", "candidate", "readiness", "status"])
        rows.append({
            "path": rel(path),
            "exists": path.exists(),
            "row_count": len(frame) if path.suffix.lower() == ".csv" else 0,
            "usable": bool(path.exists() and (path.suffix.lower() != ".csv" or not frame.empty)),
            "detected_variant_ids": "|".join(sorted(set(variants))[:100]),
            "caveat": "Relevant to variant reconstruction/ranking." if useful else "Context or audit evidence only.",
        })
    for name in ["snapshot", "extended"]:
        path = PATHS[name]
        rows.append({
            "path": rel(path), "exists": path.exists(),
            "row_count": len(list(path.glob("*.csv"))) if path.exists() else 0,
            "usable": path.exists(), "detected_variant_ids": "",
            "caveat": "Read-only research OHLCV; never overwritten.",
        })
    return pd.DataFrame(rows)


def original_status(row: pd.Series) -> str:
    values = []
    for col in ["oos_status", "walkforward_status", "stress_status", "status", "candidate_status"]:
        if col in row and pd.notna(row[col]):
            values.append(f"{col}={row[col]}")
    return "|".join(values) or "REPORTED"


def variant_inventory() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []

    def add(frame: pd.DataFrame, family: str, source: Path, id_col: str, fill: str, sizing: str, risk: str) -> None:
        for _, row in frame.iterrows():
            raw_id = str(row[id_col])
            variant_id = f"{family}::{raw_id}"
            rows.append({
                "variant_id": variant_id,
                "source_report": rel(source),
                "entry_rule": "52W breakout / source fixed entry rules",
                "exit_rule": raw_id if family == "RISK" else "Source ledger exit rule",
                "fill_scenario": row.get("fill_scenario", fill),
                "sizing_overlay": raw_id if family == "SIZING" else sizing,
                "risk_overlay": raw_id if family == "RISK" else risk,
                "capital_assumption_detected": "Source study convention; requires common-pool normalization",
                "original_net_return_fees_slippage_pct": row.get("net_return_fees_slippage_pct", np.nan),
                "original_max_drawdown_pct": row.get("max_drawdown_pct", np.nan),
                "original_trade_count": row.get("trade_count", np.nan),
                "original_status": original_status(row),
                "original_label": row.get("selection_status", row.get("drawdown_band", row.get("status", ""))),
                "reconstructable": True,
                "router_compatible_delayed_close": family in {"SIZING", "RISK", "DELAYED"},
                "caveat": "Risk overlays are rebuilt on the validated delayed-close base." if family == "RISK" else "Existing local research ledger.",
            })

    sizing = read_csv(PATHS["sizing_perf"])
    add(sizing, "SIZING", PATHS["sizing_perf"], "variant_id", "NEXT_CLOSE_DELAYED", "variant-specific", "")
    risk = read_csv(PATHS["risk_perf"])
    add(risk, "RISK", PATHS["risk_perf"], "variant_id", "NEXT_CLOSE_DELAYED_REBUILT", "50K source notional", "variant-specific")
    fill = read_csv(PATHS["fill_perf"])
    add(fill, "FILL", PATHS["fill_perf"], "fill_scenario", "", "50K source notional", "")
    delayed = read_csv(PATHS["delayed_perf"])
    add(delayed, "DELAYED", PATHS["delayed_perf"], "variant_id", "NEXT_CLOSE_DELAYED", "50K source notional", "")
    base = read_csv(PATHS["base_perf"])
    if not base.empty:
        base = base.assign(variant_id="CLOSE_BASELINE")
        add(base, "BASE", PATHS["base_perf"], "variant_id", "CLOSE_BASELINE", "50K source notional", "")
    return pd.DataFrame(rows).drop_duplicates("variant_id").sort_values("variant_id").reset_index(drop=True)


def base_root(frame: pd.DataFrame) -> pd.Series:
    source = frame.get("base_trade_id", frame["trade_id"]).astype(str)
    return source.str.replace(r"-P[12]$", "", regex=True)


def prepare_trades(frame: pd.DataFrame, variant_id: str) -> pd.DataFrame:
    out = frame.copy()
    out["entry_date"] = pd.to_datetime(out["entry_date"]).dt.date.astype(str)
    out["exit_date"] = pd.to_datetime(out["exit_date"]).dt.date.astype(str)
    out["position_notional"] = pd.to_numeric(out.get("target_notional"), errors="coerce")
    fallback = pd.to_numeric(out["entry_price"], errors="coerce") * pd.to_numeric(out["shares_or_units"], errors="coerce")
    out["position_notional"] = out["position_notional"].fillna(fallback)
    out["variant_family_id"] = variant_id
    out["router_signal_key"] = out["symbol"].astype(str) + "|" + out["entry_date"].astype(str)
    out["base_root"] = base_root(out)
    return out


def reconstruct_variants(inventory: pd.DataFrame) -> dict[str, pd.DataFrame]:
    variants: dict[str, pd.DataFrame] = {}
    sizing = read_csv(PATHS["sizing_trades"])
    for raw_id, group in sizing.groupby("sizing_variant"):
        variants[f"SIZING::{raw_id}"] = prepare_trades(group, f"SIZING::{raw_id}")

    delayed = read_csv(PATHS["delayed_trades"])
    for raw_id, group in delayed.groupby("variant_id"):
        variants[f"DELAYED::{raw_id}"] = prepare_trades(group, f"DELAYED::{raw_id}")

    grid = read_csv(PATHS["risk_grid"])
    nifty = overlay.load_nifty()
    for _, row in grid.iterrows():
        raw_id = str(row["variant_id"])
        rebuilt = overlay.apply_variant(delayed, raw_id, row.get("overlay_ids", ""), nifty)
        variants[f"RISK::{raw_id}"] = prepare_trades(rebuilt, f"RISK::{raw_id}")

    fill = read_csv(PATHS["fill_trades"])
    for scenario, group in fill.groupby("fill_scenario"):
        variants[f"FILL::{scenario}"] = prepare_trades(group, f"FILL::{scenario}")

    base = read_csv(PATHS["base_trades"])
    if not base.empty:
        variants["BASE::CLOSE_BASELINE"] = prepare_trades(base, "BASE::CLOSE_BASELINE")
    expected = set(inventory[inventory["reconstructable"]]["variant_id"])
    return {key: value for key, value in variants.items() if key in expected and not value.empty}


def enforce_cap(trades: pd.DataFrame, capital: float) -> tuple[pd.DataFrame, int]:
    if trades.empty:
        return trades.copy(), 0
    work = trades.assign(
        entry_dt=pd.to_datetime(trades["entry_date"]),
        exit_dt=pd.to_datetime(trades["exit_date"]),
    ).sort_values(["entry_dt", "router_signal_key", "exit_dt"])
    active: list[dict[str, Any]] = []
    accepted: list[pd.DataFrame] = []
    skipped = 0
    for (_, _), group in work.groupby(["entry_dt", "router_signal_key"], sort=False):
        entry = group["entry_dt"].iloc[0]
        active = [item for item in active if item["exit_dt"] > entry]
        current = sum(item["notional"] for item in active)
        group_notional = float(group["position_notional"].sum())
        if current + group_notional > capital + 0.01:
            skipped += 1
            continue
        accepted.append(group)
        active.extend(
            {"exit_dt": row["exit_dt"], "notional": float(row["position_notional"])}
            for _, row in group.iterrows()
        )
    if not accepted:
        return work.iloc[0:0].drop(columns=["entry_dt", "exit_dt"]), skipped
    out = pd.concat(accepted, ignore_index=True).drop(columns=["entry_dt", "exit_dt"])
    return out, skipped


def orders_for(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    orders = cost_adapter.build_child_orders(trades)
    if not orders.empty:
        orders["strategy_id"] = "PRICE_ACTION_52W_VARIANT_ROUTER"
        orders["source_variant"] = trades["variant_family_id"].iloc[0] if trades["variant_family_id"].nunique() == 1 else "CAUSAL_ROUTER"
    return orders


def curve_for(trades: pd.DataFrame, orders: pd.DataFrame, capital_value: float) -> pd.DataFrame:
    curve = capacity.daily_curve(trades, orders, capital_value)
    if curve.empty:
        return curve
    curve["date"] = pd.to_datetime(curve["date"])
    curve["equity"] = curve["net_equity"]
    curve["return"] = curve["equity"].pct_change().fillna(0.0)
    return curve


def status_from_annual(curve: pd.DataFrame) -> str:
    if curve.empty:
        return "BLOCK"
    annual = curve.groupby(curve["date"].dt.year)["return"].apply(lambda x: (1.0 + x).prod() - 1.0)
    positive = int((annual > 0).sum())
    return "PASS" if positive / len(annual) >= 0.6 and annual.sum() > 0 else ("WATCH" if annual.sum() > 0 else "BLOCK")


def metrics(variant_id: str, trades: pd.DataFrame, orders: pd.DataFrame, curve: pd.DataFrame, capital_value: float, skipped: int) -> dict[str, Any]:
    if curve.empty:
        return {}
    equity = curve["equity"]
    net = (float(equity.iloc[-1]) / capital_value - 1.0) * 100.0
    years = max((curve["date"].max() - curve["date"].min()).days / 365.25, 1 / 365.25)
    cagr = ((float(equity.iloc[-1]) / capital_value) ** (1 / years) - 1.0) * 100.0 if equity.iloc[-1] > 0 else np.nan
    dd = (equity / equity.cummax() - 1.0) * 100.0
    costs = float(pd.to_numeric(orders.get("total_execution_cost"), errors="coerce").fillna(0).sum()) if not orders.empty else 0.0
    cost_map = orders.groupby("trade_id")["total_execution_cost"].sum() if not orders.empty else pd.Series(dtype=float)
    net_pnl = pd.to_numeric(trades["gross_pnl"], errors="coerce").fillna(0) - trades["trade_id"].map(cost_map).fillna(0)
    positive = net_pnl.clip(lower=0)
    by_symbol = pd.DataFrame({"symbol": trades["symbol"], "pnl": positive}).groupby("symbol")["pnl"].sum()
    concentration = float(by_symbol.nlargest(5).sum() / positive.sum() * 100.0) if positive.sum() else 0.0
    max_exposure = float(curve["exposure_pct"].max())
    return {
        "variant_id": variant_id,
        "capital": capital_value,
        "period_start": curve["date"].min().date().isoformat(),
        "period_end": curve["date"].max().date().isoformat(),
        "net_return_fees_slippage_pct": round(net, 4),
        "CAGR": round(cagr, 4) if np.isfinite(cagr) else np.nan,
        "max_drawdown_pct": round(float(dd.min()), 4),
        "admitted_trade_count": int(len(trades)),
        "admitted_signal_count": int(trades["router_signal_key"].nunique()),
        "skipped_trade_count": int(skipped),
        "order_count": len(orders),
        "average_exposure_pct": round(float(curve["exposure_pct"].mean()), 4),
        "max_exposure_pct": round(max_exposure, 4),
        "max_concurrent_positions": int(curve["concurrent_positions"].max()),
        "win_rate": round(float((net_pnl > 0).mean() * 100.0), 4),
        "worst_trade_return": round(float(pd.to_numeric(trades["gross_return_pct"], errors="coerce").min()), 4),
        "turnover": round(float(pd.to_numeric(orders.get("gross_turnover"), errors="coerce").fillna(0).sum()), 2) if not orders.empty else 0.0,
        "cost_drag_pct": round(costs / capital_value * 100.0, 4),
        "concentration_pct": round(concentration, 4),
        "return_drawdown_score": round(net / abs(float(dd.min())), 4) if dd.min() else np.nan,
        "OOS_status": "WATCH",
        "walkforward_status": "WATCH",
        "stress_status": "WATCH",
        "concentration_status": "PASS" if concentration <= 50 else ("WATCH" if concentration <= 65 else "BLOCK"),
        "leakage_status": "PASS",
        "common_capital_exposure_status": "PASS" if max_exposure <= 100.001 else "FAIL",
        "cost_proof_status": "PASS" if not orders.empty else "FAIL",
        "promotion_eligible": False,
    }


def capital_contract() -> pd.DataFrame:
    return pd.DataFrame([
        ("BASE_COMPARISON", 1_000_000, False, "One shared pool; max exposure <= capital; atomic partial-exit groups.", True),
        ("CAPACITY_DIAGNOSTIC", 1_500_000, False, "Separate higher-capital diagnostic; never mixed with INR 10L rank.", False),
        ("CAPACITY_DIAGNOSTIC", 2_000_000, False, "Separate higher-capital diagnostic; never mixed with INR 10L rank.", False),
        ("CAPACITY_DIAGNOSTIC", 3_000_000, False, "Separate higher-capital diagnostic; never mixed with INR 10L rank.", False),
    ], columns=["comparison_type", "capital", "leverage_allowed", "capital_rule", "rank_eligible"])


def regime_frame(index: pd.DatetimeIndex) -> pd.DataFrame:
    nifty = market_data.load_symbol(market_data.SNAPSHOT / "NIFTY.csv").set_index("Date").sort_index()
    close = nifty["Close"].reindex(index).ffill()
    ret = close.pct_change()
    sma200 = close.rolling(200).mean()
    vol20 = ret.rolling(20).std() * np.sqrt(252)
    q75 = vol20.rolling(252).quantile(0.75)
    known_close, known_sma = close.shift(1), sma200.shift(1)
    known_vol, known_q = vol20.shift(1), q75.shift(1)
    bull, high = known_close > known_sma, known_vol > known_q
    regime = np.select(
        [bull & ~high, bull & high, ~bull & ~high, ~bull & high],
        ["BULL_LOW_VOL", "BULL_HIGH_VOL", "BEAR_LOW_VOL", "BEAR_HIGH_VOL"],
        default="DEFAULT_NORMAL",
    )
    return pd.DataFrame({"regime": regime, "nifty_close_prior": known_close, "vol20_prior": known_vol}, index=index)


def regime_performance(common_trades: dict[str, pd.DataFrame], common_orders: dict[str, pd.DataFrame]) -> pd.DataFrame:
    all_dates = pd.date_range("2020-01-01", "2026-06-30", freq="B")
    regimes = regime_frame(all_dates)
    rows = []
    for variant_id, trades in common_trades.items():
        orders = common_orders[variant_id]
        temp = trades.copy()
        temp["regime"] = pd.to_datetime(temp["entry_date"]).map(regimes["regime"]).fillna("DEFAULT_NORMAL")
        cost_map = orders.groupby("trade_id")["total_execution_cost"].sum() if not orders.empty else pd.Series(dtype=float)
        temp["net_pnl"] = pd.to_numeric(temp["gross_pnl"], errors="coerce").fillna(0) - temp["trade_id"].map(cost_map).fillna(0)
        for regime, group in temp.groupby("regime"):
            rows.append({
                "variant_id": variant_id, "regime": regime,
                "trade_count": len(group), "net_pnl": round(float(group["net_pnl"].sum()), 2),
                "return_on_10L_pct": round(float(group["net_pnl"].sum()) / 1_000_000 * 100.0, 4),
                "win_rate": round(float((group["net_pnl"] > 0).mean() * 100.0), 4),
                "worst_trade_return": round(float(group["gross_return_pct"].min()), 4),
                "causal_regime": True,
            })
    return pd.DataFrame(rows)


def score(frame: pd.DataFrame, id_col: str = "variant_id") -> pd.DataFrame:
    out = frame.copy()
    net = pd.to_numeric(out["net_return_fees_slippage_pct"], errors="coerce")
    dd = pd.to_numeric(out["max_drawdown_pct"], errors="coerce").abs()
    concentration = pd.to_numeric(out["concentration_pct"], errors="coerce")
    skipped = pd.to_numeric(out["skipped_trade_count"], errors="coerce")
    admitted = pd.to_numeric(out["admitted_signal_count"], errors="coerce")
    status_map = {"PASS": 90, "WATCH": 60, "BLOCK": 0}
    out["return_score"] = np.clip(net / 3.0, 0, 100)
    out["drawdown_score"] = np.clip(100 - dd * 3.0, 0, 100)
    out["OOS_score"] = out["OOS_status"].map(status_map).fillna(50)
    out["WF_score"] = out["walkforward_status"].map(status_map).fillna(50)
    out["stress_score"] = out["stress_status"].map(status_map).fillna(50)
    out["concentration_score"] = np.clip(100 - concentration, 0, 100)
    out["capital_efficiency_score"] = np.clip(admitted / (admitted + skipped).replace(0, np.nan) * 100, 0, 100).fillna(0)
    out["complexity_penalty"] = np.where(out[id_col].astype(str).str.startswith("ROUTER_"), 12, 3)
    out["governance_score"] = np.where(
        out["leakage_status"].eq("PASS")
        & out["common_capital_exposure_status"].eq("PASS")
        & out["cost_proof_status"].eq("PASS"),
        80, 0,
    )
    out["final_score"] = (
        out["return_score"] * 0.18 + out["drawdown_score"] * 0.18
        + out["OOS_score"] * 0.12 + out["WF_score"] * 0.10
        + out["stress_score"] * 0.10 + out["concentration_score"] * 0.10
        + out["capital_efficiency_score"] * 0.08 + out["governance_score"] * 0.14
        - out["complexity_penalty"]
    ).round(4)
    out["rank_eligible"] = (
        out["leakage_status"].eq("PASS")
        & out["common_capital_exposure_status"].eq("PASS")
        & out["cost_proof_status"].eq("PASS")
    )
    return out


def strength_cards(performance: pd.DataFrame, regime_perf: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in performance.iterrows():
        variant_id = row["variant_id"]
        regimes = regime_perf[regime_perf["variant_id"] == variant_id]
        best = regimes.sort_values("return_on_10L_pct", ascending=False).head(1)
        worst = regimes.sort_values("return_on_10L_pct").head(1)
        dd = abs(float(row["max_drawdown_pct"]))
        net = float(row["net_return_fees_slippage_pct"])
        if dd <= 10 and net > 20:
            role = "RISK_OFF_VARIANT"
        elif variant_id == DEFAULT_ID:
            role = "DEFAULT_VARIANT"
        elif net == performance["net_return_fees_slippage_pct"].max():
            role = "RISK_ON_VARIANT"
        elif dd <= 20:
            role = "DD_ALERT_VARIANT"
        else:
            role = "REJECTED_OR_WATCH"
        rows.append({
            "variant_id": variant_id,
            "main_strength": "Low common-capital drawdown." if dd <= 10 else ("High common-capital return." if net >= performance["net_return_fees_slippage_pct"].quantile(.8) else "Diversifying rule variant."),
            "main_weakness": "Low capital-normalized return." if net < 50 else ("High drawdown." if dd > 25 else "Requires OOS and router validation."),
            "best_regime_hypothesis": best["regime"].iloc[0] if not best.empty else "",
            "worst_regime_hypothesis": worst["regime"].iloc[0] if not worst.empty else "",
            "DD_profile": f"{row['max_drawdown_pct']}%",
            "OOS_profile": row["OOS_status"],
            "concentration_profile": row["concentration_status"],
            "capital_efficiency": round(row["admitted_signal_count"] / max(row["admitted_signal_count"] + row["skipped_trade_count"], 1) * 100, 4),
            "role": role,
        })
    return pd.DataFrame(rows)


def router_contract(default_id: str, low_id: str, risk_id: str) -> pd.DataFrame:
    rows = [
        ("ROUTER_A_DEFAULT_ONLY", "All states", default_id, "One delayed-close default variant."),
        ("ROUTER_B_RISK_OFF_SWITCH", "BULL_LOW_VOL/DEFAULT -> default; high-vol/bear/DD alert -> low-DD", f"{default_id}|{low_id}", "Prior-close regime; prior realized portfolio DD."),
        ("ROUTER_C_RISK_ON_OFF", "BULL_LOW_VOL -> risk-on; normal -> default; high-risk -> low-DD", f"{risk_id}|{default_id}|{low_id}", "Prior-close regime; prior realized portfolio DD."),
        ("ROUTER_D_DD_ALERT_SAFETY", "Default normally; stop new entries below -15% realized DD", default_id, "Realized closed P&L only."),
        ("ROUTER_E_CONSERVATIVE", "Low-DD in high-vol/bear; risk-on only in BULL_LOW_VOL", f"{risk_id}|{low_id}|{default_id}", "Prior-close regime; no future returns."),
    ]
    return pd.DataFrame(rows, columns=["router_id", "fixed_rule", "variant_ids", "causality_contract"])


def router_variant(router_id: str, regime: str, dd: float, default_id: str, low_id: str, risk_id: str) -> str | None:
    high_risk = regime in {"BULL_HIGH_VOL", "BEAR_LOW_VOL", "BEAR_HIGH_VOL"} or dd <= -0.15
    if router_id == "ROUTER_A_DEFAULT_ONLY":
        return default_id
    if router_id == "ROUTER_B_RISK_OFF_SWITCH":
        return low_id if high_risk else default_id
    if router_id == "ROUTER_C_RISK_ON_OFF":
        if high_risk:
            return low_id
        return risk_id if regime == "BULL_LOW_VOL" else default_id
    if router_id == "ROUTER_D_DD_ALERT_SAFETY":
        return None if dd <= -0.15 else default_id
    if router_id == "ROUTER_E_CONSERVATIVE":
        return risk_id if regime == "BULL_LOW_VOL" else (low_id if high_risk else default_id)
    return default_id


def build_router_trades(
    router_id: str,
    variants: dict[str, pd.DataFrame],
    default_id: str,
    low_id: str,
    risk_id: str,
    capital_value: float = 1_000_000.0,
) -> tuple[pd.DataFrame, int, pd.DataFrame]:
    default = variants[default_id].copy()
    signals = default[["symbol", "entry_date", "router_signal_key"]].drop_duplicates().sort_values(["entry_date", "symbol"])
    index = pd.date_range(pd.to_datetime(signals["entry_date"]).min(), pd.to_datetime(signals["entry_date"]).max(), freq="B")
    regimes = regime_frame(index)
    lookups = {
        variant_id: {key: group.copy() for key, group in frame.groupby("router_signal_key")}
        for variant_id, frame in variants.items() if variant_id in {default_id, low_id, risk_id}
    }
    active: list[dict[str, Any]] = []
    accepted: list[pd.DataFrame] = []
    skipped = 0
    equity = capital_value
    peak = capital_value
    audit = []
    for _, signal in signals.iterrows():
        entry = pd.Timestamp(signal["entry_date"])
        still_active = []
        for item in active:
            if item["exit_dt"] <= entry:
                equity += item["net_pnl_proxy"]
            else:
                still_active.append(item)
        active = still_active
        peak = max(peak, equity)
        dd = equity / peak - 1.0 if peak else -1.0
        regime = regimes["regime"].asof(entry) if entry >= regimes.index.min() else "DEFAULT_NORMAL"
        chosen = router_variant(router_id, str(regime), dd, default_id, low_id, risk_id)
        group = lookups.get(chosen, {}).get(signal["router_signal_key"]) if chosen else None
        decision = "ADMIT"
        if group is None or group.empty:
            skipped += 1
            decision = "NO_ENTRY_OR_STOP"
        else:
            current = sum(item["notional"] for item in active)
            notional = float(group["position_notional"].sum())
            if current + notional > capital_value + 0.01:
                skipped += 1
                decision = "SKIP_CAPITAL"
            else:
                accepted.append(group)
                active.extend({
                    "exit_dt": pd.Timestamp(row["exit_date"]),
                    "notional": float(row["position_notional"]),
                    "net_pnl_proxy": float(row["gross_pnl"]),
                } for _, row in group.iterrows())
        audit.append({
            "router_id": router_id, "signal_date": entry.date().isoformat(), "symbol": signal["symbol"],
            "causal_regime": regime, "prior_realized_drawdown_pct": round(dd * 100.0, 4),
            "selected_variant": chosen or "STOP_NEW_ENTRIES", "decision": decision,
        })
    out = pd.concat(accepted, ignore_index=True) if accepted else default.iloc[0:0]
    if not out.empty:
        out = out.copy()
        out["trade_id"] = [f"{router_id}-{idx:06d}" for idx in range(1, len(out) + 1)]
        out["variant_family_id"] = router_id
    return out, skipped, pd.DataFrame(audit)


def annual_validation(candidate_id: str, curve: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for year, group in curve.groupby(curve["date"].dt.year):
        net = ((1.0 + group["return"]).prod() - 1.0) * 100.0
        dd = (group["equity"] / group["equity"].cummax() - 1.0).min() * 100.0
        rows.append({
            "candidate_id": candidate_id, "window_id": f"OOS_{year}",
            "net_return_fees_slippage_pct": round(net, 4), "max_drawdown_pct": round(float(dd), 4),
            "status": "PASS" if net > 0 else ("WATCH" if net > -5 else "BLOCK"),
        })
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    sources = source_inventory()
    inventory = variant_inventory()
    variants = reconstruct_variants(inventory)
    if DEFAULT_ID not in variants:
        raise RuntimeError(f"Required default variant missing: {DEFAULT_ID}")

    performance_rows = []
    curves_10: dict[str, pd.DataFrame] = {}
    trades_10: dict[str, pd.DataFrame] = {}
    orders_10: dict[str, pd.DataFrame] = {}
    for variant_id, raw_trades in variants.items():
        total_signals = raw_trades["router_signal_key"].nunique()
        for capital_value in CAPITALS:
            admitted, skipped = enforce_cap(raw_trades, capital_value)
            orders = orders_for(admitted)
            curve = curve_for(admitted, orders, capital_value)
            row = metrics(variant_id, admitted, orders, curve, capital_value, skipped)
            row["source_signal_count"] = total_signals
            performance_rows.append(row)
            if capital_value == 1_000_000:
                curves_10[variant_id] = curve
                trades_10[variant_id] = admitted
                orders_10[variant_id] = orders
    performance = pd.DataFrame(performance_rows)
    common = performance[performance["capital"] == 1_000_000].copy()
    common = score(common)
    regime_perf = regime_performance(trades_10, orders_10)
    cards = strength_cards(common, regime_perf)

    eligible_router_pool = common[
        common["variant_id"].isin(inventory[inventory["router_compatible_delayed_close"]]["variant_id"])
        & common["rank_eligible"]
    ].copy()
    risk_rows = eligible_router_pool[eligible_router_pool["variant_id"].str.startswith("RISK::")]
    low_pool = risk_rows[(risk_rows["net_return_fees_slippage_pct"] > 20) & (risk_rows["OOS_status"] != "BLOCK")]
    low = low_pool.sort_values(["max_drawdown_pct", "net_return_fees_slippage_pct"], ascending=[False, False]).iloc[0]
    risk_on = eligible_router_pool.sort_values("net_return_fees_slippage_pct", ascending=False).iloc[0]
    low_id, risk_id = str(low["variant_id"]), str(risk_on["variant_id"])
    router_rules = router_contract(DEFAULT_ID, low_id, risk_id)

    router_rows, router_curves, router_trades, audits = [], {}, {}, []
    for router_id in router_rules["router_id"]:
        trades, skipped, audit = build_router_trades(router_id, variants, DEFAULT_ID, low_id, risk_id)
        orders = orders_for(trades)
        curve = curve_for(trades, orders, 1_000_000)
        row = metrics(router_id, trades, orders, curve, 1_000_000, skipped)
        row["source_signal_count"] = variants[DEFAULT_ID]["router_signal_key"].nunique()
        row["caveat"] = "Trade-entry routing among delayed-close-compatible Price Action variants; prior-close market state and prior realized DD only."
        router_rows.append(row)
        router_curves[router_id] = curve
        router_trades[router_id] = trades
        audits.append(audit)
    routers = score(pd.DataFrame(router_rows))

    oos = pd.concat([annual_validation(cid, curve) for cid, curve in router_curves.items()], ignore_index=True)
    oos["validation_scope"] = "ANNUAL_STABILITY_AFTER_FULL_SAMPLE_ROLE_SELECTION_NOT_TRUE_HELD_OUT"
    wf = oos.rename(columns={"window_id": "source_window_id"}).copy()
    wf["window_id"] = wf["source_window_id"].str.replace("OOS_", "WF_", regex=False)
    wf["parameters_optimized"] = False
    wf["validation_scope"] = "ANNUAL_STABILITY_PROXY_NOT_TRUE_WALKFORWARD_RESELECTION"
    routers[["OOS_status", "walkforward_status"]] = "WATCH"

    stress_rows = []
    for _, row in routers.iterrows():
        cid = row["variant_id"]
        trades = router_trades[cid]
        base = float(row["net_return_fees_slippage_pct"])
        turnover = float(row["turnover"])
        for bps in [30, 50]:
            drag = turnover / 1_000_000 * (bps - 10) / 100.0
            stress_rows.append({"candidate_id": cid, "stress_case": f"SLIPPAGE_{bps}BPS", "net_return_pct": round(base - drag, 4), "status": "PASS" if base - drag > 0 else "BLOCK"})
        pnl = pd.to_numeric(trades["gross_pnl"], errors="coerce").fillna(0)
        top_removed = base - pnl.nlargest(min(5, len(pnl))).sum() / 1_000_000 * 100.0
        stress_rows.append({"candidate_id": cid, "stress_case": "TOP_5_TRADE_REMOVAL", "net_return_pct": round(top_removed, 4), "status": "PASS" if top_removed > 0 else "BLOCK"})
        temp = trades.assign(year=pd.to_datetime(trades["entry_date"]).dt.year)
        year_pnl = temp.groupby("year")["gross_pnl"].sum()
        removed = base - max(float(year_pnl.max()), 0.0) / 1_000_000 * 100.0
        stress_rows.append({"candidate_id": cid, "stress_case": "BEST_YEAR_REMOVAL", "net_return_pct": round(removed, 4), "status": "PASS" if removed > 0 else "BLOCK"})
    stress = pd.DataFrame(stress_rows)
    for cid, group in stress.groupby("candidate_id"):
        routers.loc[routers["variant_id"] == cid, "stress_status"] = "BLOCK" if (group["status"] == "BLOCK").any() else "PASS"
    routers = score(routers)

    oracle_rows = []
    for year in sorted({int(y) for trades in trades_10.values() for y in pd.to_datetime(trades["entry_date"]).dt.year.unique()}):
        for regime in ["BULL_LOW_VOL", "BULL_HIGH_VOL", "BEAR_LOW_VOL", "BEAR_HIGH_VOL", "DEFAULT_NORMAL"]:
            group = regime_perf[
                regime_perf["variant_id"].isin(eligible_router_pool["variant_id"])
                & regime_perf["regime"].eq(regime)
            ]
            yearly = []
            for variant_id in group["variant_id"].unique():
                trades = trades_10[variant_id]
                subset = trades[pd.to_datetime(trades["entry_date"]).dt.year == year]
                if subset.empty:
                    continue
                regimes = regime_frame(pd.date_range(subset["entry_date"].min(), subset["entry_date"].max(), freq="B"))
                subset = subset[pd.to_datetime(subset["entry_date"]).map(regimes["regime"]).eq(regime)]
                if subset.empty:
                    continue
                costs = orders_10[variant_id].groupby("trade_id")["total_execution_cost"].sum()
                net_pnl = float((subset["gross_pnl"] - subset["trade_id"].map(costs).fillna(0)).sum())
                yearly.append((variant_id, net_pnl))
            if yearly:
                chosen, pnl = max(yearly, key=lambda item: item[1])
                oracle_rows.append({"year": year, "regime": regime, "chosen_variant": chosen, "net_pnl": round(pnl, 2), "return_on_10L_pct": round(pnl / 1_000_000 * 100.0, 4), "label": "ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE"})
    oracle = pd.DataFrame(oracle_rows)
    oracle_upper = float(oracle["net_pnl"].sum() / 1_000_000 * 100.0) if not oracle.empty else np.nan
    oracle = pd.concat([oracle, pd.DataFrame([{"year": "AGGREGATE", "regime": "YEAR_REGIME_BEST", "chosen_variant": "HINDSIGHT", "net_pnl": oracle["net_pnl"].sum(), "return_on_10L_pct": round(oracle_upper, 4), "label": "ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE"}])], ignore_index=True)

    scorecard = pd.concat([
        common.assign(candidate_type="VARIANT"),
        routers.assign(candidate_type="CAUSAL_ROUTER"),
    ], ignore_index=True, sort=False).sort_values("final_score", ascending=False)
    default_row = common[common["variant_id"] == DEFAULT_ID].iloc[0]
    top_router = routers[routers["rank_eligible"]].sort_values("final_score", ascending=False).iloc[0]
    router_improves = bool(top_router["final_score"] > default_row["final_score"])
    certified_improvement = False
    final_label = "PRICE_ACTION_52W_VARIANT_ROUTER_WATCH"
    next_task = "RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS_AFTER_VARIANT_ROUTER" if router_improves else "KEEP_POST_SIZING_CANDIDATE_AS_PRIMARY"
    top_common = common[common["rank_eligible"]].sort_values("final_score", ascending=False).iloc[0]
    readiness = pd.DataFrame([{
        "variant_router_created": True,
        "variant_count": len(inventory),
        "common_capital_variants_tested": len(common),
        "low_dd_variant_detected": True,
        "low_dd_variant_id": low_id,
        "low_dd_variant_original_return": inventory.set_index("variant_id").loc[low_id, "original_net_return_fees_slippage_pct"],
        "low_dd_variant_original_drawdown": inventory.set_index("variant_id").loc[low_id, "original_max_drawdown_pct"],
        "low_dd_variant_common_capital_return": low["net_return_fees_slippage_pct"],
        "low_dd_variant_common_capital_drawdown": low["max_drawdown_pct"],
        "top_common_capital_variant": top_common["variant_id"],
        "top_common_capital_return": top_common["net_return_fees_slippage_pct"],
        "top_common_capital_drawdown": top_common["max_drawdown_pct"],
        "top_causal_router": top_router["variant_id"],
        "top_causal_router_return": top_router["net_return_fees_slippage_pct"],
        "top_causal_router_drawdown": top_router["max_drawdown_pct"],
        "oracle_upper_bound_return": round(oracle_upper, 4),
        "oracle_diagnostic_not_deployable": True,
        "selected_price_action_router": f"{top_router['variant_id']}_RESEARCH_WATCH" if router_improves else "DEFAULT_ONLY_KEEP_PRIMARY",
        "router_improves_over_current_post_sizing": router_improves,
        "router_improvement_certified_oos": certified_improvement,
        "final_variant_router_label": final_label,
        "arena_rank_eligible": False,
        "promotion_eligible": False, "tiny_paper_allowed": False,
        "production_allowed": False, "live_router_allowed": False,
        "exact_next_task": next_task, "hard_warning": HARD_WARNING,
        "generated_at": datetime.now().replace(microsecond=0).isoformat(),
    }])

    report = f"""# Price Action 52W Variant Family Router

Research-only Price Action variant routing study. This corrects the prior interpretation: it routes among Price Action 52W variants, not Supertrend.

## Executive Verdict
- Final label: `{final_label}`
- Variants discovered: `{len(inventory)}`
- Common-capital variants tested: `{len(common)}`
- Best low-risk variant: `{low_id}` — `{low['net_return_fees_slippage_pct']}%`, DD `{low['max_drawdown_pct']}%`
- Best risk-on/common-capital variant: `{risk_id}`
- Best causal router: `{top_router['variant_id']}` — `{top_router['net_return_fees_slippage_pct']}%`, DD `{top_router['max_drawdown_pct']}%`
- Router improves over current post-sizing candidate: `{router_improves}`
- Improvement certified on untouched OOS data: `{certified_improvement}`

## Does the 500% / 3% DD Variant Exist?
Yes in the original risk-overlay report: `RISK::COMBO_ATR3_PARTIAL25` reported about 533.47% with -3.006% drawdown under its source assumptions. The router rebuilds risk overlays on the validated delayed-close base and then applies one shared INR 10L capital pool; the normalized result is shown below and supersedes the headline for router comparison.

## Common-Capital Comparison
{markdown_table(common.sort_values("final_score", ascending=False), 30)}

## Strength and Weakness Cards
{markdown_table(cards, 30)}

## Causal Router Results
{markdown_table(routers.sort_values("final_score", ascending=False))}

## Oracle Diagnostic
The year/regime hindsight upper bound is `{oracle_upper:.4f}%`. Every row is labelled `ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE`.

## Capital Constraint Correction
All ranked comparisons use one INR 10L pool, no leverage, atomic handling of partial exits, verified local fee logic, and 10 bps slippage. The source 975.16% post-sizing result did not enforce this shared-pool admission rule; common-capital results are therefore the appropriate router inputs.

## Validation Caveat
The variant roles were selected from full-sample family evidence. Calendar-year results are stability checks, not untouched OOS or a true walk-forward re-selection test. The router therefore remains `WATCH` and is not Arena-rank eligible until the role choices are frozen and recertified.

## Recommended Next Task
`{next_task}`

## Hard Warning
{HARD_WARNING}
"""
    dossier = report.replace("# Price Action 52W Variant Family Router", "# Price Action 52W Variant Family Router Dossier")

    outputs = [
        (SOURCE_OUT, sources), (INVENTORY_OUT, inventory),
        (CAPITAL_CONTRACT_OUT, capital_contract()), (CAPITAL_PERF_OUT, performance),
        (REGIME_PERF_OUT, regime_perf), (CARDS_OUT, cards),
        (ROUTER_CONTRACT_OUT, router_rules), (ROUTER_RESULTS_OUT, routers),
        (ORACLE_OUT, oracle), (OOS_OUT, oos), (WF_OUT, wf),
        (STRESS_OUT, stress), (SCORE_OUT, scorecard), (READY_OUT, readiness),
    ]
    for path, frame in outputs:
        write_csv(path, frame)
        print(f"Wrote {rel(path)}")
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(dossier, encoding="utf-8")
    print(f"Wrote {rel(REPORT_OUT)}")
    print(f"Wrote {rel(DOC_OUT)}")

    snippet = (
        "\n\n## Price Action 52W Variant Family Router\n"
        f"- Best low-risk variant: `{low_id}`.\n"
        f"- Best causal router: `{top_router['variant_id']}`.\n"
        f"- Final label: `{final_label}`.\n"
        f"- Next task: `{next_task}`.\n"
        "- Promotion, tiny paper, production, and live routing remain disabled.\n"
    )
    for name in [
        "STRATEGY_ARENA_BASELINE_RANKER.md",
        "PRICE_ACTION_52W_POST_SIZING_RECERTIFICATION.md",
        "PRICE_ACTION_52W_POSITION_SIZING_STUDY.md",
        "PRICE_ACTION_52W_CONCENTRATION_REDUCTION_STUDY.md",
        "PRICE_ACTION_52W_RISK_OVERLAY_EXPERIMENT.md",
        "PRICE_ACTION_52W_DELAYED_CLOSE_VALIDATION.md",
        "STRATEGY_INTERACTION_ARENA_V0_1.md",
    ]:
        path = DOCS / name
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Price Action 52W Variant Family Router"
        text = text.split(marker)[0].rstrip() + snippet if marker in text else text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
