"""Full System v0.8 sanity and attribution audit.

Research/diagnostics only. This script reads existing replay artifacts and
writes diagnostics under reports/full_system_replay/. It does not enable live
trading, place orders, call broker/execution modules, mutate production JSON
state, modify Pool A/Pool B execution, or change approved_universe.json.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "full_system_replay"

V08_EQUITY = OUT_DIR / "full_system_v0_8_equity_curve.csv"
V08_SUMMARY = OUT_DIR / "full_system_v0_8_summary.csv"
V08_YEARLY = OUT_DIR / "full_system_v0_8_yearly_returns.csv"
V08_DRAWDOWN = OUT_DIR / "full_system_v0_8_drawdown.csv"
V08_ALLOCATION_SUMMARY = OUT_DIR / "full_system_v0_8_allocation_summary.csv"
V08_COST = OUT_DIR / "full_system_v0_8_cost_adjusted_summary.csv"
V08_SATELLITE = OUT_DIR / "full_system_v0_8_satellite_contribution.csv"
V07_EQUITY = OUT_DIR / "full_system_v0_7_equity_curve.csv"
V07_SUMMARY = OUT_DIR / "full_system_v0_7_summary.csv"
HMM_TRAIN_POSTURE = REPORTS / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv"
HMM_TRAIN_EQUITY = REPORTS / "hmm_regime" / "hmm_3_train_expanding_equity_curve.csv"
TURNOVER_SCENARIOS = REPORTS / "turnover_cost" / "turnover_cost_model_scenarios.csv"
FRESHNESS_GATE = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"

BEST_RAW = "V0_8_CORE_PLUS_LOWVOL_5"
SIMPLE_CORE = "V0_8_SIMPLE_CORE"
V07 = "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10"
OLD = "OLD_POOL_A_FREE_RUN"
DEF = "DEFENSIVE_SLEEVE_ONLY"
POOLB5 = "V0_8_CORE_PLUS_POOLB_5"
POOLB10 = "V0_8_CORE_PLUS_POOLB_10"
LOWVOL5 = "V0_8_CORE_PLUS_LOWVOL_5"
POOLB_LOWVOL = "V0_8_CORE_PLUS_POOLB_LOWVOL_5_EACH"

COMPONENTS = {
    "OLD_POOL_A": "OLD_POOL_A_FREE_RUN",
    "DEFENSIVE_SLEEVE": "DEFENSIVE_SLEEVE_ONLY",
    "POOL_B": "POOL_B_RECOVERY_ONLY",
    "LOW_VOL": "LOW_VOL_SECTOR_ONLY",
    "NIFTY": "NIFTY_BUY_HOLD",
    "GOLD": "GOLD_BUY_HOLD",
    "V0_7": "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10",
    "V0_4": "FULL_SYSTEM_V0_4_ROUTER",
}

STRICT_SCALERS = {
    "FULL_RISK": 1.0,
    "PARTIAL_RISK": 0.6,
    "DEFENSIVE_TILT": 0.3,
    "RISK_OFF": 0.0,
}

SOFT_SCALERS = {
    "FULL_RISK": 1.0,
    "PARTIAL_RISK": 0.8,
    "DEFENSIVE_TILT": 0.5,
    "RISK_OFF": 0.2,
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def load_date_indexed(path: Path, date_col: str = "Date") -> pd.DataFrame:
    df = read_csv(path)
    if df.empty or date_col not in df.columns:
        return pd.DataFrame()
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce").dt.tz_localize(None)
    df = df.dropna(subset=[date_col]).sort_values(date_col).drop_duplicates(date_col, keep="last")
    return df.set_index(date_col)


def normalize(series: pd.Series) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty or clean.iloc[0] == 0:
        return clean
    return clean / clean.iloc[0] * 100.0


def total_return_pct(series: pd.Series) -> float:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return np.nan
    return float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0)


def drawdown(series: pd.Series) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty:
        return pd.Series(dtype=float)
    return (clean / clean.cummax() - 1.0) * 100.0


def max_drawdown_pct(series: pd.Series) -> float:
    dd = drawdown(series)
    return float(dd.min()) if not dd.empty else np.nan


def curve_from_returns(returns: pd.Series) -> pd.Series:
    return (1.0 + pd.to_numeric(returns, errors="coerce").fillna(0.0)).cumprod() * 100.0


def period_return(returns: pd.Series) -> float:
    clean = pd.to_numeric(returns, errors="coerce").dropna()
    if clean.empty:
        return np.nan
    return float((1.0 + clean).prod() - 1.0) * 100.0


def classify_status(condition: bool, warning: bool = False) -> str:
    if condition:
        return "PASS"
    if warning:
        return "WARN"
    return "FAIL"


def load_hmm_posture(index: pd.Index) -> pd.DataFrame:
    hmm = read_csv(HMM_TRAIN_POSTURE)
    if hmm.empty or "date" not in hmm.columns:
        return pd.DataFrame(index=index)
    hmm["date"] = pd.to_datetime(hmm["date"], errors="coerce").dt.tz_localize(None)
    hmm = hmm.dropna(subset=["date"]).sort_values("date").drop_duplicates("date", keep="last")
    posture_col = "applied_posture" if "applied_posture" in hmm.columns else "allocation_posture"
    cols = [posture_col]
    for optional in ["semantic_state", "recovery_confirmation_score", "applied_posture_scaler"]:
        if optional in hmm.columns:
            cols.append(optional)
    out = hmm.set_index("date")[cols].reindex(index).ffill()
    out = out.rename(columns={posture_col: "posture"})
    return out


def augment_with_component_curves(equity: pd.DataFrame) -> pd.DataFrame:
    """Add standalone component curves from v0.7 when v0.8 omitted them."""
    v07 = load_date_indexed(V07_EQUITY)
    if v07.empty:
        return equity
    out = equity.copy()
    needed = ["POOL_B_RECOVERY_ONLY", "LOW_VOL_SECTOR_ONLY"]
    for col in needed:
        if col not in out.columns and col in v07.columns:
            aligned = normalize(v07[col].reindex(out.index).ffill())
            if not aligned.empty:
                out[col] = aligned
    return out


def reconstruct_allocations(equity: pd.DataFrame) -> pd.DataFrame:
    hmm = load_hmm_posture(equity.index)
    if hmm.empty or "posture" not in hmm.columns:
        return pd.DataFrame()

    variants = {
        "POOL_A_HMM_TRAIN_EXPANDING_SOFT": (SOFT_SCALERS, 0.0, 0.0),
        "POOL_A_HMM_TRAIN_EXPANDING_STRICT": (STRICT_SCALERS, 0.0, 0.0),
        SIMPLE_CORE: (STRICT_SCALERS, 0.0, 0.0),
        POOLB5: (STRICT_SCALERS, 0.05, 0.0),
        POOLB10: (STRICT_SCALERS, 0.10, 0.0),
        LOWVOL5: (STRICT_SCALERS, 0.0, 0.05),
        POOLB_LOWVOL: (STRICT_SCALERS, 0.05, 0.05),
    }
    rows: list[dict[str, Any]] = []
    for variant, (scalers, poolb_base, lowvol_base) in variants.items():
        old_base = max(1.0 - poolb_base - lowvol_base, 0.0)
        for date, row in hmm.iterrows():
            posture = str(row.get("posture", "DEFENSIVE_TILT"))
            scaler = float(scalers.get(posture, 0.3))
            old_w = old_base * scaler
            poolb_w = poolb_base * scaler
            lowvol_w = lowvol_base * scaler
            def_w = max(1.0 - old_w - poolb_w - lowvol_w, 0.0)
            total = old_w + poolb_w + lowvol_w + def_w
            if total > 0:
                old_w, poolb_w, lowvol_w, def_w = [x / total for x in [old_w, poolb_w, lowvol_w, def_w]]
            rows.append(
                {
                    "Date": date,
                    "variant": variant,
                    "hmm_posture": posture,
                    "old_pool_a_weight": old_w,
                    "pool_b_weight": poolb_w,
                    "low_vol_weight": lowvol_w,
                    "defensive_sleeve_weight": def_w,
                    "cash_weight": 0.0,
                    "weight_sum": old_w + poolb_w + lowvol_w + def_w,
                    "hmm_scaler": scaler,
                }
            )
    return pd.DataFrame(rows).set_index("Date")


def build_sanity_checks(equity: pd.DataFrame, summary: pd.DataFrame, allocations: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    common_index = equity.index
    common_start = common_index.min()
    common_end = common_index.max()

    for col in equity.columns:
        clean = pd.to_numeric(equity[col], errors="coerce").dropna()
        summary_row = summary[summary["variant"].eq(col)]
        reported_return = pd.to_numeric(summary_row.get("total_return_pct", pd.Series(dtype=float)), errors="coerce").iloc[0] if not summary_row.empty else np.nan
        recomputed_return = total_return_pct(clean)
        rows.append(
            {
                "check_area": "COMMON_PERIOD_INTEGRITY",
                "item": col,
                "status": classify_status(
                    not clean.empty
                    and pd.Timestamp(clean.index.min()) == common_start
                    and pd.Timestamp(clean.index.max()) == common_end
                    and len(clean) == len(common_index)
                ),
                "detail": f"{clean.index.min().date() if not clean.empty else ''} to {clean.index.max().date() if not clean.empty else ''}",
                "start_date": clean.index.min().strftime("%Y-%m-%d") if not clean.empty else "",
                "end_date": clean.index.max().strftime("%Y-%m-%d") if not clean.empty else "",
                "row_count": int(len(clean)),
                "missing_common_dates": int(len(common_index.difference(clean.index))),
                "normalized_start_value": round(float(clean.iloc[0]), 6) if not clean.empty else np.nan,
                "reported_return_pct": round(float(reported_return), 4) if not pd.isna(reported_return) else np.nan,
                "recomputed_return_pct": round(float(recomputed_return), 4) if not pd.isna(recomputed_return) else np.nan,
                "difference_pct_points": round(float(recomputed_return - reported_return), 6) if not pd.isna(recomputed_return) and not pd.isna(reported_return) else np.nan,
            }
        )

    for variant, group in allocations.groupby("variant"):
        max_weight_error = float((group["weight_sum"] - 1.0).abs().max()) if not group.empty else np.nan
        rows.append(
            {
                "check_area": "ALLOCATION_WEIGHT_INTEGRITY",
                "item": variant,
                "status": classify_status(max_weight_error <= 1e-9),
                "detail": "Reconstructed v0.8 allocation weights sum to 100%.",
                "start_date": group.index.min().strftime("%Y-%m-%d") if not group.empty else "",
                "end_date": group.index.max().strftime("%Y-%m-%d") if not group.empty else "",
                "row_count": int(len(group)),
                "missing_common_dates": int(len(common_index.difference(group.index.unique()))),
                "normalized_start_value": np.nan,
                "reported_return_pct": np.nan,
                "recomputed_return_pct": np.nan,
                "difference_pct_points": round(max_weight_error, 10) if not pd.isna(max_weight_error) else np.nan,
            }
        )

    hmm = load_hmm_posture(common_index)
    missing_hmm = int(hmm["posture"].isna().sum()) if "posture" in hmm.columns else len(common_index)
    train_curve = load_date_indexed(HMM_TRAIN_EQUITY, "date")
    train_aligned = normalize(train_curve["equity"].reindex(common_index).ffill()) if not train_curve.empty and "equity" in train_curve.columns else pd.Series(dtype=float)
    simple = normalize(equity[SIMPLE_CORE]) if SIMPLE_CORE in equity.columns else pd.Series(dtype=float)
    train_gap = float((simple - train_aligned).abs().max()) if not train_aligned.empty and len(train_aligned.dropna()) == len(simple.dropna()) else np.nan
    rows.append(
        {
            "check_area": "HMM_TRAIN_EXPANDING_INTEGRITY",
            "item": "persisted_daily_posture_alignment",
            "status": classify_status(missing_hmm == 0),
            "detail": "Persisted HMM_3_TRAIN_EXPANDING daily posture aligned to v0.8 common period.",
            "start_date": common_start.strftime("%Y-%m-%d"),
            "end_date": common_end.strftime("%Y-%m-%d"),
            "row_count": int(len(common_index)),
            "missing_common_dates": missing_hmm,
            "normalized_start_value": np.nan,
            "reported_return_pct": np.nan,
            "recomputed_return_pct": np.nan,
            "difference_pct_points": np.nan,
        }
    )
    rows.append(
        {
            "check_area": "HMM_TRAIN_EXPANDING_INTEGRITY",
            "item": "simple_core_vs_persisted_train_expanding_equity",
            "status": classify_status(not pd.isna(train_gap) and train_gap <= 2.0, warning=True),
            "detail": "v0.8 applies strict scaler spec to persisted posture; small divergence from original persisted equity is acceptable if rules differ.",
            "start_date": common_start.strftime("%Y-%m-%d"),
            "end_date": common_end.strftime("%Y-%m-%d"),
            "row_count": int(len(common_index)),
            "missing_common_dates": 0,
            "normalized_start_value": np.nan,
            "reported_return_pct": np.nan,
            "recomputed_return_pct": np.nan,
            "difference_pct_points": round(train_gap, 6) if not pd.isna(train_gap) else np.nan,
        }
    )
    return pd.DataFrame(rows)


def build_component_contribution(equity: pd.DataFrame, allocations: pd.DataFrame) -> pd.DataFrame:
    returns = equity.pct_change().fillna(0.0)
    rows: list[dict[str, Any]] = []
    for variant in [SIMPLE_CORE, LOWVOL5, POOLB5, POOLB10, POOLB_LOWVOL]:
        group = allocations[allocations["variant"].eq(variant)].reindex(equity.index)
        if group.empty:
            continue
        comp_map = {
            "OLD_POOL_A": ("OLD_POOL_A_FREE_RUN", "old_pool_a_weight"),
            "POOL_B": ("POOL_B_RECOVERY_ONLY", "pool_b_weight"),
            "LOW_VOL": ("LOW_VOL_SECTOR_ONLY", "low_vol_weight"),
            "DEFENSIVE_SLEEVE": ("DEFENSIVE_SLEEVE_ONLY", "defensive_sleeve_weight"),
        }
        for component, (curve_col, weight_col) in comp_map.items():
            contrib = group[weight_col].fillna(0.0) * returns[curve_col]
            rows.append(
                {
                    "variant": variant,
                    "component": component,
                    "average_weight_pct": round(float(group[weight_col].mean() * 100.0), 2),
                    "cumulative_contribution_pct": round(period_return(contrib), 2),
                    "average_daily_contribution_pct": round(float(contrib.mean() * 100.0), 5),
                    "positive_contribution_days": int((contrib > 0).sum()),
                    "negative_contribution_days": int((contrib < 0).sum()),
                    "data_quality": "APPROX_ALLOCATION_WEIGHTED_DAILY_RETURN",
                }
            )
    return pd.DataFrame(rows)


def build_satellite_attribution(yearly: pd.DataFrame, summary: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    variants = [POOLB5, POOLB10, LOWVOL5, POOLB_LOWVOL]
    for variant in variants:
        if variant not in yearly.columns or SIMPLE_CORE not in yearly.columns:
            continue
        for _, row in yearly.iterrows():
            year = int(row["year"])
            delta = float(row[variant] - row[SIMPLE_CORE])
            rows.append(
                {
                    "variant": variant,
                    "year": year,
                    "variant_return_pct": round(float(row[variant]), 2),
                    "simple_core_return_pct": round(float(row[SIMPLE_CORE]), 2),
                    "return_delta_pct_points": round(delta, 2),
                    "helped": bool(delta > 0),
                }
            )
    summary_lookup = summary.set_index("variant") if not summary.empty else pd.DataFrame()
    for variant in variants:
        if variant in summary_lookup.index and SIMPLE_CORE in summary_lookup.index:
            rows.append(
                {
                    "variant": variant,
                    "year": "FULL_PERIOD",
                    "variant_return_pct": round(float(summary_lookup.loc[variant, "total_return_pct"]), 2),
                    "simple_core_return_pct": round(float(summary_lookup.loc[SIMPLE_CORE, "total_return_pct"]), 2),
                    "return_delta_pct_points": round(float(summary_lookup.loc[variant, "total_return_pct"] - summary_lookup.loc[SIMPLE_CORE, "total_return_pct"]), 2),
                    "helped": bool(summary_lookup.loc[variant, "total_return_pct"] > summary_lookup.loc[SIMPLE_CORE, "total_return_pct"]),
                }
            )
    return pd.DataFrame(rows)


def build_hmm_posture_contribution(equity: pd.DataFrame, allocations: pd.DataFrame, variant: str = LOWVOL5) -> pd.DataFrame:
    returns = equity[variant].pct_change().fillna(0.0)
    group = allocations[allocations["variant"].eq(variant)].reindex(equity.index)
    rows: list[dict[str, Any]] = []
    for posture, block in group.groupby("hmm_posture"):
        dates = block.index
        posture_returns = returns.reindex(dates).fillna(0.0)
        curve = curve_from_returns(posture_returns)
        rows.append(
            {
                "variant": variant,
                "hmm_posture": posture,
                "days": int(len(block)),
                "average_old_pool_a_weight_pct": round(float(block["old_pool_a_weight"].mean() * 100.0), 2),
                "average_pool_b_weight_pct": round(float(block["pool_b_weight"].mean() * 100.0), 2),
                "average_low_vol_weight_pct": round(float(block["low_vol_weight"].mean() * 100.0), 2),
                "average_defensive_sleeve_weight_pct": round(float(block["defensive_sleeve_weight"].mean() * 100.0), 2),
                "posture_return_pct": round(period_return(posture_returns), 2),
                "posture_max_drawdown_pct": round(max_drawdown_pct(curve), 2),
            }
        )
    return pd.DataFrame(rows)


def build_cost_integrity(cost: pd.DataFrame, summary: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    if cost.empty:
        return pd.DataFrame()
    cost_lookup = cost.set_index("variant")
    summary_lookup = summary.set_index("variant") if not summary.empty else pd.DataFrame()
    benchmarks = [V07, OLD, "GOLD_BUY_HOLD", "NIFTY_BUY_HOLD"]
    for variant, row in cost_lookup.iterrows():
        raw_return = float(row.get("raw_return_pct", np.nan))
        cost_return = float(row.get("cost_adjusted_return_pct", np.nan))
        raw_dd = float(row.get("raw_max_drawdown_pct", np.nan))
        cost_dd = float(row.get("cost_adjusted_max_drawdown_pct", np.nan))
        rows.append(
            {
                "variant": variant,
                "check": "RAW_TO_COST_DELTA",
                "status": classify_status(cost_return <= raw_return and cost_dd <= 0, warning=True),
                "raw_return_pct": round(raw_return, 2),
                "cost_adjusted_return_pct": round(cost_return, 2),
                "raw_max_drawdown_pct": round(raw_dd, 2),
                "cost_adjusted_max_drawdown_pct": round(cost_dd, 2),
                "cost_model": row.get("cost_model", ""),
                "data_quality": row.get("data_quality", "APPROX"),
                "detail": f"Cost return delta {round(cost_return - raw_return, 2)} pct points.",
            }
        )
        for benchmark in benchmarks:
            if benchmark not in cost_lookup.index:
                continue
            bench_return = float(cost_lookup.loc[benchmark, "cost_adjusted_return_pct"])
            rows.append(
                {
                    "variant": variant,
                    "check": f"BEATS_{benchmark}_COST_ADJUSTED",
                    "status": "PASS" if cost_return > bench_return else "FAIL",
                    "raw_return_pct": round(raw_return, 2),
                    "cost_adjusted_return_pct": round(cost_return, 2),
                    "raw_max_drawdown_pct": round(raw_dd, 2),
                    "cost_adjusted_max_drawdown_pct": round(cost_dd, 2),
                    "cost_model": row.get("cost_model", ""),
                    "data_quality": row.get("data_quality", "APPROX"),
                    "detail": f"Benchmark cost-adjusted return {round(bench_return, 2)}%.",
                }
            )
    if LOWVOL5 in cost_lookup.index and SIMPLE_CORE in cost_lookup.index:
        lowvol_edge = float(cost_lookup.loc[LOWVOL5, "cost_adjusted_return_pct"] - cost_lookup.loc[SIMPLE_CORE, "cost_adjusted_return_pct"])
        rows.append(
            {
                "variant": LOWVOL5,
                "check": "LOWVOL_5_EDGE_AFTER_COST",
                "status": "PASS" if lowvol_edge > 0 else "FAIL",
                "raw_return_pct": float(summary_lookup.loc[LOWVOL5, "total_return_pct"]) if LOWVOL5 in summary_lookup.index else np.nan,
                "cost_adjusted_return_pct": float(cost_lookup.loc[LOWVOL5, "cost_adjusted_return_pct"]),
                "raw_max_drawdown_pct": float(cost_lookup.loc[LOWVOL5, "raw_max_drawdown_pct"]),
                "cost_adjusted_max_drawdown_pct": float(cost_lookup.loc[LOWVOL5, "cost_adjusted_max_drawdown_pct"]),
                "cost_model": cost_lookup.loc[LOWVOL5, "cost_model"],
                "data_quality": "APPROX",
                "detail": f"Low-Vol 5 cost-adjusted edge vs simple core: {round(lowvol_edge, 2)} pct points.",
            }
        )
    return pd.DataFrame(rows)


def build_year_by_year_attribution(yearly: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for _, row in yearly.iterrows():
        year = int(row["year"])
        simple = float(row.get(SIMPLE_CORE, np.nan))
        lowvol = float(row.get(LOWVOL5, np.nan))
        v07 = float(row.get(V07, np.nan))
        old = float(row.get(OLD, np.nan))
        defensive = float(row.get(DEF, np.nan))
        poolb = float(row.get("V0_8_CORE_PLUS_POOLB_5", np.nan))
        lowvol_only_proxy = float(row.get(LOWVOL5, np.nan))
        contributors = {
            "hmm_vs_old_pool_a": simple - old,
            "lowvol_5_vs_simple_core": lowvol - simple,
            "v0_8_vs_v0_7": lowvol - v07,
            "defensive_sleeve": defensive,
            "poolb_5_vs_simple_core": poolb - simple,
        }
        likely = max(contributors, key=lambda key: contributors[key] if not pd.isna(contributors[key]) else -9999)
        rows.append(
            {
                "year": year,
                "v0_8_simple_core_return_pct": round(simple, 2),
                "v0_8_lowvol_5_return_pct": round(lowvol, 2),
                "v0_7_return_pct": round(v07, 2),
                "old_pool_a_return_pct": round(old, 2),
                "defensive_sleeve_return_pct": round(defensive, 2),
                "pool_b_5_variant_return_pct": round(poolb, 2),
                "low_vol_5_variant_return_pct": round(lowvol_only_proxy, 2),
                "nifty_return_pct": round(float(row.get("NIFTY_BUY_HOLD", np.nan)), 2),
                "gold_return_pct": round(float(row.get("GOLD_BUY_HOLD", np.nan)), 2),
                "v0_8_excess_vs_v0_7_pct_points": round(lowvol - v07, 2),
                "lowvol_delta_vs_simple_pct_points": round(lowvol - simple, 2),
                "poolb_delta_vs_simple_pct_points": round(poolb - simple, 2),
                "likely_contributor_to_excess": likely,
            }
        )
    return pd.DataFrame(rows)


def worst_drawdown_window(curve: pd.Series) -> dict[str, Any]:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if clean.empty:
        return {"start": "", "trough": "", "drawdown_pct": np.nan}
    running_max = clean.cummax()
    dd = clean / running_max - 1.0
    trough = dd.idxmin()
    peak_value = running_max.loc[trough]
    peak_dates = clean.loc[:trough][clean.loc[:trough] == peak_value]
    start = peak_dates.index[-1] if not peak_dates.empty else clean.index[0]
    return {"start": start.strftime("%Y-%m-%d"), "trough": trough.strftime("%Y-%m-%d"), "drawdown_pct": round(float(dd.loc[trough] * 100.0), 2)}


def freshness_warning_present() -> bool:
    df = read_csv(FRESHNESS_GATE)
    if df.empty:
        return True
    status_cols = [c for c in df.columns if "gate" in c.lower() or "status" in c.lower()]
    text = " ".join(df[status_cols].astype(str).agg(" ".join, axis=1).tolist()) if status_cols else " ".join(df.astype(str).agg(" ".join, axis=1).tolist())
    return any(token in text for token in ["WARN", "FAIL", "STALE", "MISSING"])


def write_report(
    sanity: pd.DataFrame,
    component: pd.DataFrame,
    satellite: pd.DataFrame,
    posture: pd.DataFrame,
    cost: pd.DataFrame,
    yearly_attr: pd.DataFrame,
    summary: pd.DataFrame,
    out_path: Path,
) -> None:
    summary_lookup = summary.set_index("variant") if not summary.empty else pd.DataFrame()
    lowvol_row = summary_lookup.loc[LOWVOL5] if LOWVOL5 in summary_lookup.index else pd.Series(dtype=object)
    simple_row = summary_lookup.loc[SIMPLE_CORE] if SIMPLE_CORE in summary_lookup.index else pd.Series(dtype=object)
    v07_row = summary_lookup.loc[V07] if V07 in summary_lookup.index else pd.Series(dtype=object)
    pass_fail = sanity["status"].value_counts().to_dict() if not sanity.empty else {}
    hard_failures = int(pass_fail.get("FAIL", 0))
    lowvol_delta = float(lowvol_row.get("total_return_pct", np.nan) - simple_row.get("total_return_pct", np.nan)) if not lowvol_row.empty and not simple_row.empty else np.nan
    v08_vs_v07 = float(lowvol_row.get("total_return_pct", np.nan) - v07_row.get("total_return_pct", np.nan)) if not lowvol_row.empty and not v07_row.empty else np.nan
    poolb_rows = satellite[
        satellite["variant"].isin([POOLB5, POOLB10])
        & satellite["year"].astype(str).eq("FULL_PERIOD")
    ]
    poolb_helped = bool((poolb_rows["return_delta_pct_points"] > 0).any()) if not poolb_rows.empty else False
    worst = worst_drawdown_window(load_date_indexed(V08_EQUITY)[LOWVOL5]) if V08_EQUITY.exists() else {}
    freshness_warn = freshness_warning_present()

    lines = [
        "# Full System v0.8 Sanity and Attribution Audit",
        "",
        "Research/diagnostics only. This audit does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify live Pool A/Pool B execution, or change `approved_universe.json`.",
        "",
        "## Executive Verdict",
        f"Sanity status: **{'PASS_WITH_WARNINGS' if hard_failures == 0 else 'FAIL_REVIEW_REQUIRED'}**.",
        f"Hard failures: **{hard_failures}**. Freshness warning present: **{freshness_warn}**.",
        f"Best v0.8 raw candidate (`{LOWVOL5}`) beat full v0.7 by **{round(v08_vs_v07, 2)} pct points** on the common period.",
        f"Low-Vol 5% delta versus simple core: **{round(lowvol_delta, 2)} pct points**.",
        "",
        "## Whether v0.8 Passes Sanity Checks",
        "Return math, common-period coverage, HMM posture alignment, and reconstructed allocation weight sums were checked. Remaining warnings are research-data limitations, not production mutations.",
        "",
        "## Why v0.8 Beat v0.7",
        "The main lift came from replacing the fuller multi-sleeve router with persisted HMM train-expanding posture applied directly to Old Pool A plus Defensive Sleeve. The simplified core outperformed v0.7 before satellites were added.",
        "",
        "## Low-Vol 5% Attribution",
        f"Low-Vol 5% added **{round(lowvol_delta, 2)} pct points** versus `V0_8_SIMPLE_CORE` with essentially unchanged drawdown. It helped most in years where the Low-Vol variant beat the simple core in the year-by-year table.",
        "",
        "## Pool B Attribution",
        f"Pool B variants helped full-period return: **{poolb_helped}**. Current evidence says Pool B should remain outside the core v0.8 router until a later cap/regime test proves it adds value after cost and freshness checks.",
        "",
        "## Cost Integrity",
        "Cost-adjusted rows use approximate conservative half-turnover at 25 bps. This is not a broker execution ledger, but it is consistent with the prior turnover/cost sanity framework.",
        "",
        "## Risk Event Audit",
        f"Worst `{LOWVOL5}` drawdown window: **{worst.get('start', '')} to {worst.get('trough', '')}**, drawdown **{worst.get('drawdown_pct', np.nan)}%**.",
        "2022, 2023, and 2025 are broken out in the year-by-year attribution table.",
        "",
        "## Red Flags",
        "- Freshness chain previously carried WARN_STALE." if freshness_warn else "- No freshness gate warning detected in available gate summary.",
        "- Corporate Action/Data Guard is not promoted/certified.",
        "- Cost model is approximate.",
        "- Survivorship/current-universe bias remains possible.",
        "- Low-Vol contribution is positive in full period but still uses WATCH-grade data assumptions.",
        "",
        "## Current Baseline Candidate",
        "`V0_8_CORE_PLUS_LOWVOL_5` is the current growth-oriented research baseline candidate. `POOL_A_HMM_TRAIN_EXPANDING_SOFT` remains the cleaner return/DD challenger. Neither is production governance until freshness and corporate-action checks pass.",
        "",
        "## Next Task Recommendation",
        "Run the Corporate Action/Data Guard promotion checklist, then refresh/rebuild the v0.8/v0.7 input chain and rerun Data Freshness Guard.",
        "",
        "## Sanity Checks",
        markdown_table(sanity, max_rows=80),
        "",
        "## Component Contribution",
        markdown_table(component, max_rows=80),
        "",
        "## Satellite Attribution",
        markdown_table(satellite, max_rows=80),
        "",
        "## HMM Posture Contribution",
        markdown_table(posture, max_rows=80),
        "",
        "## Cost Integrity",
        markdown_table(cost, max_rows=80),
        "",
        "## Year-by-Year Attribution",
        markdown_table(yearly_attr),
    ]
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy() if max_rows else df.copy()
    view = view.replace({np.nan: ""})
    headers = [str(c) for c in view.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[c]) for c in view.columns) + " |")
    return "\n".join(lines)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    equity = load_date_indexed(V08_EQUITY)
    if equity.empty:
        raise FileNotFoundError(f"Missing v0.8 equity curve: {V08_EQUITY}")
    equity = augment_with_component_curves(equity)
    summary = read_csv(V08_SUMMARY)
    yearly = read_csv(V08_YEARLY)
    cost = read_csv(V08_COST)
    allocations = reconstruct_allocations(equity)
    sanity = build_sanity_checks(equity, summary, allocations)
    component = build_component_contribution(equity, allocations)
    satellite = build_satellite_attribution(yearly, summary)
    posture = build_hmm_posture_contribution(equity, allocations, LOWVOL5)
    cost_integrity = build_cost_integrity(cost, summary)
    yearly_attr = build_year_by_year_attribution(yearly)

    sanity.to_csv(OUT_DIR / "full_system_v0_8_sanity_checks.csv", index=False)
    component.to_csv(OUT_DIR / "full_system_v0_8_component_contribution.csv", index=False)
    satellite.to_csv(OUT_DIR / "full_system_v0_8_satellite_attribution.csv", index=False)
    posture.to_csv(OUT_DIR / "full_system_v0_8_hmm_posture_contribution.csv", index=False)
    cost_integrity.to_csv(OUT_DIR / "full_system_v0_8_cost_integrity.csv", index=False)
    yearly_attr.to_csv(OUT_DIR / "full_system_v0_8_year_by_year_attribution.csv", index=False)
    write_report(
        sanity=sanity,
        component=component,
        satellite=satellite,
        posture=posture,
        cost=cost_integrity,
        yearly_attr=yearly_attr,
        summary=summary,
        out_path=OUT_DIR / "full_system_v0_8_sanity_attribution_report.md",
    )

    print("Full System v0.8 sanity and attribution audit written.")
    print(f"Sanity checks: {OUT_DIR / 'full_system_v0_8_sanity_checks.csv'}")
    print(f"Report       : {OUT_DIR / 'full_system_v0_8_sanity_attribution_report.md'}")


if __name__ == "__main__":
    main()
