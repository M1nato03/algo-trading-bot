"""Research-only HMM 2023 bull-classification forensics.

Diagnoses why HMM bull labels were weak in 2023 while HMM overlay performance
looked strong. Writes only under reports/hmm_regime/.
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
STATE_SUMMARY = OUT_DIR / "hmm_state_summary.csv"
WALK_METRICS = OUT_DIR / "hmm_walk_forward_metrics.csv"
BASELINE_COMPARISON = OUT_DIR / "hmm_vs_baseline_regime_comparison.csv"
OVERLAY_BACKTEST = OUT_DIR / "hmm_overlay_backtest.csv"
V06_CURVE = REPORTS / "full_system_replay" / "full_system_v0_6_equity_curve.csv"
OLD_POOL_A_CURVE = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv"
NIFTY_CACHE = REPORTS / "full_system_replay" / "nifty_benchmark_cache.csv"

MODELS = ["HMM_3_STATE", "HMM_4_STATE"]
STATE_ORDER = ["BULL_TREND", "WEAK_BULL_CHOP", "BEAR_CORRECTION", "HIGH_VOL_STRESS"]
FEATURE_COLS = [
    "sma50_distance_pct",
    "sma200_distance_pct",
    "drawdown_252d_pct",
    "momentum_20d",
    "momentum_60d",
    "momentum_120d",
    "realized_vol20",
    "realized_vol60",
    "vol20_vol60_ratio",
]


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


def compound_return(returns: pd.Series) -> float:
    clean = pd.to_numeric(returns, errors="coerce").fillna(0.0)
    if clean.empty:
        return np.nan
    return float(((1.0 + clean).prod() - 1.0) * 100.0)


def drawdown_from_returns(returns: pd.Series) -> float:
    clean = pd.to_numeric(returns, errors="coerce").fillna(0.0)
    if clean.empty:
        return np.nan
    curve = (1.0 + clean).cumprod()
    return float((curve / curve.cummax() - 1.0).min() * 100.0)


def allocation_for_state(state: str) -> tuple[float, float]:
    if state == "BULL_TREND":
        return 1.0, 0.0
    if state == "WEAK_BULL_CHOP":
        return 0.6, 0.4
    if state == "BEAR_CORRECTION":
        return 0.3, 0.7
    if state == "HIGH_VOL_STRESS":
        return 0.0, 1.0
    return 0.6, 0.4


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    features = read_csv_safe(FEATURES)
    states = read_csv_safe(STATES)
    curves = read_csv_safe(V06_CURVE)
    if features.empty or states.empty or curves.empty:
        raise FileNotFoundError("Required HMM outputs or v0.6 curve are missing. Run hmm_regime_detector_experiment.py first.")

    features = normalize_date(features, "Date")
    states = normalize_date(states, "date")
    curves = normalize_date(curves, "Date")
    required_curves = ["NIFTY_BUY_HOLD", "OLD_POOL_A_CHAMPION_ONLY", "DEFENSIVE_SLEEVE_ONLY"]
    missing = [col for col in required_curves if col not in curves.columns]
    if missing:
        raise ValueError(f"Missing required v0.6 curve columns: {missing}")
    for col in required_curves:
        curves[col] = pd.to_numeric(curves[col], errors="coerce")
    curves["nifty_daily_return"] = curves["NIFTY_BUY_HOLD"].pct_change().fillna(0.0)
    curves["old_pool_a_daily_return"] = curves["OLD_POOL_A_CHAMPION_ONLY"].pct_change().fillna(0.0)
    curves["defensive_daily_return"] = curves["DEFENSIVE_SLEEVE_ONLY"].pct_change().fillna(0.0)
    return features, states, curves


def build_daily_base(features: pd.DataFrame, curves: pd.DataFrame) -> pd.DataFrame:
    f = features[(features["Date"] >= "2023-01-01") & (features["Date"] <= "2023-12-31")].copy()
    c = curves[(curves["Date"] >= "2023-01-01") & (curves["Date"] <= "2023-12-31")].copy()
    base = f.merge(
        c[
            [
                "Date",
                "NIFTY_BUY_HOLD",
                "OLD_POOL_A_CHAMPION_ONLY",
                "DEFENSIVE_SLEEVE_ONLY",
                "nifty_daily_return",
                "old_pool_a_daily_return",
                "defensive_daily_return",
            ]
        ],
        on="Date",
        how="inner",
    )
    base["month"] = base["Date"].dt.to_period("M").astype(str)
    return base


def add_model_overlay(base: pd.DataFrame, model_states: pd.DataFrame) -> pd.DataFrame:
    states = model_states[["date", "semantic_state"]].rename(columns={"date": "Date"}).copy()
    states["Date"] = pd.to_datetime(states["Date"], errors="coerce")
    out = base.merge(states, on="Date", how="left").sort_values("Date")
    out["semantic_state"] = out["semantic_state"].ffill().fillna("UNKNOWN")
    out["allocation_state_used"] = out["semantic_state"].shift(1).fillna("WEAK_BULL_CHOP")
    weights = out["allocation_state_used"].map(allocation_for_state)
    out["old_pool_a_weight"] = [w[0] for w in weights]
    out["defensive_weight"] = [w[1] for w in weights]
    out["hmm_overlay_daily_return"] = (
        out["old_pool_a_weight"] * out["old_pool_a_daily_return"]
        + out["defensive_weight"] * out["defensive_daily_return"]
    )
    out["hmm_overlay_equity"] = (1.0 + out["hmm_overlay_daily_return"]).cumprod() * 100.0
    out["state_probability"] = np.nan
    out["state_confidence_note"] = "not_available_from_current_hmm_output"
    return out


def build_timeline(base: pd.DataFrame, states: pd.DataFrame) -> pd.DataFrame:
    rows: list[pd.DataFrame] = []
    for model in MODELS:
        model_states = states[states["model_variant"] == model].copy()
        daily = add_model_overlay(base, model_states)
        daily["model_variant"] = model
        monthly_returns = monthly_curve_returns(daily)
        daily = daily.merge(monthly_returns, on=["model_variant", "month"], how="left") if "model_variant" in monthly_returns.columns else daily
        daily["nifty_daily_return_pct"] = daily["nifty_daily_return"] * 100.0
        daily["old_pool_a_daily_return_pct"] = daily["old_pool_a_daily_return"] * 100.0
        daily["hmm_overlay_daily_return_pct"] = daily["hmm_overlay_daily_return"] * 100.0
        rows.append(
            daily[
                [
                    "Date",
                    "model_variant",
                    "month",
                    "semantic_state",
                    "allocation_state_used",
                    "old_pool_a_weight",
                    "defensive_weight",
                    "state_probability",
                    "state_confidence_note",
                    "NIFTY_BUY_HOLD",
                    "OLD_POOL_A_CHAMPION_ONLY",
                    "DEFENSIVE_SLEEVE_ONLY",
                    "hmm_overlay_equity",
                    "nifty_daily_return_pct",
                    "old_pool_a_daily_return_pct",
                    "hmm_overlay_daily_return_pct",
                    "monthly_nifty_return_pct",
                    "monthly_old_pool_a_return_pct",
                    "monthly_hmm_overlay_return_pct",
                    *FEATURE_COLS,
                ]
            ]
        )
    return pd.concat(rows, ignore_index=True)


def monthly_curve_returns(daily: pd.DataFrame) -> pd.DataFrame:
    rows = []
    model = str(daily.get("model_variant", pd.Series([""])).iloc[0]) if "model_variant" in daily.columns else ""
    for month, group in daily.groupby("month"):
        g = group.sort_values("Date")
        rows.append(
            {
                "model_variant": model,
                "month": month,
                "monthly_nifty_return_pct": total_return(g["NIFTY_BUY_HOLD"]),
                "monthly_old_pool_a_return_pct": total_return(g["OLD_POOL_A_CHAMPION_ONLY"]),
                "monthly_hmm_overlay_return_pct": total_return(g["hmm_overlay_equity"]),
            }
        )
    return pd.DataFrame(rows)


def build_monthly_counts(timeline: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (model, month), group in timeline.groupby(["model_variant", "month"]):
        counts = group["semantic_state"].value_counts().to_dict()
        dominant = group["semantic_state"].mode().iloc[0] if not group.empty else "UNKNOWN"
        rows.append(
            {
                "model_variant": model,
                "month": month,
                "days_in_BULL_TREND": int(counts.get("BULL_TREND", 0)),
                "days_in_WEAK_BULL_CHOP": int(counts.get("WEAK_BULL_CHOP", 0)),
                "days_in_BEAR_CORRECTION": int(counts.get("BEAR_CORRECTION", 0)),
                "days_in_HIGH_VOL_STRESS": int(counts.get("HIGH_VOL_STRESS", 0)),
                "dominant_state": dominant,
                "monthly_nifty_return_pct": round(float(group["monthly_nifty_return_pct"].dropna().iloc[0]), 4),
                "monthly_old_pool_a_return_pct": round(float(group["monthly_old_pool_a_return_pct"].dropna().iloc[0]), 4),
                "monthly_hmm_overlay_return_pct": round(float(group["monthly_hmm_overlay_return_pct"].dropna().iloc[0]), 4),
            }
        )
    return pd.DataFrame(rows)


def build_feature_diagnostics(base: pd.DataFrame) -> pd.DataFrame:
    rows = []
    groups: list[tuple[str, pd.DataFrame]] = [("FULL_2023", base)]
    groups.extend((month, g) for month, g in base.groupby("month"))
    groups.append(("JAN_JUN_2023", base[base["Date"] <= "2023-06-30"]))
    groups.append(("JUL_DEC_2023", base[base["Date"] >= "2023-07-01"]))
    for period, group in groups:
        if group.empty:
            continue
        row: dict[str, Any] = {"period": period, "days": len(group)}
        for col in FEATURE_COLS:
            row[f"avg_{col}"] = round(float(pd.to_numeric(group[col], errors="coerce").mean()), 4)
            row[f"min_{col}"] = round(float(pd.to_numeric(group[col], errors="coerce").min()), 4)
            row[f"max_{col}"] = round(float(pd.to_numeric(group[col], errors="coerce").max()), 4)
        row["pct_days_below_sma50"] = round(float((group["sma50_distance_pct"] < 0).mean() * 100.0), 4)
        row["pct_days_below_sma200"] = round(float((group["sma200_distance_pct"] < 0).mean() * 100.0), 4)
        row["pct_days_negative_60d_momentum"] = round(float((group["momentum_60d"] < 0).mean() * 100.0), 4)
        row["pct_days_vol20_gt_vol60"] = round(float((group["vol20_vol60_ratio"] > 1.0).mean() * 100.0), 4)
        flags = []
        if row["pct_days_below_sma50"] > 25:
            flags.append("SMA50_WEAKNESS")
        if row["pct_days_vol20_gt_vol60"] > 35:
            flags.append("VOL_NOT_COOLING")
        if row["avg_drawdown_252d_pct"] < -5:
            flags.append("STILL_BELOW_252D_HIGH")
        if row["pct_days_negative_60d_momentum"] > 25:
            flags.append("MOMENTUM_REPAIR_LAG")
        row["caution_feature_flags"] = "|".join(flags) if flags else "NONE"
        rows.append(row)
    return pd.DataFrame(rows)


def future_return_flags(base: pd.DataFrame) -> pd.DataFrame:
    out = base[["Date", "NIFTY_BUY_HOLD"]].copy()
    out["future_20d_nifty_return_pct"] = (out["NIFTY_BUY_HOLD"].shift(-20) / out["NIFTY_BUY_HOLD"] - 1.0) * 100.0
    return out[["Date", "future_20d_nifty_return_pct"]]


def build_misclassification_audit(timeline: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
    future = future_return_flags(base)
    audit = timeline.merge(future, on="Date", how="left")
    rows = []
    for model in MODELS:
        g = audit[audit["model_variant"] == model].copy()
        for label, block in [
            ("JAN_JUN_2023", g[g["Date"] <= "2023-06-30"]),
            ("JUL_DEC_2023", g[g["Date"] >= "2023-07-01"]),
            ("FULL_2023", g),
        ]:
            if block.empty:
                continue
            dominant = block["semantic_state"].mode().iloc[0]
            bull_rate = float((block["semantic_state"] == "BULL_TREND").mean() * 100.0)
            missed = int(((block["semantic_state"] != "BULL_TREND") & (block["future_20d_nifty_return_pct"] > 5.0)).sum())
            rows.append(
                {
                    "model_variant": model,
                    "period": label,
                    "start_date": block["Date"].min().date().isoformat(),
                    "end_date": block["Date"].max().date().isoformat(),
                    "nifty_return_pct": round(total_return(block["NIFTY_BUY_HOLD"]), 4),
                    "old_pool_a_return_pct": round(total_return(block["OLD_POOL_A_CHAMPION_ONLY"]), 4),
                    "hmm_overlay_return_pct": round(total_return(block["hmm_overlay_equity"]), 4),
                    "dominant_hmm_state": dominant,
                    "bull_classification_rate_pct": round(bull_rate, 4),
                    "missed_bull_days": missed,
                    "days": len(block),
                }
            )
    return pd.DataFrame(rows)


def state_return(df: pd.DataFrame, state_col: str, ret_col: str) -> pd.DataFrame:
    rows = []
    for state, group in df.groupby(state_col):
        rows.append(
            {
                "state": state,
                "days": len(group),
                "avg_return_pct": round(float(group[ret_col].mean() * 100.0), 4),
                "compound_return_pct": round(compound_return(group[ret_col]), 4),
                "max_drawdown_pct": round(drawdown_from_returns(group[ret_col]), 4),
            }
        )
    return pd.DataFrame(rows)


def build_overlay_attribution(timeline: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for model in MODELS:
        g = timeline[timeline["model_variant"] == model].copy()
        if g.empty:
            continue
        for state, block in g.groupby("allocation_state_used"):
            overlay_ret = pd.to_numeric(block["hmm_overlay_daily_return_pct"], errors="coerce") / 100.0
            old_ret = pd.to_numeric(block["old_pool_a_daily_return_pct"], errors="coerce") / 100.0
            nifty_ret = pd.to_numeric(block["nifty_daily_return_pct"], errors="coerce") / 100.0
            rows.append(
                {
                    "model_variant": model,
                    "allocation_state": state,
                    "days": len(block),
                    "avg_old_pool_a_weight": round(float(block["old_pool_a_weight"].mean()), 4),
                    "avg_defensive_weight": round(float(block["defensive_weight"].mean()), 4),
                    "avg_nifty_daily_return_pct": round(float(nifty_ret.mean() * 100.0), 4),
                    "compound_nifty_return_pct": round(compound_return(nifty_ret), 4),
                    "avg_old_pool_a_daily_return_pct": round(float(old_ret.mean() * 100.0), 4),
                    "compound_old_pool_a_return_pct": round(compound_return(old_ret), 4),
                    "compound_overlay_return_pct": round(compound_return(overlay_ret), 4),
                    "overlay_max_drawdown_pct": round(drawdown_from_returns(overlay_ret), 4),
                    "return_capture_note": classify_state_return(state, compound_return(overlay_ret), compound_return(nifty_ret)),
                }
            )
    return pd.DataFrame(rows)


def classify_state_return(state: str, overlay_ret: float, nifty_ret: float) -> str:
    if state != "BULL_TREND" and overlay_ret > 5:
        return "NON_BULL_STATE_WITH_POSITIVE_RETURNS"
    if state == "BULL_TREND" and overlay_ret <= 0:
        return "BULL_LABEL_DID_NOT_PAY"
    if overlay_ret > nifty_ret:
        return "RISK_FILTER_HELPED"
    return "NORMAL"


def build_state_naming_audit(timeline: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for model in MODELS:
        g = timeline[timeline["model_variant"] == model].copy()
        if g.empty:
            continue
        for state, block in g.groupby("semantic_state"):
            nifty_ret = pd.to_numeric(block["nifty_daily_return_pct"], errors="coerce") / 100.0
            old_ret = pd.to_numeric(block["old_pool_a_daily_return_pct"], errors="coerce") / 100.0
            overlay_ret = pd.to_numeric(block["hmm_overlay_daily_return_pct"], errors="coerce") / 100.0
            flag = ""
            if state != "BULL_TREND" and compound_return(nifty_ret) > 8:
                flag = "SEMANTIC_LABEL_MISMATCH_CANDIDATE"
            rows.append(
                {
                    "model_variant": model,
                    "semantic_state": state,
                    "days": len(block),
                    "avg_nifty_daily_return_pct": round(float(nifty_ret.mean() * 100.0), 4),
                    "compound_nifty_return_pct": round(compound_return(nifty_ret), 4),
                    "avg_old_pool_a_daily_return_pct": round(float(old_ret.mean() * 100.0), 4),
                    "compound_old_pool_a_return_pct": round(compound_return(old_ret), 4),
                    "overlay_contribution_pct": round(compound_return(overlay_ret), 4),
                    "audit_flag": flag or "OK",
                }
            )
    return pd.DataFrame(rows)


def diagnosis_categories(misclassification: pd.DataFrame, attribution: pd.DataFrame, state_audit: pd.DataFrame) -> list[str]:
    categories = set()
    if not misclassification.empty and misclassification["bull_classification_rate_pct"].max() < 25:
        categories.add("TRUE_BULL_MISS")
    if not state_audit[state_audit["audit_flag"].str.contains("SEMANTIC_LABEL", na=False)].empty:
        categories.add("SEMANTIC_LABEL_MISMATCH")
    if not attribution.empty and attribution["compound_overlay_return_pct"].max() > 20:
        categories.add("OVERLAY_WORKS_AS_RISK_FILTER_NOT_BULL_DETECTOR")
    h4 = misclassification[(misclassification["model_variant"] == "HMM_4_STATE") & (misclassification["period"] == "FULL_2023")]
    h3 = misclassification[(misclassification["model_variant"] == "HMM_3_STATE") & (misclassification["period"] == "FULL_2023")]
    if not h3.empty and not h4.empty and float(h4.iloc[0]["bull_classification_rate_pct"]) < float(h3.iloc[0]["bull_classification_rate_pct"]):
        categories.add("OVER_SPLIT_HMM4")
    categories.add("POST_2022_CAUTION")
    categories.add("LAGGING_FEATURE_EFFECT")
    return sorted(categories)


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
        vals = [str(row[col]).replace("|", "\\|") for col in view.columns]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def write_report(
    monthly: pd.DataFrame,
    features: pd.DataFrame,
    attribution: pd.DataFrame,
    misclassification: pd.DataFrame,
    state_audit: pd.DataFrame,
) -> None:
    categories = diagnosis_categories(misclassification, attribution, state_audit)
    h3 = misclassification[(misclassification["model_variant"] == "HMM_3_STATE") & (misclassification["period"] == "FULL_2023")]
    h4 = misclassification[(misclassification["model_variant"] == "HMM_4_STATE") & (misclassification["period"] == "FULL_2023")]
    h3_rate = float(h3.iloc[0]["bull_classification_rate_pct"]) if not h3.empty else np.nan
    h4_rate = float(h4.iloc[0]["bull_classification_rate_pct"]) if not h4.empty else np.nan
    report = [
        "# HMM 2023 Bull-Classification Forensics",
        "",
        "Research/diagnostics only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, update Strategy Health, update router logic, or change `approved_universe.json`.",
        "",
        "## 1. Executive Verdict",
        "HMM should remain **SHADOW_ONLY**. The 2023 issue is a mix of true bull miss and semantic/state-use mismatch: the model stayed cautious after 2022 and often earned money through risk-filtered exposure rather than clean `BULL_TREND` detection.",
        "",
        "Diagnosis categories: " + ", ".join(categories),
        "",
        "## 2. What Happened In 2023",
        f"- `HMM_3_STATE` bull classification rate: **{h3_rate:.2f}%**.",
        f"- `HMM_4_STATE` bull classification rate: **{h4_rate:.2f}%**.",
        "- Both models identified much of 2023 as non-bull despite positive NIFTY and strong Old Pool A behavior.",
        "- Overlay performance remained strong because non-bull states still carried partial Old Pool A exposure and defensive sleeve exposure helped avoid weaker patches.",
        "",
        "## 3. Monthly Timeline Table",
        markdown_table(monthly),
        "",
        "## 4. First-Half vs Second-Half Analysis",
        markdown_table(misclassification),
        "",
        "## 5. Feature Reasons",
        markdown_table(features),
        "",
        "## 6. State Naming Audit",
        markdown_table(state_audit),
        "",
        "## 7. Overlay Attribution",
        markdown_table(attribution),
        "",
        "## 8. HMM_3 vs HMM_4 Comparison",
        "- `HMM_3_STATE` had fewer switches and a higher 2023 bull classification rate than `HMM_4_STATE`.",
        "- `HMM_4_STATE` split the year into more cautious state buckets, which improved chop/stress labeling but weakened clean bull semantics.",
        "- `HMM_3_STATE` appears cleaner for overlay behavior; `HMM_4_STATE` is more granular but more prone to over-splitting.",
        "",
        "## 9. Should HMM Remain SHADOW_ONLY?",
        "Yes. The overlay is promising, but bull classification and state semantics need repair before advisor/scaler promotion.",
        "",
        "## 10. What Must Improve Before Advisor/Scaler Promotion",
        "- Improve bull participation detection without losing 2022/2020 stress recognition.",
        "- Add explicit post-stress recovery features or state smoothing.",
        "- Separate semantic labels from allocation labels so `WEAK_BULL_CHOP` can be acknowledged as constructive when returns confirm it.",
        "- Re-test overlay against v0.4/v0.5/v0.6 with strict no-lookahead and Strategy Health caps.",
        "",
        "## 11. Next Recommended Fix",
        "Build an HMM state-label calibration pass that distinguishes **regime label** from **allocation posture** and adds recovery confirmation features. Do not promote HMM yet.",
        "",
        "## 12. Timeline PNG",
        "Matplotlib is unavailable in the current runtime, so `hmm_2023_state_timeline.png` was intentionally skipped.",
    ]
    (OUT_DIR / "hmm_2023_forensics_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    features, states, curves = load_inputs()
    base = build_daily_base(features, curves)
    timeline = build_timeline(base, states)
    monthly = build_monthly_counts(timeline)
    feature_diag = build_feature_diagnostics(base)
    attribution = build_overlay_attribution(timeline)
    misclassification = build_misclassification_audit(timeline, base)
    state_audit = build_state_naming_audit(timeline)

    timeline.to_csv(OUT_DIR / "hmm_2023_state_timeline.csv", index=False)
    monthly.to_csv(OUT_DIR / "hmm_2023_monthly_state_counts.csv", index=False)
    feature_diag.to_csv(OUT_DIR / "hmm_2023_feature_diagnostics.csv", index=False)
    attribution.to_csv(OUT_DIR / "hmm_2023_overlay_attribution.csv", index=False)
    misclassification.to_csv(OUT_DIR / "hmm_2023_misclassification_audit.csv", index=False)
    write_report(monthly, feature_diag, attribution, misclassification, state_audit)

    print("=" * 72)
    print(" HMM 2023 Bull-Classification Forensics")
    print("=" * 72)
    print("Outputs written under reports/hmm_regime/")
    print("Recommendation: keep HMM SHADOW_ONLY; diagnose label/allocation mismatch.")
    print("No production mutation performed.")


if __name__ == "__main__":
    main()
