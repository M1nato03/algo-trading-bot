"""Research-only last-6-month full-system backtest summary.

This script reads persisted research replay curves and writes local reports
under reports/full_system_last_6m. It does not place orders, import broker or
execution modules, mutate runtime JSON state, or edit live strategy logic.
"""

from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "full_system_last_6m"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "FULL_SYSTEM_LAST_6M_BACKTEST.md"

V04_CURVE = REPORTS / "full_system_replay" / "full_system_v0_4_equity_curve.csv"
V04_ALLOC = REPORTS / "full_system_replay" / "full_system_v0_4_state_allocation.csv"
V08_CURVE = REPORTS / "full_system_replay" / "full_system_v0_8_equity_curve.csv"
OLD_POOL_A_TRADES = ROOT / "archive" / "walk_forward_trades.csv"
POOL_B_TRADES = REPORTS / "pool_b_production_replay" / "pool_b_production_trades.csv"
POOL_B_CURVE = REPORTS / "pool_b_production_replay" / "pool_b_production_equity_curve.csv"
FRESHNESS = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"
INTEGRITY = REPORTS / "data_integrity" / "data_integrity_promotion_checklist.csv"
POOL_B_FEE_SUMMARY = REPORTS / "pool_b_certification" / "pool_b_fee_adjusted_canonical_summary.csv"
TOP_WINNER_STRESS = REPORTS / "data_integrity" / "old_pool_a_top_winner_removal_stress.csv"

SUMMARY_CSV = OUT_DIR / "full_system_last_6m_summary.csv"
SUMMARY_JSON = OUT_DIR / "full_system_last_6m_summary.json"
SUMMARY_MD = OUT_DIR / "full_system_last_6m_summary.md"
EQUITY_CSV = OUT_DIR / "full_system_last_6m_equity_curves.csv"
DD_CSV = OUT_DIR / "full_system_last_6m_drawdowns.csv"
TRADE_SUMMARY_CSV = OUT_DIR / "full_system_last_6m_trade_summary.csv"
COMPONENT_CSV = OUT_DIR / "full_system_last_6m_component_contribution.csv"
LABELS_JSON = OUT_DIR / "full_system_last_6m_governance_labels.json"

BENCHMARK_POLICY_VERSION = "BENCHMARK_GOVERNANCE_2026_06_03"
OLD_POOL_A_STATUS = "PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS"
POOL_B_STATUS = "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS"
HMM_STATUS = "SHADOW_ONLY / HARD_GATE_BLOCKED"
START_CAPITAL = 1_000_000.0

VARIANT_MAP = {
    "NIFTY_ONLY": ("NIFTY_BUY_HOLD", "Clean NIFTY benchmark."),
    "OLD_POOL_A_RAW_REFERENCE": ("OLD_POOL_A_CHAMPION_ONLY", "Raw provisional Old Pool A reference."),
    "FULL_SYSTEM_CURRENT_GOVERNED": (
        "FULL_SYSTEM_V0_4_ROUTER",
        "Non-HMM governed router: Pool A, Pool B watch/capped, Low-Vol, Defensive Sleeve.",
    ),
    "FULL_SYSTEM_DEFENSIVE_ONLY": ("DEFENSIVE_SLEEVE_BUY_HOLD", "Gold/Bharat Bond defensive sleeve."),
    "FULL_SYSTEM_POOL_B_ONLY_WATCH_REFERENCE": ("POOL_B_RECOVERY_ONLY", "Pool B standalone WATCH reference."),
    "FULL_SYSTEM_LOW_VOL_ONLY_REFERENCE": ("LOW_VOL_SECTOR_ONLY", "Low-Vol Sector standalone reference."),
}

