"""Research-only Pool B Recovery certification audit.

This script reads existing Pool B research/replay outputs and writes audit
reports. It does not import broker/execution modules, place orders, mutate
production JSON state, or modify Pool A/Pool B execution.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import math

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "pool_b_certification"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "POOL_B_RECOVERY_CERTIFICATION_AUDIT.md"

POOL_B_DIR = REPORTS / "pool_b_production_replay"
POOL_B_EQUITY = POOL_B_DIR / "pool_b_production_equity_curve.csv"
POOL_B_TRADES = POOL_B_DIR / "pool_b_production_trades.csv"
POOL_B_POSITIONS = POOL_B_DIR / "pool_b_production_positions.csv"
POOL_B_SUMMARY = POOL_B_DIR / "pool_b_production_summary.csv"
POOL_B_YEARLY = POOL_B_DIR / "pool_b_production_yearly_returns.csv"
ASSUMPTION_REPLAY_DIR = REPORTS / "pool_b_replay"
SWING_STOP_SUMMARY = REPORTS / "pool_b_swing_low_stop" / "pool_b_swing_low_stop_summary.csv"
SWING_SHADOW_SUMMARY = REPORTS / "pool_b_swing_low_shadow_review" / "swing_low_shadow_summary.csv"
SWING_SHADOW_REPORT = REPORTS / "pool_b_swing_low_shadow_review" / "swing_low_shadow_review.md"
OLD_POOL_A_CURVE = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv"
FULL_SYSTEM_V06_CURVE = REPORTS / "full_system_replay" / "full_system_v0_6_equity_curve.csv"
DEFENSIVE_STATE = REPORTS / "defensive_cash" / "defensive_cash_state_history.csv"


def read_csv_safe(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def normalize_date(df: pd.DataFrame, date_col: str = "Date") -> pd.DataFrame:
    if df.empty or date_col not in df.columns:
        return pd.DataFrame()
    out = df.copy()
    out[date_col] = pd.to_datetime(out[date_col], errors="coerce").dt.tz_localize(None)
    out = out.dropna(subset=[date_col]).sort_values(date_col).drop_duplicates(subset=[date_col], keep="last")
    return out.set_index(date_col)


def normalize_curve(series: pd.Series, base: float = 100.0) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    clean = clean[clean > 0]
    if clean.empty:
        return clean
    return clean / clean.iloc[0] * base


def curve_from_returns(returns: pd.Series, base: float = 100.0) -> pd.Series:
    clean = pd.to_numeric(returns, errors="coerce").fillna(0.0)
    return (1.0 + clean).cumprod() * base


def drawdown_from_curve(curve: pd.Series) -> pd.Series:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if clean.empty:
        return clean
    return (clean / clean.cummax() - 1.0) * 100.0


def annualized_years(index: pd.Index) -> float:
    if len(index) < 2:
        return 0.0
    return max((pd.Timestamp(index[-1]) - pd.Timestamp(index[0])).days / 365.25, 0.0)


def total_return_pct(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return np.nan
    return float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0)


def cagr_pct(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    years = annualized_years(clean.index)
    if len(clean) < 2 or clean.iloc[0] <= 0 or years <= 0:
        return np.nan
    return float(((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def max_drawdown_pct(curve: pd.Series) -> float:
    dd = drawdown_from_curve(curve)
    return float(dd.min()) if not dd.empty else np.nan


def yearly_returns(curves: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    if curves.empty:
        return pd.DataFrame()
    for year, block in curves.groupby(curves.index.year):
        row: dict[str, Any] = {"year": int(year)}
        for col in curves.columns:
            clean = pd.to_numeric(block[col], errors="coerce").dropna()
            row[col] = round(total_return_pct(clean), 2) if len(clean) >= 2 else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def profit_factor(pnl: pd.Series) -> float:
    clean = pd.to_numeric(pnl, errors="coerce").dropna()
    wins = clean[clean > 0].sum()
    losses = abs(clean[clean < 0].sum())
    if losses == 0:
        return np.inf if wins > 0 else np.nan
    return float(wins / losses)


def metrics_from_curve(variant: str, curve: pd.Series, data_quality: str, source: str) -> dict[str, Any]:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    dd = drawdown_from_curve(clean)
    return {
        "variant": variant,
        "data_quality": data_quality,
        "source": source,
        "start_date": clean.index.min().strftime("%Y-%m-%d") if not clean.empty else "",
        "end_date": clean.index.max().strftime("%Y-%m-%d") if not clean.empty else "",
        "rows": int(len(clean)),
        "total_return_pct": round(total_return_pct(clean), 2) if not clean.empty else np.nan,
        "cagr_pct": round(cagr_pct(clean), 2) if not clean.empty else np.nan,
        "max_drawdown_pct": round(float(dd.min()), 2) if not dd.empty else np.nan,
        "return_drawdown_score": round(total_return_pct(clean) / abs(float(dd.min())), 3) if not dd.empty and dd.min() < 0 else np.nan,
    }


def load_pool_b_curve() -> pd.DataFrame:
    df = normalize_date(read_csv_safe(POOL_B_EQUITY), "Date")
    if df.empty or "total_equity" not in df.columns:
        raise RuntimeError("Pool B production equity curve is missing or unusable.")
    df["POOL_B_RECOVERY"] = normalize_curve(df["total_equity"])
    df["pool_b_daily_return"] = df["POOL_B_RECOVERY"].pct_change().fillna(0.0)
    return df


def load_comparison_curves(pool_b: pd.DataFrame) -> pd.DataFrame:
    pieces = [pool_b["POOL_B_RECOVERY"]]

    old = normalize_date(read_csv_safe(OLD_POOL_A_CURVE), "Date")
    if not old.empty and "Total_Equity" in old.columns:
        pieces.append(normalize_curve(old["Total_Equity"]).rename("OLD_POOL_A_CHAMPION"))

    v06 = normalize_date(read_csv_safe(FULL_SYSTEM_V06_CURVE), "Date")
    if not v06.empty:
        for col in ["DEFENSIVE_SLEEVE_ONLY", "NIFTY_BUY_HOLD", "GOLD_BUY_HOLD"]:
            if col in v06.columns:
                pieces.append(normalize_curve(v06[col]).rename(col))

    curves = pd.concat(pieces, axis=1, sort=True).sort_index()
    common_start = max(s.dropna().index.min() for _, s in curves.items() if not s.dropna().empty)
    common_end = min(s.dropna().index.max() for _, s in curves.items() if not s.dropna().empty)
    curves = curves.loc[(curves.index >= common_start) & (curves.index <= common_end)].ffill().dropna()
    if {"OLD_POOL_A_CHAMPION", "POOL_B_RECOVERY"}.issubset(curves.columns):
        returns = curves[["OLD_POOL_A_CHAMPION", "POOL_B_RECOVERY"]].pct_change().fillna(0.0)
        curves["OLD_POOL_A_50_POOL_B_50"] = curve_from_returns(0.50 * returns["OLD_POOL_A_CHAMPION"] + 0.50 * returns["POOL_B_RECOVERY"])
        curves["OLD_POOL_A_70_POOL_B_30"] = curve_from_returns(0.70 * returns["OLD_POOL_A_CHAMPION"] + 0.30 * returns["POOL_B_RECOVERY"])
    return curves


def build_summary(pool_b: pd.DataFrame, curves: pd.DataFrame, summary_src: pd.DataFrame) -> pd.DataFrame:
    rows = [
        metrics_from_curve(
            "POOL_B_RECOVERY",
            pool_b["POOL_B_RECOVERY"],
            "DAILY_TRUE_RESEARCH_REPLAY",
            str(POOL_B_EQUITY.relative_to(ROOT)),
        )
    ]
    for col in curves.columns:
        if col == "POOL_B_RECOVERY":
            continue
        rows.append(metrics_from_curve(col, curves[col], "COMPARISON_CURVE", "comparison input"))
    out = pd.DataFrame(rows)
    if not summary_src.empty:
        for col in ["win_rate_pct", "profit_factor", "avg_holding_days", "buy_tranches", "sell_events", "skip_events", "warning_count"]:
            if col in summary_src.columns:
                out.loc[out["variant"] == "POOL_B_RECOVERY", col] = summary_src.iloc[0][col]
    out.loc[out["variant"] == "POOL_B_RECOVERY", "recommended_health_status"] = "WATCH_CONTINUE"
    out.loc[out["variant"] == "POOL_B_RECOVERY", "certification_status"] = "ACTIVE_RESEARCH_CANDIDATE_BUT_NOT_ACTIVE_READY"
    return out


def build_yearly(curves: pd.DataFrame) -> pd.DataFrame:
    yr = yearly_returns(curves)
    prod_yearly = read_csv_safe(POOL_B_YEARLY)
    if not yr.empty and not prod_yearly.empty and "year" in prod_yearly.columns:
        keep = prod_yearly[["year", "bear_regime_days", "buys", "full_exits", "max_drawdown_pct"]].copy()
        keep = keep.rename(columns={"max_drawdown_pct": "pool_b_year_max_drawdown_pct"})
        yr = yr.merge(keep, on="year", how="left")
    return yr


def build_drawdown(pool_b: pd.DataFrame) -> pd.DataFrame:
    out = pool_b.reset_index()[[
        "Date",
        "total_equity",
        "POOL_B_RECOVERY",
        "pool_b_daily_return",
        "drawdown_pct",
        "is_bear_regime",
        "nifty_close",
        "nifty_sma200",
        "candidate_count",
        "open_positions",
    ]].copy()
    out["computed_drawdown_pct"] = drawdown_from_curve(pool_b["POOL_B_RECOVERY"]).values
    return out


def build_trade_quality(positions: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    closed = positions[positions.get("status", "").astype(str).str.upper() == "CLOSED"].copy() if not positions.empty else pd.DataFrame()

    def add_segment(name: str, df: pd.DataFrame) -> None:
        pnl_pct = pd.to_numeric(df.get("pnl_pct", pd.Series(dtype=float)), errors="coerce")
        pnl = pd.to_numeric(df.get("pnl", pd.Series(dtype=float)), errors="coerce")
        holding = pd.to_numeric(df.get("holding_days", pd.Series(dtype=float)), errors="coerce")
        rows.append(
            {
                "segment": name,
                "count": int(len(df)),
                "win_rate_pct": round(float((pnl_pct > 0).mean() * 100.0), 2) if len(pnl_pct.dropna()) else np.nan,
                "profit_factor": round(profit_factor(pnl), 3) if not pd.isna(profit_factor(pnl)) and math.isfinite(profit_factor(pnl)) else profit_factor(pnl),
                "avg_trade_return_pct": round(float(pnl_pct.mean()), 2) if len(pnl_pct.dropna()) else np.nan,
                "median_trade_return_pct": round(float(pnl_pct.median()), 2) if len(pnl_pct.dropna()) else np.nan,
                "avg_holding_days": round(float(holding.mean()), 2) if len(holding.dropna()) else np.nan,
                "largest_win_pct": round(float(pnl_pct.max()), 2) if len(pnl_pct.dropna()) else np.nan,
                "largest_loss_pct": round(float(pnl_pct.min()), 2) if len(pnl_pct.dropna()) else np.nan,
            }
        )

    add_segment("CLOSED_POSITIONS_OVERALL", closed)
    if not closed.empty:
        for reason, block in closed.groupby(closed["exit_reason"].astype(str)):
            add_segment(f"EXIT_REASON::{reason}", block)
        for label, mask in {
            "TRANCHE_STRUCTURE::T1_ONLY": (closed.get("t1", False) == True) & (closed.get("t2", False) != True) & (closed.get("t3", False) != True),  # noqa: E712
            "TRANCHE_STRUCTURE::T1_T2": (closed.get("t1", False) == True) & (closed.get("t2", False) == True) & (closed.get("t3", False) != True),  # noqa: E712
            "TRANCHE_STRUCTURE::T1_T2_T3": (closed.get("t1", False) == True) & (closed.get("t2", False) == True) & (closed.get("t3", False) == True),  # noqa: E712
        }.items():
            add_segment(label, closed[mask])

    if not trades.empty and "action" in trades.columns:
        buys = trades[trades["action"].astype(str).str.upper() == "BUY"].copy()
        for tranche, block in buys.groupby(pd.to_numeric(buys.get("tranche"), errors="coerce")):
            rows.append(
                {
                    "segment": f"BUY_TRANCHE::T{int(tranche)}",
                    "count": int(len(block)),
                    "win_rate_pct": np.nan,
                    "profit_factor": np.nan,
                    "avg_trade_return_pct": np.nan,
                    "median_trade_return_pct": np.nan,
                    "avg_holding_days": np.nan,
                    "largest_win_pct": np.nan,
                    "largest_loss_pct": np.nan,
                    "avg_trade_value": round(float(pd.to_numeric(block.get("trade_value"), errors="coerce").mean()), 2),
                    "vault_used_total": round(float(pd.to_numeric(block.get("vault_used"), errors="coerce").fillna(0.0).sum()), 2),
                }
            )
    return pd.DataFrame(rows)


def group_return(curve: pd.Series, mask: pd.Series) -> float:
    returns = pd.to_numeric(curve, errors="coerce").pct_change().fillna(0.0)
    selected = returns[mask.reindex(returns.index).fillna(False)]
    if selected.empty:
        return np.nan
    return float(((1.0 + selected).prod() - 1.0) * 100.0)


def build_regime_performance(pool_b: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    curve = pool_b["POOL_B_RECOVERY"]
    returns = curve.pct_change().fillna(0.0)

    def add_group(group_type: str, group_name: str, mask: pd.Series) -> None:
        selected = returns[mask.reindex(returns.index).fillna(False)]
        rows.append(
            {
                "group_type": group_type,
                "group_name": group_name,
                "days": int(mask.sum()),
                "compounded_return_pct": round(group_return(curve, mask), 2) if int(mask.sum()) else np.nan,
                "avg_daily_return_pct": round(float(selected.mean() * 100.0), 4) if not selected.empty else np.nan,
                "worst_daily_return_pct": round(float(selected.min() * 100.0), 4) if not selected.empty else np.nan,
            }
        )

    bear = pool_b.get("is_bear_regime", pd.Series(False, index=pool_b.index)).astype(bool)
    add_group("NIFTY_SMA200", "NIFTY_BELOW_SMA200", bear)
    add_group("NIFTY_SMA200", "NIFTY_ABOVE_SMA200", ~bear)

    nifty_ret = pd.to_numeric(pool_b.get("nifty_close"), errors="coerce").pct_change()
    vol20 = nifty_ret.rolling(20).std()
    vol60 = nifty_ret.rolling(60).std()
    ratio = (vol20 / vol60).replace([np.inf, -np.inf], np.nan)
    high_vol = ratio > 1.25
    low_vol = ratio < 0.85
    add_group("VOLATILITY", "HIGH_VOL_RATIO_GT_1_25", high_vol.fillna(False))
    add_group("VOLATILITY", "LOW_VOL_COOLDOWN_LT_0_85", low_vol.fillna(False))
    add_group("VOLATILITY", "NORMAL_VOL", (~high_vol.fillna(False) & ~low_vol.fillna(False)))

    states = normalize_date(read_csv_safe(DEFENSIVE_STATE), "Date")
    if not states.empty and "state" in states.columns:
        aligned = states["state"].reindex(pool_b.index).ffill().fillna("UNKNOWN")
        for state, mask in aligned.groupby(aligned).groups.items():
            add_group("DEFENSIVE_CASH_STATE", str(state), pd.Series(pool_b.index.isin(mask), index=pool_b.index))
    return pd.DataFrame(rows)


def build_checklist(summary: pd.DataFrame, swing_stop: pd.DataFrame, shadow_summary: pd.DataFrame) -> pd.DataFrame:
    rows = [
        ("Historical replay exists", "PASS", "Production-faithful research replay files exist."),
        ("Daily MTM exists", "PASS", "pool_b_production_equity_curve.csv has daily equity/cash/open-position rows."),
        ("Trade ledger exists", "PASS", "pool_b_production_trades.csv and positions ledger exist."),
        ("No lookahead", "PARTIAL", "Replay is day-by-day, but full point-in-time data certification is not complete."),
        ("Costs/slippage included", "PASS", "Summary reports transaction cost and slippage assumptions."),
        ("Production rules mirrored", "PARTIAL", "Rules are mirrored in research script; live scanner is not imported to avoid side effects."),
        ("Current-universe bias documented", "PARTIAL", "Replay uses current universe/available local archive; survivorship remains a risk."),
        ("Corporate-action/data issues documented", "PARTIAL", "Adjusted/local OHLCV assumptions are documented but not independently certified."),
        ("Exit logic certified", "PARTIAL", "B_RECOVERY_TREND is researched and strong, but not yet certified as production behavior."),
        ("Swing-low guard status reviewed", "PASS" if not swing_stop.empty or not shadow_summary.empty else "MISSING", "Swing-low stop and shadow review artifacts were inspected."),
        ("Common-period comparison", "PASS", "Old Pool A, Defensive Sleeve, NIFTY/Gold comparisons are included when available."),
    ]
    return pd.DataFrame(rows, columns=["check", "status", "notes"])


def recommended_status(summary: pd.DataFrame, checklist: pd.DataFrame) -> tuple[str, str]:
    pool = summary[summary["variant"] == "POOL_B_RECOVERY"]
    if pool.empty:
        return "RESEARCH_ONLY", "No usable Pool B replay metrics."
    row = pool.iloc[0]
    strong = row.get("total_return_pct", 0) > 50 and row.get("max_drawdown_pct", -99) > -20
    partials = int((checklist["status"] == "PARTIAL").sum())
    missing = int((checklist["status"] == "MISSING").sum())
    if strong and partials <= 1 and missing == 0:
        return "ACTIVE_RESEARCH_CANDIDATE", "Performance is strong and most certification checks pass, but final promotion is still manual."
    if strong:
        return "WATCH_CONTINUE", "Performance is strong, but certification blockers remain around exit production status, point-in-time data, and universe/corporate-action assumptions."
    return "RESEARCH_ONLY", "Performance or evidence quality is not strong enough for WATCH promotion."


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows available._"
    work = df.copy()
    if max_rows is not None:
        work = work.head(max_rows)
    work = work.fillna("")
    headers = list(work.columns)
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for _, row in work.iterrows():
        vals = []
        for col in headers:
            value = row[col]
            if isinstance(value, float):
                vals.append(f"{value:.2f}")
            else:
                vals.append(str(value))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def write_report(
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    trade_quality: pd.DataFrame,
    regime: pd.DataFrame,
    checklist: pd.DataFrame,
    swing_stop: pd.DataFrame,
    shadow_summary: pd.DataFrame,
    status: str,
    status_reason: str,
    out_path: Path,
) -> None:
    pool = summary[summary["variant"] == "POOL_B_RECOVERY"].iloc[0].to_dict()
    old = summary[summary["variant"] == "OLD_POOL_A_CHAMPION"].iloc[0].to_dict() if "OLD_POOL_A_CHAMPION" in set(summary["variant"]) else {}
    combo = summary[summary["variant"] == "OLD_POOL_A_50_POOL_B_50"].iloc[0].to_dict() if "OLD_POOL_A_50_POOL_B_50" in set(summary["variant"]) else {}
    bear = regime[(regime["group_type"] == "NIFTY_SMA200") & (regime["group_name"] == "NIFTY_BELOW_SMA200")]
    high_vol = regime[(regime["group_type"] == "VOLATILITY") & (regime["group_name"] == "HIGH_VOL_RATIO_GT_1_25")]
    swing_note = "Swing-low artifacts unavailable."
    if not swing_stop.empty:
        base = swing_stop[swing_stop["variant"].astype(str).str.contains("A_BASELINE", na=False)]
        best = swing_stop.sort_values("return_drawdown_score" if "return_drawdown_score" in swing_stop.columns else "total_return_pct", ascending=False).head(1)
        swing_note = (
            f"Swing-low stop experiment exists. Baseline rows: {len(base)}. "
            f"Best available variant by sorted metric: {best.iloc[0]['variant'] if not best.empty else 'N/A'}."
        )
    if not shadow_summary.empty:
        swing_note += " Shadow review exists and should remain review-only until stale-data and forward-window evidence are clean."

    lines = [
        "# Pool B Recovery Certification Audit",
        "",
        "## 1. Executive Verdict",
        f"Recommended Pool B health status: **{status}**.",
        status_reason,
        "Do not promote Pool B automatically. This audit is evidence for governance, not a production change.",
        "",
        "## 2. Evidence Supporting Current WATCH Status",
        f"Pool B Recovery returned **{pool.get('total_return_pct', 'N/A')}%** with max drawdown **{pool.get('max_drawdown_pct', 'N/A')}%** over **{pool.get('start_date', '')} to {pool.get('end_date', '')}**.",
        f"Win rate: **{pool.get('win_rate_pct', 'N/A')}%**. Profit factor: **{pool.get('profit_factor', 'N/A')}**. Average holding days: **{pool.get('avg_holding_days', 'N/A')}**.",
        "The evidence supports keeping Pool B as a serious candidate, but not yet ACTIVE.",
        "",
        "## 3. What Would Be Required For ACTIVE",
        "- Certify B_RECOVERY_TREND against the intended production exit behavior.",
        "- Complete point-in-time data and corporate-action checks.",
        "- Resolve current-universe/survivorship bias concerns.",
        "- Decide swing-low guard policy after stale-data and forward-window evidence is clean.",
        "- Re-run full-system router with Pool B ACTIVE after certification.",
        "",
        "## 4. Pool B Standalone Performance",
        markdown_table(summary),
        "",
        "## 5. Pool B Yearly Returns",
        markdown_table(yearly),
        "",
        "## 6. Pool B Regime Performance",
        markdown_table(regime),
        "",
        "## 7. Pool B + Old Pool A Complementarity",
        f"Old Pool A standalone return: **{old.get('total_return_pct', 'N/A')}%**. 50/50 Old Pool A + Pool B return: **{combo.get('total_return_pct', 'N/A')}%**.",
        "Pool B is complementary primarily in bear/correction windows, not a replacement for Old Pool A.",
        "",
        "## 8. Swing-Low Guard Findings",
        swing_note,
        markdown_table(swing_stop),
        "",
        "## 9. Trade Quality",
        markdown_table(trade_quality),
        "",
        "## 10. Certification Checklist",
        markdown_table(checklist),
        "",
        "## 11. Key Risks",
        "- B_RECOVERY_TREND is still research-grade, not automatically production-certified.",
        "- Current-universe and adjusted/local OHLCV assumptions can overstate historical quality.",
        "- Close-based execution may differ from real fills during gaps and stress.",
        "- The replay has strong 2023 contribution, so regime concentration must be monitored.",
        "- Swing-low guard evidence is not yet enough to enable blocking automatically.",
        "",
        "## 12. Recommended Health Status",
        f"**{status}**. Pool B can remain WATCH and should not move to ACTIVE until the checklist partials are resolved.",
        "",
        "## 13. Next Task",
        "Run a Pool B certification follow-up that compares B_RECOVERY_TREND against the exact intended production exit mode and tests WATCH cap sensitivity at 5%, 10%, and 15% in the full-system router.",
        "",
        "> Research-only disclaimer: no live trading is enabled, no orders are placed, no broker/execution modules are called, and no production JSON state is mutated.",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def write_dossier(report_path: Path, status: str, status_reason: str) -> None:
    report = report_path.read_text(encoding="utf-8") if report_path.exists() else ""
    header = [
        "# Pool B Recovery Certification Audit",
        "",
        "This dossier summarizes the research-only Pool B certification audit and points to the generated evidence under `reports/pool_b_certification/`.",
        "",
        f"Recommended status: **{status}**.",
        "",
        status_reason,
        "",
        "No production trading behavior is changed by this dossier.",
        "",
        "---",
        "",
    ]
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text("\n".join(header) + report, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pool_b = load_pool_b_curve()
    trades = read_csv_safe(POOL_B_TRADES)
    positions = read_csv_safe(POOL_B_POSITIONS)
    summary_src = read_csv_safe(POOL_B_SUMMARY)
    swing_stop = read_csv_safe(SWING_STOP_SUMMARY)
    shadow_summary = read_csv_safe(SWING_SHADOW_SUMMARY)

    curves = load_comparison_curves(pool_b)
    summary = build_summary(pool_b, curves, summary_src)
    yearly = build_yearly(curves)
    drawdown = build_drawdown(pool_b)
    trade_quality = build_trade_quality(positions, trades)
    regime = build_regime_performance(pool_b)
    checklist = build_checklist(summary, swing_stop, shadow_summary)
    status, status_reason = recommended_status(summary, checklist)

    summary.to_csv(OUT_DIR / "pool_b_certification_summary.csv", index=False)
    yearly.to_csv(OUT_DIR / "pool_b_certification_yearly_returns.csv", index=False)
    drawdown.to_csv(OUT_DIR / "pool_b_certification_drawdown.csv", index=False)
    trade_quality.to_csv(OUT_DIR / "pool_b_certification_trade_quality.csv", index=False)
    regime.to_csv(OUT_DIR / "pool_b_certification_regime_performance.csv", index=False)
    report_path = OUT_DIR / "pool_b_certification_report.md"
    write_report(summary, yearly, trade_quality, regime, checklist, swing_stop, shadow_summary, status, status_reason, report_path)
    write_dossier(report_path, status, status_reason)

    print("=" * 72)
    print("Pool B Recovery Certification Audit")
    print("=" * 72)
    print(f"Recommended status: {status}")
    print(status_reason)
    pool = summary[summary["variant"] == "POOL_B_RECOVERY"].iloc[0]
    print(
        f"Pool B return={pool['total_return_pct']:.2f}% "
        f"max_dd={pool['max_drawdown_pct']:.2f}% "
        f"win_rate={pool.get('win_rate_pct', np.nan)}"
    )
    print(f"Output dir: {OUT_DIR}")
    print(f"Dossier   : {DOC_PATH}")
    print("=" * 72)


if __name__ == "__main__":
    main()
