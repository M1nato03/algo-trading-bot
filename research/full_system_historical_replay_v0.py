"""Full System Historical Replay v0.1.

Research-only daily-resolution replay builder.

This script deliberately refuses to fake a combined "full system" curve when
component strategies do not have usable curves. It writes only under
reports/full_system_replay/ and does not call broker/execution code, mutate
production JSON state, or modify Pool A/Pool B logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import math
import warnings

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


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUTPUT_DIR = REPORTS / "full_system_replay"

PORTFOLIO_EQUITY = REPORTS / "portfolio_simulation" / "portfolio_equity_curve.csv"
REGIME_SWEEP = REPORTS / "portfolio_simulation" / "regime_filter_sweep.csv"
WALK_FORWARD_YEARLY = REPORTS / "portfolio_simulation" / "portfolio_walk_forward_yearly.csv"
DEFENSIVE_STATE = REPORTS / "defensive_cash" / "defensive_cash_state_history.csv"
DEFENSIVE_RESULTS = REPORTS / "defensive_cash" / "defensive_cash_overlay_results.csv"
DEFENSIVE_YEARLY = REPORTS / "defensive_cash" / "defensive_cash_overlay_yearly.csv"
SECTOR_BACKTEST = REPORTS / "sector_rotation" / "sector_rotation_backtest.csv"
SECTOR_EQUITY_CURVE = REPORTS / "sector_rotation" / "sector_rotation_equity_curve.csv"
SECTOR_SWEEP = REPORTS / "sector_rotation" / "sector_rotation_variant_sweep.csv"
SECTOR_TRADES = REPORTS / "sector_rotation" / "sector_rotation_trades.csv"

NIFTY_CACHE = OUTPUT_DIR / "nifty_benchmark_cache.csv"
GOLD_CACHE = OUTPUT_DIR / "gold_benchmark_cache.csv"

START_DATE = pd.Timestamp("2021-01-01")
END_DATE = pd.Timestamp("2026-12-31")


@dataclass
class CurveLoadResult:
    name: str
    curve: pd.Series | None
    quality: str
    source: str
    notes: str


def read_csv_safe(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def normalize_date_index(df: pd.DataFrame, date_col: str) -> pd.DataFrame:
    out = df.copy()
    out[date_col] = pd.to_datetime(out[date_col], errors="coerce").dt.tz_localize(None)
    out = out.dropna(subset=[date_col]).sort_values(date_col)
    out = out.drop_duplicates(subset=[date_col], keep="last")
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
    roll_max = curve.cummax()
    return (curve / roll_max - 1.0) * 100.0


def annualized_years(index: pd.Index) -> float:
    if len(index) < 2:
        return 0.0
    days = (pd.Timestamp(index[-1]) - pd.Timestamp(index[0])).days
    return max(days / 365.25, 0.0)


def metrics_from_curve(name: str, curve: pd.Series, quality: str, source: str) -> dict[str, Any]:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if clean.empty:
        return {
            "variant": name,
            "data_quality": quality,
            "source": source,
            "start_date": "",
            "end_date": "",
            "rows": 0,
            "total_return_pct": np.nan,
            "cagr_pct": np.nan,
            "max_drawdown_pct": np.nan,
            "return_2022_pct": np.nan,
            "return_2023_pct": np.nan,
        }

    total_return = (clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0
    years = annualized_years(clean.index)
    cagr = ((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0 if years > 0 else np.nan
    dd = drawdown_from_curve(clean)
    yearly = yearly_returns_from_curves(pd.DataFrame({name: clean})).set_index("year")
    ret_2022 = yearly.loc[2022, name] if 2022 in yearly.index and name in yearly.columns else np.nan
    ret_2023 = yearly.loc[2023, name] if 2023 in yearly.index and name in yearly.columns else np.nan

    return {
        "variant": name,
        "data_quality": quality,
        "source": source,
        "start_date": clean.index.min().strftime("%Y-%m-%d"),
        "end_date": clean.index.max().strftime("%Y-%m-%d"),
        "rows": int(len(clean)),
        "total_return_pct": round(float(total_return), 2),
        "cagr_pct": round(float(cagr), 2) if not math.isnan(cagr) else np.nan,
        "max_drawdown_pct": round(float(dd.min()), 2),
        "return_2022_pct": round(float(ret_2022), 2) if not pd.isna(ret_2022) else np.nan,
        "return_2023_pct": round(float(ret_2023), 2) if not pd.isna(ret_2023) else np.nan,
    }


def yearly_returns_from_curves(curves: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    if curves.empty:
        return pd.DataFrame()
    for year, block in curves.groupby(curves.index.year):
        row: dict[str, Any] = {"year": int(year)}
        for col in curves.columns:
            clean = pd.to_numeric(block[col], errors="coerce").dropna()
            if len(clean) >= 2 and clean.iloc[0] != 0:
                row[col] = round(float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0), 2)
            else:
                row[col] = np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def classify_source_file(path: Path) -> dict[str, Any]:
    row: dict[str, Any] = {
        "file": str(path.relative_to(ROOT)),
        "exists": path.exists(),
        "rows": 0,
        "columns": "",
        "quality": "UNUSABLE_FOR_CURVE",
        "notes": "Missing file.",
    }
    if not path.exists():
        return row
    if path.stat().st_size <= 2:
        row["notes"] = "File exists but is empty."
        return row

    df = read_csv_safe(path)
    row["rows"] = int(len(df))
    row["columns"] = ", ".join(map(str, df.columns[:12]))

    cols = {c.lower(): c for c in df.columns}
    if path == PORTFOLIO_EQUITY and {"date", "total_equity"}.issubset(cols):
        row["quality"] = "DAILY_TRUE"
        row["notes"] = "Daily/event portfolio equity curve with total_equity."
    elif path == DEFENSIVE_STATE and {"date", "exposure_cap"}.issubset(cols):
        row["quality"] = "DAILY_TRUE"
        row["notes"] = "Daily state/exposure overlay, not a standalone equity curve."
    elif path in {DEFENSIVE_RESULTS, REGIME_SWEEP, SECTOR_SWEEP}:
        row["quality"] = "AGGREGATE_ONLY"
        row["notes"] = "Contains aggregate variant metrics only; not valid as an equity curve."
    elif path in {DEFENSIVE_YEARLY, WALK_FORWARD_YEARLY}:
        row["quality"] = "YEARLY_APPROX"
        row["notes"] = "Yearly metrics only; useful for audit, not daily plotting."
    elif path == SECTOR_EQUITY_CURVE:
        if {"date", "low_vol_sector_filter"}.issubset(cols):
            row["quality"] = "MONTHLY_TRUE"
            row["notes"] = "Contains monthly sector rotation equity curves, including LOW_VOL_SECTOR_FILTER."
        else:
            row["quality"] = "UNUSABLE_FOR_CURVE"
            row["notes"] = "Missing date or LOW_VOL_SECTOR_FILTER column."
    elif path == SECTOR_BACKTEST:
        if has_monthly_curve_columns(df):
            row["quality"] = "MONTHLY_TRUE"
            row["notes"] = "Contains reconstructable monthly sector rotation curve."
        else:
            row["quality"] = "UNUSABLE_FOR_CURVE"
            row["notes"] = "No monthly return or equity columns available."
    elif path == SECTOR_TRADES:
        if has_monthly_curve_columns(df):
            row["quality"] = "MONTHLY_TRUE"
            row["notes"] = "Contains reconstructable monthly sector rotation curve."
        elif len(df) > 0:
            row["quality"] = "AGGREGATE_ONLY"
            row["notes"] = "Trade rows exist but no reliable portfolio/monthly curve columns."
        else:
            row["quality"] = "UNUSABLE_FOR_CURVE"
            row["notes"] = "No sector trades available."
    else:
        row["notes"] = "File exists but no curve classification rule matched."
    return row


def has_monthly_curve_columns(df: pd.DataFrame) -> bool:
    if df.empty:
        return False
    cols = {str(c).lower() for c in df.columns}
    has_date = bool(cols & {"date", "month", "rebalance_date", "score_date", "period_end"})
    has_equity = bool(cols & {"equity", "total_equity", "portfolio_equity", "normalized_equity"})
    has_return = bool(cols & {"monthly_return_pct", "return_pct", "strategy_return_pct", "period_return_pct"})
    return has_date and (has_equity or has_return)


def load_portfolio_curve() -> CurveLoadResult:
    df = read_csv_safe(PORTFOLIO_EQUITY, parse_dates=["date"])
    if df.empty or "date" not in df.columns:
        return CurveLoadResult("CONFIG_466_BASELINE", None, "UNUSABLE_FOR_CURVE", str(PORTFOLIO_EQUITY), "Missing portfolio equity curve.")
    df = normalize_date_index(df, "date")
    if "total_equity" in df.columns:
        curve = normalize_curve(df["total_equity"])
    elif "daily_return_pct" in df.columns:
        curve = curve_from_returns(pd.to_numeric(df["daily_return_pct"], errors="coerce") / 100.0)
    else:
        return CurveLoadResult("CONFIG_466_BASELINE", None, "UNUSABLE_FOR_CURVE", str(PORTFOLIO_EQUITY), "No total_equity or daily_return_pct column.")
    return CurveLoadResult("CONFIG_466_BASELINE", curve, "DAILY_TRUE", str(PORTFOLIO_EQUITY), "Daily/event portfolio curve.")


def load_defensive_overlay_curve(c466_curve: pd.Series) -> tuple[CurveLoadResult, pd.Series]:
    state = read_csv_safe(DEFENSIVE_STATE, parse_dates=["Date"])
    if state.empty or "Date" not in state.columns or "exposure_cap" not in state.columns:
        return (
            CurveLoadResult(
                "C466_DEFENSIVE_OVERLAY",
                c466_curve.copy(),
                "DAILY_TRUE",
                str(PORTFOLIO_EQUITY),
                "No defensive state history found; overlay defaults to 100% exposure.",
            ),
            pd.Series(100.0, index=c466_curve.index, name="exposure_cap"),
        )

    state = normalize_date_index(state, "Date")
    exposure = pd.to_numeric(state["exposure_cap"], errors="coerce").reindex(c466_curve.index).ffill().fillna(100.0)
    c466_returns = c466_curve.pct_change().fillna(0.0)
    overlay_returns = c466_returns * (exposure / 100.0)
    overlay_curve = curve_from_returns(overlay_returns)
    return (
        CurveLoadResult(
            "C466_DEFENSIVE_OVERLAY",
            overlay_curve,
            "DAILY_TRUE",
            f"{PORTFOLIO_EQUITY}; {DEFENSIVE_STATE}",
            "Daily C466 returns scaled by daily defensive exposure cap.",
        ),
        exposure.rename("exposure_cap"),
    )


def load_or_download_benchmark(symbol: str, cache_path: Path, display_name: str) -> CurveLoadResult:
    cached = read_csv_safe(cache_path, parse_dates=["Date"])
    if not cached.empty and {"Date", "Close"}.issubset(cached.columns):
        cached = normalize_date_index(cached, "Date")
        curve = normalize_curve(cached["Close"])
        curve = curve[(curve.index >= START_DATE) & (curve.index <= END_DATE)]
        if not curve.empty:
            return CurveLoadResult(display_name, curve, "DAILY_TRUE", str(cache_path), "Loaded from report-local benchmark cache.")

    try:
        import yfinance as yf

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            data = yf.download(symbol, period="max", progress=False, auto_adjust=True)
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)
        if data.empty or "Close" not in data.columns:
            raise ValueError(f"No Close data returned for {symbol}")
        prices = data.reset_index()[["Date", "Close"]].copy()
        prices["Date"] = pd.to_datetime(prices["Date"], errors="coerce").dt.tz_localize(None)
        prices = prices.dropna(subset=["Date", "Close"])
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        prices.to_csv(cache_path, index=False)
        prices = normalize_date_index(prices, "Date")
        curve = normalize_curve(prices["Close"])
        curve = curve[(curve.index >= START_DATE) & (curve.index <= END_DATE)]
        if curve.empty:
            raise ValueError(f"{symbol} benchmark has no rows inside replay window.")
        return CurveLoadResult(display_name, curve, "DAILY_TRUE", f"yfinance:{symbol}", "Downloaded and cached under reports/full_system_replay.")
    except Exception as exc:
        return CurveLoadResult(display_name, None, "UNUSABLE_FOR_CURVE", f"yfinance:{symbol}", f"Benchmark unavailable: {exc}")


def load_sector_rotation_curve() -> CurveLoadResult:
    curve_df = read_csv_safe(SECTOR_EQUITY_CURVE, parse_dates=["date"])
    if not curve_df.empty and {"date", "LOW_VOL_SECTOR_FILTER"}.issubset(curve_df.columns):
        curve_df = normalize_date_index(curve_df, "date")
        curve = normalize_curve(curve_df["LOW_VOL_SECTOR_FILTER"])
        if not curve.empty:
            return CurveLoadResult(
                "LOW_VOL_SECTOR_ROTATION",
                curve,
                "MONTHLY_TRUE",
                str(SECTOR_EQUITY_CURVE),
                "Monthly LOW_VOL_SECTOR_FILTER curve loaded from sector_rotation_equity_curve.csv.",
            )

    for path in (SECTOR_BACKTEST, SECTOR_TRADES):
        df = read_csv_safe(path)
        if df.empty:
            continue
        loaded = reconstruct_monthly_curve(df, path)
        if loaded.curve is not None:
            return loaded
    return CurveLoadResult(
        "LOW_VOL_SECTOR_ROTATION",
        None,
        "UNUSABLE_FOR_CURVE",
        f"{SECTOR_EQUITY_CURVE}; {SECTOR_BACKTEST}; {SECTOR_TRADES}",
        "No monthly return/equity curve could be reconstructed. Aggregate sweep metrics were intentionally excluded.",
    )


def reconstruct_monthly_curve(df: pd.DataFrame, source_path: Path) -> CurveLoadResult:
    if df.empty:
        return CurveLoadResult("LOW_VOL_SECTOR_ROTATION", None, "UNUSABLE_FOR_CURVE", str(source_path), "Empty file.")

    cols = {str(c).lower(): c for c in df.columns}
    date_col = next((cols[c] for c in ["date", "month", "rebalance_date", "score_date", "period_end"] if c in cols), None)
    equity_col = next((cols[c] for c in ["equity", "total_equity", "portfolio_equity", "normalized_equity"] if c in cols), None)
    return_col = next((cols[c] for c in ["monthly_return_pct", "return_pct", "strategy_return_pct", "period_return_pct"] if c in cols), None)

    if date_col is None or (equity_col is None and return_col is None):
        return CurveLoadResult("LOW_VOL_SECTOR_ROTATION", None, "UNUSABLE_FOR_CURVE", str(source_path), "No date/equity/monthly return columns.")

    work = df.copy()
    work[date_col] = pd.to_datetime(work[date_col], errors="coerce").dt.tz_localize(None)
    work = work.dropna(subset=[date_col]).sort_values(date_col)
    if work.empty:
        return CurveLoadResult("LOW_VOL_SECTOR_ROTATION", None, "UNUSABLE_FOR_CURVE", str(source_path), "No valid dates.")

    if equity_col is not None:
        monthly = work.groupby(date_col)[equity_col].last()
        curve = normalize_curve(monthly)
    else:
        monthly_ret = work.groupby(date_col)[return_col].mean()
        ret = pd.to_numeric(monthly_ret, errors="coerce") / 100.0
        curve = curve_from_returns(ret)

    curve = curve.dropna()
    if curve.empty:
        return CurveLoadResult("LOW_VOL_SECTOR_ROTATION", None, "UNUSABLE_FOR_CURVE", str(source_path), "Curve reconstruction produced no rows.")

    return CurveLoadResult(
        "LOW_VOL_SECTOR_ROTATION",
        curve,
        "MONTHLY_TRUE",
        str(source_path),
        "Monthly curve reconstructed from available sector rotation output.",
    )


def combine_full_system(c466: pd.Series, sector: pd.Series | None) -> CurveLoadResult:
    if sector is None or sector.empty:
        return CurveLoadResult(
            "FULL_SYSTEM_V0_1",
            None,
            "BLOCKED",
            "C466_DEFENSIVE_OVERLAY + LOW_VOL_SECTOR_ROTATION",
            "Blocked because LOW_VOL_SECTOR_ROTATION has no valid monthly/daily curve.",
        )

    common_index = c466.index.union(sector.index).sort_values()
    common_index = common_index[(common_index >= max(c466.index.min(), sector.index.min())) & (common_index <= min(c466.index.max(), sector.index.max()))]
    if common_index.empty:
        return CurveLoadResult("FULL_SYSTEM_V0_1", None, "BLOCKED", "curve alignment", "No overlapping dates between C466 and sector rotation.")

    c466_aligned = c466.reindex(common_index).ffill().dropna()
    sector_aligned = sector.reindex(common_index).ffill().dropna()
    aligned = pd.concat([c466_aligned.rename("c466"), sector_aligned.rename("sector")], axis=1).dropna()
    if aligned.empty:
        return CurveLoadResult("FULL_SYSTEM_V0_1", None, "BLOCKED", "curve alignment", "Alignment produced no rows.")

    full = 0.70 * normalize_curve(aligned["c466"]) + 0.30 * normalize_curve(aligned["sector"])
    full = normalize_curve(full)
    c466_check = normalize_curve(aligned["c466"]).reindex(full.index)
    if np.allclose(full.round(6), c466_check.round(6), equal_nan=False):
        return CurveLoadResult(
            "FULL_SYSTEM_V0_1",
            None,
            "BLOCKED",
            "validation",
            "Invalid combined curve: FULL_SYSTEM_V0_1 equals C466_DEFENSIVE_OVERLAY.",
        )
    return CurveLoadResult(
        "FULL_SYSTEM_V0_1",
        full,
        "MEDIUM",
        "70% C466_DEFENSIVE_OVERLAY + 30% LOW_VOL_SECTOR_ROTATION",
        "Combined from daily C466 curve and monthly sector curve; sector leg is forward-filled between month-end observations.",
    )


def blend_c466_sector_curve(c466: pd.Series, sector: pd.Series, sector_weight: float) -> pd.Series:
    common_index = c466.index.union(sector.index).sort_values()
    common_index = common_index[
        (common_index >= max(c466.index.min(), sector.index.min()))
        & (common_index <= min(c466.index.max(), sector.index.max()))
    ]
    if common_index.empty:
        return pd.Series(dtype=float)

    c466_aligned = c466.reindex(common_index).ffill()
    sector_aligned = sector.reindex(common_index).ffill()
    aligned = pd.concat([c466_aligned.rename("c466"), sector_aligned.rename("sector")], axis=1).dropna()
    if aligned.empty:
        return pd.Series(dtype=float)
    c_weight = 1.0 - sector_weight
    blended = c_weight * normalize_curve(aligned["c466"]) + sector_weight * normalize_curve(aligned["sector"])
    return normalize_curve(blended)


def yearly_returns_for_series(name: str, curve: pd.Series) -> pd.Series:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if clean.empty:
        return pd.Series(dtype=float, name=name)
    values: dict[int, float] = {}
    for year, group in clean.groupby(clean.index.year):
        if len(group) >= 2 and group.iloc[0] != 0:
            values[int(year)] = float((group.iloc[-1] / group.iloc[0] - 1.0) * 100.0)
    return pd.Series(values, name=name)


def total_return_pct(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return np.nan
    return float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0)


def build_allocation_sweep(
    c466: pd.Series,
    sector: pd.Series | None,
    nifty: pd.Series | None,
    gold: pd.Series | None,
    exposure: pd.Series,
) -> tuple[pd.DataFrame, dict[str, str]]:
    if sector is None or sector.empty:
        return pd.DataFrame(), {"status": "BLOCKED", "reason": "Sector rotation curve unavailable."}

    rows: list[dict[str, Any]] = []
    for sector_pct in range(0, 101, 10):
        sector_weight = sector_pct / 100.0
        c466_pct = 100 - sector_pct
        curve = blend_c466_sector_curve(c466, sector, sector_weight)
        if curve.empty:
            continue

        yearly = yearly_returns_for_series("blend", curve)
        benchmark_yearly_nifty = yearly_returns_for_series("nifty", nifty.reindex(curve.index).ffill()) if nifty is not None else pd.Series(dtype=float)
        benchmark_yearly_gold = yearly_returns_for_series("gold", gold.reindex(curve.index).ffill()) if gold is not None else pd.Series(dtype=float)
        dd = drawdown_from_curve(curve)
        total_return = total_return_pct(curve)
        max_dd = float(dd.min()) if not dd.empty else np.nan
        rd_score = total_return / abs(max_dd) if max_dd and not pd.isna(max_dd) else np.nan

        nifty_curve = normalize_curve(nifty.reindex(curve.index).ffill().dropna()) if nifty is not None else pd.Series(dtype=float)
        gold_curve = normalize_curve(gold.reindex(curve.index).ffill().dropna()) if gold is not None else pd.Series(dtype=float)
        nifty_total = total_return_pct(nifty_curve) if not nifty_curve.empty else np.nan
        gold_total = total_return_pct(gold_curve) if not gold_curve.empty else np.nan
        years_beating_nifty = int((yearly > benchmark_yearly_nifty.reindex(yearly.index)).sum()) if not benchmark_yearly_nifty.empty else 0
        years_beating_gold = int((yearly > benchmark_yearly_gold.reindex(yearly.index)).sum()) if not benchmark_yearly_gold.empty else 0

        exp = pd.to_numeric(exposure.reindex(curve.index).ffill(), errors="coerce").dropna()
        avg_c466_exposure = float(exp.mean()) if not exp.empty else 100.0
        average_exposure = (c466_pct / 100.0) * avg_c466_exposure + sector_weight * 100.0

        rows.append({
            "blend": f"{c466_pct}_C466_{sector_pct}_SECTOR",
            "c466_allocation_pct": c466_pct,
            "sector_allocation_pct": sector_pct,
            "total_return_pct": round(total_return, 2),
            "cagr_pct": round(float(cagr_from_series(curve)), 2) if not pd.isna(cagr_from_series(curve)) else np.nan,
            "max_drawdown_pct": round(max_dd, 2),
            "return_drawdown_score": round(rd_score, 3) if not pd.isna(rd_score) else np.nan,
            "return_2022_pct": round(float(yearly.get(2022, np.nan)), 2) if not pd.isna(yearly.get(2022, np.nan)) else np.nan,
            "return_2023_pct": round(float(yearly.get(2023, np.nan)), 2) if not pd.isna(yearly.get(2023, np.nan)) else np.nan,
            "return_2024_pct": round(float(yearly.get(2024, np.nan)), 2) if not pd.isna(yearly.get(2024, np.nan)) else np.nan,
            "return_2025_pct": round(float(yearly.get(2025, np.nan)), 2) if not pd.isna(yearly.get(2025, np.nan)) else np.nan,
            "years_beating_nifty": years_beating_nifty,
            "years_beating_gold": years_beating_gold,
            "excess_return_vs_nifty_pct": round(total_return - nifty_total, 2) if not pd.isna(nifty_total) else np.nan,
            "excess_return_vs_gold_pct": round(total_return - gold_total, 2) if not pd.isna(gold_total) else np.nan,
            "average_exposure_pct": round(average_exposure, 2),
        })

    sweep = pd.DataFrame(rows)
    if sweep.empty:
        return sweep, {"status": "BLOCKED", "reason": "No aligned blend curves could be built."}

    best_total = sweep.sort_values("total_return_pct", ascending=False).iloc[0]["blend"]
    best_rd = sweep.sort_values("return_drawdown_score", ascending=False).iloc[0]["blend"]
    best_nifty = sweep.sort_values("excess_return_vs_nifty_pct", ascending=False).iloc[0]["blend"]
    best_2022 = sweep.sort_values("return_2022_pct", ascending=False).iloc[0]["blend"]
    lower_dd_than_nifty = False
    beats_nifty_lower_dd = sweep[(sweep["excess_return_vs_nifty_pct"] > 0) & (sweep["max_drawdown_pct"] > -17.23)]
    if not beats_nifty_lower_dd.empty:
        lower_dd_than_nifty = True
    recommended = (
        beats_nifty_lower_dd.sort_values("return_drawdown_score", ascending=False).iloc[0]["blend"]
        if lower_dd_than_nifty
        else best_rd
    )
    diagnostics = {
        "status": "VALID",
        "best_total_return_blend": str(best_total),
        "best_drawdown_adjusted_blend": str(best_rd),
        "best_nifty_relative_blend": str(best_nifty),
        "best_2022_defensive_blend": str(best_2022),
        "recommended_candidate_blend": str(recommended),
        "beats_nifty_with_lower_drawdown": str(lower_dd_than_nifty),
        "beats_gold": str((sweep["excess_return_vs_gold_pct"] > 0).any()),
    }
    return sweep, diagnostics


def cagr_from_series(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] <= 0:
        return np.nan
    years = annualized_years(clean.index)
    if years <= 0:
        return np.nan
    return float(((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def align_curves(curve_results: list[CurveLoadResult]) -> pd.DataFrame:
    valid = [c for c in curve_results if c.curve is not None and not c.curve.empty]
    if not valid:
        return pd.DataFrame()
    index = valid[0].curve.index
    for item in valid[1:]:
        index = index.union(item.curve.index)
    index = index.sort_values()
    out = pd.DataFrame(index=index)
    for item in valid:
        source_curve = normalize_curve(item.curve).dropna()
        aligned = source_curve.reindex(index).ffill()
        aligned[(index < source_curve.index.min()) | (index > source_curve.index.max())] = np.nan
        out[item.name] = aligned
    out = out.dropna(how="all")
    return out


def build_drawdown_frame(curves: pd.DataFrame) -> pd.DataFrame:
    dd = pd.DataFrame(index=curves.index)
    for col in curves.columns:
        dd[col] = drawdown_from_curve(curves[col])
    return dd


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
        values = []
        for col in headers:
            value = row[col]
            if str(col).lower() == "year" and value != "":
                values.append(str(int(float(value))))
                continue
            if isinstance(value, float):
                values.append(f"{value:.2f}")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def plot_equity(curves: pd.DataFrame, out_path: Path) -> None:
    if HAS_MATPLOTLIB and plt is not None:
        plt.figure(figsize=(13, 7))
        for col in curves.columns:
            plt.plot(curves.index, curves[col], label=col, linewidth=2)
        plt.title("Full System Historical Replay v0.1 - Equity Curves")
        plt.ylabel("Normalized Equity (Base 100)")
        plt.xlabel("Date")
        plt.grid(True, alpha=0.25)
        plt.legend()
        plt.tight_layout()
        plt.savefig(out_path, dpi=150)
        plt.close()
        return
    write_simple_line_png(curves, out_path)


def plot_drawdown(drawdowns: pd.DataFrame, out_path: Path) -> None:
    if HAS_MATPLOTLIB and plt is not None:
        plt.figure(figsize=(13, 7))
        for col in drawdowns.columns:
            plt.plot(drawdowns.index, drawdowns[col], label=col, linewidth=2)
        plt.title("Full System Historical Replay v0.1 - Drawdown")
        plt.ylabel("Drawdown (%)")
        plt.xlabel("Date")
        plt.axhline(0, color="black", linewidth=0.8)
        plt.grid(True, alpha=0.25)
        plt.legend()
        plt.tight_layout()
        plt.savefig(out_path, dpi=150)
        plt.close()
        return
    write_simple_line_png(drawdowns, out_path)


def plot_state_timeline(exposure: pd.Series, out_path: Path) -> None:
    if HAS_MATPLOTLIB and plt is not None:
        plt.figure(figsize=(13, 4))
        plt.plot(exposure.index, exposure, color="#6f42c1", drawstyle="steps-post", label="Defensive exposure cap")
        plt.fill_between(exposure.index, exposure.values, step="post", alpha=0.18, color="#6f42c1")
        plt.title("Defensive Cash State Timeline")
        plt.ylabel("Exposure Cap (%)")
        plt.xlabel("Date")
        plt.ylim(0, 105)
        plt.grid(True, alpha=0.25)
        plt.legend()
        plt.tight_layout()
        plt.savefig(out_path, dpi=150)
        plt.close()
        return
    write_simple_line_png(exposure.to_frame("exposure_cap"), out_path)


def plot_allocation_sweep(sweep: pd.DataFrame, out_path: Path) -> None:
    if sweep.empty:
        return
    if HAS_MATPLOTLIB and plt is not None:
        fig, ax1 = plt.subplots(figsize=(13, 7))
        x = sweep["sector_allocation_pct"]
        ax1.plot(x, sweep["total_return_pct"], color="#1f77b4", marker="o", label="Total return")
        ax1.set_xlabel("Sector allocation (%)")
        ax1.set_ylabel("Total return (%)", color="#1f77b4")
        ax1.tick_params(axis="y", labelcolor="#1f77b4")
        ax1.grid(True, alpha=0.25)

        ax2 = ax1.twinx()
        ax2.plot(x, sweep["max_drawdown_pct"], color="#d62728", marker="s", label="Max drawdown")
        ax2.set_ylabel("Max drawdown (%)", color="#d62728")
        ax2.tick_params(axis="y", labelcolor="#d62728")

        plt.title("Full System Allocation Sweep: C466 Defensive vs Low-Vol Sector")
        fig.tight_layout()
        plt.savefig(out_path, dpi=150)
        plt.close()
        return

    fallback = sweep.set_index("sector_allocation_pct")[["total_return_pct", "max_drawdown_pct"]].copy()
    fallback["max_drawdown_abs_pct"] = fallback["max_drawdown_pct"].abs()
    fallback = fallback.drop(columns=["max_drawdown_pct"])
    write_simple_line_png(fallback, out_path)


def write_simple_line_png(df: pd.DataFrame, out_path: Path, width: int = 1400, height: int = 760) -> None:
    """Small no-dependency PNG line renderer used when matplotlib is absent."""
    import struct
    import zlib

    work = df.copy().dropna(how="all")
    colors = [
        (31, 119, 180),
        (255, 127, 14),
        (44, 160, 44),
        (214, 39, 40),
        (148, 103, 189),
        (140, 86, 75),
    ]
    margin_left, margin_right, margin_top, margin_bottom = 80, 40, 40, 70
    plot_w = max(width - margin_left - margin_right, 1)
    plot_h = max(height - margin_top - margin_bottom, 1)
    img = bytearray([255, 255, 255] * width * height)

    def set_px(x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < width and 0 <= y < height:
            idx = (y * width + x) * 3
            img[idx : idx + 3] = bytes(color)

    def line(x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            for ox, oy in ((0, 0), (1, 0), (0, 1)):
                set_px(x + ox, y + oy, color)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    grid_color = (225, 231, 239)
    axis_color = (71, 85, 105)
    for i in range(6):
        gx = margin_left + int(plot_w * i / 5)
        gy = margin_top + int(plot_h * i / 5)
        line(gx, margin_top, gx, margin_top + plot_h, grid_color)
        line(margin_left, gy, margin_left + plot_w, gy, grid_color)
    line(margin_left, margin_top, margin_left, margin_top + plot_h, axis_color)
    line(margin_left, margin_top + plot_h, margin_left + plot_w, margin_top + plot_h, axis_color)

    if not work.empty:
        numeric = work.apply(pd.to_numeric, errors="coerce")
        min_y = float(numeric.min().min())
        max_y = float(numeric.max().max())
        if math.isclose(min_y, max_y):
            min_y -= 1.0
            max_y += 1.0
        n = max(len(numeric) - 1, 1)
        for ci, col in enumerate(numeric.columns):
            s = numeric[col].dropna()
            if s.empty:
                continue
            points: list[tuple[int, int]] = []
            for date, value in s.items():
                row_pos = numeric.index.get_loc(date)
                if isinstance(row_pos, slice):
                    row_pos = row_pos.start
                x = margin_left + int(plot_w * int(row_pos) / n)
                y = margin_top + int((max_y - float(value)) / (max_y - min_y) * plot_h)
                points.append((x, y))
            color = colors[ci % len(colors)]
            for p0, p1 in zip(points, points[1:]):
                line(p0[0], p0[1], p1[0], p1[1], color)

    raw = bytearray()
    for y in range(height):
        raw.append(0)
        start = y * width * 3
        raw.extend(img[start : start + width * 3])

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + tag
            + payload
            + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
        )

    png = bytearray(b"\x89PNG\r\n\x1a\n")
    png.extend(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)))
    png.extend(chunk(b"IDAT", zlib.compress(bytes(raw), level=0)))
    png.extend(chunk(b"IEND", b""))
    out_path.write_bytes(bytes(png))


def validate_chart(path: Path, curves: pd.DataFrame | None = None) -> dict[str, Any]:
    return {
        "file": path.name,
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() else 0,
        "size_gt_10kb": path.exists() and path.stat().st_size > 10_000,
        "rows_plotted": int(len(curves)) if curves is not None else "",
        "columns_plotted": ", ".join(curves.columns) if curves is not None else "",
    }


def write_allocation_sweep_report(
    sweep: pd.DataFrame,
    diagnostics: dict[str, str],
    out_path: Path,
) -> None:
    if sweep.empty:
        out_path.write_text(
            "# Full System Allocation Sweep\n\n"
            "Allocation sweep is blocked because the required C466/Sector curves could not be aligned.\n\n"
            "> Research-only disclaimer: no production state was modified.\n",
            encoding="utf-8",
        )
        return

    baseline = sweep[sweep["blend"] == "70_C466_30_SECTOR"]
    baseline_text = markdown_table(baseline) if not baseline.empty else "_70/30 baseline not found._"
    best_total = sweep[sweep["blend"] == diagnostics.get("best_total_return_blend", "")]
    best_rd = sweep[sweep["blend"] == diagnostics.get("best_drawdown_adjusted_blend", "")]
    best_nifty = sweep[sweep["blend"] == diagnostics.get("best_nifty_relative_blend", "")]
    best_2022 = sweep[sweep["blend"] == diagnostics.get("best_2022_defensive_blend", "")]
    recommended = sweep[sweep["blend"] == diagnostics.get("recommended_candidate_blend", "")]

    lines = [
        "# Full System Allocation Sweep",
        "",
        "## 1. Purpose",
        "Test capital allocation between `C466_DEFENSIVE_OVERLAY` and `LOW_VOL_SECTOR_FILTER` using real aligned curves.",
        "",
        "## 2. Current 70/30 Baseline Result",
        baseline_text,
        "",
        "## 3. Allocation Sweep Table",
        markdown_table(sweep),
        "",
        "## 4. Best Total Return Blend",
        markdown_table(best_total),
        "",
        "## 5. Best Drawdown-Adjusted Blend",
        markdown_table(best_rd),
        "",
        "## 6. Best NIFTY-Relative Blend",
        markdown_table(best_nifty),
        "",
        "## 7. Best 2022 Defensive Blend",
        markdown_table(best_2022),
        "",
        "## 8. Recommended Candidate Blend",
        markdown_table(recommended),
        "",
        "## 9. Tradeoff Explanation",
        "- More C466 generally means smoother equity and lower drawdown, but lower return.",
        "- More Sector Rotation generally increases return potential, but accepts larger drawdowns.",
        "- The recommended candidate is selected from blends that beat NIFTY with lower drawdown when available; otherwise it uses the best return/drawdown score.",
        "",
        "## 10. Benchmark Questions",
        f"- Any blend beats NIFTY with lower drawdown? **{diagnostics.get('beats_nifty_with_lower_drawdown', 'False')}**",
        f"- Any blend competes with/beats Gold? **{diagnostics.get('beats_gold', 'False')}**",
        "",
        "## 11. Research-Only Disclaimer",
        "This report is research/backtest reporting only. It does not place orders, call broker routing, mutate production JSON state, or alter Pool A/Pool B execution.",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def write_markdown_report(
    audit: pd.DataFrame,
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    chart_validation: pd.DataFrame,
    full_result: CurveLoadResult,
    trust_level: str,
    allocation_sweep: pd.DataFrame,
    allocation_diagnostics: dict[str, str],
    out_path: Path,
) -> None:
    full_valid = full_result.curve is not None and not full_result.curve.empty
    if full_valid:
        verdict = "FULL_SYSTEM_V0_1 is valid for research review."
    else:
        verdict = "FULL_SYSTEM_V0_1 is blocked because a valid LOW_VOL_SECTOR_ROTATION curve is unavailable."

    plotted_summary = summary[pd.to_numeric(summary.get("rows", 0), errors="coerce").fillna(0) > 0]
    available_cols = ", ".join(plotted_summary["variant"].tolist()) if not plotted_summary.empty else "None"
    yearly_display = yearly.copy()
    if not yearly_display.empty:
        yearly_display = yearly_display.round(2)

    lines = [
        "# Full System Historical Replay v0.1",
        "",
        "## Executive Verdict",
        verdict,
        "",
        f"**Trust level:** {trust_level}",
        "",
        "This replay uses only plotted curves for summary metrics. Aggregate-only strategy metrics are audited but excluded from the equity curve math.",
        "",
        "## Why v0.1 Was Incomplete",
        "Full System Replay v0.1 was a valid curve-based replay of C466 Defensive Overlay, Low-Vol Sector Rotation, NIFTY, and Gold, but it was not a true full-system replay. It did not include Pool B, which is the system's bear/correction dip-buying component. Therefore v0.1 should be interpreted as a partial momentum/sector replay, not the complete multi-model architecture.",
        "",
        "A true v0.2 replay must include a Pool B historical curve before it claims to represent the whole system. Any Pool B curve built from current exit-experiment files is replayable only with assumptions because those files are research simulations, not live production history and not true daily mark-to-market state.",
        "",
        "## Input Source Audit Table",
        markdown_table(audit),
        "",
        "## Variant Summary Table",
        markdown_table(summary),
        "",
        "## Yearly Returns Table",
        markdown_table(yearly_display),
        "",
        "## 2022 Analysis",
        "2022 is evaluated only from curves present in `full_system_equity_curve.csv`. If FULL_SYSTEM_V0_1 is blocked, no blended 2022 return is reported.",
        "",
        "## 2023 Upside Retention",
        "2023 upside retention is measured from the plotted component curves. No aggregate sector-rotation number is stitched into the chart.",
        "",
        "## Drawdown Analysis",
        "Drawdown values in the summary table are calculated from `full_system_drawdown.csv`, which is derived directly from the plotted equity curves.",
        "",
        "## Benchmark Comparison vs NIFTY and Gold",
        "NIFTY and Gold are included only when daily benchmark prices are available from yfinance or report-local benchmark caches.",
        "",
        "## FULL_SYSTEM_V0_1 Validity",
        f"- Status: {'VALID' if full_valid else 'BLOCKED'}",
        f"- Reason: {full_result.notes}",
        f"- Variants included in plotted CSV: {available_cols}",
        "",
        "## Allocation Sweep",
        f"- Status: {allocation_diagnostics.get('status', 'UNKNOWN')}",
        f"- Best total return blend: {allocation_diagnostics.get('best_total_return_blend', 'N/A')}",
        f"- Best drawdown-adjusted blend: {allocation_diagnostics.get('best_drawdown_adjusted_blend', 'N/A')}",
        f"- Best NIFTY-relative blend: {allocation_diagnostics.get('best_nifty_relative_blend', 'N/A')}",
        f"- Best 2022 defensive blend: {allocation_diagnostics.get('best_2022_defensive_blend', 'N/A')}",
        f"- Recommended candidate blend: {allocation_diagnostics.get('recommended_candidate_blend', 'N/A')}",
        "",
        markdown_table(allocation_sweep),
        "",
        "## Chart Validation",
        markdown_table(chart_validation),
        "",
        "## Limitations",
        "- LOW_VOL_SECTOR_ROTATION is excluded unless a real monthly/daily curve can be reconstructed.",
        "- Sector aggregate metrics from `sector_rotation_variant_sweep.csv` are not used for curve math.",
        "- The defensive overlay is a daily exposure-scaled simulation derived from the C466 portfolio curve.",
        "- Benchmark availability depends on yfinance or a report-local cache.",
        "- Pool B and live Pool A execution are not included in this replay.",
        "",
        "## Next Tasks",
        "- Re-run the sector rotation experiment in backtest mode until `sector_rotation_backtest.csv` contains monthly equity or return rows.",
        "- Rebuild this replay after sector monthly data exists.",
        "- Add Pool B historical replay only after a trustworthy daily/event curve exists.",
        "",
        "> Research-only disclaimer: this script does not place orders, call execution_router, mutate production JSON state, or change Pool A/Pool B logic.",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def write_html_report(
    trust_level: str,
    full_result: CurveLoadResult,
    allocation_diagnostics: dict[str, str],
    out_path: Path,
) -> None:
    status = "VALID" if full_result.curve is not None and not full_result.curve.empty else "BLOCKED"
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Full System Historical Replay v0.1</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 28px; line-height: 1.45; color: #1f2933; }}
    h1, h2 {{ color: #0f172a; }}
    .badge {{ display: inline-block; padding: 4px 10px; border-radius: 12px; background: #eef2ff; }}
    img {{ max-width: 100%; border: 1px solid #d9e2ec; margin: 12px 0 28px; }}
  </style>
</head>
<body>
  <h1>Full System Historical Replay v0.1</h1>
  <p><strong>Status:</strong> <span class="badge">{status}</span></p>
  <p><strong>Trust level:</strong> <span class="badge">{trust_level}</span></p>
  <p>{full_result.notes}</p>
  <p><strong>Recommended allocation candidate:</strong> <span class="badge">{allocation_diagnostics.get('recommended_candidate_blend', 'N/A')}</span></p>
  <h2>Equity Curve</h2>
  <img src="full_system_equity_curve.png" alt="Full system equity curve">
  <h2>Drawdown Curve</h2>
  <img src="full_system_drawdown_curve.png" alt="Full system drawdown curve">
  <h2>Allocation Sweep</h2>
  <img src="full_system_allocation_sweep.png" alt="Allocation sweep chart">
  <h2>State Timeline</h2>
  <img src="full_system_state_timeline.png" alt="Defensive state timeline">
  <p><em>Research-only. No live trading, broker routing, or production state mutation.</em></p>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")


def determine_trust_level(full_result: CurveLoadResult, sector_result: CurveLoadResult) -> str:
    if full_result.curve is None or full_result.curve.empty:
        return "BLOCKED"
    if sector_result.quality == "DAILY_TRUE":
        return "HIGH"
    if sector_result.quality == "MONTHLY_TRUE":
        return "MEDIUM"
    return "LOW"


def run_historical_replay() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    audit_files = [
        PORTFOLIO_EQUITY,
        REGIME_SWEEP,
        WALK_FORWARD_YEARLY,
        DEFENSIVE_STATE,
        DEFENSIVE_RESULTS,
        DEFENSIVE_YEARLY,
        SECTOR_EQUITY_CURVE,
        SECTOR_BACKTEST,
        SECTOR_SWEEP,
        SECTOR_TRADES,
    ]
    audit = pd.DataFrame([classify_source_file(path) for path in audit_files])

    c466_baseline = load_portfolio_curve()
    if c466_baseline.curve is None or c466_baseline.curve.empty:
        raise ValueError("Cannot build replay: portfolio_equity_curve.csv is missing or unusable.")

    c466_defensive, exposure = load_defensive_overlay_curve(c466_baseline.curve)
    sector_rotation = load_sector_rotation_curve()
    full_system = combine_full_system(c466_defensive.curve, sector_rotation.curve)

    nifty = load_or_download_benchmark("^NSEI", NIFTY_CACHE, "NIFTY_BUY_HOLD")
    gold = load_or_download_benchmark("GOLDBEES.NS", GOLD_CACHE, "GOLD_BUY_HOLD")

    curve_results = [nifty, gold, c466_defensive]
    if sector_rotation.curve is not None:
        curve_results.append(sector_rotation)
    if full_system.curve is not None:
        curve_results.append(full_system)

    curves = align_curves(curve_results)
    if curves.empty:
        raise ValueError("No valid curves could be aligned for plotting.")
    curves = curves[(curves.index >= START_DATE) & (curves.index <= END_DATE)]
    curves = curves.dropna(how="all")

    if "FULL_SYSTEM_V0_1" in curves.columns and "C466_DEFENSIVE_OVERLAY" in curves.columns:
        equals_c466 = (curves["FULL_SYSTEM_V0_1"].round(6) == curves["C466_DEFENSIVE_OVERLAY"].round(6)).all()
        if equals_c466:
            raise ValueError("Invalid replay: FULL_SYSTEM_V0_1 equals C466_DEFENSIVE_OVERLAY for all rows.")

    drawdowns = build_drawdown_frame(curves)
    allocation_sweep, allocation_diagnostics = build_allocation_sweep(
        c466=c466_defensive.curve,
        sector=sector_rotation.curve,
        nifty=nifty.curve,
        gold=gold.curve,
        exposure=exposure,
    )
    summary_rows = []
    for item in curve_results:
        if item.curve is not None and item.name in curves.columns:
            summary_rows.append(metrics_from_curve(item.name, curves[item.name], item.quality, item.source))
    if full_system.curve is None:
        summary_rows.append(
            {
                "variant": "FULL_SYSTEM_V0_1",
                "data_quality": "BLOCKED",
                "source": full_system.source,
                "start_date": "",
                "end_date": "",
                "rows": 0,
                "total_return_pct": np.nan,
                "cagr_pct": np.nan,
                "max_drawdown_pct": np.nan,
                "return_2022_pct": np.nan,
                "return_2023_pct": np.nan,
            }
        )
    summary = pd.DataFrame(summary_rows)
    yearly = yearly_returns_from_curves(curves)

    curves.index.name = "Date"
    drawdowns.index.name = "Date"
    curves.to_csv(OUTPUT_DIR / "full_system_equity_curve.csv")
    drawdowns.to_csv(OUTPUT_DIR / "full_system_drawdown.csv")
    summary.to_csv(OUTPUT_DIR / "full_system_summary.csv", index=False)
    yearly.to_csv(OUTPUT_DIR / "full_system_yearly_returns.csv", index=False)
    allocation_sweep.to_csv(OUTPUT_DIR / "full_system_allocation_sweep.csv", index=False)

    plot_equity(curves, OUTPUT_DIR / "full_system_equity_curve.png")
    plot_drawdown(drawdowns, OUTPUT_DIR / "full_system_drawdown_curve.png")
    plot_state_timeline(exposure.reindex(curves.index).ffill().fillna(100.0), OUTPUT_DIR / "full_system_state_timeline.png")
    plot_allocation_sweep(allocation_sweep, OUTPUT_DIR / "full_system_allocation_sweep.png")
    write_allocation_sweep_report(
        allocation_sweep,
        allocation_diagnostics,
        OUTPUT_DIR / "full_system_allocation_sweep_report.md",
    )

    chart_validation = pd.DataFrame(
        [
            validate_chart(OUTPUT_DIR / "full_system_equity_curve.png", curves),
            validate_chart(OUTPUT_DIR / "full_system_drawdown_curve.png", drawdowns),
            validate_chart(OUTPUT_DIR / "full_system_state_timeline.png", exposure.to_frame()),
            validate_chart(OUTPUT_DIR / "full_system_allocation_sweep.png", allocation_sweep),
        ]
    )

    trust_level = determine_trust_level(full_system, sector_rotation)
    write_markdown_report(
        audit=audit,
        summary=summary,
        yearly=yearly,
        chart_validation=chart_validation,
        full_result=full_system,
        trust_level=trust_level,
        allocation_sweep=allocation_sweep,
        allocation_diagnostics=allocation_diagnostics,
        out_path=OUTPUT_DIR / "full_system_replay_report.md",
    )
    write_html_report(trust_level, full_system, allocation_diagnostics, OUTPUT_DIR / "full_system_replay_report.html")

    print("=" * 72)
    print(" Quant Sniper v8 - Full System Historical Replay v0.1")
    print("=" * 72)
    print("Variants included:")
    for item in curve_results:
        if item.curve is not None and item.name in curves.columns:
            print(f"  {item.name:28s} {item.quality:12s} rows={curves[item.name].dropna().shape[0]}")
    if full_system.curve is None:
        print(f"  FULL_SYSTEM_V0_1             BLOCKED      {full_system.notes}")

    print("-" * 72)
    for name in ["FULL_SYSTEM_V0_1", "NIFTY_BUY_HOLD", "GOLD_BUY_HOLD", "C466_DEFENSIVE_OVERLAY"]:
        row = summary[summary["variant"] == name]
        if row.empty or pd.isna(row.iloc[0]["total_return_pct"]):
            print(f"{name:28s}: unavailable/blocked")
        else:
            print(
                f"{name:28s}: return={row.iloc[0]['total_return_pct']:>7.2f}% "
                f"max_dd={row.iloc[0]['max_drawdown_pct']:>7.2f}%"
            )
    print("-" * 72)
    if not allocation_sweep.empty:
        print("Allocation sweep:")
        print(f"  Best total return      : {allocation_diagnostics.get('best_total_return_blend')}")
        print(f"  Best return/drawdown   : {allocation_diagnostics.get('best_drawdown_adjusted_blend')}")
        print(f"  Best NIFTY-relative    : {allocation_diagnostics.get('best_nifty_relative_blend')}")
        print(f"  Recommended candidate  : {allocation_diagnostics.get('recommended_candidate_blend')}")
        print(f"  Beats NIFTY lower DD   : {allocation_diagnostics.get('beats_nifty_with_lower_drawdown')}")
        print(f"  Beats Gold             : {allocation_diagnostics.get('beats_gold')}")
        print("-" * 72)
    print("Chart validation:")
    for _, row in chart_validation.iterrows():
        print(f"  {row['file']}: {row['size_bytes']} bytes, >10KB={row['size_gt_10kb']}")
    print(f"Trust level: {trust_level}")
    print(f"Output dir : {OUTPUT_DIR}")
    print("=" * 72)


if __name__ == "__main__":
    run_historical_replay()
