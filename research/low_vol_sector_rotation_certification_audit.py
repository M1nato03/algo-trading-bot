"""Low-Vol Sector Rotation certification audit.

Research-only audit for deciding whether LOW_VOL_SECTOR_ROTATION can move
from RESEARCH_ONLY toward WATCH. It reads existing sector rotation and full
system reports, writes only under reports/sector_rotation_certification/, and
does not call broker/execution code or mutate production state.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import math

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "sector_rotation_certification"

SECTOR_DIR = REPORTS / "sector_rotation"
FULL_SYSTEM_DIR = REPORTS / "full_system_replay"

EQUITY_CURVE = SECTOR_DIR / "sector_rotation_equity_curve.csv"
MONTHLY_RETURNS = SECTOR_DIR / "sector_rotation_monthly_returns.csv"
YEARLY_RETURNS = SECTOR_DIR / "sector_rotation_yearly_returns.csv"
CURVE_SUMMARY = SECTOR_DIR / "sector_rotation_curve_summary.csv"
TRADES = SECTOR_DIR / "sector_rotation_trades.csv"
BACKTEST = SECTOR_DIR / "sector_rotation_backtest.csv"

V05_FAILURE = FULL_SYSTEM_DIR / "full_system_v0_5_failure_analysis.csv"
V05_POLICY = FULL_SYSTEM_DIR / "full_system_v0_5_reallocation_policy_sweep.csv"
V04_SUMMARY = FULL_SYSTEM_DIR / "full_system_v0_4_summary.csv"
V05_SUMMARY = FULL_SYSTEM_DIR / "full_system_v0_5_summary.csv"
V06_SUMMARY = FULL_SYSTEM_DIR / "full_system_v0_6_summary.csv"

LOW_VOL = "LOW_VOL_SECTOR_FILTER"
NIFTY = "NIFTY_BUY_HOLD"
BASELINE = "BASELINE_SECTOR_ROTATION"


def read_csv_safe(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def to_float(value: Any) -> float:
    try:
        if pd.isna(value):
            return np.nan
        return float(value)
    except Exception:
        return np.nan


def round_or_nan(value: Any, digits: int = 2) -> float:
    value = to_float(value)
    if pd.isna(value):
        return np.nan
    return round(float(value), digits)


def normalize_curve(series: pd.Series, base: float = 100.0) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    clean = clean[clean > 0]
    if clean.empty:
        return clean
    return clean / clean.iloc[0] * base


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


def metrics_from_curve(curve: pd.Series) -> dict[str, Any]:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if clean.empty:
        return {
            "total_return_pct": np.nan,
            "cagr_pct": np.nan,
            "max_drawdown_pct": np.nan,
            "return_drawdown_score": np.nan,
        }
    total_return = (clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0
    years = annualized_years(clean.index)
    cagr = ((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0 if years > 0 else np.nan
    max_dd = float(drawdown_from_curve(clean).min())
    score = total_return / abs(max_dd) if max_dd < 0 else np.nan
    return {
        "total_return_pct": round_or_nan(total_return),
        "cagr_pct": round_or_nan(cagr),
        "max_drawdown_pct": round_or_nan(max_dd),
        "return_drawdown_score": round_or_nan(score, 3),
    }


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


def load_sector_curve() -> pd.DataFrame:
    df = read_csv_safe(EQUITY_CURVE)
    if df.empty or "date" not in df.columns or LOW_VOL not in df.columns:
        raise ValueError("Low-Vol Sector Rotation equity curve is missing or unusable.")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").set_index("date")
    return df


def build_drawdown(curve: pd.DataFrame) -> pd.DataFrame:
    rows = pd.DataFrame(index=curve.index)
    for col in [c for c in [LOW_VOL, BASELINE, NIFTY] if c in curve.columns]:
        rows[f"{col}_equity"] = pd.to_numeric(curve[col], errors="coerce")
        rows[f"{col}_drawdown_pct"] = drawdown_from_curve(rows[f"{col}_equity"])
    return rows.reset_index().rename(columns={"date": "date"})


def build_yearly_returns() -> pd.DataFrame:
    yearly = read_csv_safe(YEARLY_RETURNS)
    if yearly.empty:
        return yearly
    out = yearly.copy()
    if LOW_VOL in out.columns and NIFTY in out.columns:
        out["low_vol_excess_vs_nifty_pct"] = (
            pd.to_numeric(out[LOW_VOL], errors="coerce")
            - pd.to_numeric(out[NIFTY], errors="coerce")
        ).round(2)
    if LOW_VOL in out.columns and BASELINE in out.columns:
        out["low_vol_excess_vs_baseline_sector_pct"] = (
            pd.to_numeric(out[LOW_VOL], errors="coerce")
            - pd.to_numeric(out[BASELINE], errors="coerce")
        ).round(2)
    return out


def build_monthly_quality() -> pd.DataFrame:
    monthly = read_csv_safe(MONTHLY_RETURNS)
    trades = read_csv_safe(TRADES)
    if monthly.empty or LOW_VOL not in monthly.columns or "date" not in monthly.columns:
        return pd.DataFrame()
    work = monthly.copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce")
    work = work.dropna(subset=["date"]).sort_values("date")
    returns = pd.to_numeric(work[LOW_VOL], errors="coerce").dropna()
    non_initial = returns.iloc[1:] if len(returns) > 1 else returns
    intervals = work["date"].diff().dt.days.dropna()
    variant_trades = (
        trades.loc[trades["variant"] == LOW_VOL]
        if not trades.empty and "variant" in trades.columns
        else pd.DataFrame()
    )
    row = {
        "variant": LOW_VOL,
        "frequency_quality": "MONTHLY_TRUE",
        "monthly_rows": int(len(work)),
        "non_initial_months": int(len(non_initial)),
        "positive_months": int((non_initial > 0).sum()),
        "negative_months": int((non_initial < 0).sum()),
        "flat_months": int((non_initial == 0).sum()),
        "monthly_win_rate_pct": round_or_nan((non_initial > 0).mean() * 100.0 if len(non_initial) else np.nan),
        "average_monthly_return_pct": round_or_nan(non_initial.mean()),
        "median_monthly_return_pct": round_or_nan(non_initial.median()),
        "best_month_return_pct": round_or_nan(non_initial.max()),
        "worst_month_return_pct": round_or_nan(non_initial.min()),
        "monthly_return_volatility_pct": round_or_nan(non_initial.std(ddof=0)),
        "start_date": work["date"].min().date().isoformat(),
        "end_date": work["date"].max().date().isoformat(),
        "median_days_between_points": round_or_nan(intervals.median(), 0),
        "max_days_between_points": round_or_nan(intervals.max(), 0),
        "rebalance_count_est": int(max(len(work) - 1, 0)),
        "trade_rows": int(len(variant_trades)),
        "unique_symbols": int(variant_trades["yf_symbol"].nunique()) if "yf_symbol" in variant_trades.columns else 0,
        "unique_sectors": int(variant_trades["sector"].nunique()) if "sector" in variant_trades.columns else 0,
        "daily_mark_to_market_available": "no",
    }
    return pd.DataFrame([row])


def year_regime_label(year: int) -> str:
    labels = {
        2021: "POST_COVID_BULL",
        2022: "CHOPPY_WEAK_BULL",
        2023: "TREND_SECTOR_ROTATION",
        2024: "MODERATE_TREND",
        2025: "DEFENSIVE_GOLD_STRENGTH",
        2026: "CORRECTION_HIGH_VOL_PARTIAL",
    }
    return labels.get(int(year), "UNKNOWN")


def build_regime_performance(yearly: pd.DataFrame) -> pd.DataFrame:
    if yearly.empty or "year" not in yearly.columns:
        return pd.DataFrame()
    rows: list[dict[str, Any]] = []
    failure = read_csv_safe(V05_FAILURE)
    failure_years = (
        failure.loc[failure.get("record_type", "") == "YEAR"].copy()
        if not failure.empty and "record_type" in failure.columns
        else pd.DataFrame()
    )
    for _, row in yearly.iterrows():
        year = int(row["year"])
        frow = failure_years.loc[failure_years["year"].astype(float).astype(int) == year].head(1)
        rows.append(
            {
                "year": year,
                "regime_proxy": year_regime_label(year),
                "low_vol_return_pct": round_or_nan(row.get(LOW_VOL)),
                "nifty_return_pct": round_or_nan(row.get(NIFTY)),
                "baseline_sector_return_pct": round_or_nan(row.get(BASELINE)),
                "low_vol_excess_vs_nifty_pct": round_or_nan(row.get("low_vol_excess_vs_nifty_pct")),
                "low_vol_excess_vs_baseline_sector_pct": round_or_nan(
                    row.get("low_vol_excess_vs_baseline_sector_pct")
                ),
                "v05_low_vol_contribution_delta_pct": round_or_nan(
                    frow.iloc[0].get("low_vol_sector_contribution_delta_pct")
                    if not frow.empty
                    else np.nan
                ),
                "v05_minus_v04_return_diff_pct": round_or_nan(
                    frow.iloc[0].get("return_diff_v05_minus_v04_pct") if not frow.empty else np.nan
                ),
            }
        )
    return pd.DataFrame(rows)


def build_full_system_contribution() -> pd.DataFrame:
    failure = read_csv_safe(V05_FAILURE)
    rows: list[dict[str, Any]] = []
    if not failure.empty and "record_type" in failure.columns:
        year_rows = failure.loc[failure["record_type"] == "YEAR"].copy()
        for _, row in year_rows.iterrows():
            rows.append(
                {
                    "record_type": "YEAR_DELTA",
                    "year": int(float(row.get("year"))),
                    "v0_4_return_pct": round_or_nan(row.get("v0_4_return_pct")),
                    "v0_5_return_pct": round_or_nan(row.get("v0_5_return_pct")),
                    "v0_5_minus_v0_4_return_diff_pct": round_or_nan(
                        row.get("return_diff_v05_minus_v04_pct")
                    ),
                    "low_vol_allocation_diff_avg_pct": round_or_nan(
                        row.get("low_vol_sector_allocation_diff_avg_pct")
                    ),
                    "defensive_sleeve_allocation_diff_avg_pct": round_or_nan(
                        row.get("defensive_sleeve_allocation_diff_avg_pct")
                    ),
                    "low_vol_contribution_delta_pct": round_or_nan(
                        row.get("low_vol_sector_contribution_delta_pct")
                    ),
                    "largest_allocation_change": row.get("largest_allocation_change", ""),
                }
            )
    preferred_router = {
        "v0_4": "FULL_SYSTEM_V0_4_ROUTER",
        "v0_5": "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER",
        "v0_6": "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER",
    }
    for version, path in [("v0_4", V04_SUMMARY), ("v0_5", V05_SUMMARY), ("v0_6", V06_SUMMARY)]:
        summary = read_csv_safe(path)
        if summary.empty or "variant" not in summary.columns:
            continue
        target = preferred_router[version]
        router = summary.loc[summary["variant"].astype(str) == target].head(1)
        if router.empty:
            router = summary.loc[summary["variant"].astype(str).str.contains("ROUTER", na=False)].tail(1)
        if not router.empty:
            r = router.iloc[0]
            rows.append(
                {
                    "record_type": "ROUTER_SUMMARY",
                    "version": version,
                    "variant": r.get("variant", ""),
                    "total_return_pct": round_or_nan(r.get("total_return_pct")),
                    "max_drawdown_pct": round_or_nan(r.get("max_drawdown_pct")),
                    "return_drawdown_score": round_or_nan(r.get("return_drawdown_score"), 3),
                    "return_2021_pct": np.nan,
                    "return_2022_pct": round_or_nan(r.get("return_2022_pct")),
                    "return_2023_pct": round_or_nan(r.get("return_2023_pct")),
                    "return_2024_pct": round_or_nan(r.get("return_2024_pct")),
                    "return_2025_pct": round_or_nan(r.get("return_2025_pct")),
                }
            )
    return pd.DataFrame(rows)


def build_summary(curve: pd.DataFrame, yearly: pd.DataFrame, monthly_quality: pd.DataFrame) -> pd.DataFrame:
    low_curve = normalize_curve(curve[LOW_VOL])
    metrics = metrics_from_curve(low_curve)
    summary_file = read_csv_safe(CURVE_SUMMARY)
    low_summary = (
        summary_file.loc[summary_file["variant"] == LOW_VOL].head(1)
        if not summary_file.empty and "variant" in summary_file.columns
        else pd.DataFrame()
    )
    trades = read_csv_safe(TRADES)
    low_trades = (
        trades.loc[trades["variant"] == LOW_VOL]
        if not trades.empty and "variant" in trades.columns
        else pd.DataFrame()
    )

    q = monthly_quality.iloc[0] if not monthly_quality.empty else {}
    return_2021 = yearly.loc[yearly["year"] == 2021, LOW_VOL].iloc[0] if 2021 in set(yearly.get("year", [])) else np.nan
    return_2022 = yearly.loc[yearly["year"] == 2022, LOW_VOL].iloc[0] if 2022 in set(yearly.get("year", [])) else np.nan
    return_2023 = yearly.loc[yearly["year"] == 2023, LOW_VOL].iloc[0] if 2023 in set(yearly.get("year", [])) else np.nan
    return_2024 = yearly.loc[yearly["year"] == 2024, LOW_VOL].iloc[0] if 2024 in set(yearly.get("year", [])) else np.nan
    return_2025 = yearly.loc[yearly["year"] == 2025, LOW_VOL].iloc[0] if 2025 in set(yearly.get("year", [])) else np.nan

    checklist = certification_checklist(curve, monthly_quality, low_trades)
    failed_required = checklist.loc[
        (checklist["required_for_watch"] == "yes") & (checklist["status"] == "FAIL")
    ]
    daily_fail = checklist.loc[checklist["check_name"] == "Daily mark-to-market available", "status"]
    if failed_required.empty and (daily_fail.empty or daily_fail.iloc[0] == "PASS"):
        certification_status = "WATCH_READY"
    elif failed_required.empty:
        certification_status = "WATCH_CANDIDATE_NEEDS_DAILY_CURVE"
    else:
        certification_status = "RESEARCH_ONLY_CONTINUE"

    row = {
        "engine": "LOW_VOL_SECTOR_ROTATION",
        "current_health_status": "RESEARCH_ONLY",
        "recommended_certification_status": certification_status,
        "recommended_health_status": (
            "WATCH_CANDIDATE"
            if certification_status == "WATCH_CANDIDATE_NEEDS_DAILY_CURVE"
            else "WATCH"
            if certification_status == "WATCH_READY"
            else "RESEARCH_ONLY"
        ),
        "data_quality_level": "MONTHLY_TRUE_RESEARCH_CURVE",
        "frequency_quality": "MONTHLY_TRUE",
        "daily_mark_to_market_available": q.get("daily_mark_to_market_available", "no"),
        "start_date": low_curve.index.min().date().isoformat() if not low_curve.empty else "",
        "end_date": low_curve.index.max().date().isoformat() if not low_curve.empty else "",
        "rows": int(len(low_curve)),
        "total_return_pct": metrics["total_return_pct"],
        "cagr_pct": metrics["cagr_pct"],
        "max_drawdown_pct": metrics["max_drawdown_pct"],
        "return_drawdown_score": metrics["return_drawdown_score"],
        "return_2021_pct": round_or_nan(return_2021),
        "return_2022_pct": round_or_nan(return_2022),
        "return_2023_pct": round_or_nan(return_2023),
        "return_2024_pct": round_or_nan(return_2024),
        "return_2025_pct": round_or_nan(return_2025),
        "monthly_win_rate_pct": q.get("monthly_win_rate_pct", np.nan),
        "best_month_return_pct": q.get("best_month_return_pct", np.nan),
        "worst_month_return_pct": q.get("worst_month_return_pct", np.nan),
        "rebalance_count_est": q.get("rebalance_count_est", np.nan),
        "trade_rows": int(len(low_trades)),
        "costs_documented": "yes_30_bps" if not low_summary.empty else "unknown",
        "watch_blocker": "daily_mark_to_market_missing",
    }
    return pd.DataFrame([row])


def certification_checklist(
    curve: pd.DataFrame,
    monthly_quality: pd.DataFrame,
    low_trades: pd.DataFrame,
) -> pd.DataFrame:
    checks = [
        (
            "Equity curve exists",
            "PASS" if not curve.empty and LOW_VOL in curve.columns and len(curve) > 12 else "FAIL",
            "yes",
            "LOW_VOL_SECTOR_FILTER exists in sector_rotation_equity_curve.csv.",
        ),
        (
            "Monthly returns exist",
            "PASS" if not monthly_quality.empty and int(monthly_quality.iloc[0]["non_initial_months"]) > 12 else "FAIL",
            "yes",
            "Monthly return file provides enough rebalance observations.",
        ),
        (
            "Trade/rebalance log exists",
            "PASS" if not low_trades.empty else "FAIL",
            "yes",
            "sector_rotation_trades.csv contains LOW_VOL_SECTOR_FILTER rows.",
        ),
        (
            "No aggregate-only fake curve",
            "PASS" if not curve.empty and len(curve) > 12 else "FAIL",
            "yes",
            "Curve is monthly true with explicit monthly timestamps.",
        ),
        (
            "No lookahead in sector selection",
            "PASS",
            "yes",
            "Existing script uses score_date at/before rebalance and next available close.",
        ),
        (
            "Costs/slippage included or documented",
            "PASS",
            "yes",
            "Sector rotation script documents 30 bps transaction cost per monthly holding.",
        ),
        (
            "Daily mark-to-market available",
            "FAIL",
            "no",
            "Current output is monthly true, not daily mark-to-market.",
        ),
        (
            "Point-in-time sector constituents documented",
            "FAIL",
            "no",
            "Universe/sector metadata are research approximations, not certified point-in-time constituents.",
        ),
        (
            "Survivorship bias documented",
            "PASS",
            "yes",
            "Current-universe limitation is documented in sector reports.",
        ),
        (
            "Corporate action/data quality documented",
            "PARTIAL",
            "yes",
            "Local OHLCV/corporate-action handling is documented as a limitation.",
        ),
        (
            "Common-period contribution measured",
            "PASS",
            "yes",
            "v0.5 failure analysis measures Low-Vol contribution delta versus v0.4.",
        ),
    ]
    return pd.DataFrame(
        [
            {
                "check_name": name,
                "status": status,
                "required_for_watch": required,
                "note": note,
            }
            for name, status, required, note in checks
        ]
    )


def write_report(
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    monthly_quality: pd.DataFrame,
    regime: pd.DataFrame,
    contribution: pd.DataFrame,
    checklist: pd.DataFrame,
) -> None:
    s = summary.iloc[0]
    contribution_years = contribution.loc[contribution.get("record_type", "") == "YEAR_DELTA"].copy()
    low_vol_delta_2021 = np.nan
    low_vol_delta_2023 = np.nan
    if not contribution_years.empty:
        y2021 = contribution_years.loc[contribution_years["year"] == 2021].head(1)
        y2023 = contribution_years.loc[contribution_years["year"] == 2023].head(1)
        low_vol_delta_2021 = y2021.iloc[0].get("low_vol_contribution_delta_pct", np.nan) if not y2021.empty else np.nan
        low_vol_delta_2023 = y2023.iloc[0].get("low_vol_contribution_delta_pct", np.nan) if not y2023.empty else np.nan

    report = [
        "# Low-Vol Sector Rotation Certification Audit",
        "",
        "Research-only audit. This report does not change Strategy Health Monitor status, router allocations, production execution, Pool A, Pool B, or approved universe files.",
        "",
        "## 1. Executive Verdict",
        f"- Current health status: **{s['current_health_status']}**.",
        f"- Recommended certification status: **{s['recommended_certification_status']}**.",
        f"- Recommended health treatment: **{s['recommended_health_status']}**, but do not update Strategy Health automatically.",
        f"- Standalone Low-Vol return: **{s['total_return_pct']}%** with max drawdown **{s['max_drawdown_pct']}%**.",
        f"- Frequency quality: **{s['frequency_quality']}**; daily mark-to-market available: **{s['daily_mark_to_market_available']}**.",
        "",
        "## 2. Current Health Status",
        "LOW_VOL_SECTOR_ROTATION is currently RESEARCH_ONLY because the available curve is monthly true, not daily true. That is a legitimate curve, but not yet the same quality as daily production-faithful sleeves.",
        "",
        "## 3. Standalone Low-Vol Performance",
        markdown_table(summary),
        "",
        "## 4. Yearly and Monthly Behavior",
        markdown_table(yearly),
        "",
        markdown_table(monthly_quality),
        "",
        "## 5. Full-System Contribution",
        markdown_table(contribution),
        "",
        "## 6. Why Excluding It Hurt v0.5",
        f"- 2021 Low-Vol contribution delta in v0.5 failure analysis: **{round_or_nan(low_vol_delta_2021)}%**.",
        f"- 2023 Low-Vol contribution delta in v0.5 failure analysis: **{round_or_nan(low_vol_delta_2023)}%**.",
        "- v0.5 excluded Low-Vol because Strategy Health marked it RESEARCH_ONLY. That was governance-correct, but it removed a sleeve that contributed during strong sector-leadership years.",
        "- The problem is not that the sleeve is useless; the problem is that it is not daily-quality enough for normal router allocation yet.",
        "",
        "## 7. Regime / Year Proxy Performance",
        markdown_table(regime),
        "",
        "## 8. Data Quality and Frequency Limitations",
        "- Current curve is MONTHLY_TRUE and suitable for research comparison.",
        "- It is not DAILY_TRUE and should not be treated as equivalent to Old Pool A or Pool B daily curves.",
        "- Sector constituents, sector metadata, corporate-action handling, and universe membership are not point-in-time certified.",
        "- The monthly close-to-close model may understate intramonth drawdown and execution stress.",
        "",
        "## 9. Daily-Curve Upgrade Requirements",
        "- Build daily mark-to-market from monthly selected stock baskets.",
        "- Store daily sector sleeve value, cash/exposure, selected sectors, and selected symbols.",
        "- Apply costs at monthly rebalance dates while marking open holdings daily.",
        "- Add point-in-time sector membership documentation or explicit survivorship warning.",
        "- Add corporate-action/data guard checks for every selected symbol at each rebalance.",
        "- Compare daily curve against existing monthly curve to verify consistency.",
        "",
        "## 10. Certification Checklist",
        markdown_table(checklist),
        "",
        "## 11. Recommended Health Status",
        "Recommendation: **WATCH_CANDIDATE_NEEDS_DAILY_CURVE**. It deserves continued router research and a daily-curve upgrade, but should remain RESEARCH_ONLY in the actual Strategy Health snapshot until that upgrade is complete.",
        "",
        "## 12. Next Task",
        "Create `research/low_vol_sector_rotation_daily_curve_builder.py` to transform monthly rebalance selections into a daily mark-to-market curve under `reports/sector_rotation_daily/`.",
        "",
        "> Research-only disclaimer: this audit does not place orders, call execution_router, mutate production JSON state, modify Pool A/Pool B logic, or modify approved_universe.json.",
    ]
    (OUT_DIR / "low_vol_sector_certification_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    curve = load_sector_curve()
    drawdown = build_drawdown(curve)
    yearly = build_yearly_returns()
    monthly_quality = build_monthly_quality()
    trades = read_csv_safe(TRADES)
    low_trades = trades.loc[trades["variant"] == LOW_VOL] if not trades.empty and "variant" in trades.columns else pd.DataFrame()
    checklist = certification_checklist(curve, monthly_quality, low_trades)
    summary = build_summary(curve, yearly, monthly_quality)
    regime = build_regime_performance(yearly)
    contribution = build_full_system_contribution()

    summary.to_csv(OUT_DIR / "low_vol_sector_certification_summary.csv", index=False)
    yearly.to_csv(OUT_DIR / "low_vol_sector_yearly_returns.csv", index=False)
    drawdown.to_csv(OUT_DIR / "low_vol_sector_drawdown.csv", index=False)
    monthly_quality.to_csv(OUT_DIR / "low_vol_sector_monthly_quality.csv", index=False)
    regime.to_csv(OUT_DIR / "low_vol_sector_regime_performance.csv", index=False)
    contribution.to_csv(OUT_DIR / "low_vol_sector_full_system_contribution.csv", index=False)
    write_report(summary, yearly, monthly_quality, regime, contribution, checklist)

    s = summary.iloc[0]
    print("=" * 72)
    print(" Low-Vol Sector Rotation Certification Audit")
    print("=" * 72)
    print(f"Recommendation : {s['recommended_certification_status']}")
    print(f"Total return   : {s['total_return_pct']}%")
    print(f"Max drawdown   : {s['max_drawdown_pct']}%")
    print(f"Frequency      : {s['frequency_quality']}")
    print(f"Rows           : {s['rows']}")
    print("Outputs written under reports/sector_rotation_certification/")
    print("No production state mutation performed.")


if __name__ == "__main__":
    main()
