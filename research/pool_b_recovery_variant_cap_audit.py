"""Pool B recovery variant and health-cap audit.

Research-only reporting script. It reads existing replay outputs, compares
Pool B exit variants, and tests Pool B WATCH allocation caps inside the
full-system router using already generated research curves.

It does not import broker/execution modules, mutate production JSON state, or
change Pool A / Pool B production logic.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import math

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "pool_b_certification"

POOL_B_REPLAY_SUMMARY = REPORTS / "pool_b_replay" / "pool_b_replay_summary.csv"
POOL_B_REPLAY_YEARLY = REPORTS / "pool_b_replay" / "pool_b_yearly_returns.csv"
POOL_B_EXIT_SUMMARY = REPORTS / "pool_b_exit_experiments" / "pool_b_exit_historical_summary.csv"
POOL_B_PROD_SUMMARY = REPORTS / "pool_b_production_replay" / "pool_b_production_summary.csv"
POOL_B_PROD_YEARLY = REPORTS / "pool_b_production_replay" / "pool_b_production_yearly_returns.csv"
POOL_B_PROD_POSITIONS = REPORTS / "pool_b_production_replay" / "pool_b_production_positions.csv"
FULL_SYSTEM_V06_CURVE = REPORTS / "full_system_replay" / "full_system_v0_6_equity_curve.csv"
FULL_SYSTEM_V06_ALLOCATION = REPORTS / "full_system_replay" / "full_system_v0_6_state_allocation.csv"

VARIANTS = ["A_BASELINE", "B_RECOVERY_TREND", "C_HYBRID_PARTIAL"]
CAPS = [
    ("CAP_0", 0.00),
    ("CAP_5", 0.05),
    ("CAP_10", 0.10),
    ("CAP_15", 0.15),
    ("CAP_20", 0.20),
    ("UNCAPPED_DESIRED", None),
]


def read_csv_safe(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def pct(value: Any) -> float:
    try:
        if pd.isna(value):
            return np.nan
        return float(value)
    except Exception:
        return np.nan


def round_or_nan(value: Any, digits: int = 2) -> float:
    value = pct(value)
    if pd.isna(value):
        return np.nan
    return round(float(value), digits)


def normalize_curve(series: pd.Series, base: float = 100.0) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    clean = clean[clean > 0]
    if clean.empty:
        return clean
    return clean / clean.iloc[0] * base


def curve_from_returns(returns: pd.Series, base: float = 100.0) -> pd.Series:
    clean = pd.to_numeric(returns, errors="coerce").fillna(0.0)
    return (1.0 + clean).cumprod() * base


def drawdown_from_curve(curve: pd.Series) -> pd.Series:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if clean.empty:
        return clean
    return (clean / clean.cummax() - 1.0) * 100.0


def annualized_years(index: pd.Index) -> float:
    if len(index) < 2:
        return 0.0
    days = (pd.Timestamp(index[-1]) - pd.Timestamp(index[0])).days
    return max(days / 365.25, 0.0)


def yearly_returns(curves: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    if curves.empty:
        return pd.DataFrame()
    for year, block in curves.groupby(curves.index.year):
        row: dict[str, Any] = {"year": int(year)}
        for col in curves.columns:
            clean = pd.to_numeric(block[col], errors="coerce").dropna()
            if len(clean) >= 2 and clean.iloc[0] != 0:
                row[col] = round(float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0), 2)
            else:
                row[col] = np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def metrics_from_curve(name: str, curve: pd.Series) -> dict[str, Any]:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if clean.empty:
        return {
            "variant": name,
            "total_return_pct": np.nan,
            "cagr_pct": np.nan,
            "max_drawdown_pct": np.nan,
            "return_drawdown_score": np.nan,
        }

    total_return = (clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0
    years = annualized_years(clean.index)
    cagr = ((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0 if years > 0 else np.nan
    max_dd = float(drawdown_from_curve(clean).min())
    return_dd = total_return / abs(max_dd) if max_dd < 0 else np.nan
    yearly = yearly_returns(pd.DataFrame({name: clean})).set_index("year")
    out = {
        "variant": name,
        "total_return_pct": round(float(total_return), 2),
        "cagr_pct": round(float(cagr), 2) if not pd.isna(cagr) else np.nan,
        "max_drawdown_pct": round(float(max_dd), 2),
        "return_drawdown_score": round(float(return_dd), 3) if not pd.isna(return_dd) else np.nan,
    }
    for year in [2022, 2023, 2024, 2025]:
        out[f"return_{year}_pct"] = (
            round(float(yearly.loc[year, name]), 2)
            if year in yearly.index and name in yearly.columns and not pd.isna(yearly.loc[year, name])
            else np.nan
        )
    return out


def profit_factor_from_returns(returns_pct: pd.Series) -> float:
    returns = pd.to_numeric(returns_pct, errors="coerce").dropna()
    wins = returns[returns > 0].sum()
    losses = returns[returns < 0].sum()
    if losses == 0:
        return np.nan
    return round(float(wins / abs(losses)), 3)


def build_exit_variant_comparison() -> pd.DataFrame:
    replay = read_csv_safe(POOL_B_REPLAY_SUMMARY)
    replay_yearly = read_csv_safe(POOL_B_REPLAY_YEARLY)
    exit_summary = read_csv_safe(POOL_B_EXIT_SUMMARY)
    prod_summary = read_csv_safe(POOL_B_PROD_SUMMARY)
    prod_yearly = read_csv_safe(POOL_B_PROD_YEARLY)
    prod_positions = read_csv_safe(POOL_B_PROD_POSITIONS)

    rows: list[dict[str, Any]] = []
    for variant in VARIANTS:
        replay_row = replay.loc[replay["variant"] == variant].head(1) if "variant" in replay.columns else pd.DataFrame()
        exit_row = (
            exit_summary.loc[exit_summary["variant"] == variant].head(1)
            if "variant" in exit_summary.columns
            else pd.DataFrame()
        )

        row: dict[str, Any] = {
            "variant": variant,
            "is_current_production_default": "yes" if variant == "A_BASELINE" else "no",
            "matches_intended_production_logic": "yes" if variant == "A_BASELINE" else "no_research_variant",
            "available_curve_source": "ASSUMPTION_BASED_CURVE",
            "data_quality_level": "ASSUMPTION_BASED_CURVE",
            "production_faithfulness_level": (
                "PRODUCTION_DEFAULT_LOGIC_APPROXIMATION"
                if variant == "A_BASELINE"
                else "RESEARCH_EXIT_VARIANT_APPROXIMATION"
            ),
        }

        if not replay_row.empty:
            rr = replay_row.iloc[0]
            row.update(
                {
                    "total_return_pct": round_or_nan(rr.get("total_return_pct")),
                    "cagr_pct": round_or_nan(rr.get("cagr_pct")),
                    "max_drawdown_pct": round_or_nan(rr.get("max_drawdown_pct")),
                    "trade_count": round_or_nan(rr.get("trades_taken"), 0),
                    "win_rate_pct": round_or_nan(rr.get("win_rate_pct")),
                }
            )
        else:
            row.update(
                {
                    "total_return_pct": np.nan,
                    "cagr_pct": np.nan,
                    "max_drawdown_pct": np.nan,
                    "trade_count": np.nan,
                    "win_rate_pct": np.nan,
                }
            )

        max_dd = pct(row.get("max_drawdown_pct"))
        total_return = pct(row.get("total_return_pct"))
        row["return_drawdown_score"] = round(total_return / abs(max_dd), 3) if max_dd < 0 else np.nan

        if not exit_row.empty:
            er = exit_row.iloc[0]
            row.update(
                {
                    "historical_entry_count": round_or_nan(er.get("trades"), 0),
                    "closed_trade_count": round_or_nan(er.get("closed_trades"), 0),
                    "profit_factor": round_or_nan(er.get("profit_factor"), 3),
                    "average_return_pct": round_or_nan(er.get("average_return_pct")),
                    "median_return_pct": round_or_nan(er.get("median_return_pct")),
                    "average_holding_days": round_or_nan(er.get("average_holding_days")),
                    "recovered_trades": round_or_nan(er.get("recovered_trades"), 0),
                    "atr_trail_exits": round_or_nan(er.get("exits_atr_trail"), 0),
                    "sma_recovery_exits": round_or_nan(er.get("exits_sma_recovery_exit"), 0),
                    "sma_breakdown_after_recovery_exits": round_or_nan(
                        er.get("exits_sma_breakdown_after_recovery"), 0
                    ),
                }
            )

        if "variant" in replay_yearly.columns:
            yearly_block = replay_yearly.loc[replay_yearly["variant"] == variant]
            for year in [2022, 2023, 2024, 2025]:
                year_row = yearly_block.loc[yearly_block["year"] == year].head(1)
                row[f"return_{year}_pct"] = (
                    round_or_nan(year_row.iloc[0].get("return_pct")) if not year_row.empty else np.nan
                )

        rows.append(row)

    if not prod_summary.empty and "exit_variant" in prod_summary.columns:
        ps = prod_summary.iloc[0]
        variant = str(ps.get("exit_variant", "B_RECOVERY_TREND"))
        if variant in VARIANTS:
            idx = next((i for i, item in enumerate(rows) if item["variant"] == variant), None)
            if idx is not None:
                prod_returns = (
                    pd.to_numeric(prod_positions.get("pnl_pct", pd.Series(dtype=float)), errors="coerce")
                    if not prod_positions.empty
                    else pd.Series(dtype=float)
                )
                closed_positions = (
                    prod_positions.loc[prod_positions.get("status", "") == "CLOSED"]
                    if not prod_positions.empty and "status" in prod_positions.columns
                    else prod_positions
                )
                rows[idx].update(
                    {
                        "available_curve_source": "PRODUCTION_FAITHFUL_RESEARCH_CURVE",
                        "data_quality_level": "DAILY_TRUE_RESEARCH_REPLAY",
                        "production_faithfulness_level": "PRODUCTION_FAITHFUL_RESEARCH_CURVE",
                        "matches_intended_production_logic": "no_recovery_trend_research_variant",
                        "total_return_pct": round_or_nan(ps.get("total_return_pct")),
                        "cagr_pct": round_or_nan(ps.get("cagr_pct")),
                        "max_drawdown_pct": round_or_nan(ps.get("max_drawdown_pct")),
                        "return_drawdown_score": round(
                            pct(ps.get("total_return_pct")) / abs(pct(ps.get("max_drawdown_pct"))), 3
                        )
                        if pct(ps.get("max_drawdown_pct")) < 0
                        else np.nan,
                        "trade_count": round_or_nan(ps.get("closed_positions"), 0),
                        "win_rate_pct": round_or_nan(ps.get("win_rate_pct")),
                        "profit_factor": round_or_nan(ps.get("profit_factor"), 3),
                        "average_return_pct": round_or_nan(prod_returns.mean()),
                        "median_return_pct": round_or_nan(prod_returns.median()),
                        "largest_win_pct": round_or_nan(prod_returns.max()),
                        "largest_loss_pct": round_or_nan(prod_returns.min()),
                        "average_holding_days": round_or_nan(ps.get("avg_holding_days")),
                        "closed_trade_count": round_or_nan(ps.get("closed_positions"), 0),
                        "open_mtm_positions": round_or_nan(ps.get("open_mtm_positions"), 0),
                        "note": "Current production-faithful replay output is for B_RECOVERY_TREND, not default baseline.",
                    }
                )
                if not prod_yearly.empty:
                    for year in [2022, 2023, 2024, 2025]:
                        year_row = prod_yearly.loc[prod_yearly["year"] == year].head(1)
                        rows[idx][f"return_{year}_pct"] = (
                            round_or_nan(year_row.iloc[0].get("return_pct")) if not year_row.empty else np.nan
                        )

    out = pd.DataFrame(rows)
    preferred_cols = [
        "variant",
        "is_current_production_default",
        "matches_intended_production_logic",
        "available_curve_source",
        "data_quality_level",
        "production_faithfulness_level",
        "total_return_pct",
        "cagr_pct",
        "max_drawdown_pct",
        "return_drawdown_score",
        "return_2022_pct",
        "return_2023_pct",
        "return_2024_pct",
        "return_2025_pct",
        "trade_count",
        "closed_trade_count",
        "win_rate_pct",
        "profit_factor",
        "average_return_pct",
        "median_return_pct",
        "largest_win_pct",
        "largest_loss_pct",
        "average_holding_days",
        "recovered_trades",
        "atr_trail_exits",
        "sma_recovery_exits",
        "sma_breakdown_after_recovery_exits",
        "note",
    ]
    for col in preferred_cols:
        if col not in out.columns:
            out[col] = np.nan
    return out[preferred_cols]


def state_desired_weights(state: str) -> dict[str, float]:
    if state == "NORMAL_RISK_ON":
        return {"old_pool_a": 0.70, "pool_b": 0.00, "low_vol": 0.20, "defensive": 0.10}
    if state == "REDUCED_EXPOSURE":
        return {"old_pool_a": 0.40, "pool_b": 0.20, "low_vol": 0.10, "defensive": 0.30}
    if state == "DEFENSIVE_CASH":
        return {"old_pool_a": 0.00, "pool_b": 0.20, "low_vol": 0.10, "defensive": 0.70}
    if state == "NO_NEW_ENTRIES":
        return {"old_pool_a": 0.00, "pool_b": 0.00, "low_vol": 0.00, "defensive": 1.00}
    return {"old_pool_a": 0.70, "pool_b": 0.00, "low_vol": 0.20, "defensive": 0.10}


def reallocate_removed(state: str, removed: float) -> tuple[float, float]:
    if removed <= 0:
        return 0.0, 0.0
    if state == "NORMAL_RISK_ON":
        return 0.70 * removed, 0.30 * removed
    if state == "REDUCED_EXPOSURE":
        return 0.50 * removed, 0.50 * removed
    return 0.0, removed


def load_full_system_components() -> tuple[pd.DataFrame, pd.Series]:
    curves = read_csv_safe(FULL_SYSTEM_V06_CURVE)
    alloc = read_csv_safe(FULL_SYSTEM_V06_ALLOCATION)
    required = {
        "Date",
        "OLD_POOL_A_CHAMPION_ONLY",
        "POOL_B_RECOVERY_ONLY",
        "DEFENSIVE_SLEEVE_ONLY",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
    }
    if curves.empty or not required.issubset(curves.columns):
        raise ValueError("Full-system v0.6 curve is missing required component columns.")
    if alloc.empty or not {"Date", "applied_state"}.issubset(alloc.columns):
        raise ValueError("Full-system v0.6 state allocation file is missing applied_state.")

    curves["Date"] = pd.to_datetime(curves["Date"], errors="coerce")
    curves = curves.dropna(subset=["Date"]).sort_values("Date").set_index("Date")
    alloc["Date"] = pd.to_datetime(alloc["Date"], errors="coerce")
    alloc = alloc.dropna(subset=["Date"]).sort_values("Date").set_index("Date")
    applied_state = alloc["applied_state"].reindex(curves.index).ffill().fillna("NORMAL_RISK_ON")

    component_cols = [
        "OLD_POOL_A_CHAMPION_ONLY",
        "POOL_B_RECOVERY_ONLY",
        "DEFENSIVE_SLEEVE_ONLY",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
    ]
    components = curves[component_cols].apply(pd.to_numeric, errors="coerce").dropna(how="any")
    applied_state = applied_state.reindex(components.index).ffill().fillna("NORMAL_RISK_ON")
    return components, applied_state


def build_cap_curve(
    components: pd.DataFrame,
    states: pd.Series,
    cap: float | None,
) -> tuple[pd.Series, pd.DataFrame]:
    returns = components.pct_change().fillna(0.0)
    router_returns: list[float] = []
    rows: list[dict[str, Any]] = []

    for date in components.index:
        state = str(states.loc[date])
        desired = state_desired_weights(state)

        # Low-Vol Sector remains RESEARCH_ONLY in this audit; remove its desired
        # allocation and reallocate it by state-aware policy.
        removed_low_vol = desired["low_vol"]
        old_from_low_vol, defensive_from_low_vol = reallocate_removed(state, removed_low_vol)

        desired_pool_b = desired["pool_b"]
        allowed_pool_b = desired_pool_b if cap is None else min(desired_pool_b, cap)
        removed_pool_b = max(desired_pool_b - allowed_pool_b, 0.0)
        old_from_pool_b, defensive_from_pool_b = reallocate_removed(state, removed_pool_b)

        old_weight = desired["old_pool_a"] + old_from_low_vol + old_from_pool_b
        pool_b_weight = allowed_pool_b
        defensive_weight = desired["defensive"] + defensive_from_low_vol + defensive_from_pool_b

        total = old_weight + pool_b_weight + defensive_weight
        if total <= 0:
            old_weight, pool_b_weight, defensive_weight = 0.0, 0.0, 1.0
            total = 1.0
        old_weight /= total
        pool_b_weight /= total
        defensive_weight /= total

        daily_return = (
            old_weight * returns.loc[date, "OLD_POOL_A_CHAMPION_ONLY"]
            + pool_b_weight * returns.loc[date, "POOL_B_RECOVERY_ONLY"]
            + defensive_weight * returns.loc[date, "DEFENSIVE_SLEEVE_ONLY"]
        )
        router_returns.append(float(daily_return))
        rows.append(
            {
                "date": date,
                "applied_state": state,
                "pool_b_cap_pct": "UNCAPPED_DESIRED" if cap is None else round(cap * 100, 2),
                "desired_old_pool_a_weight": desired["old_pool_a"],
                "desired_pool_b_weight": desired_pool_b,
                "desired_low_vol_weight": desired["low_vol"],
                "desired_defensive_weight": desired["defensive"],
                "actual_old_pool_a_weight": old_weight,
                "actual_pool_b_weight": pool_b_weight,
                "actual_low_vol_weight": 0.0,
                "actual_defensive_weight": defensive_weight,
                "removed_low_vol_weight": removed_low_vol,
                "removed_pool_b_weight": removed_pool_b,
            }
        )

    curve = curve_from_returns(pd.Series(router_returns, index=components.index))
    return curve, pd.DataFrame(rows)


def build_cap_sweep() -> tuple[pd.DataFrame, pd.DataFrame]:
    components, states = load_full_system_components()
    curves = pd.DataFrame(index=components.index)
    curves["OLD_POOL_A_CHAMPION_ONLY"] = normalize_curve(components["OLD_POOL_A_CHAMPION_ONLY"])
    curves["DEFENSIVE_SLEEVE_ONLY"] = normalize_curve(components["DEFENSIVE_SLEEVE_ONLY"])
    curves["NIFTY_BUY_HOLD"] = normalize_curve(components["NIFTY_BUY_HOLD"])
    curves["GOLD_BUY_HOLD"] = normalize_curve(components["GOLD_BUY_HOLD"])

    allocation_by_cap: dict[str, pd.DataFrame] = {}
    for label, cap in CAPS:
        curve, allocation = build_cap_curve(components, states, cap)
        curves[label] = curve
        allocation_by_cap[label] = allocation

    yearly = yearly_returns(curves)
    yearly_idx = yearly.set_index("year") if not yearly.empty else pd.DataFrame()
    old_metrics = metrics_from_curve("OLD_POOL_A_CHAMPION_ONLY", curves["OLD_POOL_A_CHAMPION_ONLY"])
    old_dd = pct(old_metrics["max_drawdown_pct"])
    old_return = pct(old_metrics["total_return_pct"])

    rows: list[dict[str, Any]] = []
    for label, cap in CAPS:
        metrics = metrics_from_curve(label, curves[label])
        allocation = allocation_by_cap[label]
        years_beating_nifty = 0
        years_beating_old_pool_a = 0
        if not yearly_idx.empty:
            for year in yearly_idx.index:
                cap_ret = yearly_idx.loc[year, label] if label in yearly_idx.columns else np.nan
                nifty_ret = yearly_idx.loc[year, "NIFTY_BUY_HOLD"] if "NIFTY_BUY_HOLD" in yearly_idx.columns else np.nan
                old_ret = (
                    yearly_idx.loc[year, "OLD_POOL_A_CHAMPION_ONLY"]
                    if "OLD_POOL_A_CHAMPION_ONLY" in yearly_idx.columns
                    else np.nan
                )
                if not pd.isna(cap_ret) and not pd.isna(nifty_ret) and cap_ret > nifty_ret:
                    years_beating_nifty += 1
                if not pd.isna(cap_ret) and not pd.isna(old_ret) and cap_ret > old_ret:
                    years_beating_old_pool_a += 1
        rows.append(
            {
                "pool_b_cap": "uncapped_desired" if cap is None else f"{int(cap * 100)}%",
                "cap_fraction": np.nan if cap is None else cap,
                "full_system_total_return_pct": metrics["total_return_pct"],
                "cagr_pct": metrics["cagr_pct"],
                "max_drawdown_pct": metrics["max_drawdown_pct"],
                "return_drawdown_score": metrics["return_drawdown_score"],
                "return_2022_pct": metrics.get("return_2022_pct", np.nan),
                "return_2023_pct": metrics.get("return_2023_pct", np.nan),
                "return_2024_pct": metrics.get("return_2024_pct", np.nan),
                "return_2025_pct": metrics.get("return_2025_pct", np.nan),
                "years_beating_nifty": years_beating_nifty,
                "years_beating_old_pool_a": years_beating_old_pool_a,
                "excess_vs_old_pool_a_pct": round(metrics["total_return_pct"] - old_return, 2),
                "drawdown_improvement_vs_old_pool_a_pct": round(metrics["max_drawdown_pct"] - old_dd, 2),
                "average_pool_b_allocation_pct": round(float(allocation["actual_pool_b_weight"].mean() * 100.0), 2),
                "average_defensive_sleeve_allocation_pct": round(
                    float(allocation["actual_defensive_weight"].mean() * 100.0), 2
                ),
                "average_old_pool_a_allocation_pct": round(
                    float(allocation["actual_old_pool_a_weight"].mean() * 100.0), 2
                ),
                "low_vol_sector_allocation_pct": 0.0,
            }
        )

    sweep = pd.DataFrame(rows)
    year_cols = ["year"] + [label for label, _ in CAPS]
    yearly_out = yearly[year_cols].copy()
    yearly_out = yearly_out.rename(
        columns={label: ("uncapped_desired" if cap is None else f"cap_{int(cap * 100)}") for label, cap in CAPS}
    )
    return sweep, yearly_out


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No data available._"
    view = df.head(max_rows).copy() if max_rows else df.copy()
    view = view.fillna("")
    headers = [str(col) for col in view.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for _, row in view.iterrows():
        cells = [str(row.get(col, "")).replace("|", "\\|") for col in view.columns]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def write_report(variant_comparison: pd.DataFrame, cap_sweep: pd.DataFrame, yearly: pd.DataFrame) -> None:
    best_variant = variant_comparison.sort_values("return_drawdown_score", ascending=False).head(1)
    certifiable = variant_comparison.loc[
        variant_comparison["production_faithfulness_level"].astype(str).str.contains(
            "PRODUCTION_FAITHFUL", na=False
        )
    ].copy()
    best_certifiable = (
        certifiable.sort_values("return_drawdown_score", ascending=False).head(1)
        if not certifiable.empty
        else pd.DataFrame()
    )
    best_cap = cap_sweep.sort_values("return_drawdown_score", ascending=False).head(1)
    best_return_cap = cap_sweep.sort_values("full_system_total_return_pct", ascending=False).head(1)
    cap_5 = cap_sweep.loc[cap_sweep["pool_b_cap"] == "5%"].head(1)

    best_variant_name = best_variant.iloc[0]["variant"] if not best_variant.empty else "UNKNOWN"
    best_certifiable_name = (
        best_certifiable.iloc[0]["variant"] if not best_certifiable.empty else "A_BASELINE"
    )
    best_cap_name = best_cap.iloc[0]["pool_b_cap"] if not best_cap.empty else "UNKNOWN"
    best_return_cap_name = best_return_cap.iloc[0]["pool_b_cap"] if not best_return_cap.empty else "UNKNOWN"

    cap_5_score = pct(cap_5.iloc[0]["return_drawdown_score"]) if not cap_5.empty else np.nan
    best_score = pct(best_cap.iloc[0]["return_drawdown_score"]) if not best_cap.empty else np.nan
    cap_5_too_strict = (
        "yes" if not pd.isna(cap_5_score) and not pd.isna(best_score) and best_score > cap_5_score * 1.03 else "no"
    )

    recommended_status = "WATCH_CONTINUE"
    if best_cap_name in {"10%", "15%", "20%", "uncapped_desired"}:
        recommended_status = "WATCH_CONTINUE_WITH_HIGHER_RESEARCH_CAP"

    report = [
        "# Pool B Recovery Variant and Cap Audit",
        "",
        "Research-only audit. This report reads existing replay outputs and does not change Pool B production logic, strategy health statuses, execution, broker routing, or production JSON state.",
        "",
        "## Executive Verdict",
        f"- Best risk-adjusted Pool B exit variant in available evidence: **{best_variant_name}**.",
        f"- Best certification candidate from production-faithful evidence: **{best_certifiable_name}**.",
        "- Current production default exit logic remains **A_BASELINE** in `pool_b_scanner.py` unless `POOL_B_EXIT_MODE` is explicitly overridden.",
        "- The available production-faithful Pool B curve is **B_RECOVERY_TREND**, so B is still a research-grade certification candidate rather than the production default.",
        f"- Best Pool B cap in this sweep by return/drawdown score: **{best_cap_name}**.",
        f"- Best Pool B cap by raw return: **{best_return_cap_name}**.",
        f"- Is the current 5% WATCH cap too strict by this sweep? **{cap_5_too_strict}**.",
        f"- Recommended status: **{recommended_status}**. Do not promote automatically.",
        "",
        "## Part A: Exit Variant Comparison",
        markdown_table(variant_comparison),
        "",
        "### Exit Variant Interpretation",
        "- **A_BASELINE** best matches current intended production behavior because `POOL_B_EXIT_MODE` defaults to `baseline`.",
        "- **B_RECOVERY_TREND** has the strongest available production-faithful research replay, but it remains a proposed/research exit behavior until production logic is intentionally changed.",
        "- **C_HYBRID_PARTIAL** has the best available risk-adjusted screen, but it remains assumption-based until a production-faithful replay is generated.",
        "",
        "## Part B: Pool B Health Cap Sweep",
        markdown_table(cap_sweep),
        "",
        "## Cap Sweep Yearly Returns",
        markdown_table(yearly),
        "",
        "## Cap Interpretation",
        "- Low-Vol Sector Rotation is held at 0% router allocation because current Strategy Health marks it RESEARCH_ONLY.",
        "- Removed Low-Vol and capped Pool B allocation is reallocated using the same state-aware policy used in v0.6: mostly Old Pool A during risk-on states, and Defensive Sleeve in defensive states.",
        "- A higher Pool B WATCH cap is useful only if it improves return/drawdown without increasing drawdown beyond Old Pool A or v0.4-style risk.",
        "- Defensive Sleeve is treated as a risk asset, not pure cash.",
        "",
        "## Recommendation",
        f"- Recommended Pool B certification variant: **{best_certifiable_name}** from the current production-faithful evidence set.",
        f"- Variant requiring next production-faithful replay before certification: **{best_variant_name}**.",
        f"- Recommended v0.7 research WATCH cap: **{best_cap_name}** for simulation work only.",
        "- Pool B should not be moved to ACTIVE automatically. A move to ACTIVE_RESEARCH_CANDIDATE would require point-in-time/universe-bias audit, corporate-action certification, and gap/stress execution checks.",
        "",
        "## Blockers",
        "- B_RECOVERY_TREND remains research-grade, not the production default.",
        "- Current-universe and survivorship bias remain documented risks.",
        "- Corporate-action and point-in-time data handling are partial.",
        "- Close-based execution may differ from stress/gap execution.",
        "- Swing-low guard remains shadow/review and should not block production Pool B.",
        "",
        "> Research-only disclaimer: this audit does not place orders, call execution_router, mutate production JSON state, or modify Pool A / Pool B execution.",
    ]
    (OUT_DIR / "pool_b_variant_cap_audit_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    variant_comparison = build_exit_variant_comparison()
    cap_sweep, yearly = build_cap_sweep()

    variant_comparison.to_csv(OUT_DIR / "pool_b_exit_variant_comparison.csv", index=False)
    cap_sweep.to_csv(OUT_DIR / "pool_b_health_cap_sweep.csv", index=False)
    yearly.to_csv(OUT_DIR / "pool_b_cap_sweep_yearly_returns.csv", index=False)
    write_report(variant_comparison, cap_sweep, yearly)

    best_variant = variant_comparison.sort_values("return_drawdown_score", ascending=False).iloc[0]
    best_cap = cap_sweep.sort_values("return_drawdown_score", ascending=False).iloc[0]
    print("=" * 72)
    print(" Pool B Recovery Variant and Cap Audit")
    print("=" * 72)
    print(f"Variants compared: {', '.join(variant_comparison['variant'].astype(str).tolist())}")
    print(
        "Best risk-adjusted exit variant: "
        f"{best_variant['variant']} "
        f"(return/DD {best_variant['return_drawdown_score']})"
    )
    print(
        "Best Pool B cap: "
        f"{best_cap['pool_b_cap']} "
        f"(return {best_cap['full_system_total_return_pct']}%, "
        f"max DD {best_cap['max_drawdown_pct']}%)"
    )
    print("Outputs written under reports/pool_b_certification/")
    print("No production state mutation performed.")


if __name__ == "__main__":
    main()
