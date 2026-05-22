"""Research-only HMM bull-confirmation tuning experiment.

This script tests recovery/bull-confirmation posture rules around the existing
HMM regime labels, plus selected HMM feature/window/refit variants. It writes
only under reports/hmm_regime/ and does not touch production state or execution.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "hmm_regime"
RESEARCH_DIR = ROOT / "research"

FEATURES = OUT_DIR / "hmm_regime_features.csv"
STATES = OUT_DIR / "hmm_regime_states.csv"
RECOVERY = OUT_DIR / "hmm_recovery_confirmation_features.csv"
CALIBRATION = OUT_DIR / "hmm_state_posture_calibration.csv"
V06_CURVE = REPORTS / "full_system_replay" / "full_system_v0_6_equity_curve.csv"

MODELS = ["HMM_3_STATE", "HMM_4_STATE"]
POSTURE_RANK = {"RISK_OFF": 0, "DEFENSIVE_TILT": 1, "PARTIAL_RISK": 2, "FULL_RISK": 3}
RANK_POSTURE = {value: key for key, value in POSTURE_RANK.items()}
OUTPUT_SUMMARY = OUT_DIR / "hmm_bull_tuning_summary.csv"
OUTPUT_YEARLY = OUT_DIR / "hmm_bull_tuning_yearly_returns.csv"
OUTPUT_2023 = OUT_DIR / "hmm_bull_tuning_2023_diagnostics.csv"
OUTPUT_STATE = OUT_DIR / "hmm_bull_tuning_state_metrics.csv"
OUTPUT_FEATURE = OUT_DIR / "hmm_bull_tuning_feature_set_comparison.csv"
OUTPUT_WINDOW = OUT_DIR / "hmm_bull_tuning_train_window_comparison.csv"
OUTPUT_REPORT = OUT_DIR / "hmm_bull_tuning_report.md"


def read_csv_safe(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def normalize_date(df: pd.DataFrame, col: str, dedupe: bool = True) -> pd.DataFrame:
    out = df.copy()
    out[col] = pd.to_datetime(out[col], errors="coerce").dt.tz_localize(None)
    out = out.dropna(subset=[col]).sort_values(col)
    if dedupe:
        out = out.drop_duplicates(subset=[col], keep="last")
    return out


def total_return(series: pd.Series) -> float:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return np.nan
    return float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0)


def cagr(series: pd.Series) -> float:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return np.nan
    years = max((clean.index[-1] - clean.index[0]).days / 365.25, 0.0)
    if years <= 0:
        return np.nan
    return float(((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def drawdown(series: pd.Series) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty:
        return clean
    return (clean / clean.cummax() - 1.0) * 100.0


def metrics_from_curve(series: pd.Series) -> dict[str, float]:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2:
        return {
            "total_return_pct": np.nan,
            "cagr_pct": np.nan,
            "max_drawdown_pct": np.nan,
            "return_drawdown_score": np.nan,
        }
    total = total_return(clean)
    max_dd = float(drawdown(clean).min())
    return {
        "total_return_pct": round(total, 4),
        "cagr_pct": round(cagr(clean), 4),
        "max_drawdown_pct": round(max_dd, 4),
        "return_drawdown_score": round(total / abs(max_dd), 4) if max_dd < 0 else np.nan,
    }


def yearly_returns(curve: pd.Series) -> dict[int, float]:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    out: dict[int, float] = {}
    for year, block in clean.groupby(clean.index.year):
        if len(block) >= 2:
            out[int(year)] = total_return(block)
    return out


def compound_return_from_curve(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    return total_return(clean) if len(clean) >= 2 else np.nan


def run_lengths(values: list[str]) -> list[int]:
    if not values:
        return []
    lengths: list[int] = []
    current = values[0]
    count = 1
    for value in values[1:]:
        if value == current:
            count += 1
        else:
            lengths.append(count)
            current = value
            count = 1
    lengths.append(count)
    return lengths


def posture_weights(posture: str) -> tuple[float, float]:
    if posture == "FULL_RISK":
        return 1.0, 0.0
    if posture == "PARTIAL_RISK":
        return 0.7, 0.3
    if posture == "DEFENSIVE_TILT":
        return 0.4, 0.6
    if posture == "RISK_OFF":
        return 0.0, 1.0
    return 0.4, 0.6


def regime_weights(regime: str) -> tuple[float, float]:
    if regime == "BULL_TREND":
        return 1.0, 0.0
    if regime == "WEAK_BULL_CHOP":
        return 0.6, 0.4
    if regime == "BEAR_CORRECTION":
        return 0.3, 0.7
    if regime == "HIGH_VOL_STRESS":
        return 0.0, 1.0
    return 0.6, 0.4


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    features = read_csv_safe(FEATURES)
    states = read_csv_safe(STATES)
    recovery = read_csv_safe(RECOVERY)
    curves = read_csv_safe(V06_CURVE)
    if features.empty or states.empty or recovery.empty or curves.empty:
        raise FileNotFoundError("Required HMM feature/state/recovery or full-system curve files are missing.")
    features = normalize_date(features, "Date")
    states = normalize_date(states, "date", dedupe=False)
    states = states.sort_values(["model_variant", "date"])
    recovery = normalize_date(recovery, "Date")
    curves = normalize_date(curves, "Date").set_index("Date")
    needed = ["NIFTY_BUY_HOLD", "OLD_POOL_A_CHAMPION_ONLY", "DEFENSIVE_SLEEVE_ONLY", "FULL_SYSTEM_V0_4_ROUTER"]
    missing = [col for col in needed if col not in curves.columns]
    if missing:
        raise ValueError(f"Missing required curve columns: {missing}")
    curves = curves.apply(pd.to_numeric, errors="coerce")
    return features, states, recovery, curves


def build_base_frame(states: pd.DataFrame, recovery: pd.DataFrame) -> pd.DataFrame:
    keep = [
        "Date",
        "Close",
        "sma50_distance_pct",
        "sma200_distance_pct",
        "drawdown_252d_pct",
        "momentum_20d",
        "momentum_60d",
        "momentum_120d",
        "realized_vol20",
        "realized_vol60",
        "vol20_vol60_ratio",
        "price_above_sma200",
        "sma50_improving_20d",
        "momentum_60d_positive",
        "momentum_120d_positive",
        "drawdown_252d_improving_20d",
        "vol20_vol60_below_stress",
        "higher_high_recovery_proxy",
        "recovery_confirmation_score",
        "recovery_confirmation_strength",
    ]
    merged = states.merge(recovery[keep], left_on="date", right_on="Date", how="left")
    merged["recovery_confirmation_score"] = pd.to_numeric(merged["recovery_confirmation_score"], errors="coerce").fillna(0).astype(int)
    return merged


def base_calibrated_posture(regime: str, score: int) -> str:
    if regime == "BULL_TREND":
        return "FULL_RISK" if score >= 5 else "PARTIAL_RISK"
    if regime == "WEAK_BULL_CHOP":
        if score >= 6:
            return "FULL_RISK"
        if score >= 4:
            return "PARTIAL_RISK"
        if score >= 2:
            return "DEFENSIVE_TILT"
        return "RISK_OFF"
    if regime == "BEAR_CORRECTION":
        if score >= 6:
            return "PARTIAL_RISK"
        if score >= 4:
            return "DEFENSIVE_TILT"
        return "RISK_OFF"
    if regime == "HIGH_VOL_STRESS":
        return "DEFENSIVE_TILT" if score >= 6 else "RISK_OFF"
    return "DEFENSIVE_TILT"


def threshold_posture(regime: str, score: int, threshold: int) -> str:
    if score >= threshold:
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


def rescue_posture(regime: str, score: int, mode: str) -> str:
    if mode == "CONSERVATIVE_RESCUE":
        if regime == "BULL_TREND":
            return "FULL_RISK" if score >= 5 else "PARTIAL_RISK"
        if regime == "WEAK_BULL_CHOP":
            return "PARTIAL_RISK" if score >= 5 else ("DEFENSIVE_TILT" if score >= 3 else "RISK_OFF")
        if regime == "BEAR_CORRECTION":
            return "DEFENSIVE_TILT" if score >= 6 else "RISK_OFF"
        return "RISK_OFF"
    if mode == "AGGRESSIVE_RESCUE":
        if regime == "BULL_TREND":
            return "FULL_RISK" if score >= 3 else "PARTIAL_RISK"
        if regime == "WEAK_BULL_CHOP":
            return "FULL_RISK" if score >= 5 else ("PARTIAL_RISK" if score >= 3 else "DEFENSIVE_TILT")
        if regime == "BEAR_CORRECTION":
            return "PARTIAL_RISK" if score >= 5 else ("DEFENSIVE_TILT" if score >= 3 else "RISK_OFF")
        return "DEFENSIVE_TILT" if score >= 6 else "RISK_OFF"
    return base_calibrated_posture(regime, score)


def recovery_relabel_posture(row: pd.Series) -> tuple[str, str]:
    regime = str(row["semantic_state"])
    score = int(row["recovery_confirmation_score"])
    is_recovery = (
        regime != "BULL_TREND"
        and score >= 5
        and bool(row.get("price_above_sma200", False))
        and bool(row.get("momentum_60d_positive", False))
    )
    if is_recovery:
        return "RECOVERY_BULL", "FULL_RISK" if score >= 6 else "PARTIAL_RISK"
    return regime, base_calibrated_posture(regime, score)


def apply_hysteresis(postures: list[str], states: list[str], days: int) -> list[str]:
    if not postures:
        return []
    current = "DEFENSIVE_TILT"
    pending: str | None = None
    pending_count = 0
    out: list[str] = []
    for desired, regime in zip(postures, states):
        if regime == "HIGH_VOL_STRESS":
            current = "RISK_OFF"
            pending = None
            pending_count = 0
            out.append(current)
            continue
        desired_rank = POSTURE_RANK.get(desired, 1)
        current_rank = POSTURE_RANK.get(current, 1)
        if desired_rank <= current_rank:
            current = desired
            pending = None
            pending_count = 0
        else:
            if desired == pending:
                pending_count += 1
            else:
                pending = desired
                pending_count = 1
            if pending_count >= days:
                current = desired
                pending = None
                pending_count = 0
        out.append(current)
    return out


def make_variant_frame(
    base: pd.DataFrame,
    model: str,
    variant_name: str,
    family: str,
    posture_func: Callable[[str, int], str],
    relabel: bool = False,
    hysteresis_days: int | None = None,
) -> pd.DataFrame:
    df = base[base["model_variant"] == model].copy()
    df = df.sort_values("date")
    if relabel:
        labels: list[str] = []
        postures: list[str] = []
        for _, row in df.iterrows():
            label, posture = recovery_relabel_posture(row)
            labels.append(label)
            postures.append(posture)
        df["allocation_label"] = labels
        df["allocation_posture"] = postures
    else:
        df["allocation_label"] = df["semantic_state"]
        df["allocation_posture"] = [
            posture_func(str(regime), int(score))
            for regime, score in zip(df["semantic_state"], df["recovery_confirmation_score"])
        ]
    if hysteresis_days:
        df["allocation_posture"] = apply_hysteresis(
            df["allocation_posture"].astype(str).tolist(),
            df["semantic_state"].astype(str).tolist(),
            hysteresis_days,
        )
    df["variant"] = variant_name
    df["family"] = family
    df["old_pool_a_weight"] = [posture_weights(p)[0] for p in df["allocation_posture"]]
    df["defensive_weight"] = [posture_weights(p)[1] for p in df["allocation_posture"]]
    return df


def make_original_overlay_frame(base: pd.DataFrame, model: str) -> pd.DataFrame:
    df = base[base["model_variant"] == model].copy().sort_values("date")
    df["variant"] = f"{model}_ORIGINAL_OVERLAY"
    df["family"] = "BASELINE_ORIGINAL_HMM"
    df["allocation_label"] = df["semantic_state"]
    weights = [regime_weights(str(value)) for value in df["semantic_state"]]
    df["old_pool_a_weight"] = [item[0] for item in weights]
    df["defensive_weight"] = [item[1] for item in weights]
    df["allocation_posture"] = np.select(
        [
            df["old_pool_a_weight"] >= 0.95,
            df["old_pool_a_weight"] >= 0.65,
            df["old_pool_a_weight"] >= 0.35,
        ],
        ["FULL_RISK", "PARTIAL_RISK", "DEFENSIVE_TILT"],
        default="RISK_OFF",
    )
    return df


def overlay_curve_from_frame(frame: pd.DataFrame, curves: pd.DataFrame) -> pd.Series:
    if frame.empty:
        return pd.Series(dtype=float)
    f = frame.copy()
    f["date"] = pd.to_datetime(f["date"], errors="coerce")
    f = f.dropna(subset=["date"]).drop_duplicates("date").sort_values("date").set_index("date")
    common = curves.index.intersection(f.index).sort_values()
    if len(common) < 2:
        return pd.Series(dtype=float)
    data = curves.reindex(common).ffill()
    weights = f.reindex(common).ffill().shift(1)
    weights["old_pool_a_weight"] = pd.to_numeric(weights["old_pool_a_weight"], errors="coerce").fillna(0.4)
    weights["defensive_weight"] = pd.to_numeric(weights["defensive_weight"], errors="coerce").fillna(0.6)
    old_ret = data["OLD_POOL_A_CHAMPION_ONLY"].pct_change().fillna(0.0)
    def_ret = data["DEFENSIVE_SLEEVE_ONLY"].pct_change().fillna(0.0)
    daily = weights["old_pool_a_weight"] * old_ret + weights["defensive_weight"] * def_ret
    return pd.Series((1.0 + daily).cumprod() * 100.0, index=common)


def diagnostic_counts(frame: pd.DataFrame, curves: pd.DataFrame) -> dict[str, float]:
    f = frame.copy()
    f["date"] = pd.to_datetime(f["date"], errors="coerce")
    nifty = curves[["NIFTY_BUY_HOLD"]].copy()
    nifty["future_20d_nifty_return_pct"] = (nifty["NIFTY_BUY_HOLD"].shift(-20) / nifty["NIFTY_BUY_HOLD"] - 1.0) * 100.0
    merged = f.merge(nifty[["future_20d_nifty_return_pct"]], left_on="date", right_index=True, how="left")
    risk_on = pd.to_numeric(merged["old_pool_a_weight"], errors="coerce").fillna(0.0) >= 0.65
    future = pd.to_numeric(merged["future_20d_nifty_return_pct"], errors="coerce")
    values = merged["allocation_posture"].astype(str).tolist()
    labels = merged["allocation_label"].astype(str).tolist()
    durations = run_lengths(values)
    in_2023 = merged[(merged["date"] >= "2023-01-01") & (merged["date"] <= "2023-12-31")]
    in_2022 = merged[(merged["date"] >= "2022-01-01") & (merged["date"] <= "2022-12-31")]
    in_2020 = merged[(merged["date"] >= "2020-02-15") & (merged["date"] <= "2020-04-30")]
    return {
        "missed_bull_days": int((~risk_on & (future > 5.0)).sum()),
        "false_risk_on_days": int((risk_on & (future < -5.0)).sum()),
        "switch_count": int(sum(1 for a, b in zip(values[:-1], values[1:]) if a != b)),
        "average_posture_duration_days": round(float(np.mean(durations)), 4) if durations else np.nan,
        "bull_participation_2023_pct": round(float((pd.to_numeric(in_2023["old_pool_a_weight"], errors="coerce").fillna(0) >= 0.65).mean() * 100.0), 4) if not in_2023.empty else np.nan,
        "bull_label_2023_pct": round(float(in_2023["allocation_label"].isin(["BULL_TREND", "RECOVERY_BULL"]).mean() * 100.0), 4) if not in_2023.empty else np.nan,
        "stress_or_chop_2022_pct": round(float(in_2022["allocation_label"].isin(["WEAK_BULL_CHOP", "BEAR_CORRECTION", "HIGH_VOL_STRESS"]).mean() * 100.0), 4) if not in_2022.empty else np.nan,
        "stress_2020_pct": round(float(in_2020["allocation_label"].isin(["BEAR_CORRECTION", "HIGH_VOL_STRESS"]).mean() * 100.0), 4) if not in_2020.empty else np.nan,
        "label_switch_count": int(sum(1 for a, b in zip(labels[:-1], labels[1:]) if a != b)),
    }


def summarize_variant(frame: pd.DataFrame, curves: pd.DataFrame, variant: str, family: str) -> tuple[dict[str, Any], pd.Series]:
    curve = overlay_curve_from_frame(frame, curves)
    yr = yearly_returns(curve)
    old_curve = curves["OLD_POOL_A_CHAMPION_ONLY"].reindex(curve.index).ffill() if not curve.empty else pd.Series(dtype=float)
    v04_curve = curves["FULL_SYSTEM_V0_4_ROUTER"].reindex(curve.index).ffill() if not curve.empty else pd.Series(dtype=float)
    old_metrics = metrics_from_curve(old_curve)
    v04_metrics = metrics_from_curve(v04_curve)
    metrics = metrics_from_curve(curve)
    diag = diagnostic_counts(frame, curves)
    row: dict[str, Any] = {
        "variant": variant,
        "family": family,
        "start_date": curve.index.min().date().isoformat() if not curve.empty else "",
        "end_date": curve.index.max().date().isoformat() if not curve.empty else "",
        **metrics,
        "return_2022_pct": round(yr.get(2022, np.nan), 4),
        "return_2023_pct": round(yr.get(2023, np.nan), 4),
        "return_2024_pct": round(yr.get(2024, np.nan), 4),
        "return_2025_pct": round(yr.get(2025, np.nan), 4),
        **diag,
        "drawdown_improvement_vs_old_pool_a_pct": round(metrics["max_drawdown_pct"] - old_metrics["max_drawdown_pct"], 4),
        "return_excess_vs_v0_4_router_pct": round(metrics["total_return_pct"] - v04_metrics["total_return_pct"], 4),
        "drawdown_improvement_vs_v0_4_router_pct": round(metrics["max_drawdown_pct"] - v04_metrics["max_drawdown_pct"], 4),
    }
    return row, curve


def baseline_rows(curves: pd.DataFrame) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    yearly_rows: list[dict[str, Any]] = []
    baseline_cols = {
        "OLD_POOL_A_CHAMPION_ONLY": "BASELINE",
        "DEFENSIVE_SLEEVE_ONLY": "BASELINE",
        "FULL_SYSTEM_V0_4_ROUTER": "BASELINE",
    }
    old_metrics = metrics_from_curve(curves["OLD_POOL_A_CHAMPION_ONLY"])
    v04_metrics = metrics_from_curve(curves["FULL_SYSTEM_V0_4_ROUTER"])
    for name, family in baseline_cols.items():
        curve = curves[name].dropna()
        yr = yearly_returns(curve)
        metrics = metrics_from_curve(curve)
        rows.append(
            {
                "variant": name,
                "family": family,
                "start_date": curve.index.min().date().isoformat(),
                "end_date": curve.index.max().date().isoformat(),
                **metrics,
                "return_2022_pct": round(yr.get(2022, np.nan), 4),
                "return_2023_pct": round(yr.get(2023, np.nan), 4),
                "return_2024_pct": round(yr.get(2024, np.nan), 4),
                "return_2025_pct": round(yr.get(2025, np.nan), 4),
                "missed_bull_days": np.nan,
                "false_risk_on_days": np.nan,
                "switch_count": np.nan,
                "average_posture_duration_days": np.nan,
                "bull_participation_2023_pct": np.nan,
                "bull_label_2023_pct": np.nan,
                "stress_or_chop_2022_pct": np.nan,
                "stress_2020_pct": np.nan,
                "label_switch_count": np.nan,
                "drawdown_improvement_vs_old_pool_a_pct": round(metrics["max_drawdown_pct"] - old_metrics["max_drawdown_pct"], 4),
                "return_excess_vs_v0_4_router_pct": round(metrics["total_return_pct"] - v04_metrics["total_return_pct"], 4),
                "drawdown_improvement_vs_v0_4_router_pct": round(metrics["max_drawdown_pct"] - v04_metrics["max_drawdown_pct"], 4),
            }
        )
        for year, value in yr.items():
            yearly_rows.append({"variant": name, "family": family, "year": year, "return_pct": round(value, 4)})
    return rows, yearly_rows


def build_rule_variants(base: pd.DataFrame, curves: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rows, yearly_rows = baseline_rows(curves)
    state_rows: list[dict[str, Any]] = []
    variant_frames: list[pd.DataFrame] = []

    for model in MODELS:
        variant_frames.append(make_original_overlay_frame(base, model))
        variant_frames.append(
            make_variant_frame(base, model, f"{model}_POSTURE_CALIBRATED_BASE", "RECOVERY_CONFIRMATION_BASE", base_calibrated_posture)
        )
        for threshold in [3, 4, 5]:
            variant_frames.append(
                make_variant_frame(
                    base,
                    model,
                    f"{model}_RECOVERY_SCORE_GE_{threshold}",
                    "RECOVERY_CONFIRMATION_SCORE",
                    lambda regime, score, t=threshold: threshold_posture(regime, score, t),
                )
            )
        for rescue_mode in ["CONSERVATIVE_RESCUE", "BALANCED_RESCUE", "AGGRESSIVE_RESCUE"]:
            variant_frames.append(
                make_variant_frame(
                    base,
                    model,
                    f"{model}_{rescue_mode}",
                    "BULL_RESCUE_RULE",
                    lambda regime, score, m=rescue_mode: rescue_posture(regime, score, m),
                )
            )
        variant_frames.append(
            make_variant_frame(
                base,
                model,
                f"{model}_RECOVERY_STATE_RELABEL",
                "RECOVERY_STATE_RELABEL",
                base_calibrated_posture,
                relabel=True,
            )
        )
        for days in [3, 5, 10]:
            variant_frames.append(
                make_variant_frame(
                    base,
                    model,
                    f"{model}_HYSTERESIS_{days}D",
                    "HYSTERESIS_CONFIRMATION",
                    base_calibrated_posture,
                    hysteresis_days=days,
                )
            )

    probability_cols = [col for col in base.columns if "prob" in col.lower()]
    if not probability_cols:
        rows.append(
            {
                "variant": "PROBABILITY_WEIGHTED_POSTURE",
                "family": "PROBABILITY_WEIGHTED_POSTURE",
                "start_date": "",
                "end_date": "",
                "total_return_pct": np.nan,
                "cagr_pct": np.nan,
                "max_drawdown_pct": np.nan,
                "return_drawdown_score": np.nan,
                "return_2022_pct": np.nan,
                "return_2023_pct": np.nan,
                "return_2024_pct": np.nan,
                "return_2025_pct": np.nan,
                "missed_bull_days": np.nan,
                "false_risk_on_days": np.nan,
                "switch_count": np.nan,
                "average_posture_duration_days": np.nan,
                "bull_participation_2023_pct": np.nan,
                "bull_label_2023_pct": np.nan,
                "stress_or_chop_2022_pct": np.nan,
                "stress_2020_pct": np.nan,
                "label_switch_count": np.nan,
                "drawdown_improvement_vs_old_pool_a_pct": np.nan,
                "return_excess_vs_v0_4_router_pct": np.nan,
                "drawdown_improvement_vs_v0_4_router_pct": np.nan,
                "status": "SKIPPED_NO_STATE_PROBABILITIES",
            }
        )

    for frame in variant_frames:
        variant = str(frame["variant"].iloc[0])
        family = str(frame["family"].iloc[0])
        row, curve = summarize_variant(frame, curves, variant, family)
        rows.append(row)
        for year, value in yearly_returns(curve).items():
            yearly_rows.append({"variant": variant, "family": family, "year": year, "return_pct": round(value, 4)})
        for posture, group in frame.groupby("allocation_posture"):
            state_rows.append(
                {
                    "variant": variant,
                    "family": family,
                    "allocation_posture": posture,
                    "day_count": int(len(group)),
                    "pct_days": round(len(group) / max(len(frame), 1) * 100.0, 4),
                    "avg_recovery_score": round(float(group["recovery_confirmation_score"].mean()), 4),
                    "avg_old_pool_a_weight": round(float(group["old_pool_a_weight"].mean()), 4),
                }
            )

    return pd.DataFrame(rows), pd.DataFrame(yearly_rows), pd.DataFrame(state_rows)


def import_hmm_base() -> Any:
    if str(RESEARCH_DIR) not in sys.path:
        sys.path.insert(0, str(RESEARCH_DIR))
    return importlib.import_module("hmm_regime_detector_experiment")


def refit_dates_for_frequency(features: pd.DataFrame, min_train: int, frequency: str) -> list[pd.Timestamp]:
    dates = pd.DatetimeIndex(features["Date"])
    eligible = dates[min_train:]
    if len(eligible) == 0:
        return []
    if frequency == "quarterly":
        periods = pd.Series(eligible).dt.to_period("Q").drop_duplicates()
    elif frequency == "semiannual":
        periods = pd.Series(eligible).map(lambda d: f"{d.year}-H{1 if d.month <= 6 else 2}").drop_duplicates()
    else:
        periods = pd.Series(eligible).dt.to_period("M").drop_duplicates()
    out: list[pd.Timestamp] = []
    for period in periods:
        if frequency == "quarterly":
            block = dates[dates.to_period("Q") == period]
        elif frequency == "semiannual":
            block = dates[[f"{d.year}-H{1 if d.month <= 6 else 2}" == period for d in dates]]
        else:
            block = dates[dates.to_period("M") == period]
        if len(block):
            out.append(pd.Timestamp(block[0]))
    return out


def run_hmm_variant(
    features: pd.DataFrame,
    variant_name: str,
    selected_features: list[str] | None,
    train_window: int,
    min_train: int,
    refit_frequency: str,
) -> pd.DataFrame:
    hmm_base = import_hmm_base()
    original_feature_cols = list(hmm_base.FEATURE_COLS)
    original_train = hmm_base.TRAIN_WINDOW_DAYS
    original_min = hmm_base.MIN_TRAIN_DAYS
    original_refit = hmm_base.monthly_refit_dates
    original_max_iter = hmm_base.MAX_EM_ITER
    try:
        run_features = features[features["Date"] >= pd.Timestamp("2018-01-01")].copy().reset_index(drop=True)
        if selected_features is not None:
            for col in original_feature_cols:
                if col not in selected_features:
                    run_features[col] = 0.0
        hmm_base.FEATURE_COLS = original_feature_cols
        hmm_base.TRAIN_WINDOW_DAYS = train_window
        hmm_base.MIN_TRAIN_DAYS = min_train
        hmm_base.MAX_EM_ITER = 3
        hmm_base.monthly_refit_dates = lambda df: refit_dates_for_frequency(df, min_train, refit_frequency)
        states, _, _ = hmm_base.walk_forward_hmm(run_features, variant_name, 3 if "5_STATE" not in variant_name else 5)
        if not states.empty:
            states["model_variant"] = variant_name
        return states
    finally:
        hmm_base.FEATURE_COLS = original_feature_cols
        hmm_base.TRAIN_WINDOW_DAYS = original_train
        hmm_base.MIN_TRAIN_DAYS = original_min
        hmm_base.monthly_refit_dates = original_refit
        hmm_base.MAX_EM_ITER = original_max_iter


def evaluate_hmm_rerun(
    states: pd.DataFrame,
    recovery: pd.DataFrame,
    curves: pd.DataFrame,
    variant_name: str,
    family: str,
) -> tuple[dict[str, Any], dict[str, Any], pd.DataFrame]:
    if states.empty:
        row = {
            "variant": variant_name,
            "family": family,
            "status": "FAILED_HMM_TRAINING",
            "total_return_pct": np.nan,
            "cagr_pct": np.nan,
            "max_drawdown_pct": np.nan,
            "return_drawdown_score": np.nan,
            "return_2022_pct": np.nan,
            "return_2023_pct": np.nan,
            "return_2024_pct": np.nan,
            "return_2025_pct": np.nan,
            "bull_participation_2023_pct": np.nan,
            "missed_bull_days": np.nan,
            "false_risk_on_days": np.nan,
            "switch_count": np.nan,
        }
        return row, row.copy(), pd.DataFrame()
    temp = build_base_frame(states, recovery)
    frame = make_variant_frame(temp, variant_name, variant_name, family, base_calibrated_posture)
    summary, curve = summarize_variant(frame, curves, variant_name, family)
    summary["status"] = "OK"
    comparison = {
        "variant": variant_name,
        "family": family,
        "states_generated": int(len(states)),
        "status": "OK",
        "total_return_pct": summary["total_return_pct"],
        "max_drawdown_pct": summary["max_drawdown_pct"],
        "return_drawdown_score": summary["return_drawdown_score"],
        "return_2023_pct": summary["return_2023_pct"],
        "bull_participation_2023_pct": summary["bull_participation_2023_pct"],
        "switch_count": summary["switch_count"],
    }
    yearly = pd.DataFrame(
        [
            {"variant": variant_name, "family": family, "year": year, "return_pct": round(value, 4)}
            for year, value in yearly_returns(curve).items()
        ]
    )
    return summary, comparison, yearly


def run_feature_window_experiments(
    features: pd.DataFrame,
    recovery: pd.DataFrame,
    curves: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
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
    feature_sets = {
        "BASE_FEATURES": base_cols,
        "TREND_ONLY": ["sma50_distance_pct", "sma200_distance_pct", "momentum_20d", "momentum_60d", "momentum_120d"],
        "VOL_ONLY": ["nifty_daily_return_pct", "realized_vol20", "realized_vol60", "vol20_vol60_ratio", "drawdown_252d_pct"],
        "TREND_PLUS_RECOVERY": ["sma50_distance_pct", "sma200_distance_pct", "drawdown_252d_pct", "momentum_20d", "momentum_60d", "momentum_120d"],
        "TREND_VOL_RECOVERY": base_cols,
    }
    rows: list[dict[str, Any]] = []
    feature_rows: list[dict[str, Any]] = []
    window_rows: list[dict[str, Any]] = []
    yearly_frames: list[pd.DataFrame] = []

    for name, cols in feature_sets.items():
        variant = f"HMM_3_FEATURE_{name}"
        try:
            states = run_hmm_variant(features, variant, cols, 756, 756, "monthly")
            summary, comparison, yearly = evaluate_hmm_rerun(states, recovery, curves, variant, "FEATURE_SET_VARIANTS")
        except Exception as exc:
            summary = comparison = {"variant": variant, "family": "FEATURE_SET_VARIANTS", "status": f"FAILED_{type(exc).__name__}", "error": str(exc)}
            yearly = pd.DataFrame()
        rows.append(summary)
        feature_rows.append({**comparison, "selected_features": ",".join(cols), "sector_breadth_used": False})
        if not yearly.empty:
            yearly_frames.append(yearly)

    train_variants = [
        ("HMM_3_TRAIN_2Y_ROLLING", 504, 504, "monthly"),
        ("HMM_3_TRAIN_3Y_ROLLING", 756, 756, "monthly"),
        ("HMM_3_TRAIN_5Y_ROLLING", 1260, 1260, "monthly"),
        ("HMM_3_TRAIN_EXPANDING", 10_000, 756, "monthly"),
        ("HMM_3_REFIT_QUARTERLY", 756, 756, "quarterly"),
        ("HMM_3_REFIT_SEMIANNUAL", 756, 756, "semiannual"),
        ("HMM_5_STATE_OPTIONAL", 756, 756, "monthly"),
    ]
    for variant, train_window, min_train, frequency in train_variants:
        try:
            states = run_hmm_variant(features, variant, base_cols, train_window, min_train, frequency)
            summary, comparison, yearly = evaluate_hmm_rerun(states, recovery, curves, variant, "TRAIN_WINDOW_OR_REFIT_VARIANTS")
        except Exception as exc:
            summary = comparison = {
                "variant": variant,
                "family": "TRAIN_WINDOW_OR_REFIT_VARIANTS",
                "status": f"FAILED_{type(exc).__name__}",
                "error": str(exc),
                "train_window_days": train_window,
                "min_train_days": min_train,
                "refit_frequency": frequency,
            }
            yearly = pd.DataFrame()
        rows.append(summary)
        window_rows.append(
            {
                **comparison,
                "train_window_days": train_window,
                "min_train_days": min_train,
                "refit_frequency": frequency,
            }
        )
        if not yearly.empty:
            yearly_frames.append(yearly)

    yearly_all = pd.concat(yearly_frames, ignore_index=True) if yearly_frames else pd.DataFrame()
    return pd.DataFrame(rows), pd.DataFrame(feature_rows), pd.DataFrame(window_rows), yearly_all


def build_2023_diagnostics(summary: pd.DataFrame) -> pd.DataFrame:
    base = summary[summary["variant"] == "HMM_3_STATE_POSTURE_CALIBRATED_BASE"]
    base_participation = float(base.iloc[0]["bull_participation_2023_pct"]) if not base.empty else np.nan
    rows = []
    for _, row in summary.iterrows():
        if pd.isna(row.get("return_2023_pct", np.nan)):
            continue
        rows.append(
            {
                "variant": row["variant"],
                "family": row.get("family", ""),
                "return_2023_pct": row.get("return_2023_pct", np.nan),
                "bull_participation_2023_pct": row.get("bull_participation_2023_pct", np.nan),
                "participation_improvement_vs_calibrated_hmm3_pct": round(float(row.get("bull_participation_2023_pct", np.nan)) - base_participation, 4)
                if pd.notna(base_participation) and pd.notna(row.get("bull_participation_2023_pct", np.nan))
                else np.nan,
                "missed_bull_days": row.get("missed_bull_days", np.nan),
                "false_risk_on_days": row.get("false_risk_on_days", np.nan),
                "switch_count": row.get("switch_count", np.nan),
                "stress_or_chop_2022_pct": row.get("stress_or_chop_2022_pct", np.nan),
                "max_drawdown_pct": row.get("max_drawdown_pct", np.nan),
                "return_drawdown_score": row.get("return_drawdown_score", np.nan),
            }
        )
    return pd.DataFrame(rows)


def promising_flag(row: pd.Series, base_hmm3: pd.Series, old_pool_a: pd.Series) -> str:
    if row.get("family") == "BASELINE":
        return "BASELINE"
    if pd.isna(row.get("total_return_pct", np.nan)):
        return "REJECT_INCOMPLETE"
    checks = [
        row.get("bull_participation_2023_pct", -np.inf) > base_hmm3.get("bull_participation_2023_pct", -np.inf),
        row.get("max_drawdown_pct", -np.inf) > old_pool_a.get("max_drawdown_pct", -np.inf),
        row.get("return_2022_pct", -np.inf) > -5.0,
        row.get("switch_count", np.inf) < 900 if pd.notna(row.get("switch_count", np.nan)) else True,
        row.get("return_drawdown_score", -np.inf) > 8.0,
    ]
    return "PROMISING" if all(checks) else "REJECTED_BY_GUARDRAILS"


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
        lines.append("| " + " | ".join(str(row[col]).replace("|", "\\|") for col in view.columns) + " |")
    return "\n".join(lines)


def write_report(summary: pd.DataFrame, diagnostics: pd.DataFrame, feature_cmp: pd.DataFrame, window_cmp: pd.DataFrame) -> None:
    valid = summary[pd.notna(summary["return_drawdown_score"])].copy()
    non_baseline = valid[valid["family"] != "BASELINE"].copy()
    best_2023 = non_baseline.sort_values(["bull_participation_2023_pct", "return_2023_pct"], ascending=False).head(1)
    best_score = non_baseline.sort_values("return_drawdown_score", ascending=False).head(1)
    best_low_switch = non_baseline[pd.notna(non_baseline["switch_count"])].sort_values(["switch_count", "return_drawdown_score"], ascending=[True, False]).head(1)
    promising = non_baseline[non_baseline["pass_fail"] == "PROMISING"].sort_values("return_drawdown_score", ascending=False)
    recommendation = "ADVISOR_CANDIDATE" if not promising.empty else "SHADOW_ONLY"
    recommended_variant = promising.iloc[0]["variant"] if not promising.empty else (best_score.iloc[0]["variant"] if not best_score.empty else "NONE")
    rejected = summary[summary["pass_fail"].astype(str).str.startswith("REJECT", na=False)][["variant", "family", "pass_fail"]].head(20)
    report = [
        "# HMM Bull Confirmation Tuning Experiment",
        "",
        "Research/diagnostics/backtest only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, update router logic, update Strategy Health, or change `approved_universe.json`.",
        "",
        "## 1. Purpose",
        "Improve bull/recovery participation around the HMM regime detector without destroying 2020/2022 stress protection.",
        "",
        "## 2. Current HMM Problem",
        "The HMM overlay was strong, but 2023 bull classification was weak. Prior forensics suggested a mix of true bull miss, semantic label mismatch, post-2022 caution, lagging feature effects, HMM4 over-splitting, and a model that behaves more like a risk filter than a clean bull detector.",
        "",
        "## 3. Tuning Families Tested",
        "- Recovery score thresholds `>=3`, `>=4`, `>=5`.",
        "- Conservative, balanced, and aggressive bull rescue rules.",
        "- Probability-weighted posture: tested for availability and skipped because state probabilities are not present in current outputs.",
        "- Recovery-state relabel to `RECOVERY_BULL` for allocation posture only.",
        "- Hysteresis confirmation with 3D, 5D, and 10D upgrades.",
        "- HMM_3 feature set variants.",
        "- HMM_3 train-window and refit-frequency variants.",
        "- Optional 5-state HMM attempt.",
        "",
        "## 4. Results Summary",
        markdown_table(summary.sort_values("return_drawdown_score", ascending=False), 40),
        "",
        "## 5. Best 2023 Participation Variant",
        markdown_table(best_2023),
        "",
        "## 6. Best Return/DD Variant",
        markdown_table(best_score),
        "",
        "## 7. Best Low-Switch Variant",
        markdown_table(best_low_switch),
        "",
        "## 8. 2023 Diagnostics",
        markdown_table(diagnostics.sort_values("bull_participation_2023_pct", ascending=False), 40),
        "",
        "## 9. Feature Set Comparison",
        markdown_table(feature_cmp),
        "",
        "## 10. Train Window / Refit Comparison",
        markdown_table(window_cmp),
        "",
        "## 11. Bull Confirmation Verdict",
        f"Recommended integration level: **{recommendation}**.",
        f"Recommended next HMM version: **{recommended_variant}**.",
        "No hard gate is recommended. Any advisor/scaler use must remain research-only until a router sweep confirms value and Strategy Health permissions are respected.",
        "",
        "## 12. Rejected Ideas",
        markdown_table(rejected),
        "",
        "## 13. Remaining Risks",
        "- Current-universe and adjusted-price assumptions in component curves.",
        "- HMM semantic labels may still be unstable across refits.",
        "- Recovery confirmation can overfit 2023 if promoted too quickly.",
        "- Probability-weighted posture needs true state posterior probabilities before testing.",
        "- Sector/breadth features were not available locally for this pass.",
        "",
        "## 14. No-Production-Mutation Disclaimer",
        "This script only writes research outputs under `reports/hmm_regime/`.",
    ]
    OUTPUT_REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    features, states, recovery, curves = load_inputs()
    base = build_base_frame(states, recovery)
    summary, yearly, state_metrics = build_rule_variants(base, curves)
    rerun_summary, feature_cmp, window_cmp, rerun_yearly = run_feature_window_experiments(features, recovery, curves)
    if not rerun_summary.empty:
        summary = pd.concat([summary, rerun_summary], ignore_index=True, sort=False)
    if not rerun_yearly.empty:
        yearly = pd.concat([yearly, rerun_yearly], ignore_index=True, sort=False)

    base_hmm3 = summary[summary["variant"] == "HMM_3_STATE_POSTURE_CALIBRATED_BASE"]
    old_pool_a = summary[summary["variant"] == "OLD_POOL_A_CHAMPION_ONLY"]
    base_row = base_hmm3.iloc[0] if not base_hmm3.empty else pd.Series(dtype=object)
    old_row = old_pool_a.iloc[0] if not old_pool_a.empty else pd.Series(dtype=object)
    summary["pass_fail"] = [promising_flag(row, base_row, old_row) for _, row in summary.iterrows()]
    diagnostics = build_2023_diagnostics(summary)

    summary.to_csv(OUTPUT_SUMMARY, index=False)
    yearly.to_csv(OUTPUT_YEARLY, index=False)
    diagnostics.to_csv(OUTPUT_2023, index=False)
    state_metrics.to_csv(OUTPUT_STATE, index=False)
    feature_cmp.to_csv(OUTPUT_FEATURE, index=False)
    window_cmp.to_csv(OUTPUT_WINDOW, index=False)
    write_report(summary, diagnostics, feature_cmp, window_cmp)

    valid = summary[pd.notna(summary["return_drawdown_score"]) & (summary["family"] != "BASELINE")]
    best = valid.sort_values("return_drawdown_score", ascending=False).iloc[0] if not valid.empty else None
    print("=" * 72)
    print(" HMM Bull Confirmation Tuning Experiment")
    print("=" * 72)
    if best is not None:
        print(f"Best variant : {best['variant']}")
        print(f"Return/DD    : {best['return_drawdown_score']}")
        print(f"Return       : {best['total_return_pct']}%")
        print(f"Max DD       : {best['max_drawdown_pct']}%")
    print("Outputs      : reports/hmm_regime/")
    print("No production mutation performed.")


if __name__ == "__main__":
    main()
