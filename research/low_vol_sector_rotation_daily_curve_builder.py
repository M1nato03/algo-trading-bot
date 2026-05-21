"""Build daily MTM curve for Low-Vol Sector Rotation.

Research-only daily mark-to-market reconstruction from the existing monthly
sector rotation trade log. The script writes only under
reports/sector_rotation_daily/ and does not call broker/execution code, mutate
production JSON state, or modify Pool A / Pool B logic.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import math

import numpy as np
import pandas as pd

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    HAS_MATPLOTLIB = True
except Exception:
    plt = None
    HAS_MATPLOTLIB = False

try:
    from PIL import Image, ImageDraw

    HAS_PIL = True
except Exception:
    Image = None
    ImageDraw = None
    HAS_PIL = False


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "sector_rotation_daily"

SECTOR_DIR = REPORTS / "sector_rotation"
TRADES_FILE = SECTOR_DIR / "sector_rotation_trades.csv"
MONTHLY_CURVE_FILE = SECTOR_DIR / "sector_rotation_equity_curve.csv"
MONTHLY_RETURNS_FILE = SECTOR_DIR / "sector_rotation_monthly_returns.csv"
MONTHLY_SUMMARY_FILE = SECTOR_DIR / "sector_rotation_curve_summary.csv"
RAW_PRICE_CACHE = ROOT / "archive" / "raw_nifty500_cache.csv"

VARIANT = "LOW_VOL_SECTOR_FILTER"
COST_PCT = 0.003  # sector experiment uses 30 bps per monthly holding
BASE_EQUITY = 100.0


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


def normalize_base_symbol(symbol: str) -> str:
    text = str(symbol).strip().upper()
    if text.endswith(".NS"):
        text = text[:-3]
    return text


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


def load_low_vol_trades() -> pd.DataFrame:
    trades = read_csv_safe(TRADES_FILE)
    required = {
        "entry_date",
        "exit_date",
        "yf_symbol",
        "ticker",
        "sector",
        "entry_close",
        "exit_close",
        "net_return_pct",
        "variant",
    }
    if trades.empty or not required.issubset(trades.columns):
        raise ValueError("sector_rotation_trades.csv is missing required Low-Vol trade columns.")
    trades = trades.loc[trades["variant"] == VARIANT].copy()
    if trades.empty:
        raise ValueError("No LOW_VOL_SECTOR_FILTER rows found in sector_rotation_trades.csv.")
    trades["entry_date"] = pd.to_datetime(trades["entry_date"], errors="coerce")
    trades["exit_date"] = pd.to_datetime(trades["exit_date"], errors="coerce")
    trades["score_date"] = pd.to_datetime(trades.get("score_date"), errors="coerce")
    trades["base_symbol"] = trades["yf_symbol"].map(normalize_base_symbol)
    trades = trades.dropna(subset=["entry_date", "exit_date", "entry_close", "exit_close"])
    return trades.sort_values(["entry_date", "exit_date", "base_symbol"]).reset_index(drop=True)


def load_price_cache(symbols: set[str], start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    if not RAW_PRICE_CACHE.exists():
        raise FileNotFoundError(f"Local price cache missing: {RAW_PRICE_CACHE}")
    prices = pd.read_csv(
        RAW_PRICE_CACHE,
        usecols=["Date", "Ticker", "Close"],
    )
    prices["Date"] = pd.to_datetime(prices["Date"], errors="coerce")
    prices["Ticker"] = prices["Ticker"].astype(str).str.upper()
    prices = prices[
        (prices["Ticker"].isin(symbols))
        & (prices["Date"] >= start)
        & (prices["Date"] <= end)
    ].copy()
    prices["Close"] = pd.to_numeric(prices["Close"], errors="coerce")
    prices = prices.dropna(subset=["Date", "Ticker", "Close"]).sort_values(["Ticker", "Date"])
    if prices.empty:
        raise ValueError("Local price cache produced no rows for Low-Vol selected symbols.")
    return prices


def get_symbol_series(prices: pd.DataFrame, symbol: str, period_dates: pd.DatetimeIndex) -> pd.Series:
    rows = prices.loc[prices["Ticker"] == symbol, ["Date", "Close"]].dropna().sort_values("Date")
    if rows.empty:
        return pd.Series(index=period_dates, dtype=float)
    series = rows.set_index("Date")["Close"].reindex(period_dates).ffill()
    if series.isna().all():
        return series
    if pd.isna(series.iloc[0]):
        series = series.bfill()
    return pd.to_numeric(series, errors="coerce")


def build_daily_curve(trades: pd.DataFrame, prices: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    daily_rows: list[dict[str, Any]] = []
    position_rows: list[dict[str, Any]] = []
    rebalance_rows: list[dict[str, Any]] = []
    equity = BASE_EQUITY

    grouped = trades.groupby(["entry_date", "exit_date"], sort=True)
    for period_id, ((entry_date, exit_date), group) in enumerate(grouped, start=1):
        group = group.copy().reset_index(drop=True)
        period_prices = prices[(prices["Date"] >= entry_date) & (prices["Date"] <= exit_date)]
        period_dates = pd.DatetimeIndex(sorted(period_prices["Date"].drop_duplicates()))
        if period_dates.empty:
            rebalance_rows.append(
                {
                    "period_id": period_id,
                    "entry_date": entry_date.date().isoformat(),
                    "exit_date": exit_date.date().isoformat(),
                    "holdings": len(group),
                    "selected_sectors": "; ".join(sorted(group["sector"].dropna().astype(str).unique())),
                    "status": "MISSING_PRICE_WINDOW",
                }
            )
            continue

        start_equity = equity
        weights = 1.0 / len(group)
        gross_by_symbol: dict[str, pd.Series] = {}
        missing_symbols: list[str] = []

        for _, trade in group.iterrows():
            symbol = str(trade["base_symbol"])
            raw = get_symbol_series(prices, symbol, period_dates)
            if raw.empty or raw.isna().all():
                missing_symbols.append(symbol)
                continue
            first_raw = raw.dropna().iloc[0]
            entry_close = float(trade["entry_close"])
            if first_raw <= 0 or entry_close <= 0:
                missing_symbols.append(symbol)
                continue
            rebased_close = raw / first_raw * entry_close
            gross = rebased_close / entry_close - 1.0
            gross_by_symbol[symbol] = gross

            for date, gross_value in gross.items():
                if pd.isna(gross_value):
                    continue
                is_entry_date = date == period_dates[0]
                net_return_to_date = 0.0 if is_entry_date else float(gross_value) - COST_PCT
                position_rows.append(
                    {
                        "date": date.date().isoformat(),
                        "period_id": period_id,
                        "ticker": trade["ticker"],
                        "yf_symbol": trade["yf_symbol"],
                        "sector": trade["sector"],
                        "entry_date": entry_date.date().isoformat(),
                        "exit_date": exit_date.date().isoformat(),
                        "weight": round(weights, 6),
                        "entry_close": round(float(trade["entry_close"]), 4),
                        "mtm_close": round(float(rebased_close.loc[date]), 4),
                        "gross_return_to_date_pct": round(float(gross_value) * 100.0, 4),
                        "net_return_to_date_pct": round(float(net_return_to_date) * 100.0, 4),
                        "position_value": round(start_equity * weights * (1.0 + net_return_to_date), 6),
                    }
                )

        if not gross_by_symbol:
            continue

        gross_frame = pd.DataFrame(gross_by_symbol).sort_index()
        avg_gross = gross_frame.mean(axis=1, skipna=True)
        net_to_date = avg_gross - COST_PCT
        net_to_date.iloc[0] = 0.0
        period_equity = start_equity * (1.0 + net_to_date)
        period_drawdown = (period_equity / start_equity - 1.0) * 100.0

        for date, value in period_equity.items():
            daily_rows.append(
                {
                    "date": date.date().isoformat(),
                    "period_id": period_id,
                    "equity": round(float(value), 8),
                    "period_return_to_date_pct": round(float((value / start_equity - 1.0) * 100.0), 6),
                    "open_positions": len(gross_by_symbol),
                    "cash_weight": 0.0,
                    "selected_sectors": "; ".join(sorted(group["sector"].dropna().astype(str).unique())),
                    "missing_symbols": "; ".join(missing_symbols),
                }
            )

        daily_end_equity = float(period_equity.iloc[-1])
        daily_period_return = daily_end_equity / start_equity - 1.0
        target_period_return = pd.to_numeric(group["net_return_pct"], errors="coerce").mean() / 100.0
        target_end_equity = start_equity * (1.0 + target_period_return)
        rebalance_rows.append(
            {
                "period_id": period_id,
                "score_date": group["score_date"].dropna().min().date().isoformat()
                if group["score_date"].notna().any()
                else "",
                "entry_date": entry_date.date().isoformat(),
                "exit_date": exit_date.date().isoformat(),
                "holdings": len(group),
                "priced_holdings": len(gross_by_symbol),
                "selected_sectors": "; ".join(sorted(group["sector"].dropna().astype(str).unique())),
                "selected_symbols": "; ".join(group["yf_symbol"].astype(str).tolist()),
                "start_equity": round(start_equity, 8),
                "daily_mtm_end_equity": round(daily_end_equity, 8),
                "target_monthly_end_equity": round(float(target_end_equity), 8),
                "daily_mtm_return_pct": round(daily_period_return * 100.0, 6),
                "target_trade_log_return_pct": round(float(target_period_return) * 100.0, 6),
                "return_mismatch_pct": round((daily_period_return - target_period_return) * 100.0, 6),
                "intramonth_max_drawdown_pct": round(float(period_drawdown.min()), 6),
                "status": "OK" if not missing_symbols else "PARTIAL_MISSING_SYMBOLS",
                "missing_symbols": "; ".join(missing_symbols),
            }
        )
        equity = daily_end_equity

    daily = pd.DataFrame(daily_rows)
    if not daily.empty:
        daily["date"] = pd.to_datetime(daily["date"], errors="coerce")
        daily = daily.drop_duplicates(subset=["date"], keep="last").sort_values("date")
        daily["daily_return_pct"] = daily["equity"].pct_change().fillna(0.0) * 100.0
        daily["drawdown_pct"] = drawdown_from_curve(daily.set_index("date")["equity"]).values
        daily["data_quality_label"] = "DAILY_MTM_RECONSTRUCTED"
        daily["date"] = daily["date"].dt.date.astype(str)

    positions = pd.DataFrame(position_rows)
    rebalances = pd.DataFrame(rebalance_rows)
    return daily, positions, rebalances


def build_reconciliation(daily: pd.DataFrame, rebalances: pd.DataFrame) -> pd.DataFrame:
    monthly_curve = read_csv_safe(MONTHLY_CURVE_FILE)
    monthly_returns = read_csv_safe(MONTHLY_RETURNS_FILE)
    if daily.empty or rebalances.empty:
        return pd.DataFrame()
    rec = rebalances.copy()
    rec["exit_date"] = pd.to_datetime(rec["exit_date"], errors="coerce")
    rec["daily_mtm_curve"] = rec["daily_mtm_end_equity"] / BASE_EQUITY * 100.0
    if not monthly_curve.empty and "date" in monthly_curve.columns and VARIANT in monthly_curve.columns:
        monthly_curve["date"] = pd.to_datetime(monthly_curve["date"], errors="coerce")
        m = monthly_curve[["date", VARIANT]].rename(columns={VARIANT: "monthly_curve"})
        rec = rec.merge(m, left_on="exit_date", right_on="date", how="left").drop(columns=["date"])
    else:
        rec["monthly_curve"] = np.nan
    if not monthly_returns.empty and "date" in monthly_returns.columns and VARIANT in monthly_returns.columns:
        monthly_returns["date"] = pd.to_datetime(monthly_returns["date"], errors="coerce")
        r = monthly_returns[["date", VARIANT]].rename(columns={VARIANT: "monthly_report_return_pct"})
        rec = rec.merge(r, left_on="exit_date", right_on="date", how="left").drop(columns=["date"])
    else:
        rec["monthly_report_return_pct"] = np.nan
    rec["curve_difference"] = rec["daily_mtm_curve"] - rec["monthly_curve"]
    rec["curve_difference_pct_of_monthly"] = np.where(
        rec["monthly_curve"].abs() > 0,
        rec["curve_difference"] / rec["monthly_curve"] * 100.0,
        np.nan,
    )
    rec["period_return_difference_vs_monthly_report_pct"] = (
        rec["daily_mtm_return_pct"] - rec["monthly_report_return_pct"]
    )
    cols = [
        "period_id",
        "entry_date",
        "exit_date",
        "daily_mtm_return_pct",
        "target_trade_log_return_pct",
        "monthly_report_return_pct",
        "return_mismatch_pct",
        "period_return_difference_vs_monthly_report_pct",
        "daily_mtm_curve",
        "monthly_curve",
        "curve_difference",
        "curve_difference_pct_of_monthly",
        "intramonth_max_drawdown_pct",
        "holdings",
        "priced_holdings",
        "status",
    ]
    return rec[cols]


def yearly_returns_from_daily(daily: pd.DataFrame) -> pd.DataFrame:
    if daily.empty:
        return pd.DataFrame()
    work = daily.copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce")
    work = work.dropna(subset=["date"]).sort_values("date")
    rows: list[dict[str, Any]] = []
    for year, block in work.groupby(work["date"].dt.year):
        if len(block) < 2:
            continue
        ret = (block["equity"].iloc[-1] / block["equity"].iloc[0] - 1.0) * 100.0
        dd = drawdown_from_curve(block.set_index("date")["equity"]).min()
        rows.append(
            {
                "year": int(year),
                "daily_mtm_return_pct": round_or_nan(ret),
                "daily_mtm_max_drawdown_pct": round_or_nan(dd),
                "trading_days": int(len(block)),
            }
        )
    return pd.DataFrame(rows)


def monthly_returns_from_daily(rebalances: pd.DataFrame) -> pd.DataFrame:
    if rebalances.empty:
        return pd.DataFrame()
    cols = [
        "period_id",
        "entry_date",
        "exit_date",
        "daily_mtm_return_pct",
        "target_trade_log_return_pct",
        "return_mismatch_pct",
        "intramonth_max_drawdown_pct",
        "holdings",
        "selected_sectors",
    ]
    return rebalances[cols].copy()


def build_summary(
    daily: pd.DataFrame,
    rebalances: pd.DataFrame,
    reconciliation: pd.DataFrame,
) -> pd.DataFrame:
    if daily.empty:
        return pd.DataFrame(
            [
                {
                    "engine": "LOW_VOL_SECTOR_ROTATION",
                    "daily_curve_quality_label": "FAILED_DAILY",
                }
            ]
        )
    work = daily.copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce")
    work = work.dropna(subset=["date"]).sort_values("date")
    curve = work.set_index("date")["equity"]
    metrics = metrics_from_curve(curve)
    period_returns = pd.to_numeric(rebalances.get("daily_mtm_return_pct", pd.Series(dtype=float)), errors="coerce")
    monthly_curve_summary = read_csv_safe(MONTHLY_SUMMARY_FILE)
    low_monthly = (
        monthly_curve_summary.loc[monthly_curve_summary["variant"] == VARIANT].head(1)
        if not monthly_curve_summary.empty and "variant" in monthly_curve_summary.columns
        else pd.DataFrame()
    )
    monthly_return = round_or_nan(low_monthly.iloc[0].get("total_return_pct")) if not low_monthly.empty else np.nan
    monthly_dd = round_or_nan(low_monthly.iloc[0].get("max_drawdown_pct")) if not low_monthly.empty else np.nan
    max_curve_mismatch = (
        reconciliation["curve_difference"].abs().max() if not reconciliation.empty else np.nan
    )
    max_period_return_mismatch = (
        reconciliation["period_return_difference_vs_monthly_report_pct"].abs().max()
        if not reconciliation.empty
        else np.nan
    )
    daily_quality = "DAILY_MTM_RECONSTRUCTED"
    if not reconciliation.empty and max_period_return_mismatch > 0.75:
        daily_quality = "APPROX_DAILY"

    daily_dd = metrics["max_drawdown_pct"]
    dd_worse = (
        "yes"
        if not pd.isna(daily_dd) and not pd.isna(monthly_dd) and float(daily_dd) < float(monthly_dd)
        else "no"
    )
    can_move_watch = (
        "yes_recommended_after_review"
        if daily_quality == "DAILY_MTM_RECONSTRUCTED" and dd_worse in {"yes", "no"}
        else "no"
    )

    row = {
        "engine": "LOW_VOL_SECTOR_ROTATION",
        "daily_curve_quality_label": daily_quality,
        "start_date": work["date"].min().date().isoformat(),
        "end_date": work["date"].max().date().isoformat(),
        "daily_rows": int(len(work)),
        "rebalances": int(len(rebalances)),
        "average_holdings": round_or_nan(rebalances["priced_holdings"].mean() if "priced_holdings" in rebalances else np.nan),
        "total_return_pct": metrics["total_return_pct"],
        "cagr_pct": metrics["cagr_pct"],
        "max_drawdown_pct": metrics["max_drawdown_pct"],
        "return_drawdown_score": metrics["return_drawdown_score"],
        "monthly_curve_total_return_pct": monthly_return,
        "monthly_curve_max_drawdown_pct": monthly_dd,
        "daily_vs_monthly_return_diff_pct": round_or_nan(metrics["total_return_pct"] - monthly_return),
        "daily_drawdown_worse_than_monthly": dd_worse,
        "max_intramonth_drawdown_pct": round_or_nan(rebalances["intramonth_max_drawdown_pct"].min()),
        "monthly_win_rate_pct": round_or_nan((period_returns > 0).mean() * 100.0),
        "best_month_pct": round_or_nan(period_returns.max()),
        "worst_month_pct": round_or_nan(period_returns.min()),
        "max_curve_mismatch": round_or_nan(max_curve_mismatch, 4),
        "max_period_return_mismatch_pct": round_or_nan(max_period_return_mismatch, 4),
        "turnover_estimate": int(len(rebalances)),
        "cost_bps": 30.0,
        "recommended_health_status": "WATCH" if can_move_watch.startswith("yes") else "RESEARCH_ONLY",
        "can_move_from_research_only_to_watch": can_move_watch,
        "remaining_blockers": "point_in_time_constituents; corporate_action_certification; current_universe_bias",
    }
    return pd.DataFrame([row])


def write_pil_line_chart(
    dates: pd.Series,
    values: pd.Series,
    path: Path,
    title: str,
    y_label: str,
    line_color: tuple[int, int, int],
) -> None:
    if not HAS_PIL:
        return
    width, height = 1200, 700
    margin_left, margin_right, margin_top, margin_bottom = 90, 40, 70, 80
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)

    clean = pd.DataFrame({"date": dates, "value": values}).dropna()
    if clean.empty:
        img.save(path)
        return
    y_min = float(clean["value"].min())
    y_max = float(clean["value"].max())
    if y_max == y_min:
        y_max = y_min + 1.0
    y_pad = (y_max - y_min) * 0.08
    y_min -= y_pad
    y_max += y_pad

    x0, x1 = margin_left, width - margin_right
    y0, y1 = height - margin_bottom, margin_top
    draw.line([(x0, y0), (x1, y0)], fill=(80, 80, 80), width=2)
    draw.line([(x0, y0), (x0, y1)], fill=(80, 80, 80), width=2)

    for i in range(6):
        y_val = y_min + (y_max - y_min) * i / 5
        y = y0 - (y_val - y_min) / (y_max - y_min) * (y0 - y1)
        draw.line([(x0, y), (x1, y)], fill=(230, 230, 230), width=1)
        draw.text((10, y - 8), f"{y_val:.1f}", fill=(70, 70, 70))

    n = len(clean)
    points: list[tuple[float, float]] = []
    for idx, value in enumerate(clean["value"].astype(float)):
        x = x0 + (idx / max(n - 1, 1)) * (x1 - x0)
        y = y0 - (value - y_min) / (y_max - y_min) * (y0 - y1)
        points.append((x, y))
    if len(points) >= 2:
        draw.line(points, fill=line_color, width=3)

    start_label = pd.to_datetime(clean["date"].iloc[0]).date().isoformat()
    end_label = pd.to_datetime(clean["date"].iloc[-1]).date().isoformat()
    draw.text((margin_left, 24), title, fill=(20, 20, 20))
    draw.text((margin_left, height - 45), start_label, fill=(70, 70, 70))
    draw.text((width - margin_right - 90, height - 45), end_label, fill=(70, 70, 70))
    draw.text((10, 45), y_label, fill=(70, 70, 70))
    img.save(path)


def write_charts(daily: pd.DataFrame, drawdown: pd.DataFrame) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if daily.empty:
        return rows
    d = daily.copy()
    d["date"] = pd.to_datetime(d["date"], errors="coerce")
    d = d.dropna(subset=["date"]).sort_values("date")

    eq_path = OUT_DIR / "low_vol_sector_daily_equity_curve.png"
    if HAS_MATPLOTLIB:
        fig, ax = plt.subplots(figsize=(11, 6))
        ax.plot(d["date"], d["equity"], label="LOW_VOL_SECTOR_DAILY_MTM", linewidth=1.5)
        ax.set_title("Low-Vol Sector Rotation Daily MTM Equity Curve")
        ax.set_xlabel("Date")
        ax.set_ylabel("Equity, base 100")
        ax.grid(True, alpha=0.3)
        ax.legend()
        fig.tight_layout()
        fig.savefig(eq_path, dpi=140)
        plt.close(fig)
    else:
        write_pil_line_chart(
            d["date"],
            d["equity"],
            eq_path,
            "Low-Vol Sector Rotation Daily MTM Equity Curve",
            "Equity",
            (30, 95, 180),
        )
    rows.append({"chart": eq_path.name, "exists": eq_path.exists(), "size_bytes": eq_path.stat().st_size if eq_path.exists() else 0})

    dd_path = OUT_DIR / "low_vol_sector_daily_drawdown_curve.png"
    dd = drawdown.copy()
    dd["date"] = pd.to_datetime(dd["date"], errors="coerce")
    dd = dd.dropna(subset=["date"]).sort_values("date")
    if HAS_MATPLOTLIB:
        fig, ax = plt.subplots(figsize=(11, 6))
        ax.plot(dd["date"], dd["drawdown_pct"], label="Daily MTM drawdown", linewidth=1.5, color="crimson")
        ax.set_title("Low-Vol Sector Rotation Daily MTM Drawdown")
        ax.set_xlabel("Date")
        ax.set_ylabel("Drawdown %")
        ax.grid(True, alpha=0.3)
        ax.legend()
        fig.tight_layout()
        fig.savefig(dd_path, dpi=140)
        plt.close(fig)
    else:
        write_pil_line_chart(
            dd["date"],
            dd["drawdown_pct"],
            dd_path,
            "Low-Vol Sector Rotation Daily MTM Drawdown",
            "Drawdown %",
            (180, 40, 55),
        )
    rows.append({"chart": dd_path.name, "exists": dd_path.exists(), "size_bytes": dd_path.stat().st_size if dd_path.exists() else 0})
    return rows


def write_report(
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    monthly: pd.DataFrame,
    reconciliation: pd.DataFrame,
    rebalance_log: pd.DataFrame,
    chart_validation: list[dict[str, Any]],
) -> None:
    s = summary.iloc[0] if not summary.empty else {}
    max_mismatch = s.get("max_period_return_mismatch_pct", np.nan)
    report = [
        "# Low-Vol Sector Rotation Daily MTM Curve Report",
        "",
        "Research-only daily mark-to-market reconstruction. This report does not place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, or modify `approved_universe.json`.",
        "",
        "## Purpose",
        "Upgrade the Low-Vol Sector Rotation evidence from monthly-only curve quality to a daily MTM reconstruction so Strategy Health can decide whether the sleeve can move from RESEARCH_ONLY to WATCH.",
        "",
        "## Inputs Used",
        f"- `{TRADES_FILE.relative_to(ROOT)}`",
        f"- `{RAW_PRICE_CACHE.relative_to(ROOT)}`",
        f"- `{MONTHLY_CURVE_FILE.relative_to(ROOT)}`",
        f"- `{MONTHLY_RETURNS_FILE.relative_to(ROOT)}`",
        f"- `{MONTHLY_SUMMARY_FILE.relative_to(ROOT)}`",
        "",
        "## How Daily MTM Was Built",
        "- Used existing `LOW_VOL_SECTOR_FILTER` monthly trade rows.",
        "- Held each selected monthly basket from entry date through exit date.",
        "- Used equal weighting because explicit per-stock weights are not stored.",
        "- Rebased each symbol's local-cache close path to the trade-log entry close.",
        "- Applied the same 30 bps period cost used by the monthly sector experiment.",
        "- Marked the open basket daily using local adjusted-style close data from `archive/raw_nifty500_cache.csv`.",
        "",
        "## Daily Curve Summary",
        markdown_table(summary),
        "",
        "## Yearly Returns",
        markdown_table(yearly),
        "",
        "## Monthly / Rebalance Returns",
        markdown_table(monthly, max_rows=20),
        "",
        "## Reconciliation vs Monthly Curve",
        f"Maximum period-return mismatch versus the existing monthly report: **{round_or_nan(max_mismatch, 4)} percentage points**.",
        markdown_table(reconciliation.head(20)),
        "",
        "## Intramonth Drawdown Finding",
        f"Daily MTM max drawdown: **{s.get('max_drawdown_pct', np.nan)}%**.",
        f"Existing monthly curve max drawdown: **{s.get('monthly_curve_max_drawdown_pct', np.nan)}%**.",
        f"Max intramonth drawdown from a rebalance start: **{s.get('max_intramonth_drawdown_pct', np.nan)}%**.",
        f"Daily drawdown worse than monthly drawdown? **{s.get('daily_drawdown_worse_than_monthly', 'unknown')}**.",
        "",
        "## Can Low-Vol Move To WATCH?",
        f"Recommendation from this daily curve: **{s.get('recommended_health_status', 'UNKNOWN')}**.",
        f"Can move from RESEARCH_ONLY to WATCH? **{s.get('can_move_from_research_only_to_watch', 'unknown')}**.",
        "Do not update Strategy Health automatically; this is a recommendation for review.",
        "",
        "## Remaining Blockers",
        "- Point-in-time sector constituents are still not certified.",
        "- Corporate-action and data-quality guard treatment remains partial.",
        "- Current-universe / survivorship bias remains documented.",
        "- Equal-weight assumption is used because explicit basket weights are not stored.",
        "",
        "## Chart Validation",
        markdown_table(pd.DataFrame(chart_validation)),
        "",
        "## Rebalance Log Sample",
        markdown_table(rebalance_log.head(20)),
        "",
        "> Research-only disclaimer: no live trading, no order placement, no execution_router/broker calls, no production JSON mutation, and no Pool A/Pool B production logic changes.",
    ]
    (OUT_DIR / "low_vol_sector_daily_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    trades = load_low_vol_trades()
    symbols = set(trades["base_symbol"].dropna().astype(str))
    start = trades["entry_date"].min()
    end = trades["exit_date"].max()
    prices = load_price_cache(symbols, start, end)

    daily, positions, rebalances = build_daily_curve(trades, prices)
    reconciliation = build_reconciliation(daily, rebalances)
    yearly = yearly_returns_from_daily(daily)
    monthly = monthly_returns_from_daily(rebalances)
    summary = build_summary(daily, rebalances, reconciliation)

    drawdown = daily[["date", "equity", "drawdown_pct"]].copy() if not daily.empty else pd.DataFrame()
    chart_validation = write_charts(daily, drawdown)

    daily.to_csv(OUT_DIR / "low_vol_sector_daily_equity_curve.csv", index=False)
    drawdown.to_csv(OUT_DIR / "low_vol_sector_daily_drawdown.csv", index=False)
    summary.to_csv(OUT_DIR / "low_vol_sector_daily_summary.csv", index=False)
    yearly.to_csv(OUT_DIR / "low_vol_sector_daily_yearly_returns.csv", index=False)
    monthly.to_csv(OUT_DIR / "low_vol_sector_daily_monthly_returns.csv", index=False)
    positions.to_csv(OUT_DIR / "low_vol_sector_daily_positions.csv", index=False)
    rebalances.to_csv(OUT_DIR / "low_vol_sector_daily_rebalance_log.csv", index=False)
    reconciliation.to_csv(OUT_DIR / "low_vol_sector_daily_reconciliation.csv", index=False)
    write_report(summary, yearly, monthly, reconciliation, rebalances, chart_validation)

    s = summary.iloc[0]
    print("=" * 72)
    print(" Low-Vol Sector Rotation Daily MTM Curve Builder")
    print("=" * 72)
    print(f"Quality label : {s['daily_curve_quality_label']}")
    print(f"Daily return  : {s['total_return_pct']}%")
    print(f"Daily max DD  : {s['max_drawdown_pct']}%")
    print(f"Monthly return: {s['monthly_curve_total_return_pct']}%")
    print(f"Can WATCH?    : {s['can_move_from_research_only_to_watch']}")
    print("Outputs written under reports/sector_rotation_daily/")
    print("No production state mutation performed.")


if __name__ == "__main__":
    main()
