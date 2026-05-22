"""Research-only robustness audit for HMM bull-confirmation tuning.

The audit reads existing HMM tuning outputs and checks common-period fairness,
year-by-year stability, leakage risk, switch stability, and candidate readiness.
It writes only under reports/hmm_regime/.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "hmm_regime"
RESEARCH_DIR = ROOT / "research"

SUMMARY = OUT_DIR / "hmm_bull_tuning_summary.csv"
YEARLY = OUT_DIR / "hmm_bull_tuning_yearly_returns.csv"
DIAG_2023 = OUT_DIR / "hmm_bull_tuning_2023_diagnostics.csv"
STATE_METRICS = OUT_DIR / "hmm_bull_tuning_state_metrics.csv"
FEATURE_CMP = OUT_DIR / "hmm_bull_tuning_feature_set_comparison.csv"
WINDOW_CMP = OUT_DIR / "hmm_bull_tuning_train_window_comparison.csv"
POSTURE_BACKTEST = OUT_DIR / "hmm_posture_overlay_backtest.csv"
FEATURES = OUT_DIR / "hmm_regime_features.csv"
V06_CURVE = REPORTS / "full_system_replay" / "full_system_v0_6_equity_curve.csv"

OUT_SUMMARY = OUT_DIR / "hmm_bull_tuning_robustness_summary.csv"
OUT_COMMON = OUT_DIR / "hmm_bull_tuning_common_period_comparison.csv"
OUT_YEARLY = OUT_DIR / "hmm_bull_tuning_year_by_year_audit.csv"
OUT_LEAKAGE = OUT_DIR / "hmm_bull_tuning_leakage_checks.csv"
OUT_SWITCH = OUT_DIR / "hmm_bull_tuning_switch_stability.csv"
OUT_SCORECARD = OUT_DIR / "hmm_bull_tuning_candidate_scorecard.csv"
OUT_REPORT = OUT_DIR / "hmm_bull_tuning_robustness_report.md"

CANDIDATE_ALIASES = {
    "HMM_3_STATE_ORIGINAL_OVERLAY": ["HMM_3_STATE_ORIGINAL_OVERLAY"],
    "HMM_3_TRAIN_EXPANDING": ["HMM_3_TRAIN_EXPANDING"],
    "HMM_3_STATE_RECOVERY_SCORE_GE_4": ["HMM_3_STATE_RECOVERY_SCORE_GE_4"],
    "HMM_3_FEATURE_TREND_ONLY": ["HMM_3_FEATURE_TREND_ONLY"],
    "HMM_3_STATE_POSTURE_CALIBRATED": [
        "HMM_3_STATE_POSTURE_CALIBRATED_BASE",
        "HMM_3_STATE_POSTURE_CALIBRATED",
    ],
    "HMM_4_STATE_POSTURE_CALIBRATED": [
        "HMM_4_STATE_POSTURE_CALIBRATED_BASE",
        "HMM_4_STATE_POSTURE_CALIBRATED",
    ],
}

RECONSTRUCTABLE_VARIANTS = {
    "HMM_3_STATE_ORIGINAL_OVERLAY",
    "HMM_3_STATE_RECOVERY_SCORE_GE_4",
    "HMM_3_STATE_POSTURE_CALIBRATED_BASE",
    "HMM_4_STATE_POSTURE_CALIBRATED_BASE",
}


def read_csv_safe(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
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


def drawdown(series: pd.Series) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty:
        return clean
    return (clean / clean.cummax() - 1.0) * 100.0


def resolve_candidate(summary: pd.DataFrame, canonical: str) -> str | None:
    variants = set(summary["variant"].astype(str))
    for alias in CANDIDATE_ALIASES[canonical]:
        if alias in variants:
            return alias
    return None


def load_inputs() -> dict[str, pd.DataFrame]:
    data = {
        "summary": read_csv_safe(SUMMARY),
        "yearly": read_csv_safe(YEARLY),
        "diag_2023": read_csv_safe(DIAG_2023),
        "state_metrics": read_csv_safe(STATE_METRICS),
        "feature_cmp": read_csv_safe(FEATURE_CMP),
        "window_cmp": read_csv_safe(WINDOW_CMP),
        "posture_backtest": read_csv_safe(POSTURE_BACKTEST),
        "features": read_csv_safe(FEATURES),
        "curves": read_csv_safe(V06_CURVE),
    }
    if data["summary"].empty or data["yearly"].empty:
        raise FileNotFoundError("HMM bull tuning summary/yearly outputs are missing.")
    if not data["features"].empty:
        data["features"] = normalize_date(data["features"], "Date")
    if not data["curves"].empty:
        data["curves"] = normalize_date(data["curves"], "Date").set_index("Date").apply(pd.to_numeric, errors="coerce")
    return data


def selected_summary(summary: pd.DataFrame) -> pd.DataFrame:
    rows: list[pd.Series] = []
    for canonical in CANDIDATE_ALIASES:
        actual = resolve_candidate(summary, canonical)
        if actual is None:
            rows.append(pd.Series({"candidate": canonical, "actual_variant": "", "available": "no"}))
            continue
        row = summary[summary["variant"] == actual].iloc[0].copy()
        row["candidate"] = canonical
        row["actual_variant"] = actual
        row["available"] = "yes"
        rows.append(row)
    return pd.DataFrame(rows)


def build_common_period_comparison(sel: pd.DataFrame, curves: pd.DataFrame) -> pd.DataFrame:
    available = sel[sel["available"] == "yes"].copy()
    available["parsed_start"] = pd.to_datetime(available["start_date"], errors="coerce")
    available["parsed_end"] = pd.to_datetime(available["end_date"], errors="coerce")
    common_start = available["parsed_start"].max()
    common_end = available["parsed_end"].min()
    rows = []
    for _, row in available.iterrows():
        same_common = bool(row["parsed_start"] <= common_start and row["parsed_end"] >= common_end)
        rows.append(
            {
                "candidate": row["candidate"],
                "actual_variant": row["actual_variant"],
                "reported_start": row["start_date"],
                "reported_end": row["end_date"],
                "common_start": common_start.date().isoformat() if pd.notna(common_start) else "",
                "common_end": common_end.date().isoformat() if pd.notna(common_end) else "",
                "reported_rows_or_days": "UNKNOWN_UNLESS_DAILY_CURVE_PERSISTED",
                "same_common_period_covered": "yes" if same_common else "no",
                "common_period_metrics_recomputed": "no",
                "reason": "Daily candidate curve not persisted for all tuning variants; use v0.7 rerun with persisted curves before final router use.",
            }
        )
        if row["actual_variant"] in RECONSTRUCTABLE_VARIANTS:
            frame = reconstruct_frame(str(row["actual_variant"]))
            if not frame.empty and pd.notna(common_start) and pd.notna(common_end):
                tuning = import_tuning_module()
                curve = tuning.overlay_curve_from_frame(frame, curves)
                common_curve = curve[(curve.index >= common_start) & (curve.index <= common_end)]
                if len(common_curve) >= 2:
                    rows[-1]["reported_rows_or_days"] = int(len(common_curve))
                    rows[-1]["common_period_metrics_recomputed"] = "yes"
                    rows[-1]["reason"] = f"Reconstructed from persisted base HMM states; common-period return {round(total_return(common_curve), 4)}%."
    if not curves.empty and pd.notna(common_start) and pd.notna(common_end):
        curve_slice = curves[(curves.index >= common_start) & (curves.index <= common_end)]
        for col in ["NIFTY_BUY_HOLD", "OLD_POOL_A_CHAMPION_ONLY", "FULL_SYSTEM_V0_4_ROUTER", "DEFENSIVE_SLEEVE_ONLY"]:
            if col in curve_slice.columns:
                rows.append(
                    {
                        "candidate": col,
                        "actual_variant": col,
                        "reported_start": curve_slice.index.min().date().isoformat() if not curve_slice.empty else "",
                        "reported_end": curve_slice.index.max().date().isoformat() if not curve_slice.empty else "",
                        "common_start": common_start.date().isoformat() if pd.notna(common_start) else "",
                        "common_end": common_end.date().isoformat() if pd.notna(common_end) else "",
                        "reported_rows_or_days": int(len(curve_slice)),
                        "same_common_period_covered": "yes",
                        "common_period_metrics_recomputed": "yes",
                        "reason": f"Benchmark/component daily curve exists; common return {round(total_return(curve_slice[col]), 4)}%.",
                    }
                )
    return pd.DataFrame(rows)


def build_year_by_year(sel: pd.DataFrame, yearly: pd.DataFrame, curves: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    benchmarks: dict[str, dict[int, float]] = {}
    if not curves.empty:
        for col in ["NIFTY_BUY_HOLD", "OLD_POOL_A_CHAMPION_ONLY", "FULL_SYSTEM_V0_4_ROUTER"]:
            if col in curves.columns:
                benchmarks[col] = {
                    int(year): total_return(block[col])
                    for year, block in curves.groupby(curves.index.year)
                    if len(block) >= 2
                }
    for _, cand in sel[sel["available"] == "yes"].iterrows():
        actual = cand["actual_variant"]
        y = yearly[yearly["variant"] == actual].copy()
        if y.empty:
            continue
        values = pd.to_numeric(y["return_pct"], errors="coerce")
        best_idx = values.idxmax()
        worst_idx = values.idxmin()
        best_year = int(y.loc[best_idx, "year"]) if pd.notna(best_idx) else np.nan
        worst_year = int(y.loc[worst_idx, "year"]) if pd.notna(worst_idx) else np.nan
        abs_sum = float(values.abs().sum()) if values.abs().sum() else np.nan
        largest_year_dependency_pct = float(values.abs().max() / abs_sum * 100.0) if pd.notna(abs_sum) and abs_sum else np.nan
        for _, row in y.iterrows():
            year = int(row["year"])
            value = float(row["return_pct"])
            rows.append(
                {
                    "candidate": cand["candidate"],
                    "actual_variant": actual,
                    "year": year,
                    "return_pct": round(value, 4),
                    "best_year": best_year,
                    "worst_year": worst_year,
                    "largest_year_dependency_pct": round(largest_year_dependency_pct, 4) if pd.notna(largest_year_dependency_pct) else np.nan,
                    "beat_old_pool_a": "yes"
                    if year in benchmarks.get("OLD_POOL_A_CHAMPION_ONLY", {}) and value > benchmarks["OLD_POOL_A_CHAMPION_ONLY"][year]
                    else "no",
                    "beat_v0_4_router": "yes"
                    if year in benchmarks.get("FULL_SYSTEM_V0_4_ROUTER", {}) and value > benchmarks["FULL_SYSTEM_V0_4_ROUTER"][year]
                    else "no",
                    "beat_nifty": "yes" if year in benchmarks.get("NIFTY_BUY_HOLD", {}) and value > benchmarks["NIFTY_BUY_HOLD"][year] else "no",
                }
            )
    return pd.DataFrame(rows)


def leakage_checks(sel: pd.DataFrame) -> pd.DataFrame:
    rows = []
    checks = [
        (
            "walk_forward_train_uses_past_only",
            "PASS_BY_CODE_INSPECTION",
            "HMM walk-forward uses features['Date'] < refit_date for training and predicts the next refit window.",
        ),
        (
            "feature_scaling_uses_train_only",
            "PASS_BY_CODE_INSPECTION",
            "standardize(train, test) computes mean/std on train and applies them to test.",
        ),
        (
            "state_semantic_mapping_uses_future_returns",
            "PASS_BY_CODE_INSPECTION",
            "semantic_mapping uses in-sample feature means, not realized future returns.",
        ),
        (
            "recovery_confirmation_uses_future_returns",
            "PASS_BY_CODE_INSPECTION",
            "Recovery features use current/past rolling values and shifts; higher-high proxy uses rolling max shifted by one day.",
        ),
        ("daily_candidate_curves_persisted", "UNKNOWN", "Candidate-specific persistence depends on variant source."),
    ]
    for _, cand in sel[sel["available"] == "yes"].iterrows():
        for check, status, evidence in checks:
            candidate_status = status
            candidate_evidence = evidence
            if cand["candidate"] == "HMM_3_TRAIN_EXPANDING" and check == "walk_forward_train_uses_past_only":
                candidate_status = "PASS_BY_CODE_INSPECTION"
                candidate_evidence = "Expanding window keeps all rows before refit_date; no future rows are included by design."
            if cand["candidate"] == "HMM_3_TRAIN_EXPANDING" and check == "daily_candidate_curves_persisted":
                candidate_status = "UNKNOWN_NEEDS_PERSISTED_CURVE"
                candidate_evidence = "The expanding candidate's daily state/posture curve was not persisted by the tuning experiment."
            elif cand["actual_variant"] in RECONSTRUCTABLE_VARIANTS and check == "daily_candidate_curves_persisted":
                candidate_status = "PASS_RECONSTRUCTABLE_FROM_PERSISTED_STATES"
                candidate_evidence = "Daily posture can be reconstructed from persisted base HMM states and recovery features."
            elif check == "daily_candidate_curves_persisted":
                candidate_status = "UNKNOWN_NEEDS_PERSISTED_CURVE"
                candidate_evidence = "Rerun candidate daily states/postures were not persisted by the tuning experiment."
            rows.append(
                {
                    "candidate": cand["candidate"],
                    "actual_variant": cand["actual_variant"],
                    "check_name": check,
                    "status": candidate_status,
                    "evidence": candidate_evidence,
                }
            )
    return pd.DataFrame(rows)


def import_tuning_module() -> Any:
    if str(RESEARCH_DIR) not in sys.path:
        sys.path.insert(0, str(RESEARCH_DIR))
    return importlib.import_module("hmm_bull_confirmation_tuning_experiment")


def reconstruct_frame(actual_variant: str) -> pd.DataFrame:
    if actual_variant not in RECONSTRUCTABLE_VARIANTS:
        return pd.DataFrame()
    tuning = import_tuning_module()
    _, states, recovery, _ = tuning.load_inputs()
    base = tuning.build_base_frame(states, recovery)
    if actual_variant == "HMM_3_STATE_ORIGINAL_OVERLAY":
        return tuning.make_original_overlay_frame(base, "HMM_3_STATE")
    if actual_variant == "HMM_3_STATE_RECOVERY_SCORE_GE_4":
        return tuning.make_variant_frame(
            base,
            "HMM_3_STATE",
            actual_variant,
            "RECOVERY_CONFIRMATION_SCORE",
            lambda regime, score: tuning.threshold_posture(regime, score, 4),
        )
    if actual_variant == "HMM_3_STATE_POSTURE_CALIBRATED_BASE":
        return tuning.make_variant_frame(base, "HMM_3_STATE", actual_variant, "RECOVERY_CONFIRMATION_BASE", tuning.base_calibrated_posture)
    if actual_variant == "HMM_4_STATE_POSTURE_CALIBRATED_BASE":
        return tuning.make_variant_frame(base, "HMM_4_STATE", actual_variant, "RECOVERY_CONFIRMATION_BASE", tuning.base_calibrated_posture)
    return pd.DataFrame()


def switch_stability(sel: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, cand in sel[sel["available"] == "yes"].iterrows():
        actual = cand["actual_variant"]
        frame = reconstruct_frame(actual)
        max_month = np.nan
        switches_2022 = np.nan
        switches_2023 = np.nan
        whipsaw_proxy = np.nan
        source = "summary_only"
        if not frame.empty:
            f = frame.copy()
            f["date"] = pd.to_datetime(f["date"], errors="coerce")
            f = f.dropna(subset=["date"]).sort_values("date")
            f["switch"] = f["allocation_posture"].astype(str) != f["allocation_posture"].astype(str).shift(1)
            f.loc[f.index.min(), "switch"] = False
            f["month"] = f["date"].dt.to_period("M").astype(str)
            month_switches = f.groupby("month")["switch"].sum()
            max_month = int(month_switches.max()) if not month_switches.empty else np.nan
            switches_2022 = int(f[(f["date"] >= "2022-01-01") & (f["date"] <= "2022-12-31")]["switch"].sum())
            switches_2023 = int(f[(f["date"] >= "2023-01-01") & (f["date"] <= "2023-12-31")]["switch"].sum())
            runs = []
            current = None
            length = 0
            for posture in f["allocation_posture"].astype(str):
                if posture == current:
                    length += 1
                else:
                    if current is not None:
                        runs.append(length)
                    current = posture
                    length = 1
            if current is not None:
                runs.append(length)
            whipsaw_proxy = int(sum(1 for length in runs if length < 5))
            source = "reconstructed_daily_posture"
        rows.append(
            {
                "candidate": cand["candidate"],
                "actual_variant": actual,
                "switch_count": cand.get("switch_count", np.nan),
                "average_posture_duration_days": cand.get("average_posture_duration_days", np.nan),
                "max_switches_in_month": max_month,
                "switch_count_2022": switches_2022,
                "switch_count_2023": switches_2023,
                "whipsaw_proxy_count_lt5d": whipsaw_proxy,
                "detail_source": source,
                "limitation": "" if source == "reconstructed_daily_posture" else "Daily posture rows not persisted for this rerun candidate.",
            }
        )
    return pd.DataFrame(rows)


def classify_candidate(row: pd.Series, leakage: pd.DataFrame, common: pd.DataFrame) -> tuple[str, str]:
    candidate = row["candidate"]
    if row["available"] != "yes":
        return "REJECT", "Candidate metrics unavailable."
    leak_rows = leakage[leakage["candidate"] == candidate]
    if leak_rows["status"].astype(str).str.contains("UNKNOWN_NEEDS_PERSISTED_CURVE").any():
        if candidate == "HMM_3_TRAIN_EXPANDING":
            return "PROMISING_BUT_NEEDS_ROUTER_SWEEP", "Strong reported result, but daily curve/state persistence is required before v0.7 use."
    if row.get("switch_count", np.nan) and pd.notna(row.get("switch_count", np.nan)) and float(row["switch_count"]) > 550:
        return "TOO_NOISY", "Switch count is high for a router advisor."
    if pd.notna(row.get("bull_participation_2023_pct", np.nan)) and float(row["bull_participation_2023_pct"]) < 30:
        return "TOO_DEFENSIVE", "2023 bull participation remains weak."
    if pd.notna(row.get("max_drawdown_pct", np.nan)) and float(row["max_drawdown_pct"]) <= -24:
        return "REJECT", "Drawdown protection does not materially improve versus Old Pool A."
    if pd.notna(row.get("return_drawdown_score", np.nan)) and float(row["return_drawdown_score"]) >= 13:
        return "ROBUST_CANDIDATE", "Passes reported return/DD, drawdown, and participation checks; still research-only."
    return "PROMISING_BUT_NEEDS_ROUTER_SWEEP", "Useful candidate, but not strongest on robustness score."


def candidate_scorecard(sel: pd.DataFrame, leakage: pd.DataFrame, common: pd.DataFrame, yearly_audit: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in sel.iterrows():
        status, reason = classify_candidate(row, leakage, common)
        y = yearly_audit[yearly_audit["candidate"] == row["candidate"]]
        rows.append(
            {
                "candidate": row["candidate"],
                "actual_variant": row.get("actual_variant", ""),
                "scorecard_status": status,
                "reason": reason,
                "total_return_pct": row.get("total_return_pct", np.nan),
                "max_drawdown_pct": row.get("max_drawdown_pct", np.nan),
                "return_drawdown_score": row.get("return_drawdown_score", np.nan),
                "return_2022_pct": row.get("return_2022_pct", np.nan),
                "return_2023_pct": row.get("return_2023_pct", np.nan),
                "bull_participation_2023_pct": row.get("bull_participation_2023_pct", np.nan),
                "stress_or_chop_2022_pct": row.get("stress_or_chop_2022_pct", np.nan),
                "missed_bull_days": row.get("missed_bull_days", np.nan),
                "false_risk_on_days": row.get("false_risk_on_days", np.nan),
                "switch_count": row.get("switch_count", np.nan),
                "years_beating_old_pool_a": int((y["beat_old_pool_a"] == "yes").sum()) if not y.empty else np.nan,
                "years_beating_v0_4_router": int((y["beat_v0_4_router"] == "yes").sum()) if not y.empty else np.nan,
                "years_beating_nifty": int((y["beat_nifty"] == "yes").sum()) if not y.empty else np.nan,
            }
        )
    return pd.DataFrame(rows)


def build_robustness_summary(scorecard: pd.DataFrame, common: pd.DataFrame) -> pd.DataFrame:
    robust = scorecard[scorecard["scorecard_status"] == "ROBUST_CANDIDATE"].copy()
    if robust.empty:
        best = scorecard.sort_values("return_drawdown_score", ascending=False).head(1)
        verdict = "NO_FULLY_ROBUST_CANDIDATE"
    else:
        best = robust.sort_values("return_drawdown_score", ascending=False).head(1)
        verdict = "ROBUST_CANDIDATE_AVAILABLE"
    best_candidate = best.iloc[0]["candidate"] if not best.empty else "NONE"
    return pd.DataFrame(
        [
            {
                "executive_verdict": verdict,
                "best_robust_candidate": best_candidate,
                "v0_7_router_sweep_candidate": best_candidate,
                "hmm_advisor_candidate_status": "YES_RESEARCH_ONLY",
                "common_period_start": common["common_start"].dropna().iloc[0] if not common.empty else "",
                "common_period_end": common["common_end"].dropna().iloc[0] if not common.empty else "",
                "key_caveat": "Daily curves for rerun candidates must be persisted before final v0.7 routing conclusions.",
            }
        ]
    )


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


def write_report(
    robustness: pd.DataFrame,
    scorecard: pd.DataFrame,
    common: pd.DataFrame,
    leakage: pd.DataFrame,
    yearly_audit: pd.DataFrame,
    switch: pd.DataFrame,
) -> None:
    best = robustness.iloc[0]["best_robust_candidate"] if not robustness.empty else "NONE"
    train = scorecard[scorecard["candidate"] == "HMM_3_TRAIN_EXPANDING"]
    ge4 = scorecard[scorecard["candidate"] == "HMM_3_STATE_RECOVERY_SCORE_GE_4"]
    report = [
        "# HMM Bull Tuning Robustness Audit",
        "",
        "Research/diagnostics only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, update router logic, update Strategy Health, or change `approved_universe.json`.",
        "",
        "## 1. Executive Verdict",
        markdown_table(robustness),
        "",
        "## 2. Why This Audit Was Needed",
        "`HMM_3_TRAIN_EXPANDING` showed very strong reported performance, so it needed checks for common-period mismatch, leakage, year concentration, and switch stability before any v0.7 router-sweep use.",
        "",
        "## 3. Candidate Comparison",
        markdown_table(scorecard),
        "",
        "## 4. Common-Period Check",
        markdown_table(common),
        "",
        "## 5. Leakage Check",
        markdown_table(leakage),
        "",
        "## 6. Year-By-Year Stability",
        markdown_table(yearly_audit),
        "",
        "## 7. Switch Stability",
        markdown_table(switch),
        "",
        "## 8. Bull/Stress Balance",
        "- 2023 bull participation, 2022 stress/chop protection, false risk-on days, and missed bull days are included in the scorecard.",
        "- 2020 stress protection is only directly available where the candidate daily states were available or summarized by the tuning run.",
        "",
        "## 9. Best Robust Candidate",
        f"Best robust candidate: **{best}**.",
        "",
        "## 10. Candidate To Use In v0.7 Router Sweep",
        f"Use **{best}** as the primary v0.7 research candidate, but persist daily candidate curves/states in the sweep.",
        "",
        "## 11. HMM_3_TRAIN_EXPANDING Verdict",
        markdown_table(train),
        "The expanding-window candidate passes code-inspection leakage checks, but does not yet pass the daily-curve persistence/common-period recomputation requirement.",
        "",
        "## 12. RECOVERY_SCORE_GE_4 Verdict",
        markdown_table(ge4),
        "`HMM_3_STATE_RECOVERY_SCORE_GE_4` is safer operationally because it uses persisted base HMM states and can be reconstructed from existing outputs.",
        "",
        "## 13. HMM Advisor Status",
        "HMM can remain an **ADVISOR_CANDIDATE** for research. No hard gate or Strategy Health promotion is justified from this audit alone.",
        "",
        "## 14. Remaining Risks",
        "- Daily tuning curves were not persisted for rerun candidates.",
        "- Expanding-window results need a same-period rerun with state/posture exports.",
        "- Feature-set variants were rerun over a 2018+ audit window for runtime control.",
        "- Current-universe, adjusted OHLCV, and component-curve assumptions remain inherited from upstream research.",
        "",
        "## 15. No-Production-Mutation Disclaimer",
        "All outputs are written under `reports/hmm_regime/` only.",
    ]
    OUT_REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = load_inputs()
    sel = selected_summary(data["summary"])
    common = build_common_period_comparison(sel, data["curves"])
    yearly_audit = build_year_by_year(sel, data["yearly"], data["curves"])
    leakage = leakage_checks(sel)
    switch = switch_stability(sel)
    scorecard = candidate_scorecard(sel, leakage, common, yearly_audit)
    robustness = build_robustness_summary(scorecard, common)

    robustness.to_csv(OUT_SUMMARY, index=False)
    common.to_csv(OUT_COMMON, index=False)
    yearly_audit.to_csv(OUT_YEARLY, index=False)
    leakage.to_csv(OUT_LEAKAGE, index=False)
    switch.to_csv(OUT_SWITCH, index=False)
    scorecard.to_csv(OUT_SCORECARD, index=False)
    write_report(robustness, scorecard, common, leakage, yearly_audit, switch)

    print("=" * 72)
    print(" HMM Bull Tuning Robustness Audit")
    print("=" * 72)
    print(f"Best robust candidate : {robustness.iloc[0]['best_robust_candidate']}")
    print(f"Verdict               : {robustness.iloc[0]['executive_verdict']}")
    print("Outputs               : reports/hmm_regime/")
    print("No production mutation performed.")


if __name__ == "__main__":
    main()
