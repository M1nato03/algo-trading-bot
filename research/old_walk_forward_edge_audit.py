"""Research-only audit of the old Quant Sniper v8 walk-forward engine.

This script reads archived walk-forward outputs and writes analysis reports
under reports/old_system_audit/. It does not call broker/execution code and
does not mutate production trading state.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive"
REPORT_DIR = ROOT / "reports" / "old_system_audit"
DOSSIER = ROOT / "docs" / "strategy_dossiers" / "OLD_WALK_FORWARD_EDGE_AUDIT.md"

EQUITY_FILE = ARCHIVE / "walk_forward_equity.csv"
TRADES_FILE = ARCHIVE / "walk_forward_trades.csv"
LEDGER_FILE = ARCHIVE / "realistic_ledger.csv"
NIFTY_CACHE = ROOT / "reports" / "full_system_replay" / "nifty_benchmark_cache.csv"

INITIAL_CAPITAL = 1_000_000.0


def read_csv_safe(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    return pd.read_csv(path, **kwargs)


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows available._"
    work = df.copy()
    if max_rows is not None:
        work = work.head(max_rows)
    work = work.fillna("")
    headers = list(work.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in work.iterrows():
        values: list[str] = []
        for col in headers:
            value = row[col]
            if isinstance(value, float):
                values.append(f"{value:.2f}")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def pct_return(series: pd.Series) -> float:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return np.nan
    return float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0)


def cagr(series: pd.Series, dates: pd.Series) -> float:
    clean = pd.DataFrame({"value": pd.to_numeric(series, errors="coerce"), "date": dates}).dropna()
    if len(clean) < 2:
        return np.nan
    start = float(clean["value"].iloc[0])
    end = float(clean["value"].iloc[-1])
    years = (clean["date"].iloc[-1] - clean["date"].iloc[0]).days / 365.25
    if start <= 0 or years <= 0:
        return np.nan
    return float(((end / start) ** (1.0 / years) - 1.0) * 100.0)


def drawdown(series: pd.Series) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce")
    return (clean / clean.cummax() - 1.0) * 100.0


def load_equity() -> pd.DataFrame:
    equity = read_csv_safe(EQUITY_FILE)
    if equity.empty:
        raise FileNotFoundError(f"Missing or empty {EQUITY_FILE}")
    equity["Date"] = pd.to_datetime(equity["Date"], errors="coerce").dt.tz_localize(None)
    equity["Total_Equity"] = pd.to_numeric(equity["Total_Equity"], errors="coerce")
    equity["Open_Positions"] = pd.to_numeric(equity.get("Open_Positions"), errors="coerce")
    equity["Open_Market_Value"] = pd.to_numeric(equity.get("Open_Market_Value"), errors="coerce")
    equity["Cash"] = pd.to_numeric(equity.get("Cash"), errors="coerce")
    equity = equity.dropna(subset=["Date", "Total_Equity"]).sort_values("Date")
    equity = equity.drop_duplicates(subset=["Date"], keep="last").reset_index(drop=True)
    equity["Strategy_Normalized"] = equity["Total_Equity"] / equity["Total_Equity"].iloc[0] * 100.0
    equity["Strategy_Drawdown_Pct"] = drawdown(equity["Total_Equity"])
    return equity


def load_nifty(equity: pd.DataFrame) -> pd.DataFrame:
    benchmark = read_csv_safe(NIFTY_CACHE)
    if benchmark.empty or not {"Date", "Close"}.issubset(benchmark.columns):
        return pd.DataFrame()
    benchmark["Date"] = pd.to_datetime(benchmark["Date"], errors="coerce").dt.tz_localize(None)
    benchmark["Nifty_Close"] = pd.to_numeric(benchmark["Close"], errors="coerce")
    benchmark = benchmark.dropna(subset=["Date", "Nifty_Close"]).sort_values("Date")
    benchmark = benchmark.drop_duplicates(subset=["Date"], keep="last")
    comparison = pd.merge_asof(
        equity[
            [
                "Date",
                "Cash",
                "Open_Positions",
                "Open_Market_Value",
                "Total_Equity",
                "Strategy_Normalized",
                "Strategy_Drawdown_Pct",
            ]
        ].sort_values("Date"),
        benchmark[["Date", "Nifty_Close"]].sort_values("Date"),
        on="Date",
        direction="backward",
    ).dropna(subset=["Nifty_Close"])
    comparison["Nifty_Normalized"] = comparison["Nifty_Close"] / comparison["Nifty_Close"].iloc[0] * 100.0
    comparison["Nifty_Drawdown_Pct"] = drawdown(comparison["Nifty_Close"])
    return comparison


def period_return(block: pd.DataFrame, value_col: str) -> float:
    clean = block.dropna(subset=[value_col])
    if len(clean) < 2 or clean[value_col].iloc[0] == 0:
        return np.nan
    return float((clean[value_col].iloc[-1] / clean[value_col].iloc[0] - 1.0) * 100.0)


def build_yearly_returns(comparison: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for year, block in comparison.groupby(comparison["Date"].dt.year):
        strategy_return = period_return(block, "Total_Equity")
        nifty_return = period_return(block, "Nifty_Close")
        rows.append(
            {
                "year": int(year),
                "strategy_return_pct": round(strategy_return, 2),
                "nifty_return_pct": round(nifty_return, 2),
                "excess_return_pct": round(strategy_return - nifty_return, 2),
                "strategy_max_drawdown_pct": round(float(block["Strategy_Drawdown_Pct"].min()), 2),
                "nifty_max_drawdown_pct": round(float(block["Nifty_Drawdown_Pct"].min()), 2),
                "avg_open_positions": round(float(block.get("Open_Positions", pd.Series(dtype=float)).mean()), 2)
                if "Open_Positions" in block.columns
                else np.nan,
            }
        )
    return pd.DataFrame(rows)


def build_monthly_returns(comparison: pd.DataFrame) -> pd.DataFrame:
    work = comparison.copy()
    work["year"] = work["Date"].dt.year
    work["month"] = work["Date"].dt.month
    rows: list[dict[str, Any]] = []
    for (year, month), block in work.groupby(["year", "month"]):
        strategy_return = period_return(block, "Total_Equity")
        nifty_return = period_return(block, "Nifty_Close")
        rows.append(
            {
                "year": int(year),
                "month": int(month),
                "strategy_return_pct": round(strategy_return, 2),
                "nifty_return_pct": round(nifty_return, 2),
                "excess_return_pct": round(strategy_return - nifty_return, 2),
            }
        )
    return pd.DataFrame(rows)


def build_drawdown_periods(equity: pd.DataFrame) -> pd.DataFrame:
    work = equity[["Date", "Total_Equity"]].copy()
    work["running_max"] = work["Total_Equity"].cummax()
    work["drawdown_pct"] = drawdown(work["Total_Equity"])
    periods: list[dict[str, Any]] = []
    in_dd = False
    start_date = None
    trough_date = None
    trough_dd = 0.0
    peak_value = 0.0

    for _, row in work.iterrows():
        dd = float(row["drawdown_pct"])
        if dd < 0 and not in_dd:
            in_dd = True
            start_date = pd.Timestamp(row["Date"])
            trough_date = pd.Timestamp(row["Date"])
            trough_dd = dd
            peak_value = float(row["running_max"])
        elif dd < 0 and in_dd:
            if dd < trough_dd:
                trough_dd = dd
                trough_date = pd.Timestamp(row["Date"])
        elif dd >= 0 and in_dd:
            recovery_date = pd.Timestamp(row["Date"])
            periods.append(
                {
                    "drawdown_start": start_date.date().isoformat(),
                    "trough_date": trough_date.date().isoformat() if trough_date is not None else "",
                    "recovery_date": recovery_date.date().isoformat(),
                    "max_drawdown_pct": round(trough_dd, 2),
                    "days_to_trough": int((trough_date - start_date).days) if start_date is not None and trough_date is not None else np.nan,
                    "days_to_recovery": int((recovery_date - start_date).days) if start_date is not None else np.nan,
                    "peak_equity": round(peak_value, 2),
                }
            )
            in_dd = False
            start_date = None
            trough_date = None
            trough_dd = 0.0
            peak_value = 0.0

    if in_dd and start_date is not None:
        final_date = pd.Timestamp(work["Date"].iloc[-1])
        periods.append(
            {
                "drawdown_start": start_date.date().isoformat(),
                "trough_date": trough_date.date().isoformat() if trough_date is not None else "",
                "recovery_date": "",
                "max_drawdown_pct": round(trough_dd, 2),
                "days_to_trough": int((trough_date - start_date).days) if trough_date is not None else np.nan,
                "days_to_recovery": "",
                "peak_equity": round(peak_value, 2),
                "open_days_so_far": int((final_date - start_date).days),
            }
        )

    periods_df = pd.DataFrame(periods)
    if not periods_df.empty:
        periods_df = periods_df.sort_values("max_drawdown_pct").reset_index(drop=True)
    return periods_df


def load_trades() -> pd.DataFrame:
    trades = read_csv_safe(TRADES_FILE)
    if trades.empty:
        return trades
    trades["entry_date"] = pd.to_datetime(trades["entry_date"], errors="coerce")
    trades["exit_date"] = pd.to_datetime(trades["exit_date"], errors="coerce")
    for col in [
        "entry_probability",
        "entry_threshold",
        "dist_sma_200",
        "entry_volume",
        "holding_days",
        "entry_value",
        "gross_pnl",
        "friction_cost",
        "net_pnl",
    ]:
        if col in trades.columns:
            trades[col] = pd.to_numeric(trades[col], errors="coerce")
    if {"net_pnl", "entry_value"}.issubset(trades.columns):
        trades["return_pct"] = trades["net_pnl"] / trades["entry_value"].replace(0, np.nan) * 100.0
    return trades


def summarize_trades(trades: pd.DataFrame, ledger: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    if not trades.empty:
        completed = trades.dropna(subset=["exit_date"]).copy()
        rows.append(
            {
                "source": "walk_forward_trades",
                "total_trades": int(len(trades)),
                "completed_trades": int(len(completed)),
                "win_rate_pct": round(float((completed["net_pnl"] > 0).mean() * 100.0), 2),
                "avg_return_pct": round(float(completed["return_pct"].mean()), 2),
                "median_return_pct": round(float(completed["return_pct"].median()), 2),
                "avg_holding_days": round(float(completed["holding_days"].mean()), 2),
                "avg_entry_probability": round(float(completed["entry_probability"].mean()), 4),
                "avg_entry_threshold": round(float(completed["entry_threshold"].mean()), 4),
                "total_net_pnl": round(float(completed["net_pnl"].sum()), 2),
                "total_friction_cost": round(float(completed["friction_cost"].sum()), 2),
                "take_profit_count": int((completed["exit_reason"] == "TAKE_PROFIT").sum()),
                "stop_loss_count": int((completed["exit_reason"] == "STOP_LOSS").sum()),
                "time_exit_count": int((completed["exit_reason"] == "TIME_EXIT").sum()),
            }
        )
    if not ledger.empty:
        work = ledger.copy()
        for col in ["net_pnl", "position_value", "sweep_threshold", "probability", "holding_days"]:
            if col in work.columns:
                work[col] = pd.to_numeric(work[col], errors="coerce")
        if {"net_pnl", "position_value"}.issubset(work.columns):
            work["return_pct"] = work["net_pnl"] / work["position_value"].replace(0, np.nan) * 100.0
        rows.append(
            {
                "source": "realistic_ledger",
                "total_trades": int(len(work)),
                "completed_trades": int(work["exit_date"].notna().sum()) if "exit_date" in work.columns else int(len(work)),
                "win_rate_pct": round(float((work["net_pnl"] > 0).mean() * 100.0), 2) if "net_pnl" in work.columns else np.nan,
                "avg_return_pct": round(float(work["return_pct"].mean()), 2) if "return_pct" in work.columns else np.nan,
                "median_return_pct": round(float(work["return_pct"].median()), 2) if "return_pct" in work.columns else np.nan,
                "avg_holding_days": round(float(work["holding_days"].mean()), 2) if "holding_days" in work.columns else np.nan,
                "avg_entry_probability": round(float(work["probability"].mean()), 4) if "probability" in work.columns else np.nan,
                "avg_entry_threshold": round(float(work["buy_threshold"].astype(float).mean()), 4) if "buy_threshold" in work.columns else np.nan,
                "total_net_pnl": round(float(work["net_pnl"].sum()), 2) if "net_pnl" in work.columns else np.nan,
                "total_friction_cost": round(float(work["friction_cost"].sum()), 2) if "friction_cost" in work.columns else np.nan,
                "take_profit_count": int((work["exit_reason"] == "TAKE_PROFIT").sum()) if "exit_reason" in work.columns else np.nan,
                "stop_loss_count": int((work["exit_reason"] == "STOP_LOSS").sum()) if "exit_reason" in work.columns else np.nan,
                "time_exit_count": int((work["exit_reason"] == "TIME_EXIT").sum()) if "exit_reason" in work.columns else np.nan,
            }
        )
    return pd.DataFrame(rows)


def trade_frequency_by_year(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty or "entry_date" not in trades.columns:
        return pd.DataFrame()
    work = trades.dropna(subset=["entry_date"]).copy()
    work["year"] = work["entry_date"].dt.year
    grouped = work.groupby("year").agg(
        trades=("ticker", "count"),
        win_rate_pct=("net_pnl", lambda s: float((s > 0).mean() * 100.0)),
        avg_return_pct=("return_pct", "mean"),
        avg_probability=("entry_probability", "mean"),
        avg_threshold=("entry_threshold", "mean"),
        total_net_pnl=("net_pnl", "sum"),
    )
    grouped = grouped.reset_index()
    for col in ["win_rate_pct", "avg_return_pct", "avg_probability", "avg_threshold", "total_net_pnl"]:
        grouped[col] = grouped[col].round(2)
    return grouped


def regime_labels(year: int) -> str:
    mapping = {
        2017: "bull phase",
        2018: "correction/chop",
        2019: "pre-COVID trend",
        2020: "COVID crash/recovery",
        2021: "bull",
        2022: "weak-bull/chop",
        2023: "trend/sector rotation",
        2024: "trend/sector rotation",
        2025: "current/defensive strength",
        2026: "current/defensive strength",
    }
    return mapping.get(int(year), "other")


def build_regime_behavior(yearly: pd.DataFrame) -> pd.DataFrame:
    if yearly.empty:
        return yearly
    out = yearly.copy()
    out["regime_label"] = out["year"].map(regime_labels)
    out["behavior_read"] = np.where(
        out["excess_return_pct"] > 0,
        "outperformed",
        np.where(out["excess_return_pct"] < 0, "underperformed", "matched"),
    )
    out["risk_posture_inferred"] = np.where(
        out["strategy_max_drawdown_pct"] > out["nifty_max_drawdown_pct"],
        "defensive_vs_nifty",
        "more_or_equal_drawdown",
    )
    return out


def data_inventory() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    files = [
        (EQUITY_FILE, "walk-forward equity curve", "Daily cash/open positions/total equity/drawdown."),
        (TRADES_FILE, "walk-forward trade log", "Closed trade ledger from event-driven simulator."),
        (LEDGER_FILE, "threshold realistic ledger", "Phase 12 threshold-sweep OOS ledger, mainly threshold 0.60 context."),
        (ARCHIVE / "walk_forward_engine.py", "old signal engine", "Generates OOS XGBoost probabilities by rolling yearly folds."),
        (ARCHIVE / "walk_forward_portfolio_sim.py", "old portfolio simulator", "Dynamic threshold, ATR risk sizing, volume veto, TP/SL/time exit."),
        (ARCHIVE / "realistic_backtester.py", "threshold sweeper", "Bull threshold sweep including 0.60; different OOS-only experiment."),
        (ARCHIVE / "plot_benchmark.py", "benchmark plotter", "Strategy vs NIFTY benchmark calculation script."),
        (ARCHIVE / "plot_equity_curve.py", "threshold equity plotter", "Step-wise realized equity for sweep_threshold 0.60."),
        (NIFTY_CACHE, "NIFTY benchmark cache", "Local benchmark cache used to avoid live downloads in this audit."),
    ]
    for path, role, notes in files:
        rows.append(
            {
                "file": str(path.relative_to(ROOT)),
                "exists": path.exists(),
                "bytes": path.stat().st_size if path.exists() else 0,
                "role": role,
                "notes": notes,
            }
        )
    return pd.DataFrame(rows)


def top_trades(trades: pd.DataFrame, largest: bool = True, n: int = 10) -> pd.DataFrame:
    if trades.empty or "net_pnl" not in trades.columns:
        return pd.DataFrame()
    cols = [
        "entry_date",
        "exit_date",
        "ticker",
        "entry_probability",
        "entry_threshold",
        "entry_regime",
        "exit_reason",
        "holding_days",
        "return_pct",
        "net_pnl",
    ]
    available = [col for col in cols if col in trades.columns]
    return trades.sort_values("net_pnl", ascending=not largest)[available].head(n)


def write_reports(
    inventory: pd.DataFrame,
    yearly: pd.DataFrame,
    monthly: pd.DataFrame,
    drawdowns: pd.DataFrame,
    trade_summary: pd.DataFrame,
    trade_yearly: pd.DataFrame,
    best_trades: pd.DataFrame,
    worst_trades: pd.DataFrame,
    comparison: pd.DataFrame,
) -> None:
    strategy_cagr = cagr(comparison["Total_Equity"], comparison["Date"])
    nifty_cagr = cagr(comparison["Nifty_Close"], comparison["Date"]) if "Nifty_Close" in comparison.columns else np.nan
    strategy_max_dd = float(comparison["Strategy_Drawdown_Pct"].min())
    nifty_max_dd = float(comparison["Nifty_Drawdown_Pct"].min()) if "Nifty_Drawdown_Pct" in comparison.columns else np.nan
    best_year = yearly.sort_values("strategy_return_pct", ascending=False).head(1)
    worst_year = yearly.sort_values("strategy_return_pct", ascending=True).head(1)

    edge_sources = pd.DataFrame(
        [
            {
                "edge_source": "ENTRY_ALPHA",
                "classification": "supported",
                "evidence": "Walk-forward OOS probabilities generated by archive/walk_forward_engine.py; trades have positive full-period CAGR and positive aggregate net PnL.",
            },
            {
                "edge_source": "REGIME_FILTER",
                "classification": "supported",
                "evidence": "archive/walk_forward_portfolio_sim.py uses Dist_SMA_200 to set bull/bear dynamic thresholds.",
            },
            {
                "edge_source": "SELECTIVITY_THRESHOLD",
                "classification": "supported",
                "evidence": "Dynamic probability gates of 0.50 in bull and 0.65 in bear reduce buys to ranked candidates; threshold 0.60 belongs mainly to later realistic_backtester sweep.",
            },
            {
                "edge_source": "EXPOSURE_CONTROL",
                "classification": "supported",
                "evidence": "Max 10 positions, 2% ATR risk sizing, 20% single-position cap, and volume veto are explicit in walk_forward_portfolio_sim.py.",
            },
            {
                "edge_source": "EXIT_LOGIC",
                "classification": "supported",
                "evidence": "Hard +3 ATR take-profit, -2 ATR stop, 20-day time exit, and conservative same-day stop-first logic.",
            },
            {
                "edge_source": "POSITION_SIZING",
                "classification": "supported",
                "evidence": "ATR risk parity sizes positions by account risk and caps capital concentration.",
            },
            {
                "edge_source": "DEFENSIVE_ASSET_ROTATION",
                "classification": "not_present_in_old_walk_forward",
                "evidence": "Old walk-forward equity/trade files do not include Gold/Bharat Bond sleeve allocation.",
            },
            {
                "edge_source": "POOL_B_DIP_BUYING",
                "classification": "not_present_in_old_walk_forward",
                "evidence": "Old walk-forward simulator is one long-equity ML strategy, not the newer Pool B dip engine.",
            },
            {
                "edge_source": "UNKNOWN",
                "classification": "partial",
                "evidence": "Some signal quality may come from feature engineering/model tuning; full attribution requires fold-level feature importance/SHAP not present in the equity file.",
            },
        ]
    )

    lines = [
        "# Old Quant Sniper v8 Walk-Forward Edge Audit",
        "",
        "## Executive Answer",
        "The old walk-forward system is still worth preserving as a reference engine. Its edge appears to come less from one magic signal and more from the combination of walk-forward discipline, probability selectivity, SMA200-aware dynamic thresholds, ATR risk sizing, hard exits, volume vetoes, and max-position exposure control.",
        "",
        "## Full-Period Metrics",
        f"- Date range: **{comparison['Date'].min().date()} to {comparison['Date'].max().date()}**",
        f"- Strategy CAGR: **{strategy_cagr:.2f}%**",
        f"- NIFTY CAGR: **{nifty_cagr:.2f}%**",
        f"- Strategy max drawdown: **{strategy_max_dd:.2f}%**",
        f"- NIFTY max drawdown: **{nifty_max_dd:.2f}%**",
        f"- Best strategy year: **{int(best_year.iloc[0]['year']) if not best_year.empty else 'N/A'}**",
        f"- Worst strategy year: **{int(worst_year.iloc[0]['year']) if not worst_year.empty else 'N/A'}**",
        "",
        "## 1. Data Inventory",
        markdown_table(inventory),
        "",
        "## 2. Yearly Performance Breakdown",
        markdown_table(yearly),
        "",
        "## 3. Drawdown Periods",
        markdown_table(drawdowns.head(12)),
        "",
        "## 4. Trade Summary",
        markdown_table(trade_summary),
        "",
        "## 5. Trade Frequency By Year",
        markdown_table(trade_yearly),
        "",
        "## 6. Biggest Winners",
        markdown_table(best_trades),
        "",
        "## 7. Biggest Losers",
        markdown_table(worst_trades),
        "",
        "## 8. Threshold 60 Audit",
        "Threshold `0.60` is clearly present in the later `realistic_backtester.py` bull-threshold sweep and `plot_equity_curve.py` filters `realistic_ledger.csv` to `sweep_threshold == 0.60`. It should **not** be blindly treated as the entire old walk-forward engine. The walk-forward portfolio simulator currently uses a dynamic threshold: `0.50` when the stock is above SMA200 and `0.65` when below SMA200. The older realistic ledger also uses `0.60` as the bull sweep threshold but a stricter `0.75` bear threshold. So the correct preservation principle is not the literal number 0.60; it is **regime-aware probability selectivity**.",
        "",
        "## 9. Behavior By Regime",
        markdown_table(build_regime_behavior(yearly)),
        "",
        "## 10. Edge Diagnosis",
        markdown_table(edge_sources),
        "",
        "## 11. Old System vs Current Architecture",
        "| Old behavior | Current component mapping | Preserve/upgrade note |",
        "| --- | --- | --- |",
        "| Bull participation through XGBoost probability ranking | Pool A / C466 / momentum sleeve | Preserve walk-forward validation and ranked candidate selection. |",
        "| SMA200-aware dynamic thresholds | Defensive Cash Classifier / router selectivity | Upgrade into explicit regime state, but keep selectivity. |",
        "| ATR stop, ATR take-profit, 20-day time exit | C466 exits / Pool B exit experiments | Preserve hard risk exits; test changes in shadow first. |",
        "| ATR risk parity + max position cap | Portfolio risk engine | Preserve sizing discipline; avoid naive always-fully-invested routing. |",
        "| Volume veto | Data Quality / Liquidity Guard | Preserve. This is boring but likely important. |",
        "| No explicit defensive assets | Defensive Sleeve | Upgrade, but benchmark it against the old risk profile. |",
        "| No Pool B dip system | Pool B | Add only if it proves robustness over the same battlefield. |",
        "",
        "## 12. What We Must Not Break",
        "- Preserve the old system's selectivity and ranked entry discipline.",
        "- Preserve drawdown control through max slots, ATR sizing, and hard exits.",
        "- Preserve walk-forward testing as the gold standard.",
        "- Avoid always-100%-invested routers if the old system's restraint was part of the edge.",
        "- Do not replace proven old behavior with newer modules until they beat it on return, drawdown, or robustness.",
        "",
        "## 13. What Can Be Upgraded",
        "- Replace vague threshold language with explicit regime-aware gates.",
        "- Route defensive states to the 70% Gold / 30% Bharat Bond sleeve.",
        "- Use Pool B for bear/correction environments only after production-faithful replay is certified.",
        "- Add Data Quality and Corporate Action Guards around the old features and price inputs.",
        "- Add explainability/agent annotations without letting current-data agents change historical returns.",
        "",
        "## 14. Final Verdict",
        "The old system should be preserved as the champion benchmark. The likely core edge is the combination of walk-forward OOS modeling, regime-aware probability thresholds, ATR risk parity, limited slots, volume vetoes, and hard exits. Outdated pieces include unclear threshold naming, lack of explicit defensive sleeve, and limited explainability. The new architecture should copy the old system's selectivity and risk discipline, not bulldoze it with a permanently invested router.",
        "",
        "## 15. Next Recommended Task",
        "Run the new multi-model system and the old walk-forward engine over the same 2017-2026 battlefield with identical benchmark, costs, and reporting. The upgrade earns promotion only if it beats the old champion on CAGR/drawdown consistency, not just narrative elegance.",
        "",
        "> Research-only audit. No live trading, broker routing, production JSON mutation, or universe mutation.",
    ]
    report_text = "\n".join(lines)
    (REPORT_DIR / "old_system_edge_audit_report.md").write_text(report_text, encoding="utf-8")
    DOSSIER.parent.mkdir(parents=True, exist_ok=True)
    DOSSIER.write_text(report_text, encoding="utf-8")


def main() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    equity = load_equity()
    comparison = load_nifty(equity)
    if comparison.empty:
        comparison = equity.copy()
        comparison["Nifty_Close"] = np.nan
        comparison["Nifty_Drawdown_Pct"] = np.nan

    trades = load_trades()
    ledger = read_csv_safe(LEDGER_FILE)
    inventory = data_inventory()
    yearly = build_yearly_returns(comparison)
    monthly = build_monthly_returns(comparison)
    drawdowns = build_drawdown_periods(equity)
    trade_summary = summarize_trades(trades, ledger)
    trade_yearly = trade_frequency_by_year(trades)
    best_trades = top_trades(trades, largest=True)
    worst_trades = top_trades(trades, largest=False)

    yearly.to_csv(REPORT_DIR / "old_system_yearly_returns.csv", index=False)
    monthly.to_csv(REPORT_DIR / "old_system_monthly_returns.csv", index=False)
    drawdowns.to_csv(REPORT_DIR / "old_system_drawdown_periods.csv", index=False)
    trade_summary.to_csv(REPORT_DIR / "old_system_trade_summary.csv", index=False)
    trade_yearly.to_csv(REPORT_DIR / "old_system_trade_frequency_by_year.csv", index=False)
    best_trades.to_csv(REPORT_DIR / "old_system_biggest_winners.csv", index=False)
    worst_trades.to_csv(REPORT_DIR / "old_system_biggest_losers.csv", index=False)
    inventory.to_csv(REPORT_DIR / "old_system_data_inventory.csv", index=False)

    write_reports(
        inventory=inventory,
        yearly=yearly,
        monthly=monthly,
        drawdowns=drawdowns,
        trade_summary=trade_summary,
        trade_yearly=trade_yearly,
        best_trades=best_trades,
        worst_trades=worst_trades,
        comparison=comparison,
    )

    strategy_cagr = cagr(comparison["Total_Equity"], comparison["Date"])
    nifty_cagr = cagr(comparison["Nifty_Close"], comparison["Date"])
    print("=" * 72)
    print(" Quant Sniper v8 - Old Walk-Forward Edge Audit")
    print("=" * 72)
    print(f"Date range         : {comparison['Date'].min().date()} to {comparison['Date'].max().date()}")
    print(f"Strategy CAGR      : {strategy_cagr:.2f}%")
    print(f"NIFTY CAGR         : {nifty_cagr:.2f}%")
    print(f"Strategy Max DD    : {comparison['Strategy_Drawdown_Pct'].min():.2f}%")
    print(f"NIFTY Max DD       : {comparison['Nifty_Drawdown_Pct'].min():.2f}%")
    print(f"Trades             : {len(trades):,}")
    print(f"Report             : {REPORT_DIR / 'old_system_edge_audit_report.md'}")
    print("=" * 72)


if __name__ == "__main__":
    main()
