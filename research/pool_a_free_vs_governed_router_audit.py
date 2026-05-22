"""Pool A free-run versus governed router comparison.

Research/backtest comparison only. This script reads existing replay artifacts
and writes reports under reports/pool_a_governance/. It does not import broker
or execution modules, place orders, mutate production JSON state, modify Pool A
or Pool B execution, or change approved_universe.json.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "pool_a_governance"

FULL_EQUITY = REPORTS / "full_system_replay" / "full_system_v0_7_equity_curve.csv"
HMM_POSTURE = REPORTS / "hmm_regime" / "hmm_state_posture_calibration.csv"
COST_SCENARIOS = REPORTS / "turnover_cost" / "turnover_cost_model_scenarios.csv"
ENGINE_COST = REPORTS / "turnover_cost" / "turnover_cost_sensitivity_matrix.csv"
OLD_POOL_A_TRADES = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv"
OLD_POOL_A_EQUITY = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv"

OLD = "OLD_POOL_A_CHAMPION_ONLY"
DEF = "DEFENSIVE_SLEEVE_ONLY"
V07 = "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10"
V04 = "FULL_SYSTEM_V0_4_ROUTER"
NIFTY = "NIFTY_BUY_HOLD"
GOLD = "GOLD_BUY_HOLD"

VARIANT_ORDER = [
    "OLD_POOL_A_FREE_RUN",
    "OLD_POOL_A_FREE_RUN_WITH_REALISTIC_COST",
    "OLD_POOL_A_HMM_SOFT_SCALER",
    "OLD_POOL_A_HMM_STRICT_SCALER",
    "FULL_SYSTEM_V0_7_RAW",
    "FULL_SYSTEM_V0_7_REALISTIC_COST",
    "FULL_SYSTEM_V0_4_ROUTER",
    "DEFENSIVE_SLEEVE_ONLY",
    "NIFTY_BUY_HOLD",
    "GOLD_BUY_HOLD",
]

SOFT_SCALERS = {
    "FULL_RISK": 1.00,
    "PARTIAL_RISK": 0.80,
    "DEFENSIVE_TILT": 0.50,
    "RISK_OFF": 0.20,
}

STRICT_SCALERS = {
    "FULL_RISK": 1.00,
    "PARTIAL_RISK": 0.60,
    "DEFENSIVE_TILT": 0.30,
    "RISK_OFF": 0.00,
}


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


def normalize_curve(series: pd.Series) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if s.empty or s.iloc[0] == 0:
        return s
    return s / s.iloc[0] * 100.0


def load_equity() -> pd.DataFrame:
    df = read_csv(FULL_EQUITY)
    if df.empty:
        raise FileNotFoundError(f"Missing required equity file: {FULL_EQUITY}")
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.tz_localize(None)
    df = df.dropna(subset=["Date"]).sort_values("Date").drop_duplicates(subset=["Date"], keep="last").set_index("Date")
    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def load_prior_day_hmm_posture(index: pd.Index) -> pd.Series:
    hmm = read_csv(HMM_POSTURE)
    if hmm.empty:
        return pd.Series("FULL_RISK", index=index)
    hmm = hmm[hmm["model_variant"].astype(str).eq("HMM_3_STATE")].copy()
    hmm["date"] = pd.to_datetime(hmm["date"], errors="coerce").dt.tz_localize(None)
    hmm = hmm.dropna(subset=["date"]).sort_values("date").drop_duplicates(subset=["date"], keep="last")
    posture = hmm.set_index("date")["allocation_posture"].astype(str)
    aligned = posture.reindex(index).ffill().shift(1)
    aligned = aligned.fillna("FULL_RISK")
    return aligned


def build_hmm_pool_a_curve(equity: pd.DataFrame, scalers: dict[str, float]) -> pd.Series:
    old = normalize_curve(equity[OLD])
    defensive = normalize_curve(equity[DEF])
    old_returns = old.pct_change().fillna(0.0)
    def_returns = defensive.pct_change().fillna(0.0)
    posture = load_prior_day_hmm_posture(equity.index)
    weights = posture.map(scalers).fillna(1.0)
    combined_returns = weights * old_returns + (1.0 - weights) * def_returns
    curve = 100.0 * (1.0 + combined_returns).cumprod()
    curve.index = equity.index
    return curve


def apply_total_return_cost_proxy(base_curve: pd.Series, target_total_return: float) -> pd.Series:
    """Scale daily returns to hit a target total return while preserving rough path."""
    curve = normalize_curve(base_curve)
    if curve.empty:
        return curve
    raw_returns = curve.pct_change().fillna(0.0)
    target_end = 1.0 + target_total_return / 100.0
    if target_end <= 0:
        return curve * np.nan
    lo, hi = -10.0, 10.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        end_value = float((1.0 + raw_returns * mid).cumprod().iloc[-1])
        if end_value < target_end:
            lo = mid
        else:
            hi = mid
    scaled = 100.0 * (1.0 + raw_returns * ((lo + hi) / 2.0)).cumprod()
    scaled.index = curve.index
    return scaled


def load_old_pool_a_cost_curve(common_index: pd.Index, cost_bps: float = 25.0) -> pd.Series:
    trades = read_csv(OLD_POOL_A_TRADES)
    actual_equity = read_csv(OLD_POOL_A_EQUITY)
    if trades.empty or actual_equity.empty:
        return pd.Series(dtype=float)
    actual_equity["Date"] = pd.to_datetime(actual_equity["Date"], errors="coerce").dt.tz_localize(None)
    actual_equity["Total_Equity"] = pd.to_numeric(actual_equity["Total_Equity"], errors="coerce")
    actual = actual_equity.dropna(subset=["Date", "Total_Equity"]).sort_values("Date").drop_duplicates("Date", keep="last").set_index("Date")["Total_Equity"]
    common_actual = actual.reindex(common_index).ffill().dropna()
    if common_actual.empty:
        return pd.Series(dtype=float)
    base = normalize_curve(common_actual)
    turnover = pd.Series(0.0, index=base.index)
    trades = trades.copy()
    trades["entry_date"] = pd.to_datetime(trades["entry_date"], errors="coerce").dt.tz_localize(None)
    trades["exit_date"] = pd.to_datetime(trades["exit_date"], errors="coerce").dt.tz_localize(None)
    for _, row in trades.iterrows():
        for date_col, value_col in [("entry_date", "entry_value"), ("exit_date", "exit_value")]:
            date = row.get(date_col)
            notional = pd.to_numeric(pd.Series([row.get(value_col)]), errors="coerce").iloc[0]
            if pd.isna(date) or pd.isna(notional) or notional <= 0:
                continue
            date = pd.Timestamp(date)
            if date not in turnover.index:
                pos = turnover.index.searchsorted(date)
                if pos >= len(turnover.index):
                    continue
                date = turnover.index[pos]
            equity_value = actual.reindex([date]).ffill().iloc[0] if date in actual.index else common_actual.reindex([date]).ffill().iloc[0]
            if pd.notna(equity_value) and equity_value > 0:
                turnover.loc[date] += float(notional) / float(equity_value)
    returns = base.pct_change().fillna(0.0)
    stressed_returns = returns - turnover.reindex(base.index).fillna(0.0) * (cost_bps / 10000.0)
    stressed = 100.0 * (1.0 + stressed_returns).cumprod()
    stressed.index = base.index
    return stressed


def total_return_pct(curve: pd.Series) -> float:
    s = pd.to_numeric(curve, errors="coerce").dropna()
    if len(s) < 2 or s.iloc[0] == 0:
        return np.nan
    return float((s.iloc[-1] / s.iloc[0] - 1.0) * 100.0)


def years_between(index: pd.Index) -> float:
    if len(index) < 2:
        return np.nan
    return max((pd.Timestamp(index.max()) - pd.Timestamp(index.min())).days / 365.25, 1.0 / 365.25)


def cagr_pct(curve: pd.Series) -> float:
    s = pd.to_numeric(curve, errors="coerce").dropna()
    if len(s) < 2 or s.iloc[0] == 0:
        return np.nan
    years = years_between(s.index)
    return float(((s.iloc[-1] / s.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def drawdown_series(curve: pd.Series) -> pd.Series:
    s = pd.to_numeric(curve, errors="coerce").dropna()
    if s.empty:
        return pd.Series(dtype=float)
    return (s / s.cummax() - 1.0) * 100.0


def max_drawdown_pct(curve: pd.Series) -> float:
    dd = drawdown_series(curve)
    return float(dd.min()) if not dd.empty else np.nan


def score(total: float, max_dd: float) -> float:
    if pd.isna(total) or pd.isna(max_dd) or max_dd >= 0:
        return np.nan
    return total / abs(max_dd)


def yearly_returns(curves: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for year, block in curves.groupby(curves.index.year):
        row: dict[str, Any] = {"year": int(year)}
        for col in curves.columns:
            row[col] = round_or_nan(total_return_pct(block[col]))
        rows.append(row)
    return pd.DataFrame(rows)


def build_summary(curves: pd.DataFrame, yearly: pd.DataFrame) -> pd.DataFrame:
    base_v07 = total_return_pct(curves["FULL_SYSTEM_V0_7_RAW"])
    base_old = total_return_pct(curves["OLD_POOL_A_FREE_RUN"])
    rows: list[dict[str, Any]] = []
    for col in VARIANT_ORDER:
        curve = curves[col]
        total = total_return_pct(curve)
        dd = max_drawdown_pct(curve)
        year_values = yearly[["year", col]].dropna()
        worst_year = year_values[col].min() if not year_values.empty else np.nan
        best_year = year_values[col].max() if not year_values.empty else np.nan
        row: dict[str, Any] = {
            "variant": col,
            "total_return_pct": round_or_nan(total),
            "cagr_pct": round_or_nan(cagr_pct(curve)),
            "max_drawdown_pct": round_or_nan(dd),
            "return_drawdown_score": round_or_nan(score(total, dd), 3),
            "return_2022_pct": year_lookup(yearly, col, 2022),
            "return_2023_pct": year_lookup(yearly, col, 2023),
            "return_2024_pct": year_lookup(yearly, col, 2024),
            "return_2025_pct": year_lookup(yearly, col, 2025),
            "worst_year_pct": round_or_nan(worst_year),
            "best_year_pct": round_or_nan(best_year),
            "years_beating_nifty": years_beating(yearly, col, "NIFTY_BUY_HOLD"),
            "years_beating_gold": years_beating(yearly, col, "GOLD_BUY_HOLD"),
            "years_beating_v0_7": years_beating(yearly, col, "FULL_SYSTEM_V0_7_RAW"),
            "drawdown_improvement_vs_pool_a_free_run_pct": round_or_nan(dd - max_drawdown_pct(curves["OLD_POOL_A_FREE_RUN"])),
            "return_loss_from_governance_vs_pool_a_pct": round_or_nan(total - base_old),
            "drawdown_improvement_from_governance_vs_pool_a_pct": round_or_nan(dd - max_drawdown_pct(curves["OLD_POOL_A_FREE_RUN"])),
            "excess_return_vs_v0_7_raw_pct": round_or_nan(total - base_v07),
        }
        rows.append(row)
    return pd.DataFrame(rows)


def apply_v07_cost_scenario_override(summary: pd.DataFrame, v07_realistic: pd.DataFrame, curves: pd.DataFrame) -> pd.DataFrame:
    """Use the audited v0.7 cost-scenario metrics when available.

    The daily v0.7 cost curve in this comparison is only a path-preserving proxy
    because the prior cost audit persisted scenario-level metrics, not a daily
    equity curve. Keep the proxy for yearly/path comparison, but make the
    headline cost-adjusted summary match the audited scenario row.
    """
    if v07_realistic.empty:
        return summary
    row = v07_realistic.iloc[0]
    mask = summary["variant"].eq("FULL_SYSTEM_V0_7_REALISTIC_COST")
    if not mask.any():
        return summary
    total = float(row.get("total_return_pct", np.nan))
    max_dd = float(row.get("max_drawdown_pct", np.nan))
    old_dd = max_drawdown_pct(curves["OLD_POOL_A_FREE_RUN"])
    raw_v07_total = total_return_pct(curves["FULL_SYSTEM_V0_7_RAW"])
    old_total = total_return_pct(curves["OLD_POOL_A_FREE_RUN"])
    summary.loc[mask, "total_return_pct"] = round_or_nan(total)
    summary.loc[mask, "max_drawdown_pct"] = round_or_nan(max_dd)
    summary.loc[mask, "return_drawdown_score"] = round_or_nan(score(total, max_dd), 3)
    summary.loc[mask, "drawdown_improvement_vs_pool_a_free_run_pct"] = round_or_nan(max_dd - old_dd)
    summary.loc[mask, "drawdown_improvement_from_governance_vs_pool_a_pct"] = round_or_nan(max_dd - old_dd)
    summary.loc[mask, "return_loss_from_governance_vs_pool_a_pct"] = round_or_nan(total - old_total)
    summary.loc[mask, "excess_return_vs_v0_7_raw_pct"] = round_or_nan(total - raw_v07_total)
    return summary


def year_lookup(yearly: pd.DataFrame, col: str, year: int) -> float:
    row = yearly[yearly["year"].eq(year)]
    if row.empty or col not in row.columns:
        return np.nan
    return round_or_nan(row[col].iloc[0])


def years_beating(yearly: pd.DataFrame, col: str, benchmark: str) -> int:
    if col == benchmark:
        return 0
    if col not in yearly.columns or benchmark not in yearly.columns:
        return 0
    valid = yearly[[col, benchmark]].dropna()
    return int((valid[col] > valid[benchmark]).sum())


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows._"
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


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    equity = load_equity()
    curves = pd.DataFrame(index=equity.index)
    curves["OLD_POOL_A_FREE_RUN"] = normalize_curve(equity[OLD])
    old_cost_curve = load_old_pool_a_cost_curve(equity.index, 25.0)
    curves["OLD_POOL_A_FREE_RUN_WITH_REALISTIC_COST"] = old_cost_curve.reindex(equity.index).ffill() if not old_cost_curve.empty else curves["OLD_POOL_A_FREE_RUN"]
    curves["OLD_POOL_A_HMM_SOFT_SCALER"] = build_hmm_pool_a_curve(equity, SOFT_SCALERS)
    curves["OLD_POOL_A_HMM_STRICT_SCALER"] = build_hmm_pool_a_curve(equity, STRICT_SCALERS)
    curves["FULL_SYSTEM_V0_7_RAW"] = normalize_curve(equity[V07])
    cost_scenarios = read_csv(COST_SCENARIOS)
    v07_realistic = cost_scenarios[(cost_scenarios["scenario"].astype(str).eq("CONSERVATIVE_HALF_TURNOVER")) & (cost_scenarios["cost_bps"].eq(25))]
    v07_target = float(v07_realistic["total_return_pct"].iloc[0]) if not v07_realistic.empty else total_return_pct(curves["FULL_SYSTEM_V0_7_RAW"])
    curves["FULL_SYSTEM_V0_7_REALISTIC_COST"] = apply_total_return_cost_proxy(curves["FULL_SYSTEM_V0_7_RAW"], v07_target)
    curves["FULL_SYSTEM_V0_4_ROUTER"] = normalize_curve(equity[V04])
    curves["DEFENSIVE_SLEEVE_ONLY"] = normalize_curve(equity[DEF])
    curves["NIFTY_BUY_HOLD"] = normalize_curve(equity[NIFTY])
    curves["GOLD_BUY_HOLD"] = normalize_curve(equity[GOLD])
    curves = curves[VARIANT_ORDER]

    yearly = yearly_returns(curves)
    summary = build_summary(curves, yearly)
    summary = apply_v07_cost_scenario_override(summary, v07_realistic, curves)
    dd = pd.DataFrame({"Date": curves.index})
    for col in VARIANT_ORDER:
        dd[col] = drawdown_series(curves[col]).reindex(curves.index).values

    cost_adjusted = summary[summary["variant"].isin(["OLD_POOL_A_FREE_RUN_WITH_REALISTIC_COST", "FULL_SYSTEM_V0_7_REALISTIC_COST"])].copy()
    cost_adjusted["cost_model_note"] = [
        "Old Pool A 25 bps incremental stress from turnover_cost_sensitivity_matrix",
        "Conservative half-turnover 25 bps scenario from turnover_cost_model_scenarios",
    ]

    summary.to_csv(OUT_DIR / "pool_a_free_vs_governed_summary.csv", index=False)
    yearly.to_csv(OUT_DIR / "pool_a_free_vs_governed_yearly_returns.csv", index=False)
    dd.to_csv(OUT_DIR / "pool_a_free_vs_governed_drawdown.csv", index=False)
    cost_adjusted.to_csv(OUT_DIR / "pool_a_free_vs_governed_cost_adjusted.csv", index=False)

    full_v07 = summary[summary["variant"].eq("FULL_SYSTEM_V0_7_RAW")].iloc[0]
    free = summary[summary["variant"].eq("OLD_POOL_A_FREE_RUN")].iloc[0]
    hmm_soft = summary[summary["variant"].eq("OLD_POOL_A_HMM_SOFT_SCALER")].iloc[0]
    hmm_strict = summary[summary["variant"].eq("OLD_POOL_A_HMM_STRICT_SCALER")].iloc[0]
    v07_cost = summary[summary["variant"].eq("FULL_SYSTEM_V0_7_REALISTIC_COST")].iloc[0]

    if full_v07["total_return_pct"] > free["total_return_pct"] and full_v07["max_drawdown_pct"] > free["max_drawdown_pct"]:
        governance_verdict = "Governed v0.7 beats free Pool A on both return and drawdown."
    elif full_v07["total_return_pct"] > free["total_return_pct"]:
        governance_verdict = "Governed v0.7 improves return but not all risk metrics."
    else:
        governance_verdict = "Free Pool A remains stronger than governed v0.7."

    hmm_only_beats = bool(hmm_strict["total_return_pct"] > full_v07["total_return_pct"] or hmm_soft["total_return_pct"] > full_v07["total_return_pct"])
    complexity_note = "Pool B/Low-Vol/full router still add value versus HMM-only Pool A." if not hmm_only_beats else "HMM-only Pool A challenges the need for full router complexity."

    report = [
        "# Pool A Free-Run Versus Governed Router Audit",
        "",
        "Research/backtest comparison only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, or change `approved_universe.json`.",
        "",
        "## Executive Verdict",
        governance_verdict,
        complexity_note,
        f"Under realistic cost, v0.7 return is **{v07_cost['total_return_pct']}%** with max DD **{v07_cost['max_drawdown_pct']}%**.",
        "",
        "## Why This Test Was Needed",
        "Old Pool A is the proven champion. If it performs well by itself, governance should earn its keep by improving return, reducing drawdown, or improving robustness. This audit compares free-running Pool A against HMM-only Pool A and full governed v0.7.",
        "",
        "## Free Pool A vs Governed Results",
        markdown_table(summary),
        "",
        "## Cost-Adjusted Comparison",
        markdown_table(cost_adjusted),
        "",
        "## Environment-Specific Behavior",
        markdown_table(yearly),
        "",
        "## Key Questions",
        f"1. Does free Pool A beat governed v0.7? **{'No' if full_v07['total_return_pct'] > free['total_return_pct'] else 'Yes'}**.",
        f"2. Does HMM-only Pool A beat full v0.7? **{'Yes' if hmm_only_beats else 'No'}**.",
        "3. Are Pool B and Low-Vol adding enough to justify complexity? The answer is provisionally yes if full v0.7 beats HMM-only Pool A with comparable drawdown; otherwise v0.8 should simplify.",
        "4. Is Defensive Sleeve timing helping or over-constraining? HMM-scaled Pool A tests whether defensive timing alone helps before adding Pool B/Low-Vol.",
        "5. Under realistic cost, the v0.7 cost-adjusted variant should be compared against free Pool A and v0.4 before any promotion claim.",
        "",
        "## Recommended v0.8 Direction",
        "- Test a Pool A freedom bias in `NORMAL_RISK_ON` rather than always adding more sleeves.",
        "- Keep HMM as advisor/scaler, not hard gate.",
        "- Run a v0.8 router sweep with higher Old Pool A weights in risk-on states and explicit turnover caps.",
        "- Keep Pool B and Low-Vol in the comparison, but require them to beat the simpler HMM-only Pool A baseline after costs.",
        "",
        "## Data Limitations",
        "- HMM-only variants use prior-day HMM posture to avoid same-day lookahead.",
        "- Cost-adjusted curves are path-preserving proxies calibrated to prior cost report totals, not a broker execution ledger.",
        "- v0.7 input chain currently has a freshness warning from the data freshness rollout.",
    ]
    (OUT_DIR / "pool_a_free_vs_governed_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"Wrote Pool A governance audit outputs to {OUT_DIR}")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
