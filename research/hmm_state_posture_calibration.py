"""Research-only HMM state-label and allocation-posture calibration.

Separates HMM semantic regime labels from allocation posture, adds recovery
confirmation features, and compares calibrated posture overlays. Writes only
under reports/hmm_regime/.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "hmm_regime"

FEATURES = OUT_DIR / "hmm_regime_features.csv"
STATES = OUT_DIR / "hmm_regime_states.csv"
V06_CURVE = REPORTS / "full_system_replay" / "full_system_v0_6_equity_curve.csv"

MODELS = ["HMM_3_STATE", "HMM_4_STATE"]
POSTURE_ORDER = ["FULL_RISK", "PARTIAL_RISK", "DEFENSIVE_TILT", "RISK_OFF"]


def read_csv_safe(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except Exception:
        return pd.DataFrame()


def normalize_date(df: pd.DataFrame, col: str) -> pd.DataFrame:
    out = df.copy()
    out[col] = pd.to_datetime(out[col], errors="coerce").dt.tz_localize(None)
    return out.dropna(subset=[col]).sort_values(col).drop_duplicates(subset=[col], keep="last")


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
    if clean.empty:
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


def compound_return(returns: pd.Series) -> float:
    clean = pd.to_numeric(returns, errors="coerce").fillna(0.0)
    if clean.empty:
        return np.nan
    return float(((1.0 + clean).prod() - 1.0) * 100.0)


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


def original_regime_weights(regime: str) -> tuple[float, float]:
    if regime == "BULL_TREND":
        return 1.0, 0.0
    if regime == "WEAK_BULL_CHOP":
        return 0.6, 0.4
    if regime == "BEAR_CORRECTION":
        return 0.3, 0.7
    if regime == "HIGH_VOL_STRESS":
        return 0.0, 1.0
    return 0.6, 0.4


def run_lengths(values: list[str]) -> list[int]:
    if not values:
        return []
    out: list[int] = []
    current = values[0]
    length = 1
    for value in values[1:]:
        if value == current:
            length += 1
        else:
            out.append(length)
            current = value
            length = 1
    out.append(length)
    return out


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    features = read_csv_safe(FEATURES)
    states = read_csv_safe(STATES)
    curves = read_csv_safe(V06_CURVE)
    if features.empty or states.empty or curves.empty:
        raise FileNotFoundError("Required HMM features/states or v0.6 curves are missing.")
    features = normalize_date(features, "Date")
    states["date"] = pd.to_datetime(states["date"], errors="coerce").dt.tz_localize(None)
    states = states.dropna(subset=["date"]).sort_values(["model_variant", "date"])
    curves = normalize_date(curves, "Date")
    for col in ["NIFTY_BUY_HOLD", "OLD_POOL_A_CHAMPION_ONLY", "DEFENSIVE_SLEEVE_ONLY", "FULL_SYSTEM_V0_4_ROUTER"]:
        if col in curves.columns:
            curves[col] = pd.to_numeric(curves[col], errors="coerce")
    return features, states, curves


def build_recovery_features(features: pd.DataFrame) -> pd.DataFrame:
    f = features.copy()
    f["price_above_sma200"] = f["sma200_distance_pct"] > 0
    f["sma50_improving_20d"] = pd.to_numeric(f["sma50"], errors="coerce") > pd.to_numeric(f["sma50"], errors="coerce").shift(20)
    f["momentum_60d_positive"] = pd.to_numeric(f["momentum_60d"], errors="coerce") > 0
    f["momentum_120d_positive"] = pd.to_numeric(f["momentum_120d"], errors="coerce") > 0
    f["drawdown_252d_improving_20d"] = pd.to_numeric(f["drawdown_252d_pct"], errors="coerce") > pd.to_numeric(f["drawdown_252d_pct"], errors="coerce").shift(20)
    f["vol20_vol60_below_stress"] = pd.to_numeric(f["vol20_vol60_ratio"], errors="coerce") < 1.10
    f["higher_high_recovery_proxy"] = pd.to_numeric(f["Close"], errors="coerce") >= pd.to_numeric(f["Close"], errors="coerce").rolling(60, min_periods=20).max().shift(1)
    bool_cols = [
        "price_above_sma200",
        "sma50_improving_20d",
        "momentum_60d_positive",
        "momentum_120d_positive",
        "drawdown_252d_improving_20d",
        "vol20_vol60_below_stress",
        "higher_high_recovery_proxy",
    ]
    f["recovery_confirmation_score"] = f[bool_cols].fillna(False).astype(int).sum(axis=1)
    f["recovery_confirmation_strength"] = np.select(
        [
            f["recovery_confirmation_score"] >= 6,
            f["recovery_confirmation_score"] >= 4,
            f["recovery_confirmation_score"] >= 2,
        ],
        ["EXCEPTIONAL", "STRONG", "MODERATE"],
        default="WEAK",
    )
    return f[
        [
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
            *bool_cols,
            "recovery_confirmation_score",
            "recovery_confirmation_strength",
        ]
    ].copy()


def calibrated_posture(regime: str, score: int) -> str:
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


def build_calibration(states: pd.DataFrame, recovery: pd.DataFrame) -> pd.DataFrame:
    rows = []
    recovery_small = recovery.copy()
    for model in MODELS:
        s = states[states["model_variant"] == model].copy()
        merged = s.merge(recovery_small, left_on="date", right_on="Date", how="left")
        merged["allocation_posture"] = [
            calibrated_posture(str(regime), int(score) if pd.notna(score) else 0)
            for regime, score in zip(merged["semantic_state"], merged["recovery_confirmation_score"])
        ]
        merged["old_pool_a_weight"] = [posture_weights(p)[0] for p in merged["allocation_posture"]]
        merged["defensive_weight"] = [posture_weights(p)[1] for p in merged["allocation_posture"]]
        rows.append(
            merged[
                [
                    "date",
                    "model_variant",
                    "semantic_state",
                    "hidden_state",
                    "allocation_posture",
                    "old_pool_a_weight",
                    "defensive_weight",
                    "recovery_confirmation_score",
                    "recovery_confirmation_strength",
                    "price_above_sma200",
                    "sma50_improving_20d",
                    "momentum_60d_positive",
                    "momentum_120d_positive",
                    "drawdown_252d_improving_20d",
                    "vol20_vol60_below_stress",
                    "higher_high_recovery_proxy",
                    "sma50_distance_pct",
                    "sma200_distance_pct",
                    "drawdown_252d_pct",
                    "momentum_60d",
                    "momentum_120d",
                    "vol20_vol60_ratio",
                ]
            ]
        )
    return pd.concat(rows, ignore_index=True)


def overlay_from_posture(calibration: pd.DataFrame, model: str, curves: pd.DataFrame) -> pd.Series:
    c = calibration[calibration["model_variant"] == model].copy()
    c["date"] = pd.to_datetime(c["date"], errors="coerce")
    posture = c.dropna(subset=["date"]).drop_duplicates("date").set_index("date")["allocation_posture"].sort_index()
    common = curves.set_index("Date").index.intersection(posture.index).sort_values()
    if len(common) < 2:
        return pd.Series(dtype=float)
    data = curves.set_index("Date").reindex(common).ffill()
    posture_used = posture.reindex(common).ffill().shift(1).fillna("DEFENSIVE_TILT")
    old_ret = data["OLD_POOL_A_CHAMPION_ONLY"].pct_change().fillna(0.0)
    def_ret = data["DEFENSIVE_SLEEVE_ONLY"].pct_change().fillna(0.0)
    daily = []
    for dt in common:
        old_w, def_w = posture_weights(str(posture_used.loc[dt]))
        daily.append(old_w * float(old_ret.loc[dt]) + def_w * float(def_ret.loc[dt]))
    return pd.Series((1.0 + pd.Series(daily, index=common)).cumprod() * 100.0, index=common, name=f"{model}_POSTURE_CALIBRATED")


def overlay_from_original_regime(calibration: pd.DataFrame, model: str, curves: pd.DataFrame) -> pd.Series:
    c = calibration[calibration["model_variant"] == model].copy()
    c["date"] = pd.to_datetime(c["date"], errors="coerce")
    regimes = c.dropna(subset=["date"]).drop_duplicates("date").set_index("date")["semantic_state"].sort_index()
    common = curves.set_index("Date").index.intersection(regimes.index).sort_values()
    if len(common) < 2:
        return pd.Series(dtype=float)
    data = curves.set_index("Date").reindex(common).ffill()
    regime_used = regimes.reindex(common).ffill().shift(1).fillna("WEAK_BULL_CHOP")
    old_ret = data["OLD_POOL_A_CHAMPION_ONLY"].pct_change().fillna(0.0)
    def_ret = data["DEFENSIVE_SLEEVE_ONLY"].pct_change().fillna(0.0)
    daily = []
    for dt in common:
        old_w, def_w = original_regime_weights(str(regime_used.loc[dt]))
        daily.append(old_w * float(old_ret.loc[dt]) + def_w * float(def_ret.loc[dt]))
    return pd.Series((1.0 + pd.Series(daily, index=common)).cumprod() * 100.0, index=common, name=f"{model}_ORIGINAL_OVERLAY")


def sma200_scaler(features: pd.DataFrame, curves: pd.DataFrame) -> pd.Series:
    f = features[["Date", "sma200_distance_pct"]].copy()
    f["Date"] = pd.to_datetime(f["Date"], errors="coerce")
    signal = f.dropna(subset=["Date"]).drop_duplicates("Date").set_index("Date")["sma200_distance_pct"] > 0
    data = curves.set_index("Date")
    common = data.index.intersection(signal.index).sort_values()
    data = data.reindex(common).ffill()
    signal_used = signal.reindex(common).ffill().shift(1).fillna(False)
    old_ret = data["OLD_POOL_A_CHAMPION_ONLY"].pct_change().fillna(0.0)
    def_ret = data["DEFENSIVE_SLEEVE_ONLY"].pct_change().fillna(0.0)
    daily = np.where(signal_used, old_ret, def_ret)
    return pd.Series((1.0 + pd.Series(daily, index=common)).cumprod() * 100.0, index=common, name="SMA200_BASELINE_SCALER")


def yearly_returns(curve: pd.Series) -> dict[int, float]:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    out: dict[int, float] = {}
    for year, group in clean.groupby(clean.index.year):
        if len(group) >= 2:
            out[int(year)] = total_return(group)
    return out


def posture_switch_stats(calibration: pd.DataFrame, model: str) -> tuple[int, float]:
    c = calibration[calibration["model_variant"] == model].sort_values("date")
    values = c["allocation_posture"].astype(str).tolist()
    switches = int(sum(1 for a, b in zip(values[:-1], values[1:]) if a != b))
    durations = run_lengths(values)
    return switches, float(np.mean(durations)) if durations else np.nan


def diagnostic_counts(calibration: pd.DataFrame, model: str, curves: pd.DataFrame) -> tuple[int, int]:
    c = calibration[calibration["model_variant"] == model].copy()
    c["date"] = pd.to_datetime(c["date"], errors="coerce")
    curve = curves[["Date", "NIFTY_BUY_HOLD"]].copy()
    curve["future_20d_nifty_return_pct"] = (curve["NIFTY_BUY_HOLD"].shift(-20) / curve["NIFTY_BUY_HOLD"] - 1.0) * 100.0
    merged = c.merge(curve, left_on="date", right_on="Date", how="left")
    risk_on = merged["allocation_posture"].isin(["FULL_RISK", "PARTIAL_RISK"])
    false_risk = int((risk_on & (merged["future_20d_nifty_return_pct"] < -5.0)).sum())
    missed_bull = int((~risk_on & (merged["future_20d_nifty_return_pct"] > 5.0)).sum())
    return missed_bull, false_risk


def build_overlay_backtest(calibration: pd.DataFrame, features: pd.DataFrame, curves: pd.DataFrame) -> pd.DataFrame:
    curve_df = curves.set_index("Date")
    curves_out: dict[str, pd.Series] = {
        "OLD_POOL_A_CHAMPION_ONLY": curve_df["OLD_POOL_A_CHAMPION_ONLY"],
        "DEFENSIVE_SLEEVE_ONLY": curve_df["DEFENSIVE_SLEEVE_ONLY"],
        "V0_4_ROUTER": curve_df["FULL_SYSTEM_V0_4_ROUTER"],
        "SMA200_BASELINE_SCALER": sma200_scaler(features, curves),
    }
    for model in MODELS:
        curves_out[f"{model}_OVERLAY"] = overlay_from_original_regime(calibration, model, curves)
        curves_out[f"{model}_POSTURE_CALIBRATED"] = overlay_from_posture(calibration, model, curves)

    common = None
    for curve in curves_out.values():
        if curve.empty:
            continue
        common = curve.index if common is None else common.intersection(curve.index)
    if common is None:
        return pd.DataFrame()
    common = common.sort_values()
    old_yearly = yearly_returns(curves_out["OLD_POOL_A_CHAMPION_ONLY"].reindex(common).ffill())
    nifty_yearly = yearly_returns(curve_df["NIFTY_BUY_HOLD"].reindex(common).ffill())
    old_metrics = metrics_from_curve(curves_out["OLD_POOL_A_CHAMPION_ONLY"].reindex(common).ffill())
    rows: list[dict[str, Any]] = []
    for name, curve in curves_out.items():
        aligned = curve.reindex(common).ffill().dropna()
        if len(aligned) < 2:
            continue
        metrics = metrics_from_curve(aligned)
        yr = yearly_returns(aligned)
        switches = np.nan
        avg_duration = np.nan
        missed = np.nan
        false_risk = np.nan
        if name.startswith("HMM_") and name.endswith("_POSTURE_CALIBRATED"):
            model = name.replace("_POSTURE_CALIBRATED", "")
            switches, avg_duration = posture_switch_stats(calibration, model)
            missed, false_risk = diagnostic_counts(calibration, model, curves)
        rows.append(
            {
                "variant": name,
                "start_date": aligned.index.min().date().isoformat(),
                "end_date": aligned.index.max().date().isoformat(),
                **metrics,
                "return_2022_pct": round(yr.get(2022, np.nan), 4),
                "return_2023_pct": round(yr.get(2023, np.nan), 4),
                "return_2024_pct": round(yr.get(2024, np.nan), 4),
                "return_2025_pct": round(yr.get(2025, np.nan), 4),
                "missed_bull_days": missed,
                "false_risk_on_days": false_risk,
                "switch_count": switches,
                "average_posture_duration_days": round(avg_duration, 4) if pd.notna(avg_duration) else np.nan,
                "years_beating_nifty": int(sum(1 for year, value in yr.items() if year in nifty_yearly and value > nifty_yearly[year])),
                "years_beating_old_pool_a": int(sum(1 for year, value in yr.items() if year in old_yearly and value > old_yearly[year])),
                "drawdown_improvement_vs_old_pool_a_pct": round(metrics["max_drawdown_pct"] - old_metrics["max_drawdown_pct"], 4),
            }
        )
    return pd.DataFrame(rows)


def build_monthly_2023(calibration: pd.DataFrame, curves: pd.DataFrame) -> pd.DataFrame:
    curve_df = curves.set_index("Date")
    rows = []
    for model in MODELS:
        cal_curve = overlay_from_posture(calibration, model, curves)
        original_curve = overlay_from_original_regime(calibration, model, curves)
        c = calibration[(calibration["model_variant"] == model)].copy()
        c["date"] = pd.to_datetime(c["date"], errors="coerce")
        c = c[(c["date"] >= "2023-01-01") & (c["date"] <= "2023-12-31")]
        c["month"] = c["date"].dt.to_period("M").astype(str)
        for month, group in c.groupby("month"):
            start = pd.Timestamp(month + "-01")
            end = start + pd.offsets.MonthEnd(0)
            data = curve_df[(curve_df.index >= start) & (curve_df.index <= end)]
            cal_month = cal_curve[(cal_curve.index >= start) & (cal_curve.index <= end)]
            original_month = original_curve[(original_curve.index >= start) & (original_curve.index <= end)]
            original_ret = total_return(original_month)
            rows.append(
                {
                    "model_variant": model,
                    "month": month,
                    "dominant_hmm_label": group["semantic_state"].mode().iloc[0] if not group.empty else "UNKNOWN",
                    "avg_recovery_confirmation_score": round(float(group["recovery_confirmation_score"].mean()), 4),
                    "dominant_calibrated_posture": group["allocation_posture"].mode().iloc[0] if not group.empty else "UNKNOWN",
                    "monthly_nifty_return_pct": round(total_return(data["NIFTY_BUY_HOLD"]), 4),
                    "monthly_old_pool_a_return_pct": round(total_return(data["OLD_POOL_A_CHAMPION_ONLY"]), 4),
                    "original_hmm_overlay_return_pct": round(original_ret, 4) if pd.notna(original_ret) else np.nan,
                    "calibrated_posture_overlay_return_pct": round(total_return(cal_month), 4),
                }
            )
    return pd.DataFrame(rows)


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
        values = [str(row[col]).replace("|", "\\|") for col in view.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def recommendation(backtest: pd.DataFrame) -> tuple[str, str]:
    h3 = backtest[backtest["variant"] == "HMM_3_STATE_POSTURE_CALIBRATED"]
    h4 = backtest[backtest["variant"] == "HMM_4_STATE_POSTURE_CALIBRATED"]
    old = backtest[backtest["variant"] == "OLD_POOL_A_CHAMPION_ONLY"]
    if h3.empty or old.empty:
        return "SHADOW_ONLY", "Calibration output incomplete."
    best = pd.concat([h3, h4]).sort_values("return_drawdown_score", ascending=False).iloc[0]
    old_row = old.iloc[0]
    if float(best["return_drawdown_score"]) > float(old_row["return_drawdown_score"]) and float(best["max_drawdown_pct"]) > float(old_row["max_drawdown_pct"]):
        return "ADVISOR_CANDIDATE", f"{best['variant']} improves return/DD and drawdown versus Old Pool A, but still needs router-sweep validation."
    return "SHADOW_ONLY", "Calibration did not clearly improve both return/DD and drawdown versus Old Pool A."


def write_report(backtest: pd.DataFrame, monthly: pd.DataFrame, recovery: pd.DataFrame) -> None:
    rec, reason = recommendation(backtest)
    h3 = backtest[backtest["variant"] == "HMM_3_STATE_POSTURE_CALIBRATED"]
    h4 = backtest[backtest["variant"] == "HMM_4_STATE_POSTURE_CALIBRATED"]
    report = [
        "# HMM State-Label And Allocation-Posture Calibration",
        "",
        "Research/diagnostics only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, update Strategy Health, update router logic, or change `approved_universe.json`.",
        "",
        "## 1. Purpose",
        "Separate HMM regime labels from allocation posture so a cautious or post-stress regime can still carry appropriate risk when recovery confirmation is strong.",
        "",
        "## 2. Why Label Is Not Posture",
        "The original HMM labels described hidden market state. They were too cautious in 2023, but the overlay worked because non-bull states still held some Old Pool A exposure. This pass keeps the regime label intact and derives a separate posture from recovery confirmation.",
        "",
        "## 3. Recovery Confirmation Rules",
        "- `FULL_RISK`: 100% Old Pool A.",
        "- `PARTIAL_RISK`: 70% Old Pool A / 30% Defensive Sleeve.",
        "- `DEFENSIVE_TILT`: 40% Old Pool A / 60% Defensive Sleeve.",
        "- `RISK_OFF`: 100% Defensive Sleeve.",
        "- Recovery score uses SMA200, SMA50 slope, 60D/120D momentum, 252D drawdown repair, vol20/vol60, and a 60D higher-high proxy.",
        "",
        "## 4. Overlay Comparison",
        markdown_table(backtest),
        "",
        "## 5. 2023 Monthly Posture Table",
        markdown_table(monthly),
        "",
        "## 6. Calibration Result",
        f"- `HMM_3_STATE_POSTURE_CALIBRATED`: {h3.iloc[0]['total_return_pct'] if not h3.empty else 'NA'}% return, {h3.iloc[0]['max_drawdown_pct'] if not h3.empty else 'NA'}% max DD.",
        f"- `HMM_4_STATE_POSTURE_CALIBRATED`: {h4.iloc[0]['total_return_pct'] if not h4.empty else 'NA'}% return, {h4.iloc[0]['max_drawdown_pct'] if not h4.empty else 'NA'}% max DD.",
        "",
        "## 7. Recommended HMM Status",
        f"Recommendation: **{rec}**.",
        f"Reason: {reason}",
        "Do not promote automatically. Do not update Strategy Health or router logic.",
        "",
        "## 8. Next Task",
        "Run a dedicated HMM posture router-sweep where posture can only act as a soft scaler and must still obey Strategy Health permissions.",
        "",
        "## 9. Output Notes",
        f"Recovery feature rows: **{len(recovery)}**.",
    ]
    (OUT_DIR / "hmm_state_posture_calibration_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    features, states, curves = load_inputs()
    recovery = build_recovery_features(features)
    calibration = build_calibration(states, recovery)
    backtest = build_overlay_backtest(calibration, features, curves)
    monthly = build_monthly_2023(calibration, curves)

    calibration.to_csv(OUT_DIR / "hmm_state_posture_calibration.csv", index=False)
    monthly.to_csv(OUT_DIR / "hmm_state_posture_monthly_2023.csv", index=False)
    recovery.to_csv(OUT_DIR / "hmm_recovery_confirmation_features.csv", index=False)
    backtest.to_csv(OUT_DIR / "hmm_posture_overlay_backtest.csv", index=False)
    write_report(backtest, monthly, recovery)

    rec, reason = recommendation(backtest)
    print("=" * 72)
    print(" HMM State / Posture Calibration")
    print("=" * 72)
    print(f"Recommendation: {rec}")
    print(f"Reason        : {reason}")
    print("Outputs       : reports/hmm_regime/")
    print("No production mutation performed.")


if __name__ == "__main__":
    main()
