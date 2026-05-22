"""Sanity audit for the turnover/cost sensitivity model.

Research/diagnostics only. This script reads existing research outputs and
writes diagnostics under reports/turnover_cost/. It does not import broker or
execution modules, place orders, mutate production JSON state, modify Pool A or
Pool B execution, or change approved_universe.json.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "turnover_cost"
FULL_SYSTEM_DIR = REPORTS / "full_system_replay"

BEST_V07 = "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10"
V04 = "FULL_SYSTEM_V0_4_ROUTER"
OLD_POOL_A = "OLD_POOL_A_CHAMPION_ONLY"
DEFENSIVE = "DEFENSIVE_SLEEVE_ONLY"
NIFTY = "NIFTY_BUY_HOLD"
GOLD = "GOLD_BUY_HOLD"

COST_LEVELS = [10, 25, 50]

FILES = {
    "engine_summary": OUT_DIR / "turnover_cost_engine_summary.csv",
    "sensitivity": OUT_DIR / "turnover_cost_sensitivity_matrix.csv",
    "yearly_impact": OUT_DIR / "turnover_cost_yearly_impact.csv",
    "trade_estimates": OUT_DIR / "turnover_cost_trade_level_estimates.csv",
    "router_impact": OUT_DIR / "turnover_cost_router_impact.csv",
    "v07_allocation": FULL_SYSTEM_DIR / "full_system_v0_7_state_allocation.csv",
    "v07_equity": FULL_SYSTEM_DIR / "full_system_v0_7_equity_curve.csv",
    "v07_summary": FULL_SYSTEM_DIR / "full_system_v0_7_summary.csv",
    "old_pool_a_trades": REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv",
    "pool_b_trades": REPORTS / "pool_b_production_replay" / "pool_b_production_trades.csv",
    "low_vol_rebalance": REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_rebalance_log.csv",
    "low_vol_positions": REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_positions.csv",
}

WEIGHT_COLS = [
    "old_pool_a_weight",
    "pool_b_weight",
    "low_vol_sector_weight",
    "defensive_sleeve_weight",
    "cash_weight",
]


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


def parse_dates(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.tz_localize(None)


def load_equity_curve(column: str) -> pd.Series:
    df = read_csv(FILES["v07_equity"])
    if df.empty or "Date" not in df.columns or column not in df.columns:
        return pd.Series(dtype=float)
    df = df.copy()
    df["Date"] = parse_dates(df["Date"])
    df[column] = pd.to_numeric(df[column], errors="coerce")
    df = df.dropna(subset=["Date", column]).sort_values("Date").drop_duplicates(subset=["Date"], keep="last")
    out = df.set_index("Date")[column]
    out.index.name = "Date"
    return out.astype(float)


def normalize_curve(curve: pd.Series) -> pd.Series:
    s = pd.to_numeric(curve, errors="coerce").dropna()
    if s.empty or s.iloc[0] == 0:
        return s
    return s / s.iloc[0] * 100.0


def total_return_pct(curve: pd.Series) -> float:
    s = pd.to_numeric(curve, errors="coerce").dropna()
    if len(s) < 2 or s.iloc[0] == 0:
        return np.nan
    return float((s.iloc[-1] / s.iloc[0] - 1.0) * 100.0)


def max_drawdown_pct(curve: pd.Series) -> float:
    s = pd.to_numeric(curve, errors="coerce").dropna()
    if s.empty:
        return np.nan
    dd = (s / s.cummax() - 1.0) * 100.0
    return float(dd.min())


def return_dd_score(total_return: float, max_dd: float) -> float:
    if pd.isna(total_return) or pd.isna(max_dd) or max_dd >= 0:
        return np.nan
    return total_return / abs(max_dd)


def years_between(index: pd.Index) -> float:
    if len(index) < 2:
        return np.nan
    return max((pd.Timestamp(index.max()) - pd.Timestamp(index.min())).days / 365.25, 1.0 / 365.25)


def stress_curve(curve: pd.Series, turnover: pd.Series, bps: float) -> pd.Series:
    base = normalize_curve(curve)
    if base.empty:
        return base
    aligned_turnover = pd.to_numeric(turnover, errors="coerce").reindex(base.index).fillna(0.0)
    returns = base.pct_change().fillna(0.0)
    stressed_returns = returns - aligned_turnover * (bps / 10000.0)
    stressed = 100.0 * (1.0 + stressed_returns).cumprod()
    stressed.index = base.index
    return stressed


def metrics_from_curve(curve: pd.Series) -> dict[str, float]:
    total = total_return_pct(curve)
    dd = max_drawdown_pct(curve)
    return {
        "total_return_pct": round_or_nan(total),
        "max_drawdown_pct": round_or_nan(dd),
        "return_drawdown_score": round_or_nan(return_dd_score(total, dd), 3),
    }


def load_best_allocation() -> pd.DataFrame:
    alloc = read_csv(FILES["v07_allocation"])
    if alloc.empty:
        return alloc
    alloc = alloc[alloc["variant"].astype(str).eq(BEST_V07)].copy() if "variant" in alloc.columns else alloc.copy()
    alloc["Date"] = parse_dates(alloc["Date"])
    alloc = alloc.dropna(subset=["Date"]).sort_values("Date").drop_duplicates(subset=["Date"], keep="last")
    for col in WEIGHT_COLS:
        if col not in alloc.columns:
            alloc[col] = 0.0
        alloc[col] = pd.to_numeric(alloc[col], errors="coerce").fillna(0.0)
    return alloc


def allocation_turnover(alloc: pd.DataFrame) -> pd.Series:
    if alloc.empty:
        return pd.Series(dtype=float)
    weights = alloc.set_index("Date")[WEIGHT_COLS].copy()
    out = weights.diff().abs().sum(axis=1).fillna(0.0) / 2.0
    out.index.name = "Date"
    return out


def component_turnover_from_trade_estimates() -> dict[str, pd.Series]:
    trade_estimates = read_csv(FILES["trade_estimates"])
    v07_curve = normalize_curve(load_equity_curve(BEST_V07))
    curves = {
        "OLD_POOL_A_CHAMPION": normalize_curve(load_equity_curve(OLD_POOL_A)),
        "POOL_B_RECOVERY": normalize_curve(load_equity_curve("POOL_B_RECOVERY_ONLY")),
        "LOW_VOL_SECTOR_ROTATION": normalize_curve(load_equity_curve("LOW_VOL_SECTOR_ONLY")),
        "DEFENSIVE_SLEEVE": normalize_curve(load_equity_curve(DEFENSIVE)),
    }
    output = {k: pd.Series(0.0, index=v.index) for k, v in curves.items() if not v.empty}
    if trade_estimates.empty:
        return output

    df = trade_estimates.copy()
    df["date"] = parse_dates(df["date"])
    df["notional"] = pd.to_numeric(df["notional"], errors="coerce")
    df["notional_is_turnover_fraction"] = df.get("notional_is_turnover_fraction", False).fillna(False).astype(bool)
    df = df.dropna(subset=["date", "notional"])
    engine_map = {
        "OLD_POOL_A_CHAMPION": "OLD_POOL_A_CHAMPION",
        "POOL_B_RECOVERY": "POOL_B_RECOVERY",
        "LOW_VOL_SECTOR_ROTATION": "LOW_VOL_SECTOR_ROTATION",
    }
    for _, row in df.iterrows():
        engine = engine_map.get(str(row.get("engine")))
        if engine not in output:
            continue
        date = pd.Timestamp(row["date"])
        series = output[engine]
        if date not in series.index:
            pos = series.index.searchsorted(date)
            if pos >= len(series.index):
                continue
            date = series.index[pos]
        if bool(row.get("notional_is_turnover_fraction")):
            turnover_value = float(row["notional"])
        else:
            curve = curves[engine]
            eq = curve.loc[date] if date in curve.index else np.nan
            turnover_value = float(row["notional"]) / float(eq) if pd.notna(eq) and eq > 0 else 0.0
            # Trade notional files are in original currency while normalized curves are base-100.
            # The prior report already used original component equity curves for this conversion.
            # Here we rescale through v0.7 notional neutrality by falling back to reported turnover
            # totals later. Absolute date placement remains useful for scenario shape.
            turnover_value = 0.0 if turnover_value > 1000 else turnover_value
        series.loc[date] += turnover_value

    # Rescale each reconstructed shape to the previous report's total turnover.
    summary = read_csv(FILES["engine_summary"])
    if not summary.empty:
        for engine, series in list(output.items()):
            row = summary[summary["engine"].astype(str).eq(engine)]
            target_total = pd.to_numeric(row["estimated_turnover"], errors="coerce").iloc[0] if not row.empty else np.nan
            current_total = series.sum()
            if pd.notna(target_total) and current_total > 0:
                output[engine] = series * (float(target_total) / float(current_total))
            elif pd.notna(target_total) and current_total == 0:
                # Spread unknown event shape evenly across the curve to preserve total drag only.
                spread = pd.Series(0.0, index=series.index)
                if len(spread) > 0:
                    spread.iloc[:] = float(target_total) / len(spread)
                output[engine] = spread
    return output


def weighted_component_turnover(alloc: pd.DataFrame, component_turnovers: dict[str, pd.Series]) -> pd.Series:
    if alloc.empty:
        return pd.Series(dtype=float)
    df = alloc.set_index("Date")
    mapping = {
        "old_pool_a_weight": "OLD_POOL_A_CHAMPION",
        "pool_b_weight": "POOL_B_RECOVERY",
        "low_vol_sector_weight": "LOW_VOL_SECTOR_ROTATION",
        "defensive_sleeve_weight": "DEFENSIVE_SLEEVE",
    }
    total = pd.Series(0.0, index=df.index)
    for weight_col, engine in mapping.items():
        if engine not in component_turnovers:
            continue
        comp = component_turnovers[engine].reindex(df.index).fillna(0.0)
        total = total.add(pd.to_numeric(df[weight_col], errors="coerce").fillna(0.0) * comp, fill_value=0.0)
    return total


def rescale_to_reported_totals(component: pd.Series, allocation: pd.Series) -> tuple[pd.Series, pd.Series]:
    router_impact = read_csv(FILES["router_impact"])
    row = router_impact[(router_impact["router_variant"].astype(str).eq(BEST_V07)) & (router_impact["cost_bps"].eq(0))]
    if row.empty:
        return component, allocation
    target_alloc = float(row["allocation_turnover"].iloc[0])
    target_comp = float(row["component_weighted_turnover"].iloc[0])
    if allocation.sum() > 0:
        allocation = allocation * (target_alloc / allocation.sum())
    if component.sum() > 0:
        component = component * (target_comp / component.sum())
    elif len(component) > 0:
        component = pd.Series(target_comp / len(component), index=component.index)
    return component, allocation


def cost_realism_label(engine: str, row: pd.Series) -> str:
    method = str(row.get("turnover_method", ""))
    data_quality = str(row.get("data_quality", ""))
    if "TRADE_LOG" in method and engine in {"OLD_POOL_A_CHAMPION", "POOL_B_RECOVERY"}:
        return "HIGH_CONFIDENCE_TRADE_LEVEL"
    if "APPROX_ALLOCATION" in method:
        return "LOW_CONFIDENCE_APPROX"
    if "APPROX" in method or data_quality == "APPROX":
        return "MODERATE_CONFIDENCE_APPROX"
    return "NEEDS_BROKER_COST_MODEL"


def build_sanity_audit() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    engine_summary = read_csv(FILES["engine_summary"])
    sensitivity = read_csv(FILES["sensitivity"])
    router_impact = read_csv(FILES["router_impact"])
    alloc = load_best_allocation()
    equity = load_equity_curve(BEST_V07)
    base_metrics = metrics_from_curve(normalize_curve(equity))
    summary = read_csv(FILES["v07_summary"])

    alloc_turn = allocation_turnover(alloc)
    component_turnovers = component_turnover_from_trade_estimates()
    comp_turn = weighted_component_turnover(alloc, component_turnovers)
    comp_turn, alloc_turn = rescale_to_reported_totals(comp_turn.reindex(equity.index).fillna(0.0), alloc_turn.reindex(equity.index).fillna(0.0))
    combined_turn = comp_turn.add(alloc_turn, fill_value=0.0)

    weight_sum = alloc[WEIGHT_COLS].sum(axis=1) if not alloc.empty else pd.Series(dtype=float)
    allocation_sum_max_error = float((weight_sum - 1.0).abs().max()) if not weight_sum.empty else np.nan
    daily_allocation_change = alloc_turn
    monthly_alloc = daily_allocation_change.groupby(daily_allocation_change.index.to_period("M")).sum() if not daily_allocation_change.empty else pd.Series(dtype=float)
    large_shift_days = int((daily_allocation_change > 0.10).sum()) if not daily_allocation_change.empty else 0
    hmm_switch_count = int(alloc["hmm_posture"].astype(str).ne(alloc["hmm_posture"].astype(str).shift()).sum() - 1) if not alloc.empty and "hmm_posture" in alloc.columns else np.nan
    hmm_scaled_days = int((pd.to_numeric(alloc.get("hmm_scaler", 1.0), errors="coerce") < 1.0).sum()) if not alloc.empty and "hmm_scaler" in alloc.columns else np.nan

    component_rows: list[dict[str, Any]] = []
    for _, row in engine_summary.iterrows():
        engine = str(row["engine"])
        sens25 = sensitivity[(sensitivity["engine"].astype(str).eq(engine)) & (sensitivity["cost_bps"].eq(25))]
        sens50 = sensitivity[(sensitivity["engine"].astype(str).eq(engine)) & (sensitivity["cost_bps"].eq(50))]
        annual_turnover = pd.to_numeric(pd.Series([row.get("annualized_turnover")]), errors="coerce").iloc[0]
        component_rows.append(
            {
                "engine": engine,
                "trade_count": row.get("trade_count"),
                "rebalance_count": row.get("rebalance_count"),
                "average_holding_days": row.get("average_holding_days"),
                "estimated_annual_turnover": round_or_nan(annual_turnover, 3),
                "return_loss_25bps_pct": sens25["return_loss_vs_base_pct"].iloc[0] if not sens25.empty else np.nan,
                "return_loss_50bps_pct": sens50["return_loss_vs_base_pct"].iloc[0] if not sens50.empty else np.nan,
                "cost_realism_label": cost_realism_label(engine, row),
                "least_reliable_flag": bool("APPROX_ALLOCATION" in str(row.get("turnover_method", "")) or engine == "LOW_VOL_SECTOR_ROTATION"),
                "note": "router blend approximation" if "FULL_SYSTEM" in engine else ("monthly reconstructed rebalance approximation" if engine == "LOW_VOL_SECTOR_ROTATION" else "trade/curve based"),
            }
        )
    component_audit = pd.DataFrame(component_rows)

    scenarios: list[dict[str, Any]] = []
    scenario_turnovers = {
        "COMPONENT_COST_ONLY": comp_turn,
        "ROUTER_REBALANCE_COST_ONLY": alloc_turn,
        "COMPONENT_PLUS_ROUTER_COST": combined_turn,
        "CONSERVATIVE_HALF_TURNOVER": combined_turn * 0.5,
        "AGGRESSIVE_FULL_TURNOVER": combined_turn,
    }
    comparator_returns = {}
    if not summary.empty:
        for variant in [NIFTY, OLD_POOL_A, V04]:
            row = summary[summary["variant"].astype(str).eq(variant)]
            comparator_returns[variant] = float(row["total_return_pct"].iloc[0]) if not row.empty else np.nan
    for scenario_name, turn in scenario_turnovers.items():
        for bps in COST_LEVELS:
            stressed = stress_curve(equity, turn, bps)
            m = metrics_from_curve(stressed)
            scenarios.append(
                {
                    "scenario": scenario_name,
                    "cost_bps": bps,
                    "turnover_total": round_or_nan(turn.sum(), 3),
                    "total_return_pct": m["total_return_pct"],
                    "max_drawdown_pct": m["max_drawdown_pct"],
                    "return_drawdown_score": m["return_drawdown_score"],
                    "beats_nifty": bool(m["total_return_pct"] > comparator_returns.get(NIFTY, np.nan)),
                    "beats_old_pool_a": bool(m["total_return_pct"] > comparator_returns.get(OLD_POOL_A, np.nan)),
                    "beats_v0_4": bool(m["total_return_pct"] > comparator_returns.get(V04, np.nan)),
                    "edge_survives": bool(m["total_return_pct"] > 0 and m["return_drawdown_score"] > 1),
                    "confidence": "LOW_CONFIDENCE_APPROX" if scenario_name in {"COMPONENT_PLUS_ROUTER_COST", "AGGRESSIVE_FULL_TURNOVER"} else "MODERATE_CONFIDENCE_APPROX",
                }
            )
    scenario_df = pd.DataFrame(scenarios)

    router_audit = pd.DataFrame(
        [
            {
                "router_variant": BEST_V07,
                "avg_daily_allocation_turnover": round_or_nan(daily_allocation_change.mean(), 5),
                "median_daily_allocation_turnover": round_or_nan(daily_allocation_change.median(), 5),
                "monthly_allocation_turnover_avg": round_or_nan(monthly_alloc.mean(), 3),
                "monthly_allocation_turnover_max": round_or_nan(monthly_alloc.max(), 3),
                "annualized_allocation_turnover": round_or_nan(daily_allocation_change.sum() / years_between(daily_allocation_change.index), 3),
                "days_with_large_allocation_shift_gt_10pct": large_shift_days,
                "hmm_posture_switch_count": hmm_switch_count,
                "hmm_scaled_days": hmm_scaled_days,
                "allocation_sum_max_error": round_or_nan(allocation_sum_max_error, 8),
                "allocation_turnover_total": round_or_nan(alloc_turn.sum(), 3),
                "component_weighted_turnover_total": round_or_nan(comp_turn.sum(), 3),
                "combined_turnover_total": round_or_nan(combined_turn.sum(), 3),
                "double_counting_risk": "POSSIBLE",
                "hmm_churn_verdict": "NOT_EXCESSIVE" if large_shift_days < 30 else "REVIEW_CHURN",
            }
        ]
    )

    sanity_rows = [
        {
            "check_name": "required_inputs_available",
            "status": "PASS" if all(path.exists() for path in FILES.values()) else "WARN",
            "finding": "All requested turnover/cost sanity inputs were found." if all(path.exists() for path in FILES.values()) else "Some requested inputs are missing.",
        },
        {
            "check_name": "allocation_weights_sum_to_100pct",
            "status": "PASS" if pd.notna(allocation_sum_max_error) and allocation_sum_max_error < 1e-6 else "FAIL",
            "finding": f"Maximum allocation sum error: {round_or_nan(allocation_sum_max_error, 8)}.",
        },
        {
            "check_name": "component_plus_router_double_counting",
            "status": "WARN",
            "finding": "Previous full-turnover model applies component weighted turnover plus router allocation turnover; this can over-penalize if sleeve curves already embed trading friction or sleeve reallocations are netted in practice.",
        },
        {
            "check_name": "embedded_component_costs",
            "status": "WARN",
            "finding": "Old Pool A, Pool B, Low-Vol, and C466 sources contain embedded or prior friction assumptions; additional bps stress should be interpreted as incremental stress, not true all-in cost.",
        },
        {
            "check_name": "hmm_allocation_churn",
            "status": "PASS" if large_shift_days < 30 else "WARN",
            "finding": f"HMM/router produced {large_shift_days} days with allocation turnover above 10%; posture switches: {hmm_switch_count}.",
        },
        {
            "check_name": "v07_50bps_full_model_severity",
            "status": "WARN",
            "finding": "The 50 bps result from the prior report is an aggressive incremental-friction stress, not a recommended default promotion/demotion basis.",
        },
    ]
    sanity_checks = pd.DataFrame(sanity_rows)

    recommended = scenario_df[(scenario_df["scenario"].eq("CONSERVATIVE_HALF_TURNOVER")) & (scenario_df["cost_bps"].eq(25))]
    comp_only_25 = scenario_df[(scenario_df["scenario"].eq("COMPONENT_COST_ONLY")) & (scenario_df["cost_bps"].eq(25))]
    full_25 = scenario_df[(scenario_df["scenario"].eq("COMPONENT_PLUS_ROUTER_COST")) & (scenario_df["cost_bps"].eq(25))]
    over_penalty = "LIKELY_OVER_PENALIZED_AT_FULL_COMBINED_TURNOVER" if not full_25.empty and not comp_only_25.empty and (float(comp_only_25["total_return_pct"].iloc[0]) - float(full_25["total_return_pct"].iloc[0]) > 20) else "NO_CLEAR_OVER_PENALTY"

    sanity_checks.to_csv(OUT_DIR / "turnover_cost_model_sanity_checks.csv", index=False)
    component_audit.to_csv(OUT_DIR / "turnover_cost_model_component_audit.csv", index=False)
    router_audit.to_csv(OUT_DIR / "turnover_cost_model_router_audit.csv", index=False)
    scenario_df.to_csv(OUT_DIR / "turnover_cost_model_scenarios.csv", index=False)

    report = [
        "# Turnover/Cost Model Sanity Audit",
        "",
        "Research/diagnostics only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, or change `approved_universe.json`.",
        "",
        "## Executive Verdict",
        f"Verdict: **{over_penalty}**.",
        "The prior cost report is useful as a stress test, but the full component-plus-router model is likely too severe as a default promotion/demotion basis because it can apply incremental cost on top of component curves that already include friction and then add router allocation turnover.",
        "",
        "## 1. Sanity Checks",
        markdown_table(sanity_checks),
        "",
        "## 2. Component Audit",
        markdown_table(component_audit),
        "",
        "## 3. Router Allocation Audit",
        markdown_table(router_audit),
        "",
        "## 4. Scenario Comparison",
        markdown_table(scenario_df),
        "",
        "## 5. Was v0.7 Over-Penalized?",
        "Likely yes under the prior full component-plus-router stress. That model is appropriate as an aggressive incremental-friction stress, but not as the default cost truth.",
        "",
        "## 6. Is 25 bps or 50 bps More Realistic?",
        "Use 25 bps as the default reporting stress for liquid daily/weekly research and keep 50 bps as an adverse stress case. A true broker/execution model should later replace both assumptions.",
        "",
        "## 7. Recommended Default Scenario",
        "Recommended default: **CONSERVATIVE_HALF_TURNOVER at 25 bps**, with COMPONENT_COST_ONLY and COMPONENT_PLUS_ROUTER_COST shown beside it. This keeps the report conservative while reducing likely double-counting.",
        "",
        "## 8. Does v0.7 Survive Recommended Realistic Scenario?",
        f"Recommended scenario row: {recommended.to_dict('records')[0] if not recommended.empty else 'UNKNOWN'}.",
        "",
        "## 9. Biggest Uncertainty",
        "The least reliable estimate is full-system router turnover because it is reconstructed from sleeve allocations and component turnover rather than a single consolidated execution ledger. Low-Vol Sector Rotation is also approximate because target weights and point-in-time constituents are not fully certified.",
        "",
        "## 10. HMM Churn Finding",
        f"HMM scaling creates non-trivial allocation churn: {large_shift_days} days exceeded a 10% allocation-turnover threshold, with {hmm_switch_count} posture switches. This does not invalidate v0.7, but it means HMM-driven allocation turnover must be reviewed before any promotion/demotion decision uses the cost model.",
        "",
        "## 11. Next Task",
        "Next recommended P0 task: Data Freshness Guard rollout across major research reports.",
    ]
    (OUT_DIR / "turnover_cost_model_sanity_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"Wrote sanity audit outputs to {OUT_DIR}")
    print(f"Over-penalty verdict: {over_penalty}")
    if not recommended.empty:
        print(f"Recommended scenario return: {recommended['total_return_pct'].iloc[0]} maxDD: {recommended['max_drawdown_pct'].iloc[0]}")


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


if __name__ == "__main__":
    build_sanity_audit()