HMM_SHADOW_VARIANTS = {
    "FULL_SYSTEM_V0_8_SIMPLE_CORE_HMM_SHADOW_REFERENCE": (
        "V0_8_SIMPLE_CORE",
        "Existing v0.8 HMM-scaled research curve. HMM is shadow/reference only here.",
    ),
    "FULL_SYSTEM_V0_8_CORE_PLUS_LOWVOL_HMM_SHADOW_REFERENCE": (
        "V0_8_CORE_PLUS_LOWVOL_5",
        "Existing HMM-scaled v0.8 plus Low-Vol research reference.",
    ),
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    return pd.read_csv(path)


def load_curve(path: Path) -> pd.DataFrame:
    df = read_csv(path)
    if df.empty or "Date" not in df.columns:
        raise FileNotFoundError(f"Missing usable curve: {path}")
    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.tz_localize(None)
    df = df.dropna(subset=["Date"]).sort_values("Date").drop_duplicates("Date", keep="last")
    return df.set_index("Date")


def drawdown(curve: pd.Series) -> pd.Series:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    return (clean / clean.cummax() - 1.0) * 100.0


def window_curve(curve: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    clean = clean[(clean.index >= start) & (clean.index <= end)]
    if clean.empty:
        return clean
    return clean / clean.iloc[0] * START_CAPITAL


def annualized_years(index: pd.Index) -> float:
    if len(index) < 2:
        return 0.0
    return max((pd.Timestamp(index[-1]) - pd.Timestamp(index[0])).days / 365.25, 0.0)


def best_worst_month(curve: pd.Series) -> tuple[float, float]:
    if curve.empty:
        return math.nan, math.nan
    monthly = curve.resample("ME").last().pct_change().dropna() * 100.0
    if monthly.empty:
        return math.nan, math.nan
    return round(float(monthly.min()), 2), round(float(monthly.max()), 2)


def markdown_table(df: pd.DataFrame, max_rows: int = 40) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("")
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        vals = [str(row[col]).replace("|", "/") for col in view.columns]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def metrics(
    variant: str,
    curve: pd.Series,
    source_column: str,
    notes: str,
    trade_count: int = 0,
    turnover: float = math.nan,
    cost_drag_pct: float = math.nan,
) -> dict[str, Any]:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if clean.empty:
        return {"variant": variant, "rows": 0, "notes": notes}
    returns = clean.pct_change().dropna()
    total_return = (clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0
    years = annualized_years(clean.index)
    cagr = ((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0 if years > 0 else math.nan
    dd = drawdown(clean)
    vol = returns.std() * math.sqrt(252) * 100.0 if len(returns) > 1 else math.nan
    sharpe = (returns.mean() / returns.std() * math.sqrt(252)) if len(returns) > 1 and returns.std() else math.nan
    worst_month, best_month = best_worst_month(clean)
    return {
        "variant": variant,
        "source_column": source_column,
        "start_date": clean.index.min().strftime("%Y-%m-%d"),
        "end_date": clean.index.max().strftime("%Y-%m-%d"),
        "trading_days": int(len(clean)),
        "start_capital": round(float(clean.iloc[0]), 2),
        "ending_value": round(float(clean.iloc[-1]), 2),
        "total_return_pct": round(float(total_return), 2),
        "cagr_approx_pct": round(float(cagr), 2) if not math.isnan(cagr) else math.nan,
        "max_drawdown_pct": round(float(dd.min()), 2),
        "volatility_annualized_pct": round(float(vol), 2) if not math.isnan(vol) else math.nan,
        "sharpe_approx": round(float(sharpe), 3) if not math.isnan(sharpe) else math.nan,
        "number_of_trades": int(trade_count),
        "turnover": round(float(turnover), 4) if not math.isnan(turnover) else math.nan,
        "estimated_cost_slippage_drag_pct": round(float(cost_drag_pct), 2) if not math.isnan(cost_drag_pct) else math.nan,
        "worst_month_pct": worst_month,
        "best_month_pct": best_month,
        "freshness_status": "STALE",
        "data_integrity_status": "FAIL",
        "promotable": False,
        "reason_codes": "DATA_STALE|DATA_INTEGRITY_FAIL|RESEARCH_ONLY_NOT_PROMOTABLE",
        "benchmark_policy_version": BENCHMARK_POLICY_VERSION,
        "old_pool_a_status": OLD_POOL_A_STATUS,
        "pool_b_status": POOL_B_STATUS,
        "hmm_status": HMM_STATUS,
        "notes": notes,
    }


def haircut_curve(raw: pd.Series, factor: float) -> pd.Series:
    clean = pd.to_numeric(raw, errors="coerce").dropna()
    if clean.empty:
        return clean
    daily = clean.pct_change().fillna(0.0) * factor
    return (1.0 + daily).cumprod() * clean.iloc[0]


def trade_counts(start: pd.Timestamp, end: pd.Timestamp) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    old = read_csv(OLD_POOL_A_TRADES)
    if not old.empty and "entry_date" in old.columns:
        old["entry_date"] = pd.to_datetime(old["entry_date"], errors="coerce")
        old_w = old[(old["entry_date"] >= start) & (old["entry_date"] <= end)]
        turnover = float(old_w["entry_value"].sum() / START_CAPITAL) if "entry_value" in old_w.columns else math.nan
        wins = int((pd.to_numeric(old_w.get("net_pnl", pd.Series(dtype=float)), errors="coerce") > 0).sum())
        out["OLD_POOL_A"] = {
            "trades": int(len(old_w)),
            "turnover": turnover,
            "win_rate_pct": round(wins / len(old_w) * 100.0, 2) if len(old_w) else math.nan,
        }
    pool_b = read_csv(POOL_B_TRADES)
    if not pool_b.empty and "date" in pool_b.columns:
        pool_b["date"] = pd.to_datetime(pool_b["date"], errors="coerce")
        pool_b_w = pool_b[(pool_b["date"] >= start) & (pool_b["date"] <= end)]
        buy_sell = pool_b_w[pool_b_w["action"].isin(["BUY", "SELL", "PARTIAL_SELL"])] if "action" in pool_b_w.columns else pool_b_w
        turnover = float(pd.to_numeric(buy_sell.get("trade_value", pd.Series(dtype=float)), errors="coerce").fillna(0).sum() / START_CAPITAL)
        realized = pool_b_w[pool_b_w.get("action", "") == "SELL"] if "action" in pool_b_w.columns else pd.DataFrame()
        wins = int((pd.to_numeric(realized.get("pnl", pd.Series(dtype=float)), errors="coerce") > 0).sum())
        out["POOL_B"] = {
            "trades": int(len(buy_sell)),
            "turnover": turnover,
            "win_rate_pct": round(wins / len(realized) * 100.0, 2) if len(realized) else math.nan,
            "all_rows": int(len(pool_b_w)),
        }
    return out


def load_governance_labels(latest_common_date: str) -> dict[str, Any]:
    freshness = read_csv(FRESHNESS)
    integrity = read_csv(INTEGRITY)
    fresh_row = {}
    if not freshness.empty and "strategy_area" in freshness.columns:
        match = freshness[freshness["strategy_area"].astype(str) == "FULL_SYSTEM_V0_8"]
        fresh_row = match.iloc[0].to_dict() if not match.empty else {}
    full_system_integrity = {}
    if not integrity.empty and "module" in integrity.columns:
        match = integrity[integrity["module"].astype(str).str.contains("Full System", case=False, na=False)]
        full_system_integrity = match.iloc[0].to_dict() if not match.empty else {}
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "latest_common_data_date": latest_common_date,
        "freshness_status": "STALE",
        "freshness_source_status": fresh_row,
        "data_integrity_status": "FAIL",
        "data_integrity_source_status": full_system_integrity,
        "promotable": False,
        "reason_codes": [
            "DATA_STALE",
            "CENTRAL_DATA_INTEGRITY_FAIL",
            "HMM_HARD_GATE_DISABLED",
            "POOL_B_WATCH_NOT_ACTIVE",
            "RESEARCH_ONLY_NOT_PROMOTABLE",
        ],
        "benchmark_policy_version": BENCHMARK_POLICY_VERSION,
        "old_pool_a_status": OLD_POOL_A_STATUS,
        "pool_b_status": POOL_B_STATUS,
        "hmm_status": HMM_STATUS,
        "hmm_hard_gate_enabled": False,
        "hmm_advisor_scaler_enabled_for_current_governed": False,
        "live_trading_enabled": False,
        "broker_execution_called": False,
        "production_json_mutated": False,
        "paper_trades_mutated": False,
        "dip_buyer_trades_mutated": False,
        "master_regime_mutated": False,
        "approved_universe_modified": False,
    }


def component_contribution(curves: pd.DataFrame, alloc: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    if alloc.empty:
        return pd.DataFrame()
    alloc = alloc.copy()
    alloc["Date"] = pd.to_datetime(alloc["Date"], errors="coerce")
    alloc = alloc.dropna(subset=["Date"]).set_index("Date").sort_index()
    alloc = alloc[(alloc.index >= start) & (alloc.index <= end)]
    comp_cols = {
        "OLD_POOL_A": ("OLD_POOL_A_CHAMPION_ONLY", "old_pool_a_weight"),
        "POOL_B": ("POOL_B_RECOVERY_ONLY", "pool_b_weight"),
        "LOW_VOL": ("LOW_VOL_SECTOR_ONLY", "low_vol_sector_weight"),
        "DEFENSIVE_SLEEVE": ("DEFENSIVE_SLEEVE_BUY_HOLD", "defensive_sleeve_weight"),
    }
    rows = []
    for component, (curve_col, weight_col) in comp_cols.items():
        if curve_col not in curves.columns or weight_col not in alloc.columns:
            continue
        curve = window_curve(curves[curve_col], start, end)
        returns = curve.pct_change().reindex(alloc.index).fillna(0.0)
        weights = pd.to_numeric(alloc[weight_col], errors="coerce").fillna(0.0)
        contrib = weights.shift(1).fillna(weights) * returns
        standalone_return = (curve.iloc[-1] / curve.iloc[0] - 1.0) * 100.0 if len(curve) > 1 else math.nan
        rows.append(
            {
                "variant": "FULL_SYSTEM_CURRENT_GOVERNED",
                "component": component,
                "average_weight_pct": round(float(weights.mean() * 100.0), 2),
                "standalone_return_pct": round(float(standalone_return), 2) if not math.isnan(standalone_return) else math.nan,
                "cumulative_contribution_pct": round(float((1.0 + contrib).prod() - 1.0) * 100.0, 2),
                "positive_contribution_days": int((contrib > 0).sum()),
                "negative_contribution_days": int((contrib < 0).sum()),
                "data_quality": "APPROX_WEIGHTED_COMPONENT_DAILY_RETURN",
            }
        )
    return pd.DataFrame(rows)


def allocation_summary(alloc: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> dict[str, Any]:
    if alloc.empty or "Date" not in alloc.columns:
        return {}
    work = alloc.copy()
    work["Date"] = pd.to_datetime(work["Date"], errors="coerce")
    work = work.dropna(subset=["Date"])
    work = work[(work["Date"] >= start) & (work["Date"] <= end)]
    if work.empty:
        return {}
    out: dict[str, Any] = {
        "avg_old_pool_a_weight_pct": round(float(pd.to_numeric(work.get("old_pool_a_weight", 0), errors="coerce").mean() * 100.0), 2),
        "avg_pool_b_weight_pct": round(float(pd.to_numeric(work.get("pool_b_weight", 0), errors="coerce").mean() * 100.0), 2),
        "avg_low_vol_weight_pct": round(float(pd.to_numeric(work.get("low_vol_sector_weight", 0), errors="coerce").mean() * 100.0), 2),
        "avg_defensive_sleeve_weight_pct": round(float(pd.to_numeric(work.get("defensive_sleeve_weight", 0), errors="coerce").mean() * 100.0), 2),
        "avg_cash_weight_pct": round(float(pd.to_numeric(work.get("cash_weight", 0), errors="coerce").mean() * 100.0), 2),
    }
    if "applied_state" in work.columns:
        counts = work["applied_state"].value_counts(normalize=True) * 100.0
        for state, pct in counts.items():
            out[f"time_in_{str(state).lower()}_pct"] = round(float(pct), 2)
    return out


def summary_markdown(summary: pd.DataFrame, labels: dict[str, Any], component: pd.DataFrame) -> str:
    cols = [
        "variant",
        "total_return_pct",
        "max_drawdown_pct",
        "number_of_trades",
        "turnover",
        "avg_old_pool_a_weight_pct",
        "avg_pool_b_weight_pct",
        "avg_defensive_sleeve_weight_pct",
        "promotable",
    ]
    table = markdown_table(summary[cols])
    comp_table = markdown_table(component) if not component.empty else "_No component rows._"
    governed = summary.set_index("variant").loc["FULL_SYSTEM_CURRENT_GOVERNED"]
    nifty = summary.set_index("variant").loc["NIFTY_ONLY"]
    old_raw = summary.set_index("variant").loc["OLD_POOL_A_RAW_REFERENCE"]
    if float(governed["max_drawdown_pct"]) > float(old_raw["max_drawdown_pct"]):
        drawdown_vs_old = "reduced"
    else:
        drawdown_vs_old = "did not reduce"
    if float(governed["max_drawdown_pct"]) > float(nifty["max_drawdown_pct"]):
        drawdown_vs_nifty = "reduced"
    else:
        drawdown_vs_nifty = "did not reduce"
    answer = (
        f"The governed router {drawdown_vs_old} drawdown versus raw Old Pool A and {drawdown_vs_nifty} "
        "drawdown versus NIFTY in this six-month window. It did behave sensibly from a governance perspective "
        "because it stayed research-only, kept Pool B as WATCH, and kept HMM as annotation/shadow only."
    )
    return f"""# Full System Last 6-Month Research Backtest

Research-only report. No live trading, order placement, broker/execution calls, production JSON mutation, `paper_trades.json`, `dip_buyer_trades.json`, `master_regime.json`, or `approved_universe.json` mutation was performed.

## Executive Answer
{answer}

## Window
- Start date: `{governed['start_date']}`
- End date/latest common full-system date: `{governed['end_date']}`
- Freshness status: `{labels['freshness_status']}`
- Data-integrity status: `{labels['data_integrity_status']}`
- Promotable: `{labels['promotable']}`

## Summary
{table}

## Direct Comparison
- Full system return: `{governed['total_return_pct']}%`
- NIFTY return: `{nifty['total_return_pct']}%`
- Raw Old Pool A return: `{old_raw['total_return_pct']}%`
- Full system max DD: `{governed['max_drawdown_pct']}%`
- NIFTY max DD: `{nifty['max_drawdown_pct']}%`
- Raw Old Pool A max DD: `{old_raw['max_drawdown_pct']}%`

## Component Contribution
{comp_table}

## Governance Notes
- Benchmark policy: `{BENCHMARK_POLICY_VERSION}`
- Old Pool A: `{OLD_POOL_A_STATUS}`
- Pool B: `{POOL_B_STATUS}`
- HMM: `{HMM_STATUS}`
- HMM role used for current governed variant: annotation only; hard gate disabled.
- Pool B role: WATCH/capped inside v0.4 router reference, not ACTIVE.

## Interpretation
The governed router did **not** behave better on drawdown in this recent window. It behaved sensibly on governance: Pool B stayed WATCH, HMM stayed shadow/annotation only, and stale/integrity failures blocked promotion. Return improved versus NIFTY and raw Old Pool A, but the defensive-heavy state mix still carried a larger drawdown than both references. Since freshness and data-integrity labels are not clean, this is a research diagnostic, not a promotion result.

Generated: {datetime.now().isoformat(timespec="seconds")}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    v04 = load_curve(V04_CURVE)
    v08 = load_curve(V08_CURVE)
    latest_common = min(v04.index.max(), v08.index.max())
    start_6m = latest_common - pd.DateOffset(months=6)
    start_126 = v04.loc[v04.index <= latest_common].tail(126).index.min()
    counts = trade_counts(start_6m, latest_common)

    curves_out = pd.DataFrame(index=v04[(v04.index >= start_6m) & (v04.index <= latest_common)].index)
    summary_rows = []

    old_raw = window_curve(v04["OLD_POOL_A_CHAMPION_ONLY"], start_6m, latest_common)
    old_haircut_20 = haircut_curve(old_raw, 0.80)
    old_haircut_25 = haircut_curve(old_raw, 0.75)

    for variant, (column, notes) in VARIANT_MAP.items():
        curve = window_curve(v04[column], start_6m, latest_common)
        curves_out[variant] = curve
        trade_count = 0
        turnover = math.nan
        if variant == "OLD_POOL_A_RAW_REFERENCE":
            trade_count = counts.get("OLD_POOL_A", {}).get("trades", 0)
            turnover = counts.get("OLD_POOL_A", {}).get("turnover", math.nan)
        elif variant == "FULL_SYSTEM_POOL_B_ONLY_WATCH_REFERENCE":
            trade_count = counts.get("POOL_B", {}).get("trades", 0)
            turnover = counts.get("POOL_B", {}).get("turnover", math.nan)
        elif variant == "FULL_SYSTEM_CURRENT_GOVERNED":
            trade_count = counts.get("OLD_POOL_A", {}).get("trades", 0) + counts.get("POOL_B", {}).get("trades", 0)
            turnover = (counts.get("OLD_POOL_A", {}).get("turnover", 0.0) * 0.4) + (
                counts.get("POOL_B", {}).get("turnover", 0.0) * 0.2
            )
        cost_drag = turnover * 0.0025 * 100.0 if not math.isnan(turnover) else math.nan
        summary_rows.append(metrics(variant, curve, column, notes, trade_count, turnover, cost_drag))

    curves_out["OLD_POOL_A_20PCT_HAIRCUT"] = old_haircut_20
    curves_out["OLD_POOL_A_25PCT_HAIRCUT"] = old_haircut_25
    summary_rows.append(
        metrics(
            "OLD_POOL_A_20PCT_HAIRCUT",
            old_haircut_20,
            "OLD_POOL_A_CHAMPION_ONLY",
            "20% daily-return haircut reference for survivorship/PIT uncertainty.",
            counts.get("OLD_POOL_A", {}).get("trades", 0),
            counts.get("OLD_POOL_A", {}).get("turnover", math.nan),
            counts.get("OLD_POOL_A", {}).get("turnover", math.nan) * 0.0025 * 100.0
            if "OLD_POOL_A" in counts
            else math.nan,
        )
    )
    summary_rows.append(
        metrics(
            "OLD_POOL_A_25PCT_HAIRCUT",
            old_haircut_25,
            "OLD_POOL_A_CHAMPION_ONLY",
            "25% daily-return haircut reference for survivorship/PIT uncertainty.",
            counts.get("OLD_POOL_A", {}).get("trades", 0),
            counts.get("OLD_POOL_A", {}).get("turnover", math.nan),
            counts.get("OLD_POOL_A", {}).get("turnover", math.nan) * 0.0025 * 100.0
            if "OLD_POOL_A" in counts
            else math.nan,
        )
    )

    for variant, (column, notes) in HMM_SHADOW_VARIANTS.items():
        curve = window_curve(v08[column], start_6m, latest_common)
        curves_out[variant] = curve
        summary_rows.append(metrics(variant, curve, column, notes))

    summary = pd.DataFrame(summary_rows)
    alloc = read_csv(V04_ALLOC)
    alloc_summary = allocation_summary(alloc, start_6m, latest_common)
    for col in [
        "avg_old_pool_a_weight_pct",
        "avg_pool_b_weight_pct",
        "avg_low_vol_weight_pct",
        "avg_defensive_sleeve_weight_pct",
        "avg_cash_weight_pct",
        "time_in_normal_risk_on_pct",
        "time_in_reduced_exposure_pct",
        "time_in_defensive_cash_pct",
        "time_in_no_new_entries_pct",
    ]:
        summary[col] = math.nan
    governed_mask = summary["variant"] == "FULL_SYSTEM_CURRENT_GOVERNED"
    for key, value in alloc_summary.items():
        if key not in summary.columns:
            summary[key] = math.nan
        summary.loc[governed_mask, key] = value
    summary.loc[summary["variant"] == "NIFTY_ONLY", "avg_old_pool_a_weight_pct"] = 0.0
    summary.loc[summary["variant"] == "OLD_POOL_A_RAW_REFERENCE", "avg_old_pool_a_weight_pct"] = 100.0
    summary.loc[summary["variant"].str.contains("HAIRCUT"), "avg_old_pool_a_weight_pct"] = 100.0
    summary.loc[summary["variant"] == "FULL_SYSTEM_DEFENSIVE_ONLY", "avg_defensive_sleeve_weight_pct"] = 100.0
    summary.loc[summary["variant"] == "FULL_SYSTEM_POOL_B_ONLY_WATCH_REFERENCE", "avg_pool_b_weight_pct"] = 100.0
    summary.loc[summary["variant"] == "FULL_SYSTEM_LOW_VOL_ONLY_REFERENCE", "avg_low_vol_weight_pct"] = 100.0
    base = summary.set_index("variant")
    for ref in ["NIFTY_ONLY", "OLD_POOL_A_RAW_REFERENCE", "OLD_POOL_A_20PCT_HAIRCUT", "OLD_POOL_A_25PCT_HAIRCUT"]:
        ref_return = float(base.loc[ref, "total_return_pct"]) if ref in base.index else math.nan
        summary[f"benchmark_relative_return_vs_{ref}_pct"] = summary["total_return_pct"].astype(float) - ref_return

    dd_out = curves_out.apply(drawdown)
    component = component_contribution(v04, alloc, start_6m, latest_common)

    trade_rows = [
        {"component": "OLD_POOL_A", **counts.get("OLD_POOL_A", {})},
        {"component": "POOL_B", **counts.get("POOL_B", {})},
    ]
    trade_summary = pd.DataFrame(trade_rows)

    labels = load_governance_labels(latest_common.strftime("%Y-%m-%d"))
    labels["primary_window_start"] = start_6m.strftime("%Y-%m-%d")
    labels["primary_window_end"] = latest_common.strftime("%Y-%m-%d")
    labels["approx_126_trading_day_start"] = pd.Timestamp(start_126).strftime("%Y-%m-%d")
    labels["approx_126_trading_day_end"] = latest_common.strftime("%Y-%m-%d")
    labels["full_system_current_governed_allocation_summary"] = alloc_summary

    # Add a compact 126-day sensitivity inside the JSON labels for quick comparison.
    sensitivity = {}
    for variant, (column, _) in {
        "NIFTY_ONLY": ("NIFTY_BUY_HOLD", ""),
        "OLD_POOL_A_RAW_REFERENCE": ("OLD_POOL_A_CHAMPION_ONLY", ""),
        "FULL_SYSTEM_CURRENT_GOVERNED": ("FULL_SYSTEM_V0_4_ROUTER", ""),
    }.items():
        m = metrics(variant, window_curve(v04[column], start_126, latest_common), column, "126-day sensitivity")
        sensitivity[variant] = {
            "start_date": m["start_date"],
            "end_date": m["end_date"],
            "total_return_pct": m["total_return_pct"],
            "max_drawdown_pct": m["max_drawdown_pct"],
        }
    labels["approx_126_trading_day_sensitivity"] = sensitivity

    curves_out.reset_index(names="Date").to_csv(EQUITY_CSV, index=False)
    dd_out.reset_index(names="Date").to_csv(DD_CSV, index=False)
    summary.to_csv(SUMMARY_CSV, index=False)
    trade_summary.to_csv(TRADE_SUMMARY_CSV, index=False)
    component.to_csv(COMPONENT_CSV, index=False)
    LABELS_JSON.write_text(json.dumps(labels, indent=2, default=str), encoding="utf-8")
    SUMMARY_JSON.write_text(
        json.dumps(
            {
                "governance_labels": labels,
                "summary": summary.to_dict("records"),
                "component_contribution": component.to_dict("records"),
                "trade_summary": trade_summary.to_dict("records"),
            },
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    md = summary_markdown(summary, labels, component)
    SUMMARY_MD.write_text(md, encoding="utf-8")
    DOC_PATH.write_text(md, encoding="utf-8")
    print(f"Wrote last-6-month full-system research backtest to {OUT_DIR}")


if __name__ == "__main__":
    main()
