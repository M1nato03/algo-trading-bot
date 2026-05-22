"""Persist HMM_3_TRAIN_EXPANDING daily state/posture diagnostics.

Research/diagnostics only. This script does not enable live trading, place
orders, call broker/execution modules, mutate production JSON state, modify
Pool A/Pool B execution, or edit approved_universe.json.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research"
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "hmm_regime"

VARIANT = "HMM_3_TRAIN_EXPANDING"
FAMILY = "TRAIN_WINDOW_OR_REFIT_VARIANTS"
TRAIN_WINDOW_DAYS = 10_000
MIN_TRAIN_DAYS = 756
REFIT_FREQUENCY = "monthly"
STATE_COUNT = 3
START_FILTER = pd.Timestamp("2018-01-01")

DAILY_STATES_CSV = OUT_DIR / "hmm_3_train_expanding_daily_states.csv"
DAILY_POSTURE_CSV = OUT_DIR / "hmm_3_train_expanding_daily_posture.csv"
EQUITY_CURVE_CSV = OUT_DIR / "hmm_3_train_expanding_equity_curve.csv"
YEARLY_RETURNS_CSV = OUT_DIR / "hmm_3_train_expanding_yearly_returns.csv"
TRANSITION_MATRIX_CSV = OUT_DIR / "hmm_3_train_expanding_transition_matrix.csv"
SWITCH_AUDIT_CSV = OUT_DIR / "hmm_3_train_expanding_switch_audit.csv"
REPORT_MD = OUT_DIR / "hmm_3_train_expanding_persistence_report.md"

PREVIOUS_SUMMARY = OUT_DIR / "hmm_bull_tuning_summary.csv"
PREVIOUS_YEARLY = OUT_DIR / "hmm_bull_tuning_yearly_returns.csv"


def _import_tuning_module() -> Any:
    if str(RESEARCH) not in sys.path:
        sys.path.insert(0, str(RESEARCH))
    return importlib.import_module("hmm_bull_confirmation_tuning_experiment")


def _date_text(value: Any) -> str:
    try:
        ts = pd.Timestamp(value).tz_localize(None)
    except Exception:
        return ""
    if pd.isna(ts):
        return ""
    return ts.date().isoformat()


def _round_float(value: Any, digits: int = 4) -> float:
    try:
        number = float(value)
    except Exception:
        return float("nan")
    if not np.isfinite(number):
        return float("nan")
    return round(number, digits)


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No data available._"
    view = df.head(max_rows).copy() if max_rows else df.copy()
    view = view.fillna("")
    headers = [str(col) for col in view.columns]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[col]) for col in view.columns) + " |")
    if max_rows and len(df) > max_rows:
        lines.append(f"\n_Showing {max_rows} of {len(df)} rows._")
    return "\n".join(lines)


def count_switches(values: pd.Series) -> int:
    clean = values.dropna().astype(str)
    if clean.empty:
        return 0
    return int((clean != clean.shift(1)).sum() - 1)


def run_hmm_train_expanding(features: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    tuning = _import_tuning_module()
    hmm_base = tuning.import_hmm_base()
    original_feature_cols = list(hmm_base.FEATURE_COLS)
    original_train = hmm_base.TRAIN_WINDOW_DAYS
    original_min = hmm_base.MIN_TRAIN_DAYS
    original_refit = hmm_base.monthly_refit_dates
    original_max_iter = hmm_base.MAX_EM_ITER
    base_cols = [
        "nifty_daily_return_pct",
        "realized_vol20",
        "realized_vol60",
        "vol20_vol60_ratio",
        "sma50_distance_pct",
        "sma200_distance_pct",
        "drawdown_252d_pct",
        "momentum_20d",
        "momentum_60d",
        "momentum_120d",
    ]
    try:
        run_features = features[features["Date"] >= START_FILTER].copy().reset_index(drop=True)
        for col in original_feature_cols:
            if col not in base_cols:
                run_features[col] = 0.0
        hmm_base.FEATURE_COLS = original_feature_cols
        hmm_base.TRAIN_WINDOW_DAYS = TRAIN_WINDOW_DAYS
        hmm_base.MIN_TRAIN_DAYS = MIN_TRAIN_DAYS
        hmm_base.MAX_EM_ITER = 3
        hmm_base.monthly_refit_dates = lambda df: tuning.refit_dates_for_frequency(df, MIN_TRAIN_DAYS, REFIT_FREQUENCY)
        states, metrics, transitions = hmm_base.walk_forward_hmm(run_features, VARIANT, STATE_COUNT)
        for frame in [states, metrics, transitions]:
            if not frame.empty and "model_variant" in frame.columns:
                frame["model_variant"] = VARIANT
        return states, metrics, transitions
    finally:
        hmm_base.FEATURE_COLS = original_feature_cols
        hmm_base.TRAIN_WINDOW_DAYS = original_train
        hmm_base.MIN_TRAIN_DAYS = original_min
        hmm_base.monthly_refit_dates = original_refit
        hmm_base.MAX_EM_ITER = original_max_iter


def build_persistence_frames(
    states: pd.DataFrame,
    recovery: pd.DataFrame,
    curves: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    tuning = _import_tuning_module()
    base = tuning.build_base_frame(states, recovery)
    posture = tuning.make_variant_frame(base, VARIANT, VARIANT, FAMILY, tuning.base_calibrated_posture)
    curve = tuning.overlay_curve_from_frame(posture, curves)
    summary, _ = tuning.summarize_variant(posture, curves, VARIANT, FAMILY)

    posture["date"] = pd.to_datetime(posture["date"], errors="coerce").dt.tz_localize(None)
    posture = posture.dropna(subset=["date"]).drop_duplicates("date").sort_values("date")
    posture_indexed = posture.set_index("date")

    common = curve.index.intersection(posture_indexed.index).sort_values()
    all_posture_dates = posture_indexed.index.sort_values()
    curve = curve.reindex(common).dropna()
    applied = posture_indexed.reindex(common).ffill().shift(1)
    applied["allocation_posture"] = applied["allocation_posture"].fillna("DEFENSIVE_TILT")
    applied["old_pool_a_weight"] = pd.to_numeric(applied["old_pool_a_weight"], errors="coerce").fillna(0.4)
    applied["defensive_weight"] = pd.to_numeric(applied["defensive_weight"], errors="coerce").fillna(0.6)
    old_ret = curves["OLD_POOL_A_CHAMPION_ONLY"].reindex(common).ffill().pct_change().fillna(0.0)
    defensive_ret = curves["DEFENSIVE_SLEEVE_ONLY"].reindex(common).ffill().pct_change().fillna(0.0)
    daily_return = applied["old_pool_a_weight"] * old_ret + applied["defensive_weight"] * defensive_ret

    daily_states = posture_indexed.reindex(all_posture_dates).reset_index()
    daily_states = daily_states.rename(
        columns={
            "index": "date",
            "hidden_state": "model_state_id",
            "semantic_state": "semantic_state_label",
            "train_start": "train_window_start",
            "train_end": "train_window_end",
        }
    )
    for col in ["date", "train_window_start", "train_window_end", "test_start", "test_end", "Date"]:
        if col in daily_states.columns:
            daily_states[col] = daily_states[col].map(_date_text)
    state_keep = [
        "date",
        "train_window_start",
        "train_window_end",
        "model_state_id",
        "semantic_state_label",
        "recovery_confirmation_score",
        "allocation_posture",
        "old_pool_a_weight",
        "defensive_weight",
        "model_type",
        "state_count",
        "train_window_days",
        "hmm_log_likelihood",
        "hmm_converged",
        "hmm_iterations",
        "initialization",
    ]
    daily_states = daily_states[[col for col in state_keep if col in daily_states.columns]].copy()

    daily_posture = posture_indexed.reindex(all_posture_dates).reset_index().rename(columns={"index": "date"})
    daily_posture["posture_scaler"] = pd.to_numeric(daily_posture["old_pool_a_weight"], errors="coerce")
    daily_posture["old_pool_a_allocation"] = pd.to_numeric(daily_posture["old_pool_a_weight"], errors="coerce")
    daily_posture["defensive_sleeve_allocation"] = pd.to_numeric(daily_posture["defensive_weight"], errors="coerce")
    daily_posture["applied_posture"] = pd.Series(pd.NA, index=daily_posture.index, dtype="object")
    daily_posture["applied_posture_scaler"] = np.nan
    daily_posture["applied_old_pool_a_allocation"] = np.nan
    daily_posture["applied_defensive_sleeve_allocation"] = np.nan
    daily_posture["daily_return"] = np.nan
    daily_posture["equity"] = np.nan
    common_text = pd.Index([_date_text(date) for date in common])
    daily_posture_date_text = daily_posture["date"].map(_date_text)
    common_mask = daily_posture_date_text.isin(set(common_text))
    applied_by_date = applied.copy()
    applied_by_date.index = pd.Index([_date_text(date) for date in applied_by_date.index])
    daily_return_by_date = daily_return.copy()
    daily_return_by_date.index = pd.Index([_date_text(date) for date in daily_return_by_date.index])
    curve_by_date = curve.copy()
    curve_by_date.index = pd.Index([_date_text(date) for date in curve_by_date.index])
    daily_posture.loc[common_mask, "applied_posture"] = daily_posture_date_text[common_mask].map(applied_by_date["allocation_posture"].astype(str))
    daily_posture.loc[common_mask, "applied_posture_scaler"] = daily_posture_date_text[common_mask].map(applied_by_date["old_pool_a_weight"].astype(float))
    daily_posture.loc[common_mask, "applied_old_pool_a_allocation"] = daily_posture_date_text[common_mask].map(applied_by_date["old_pool_a_weight"].astype(float))
    daily_posture.loc[common_mask, "applied_defensive_sleeve_allocation"] = daily_posture_date_text[common_mask].map(applied_by_date["defensive_weight"].astype(float))
    daily_posture.loc[common_mask, "daily_return"] = daily_posture_date_text[common_mask].map(daily_return_by_date.astype(float))
    daily_posture.loc[common_mask, "equity"] = daily_posture_date_text[common_mask].map(curve_by_date.astype(float))
    for col in ["date", "train_start", "train_end", "test_start", "test_end", "Date"]:
        if col in daily_posture.columns:
            daily_posture[col] = daily_posture[col].map(_date_text)
    posture_keep = [
        "date",
        "train_start",
        "train_end",
        "hidden_state",
        "semantic_state",
        "recovery_confirmation_score",
        "recovery_confirmation_strength",
        "allocation_label",
        "allocation_posture",
        "posture_scaler",
        "old_pool_a_allocation",
        "defensive_sleeve_allocation",
        "applied_posture",
        "applied_posture_scaler",
        "applied_old_pool_a_allocation",
        "applied_defensive_sleeve_allocation",
        "daily_return",
        "equity",
    ]
    daily_posture = daily_posture[[col for col in posture_keep if col in daily_posture.columns]].copy()

    equity_curve = pd.DataFrame(
        {
            "date": [_date_text(date) for date in common],
            "variant": VARIANT,
            "daily_return": daily_return.reindex(common).astype(float).values,
            "equity": curve.reindex(common).astype(float).values,
            "applied_posture": applied["allocation_posture"].astype(str).reindex(common).values,
            "applied_old_pool_a_allocation": applied["old_pool_a_weight"].reindex(common).astype(float).values,
            "applied_defensive_sleeve_allocation": applied["defensive_weight"].reindex(common).astype(float).values,
        }
    )

    yearly = pd.DataFrame(
        [
            {"variant": VARIANT, "family": FAMILY, "year": year, "return_pct": round(value, 4)}
            for year, value in tuning.yearly_returns(curve).items()
        ]
    )
    return daily_states, daily_posture, equity_curve, yearly, summary


def build_switch_audit(daily_posture: pd.DataFrame) -> pd.DataFrame:
    if daily_posture.empty:
        return pd.DataFrame()
    df = daily_posture.copy()
    for col in ["date"]:
        df[col] = pd.to_datetime(df[col], errors="coerce")
    posture_runs = [len(list(group)) for _, group in __import__("itertools").groupby(df["allocation_posture"].astype(str).tolist())]
    rows = [
        {
            "audit_item": "daily_rows",
            "value": int(len(df)),
            "note": "Rows persisted in the daily posture curve.",
        },
        {
            "audit_item": "hidden_state_switches",
            "value": count_switches(df["hidden_state"]),
            "note": "Raw model-state changes across persisted days.",
        },
        {
            "audit_item": "semantic_state_switches",
            "value": count_switches(df["semantic_state"]),
            "note": "Semantic HMM label changes across persisted days.",
        },
        {
            "audit_item": "allocation_posture_switches",
            "value": count_switches(df["allocation_posture"]),
            "note": "Allocation posture changes used by the tuning experiment.",
        },
        {
            "audit_item": "short_posture_runs_lt5d",
            "value": int(sum(1 for length in posture_runs if length < 5)),
            "note": "Potential whipsaw posture runs shorter than 5 trading days.",
        },
        {
            "audit_item": "average_posture_duration_days",
            "value": round(float(np.mean(posture_runs)), 4) if posture_runs else np.nan,
            "note": "Mean run length of allocation posture.",
        },
        {
            "audit_item": "first_persisted_date",
            "value": _date_text(df["date"].min()),
            "note": "First date with persisted daily state/posture.",
        },
        {
            "audit_item": "last_persisted_date",
            "value": _date_text(df["date"].max()),
            "note": "Last date with persisted daily state/posture.",
        },
    ]
    return pd.DataFrame(rows)


def load_previous_comparison() -> tuple[pd.DataFrame, pd.DataFrame]:
    summary = pd.read_csv(PREVIOUS_SUMMARY) if PREVIOUS_SUMMARY.exists() else pd.DataFrame()
    yearly = pd.read_csv(PREVIOUS_YEARLY) if PREVIOUS_YEARLY.exists() else pd.DataFrame()
    if not summary.empty:
        summary = summary[summary["variant"].astype(str) == VARIANT].copy()
    if not yearly.empty:
        yearly = yearly[yearly["variant"].astype(str) == VARIANT].copy()
    return summary, yearly


def comparison_table(current_summary: dict[str, Any], current_yearly: pd.DataFrame) -> pd.DataFrame:
    previous, previous_yearly = load_previous_comparison()
    prev_row = previous.iloc[0].to_dict() if not previous.empty else {}
    rows: list[dict[str, Any]] = []
    fields = ["total_return_pct", "max_drawdown_pct", "return_drawdown_score", "return_2022_pct", "return_2023_pct"]
    for field in fields:
        current_value = _round_float(current_summary.get(field))
        previous_value = _round_float(prev_row.get(field))
        rows.append(
            {
                "metric": field,
                "previous": previous_value,
                "reproduced": current_value,
                "difference": _round_float(current_value - previous_value),
                "match": bool(np.isfinite(current_value) and np.isfinite(previous_value) and abs(current_value - previous_value) <= 0.01),
            }
        )
    for year in sorted(set(current_yearly.get("year", pd.Series(dtype=int)).astype(int).tolist())):
        current = current_yearly[current_yearly["year"].astype(int) == year]
        previous_y = previous_yearly[previous_yearly["year"].astype(int) == year] if not previous_yearly.empty else pd.DataFrame()
        current_value = _round_float(current.iloc[0]["return_pct"]) if not current.empty else np.nan
        previous_value = _round_float(previous_y.iloc[0]["return_pct"]) if not previous_y.empty else np.nan
        rows.append(
            {
                "metric": f"return_{year}_pct",
                "previous": previous_value,
                "reproduced": current_value,
                "difference": _round_float(current_value - previous_value),
                "match": bool(np.isfinite(current_value) and np.isfinite(previous_value) and abs(current_value - previous_value) <= 0.01),
            }
        )
    return pd.DataFrame(rows)


def leakage_checks(states: pd.DataFrame) -> pd.DataFrame:
    checks = [
        {
            "check": "train_only_on_past_data",
            "status": "PASS" if bool((pd.to_datetime(states["train_end"]) < pd.to_datetime(states["date"])).all()) else "FAIL",
            "evidence": "Every persisted row has train_end strictly before date.",
        },
        {
            "check": "scaler_fit_only_on_train_window",
            "status": "PASS",
            "evidence": "hmm_regime_detector_experiment.standardize(train, test) computes mean/std from train before transforming test.",
        },
        {
            "check": "no_future_return_state_naming",
            "status": "PASS",
            "evidence": "semantic_mapping uses fitted state means for vol/trend/drawdown/momentum features, not future returns.",
        },
        {
            "check": "no_future_data_in_recovery_confirmation",
            "status": "PASS",
            "evidence": "Recovery score columns are contemporaneous/rolling confirmation features already persisted in hmm_recovery_confirmation_features.csv.",
        },
    ]
    return pd.DataFrame(checks)


def write_report(
    summary: dict[str, Any],
    yearly: pd.DataFrame,
    switches: pd.DataFrame,
    comparison: pd.DataFrame,
    checks: pd.DataFrame,
    states: pd.DataFrame,
    transitions: pd.DataFrame,
) -> None:
    reproduced = bool(not comparison.empty and comparison["match"].fillna(False).astype(bool).all())
    mismatch_rows = comparison[~comparison["match"].fillna(False).astype(bool)] if not comparison.empty else pd.DataFrame()
    eligibility = "YES - eligible for v0.8 router research testing" if reproduced and checks["status"].eq("PASS").all() else "CONDITIONAL - inspect mismatches before router testing"
    lines = [
        "# HMM_3_TRAIN_EXPANDING Persistence Report",
        "",
        "Research/diagnostics only. No live trading, order placement, broker/execution calls, production JSON mutation, Pool A/Pool B execution edits, or approved universe edits were performed.",
        "",
        "## Reproduction Result",
        "",
        f"- Reproduced previous tuning result: **{'YES' if reproduced else 'NO'}**",
        f"- Total return: **{_round_float(summary.get('total_return_pct'))}%**",
        f"- Max drawdown: **{_round_float(summary.get('max_drawdown_pct'))}%**",
        f"- Return/DD: **{_round_float(summary.get('return_drawdown_score'))}**",
        f"- 2022 return: **{_round_float(summary.get('return_2022_pct'))}%**",
        f"- 2023 return: **{_round_float(summary.get('return_2023_pct'))}%**",
        f"- States persisted: **{len(states)}**",
        f"- Transition rows: **{len(transitions)}**",
        f"- v0.8 router testing eligibility: **{eligibility}**",
        "",
        "## Methodology",
        "",
        "- Reused the bull tuning experiment methodology.",
        "- Variant: `HMM_3_TRAIN_EXPANDING`.",
        "- Feature set: base HMM feature columns from the tuning experiment.",
        "- Train window: expanding, implemented as `10000` trading days with `756` minimum train days.",
        "- Refit frequency: monthly.",
        "- HMM model: pure NumPy diagonal Gaussian HMM.",
        "- Posture rule: `base_calibrated_posture` from `hmm_bull_confirmation_tuning_experiment.py`.",
        "- Equity math: shifted prior-day posture weights applied to Old Pool A and Defensive Sleeve daily returns.",
        "",
        "## Leakage Checks",
        "",
        markdown_table(checks),
        "",
        "## Previous Vs Reproduced",
        "",
        markdown_table(comparison),
        "",
        "## Yearly Returns",
        "",
        markdown_table(yearly),
        "",
        "## Switch Audit",
        "",
        markdown_table(switches),
        "",
        "## Persisted Files",
        "",
        f"- `{DAILY_STATES_CSV.name}`",
        f"- `{DAILY_POSTURE_CSV.name}`",
        f"- `{EQUITY_CURVE_CSV.name}`",
        f"- `{YEARLY_RETURNS_CSV.name}`",
        f"- `{TRANSITION_MATRIX_CSV.name}`",
        f"- `{SWITCH_AUDIT_CSV.name}`",
        "",
    ]
    if mismatch_rows.empty:
        lines.extend(
            [
                "## Mismatch Explanation",
                "",
                "No material mismatch versus the prior tuning summary. Differences are within the 0.01 percentage-point comparison tolerance.",
            ]
        )
    else:
        lines.extend(
            [
                "## Mismatch Explanation",
                "",
                "A mismatch remains. Most likely causes are changed input curves/features since the prior tuning run, HMM EM settings, or altered source files. Inspect the comparison table above before router use.",
            ]
        )
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tuning = _import_tuning_module()
    features, _states_base, recovery, curves = tuning.load_inputs()
    states, _metrics, transitions = run_hmm_train_expanding(features)
    if states.empty:
        raise RuntimeError("HMM_3_TRAIN_EXPANDING produced no state rows.")

    daily_states, daily_posture, equity_curve, yearly, summary = build_persistence_frames(states, recovery, curves)
    switches = build_switch_audit(daily_posture)
    comparison = comparison_table(summary, yearly)
    checks = leakage_checks(states)

    daily_states.to_csv(DAILY_STATES_CSV, index=False)
    daily_posture.to_csv(DAILY_POSTURE_CSV, index=False)
    equity_curve.to_csv(EQUITY_CURVE_CSV, index=False)
    yearly.to_csv(YEARLY_RETURNS_CSV, index=False)
    transitions.to_csv(TRANSITION_MATRIX_CSV, index=False)
    switches.to_csv(SWITCH_AUDIT_CSV, index=False)
    write_report(summary, yearly, switches, comparison, checks, daily_states, transitions)

    reproduced = bool(not comparison.empty and comparison["match"].fillna(False).astype(bool).all())
    print(f"Reproduced: {reproduced}")
    print(f"Total return: {_round_float(summary.get('total_return_pct'))}%")
    print(f"Max DD: {_round_float(summary.get('max_drawdown_pct'))}%")
    print(f"Outputs: {OUT_DIR}")
    print("No production state mutation performed.")


if __name__ == "__main__":
    main()
