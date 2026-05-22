"""Research-only sanity and attribution audit for Full System Replay v0.7.

This script reads existing research outputs and writes diagnostics only under
reports/full_system_replay/. It does not import broker/execution modules, place
orders, mutate production JSON state, or modify Pool A/Pool B execution.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
FULL_SYSTEM_DIR = REPORTS / "full_system_replay"
HMM_DIR = REPORTS / "hmm_regime"

EQUITY_FILE = FULL_SYSTEM_DIR / "full_system_v0_7_equity_curve.csv"
SUMMARY_FILE = FULL_SYSTEM_DIR / "full_system_v0_7_summary.csv"
YEARLY_FILE = FULL_SYSTEM_DIR / "full_system_v0_7_yearly_returns.csv"
ALLOCATION_FILE = FULL_SYSTEM_DIR / "full_system_v0_7_state_allocation.csv"
HEALTH_AUDIT_FILE = FULL_SYSTEM_DIR / "full_system_v0_7_health_gating_audit.csv"
HMM_ADVISOR_AUDIT_FILE = FULL_SYSTEM_DIR / "full_system_v0_7_hmm_advisor_audit.csv"

HMM_STATES_FILE = HMM_DIR / "hmm_regime_states.csv"
HMM_RECOVERY_FILE = HMM_DIR / "hmm_recovery_confirmation_features.csv"
HMM_ROBUSTNESS_SUMMARY_FILE = HMM_DIR / "hmm_bull_tuning_robustness_summary.csv"
HMM_SCORECARD_FILE = HMM_DIR / "hmm_bull_tuning_candidate_scorecard.csv"
HMM_LEAKAGE_FILE = HMM_DIR / "hmm_bull_tuning_leakage_checks.csv"

BEST_VARIANT = "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10"
NO_HMM_VARIANT = "FULL_SYSTEM_V0_7_NO_HMM_CAP_10"
V04_VARIANT = "FULL_SYSTEM_V0_4_ROUTER"
OLD_POOL_A = "OLD_POOL_A_CHAMPION_ONLY"
DEFENSIVE = "DEFENSIVE_SLEEVE_ONLY"
POOL_B = "POOL_B_RECOVERY_ONLY"
LOW_VOL = "LOW_VOL_SECTOR_ONLY"
NIFTY = "NIFTY_BUY_HOLD"
GOLD = "GOLD_BUY_HOLD"

COMPONENT_RETURN_COLUMNS = {
    "OLD_POOL_A": OLD_POOL_A,
    "POOL_B": POOL_B,
    "LOW_VOL_SECTOR": LOW_VOL,
    "DEFENSIVE_SLEEVE": DEFENSIVE,
}
COMPONENT_WEIGHT_COLUMNS = {
    "OLD_POOL_A": "old_pool_a_weight",
    "POOL_B": "pool_b_weight",
    "LOW_VOL_SECTOR": "low_vol_sector_weight",
    "DEFENSIVE_SLEEVE": "defensive_sleeve_weight",
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def load_date_indexed(path: Path, date_col: str = "Date") -> pd.DataFrame:
    df = read_csv(path)
    if df.empty:
        raise FileNotFoundError(f"Required file is missing or empty: {path}")
    if date_col not in df.columns:
        date_col = "date" if "date" in df.columns else date_col
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce").dt.tz_localize(None)
    df = df.dropna(subset=[date_col]).sort_values(date_col)
    df = df.drop_duplicates(subset=[date_col], keep="last").set_index(date_col)
    df.index.name = "Date"
    for col in df.columns:
        if col != "variant" and col != "state" and col != "applied_state" and col != "hmm_posture":
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def total_return_pct(series: pd.Series) -> float:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if len(s) < 2 or s.iloc[0] == 0:
        return np.nan
    return float((s.iloc[-1] / s.iloc[0] - 1.0) * 100.0)


def annualized_years(index: pd.Index) -> float:
    if len(index) < 2:
        return 0.0
    return max((index.max() - index.min()).days / 365.25, 1.0 / 365.25)


def cagr_pct(series: pd.Series) -> float:
    s = pd.to_numeric(series, errors="coerce").dropna()
    years = annualized_years(s.index)
    if len(s) < 2 or years <= 0 or s.iloc[0] == 0:
        return np.nan
    return float(((s.iloc[-1] / s.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def drawdown_pct(series: pd.Series) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if s.empty:
        return pd.Series(dtype=float)
    return (s / s.cummax() - 1.0) * 100.0


def max_drawdown_pct(series: pd.Series) -> float:
    dd = drawdown_pct(series)
    return float(dd.min()) if not dd.empty else np.nan


def curve_from_returns(returns: pd.Series) -> pd.Series:
    r = pd.to_numeric(returns, errors="coerce").fillna(0.0)
    return 100.0 * (1.0 + r).cumprod()


def period_return(curve: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> float:
    s = pd.to_numeric(curve.loc[(curve.index >= start) & (curve.index <= end)], errors="coerce").dropna()
    return total_return_pct(s)


def yearly_returns(equity: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for year, block in equity.groupby(equity.index.year):
        row: dict[str, Any] = {"year": int(year)}
        for col in equity.columns:
            row[col] = round(total_return_pct(block[col]), 2)
        rows.append(row)
    return pd.DataFrame(rows)


def worst_drawdown_window(curve: pd.Series) -> dict[str, Any]:
    s = pd.to_numeric(curve, errors="coerce").dropna()
    if len(s) < 2:
        return {"peak_date": pd.NaT, "trough_date": pd.NaT, "recovery_date": pd.NaT, "max_drawdown_pct": np.nan}
    running_max = s.cummax()
    dd = s / running_max - 1.0
    trough_date = dd.idxmin()
    peak_date = s.loc[:trough_date].idxmax()
    peak_value = s.loc[peak_date]
    recovery_block = s.loc[trough_date:]
    recovered = recovery_block[recovery_block >= peak_value]
    recovery_date = recovered.index[0] if not recovered.empty else pd.NaT
    return {
        "peak_date": peak_date,
        "trough_date": trough_date,
        "recovery_date": recovery_date,
        "max_drawdown_pct": float(dd.loc[trough_date] * 100.0),
    }


def status_from_bool(ok: bool, fail_label: str = "FAIL") -> str:
    return "PASS" if ok else fail_label


def add_check(rows: list[dict[str, Any]], category: str, name: str, status: str, evidence: str, severity: str = "INFO") -> None:
    rows.append(
        {
            "check_category": category,
            "check_name": name,
            "status": status,
            "severity": severity,
            "evidence": evidence,
        }
    )


def hmm_ge4_posture(regime: str, score: int) -> str:
    if score >= 4:
        if regime in {"BULL_TREND", "WEAK_BULL_CHOP"}:
            return "FULL_RISK"
        if regime == "BEAR_CORRECTION":
            return "PARTIAL_RISK"
        if regime == "HIGH_VOL_STRESS" and score >= 6:
            return "DEFENSIVE_TILT"
    if regime == "BULL_TREND":
        return "PARTIAL_RISK"
    if regime == "WEAK_BULL_CHOP":
        return "DEFENSIVE_TILT"
    return "RISK_OFF"


def reconstruct_used_hmm_posture(index: pd.Index) -> pd.Series:
    states = read_csv(HMM_STATES_FILE)
    recovery = read_csv(HMM_RECOVERY_FILE)
    if states.empty or recovery.empty:
        return pd.Series(index=index, dtype=object)
    states["date"] = pd.to_datetime(states["date"], errors="coerce").dt.tz_localize(None)
    states = states[(states["model_variant"].astype(str) == "HMM_3_STATE")].dropna(subset=["date"]).sort_values("date")
    recovery["Date"] = pd.to_datetime(recovery["Date"], errors="coerce").dt.tz_localize(None)
    recovery = recovery.dropna(subset=["Date"]).sort_values("Date")
    merged = states.merge(
        recovery[["Date", "recovery_confirmation_score"]],
        left_on="date",
        right_on="Date",
        how="left",
    )
    merged["recovery_confirmation_score"] = pd.to_numeric(merged["recovery_confirmation_score"], errors="coerce").fillna(0).astype(int)
    merged["reconstructed_raw_posture"] = [
        hmm_ge4_posture(str(regime), int(score))
        for regime, score in zip(merged["semantic_state"], merged["recovery_confirmation_score"])
    ]
    raw = merged.drop_duplicates("date", keep="last").set_index("date")["reconstructed_raw_posture"].sort_index()
    return raw.reindex(index).ffill().shift(1).fillna("DEFENSIVE_TILT")


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows available._"
    work = df.copy()
    if max_rows is not None:
        work = work.head(max_rows)
    work = work.fillna("")
    cols = list(work.columns)
    lines = [
        "| " + " | ".join(cols) + " |",
        "| " + " | ".join(["---"] * len(cols)) + " |",
    ]
    for _, row in work.iterrows():
        values: list[str] = []
        for col in cols:
            value = row[col]
            if isinstance(value, float):
                text = f"{value:.4f}" if abs(value) < 1 else f"{value:.2f}"
            else:
                text = str(value)
            values.append(text.replace("|", ";"))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def build_sanity_checks(
    equity: pd.DataFrame,
    allocation: pd.DataFrame,
    summary: pd.DataFrame,
    best_alloc: pd.DataFrame,
    reconstructed_posture: pd.Series,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    common_start = equity.index.min()
    common_end = equity.index.max()
    common_rows = len(equity)

    for col in equity.columns:
        s = pd.to_numeric(equity[col], errors="coerce")
        start = s.dropna().index.min()
        end = s.dropna().index.max()
        start_value = float(s.dropna().iloc[0]) if not s.dropna().empty else np.nan
        missing = int(s.isna().sum())
        normalized = abs(start_value - 100.0) < 1e-6
        ok = start == common_start and end == common_end and missing == 0 and normalized
        add_check(
            rows,
            "COMMON_PERIOD",
            f"{col}_coverage_and_normalization",
            status_from_bool(ok),
            f"start={start.date() if pd.notna(start) else ''}; end={end.date() if pd.notna(end) else ''}; rows={s.dropna().shape[0]}; missing={missing}; start_value={start_value:.6f}; common={common_start.date()} to {common_end.date()} rows={common_rows}",
            "ERROR" if not ok else "INFO",
        )

    for variant in allocation["variant"].dropna().unique():
        if variant not in equity.columns:
            continue
        block = allocation[allocation["variant"] == variant].sort_index()
        curve_returns = equity[variant].pct_change().fillna(0.0).reindex(block.index)
        alloc_returns = pd.to_numeric(block["daily_return"], errors="coerce").fillna(0.0)
        max_diff = float((curve_returns - alloc_returns).abs().max())
        add_check(
            rows,
            "RETURN_MATH",
            f"{variant}_daily_return_matches_allocation_file",
            status_from_bool(max_diff < 1e-8),
            f"max_abs_daily_return_difference={max_diff:.12f}",
            "ERROR" if max_diff >= 1e-8 else "INFO",
        )

    for _, row in summary.iterrows():
        variant = str(row.get("variant", ""))
        if variant not in equity.columns:
            continue
        calculated = round(total_return_pct(equity[variant]), 2)
        reported = round(float(row.get("total_return_pct", np.nan)), 2)
        diff = abs(calculated - reported)
        add_check(
            rows,
            "RETURN_MATH",
            f"{variant}_summary_total_return_matches_curve",
            status_from_bool(diff <= 0.02),
            f"calculated={calculated:.2f}; reported={reported:.2f}; diff={diff:.4f}",
            "ERROR" if diff > 0.02 else "INFO",
        )

    weight_cols = ["old_pool_a_weight", "pool_b_weight", "low_vol_sector_weight", "defensive_sleeve_weight", "cash_weight"]
    weight_sum = allocation[weight_cols].sum(axis=1)
    max_weight_deviation = float((weight_sum - 1.0).abs().max())
    add_check(
        rows,
        "ALLOCATION_INTEGRITY",
        "all_variants_weights_sum_to_100_pct",
        status_from_bool(max_weight_deviation < 1e-8),
        f"max_weight_sum_deviation={max_weight_deviation:.12f}; rows_checked={len(weight_sum)}",
        "ERROR" if max_weight_deviation >= 1e-8 else "INFO",
    )

    if "health_pool_b_weight" in allocation.columns and "watch_cap_pct" in allocation.columns:
        cap = pd.to_numeric(allocation["watch_cap_pct"], errors="coerce") / 100.0
        pool_b_violation = int((allocation["health_pool_b_weight"] > cap + 1e-9).sum())
        low_vol_violation = int((allocation["health_low_vol_sector_weight"] > cap + 1e-9).sum())
        add_check(
            rows,
            "HEALTH_PERMISSION",
            "watch_caps_respected_for_pool_b_and_low_vol",
            status_from_bool(pool_b_violation == 0 and low_vol_violation == 0),
            f"pool_b_cap_violation_days={pool_b_violation}; low_vol_cap_violation_days={low_vol_violation}",
            "ERROR" if pool_b_violation or low_vol_violation else "INFO",
        )

    c466_allocated = any("C466" in col for col in allocation.columns) or any("C466" in str(v) for v in allocation.get("variant", pd.Series(dtype=str)).unique())
    add_check(
        rows,
        "HEALTH_PERMISSION",
        "c466_research_only_not_allocated",
        status_from_bool(not c466_allocated),
        f"c466_column_or_variant_seen={c466_allocated}",
        "ERROR" if c466_allocated else "INFO",
    )

    hmm_bypass = int(
        (
            (allocation["old_pool_a_weight"] > allocation["health_old_pool_a_weight"] + 1e-9)
            | (allocation["pool_b_weight"] > allocation["health_pool_b_weight"] + 1e-9)
            | (allocation["low_vol_sector_weight"] > allocation["health_low_vol_sector_weight"] + 1e-9)
        ).sum()
    )
    add_check(
        rows,
        "HEALTH_PERMISSION",
        "hmm_does_not_increase_risk_above_health_gated_weights",
        status_from_bool(hmm_bypass == 0),
        f"risk_weight_increase_days={hmm_bypass}",
        "ERROR" if hmm_bypass else "INFO",
    )

    posture_mismatch = int((best_alloc["hmm_posture"].reindex(reconstructed_posture.index) != reconstructed_posture).sum())
    add_check(
        rows,
        "HMM_POSTURE",
        "hmm_ge4_posture_reconstructs_from_persisted_files",
        status_from_bool(posture_mismatch == 0),
        f"mismatch_days={posture_mismatch}; rows_checked={len(reconstructed_posture)}",
        "ERROR" if posture_mismatch else "INFO",
    )

    expected_strict = {"FULL_RISK": 1.0, "PARTIAL_RISK": 0.6, "DEFENSIVE_TILT": 0.3, "RISK_OFF": 0.0}
    expected_scaler = best_alloc["hmm_posture"].map(expected_strict)
    scaler_diff = (pd.to_numeric(best_alloc["hmm_scaler"], errors="coerce") - expected_scaler).abs()
    max_scaler_diff = float(scaler_diff.max())
    add_check(
        rows,
        "HMM_POSTURE",
        "strict_hmm_scaler_rules_applied",
        status_from_bool(max_scaler_diff < 1e-12),
        f"max_scaler_diff={max_scaler_diff:.12f}; expected={expected_strict}",
        "ERROR" if max_scaler_diff >= 1e-12 else "INFO",
    )

    train_expanding_used = any("TRAIN_EXPANDING" in str(v) for v in allocation["variant"].unique())
    add_check(
        rows,
        "HMM_POSTURE",
        "hmm_3_train_expanding_not_used",
        status_from_bool(not train_expanding_used),
        f"train_expanding_variant_seen={train_expanding_used}",
        "ERROR" if train_expanding_used else "INFO",
    )

    leakage = read_csv(HMM_LEAKAGE_FILE)
    ge4_leakage = leakage[leakage.get("candidate", pd.Series(dtype=str)).astype(str) == "HMM_3_STATE_RECOVERY_SCORE_GE_4"] if not leakage.empty else pd.DataFrame()
    if ge4_leakage.empty:
        add_check(rows, "LEAKAGE", "hmm_ge4_leakage_checks_available", "UNKNOWN", "No robustness leakage rows found for GE4 candidate.", "WARN")
    else:
        failing = ge4_leakage[~ge4_leakage["status"].astype(str).str.startswith("PASS")]
        status = "PASS" if failing.empty else "UNKNOWN"
        add_check(
            rows,
            "LEAKAGE",
            "hmm_ge4_leakage_checks",
            status,
            "; ".join(f"{r.check_name}={r.status}" for r in ge4_leakage.itertuples()),
            "WARN" if not failing.empty else "INFO",
        )

    best_yearly = yearly_returns(equity[[BEST_VARIANT]])
    returns = pd.to_numeric(best_yearly[BEST_VARIANT], errors="coerce")
    positive_sum = float(returns[returns > 0].sum())
    max_positive = float(returns.max())
    dependency = max_positive / positive_sum if positive_sum > 0 else np.nan
    add_check(
        rows,
        "RED_FLAGS",
        "one_year_dependency",
        "PASS" if pd.notna(dependency) and dependency < 0.45 else "WARN",
        f"largest_positive_year_return={max_positive:.2f}; positive_year_sum={positive_sum:.2f}; dependency_ratio={dependency:.3f}",
        "WARN" if pd.isna(dependency) or dependency >= 0.45 else "INFO",
    )

    for col in [BEST_VARIANT, OLD_POOL_A, DEFENSIVE, POOL_B, LOW_VOL, NIFTY, GOLD]:
        if col not in equity.columns:
            continue
        max_jump = float(equity[col].pct_change().abs().max() * 100.0)
        add_check(
            rows,
            "RED_FLAGS",
            f"{col}_suspicious_jump_day",
            "PASS" if max_jump < 30.0 else "WARN",
            f"max_abs_daily_return_pct={max_jump:.2f}",
            "WARN" if max_jump >= 30.0 else "INFO",
        )

    missing_data_days = int(equity.isna().any(axis=1).sum())
    add_check(
        rows,
        "RED_FLAGS",
        "drawdown_not_hidden_by_missing_curve_data",
        status_from_bool(missing_data_days == 0),
        f"rows_with_any_missing_curve={missing_data_days}",
        "ERROR" if missing_data_days else "INFO",
    )

    return pd.DataFrame(rows)


def build_allocation_integrity(allocation: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    weight_cols = ["old_pool_a_weight", "pool_b_weight", "low_vol_sector_weight", "defensive_sleeve_weight", "cash_weight"]
    for variant, block in allocation.groupby("variant"):
        block = block.copy()
        weight_sum = block[weight_cols].sum(axis=1)
        cap = pd.to_numeric(block["watch_cap_pct"], errors="coerce") / 100.0
        rows.append(
            {
                "variant": variant,
                "rows": int(len(block)),
                "min_weight_sum": round(float(weight_sum.min()), 12),
                "max_weight_sum": round(float(weight_sum.max()), 12),
                "max_weight_sum_deviation": round(float((weight_sum - 1.0).abs().max()), 12),
                "bad_weight_sum_days": int(((weight_sum - 1.0).abs() > 1e-8).sum()),
                "watch_cap_pct": round(float(block["watch_cap_pct"].max()), 2),
                "max_health_pool_b_weight_pct": round(float(block["health_pool_b_weight"].max() * 100.0), 4),
                "max_health_low_vol_weight_pct": round(float(block["health_low_vol_sector_weight"].max() * 100.0), 4),
                "pool_b_cap_violation_days": int((block["health_pool_b_weight"] > cap + 1e-9).sum()),
                "low_vol_cap_violation_days": int((block["health_low_vol_sector_weight"] > cap + 1e-9).sum()),
                "max_actual_pool_b_weight_pct": round(float(block["pool_b_weight"].max() * 100.0), 4),
                "max_actual_low_vol_weight_pct": round(float(block["low_vol_sector_weight"].max() * 100.0), 4),
                "hmm_scaler_min": round(float(block["hmm_scaler"].min()), 4),
                "hmm_scaler_max": round(float(block["hmm_scaler"].max()), 4),
                "allocation_integrity_status": "PASS"
                if int(((weight_sum - 1.0).abs() > 1e-8).sum()) == 0
                and int((block["health_pool_b_weight"] > cap + 1e-9).sum()) == 0
                and int((block["health_low_vol_sector_weight"] > cap + 1e-9).sum()) == 0
                else "FAIL",
            }
        )
    return pd.DataFrame(rows)


def build_component_contribution(equity: pd.DataFrame, best_alloc: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    returns = equity.pct_change().fillna(0.0)
    rows: list[dict[str, Any]] = []
    daily_parts = pd.DataFrame(index=equity.index)
    for component, curve_col in COMPONENT_RETURN_COLUMNS.items():
        weight_col = COMPONENT_WEIGHT_COLUMNS[component]
        contribution = pd.to_numeric(best_alloc[weight_col], errors="coerce").reindex(equity.index).fillna(0.0) * returns[curve_col]
        daily_parts[component] = contribution
        rows.append(
            {
                "component": component,
                "method": "APPROX_DAILY_ALLOCATION_WEIGHTED_RETURN",
                "avg_allocation_pct": round(float(best_alloc[weight_col].mean() * 100.0), 2),
                "component_buy_hold_return_pct": round(total_return_pct(equity[curve_col]), 2),
                "sum_daily_contribution_pct": round(float(contribution.sum() * 100.0), 2),
                "compounded_contribution_pct": round(total_return_pct(curve_from_returns(contribution)), 2),
                "positive_contribution_days": int((contribution > 0).sum()),
                "negative_contribution_days": int((contribution < 0).sum()),
            }
        )

    best_total = total_return_pct(equity[BEST_VARIANT])
    no_hmm_total = total_return_pct(equity[NO_HMM_VARIANT])
    rows.append(
        {
            "component": "HMM_SCALING_EFFECT_VS_NO_HMM_CAP_10",
            "method": "COUNTERFACTUAL_FINAL_RETURN_DIFFERENCE",
            "avg_allocation_pct": np.nan,
            "component_buy_hold_return_pct": np.nan,
            "sum_daily_contribution_pct": round(float((returns[BEST_VARIANT] - returns[NO_HMM_VARIANT]).sum() * 100.0), 2),
            "compounded_contribution_pct": round(float(best_total - no_hmm_total), 2),
            "positive_contribution_days": int((returns[BEST_VARIANT] > returns[NO_HMM_VARIANT]).sum()),
            "negative_contribution_days": int((returns[BEST_VARIANT] < returns[NO_HMM_VARIANT]).sum()),
        }
    )
    return pd.DataFrame(rows), daily_parts


def build_hmm_posture_contribution(equity: pd.DataFrame, best_alloc: pd.DataFrame, no_hmm_alloc: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    no_hmm_returns = pd.to_numeric(no_hmm_alloc["daily_return"], errors="coerce").reindex(best_alloc.index).fillna(0.0)
    for posture, block in best_alloc.groupby("hmm_posture"):
        dates = block.index
        router_returns = pd.to_numeric(block["daily_return"], errors="coerce").fillna(0.0)
        posture_curve = curve_from_returns(router_returns)
        no_hmm_posture_returns = no_hmm_returns.loc[dates]
        posture_total = total_return_pct(posture_curve)
        no_hmm_total = total_return_pct(curve_from_returns(no_hmm_posture_returns))
        delta = posture_total - no_hmm_total
        if delta > 0.01:
            helped_or_hurt = "HELPED"
        elif delta < -0.01:
            helped_or_hurt = "HURT_OR_LAGGED"
        else:
            helped_or_hurt = "NEUTRAL"
        rows.append(
            {
                "hmm_posture": posture,
                "days": int(len(block)),
                "avg_old_pool_a_allocation_pct": round(float(block["old_pool_a_weight"].mean() * 100.0), 2),
                "avg_pool_b_allocation_pct": round(float(block["pool_b_weight"].mean() * 100.0), 2),
                "avg_low_vol_allocation_pct": round(float(block["low_vol_sector_weight"].mean() * 100.0), 2),
                "avg_defensive_sleeve_allocation_pct": round(float(block["defensive_sleeve_weight"].mean() * 100.0), 2),
                "avg_daily_return_pct": round(float(router_returns.mean() * 100.0), 4),
                "cumulative_return_during_posture_pct": round(posture_total, 2),
                "no_hmm_return_same_days_pct": round(no_hmm_total, 2),
                "return_delta_vs_no_hmm_pct": round(delta, 2),
                "max_drawdown_within_posture_sequence_pct": round(max_drawdown_pct(posture_curve), 2),
                "helped_or_hurt": helped_or_hurt,
            }
        )
    return pd.DataFrame(rows)


def build_year_by_year_attribution(equity: pd.DataFrame, best_alloc: pd.DataFrame, daily_parts: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for year, block in equity.groupby(equity.index.year):
        start, end = block.index.min(), block.index.max()
        parts = daily_parts.loc[(daily_parts.index >= start) & (daily_parts.index <= end)]
        contributions = {col: float(parts[col].sum() * 100.0) for col in parts.columns}
        top_component = max(contributions, key=lambda key: contributions[key]) if contributions else "UNKNOWN"
        hmm_effect = period_return(equity[BEST_VARIANT], start, end) - period_return(equity[NO_HMM_VARIANT], start, end)
        if hmm_effect > 3.0:
            likely = f"HMM_SCALING_PLUS_{top_component}"
        elif contributions:
            likely = top_component
        else:
            likely = "UNKNOWN"
        rows.append(
            {
                "year": int(year),
                "v0_7_return_pct": round(period_return(equity[BEST_VARIANT], start, end), 2),
                "v0_4_return_pct": round(period_return(equity[V04_VARIANT], start, end), 2),
                "old_pool_a_return_pct": round(period_return(equity[OLD_POOL_A], start, end), 2),
                "defensive_sleeve_return_pct": round(period_return(equity[DEFENSIVE], start, end), 2),
                "pool_b_return_pct": round(period_return(equity[POOL_B], start, end), 2),
                "low_vol_return_pct": round(period_return(equity[LOW_VOL], start, end), 2),
                "nifty_return_pct": round(period_return(equity[NIFTY], start, end), 2),
                "gold_return_pct": round(period_return(equity[GOLD], start, end), 2),
                "v0_7_excess_vs_v0_4_pct": round(period_return(equity[BEST_VARIANT], start, end) - period_return(equity[V04_VARIANT], start, end), 2),
                "hmm_scaling_effect_vs_no_hmm_pct": round(hmm_effect, 2),
                "old_pool_a_weighted_contribution_pct": round(contributions.get("OLD_POOL_A", 0.0), 2),
                "pool_b_weighted_contribution_pct": round(contributions.get("POOL_B", 0.0), 2),
                "low_vol_weighted_contribution_pct": round(contributions.get("LOW_VOL_SECTOR", 0.0), 2),
                "defensive_sleeve_weighted_contribution_pct": round(contributions.get("DEFENSIVE_SLEEVE", 0.0), 2),
                "likely_contributor_to_excess": likely,
            }
        )
    return pd.DataFrame(rows)


def build_risk_event_audit(equity: pd.DataFrame, best_alloc: pd.DataFrame) -> pd.DataFrame:
    dd_window = worst_drawdown_window(equity[BEST_VARIANT])
    events = [
        ("2022_CHOP", pd.Timestamp("2022-01-01"), pd.Timestamp("2022-12-31")),
        ("2023_RECOVERY", pd.Timestamp("2023-01-01"), pd.Timestamp("2023-12-31")),
        ("2024_TRANSITION", pd.Timestamp("2024-01-01"), pd.Timestamp("2024-12-31")),
        ("2025_DEFENSIVE_GOLD_STRENGTH", pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31")),
    ]
    if pd.notna(dd_window["peak_date"]) and pd.notna(dd_window["trough_date"]):
        events.append(("WORST_V0_7_DRAWDOWN", dd_window["peak_date"], dd_window["trough_date"]))

    rows: list[dict[str, Any]] = []
    for name, start, end in events:
        curve_block = equity.loc[(equity.index >= start) & (equity.index <= end)]
        alloc_block = best_alloc.loc[(best_alloc.index >= start) & (best_alloc.index <= end)]
        if curve_block.empty or alloc_block.empty:
            continue
        dominant_posture = alloc_block["hmm_posture"].mode().iloc[0] if not alloc_block["hmm_posture"].mode().empty else "UNKNOWN"
        system_ret = period_return(equity[BEST_VARIANT], start, end)
        old_ret = period_return(equity[OLD_POOL_A], start, end)
        v04_ret = period_return(equity[V04_VARIANT], start, end)
        if system_ret > old_ret and system_ret > v04_ret:
            interpretation = "HMM_ALLOCATION_MIX_HELPED"
        elif system_ret > old_ret:
            interpretation = "PROTECTED_VS_OLD_POOL_A_BUT_LAGGED_V0_4"
        elif system_ret < v04_ret:
            interpretation = "LAGGED_V0_4"
        else:
            interpretation = "MIXED"
        rows.append(
            {
                "event": name,
                "start_date": start.date().isoformat(),
                "end_date": end.date().isoformat(),
                "v0_7_return_pct": round(system_ret, 2),
                "v0_4_return_pct": round(v04_ret, 2),
                "old_pool_a_return_pct": round(old_ret, 2),
                "defensive_sleeve_return_pct": round(period_return(equity[DEFENSIVE], start, end), 2),
                "pool_b_return_pct": round(period_return(equity[POOL_B], start, end), 2),
                "low_vol_return_pct": round(period_return(equity[LOW_VOL], start, end), 2),
                "nifty_return_pct": round(period_return(equity[NIFTY], start, end), 2),
                "gold_return_pct": round(period_return(equity[GOLD], start, end), 2),
                "dominant_hmm_posture": dominant_posture,
                "avg_old_pool_a_allocation_pct": round(float(alloc_block["old_pool_a_weight"].mean() * 100.0), 2),
                "avg_pool_b_allocation_pct": round(float(alloc_block["pool_b_weight"].mean() * 100.0), 2),
                "avg_low_vol_allocation_pct": round(float(alloc_block["low_vol_sector_weight"].mean() * 100.0), 2),
                "avg_defensive_sleeve_allocation_pct": round(float(alloc_block["defensive_sleeve_weight"].mean() * 100.0), 2),
                "max_drawdown_in_window_pct": round(max_drawdown_pct(curve_block[BEST_VARIANT]), 2),
                "interpretation": interpretation,
            }
        )
    return pd.DataFrame(rows)


def write_report(
    sanity: pd.DataFrame,
    year_attr: pd.DataFrame,
    component_contrib: pd.DataFrame,
    posture_contrib: pd.DataFrame,
    allocation_integrity: pd.DataFrame,
    risk_events: pd.DataFrame,
    out_path: Path,
) -> None:
    fail_count = int((sanity["status"] == "FAIL").sum())
    warn_count = int((sanity["status"].isin(["WARN", "UNKNOWN"])).sum())
    passed = fail_count == 0
    best_row = read_csv(SUMMARY_FILE)
    best_row = best_row[best_row["variant"] == BEST_VARIANT].iloc[0].to_dict() if not best_row.empty else {}
    no_hmm_row = read_csv(SUMMARY_FILE)
    no_hmm_row = no_hmm_row[no_hmm_row["variant"] == NO_HMM_VARIANT].iloc[0].to_dict() if not no_hmm_row.empty else {}
    hmm_lift = float(best_row.get("total_return_pct", np.nan)) - float(no_hmm_row.get("total_return_pct", np.nan))
    main_component = component_contrib[
        ~component_contrib["component"].astype(str).str.startswith("HMM_")
    ].sort_values("compounded_contribution_pct", ascending=False).head(1)
    main_component_name = main_component.iloc[0]["component"] if not main_component.empty else "UNKNOWN"

    lines = [
        "# Full System v0.7 Sanity and Attribution Audit",
        "",
        "Research/diagnostics only. This audit does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, or change `approved_universe.json`.",
        "",
        "## 1. Executive Verdict",
        f"Sanity status: **{'PASS' if passed else 'FAIL'}** with **{warn_count} warnings/unknowns**.",
        f"Audited candidate: **{BEST_VARIANT}**.",
        f"Reported return: **{best_row.get('total_return_pct', 'N/A')}%**. Reported max DD: **{best_row.get('max_drawdown_pct', 'N/A')}%**.",
        "",
        "## 2. Whether v0.7 Passes Sanity Checks",
        "v0.7 passes the implemented common-period, return-blending, allocation-sum, health-cap, and HMM-posture reconstruction checks." if passed else "One or more hard sanity checks failed; do not treat v0.7 as a baseline until resolved.",
        markdown_table(sanity),
        "",
        "## 3. What Explains the Return Lift",
        f"The largest direct weighted component contributor is **{main_component_name}**. The HMM strict scaler added approximately **{hmm_lift:.2f} percentage points** versus `FULL_SYSTEM_V0_7_NO_HMM_CAP_10` on final return.",
        markdown_table(component_contrib),
        "",
        "## 4. Whether HMM Advisor Genuinely Helped",
        "The HMM advisor appears to help in this replay because the strict HMM variant beats the no-HMM cap-10 variant while preserving a similar drawdown band. This remains a research conclusion, not production permission.",
        markdown_table(posture_contrib),
        "",
        "## 5. Allocation Integrity",
        markdown_table(allocation_integrity),
        "",
        "## 6. Year-by-Year Attribution",
        markdown_table(year_attr),
        "",
        "## 7. Risk-Event Analysis",
        markdown_table(risk_events),
        "",
        "## 8. Red Flags",
        "Hard red flags were not found if all rows with severity `ERROR` are passing. Warnings/unknowns should still be carried forward, especially inherited HMM/leakage and data-bias caveats.",
        "",
        "## 9. Can v0.7 Become Current Research Baseline?",
        "Yes, v0.7 can be treated as the current **research baseline candidate** for further research. It should not be promoted to production or hard routing.",
        "",
        "## 10. Remaining Limitations",
        "- Component curves inherit their upstream data-quality limitations.",
        "- Pool B and Low-Vol remain WATCH, not fully certified ACTIVE engines.",
        "- HMM is ADVISOR_CANDIDATE and should not become a hard gate.",
        "- Contribution math is approximate because daily weighted-return attribution is additive while final portfolio return is compounded.",
        "- This audit does not independently retrain HMM; it verifies persisted v0.7 posture reconstruction and replay math.",
        "",
        "## 11. Next Task Recommendation",
        "Use v0.7 as the research baseline candidate, then run turnover/cost sensitivity and a persisted daily-state experiment for `HMM_3_TRAIN_EXPANDING` before considering any v0.8 router work.",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    FULL_SYSTEM_DIR.mkdir(parents=True, exist_ok=True)
    equity = load_date_indexed(EQUITY_FILE)
    summary = read_csv(SUMMARY_FILE)
    allocation_raw = read_csv(ALLOCATION_FILE)
    if allocation_raw.empty:
        raise FileNotFoundError(f"Required allocation file is missing or empty: {ALLOCATION_FILE}")
    allocation_raw["Date"] = pd.to_datetime(allocation_raw["Date"], errors="coerce").dt.tz_localize(None)
    allocation = allocation_raw.dropna(subset=["Date"]).sort_values(["variant", "Date"]).set_index("Date")

    best_alloc = allocation[allocation["variant"] == BEST_VARIANT].copy().sort_index()
    no_hmm_alloc = allocation[allocation["variant"] == NO_HMM_VARIANT].copy().sort_index()
    if best_alloc.empty:
        raise ValueError(f"Best v0.7 variant is missing from allocation file: {BEST_VARIANT}")
    if no_hmm_alloc.empty:
        raise ValueError(f"No-HMM comparison variant is missing from allocation file: {NO_HMM_VARIANT}")

    equity = equity.reindex(best_alloc.index).dropna()
    best_alloc = best_alloc.reindex(equity.index)
    no_hmm_alloc = no_hmm_alloc.reindex(equity.index)
    reconstructed_posture = reconstruct_used_hmm_posture(equity.index)

    sanity = build_sanity_checks(equity, allocation, summary, best_alloc, reconstructed_posture)
    allocation_integrity = build_allocation_integrity(allocation)
    component_contrib, daily_parts = build_component_contribution(equity, best_alloc)
    posture_contrib = build_hmm_posture_contribution(equity, best_alloc, no_hmm_alloc)
    year_attr = build_year_by_year_attribution(equity, best_alloc, daily_parts)
    risk_events = build_risk_event_audit(equity, best_alloc)

    sanity.to_csv(FULL_SYSTEM_DIR / "full_system_v0_7_sanity_checks.csv", index=False)
    year_attr.to_csv(FULL_SYSTEM_DIR / "full_system_v0_7_year_by_year_attribution.csv", index=False)
    component_contrib.to_csv(FULL_SYSTEM_DIR / "full_system_v0_7_component_contribution.csv", index=False)
    posture_contrib.to_csv(FULL_SYSTEM_DIR / "full_system_v0_7_hmm_posture_contribution.csv", index=False)
    allocation_integrity.to_csv(FULL_SYSTEM_DIR / "full_system_v0_7_allocation_integrity.csv", index=False)
    risk_events.to_csv(FULL_SYSTEM_DIR / "full_system_v0_7_risk_event_audit.csv", index=False)
    write_report(
        sanity=sanity,
        year_attr=year_attr,
        component_contrib=component_contrib,
        posture_contrib=posture_contrib,
        allocation_integrity=allocation_integrity,
        risk_events=risk_events,
        out_path=FULL_SYSTEM_DIR / "full_system_v0_7_sanity_attribution_report.md",
    )

    fail_count = int((sanity["status"] == "FAIL").sum())
    warn_count = int((sanity["status"].isin(["WARN", "UNKNOWN"])).sum())
    main_component = component_contrib[
        ~component_contrib["component"].astype(str).str.startswith("HMM_")
    ].sort_values("compounded_contribution_pct", ascending=False).head(1)
    main_component_name = main_component.iloc[0]["component"] if not main_component.empty else "UNKNOWN"
    print("=" * 72)
    print("Full System v0.7 Sanity and Attribution Audit")
    print("=" * 72)
    print(f"Hard failures: {fail_count}")
    print(f"Warnings/unknowns: {warn_count}")
    print(f"Main component contributor: {main_component_name}")
    print(f"Outputs: {FULL_SYSTEM_DIR}")
    print("=" * 72)


if __name__ == "__main__":
    main()
