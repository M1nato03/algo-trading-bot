"""Full System Historical Replay v0.1.

Research-only daily-resolution replay builder.

This script deliberately refuses to fake a combined "full system" curve when
component strategies do not have usable curves. It writes only under
reports/full_system_replay/ and does not call broker/execution code, mutate
production JSON state, or modify Pool A/Pool B logic.
"""

from __future__ import annotations

import argparse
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
SNAPSHOT_OUTPUT_DIR = REPORTS / "full_system_replay_snapshot"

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
POOL_B_PRODUCTION_CURVE = REPORTS / "pool_b_production_replay" / "pool_b_production_equity_curve.csv"
POOL_B_PRODUCTION_SUMMARY = REPORTS / "pool_b_production_replay" / "pool_b_production_summary.csv"
OLD_POOL_A_CHAMPION_CURVE = (
    REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv"
)
V03_EQUITY_CURVE = OUTPUT_DIR / "full_system_v0_3_equity_curve.csv"
STRATEGY_HEALTH_SNAPSHOT = REPORTS / "strategy_health" / "strategy_health_snapshot.csv"
HMM_REGIME_STATES = REPORTS / "hmm_regime" / "hmm_regime_states.csv"
HMM_RECOVERY_FEATURES = REPORTS / "hmm_regime" / "hmm_recovery_confirmation_features.csv"
HMM_BULL_TUNING_SUMMARY = REPORTS / "hmm_regime" / "hmm_bull_tuning_summary.csv"
HMM_TRAIN_EXPANDING_POSTURE = REPORTS / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv"
HMM_TRAIN_EXPANDING_EQUITY = REPORTS / "hmm_regime" / "hmm_3_train_expanding_equity_curve.csv"
TURNOVER_ENGINE_SUMMARY = REPORTS / "turnover_cost" / "turnover_cost_engine_summary.csv"
TURNOVER_COST_SCENARIOS = REPORTS / "turnover_cost" / "turnover_cost_model_scenarios.csv"

NIFTY_CACHE = OUTPUT_DIR / "nifty_benchmark_cache.csv"
GOLD_CACHE = OUTPUT_DIR / "gold_benchmark_cache.csv"
BHARAT_BOND_CACHE = OUTPUT_DIR / "bharat_bond_benchmark_cache.csv"
OLD_POOL_A_TRADES = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv"

START_DATE = pd.Timestamp("2021-01-01")
END_DATE = pd.Timestamp("2026-12-31")
DEFAULT_START_YEAR = 2021
DEFAULT_END_YEAR = 2026

V03_COMPONENT_RENAME = {
    "NIFTY_BUY_HOLD": "NIFTY_BUY_HOLD",
    "GOLD_BUY_HOLD": "GOLD_BUY_HOLD",
    "C466_DEFENSIVE_OVERLAY": "C466_DEFENSIVE_ONLY",
    "LOW_VOL_SECTOR_ROTATION": "LOW_VOL_SECTOR_ONLY",
    "POOL_B_RECOVERY_TREND": "POOL_B_RECOVERY_ONLY",
    "DEFENSIVE_SLEEVE_BUY_HOLD": "DEFENSIVE_SLEEVE_BUY_HOLD",
}

ROUTER_COMPONENTS = [
    "C466_DEFENSIVE_ONLY",
    "LOW_VOL_SECTOR_ONLY",
    "POOL_B_RECOVERY_ONLY",
    "DEFENSIVE_SLEEVE_BUY_HOLD",
]

V04_ROUTER_COMPONENTS = [
    "OLD_POOL_A_CHAMPION_ONLY",
    "LOW_VOL_SECTOR_ONLY",
    "POOL_B_RECOVERY_ONLY",
    "DEFENSIVE_SLEEVE_BUY_HOLD",
]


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


def set_replay_window(start_year: int, end_year: int) -> None:
    global START_DATE, END_DATE
    if end_year < start_year:
        raise ValueError("--end-year must be greater than or equal to --start-year.")
    START_DATE = pd.Timestamp(f"{int(start_year)}-01-01")
    END_DATE = pd.Timestamp(f"{int(end_year)}-12-31")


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
    cached_curve = pd.Series(dtype=float)
    cached = read_csv_safe(cache_path, parse_dates=["Date"])
    if not cached.empty and {"Date", "Close"}.issubset(cached.columns):
        cached = normalize_date_index(cached, "Date")
        curve = normalize_curve(cached["Close"])
        curve = curve[(curve.index >= START_DATE) & (curve.index <= END_DATE)]
        cached_curve = curve
        effective_end = min(END_DATE, pd.Timestamp.today().normalize())
        covers_window = not curve.empty and curve.index.min() <= START_DATE and curve.index.max() >= effective_end
        if not curve.empty:
            if covers_window:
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
        if not cached_curve.empty:
            return CurveLoadResult(
                display_name,
                cached_curve,
                "DAILY_TRUE",
                str(cache_path),
                f"Loaded available report-local benchmark cache; requested-window coverage is audited separately. Refresh unavailable: {exc}",
            )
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


def load_pool_b_recovery_curve() -> tuple[CurveLoadResult, pd.Series]:
    df = read_csv_safe(POOL_B_PRODUCTION_CURVE, parse_dates=["Date"])
    if df.empty or "Date" not in df.columns:
        return (
            CurveLoadResult(
                "POOL_B_RECOVERY_TREND",
                None,
                "UNUSABLE_FOR_CURVE",
                str(POOL_B_PRODUCTION_CURVE),
                "Missing Pool B production replay curve.",
            ),
            pd.Series(dtype=float, name="pool_b_exposure_pct"),
        )

    df = normalize_date_index(df, "Date")
    if "exit_variant" in df.columns:
        variant_df = df[df["exit_variant"].astype(str) == "B_RECOVERY_TREND"].copy()
        if not variant_df.empty:
            df = variant_df

    if "total_equity" not in df.columns:
        return (
            CurveLoadResult(
                "POOL_B_RECOVERY_TREND",
                None,
                "UNUSABLE_FOR_CURVE",
                str(POOL_B_PRODUCTION_CURVE),
                "Pool B curve missing total_equity.",
            ),
            pd.Series(dtype=float, name="pool_b_exposure_pct"),
        )

    curve = normalize_curve(df["total_equity"])
    exposure = pd.Series(dtype=float, name="pool_b_exposure_pct")
    if {"invested_value", "total_equity"}.issubset(df.columns):
        exposure = (
            pd.to_numeric(df["invested_value"], errors="coerce")
            / pd.to_numeric(df["total_equity"], errors="coerce").replace(0, np.nan)
            * 100.0
        ).rename("pool_b_exposure_pct")

    return (
        CurveLoadResult(
            "POOL_B_RECOVERY_TREND",
            curve,
            "DAILY_TRUE_RESEARCH_REPLAY",
            str(POOL_B_PRODUCTION_CURVE),
            "Daily Pool B production-faithful research replay using B_RECOVERY_TREND.",
        ),
        exposure,
    )


def load_old_pool_a_champion_curve() -> CurveLoadResult:
    df = read_csv_safe(OLD_POOL_A_CHAMPION_CURVE, parse_dates=["Date"])
    if df.empty or "Date" not in df.columns:
        return CurveLoadResult(
            "OLD_POOL_A_CHAMPION_EXACT_REPLAY",
            None,
            "UNUSABLE_FOR_CURVE",
            str(OLD_POOL_A_CHAMPION_CURVE),
            "Missing exact Old Pool A Champion replay equity curve.",
        )

    df = normalize_date_index(df, "Date")
    equity_col = next(
        (col for col in ["Total_Equity", "total_equity", "equity", "portfolio_equity"] if col in df.columns),
        None,
    )
    if equity_col is None:
        return CurveLoadResult(
            "OLD_POOL_A_CHAMPION_EXACT_REPLAY",
            None,
            "UNUSABLE_FOR_CURVE",
            str(OLD_POOL_A_CHAMPION_CURVE),
            "Old Pool A curve missing Total_Equity/equity column.",
        )

    curve = normalize_curve(df[equity_col])
    return CurveLoadResult(
        "OLD_POOL_A_CHAMPION_EXACT_REPLAY",
        curve,
        "DAILY_TRUE_EXACT_REPLAY",
        str(OLD_POOL_A_CHAMPION_CURVE),
        "Exact replay of old Pool A Champion from OOS signals and archived walk-forward behavior.",
    )


def load_previous_v03_router_curve() -> CurveLoadResult:
    df = read_csv_safe(V03_EQUITY_CURVE, parse_dates=["Date"])
    if df.empty or "Date" not in df.columns or "FULL_SYSTEM_V0_3_ROUTER" not in df.columns:
        return CurveLoadResult(
            "PREVIOUS_V0_3_ROUTER",
            None,
            "OPTIONAL_UNAVAILABLE",
            str(V03_EQUITY_CURVE),
            "Previous v0.3 router curve unavailable; optional comparison skipped.",
        )
    df = normalize_date_index(df, "Date")
    curve = normalize_curve(df["FULL_SYSTEM_V0_3_ROUTER"])
    return CurveLoadResult(
        "PREVIOUS_V0_3_ROUTER",
        curve,
        "MIXED_FREQUENCY_RESEARCH_REPLAY",
        str(V03_EQUITY_CURVE),
        "Prior v0.3 router retained for comparison only.",
    )


def detect_bharat_bond_ticker() -> tuple[str, str]:
    candidates: list[tuple[str, str]] = []

    paper_path = ROOT / "paper_trades.json"
    if paper_path.exists():
        try:
            text = paper_path.read_text(encoding="utf-8")
            if "EBBETF0430" in text:
                candidates.append(("EBBETF0430.NS", "paper_trades.json"))
        except Exception:
            pass

    for path in [
        ROOT / "reports" / "runtime_refresh" / "runtime_price_refresh_report.md",
        ROOT / "archive" / "pool_a_daily_trade_sheet.json",
    ]:
        if path.exists():
            try:
                text = path.read_text(encoding="utf-8")
                if "EBBETF0430" in text:
                    candidates.append(("EBBETF0430.NS", str(path.relative_to(ROOT))))
            except Exception:
                pass

    if candidates:
        return candidates[0]
    return "EBBETF0430.NS", "default ticker fallback"


def load_bharat_bond_curve() -> CurveLoadResult:
    ticker, source_hint = detect_bharat_bond_ticker()
    result = load_or_download_benchmark(ticker, BHARAT_BOND_CACHE, "BHARAT_BOND_BUY_HOLD")
    if result.curve is None or result.curve.empty:
        result.notes = f"Bharat Bond unavailable for {ticker}; detected via {source_hint}. {result.notes}"
        return result
    result.notes = f"Bharat Bond ETF detected as {ticker} via {source_hint}. {result.notes}"
    return result


def build_defensive_sleeve_curve(gold: CurveLoadResult, bond: CurveLoadResult) -> CurveLoadResult:
    if gold.curve is None or gold.curve.empty:
        return CurveLoadResult(
            "DEFENSIVE_SLEEVE_BUY_HOLD",
            None,
            "UNUSABLE_FOR_CURVE",
            f"{gold.source}; {bond.source}",
            "Cannot build defensive sleeve because Gold curve is unavailable.",
        )

    if bond.curve is None or bond.curve.empty:
        return CurveLoadResult(
            "DEFENSIVE_SLEEVE_BUY_HOLD",
            normalize_curve(gold.curve),
            "PARTIAL_GOLD_ONLY",
            gold.source,
            "Bharat Bond ETF data unavailable; defensive sleeve approximated as 100% Gold.",
        )

    common_index = gold.curve.index.union(bond.curve.index).sort_values()
    common_index = common_index[
        (common_index >= max(gold.curve.index.min(), bond.curve.index.min()))
        & (common_index <= min(gold.curve.index.max(), bond.curve.index.max()))
    ]
    aligned = pd.concat(
        [
            normalize_curve(gold.curve).reindex(common_index).ffill().rename("gold"),
            normalize_curve(bond.curve).reindex(common_index).ffill().rename("bond"),
        ],
        axis=1,
    ).dropna()
    if aligned.empty:
        return CurveLoadResult(
            "DEFENSIVE_SLEEVE_BUY_HOLD",
            None,
            "UNUSABLE_FOR_CURVE",
            f"{gold.source}; {bond.source}",
            "Gold and Bharat Bond curves have no usable overlap.",
        )
    sleeve = normalize_curve(0.70 * aligned["gold"] + 0.30 * aligned["bond"])
    return CurveLoadResult(
        "DEFENSIVE_SLEEVE_BUY_HOLD",
        sleeve,
        "DAILY_TRUE_DEFENSIVE_SLEEVE",
        f"70% {gold.source} + 30% {bond.source}",
        "Defensive sleeve built from 70% GOLDBEES.NS and 30% Bharat Bond ETF.",
    )


def load_defensive_states() -> pd.DataFrame:
    df = read_csv_safe(DEFENSIVE_STATE, parse_dates=["Date"])
    if df.empty or "Date" not in df.columns:
        return pd.DataFrame(columns=["state", "exposure_cap"])
    df = normalize_date_index(df, "Date")
    if "state" not in df.columns:
        df["state"] = "NORMAL_RISK_ON"
    if "exposure_cap" not in df.columns:
        df["exposure_cap"] = 100.0
    df["state"] = df["state"].fillna("NORMAL_RISK_ON").astype(str)
    df["exposure_cap"] = pd.to_numeric(df["exposure_cap"], errors="coerce").fillna(100.0)
    return df[["state", "exposure_cap"]]


def common_component_frame(component_results: list[CurveLoadResult]) -> pd.DataFrame:
    valid = [item for item in component_results if item.curve is not None and not item.curve.empty]
    if len(valid) != len(component_results):
        missing = [item.name for item in component_results if item.curve is None or item.curve.empty]
        raise ValueError(f"Cannot build v0.3: missing usable curves for {', '.join(missing)}")

    common_start = max(item.curve.index.min() for item in valid)
    common_end = min(item.curve.index.max() for item in valid)
    if common_start >= common_end:
        raise ValueError("Cannot build v0.3: component curves have no overlapping date range.")

    index = valid[0].curve.index
    for item in valid[1:]:
        index = index.union(item.curve.index)
    index = index.sort_values()

    out = pd.DataFrame(index=index)
    for item in valid:
        source = normalize_curve(item.curve).dropna()
        aligned = source.reindex(index).ffill()
        aligned[(index < source.index.min()) | (index > source.index.max())] = np.nan
        out[item.name] = aligned
    out = out.loc[(out.index >= common_start) & (out.index <= common_end)]
    return out.dropna()


def state_weights(state: str) -> dict[str, float]:
    mapping = {
        "NORMAL_RISK_ON": {
            "C466_DEFENSIVE_ONLY": 0.60,
            "LOW_VOL_SECTOR_ONLY": 0.30,
            "POOL_B_RECOVERY_ONLY": 0.00,
            "DEFENSIVE_SLEEVE_BUY_HOLD": 0.10,
            "cash": 0.00,
        },
        "REDUCED_EXPOSURE": {
            "C466_DEFENSIVE_ONLY": 0.30,
            "LOW_VOL_SECTOR_ONLY": 0.20,
            "POOL_B_RECOVERY_ONLY": 0.20,
            "DEFENSIVE_SLEEVE_BUY_HOLD": 0.30,
            "cash": 0.00,
        },
        "DEFENSIVE_CASH": {
            "C466_DEFENSIVE_ONLY": 0.00,
            "LOW_VOL_SECTOR_ONLY": 0.10,
            "POOL_B_RECOVERY_ONLY": 0.20,
            "DEFENSIVE_SLEEVE_BUY_HOLD": 0.70,
            "cash": 0.00,
        },
        "NO_NEW_ENTRIES": {
            "C466_DEFENSIVE_ONLY": 0.00,
            "LOW_VOL_SECTOR_ONLY": 0.00,
            "POOL_B_RECOVERY_ONLY": 0.00,
            "DEFENSIVE_SLEEVE_BUY_HOLD": 1.00,
            "cash": 0.00,
        },
    }
    return mapping.get(str(state), mapping["NORMAL_RISK_ON"])


def prepare_v03_components(components: pd.DataFrame) -> pd.DataFrame:
    return components.rename(columns=V03_COMPONENT_RENAME).copy()


def build_applied_state_series(states: pd.DataFrame, index: pd.Index) -> tuple[pd.Series, pd.Series]:
    state_series = (
        states["state"].reindex(index).ffill().fillna("NORMAL_RISK_ON")
        if not states.empty
        else pd.Series("NORMAL_RISK_ON", index=index)
    )
    applied_state = state_series.shift(1).fillna(state_series)
    return state_series.astype(str), applied_state.astype(str)


def curve_from_weighted_returns(returns: pd.Series) -> pd.Series:
    return (1.0 + pd.to_numeric(returns, errors="coerce").fillna(0.0)).cumprod() * 100.0


def build_v03_router_curves(
    components: pd.DataFrame,
    states: pd.DataFrame,
    c466_exposure: pd.Series,
    pool_b_exposure: pd.Series,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.Series]]:
    renamed = prepare_v03_components(components)

    returns = renamed.pct_change().fillna(0.0)
    state_series, applied_state = build_applied_state_series(states, renamed.index)

    allocation_rows: list[dict[str, Any]] = []
    router_ret: list[float] = []
    for date, state in applied_state.items():
        weights = state_weights(str(state))
        daily_return = (
            weights["C466_DEFENSIVE_ONLY"] * returns.loc[date, "C466_DEFENSIVE_ONLY"]
            + weights["LOW_VOL_SECTOR_ONLY"] * returns.loc[date, "LOW_VOL_SECTOR_ONLY"]
            + weights["POOL_B_RECOVERY_ONLY"] * returns.loc[date, "POOL_B_RECOVERY_ONLY"]
            + weights["DEFENSIVE_SLEEVE_BUY_HOLD"] * returns.loc[date, "DEFENSIVE_SLEEVE_BUY_HOLD"]
        )
        router_ret.append(float(daily_return))
        allocation_rows.append(
            {
                "Date": date,
                "state": str(state_series.loc[date]),
                "applied_state": str(state),
                "c466_weight": weights["C466_DEFENSIVE_ONLY"],
                "low_vol_sector_weight": weights["LOW_VOL_SECTOR_ONLY"],
                "pool_b_weight": weights["POOL_B_RECOVERY_ONLY"],
                "defensive_sleeve_weight": weights["DEFENSIVE_SLEEVE_BUY_HOLD"],
                "cash_weight": weights["cash"],
                "exposure_pct": (1.0 - weights["cash"]) * 100.0,
            }
        )

    output = pd.DataFrame(index=renamed.index)
    output["NIFTY_BUY_HOLD"] = normalize_curve(renamed["NIFTY_BUY_HOLD"])
    output["GOLD_BUY_HOLD"] = normalize_curve(renamed["GOLD_BUY_HOLD"])
    output["DEFENSIVE_SLEEVE_BUY_HOLD"] = normalize_curve(renamed["DEFENSIVE_SLEEVE_BUY_HOLD"])
    output["70_GOLD_30_BHARAT_BOND_BUY_HOLD"] = output["DEFENSIVE_SLEEVE_BUY_HOLD"]
    output["NIFTY_GOLD_50_50"] = curve_from_weighted_returns(
        0.50 * returns["NIFTY_BUY_HOLD"] + 0.50 * returns["GOLD_BUY_HOLD"]
    )
    output["C466_DEFENSIVE_ONLY"] = normalize_curve(renamed["C466_DEFENSIVE_ONLY"])
    output["LOW_VOL_SECTOR_ONLY"] = normalize_curve(renamed["LOW_VOL_SECTOR_ONLY"])
    output["POOL_B_RECOVERY_ONLY"] = normalize_curve(renamed["POOL_B_RECOVERY_ONLY"])
    output["STATIC_50_C466_50_POOLB"] = curve_from_weighted_returns(
        0.50 * returns["C466_DEFENSIVE_ONLY"] + 0.50 * returns["POOL_B_RECOVERY_ONLY"]
    )
    output["STATIC_40_C466_40_POOLB_20_SECTOR"] = curve_from_weighted_returns(
        0.40 * returns["C466_DEFENSIVE_ONLY"]
        + 0.40 * returns["POOL_B_RECOVERY_ONLY"]
        + 0.20 * returns["LOW_VOL_SECTOR_ONLY"]
    )
    output["FULL_SYSTEM_V0_3_ROUTER"] = curve_from_weighted_returns(pd.Series(router_ret, index=renamed.index))
    output = output.dropna(how="all")

    allocation = pd.DataFrame(allocation_rows).set_index("Date")
    exposure_map = {
        "NIFTY_BUY_HOLD": pd.Series(100.0, index=output.index),
        "GOLD_BUY_HOLD": pd.Series(100.0, index=output.index),
        "DEFENSIVE_SLEEVE_BUY_HOLD": pd.Series(100.0, index=output.index),
        "70_GOLD_30_BHARAT_BOND_BUY_HOLD": pd.Series(100.0, index=output.index),
        "NIFTY_GOLD_50_50": pd.Series(100.0, index=output.index),
        "C466_DEFENSIVE_ONLY": pd.to_numeric(c466_exposure.reindex(output.index).ffill(), errors="coerce").fillna(100.0),
        "LOW_VOL_SECTOR_ONLY": pd.Series(100.0, index=output.index),
        "POOL_B_RECOVERY_ONLY": pd.to_numeric(pool_b_exposure.reindex(output.index).ffill(), errors="coerce").fillna(0.0),
        "STATIC_50_C466_50_POOLB": pd.Series(100.0, index=output.index),
        "STATIC_40_C466_40_POOLB_20_SECTOR": pd.Series(100.0, index=output.index),
        "FULL_SYSTEM_V0_3_ROUTER": allocation["exposure_pct"].reindex(output.index).ffill(),
    }
    return output, allocation, exposure_map


def state_weights_v04(state: str) -> dict[str, float]:
    mapping = {
        "NORMAL_RISK_ON": {
            "OLD_POOL_A_CHAMPION_ONLY": 0.70,
            "LOW_VOL_SECTOR_ONLY": 0.20,
            "POOL_B_RECOVERY_ONLY": 0.00,
            "DEFENSIVE_SLEEVE_BUY_HOLD": 0.10,
            "cash": 0.00,
        },
        "REDUCED_EXPOSURE": {
            "OLD_POOL_A_CHAMPION_ONLY": 0.40,
            "LOW_VOL_SECTOR_ONLY": 0.10,
            "POOL_B_RECOVERY_ONLY": 0.20,
            "DEFENSIVE_SLEEVE_BUY_HOLD": 0.30,
            "cash": 0.00,
        },
        "DEFENSIVE_CASH": {
            "OLD_POOL_A_CHAMPION_ONLY": 0.00,
            "LOW_VOL_SECTOR_ONLY": 0.10,
            "POOL_B_RECOVERY_ONLY": 0.20,
            "DEFENSIVE_SLEEVE_BUY_HOLD": 0.70,
            "cash": 0.00,
        },
        "NO_NEW_ENTRIES": {
            "OLD_POOL_A_CHAMPION_ONLY": 0.00,
            "LOW_VOL_SECTOR_ONLY": 0.00,
            "POOL_B_RECOVERY_ONLY": 0.00,
            "DEFENSIVE_SLEEVE_BUY_HOLD": 1.00,
            "cash": 0.00,
        },
    }
    return mapping.get(str(state), mapping["NORMAL_RISK_ON"])


def build_v04_router_curves(
    components: pd.DataFrame,
    states: pd.DataFrame,
    previous_v03: CurveLoadResult | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.Series]]:
    returns = components.pct_change().fillna(0.0)
    state_series, applied_state = build_applied_state_series(states, components.index)

    allocation_rows: list[dict[str, Any]] = []
    router_ret: list[float] = []
    for date, state in applied_state.items():
        weights = state_weights_v04(str(state))
        daily_return = sum(
            weights.get(component, 0.0) * returns.loc[date, component]
            for component in V04_ROUTER_COMPONENTS
        )
        router_ret.append(float(daily_return))
        allocation_rows.append(
            {
                "Date": date,
                "state": str(state_series.loc[date]),
                "applied_state": str(state),
                "old_pool_a_weight": weights["OLD_POOL_A_CHAMPION_ONLY"],
                "low_vol_sector_weight": weights["LOW_VOL_SECTOR_ONLY"],
                "pool_b_weight": weights["POOL_B_RECOVERY_ONLY"],
                "defensive_sleeve_weight": weights["DEFENSIVE_SLEEVE_BUY_HOLD"],
                "cash_weight": weights["cash"],
                "exposure_pct": (1.0 - weights["cash"]) * 100.0,
            }
        )

    output = pd.DataFrame(index=components.index)
    output["NIFTY_BUY_HOLD"] = normalize_curve(components["NIFTY_BUY_HOLD"])
    output["GOLD_BUY_HOLD"] = normalize_curve(components["GOLD_BUY_HOLD"])
    output["DEFENSIVE_SLEEVE_BUY_HOLD"] = normalize_curve(components["DEFENSIVE_SLEEVE_BUY_HOLD"])
    output["OLD_POOL_A_CHAMPION_ONLY"] = normalize_curve(components["OLD_POOL_A_CHAMPION_ONLY"])
    output["POOL_B_RECOVERY_ONLY"] = normalize_curve(components["POOL_B_RECOVERY_ONLY"])
    output["LOW_VOL_SECTOR_ONLY"] = normalize_curve(components["LOW_VOL_SECTOR_ONLY"])
    output["STATIC_50_OLD_POOL_A_50_POOL_B"] = curve_from_weighted_returns(
        0.50 * returns["OLD_POOL_A_CHAMPION_ONLY"] + 0.50 * returns["POOL_B_RECOVERY_ONLY"]
    )
    output["STATIC_40_OLD_POOL_A_30_POOL_B_30_DEFENSIVE"] = curve_from_weighted_returns(
        0.40 * returns["OLD_POOL_A_CHAMPION_ONLY"]
        + 0.30 * returns["POOL_B_RECOVERY_ONLY"]
        + 0.30 * returns["DEFENSIVE_SLEEVE_BUY_HOLD"]
    )
    output["FULL_SYSTEM_V0_4_ROUTER"] = curve_from_weighted_returns(
        pd.Series(router_ret, index=components.index)
    )

    if previous_v03 is not None and previous_v03.curve is not None and not previous_v03.curve.empty:
        v03 = normalize_curve(previous_v03.curve).reindex(output.index).ffill()
        v03[(output.index < previous_v03.curve.index.min()) | (output.index > previous_v03.curve.index.max())] = np.nan
        if not v03.dropna().empty:
            output["PREVIOUS_V0_3_ROUTER"] = normalize_curve(v03)

    allocation = pd.DataFrame(allocation_rows).set_index("Date")
    exposure_map = {col: pd.Series(100.0, index=output.index) for col in output.columns}
    exposure_map["FULL_SYSTEM_V0_4_ROUTER"] = allocation["exposure_pct"].reindex(output.index).ffill()
    return output.dropna(how="all"), allocation, exposure_map


def v04_router_weight(
    old_pool_a: float,
    pool_b: float,
    sector: float,
    sleeve: float,
    cash: float = 0.0,
) -> dict[str, float]:
    return {
        "OLD_POOL_A_CHAMPION_ONLY": old_pool_a,
        "POOL_B_RECOVERY_ONLY": pool_b,
        "LOW_VOL_SECTOR_ONLY": sector,
        "DEFENSIVE_SLEEVE_BUY_HOLD": sleeve,
        "cash": cash,
    }


def v04_router_sweep_weight_tables() -> dict[str, dict[str, dict[str, float]]]:
    states = ["NORMAL_RISK_ON", "REDUCED_EXPOSURE", "DEFENSIVE_CASH", "NO_NEW_ENTRIES"]
    old_only = {state: v04_router_weight(1.0, 0.0, 0.0, 0.0) for state in states}
    sleeve_only = {state: v04_router_weight(0.0, 0.0, 0.0, 1.0) for state in states}
    old_defensive = {state: v04_router_weight(0.50, 0.0, 0.0, 0.50) for state in states}
    old_poolb = {state: v04_router_weight(0.50, 0.50, 0.0, 0.0) for state in states}
    return {
        "CURRENT_V0_4_ROUTER": {state: state_weights_v04(state) for state in states},
        "OLD_POOL_A_HEAVY": {
            "NORMAL_RISK_ON": v04_router_weight(0.80, 0.00, 0.10, 0.10),
            "REDUCED_EXPOSURE": v04_router_weight(0.50, 0.20, 0.00, 0.30),
            "DEFENSIVE_CASH": v04_router_weight(0.00, 0.20, 0.00, 0.80),
            "NO_NEW_ENTRIES": v04_router_weight(0.00, 0.00, 0.00, 1.00),
        },
        "BALANCED_OLD_POOL_A_POOLB_DEFENSIVE": {
            "NORMAL_RISK_ON": v04_router_weight(0.50, 0.20, 0.10, 0.20),
            "REDUCED_EXPOSURE": v04_router_weight(0.30, 0.30, 0.00, 0.40),
            "DEFENSIVE_CASH": v04_router_weight(0.00, 0.20, 0.00, 0.80),
            "NO_NEW_ENTRIES": v04_router_weight(0.00, 0.00, 0.00, 1.00),
        },
        "POOLB_HEAVY_IN_WEAK_MARKET": {
            "NORMAL_RISK_ON": v04_router_weight(0.65, 0.15, 0.10, 0.10),
            "REDUCED_EXPOSURE": v04_router_weight(0.20, 0.50, 0.00, 0.30),
            "DEFENSIVE_CASH": v04_router_weight(0.00, 0.40, 0.00, 0.60),
            "NO_NEW_ENTRIES": v04_router_weight(0.00, 0.00, 0.00, 1.00),
        },
        "DEFENSIVE_SLEEVE_HEAVY": {
            "NORMAL_RISK_ON": v04_router_weight(0.50, 0.00, 0.20, 0.30),
            "REDUCED_EXPOSURE": v04_router_weight(0.20, 0.20, 0.00, 0.60),
            "DEFENSIVE_CASH": v04_router_weight(0.00, 0.00, 0.00, 1.00),
            "NO_NEW_ENTRIES": v04_router_weight(0.00, 0.00, 0.00, 1.00),
        },
        "LOW_VOL_SECTOR_ASSIST": {
            "NORMAL_RISK_ON": v04_router_weight(0.60, 0.00, 0.30, 0.10),
            "REDUCED_EXPOSURE": v04_router_weight(0.30, 0.20, 0.30, 0.20),
            "DEFENSIVE_CASH": v04_router_weight(0.00, 0.00, 0.20, 0.80),
            "NO_NEW_ENTRIES": v04_router_weight(0.00, 0.00, 0.00, 1.00),
        },
        "OLD_POOL_A_ONLY_BENCHMARK": old_only,
        "DEFENSIVE_SLEEVE_BENCHMARK": sleeve_only,
        "STATIC_50_OLD_POOL_A_50_DEFENSIVE": old_defensive,
        "STATIC_50_OLD_POOL_A_50_POOLB": old_poolb,
    }


def v04_router_allocation_table(
    tables: dict[str, dict[str, dict[str, float]]]
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for variant, state_table in tables.items():
        for state, weights in state_table.items():
            rows.append(
                {
                    "variant": variant,
                    "state": state,
                    "old_pool_a_weight": weights.get("OLD_POOL_A_CHAMPION_ONLY", 0.0),
                    "pool_b_weight": weights.get("POOL_B_RECOVERY_ONLY", 0.0),
                    "low_vol_sector_weight": weights.get("LOW_VOL_SECTOR_ONLY", 0.0),
                    "defensive_sleeve_weight": weights.get("DEFENSIVE_SLEEVE_BUY_HOLD", 0.0),
                    "cash_weight": weights.get("cash", 0.0),
                }
            )
    return pd.DataFrame(rows)


def v04_router_curve_from_table(
    returns: pd.DataFrame,
    applied_state: pd.Series,
    table: dict[str, dict[str, float]],
) -> pd.Series:
    daily_returns: list[float] = []
    for date, state in applied_state.items():
        weights = table.get(str(state), table["NORMAL_RISK_ON"])
        daily_return = sum(weights.get(component, 0.0) * returns.loc[date, component] for component in V04_ROUTER_COMPONENTS)
        daily_returns.append(float(daily_return))
    return curve_from_weighted_returns(pd.Series(daily_returns, index=returns.index))


def build_v04_router_sweep(components: pd.DataFrame, states: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    returns = components.pct_change().fillna(0.0)
    _, applied_state = build_applied_state_series(states, components.index)
    tables = v04_router_sweep_weight_tables()

    sweep_curves = pd.DataFrame(index=components.index)
    for variant, table in tables.items():
        if variant == "OLD_POOL_A_ONLY_BENCHMARK":
            sweep_curves[variant] = normalize_curve(components["OLD_POOL_A_CHAMPION_ONLY"])
        elif variant == "DEFENSIVE_SLEEVE_BENCHMARK":
            sweep_curves[variant] = normalize_curve(components["DEFENSIVE_SLEEVE_BUY_HOLD"])
        elif variant == "STATIC_50_OLD_POOL_A_50_DEFENSIVE":
            sweep_curves[variant] = curve_from_weighted_returns(
                0.50 * returns["OLD_POOL_A_CHAMPION_ONLY"] + 0.50 * returns["DEFENSIVE_SLEEVE_BUY_HOLD"]
            )
        elif variant == "STATIC_50_OLD_POOL_A_50_POOLB":
            sweep_curves[variant] = curve_from_weighted_returns(
                0.50 * returns["OLD_POOL_A_CHAMPION_ONLY"] + 0.50 * returns["POOL_B_RECOVERY_ONLY"]
            )
        else:
            sweep_curves[variant] = v04_router_curve_from_table(returns, applied_state, table)

    benchmark_curves = pd.DataFrame(index=components.index)
    benchmark_curves["NIFTY_BUY_HOLD"] = normalize_curve(components["NIFTY_BUY_HOLD"])
    benchmark_curves["GOLD_BUY_HOLD"] = normalize_curve(components["GOLD_BUY_HOLD"])
    benchmark_curves["DEFENSIVE_SLEEVE_BUY_HOLD"] = normalize_curve(components["DEFENSIVE_SLEEVE_BUY_HOLD"])
    benchmark_curves["OLD_POOL_A_CHAMPION_ONLY"] = normalize_curve(components["OLD_POOL_A_CHAMPION_ONLY"])
    comparison_curves = pd.concat([sweep_curves, benchmark_curves], axis=1).dropna(how="all")
    yearly = yearly_returns_from_curves(comparison_curves).set_index("year")

    nifty_total = total_return_pct(benchmark_curves["NIFTY_BUY_HOLD"])
    gold_total = total_return_pct(benchmark_curves["GOLD_BUY_HOLD"])
    sleeve_total = total_return_pct(benchmark_curves["DEFENSIVE_SLEEVE_BUY_HOLD"])
    old_total = total_return_pct(benchmark_curves["OLD_POOL_A_CHAMPION_ONLY"])
    nifty_dd = float(drawdown_from_curve(benchmark_curves["NIFTY_BUY_HOLD"].dropna()).min())
    old_dd = float(drawdown_from_curve(benchmark_curves["OLD_POOL_A_CHAMPION_ONLY"].dropna()).min())

    rows: list[dict[str, Any]] = []
    for variant in sweep_curves.columns:
        curve = sweep_curves[variant].dropna()
        if curve.empty:
            continue
        total_return = total_return_pct(curve)
        years = annualized_years(curve.index)
        cagr = ((curve.iloc[-1] / curve.iloc[0]) ** (1.0 / years) - 1.0) * 100.0 if years > 0 else np.nan
        drawdown = drawdown_from_curve(curve)
        max_dd = float(drawdown.min())
        year_values = yearly[variant].dropna() if variant in yearly.columns else pd.Series(dtype=float)
        rows.append(
            {
                "variant": variant,
                "total_return_pct": round(float(total_return), 2),
                "cagr_pct": round(float(cagr), 2) if not pd.isna(cagr) else np.nan,
                "max_drawdown_pct": round(max_dd, 2),
                "return_drawdown_score": round(float(total_return) / abs(max_dd), 3) if max_dd < 0 else np.nan,
                "return_2022_pct": round(float(yearly.loc[2022, variant]), 2) if 2022 in yearly.index else np.nan,
                "return_2023_pct": round(float(yearly.loc[2023, variant]), 2) if 2023 in yearly.index else np.nan,
                "return_2024_pct": round(float(yearly.loc[2024, variant]), 2) if 2024 in yearly.index else np.nan,
                "return_2025_pct": round(float(yearly.loc[2025, variant]), 2) if 2025 in yearly.index else np.nan,
                "worst_year_pct": round(float(year_values.min()), 2) if not year_values.empty else np.nan,
                "best_year_pct": round(float(year_values.max()), 2) if not year_values.empty else np.nan,
                "years_beating_nifty": count_years_beating(yearly, variant, "NIFTY_BUY_HOLD"),
                "years_beating_gold": count_years_beating(yearly, variant, "GOLD_BUY_HOLD"),
                "years_beating_defensive_sleeve": count_years_beating(yearly, variant, "DEFENSIVE_SLEEVE_BUY_HOLD"),
                "years_beating_old_pool_a": count_years_beating(yearly, variant, "OLD_POOL_A_CHAMPION_ONLY"),
                "excess_return_vs_nifty_pct": round(float(total_return - nifty_total), 2),
                "excess_return_vs_gold_pct": round(float(total_return - gold_total), 2),
                "excess_return_vs_defensive_sleeve_pct": round(float(total_return - sleeve_total), 2),
                "excess_return_vs_old_pool_a_pct": round(float(total_return - old_total), 2),
                "excess_drawdown_improvement_vs_old_pool_a_pct": round(float(max_dd - old_dd), 2),
                "beats_old_pool_a_return_with_lower_drawdown": bool(total_return > old_total and max_dd > old_dd),
                "beats_nifty_return_with_lower_drawdown": bool(total_return > nifty_total and max_dd > nifty_dd),
            }
        )
    return pd.DataFrame(rows), v04_router_allocation_table(tables)


def load_strategy_health_snapshot() -> pd.DataFrame:
    df = read_csv_safe(STRATEGY_HEALTH_SNAPSHOT)
    required = {"engine_name", "health_status", "router_permission", "reason_codes"}
    if df.empty or not required.issubset(df.columns):
        raise ValueError(
            "Cannot build v0.5: strategy health snapshot is missing or invalid. "
            "Run research/strategy_health_monitor.py first."
        )
    return df.copy()


def health_lookup(snapshot: pd.DataFrame) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for _, row in snapshot.iterrows():
        engine = str(row.get("engine_name", ""))
        out[engine] = {
            "health_status": str(row.get("health_status", "RESEARCH_ONLY")),
            "router_permission": str(row.get("router_permission", "reports_only")),
            "reason_codes": str(row.get("reason_codes", "")),
        }
    return out


def engine_for_component(component: str) -> str:
    mapping = {
        "OLD_POOL_A_CHAMPION_ONLY": "OLD_POOL_A_CHAMPION",
        "POOL_B_RECOVERY_ONLY": "POOL_B_RECOVERY",
        "LOW_VOL_SECTOR_ONLY": "LOW_VOL_SECTOR_ROTATION",
        "DEFENSIVE_SLEEVE_BUY_HOLD": "DEFENSIVE_SLEEVE",
    }
    return mapping.get(component, component)


def allocation_cap_for_health(status: str, desired_weight: float) -> float:
    status = str(status)
    if status == "ACTIVE":
        return desired_weight
    if status == "REDUCED":
        return min(desired_weight, 0.50 * desired_weight)
    if status == "WATCH":
        return min(desired_weight, 0.05)
    return 0.0


def apply_health_gating_to_weights(
    desired: dict[str, float],
    health: dict[str, dict[str, str]],
) -> tuple[dict[str, float], dict[str, float]]:
    actual: dict[str, float] = {}
    removed: dict[str, float] = {}
    for component in V04_ROUTER_COMPONENTS:
        desired_weight = float(desired.get(component, 0.0))
        engine = engine_for_component(component)
        status = health.get(engine, {}).get("health_status", "RESEARCH_ONLY")
        allowed = allocation_cap_for_health(status, desired_weight)
        actual[component] = allowed
        removed[component] = max(desired_weight - allowed, 0.0)

    actual["cash"] = float(desired.get("cash", 0.0))
    removed_total = sum(removed.values())
    sleeve_status = health.get("DEFENSIVE_SLEEVE", {}).get("health_status", "RESEARCH_ONLY")
    if sleeve_status in {"ACTIVE", "REDUCED"}:
        actual["DEFENSIVE_SLEEVE_BUY_HOLD"] = actual.get("DEFENSIVE_SLEEVE_BUY_HOLD", 0.0) + removed_total
        reallocated = removed_total
    else:
        actual["cash"] = actual.get("cash", 0.0) + removed_total
        reallocated = 0.0

    total = sum(actual.get(component, 0.0) for component in V04_ROUTER_COMPONENTS) + actual.get("cash", 0.0)
    if total > 0:
        for component in V04_ROUTER_COMPONENTS + ["cash"]:
            actual[component] = actual.get(component, 0.0) / total
    removed["reallocated_to_defensive_sleeve"] = reallocated
    return actual, removed


REALLOCATION_POLICIES = [
    "REALLOCATE_TO_DEFENSIVE_SLEEVE",
    "REALLOCATE_TO_OLD_POOL_A_WHEN_RISK_ON",
    "REALLOCATE_TO_TRUE_CASH",
    "SPLIT_50_OLD_POOL_A_50_DEFENSIVE",
    "VOLATILITY_AWARE_REALLOCATION",
]


def allowed_components_from_health(
    desired: dict[str, float],
    health: dict[str, dict[str, str]],
) -> tuple[dict[str, float], dict[str, float]]:
    actual: dict[str, float] = {}
    removed: dict[str, float] = {}
    for component in V04_ROUTER_COMPONENTS:
        desired_weight = float(desired.get(component, 0.0))
        engine = engine_for_component(component)
        status = health.get(engine, {}).get("health_status", "RESEARCH_ONLY")
        allowed = allocation_cap_for_health(status, desired_weight)
        actual[component] = allowed
        removed[component] = max(desired_weight - allowed, 0.0)
    actual["cash"] = float(desired.get("cash", 0.0))
    return actual, removed


def component_can_receive(component: str, health: dict[str, dict[str, str]]) -> bool:
    engine = engine_for_component(component)
    status = health.get(engine, {}).get("health_status", "RESEARCH_ONLY")
    return status in {"ACTIVE", "REDUCED"}


def add_reallocation(
    actual: dict[str, float],
    component: str,
    amount: float,
    health: dict[str, dict[str, str]],
) -> float:
    if amount <= 0:
        return 0.0
    if component == "cash" or component_can_receive(component, health):
        actual[component] = actual.get(component, 0.0) + amount
        return amount
    actual["cash"] = actual.get("cash", 0.0) + amount
    return 0.0


def reallocate_removed_weight(
    actual: dict[str, float],
    removed_total: float,
    state: str,
    policy: str,
    health: dict[str, dict[str, str]],
) -> dict[str, float]:
    destinations: dict[str, float]
    if policy == "REALLOCATE_TO_TRUE_CASH":
        destinations = {"cash": removed_total}
    elif policy == "REALLOCATE_TO_OLD_POOL_A_WHEN_RISK_ON":
        if state in {"NORMAL_RISK_ON", "REDUCED_EXPOSURE"}:
            destinations = {"OLD_POOL_A_CHAMPION_ONLY": removed_total}
        else:
            destinations = {"DEFENSIVE_SLEEVE_BUY_HOLD": removed_total}
    elif policy == "SPLIT_50_OLD_POOL_A_50_DEFENSIVE":
        destinations = {
            "OLD_POOL_A_CHAMPION_ONLY": 0.50 * removed_total,
            "DEFENSIVE_SLEEVE_BUY_HOLD": 0.50 * removed_total,
        }
    elif policy == "VOLATILITY_AWARE_REALLOCATION":
        if state == "NORMAL_RISK_ON":
            destinations = {"OLD_POOL_A_CHAMPION_ONLY": removed_total}
        elif state == "REDUCED_EXPOSURE":
            destinations = {
                "OLD_POOL_A_CHAMPION_ONLY": 0.50 * removed_total,
                "DEFENSIVE_SLEEVE_BUY_HOLD": 0.50 * removed_total,
            }
        elif state == "DEFENSIVE_CASH":
            destinations = {"DEFENSIVE_SLEEVE_BUY_HOLD": removed_total}
        else:
            destinations = {"cash": removed_total}
    elif policy == "STATE_AWARE_V0_6_REALLOCATION":
        if state == "NORMAL_RISK_ON":
            destinations = {
                "OLD_POOL_A_CHAMPION_ONLY": 0.70 * removed_total,
                "DEFENSIVE_SLEEVE_BUY_HOLD": 0.30 * removed_total,
            }
        elif state == "REDUCED_EXPOSURE":
            destinations = {
                "OLD_POOL_A_CHAMPION_ONLY": 0.50 * removed_total,
                "DEFENSIVE_SLEEVE_BUY_HOLD": 0.50 * removed_total,
            }
        else:
            destinations = {"DEFENSIVE_SLEEVE_BUY_HOLD": removed_total}
    else:
        destinations = {"DEFENSIVE_SLEEVE_BUY_HOLD": removed_total}

    actual_destinations = {component: 0.0 for component in V04_ROUTER_COMPONENTS + ["cash"]}
    for component, amount in destinations.items():
        accepted = add_reallocation(actual, component, amount, health)
        actual_destinations[component] = actual_destinations.get(component, 0.0) + accepted
        if component != "cash" and accepted < amount:
            actual_destinations["cash"] = actual_destinations.get("cash", 0.0) + (amount - accepted)
    return actual_destinations


def apply_health_gating_to_weights_with_policy(
    desired: dict[str, float],
    health: dict[str, dict[str, str]],
    state: str,
    policy: str,
) -> tuple[dict[str, float], dict[str, float], dict[str, float]]:
    actual, removed = allowed_components_from_health(desired, health)
    removed_total = sum(removed.values())
    destinations = reallocate_removed_weight(actual, removed_total, state, policy, health)
    total = sum(actual.get(component, 0.0) for component in V04_ROUTER_COMPONENTS) + actual.get("cash", 0.0)
    if total > 0:
        for component in V04_ROUTER_COMPONENTS + ["cash"]:
            actual[component] = actual.get(component, 0.0) / total
    return actual, removed, destinations


def build_reallocation_policy_curves(
    components: pd.DataFrame,
    states: pd.DataFrame,
    health_snapshot: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    returns = components.pct_change().fillna(0.0)
    _state_series, applied_state = build_applied_state_series(states, components.index)
    health = health_lookup(health_snapshot)
    curves = pd.DataFrame(index=components.index)
    allocation_rows: list[dict[str, Any]] = []

    for policy in REALLOCATION_POLICIES:
        policy_returns: list[float] = []
        for date, state in applied_state.items():
            desired = state_weights_v04(str(state))
            actual, removed, destinations = apply_health_gating_to_weights_with_policy(
                desired=desired,
                health=health,
                state=str(state),
                policy=policy,
            )
            daily_return = sum(
                actual.get(component, 0.0) * returns.loc[date, component]
                for component in V04_ROUTER_COMPONENTS
            )
            policy_returns.append(float(daily_return))
            allocation_rows.append(
                {
                    "Date": date,
                    "policy": policy,
                    "applied_state": str(state),
                    "old_pool_a_weight": actual.get("OLD_POOL_A_CHAMPION_ONLY", 0.0),
                    "pool_b_weight": actual.get("POOL_B_RECOVERY_ONLY", 0.0),
                    "low_vol_sector_weight": actual.get("LOW_VOL_SECTOR_ONLY", 0.0),
                    "defensive_sleeve_weight": actual.get("DEFENSIVE_SLEEVE_BUY_HOLD", 0.0),
                    "cash_weight": actual.get("cash", 0.0),
                    "removed_total": sum(removed.values()),
                    "removed_low_vol_sector": removed.get("LOW_VOL_SECTOR_ONLY", 0.0),
                    "removed_pool_b": removed.get("POOL_B_RECOVERY_ONLY", 0.0),
                    "reallocated_to_old_pool_a": destinations.get("OLD_POOL_A_CHAMPION_ONLY", 0.0),
                    "reallocated_to_defensive_sleeve": destinations.get("DEFENSIVE_SLEEVE_BUY_HOLD", 0.0),
                    "reallocated_to_cash": destinations.get("cash", 0.0),
                }
            )
        curves[policy] = curve_from_weighted_returns(pd.Series(policy_returns, index=components.index))
    allocation = pd.DataFrame(allocation_rows)
    return curves, allocation


def build_reallocation_policy_sweep(
    policy_curves: pd.DataFrame,
    comparison_curves: pd.DataFrame,
) -> pd.DataFrame:
    curves = pd.concat([policy_curves, comparison_curves], axis=1).dropna(how="all")
    yearly = yearly_returns_from_curves(curves).set_index("year")
    v04_total = total_return_pct(curves["FULL_SYSTEM_V0_4_ROUTER"]) if "FULL_SYSTEM_V0_4_ROUTER" in curves.columns else np.nan
    old_total = total_return_pct(curves["OLD_POOL_A_CHAMPION_ONLY"]) if "OLD_POOL_A_CHAMPION_ONLY" in curves.columns else np.nan
    sleeve_total = total_return_pct(curves["DEFENSIVE_SLEEVE_ONLY"]) if "DEFENSIVE_SLEEVE_ONLY" in curves.columns else np.nan
    rows: list[dict[str, Any]] = []
    for policy in policy_curves.columns:
        curve = pd.to_numeric(policy_curves[policy], errors="coerce").dropna()
        if curve.empty:
            continue
        total = total_return_pct(curve)
        cagr = cagr_from_series(curve)
        dd = drawdown_from_curve(curve)
        max_dd = float(dd.min()) if not dd.empty else np.nan
        yr = yearly[policy].dropna() if policy in yearly.columns else pd.Series(dtype=float)
        rows.append(
            {
                "policy": policy,
                "total_return_pct": round(total, 2),
                "cagr_pct": round(cagr, 2) if not pd.isna(cagr) else np.nan,
                "max_drawdown_pct": round(max_dd, 2),
                "return_drawdown_score": round(total / abs(max_dd), 3) if max_dd < 0 else np.nan,
                "return_2022_pct": round(float(yr.get(2022, np.nan)), 2) if not pd.isna(yr.get(2022, np.nan)) else np.nan,
                "return_2023_pct": round(float(yr.get(2023, np.nan)), 2) if not pd.isna(yr.get(2023, np.nan)) else np.nan,
                "return_2024_pct": round(float(yr.get(2024, np.nan)), 2) if not pd.isna(yr.get(2024, np.nan)) else np.nan,
                "return_2025_pct": round(float(yr.get(2025, np.nan)), 2) if not pd.isna(yr.get(2025, np.nan)) else np.nan,
                "worst_year_pct": round(float(yr.min()), 2) if not yr.empty else np.nan,
                "best_year_pct": round(float(yr.max()), 2) if not yr.empty else np.nan,
                "excess_return_vs_v0_4_pct": round(total - v04_total, 2) if not pd.isna(v04_total) else np.nan,
                "excess_return_vs_old_pool_a_pct": round(total - old_total, 2) if not pd.isna(old_total) else np.nan,
                "excess_return_vs_defensive_sleeve_pct": round(total - sleeve_total, 2) if not pd.isna(sleeve_total) else np.nan,
            }
        )
    return pd.DataFrame(rows)


def build_v05_failure_analysis(
    curves: pd.DataFrame,
    allocation: pd.DataFrame,
    components: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    yearly = yearly_returns_from_curves(curves).set_index("year")
    v04_dd = drawdown_from_curve(curves["FULL_SYSTEM_V0_4_ROUTER"]) if "FULL_SYSTEM_V0_4_ROUTER" in curves.columns else pd.Series(dtype=float)
    v05_dd = drawdown_from_curve(curves["FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER"]) if "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER" in curves.columns else pd.Series(dtype=float)
    rows: list[dict[str, Any]] = []
    for year, block in allocation.groupby(allocation.index.year):
        v04_return = yearly.loc[year, "FULL_SYSTEM_V0_4_ROUTER"] if year in yearly.index and "FULL_SYSTEM_V0_4_ROUTER" in yearly.columns else np.nan
        v05_return = yearly.loc[year, "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER"] if year in yearly.index and "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER" in yearly.columns else np.nan
        alloc_diff = {
            "old_pool_a": float((block["old_pool_a_weight"] - block["desired_old_pool_a_weight"]).mean() * 100.0),
            "pool_b": float((block["pool_b_weight"] - block["desired_pool_b_weight"]).mean() * 100.0),
            "low_vol_sector": float((block["low_vol_sector_weight"] - block["desired_low_vol_sector_weight"]).mean() * 100.0),
            "defensive_sleeve": float((block["defensive_sleeve_weight"] - block["desired_defensive_sleeve_weight"]).mean() * 100.0),
        }
        biggest_changed = max(alloc_diff, key=lambda key: abs(alloc_diff[key]))
        comp_returns = components.pct_change().fillna(0.0).reindex(block.index)
        sleeve_contribution_delta = float(
            ((block["defensive_sleeve_weight"] - block["desired_defensive_sleeve_weight"]) * comp_returns["DEFENSIVE_SLEEVE_BUY_HOLD"]).sum() * 100.0
        )
        old_contribution_delta = float(
            ((block["old_pool_a_weight"] - block["desired_old_pool_a_weight"]) * comp_returns["OLD_POOL_A_CHAMPION_ONLY"]).sum() * 100.0
        )
        pool_b_contribution_delta = float(
            ((block["pool_b_weight"] - block["desired_pool_b_weight"]) * comp_returns["POOL_B_RECOVERY_ONLY"]).sum() * 100.0
        )
        low_vol_contribution_delta = float(
            ((block["low_vol_sector_weight"] - block["desired_low_vol_sector_weight"]) * comp_returns["LOW_VOL_SECTOR_ONLY"]).sum() * 100.0
        )
        rows.append(
            {
                "year": int(year),
                "v0_4_return_pct": round(float(v04_return), 2) if not pd.isna(v04_return) else np.nan,
                "v0_5_return_pct": round(float(v05_return), 2) if not pd.isna(v05_return) else np.nan,
                "return_diff_v05_minus_v04_pct": round(float(v05_return - v04_return), 2) if not pd.isna(v04_return) and not pd.isna(v05_return) else np.nan,
                "v0_4_max_drawdown_pct": round(float(v04_dd[v04_dd.index.year == year].min()), 2) if not v04_dd.empty else np.nan,
                "v0_5_max_drawdown_pct": round(float(v05_dd[v05_dd.index.year == year].min()), 2) if not v05_dd.empty else np.nan,
                "drawdown_diff_v05_minus_v04_pct": round(float(v05_dd[v05_dd.index.year == year].min() - v04_dd[v04_dd.index.year == year].min()), 2) if not v04_dd.empty and not v05_dd.empty else np.nan,
                "old_pool_a_allocation_diff_avg_pct": round(alloc_diff["old_pool_a"], 2),
                "pool_b_allocation_diff_avg_pct": round(alloc_diff["pool_b"], 2),
                "low_vol_sector_allocation_diff_avg_pct": round(alloc_diff["low_vol_sector"], 2),
                "defensive_sleeve_allocation_diff_avg_pct": round(alloc_diff["defensive_sleeve"], 2),
                "largest_allocation_change": biggest_changed,
                "sleeve_contribution_delta_pct": round(sleeve_contribution_delta, 2),
                "old_pool_a_contribution_delta_pct": round(old_contribution_delta, 2),
                "pool_b_contribution_delta_pct": round(pool_b_contribution_delta, 2),
                "low_vol_sector_contribution_delta_pct": round(low_vol_contribution_delta, 2),
            }
        )

    state_rows: list[dict[str, Any]] = []
    for state, block in allocation.groupby("applied_state"):
        comp_returns = components.pct_change().fillna(0.0).reindex(block.index)
        v04_contrib = {
            "old_pool_a": float((block["desired_old_pool_a_weight"] * comp_returns["OLD_POOL_A_CHAMPION_ONLY"]).sum() * 100.0),
            "pool_b": float((block["desired_pool_b_weight"] * comp_returns["POOL_B_RECOVERY_ONLY"]).sum() * 100.0),
            "low_vol_sector": float((block["desired_low_vol_sector_weight"] * comp_returns["LOW_VOL_SECTOR_ONLY"]).sum() * 100.0),
            "defensive_sleeve": float((block["desired_defensive_sleeve_weight"] * comp_returns["DEFENSIVE_SLEEVE_BUY_HOLD"]).sum() * 100.0),
        }
        v05_contrib = {
            "old_pool_a": float((block["old_pool_a_weight"] * comp_returns["OLD_POOL_A_CHAMPION_ONLY"]).sum() * 100.0),
            "pool_b": float((block["pool_b_weight"] * comp_returns["POOL_B_RECOVERY_ONLY"]).sum() * 100.0),
            "low_vol_sector": float((block["low_vol_sector_weight"] * comp_returns["LOW_VOL_SECTOR_ONLY"]).sum() * 100.0),
            "defensive_sleeve": float((block["defensive_sleeve_weight"] * comp_returns["DEFENSIVE_SLEEVE_BUY_HOLD"]).sum() * 100.0),
        }
        state_rows.append(
            {
                "state": state,
                "days": int(len(block)),
                "v04_old_pool_a_weight_pct": round(float(block["desired_old_pool_a_weight"].mean() * 100.0), 2),
                "v05_old_pool_a_weight_pct": round(float(block["old_pool_a_weight"].mean() * 100.0), 2),
                "v04_pool_b_weight_pct": round(float(block["desired_pool_b_weight"].mean() * 100.0), 2),
                "v05_pool_b_weight_pct": round(float(block["pool_b_weight"].mean() * 100.0), 2),
                "v04_low_vol_sector_weight_pct": round(float(block["desired_low_vol_sector_weight"].mean() * 100.0), 2),
                "v05_low_vol_sector_weight_pct": round(float(block["low_vol_sector_weight"].mean() * 100.0), 2),
                "v04_defensive_sleeve_weight_pct": round(float(block["desired_defensive_sleeve_weight"].mean() * 100.0), 2),
                "v05_defensive_sleeve_weight_pct": round(float(block["defensive_sleeve_weight"].mean() * 100.0), 2),
                "removed_allocation_pct": round(float(block["reallocated_to_defensive_sleeve"].mean() * 100.0), 2),
                "destination_of_removed_allocation": "DEFENSIVE_SLEEVE",
                "v04_contribution_pct": round(sum(v04_contrib.values()), 2),
                "v05_contribution_pct": round(sum(v05_contrib.values()), 2),
                "contribution_diff_v05_minus_v04_pct": round(sum(v05_contrib.values()) - sum(v04_contrib.values()), 2),
                "defensive_sleeve_contribution_diff_pct": round(v05_contrib["defensive_sleeve"] - v04_contrib["defensive_sleeve"], 2),
            }
        )
    return pd.DataFrame(rows), pd.DataFrame(state_rows)


def build_v05_router_curves(
    components: pd.DataFrame,
    states: pd.DataFrame,
    health_snapshot: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, pd.Series]]:
    returns = components.pct_change().fillna(0.0)
    state_series, applied_state = build_applied_state_series(states, components.index)
    health = health_lookup(health_snapshot)

    allocation_rows: list[dict[str, Any]] = []
    router_ret: list[float] = []
    desired_weight_sums = {component: 0.0 for component in V04_ROUTER_COMPONENTS}
    actual_weight_sums = {component: 0.0 for component in V04_ROUTER_COMPONENTS}
    removed_weight_sums = {component: 0.0 for component in V04_ROUTER_COMPONENTS}

    for date, state in applied_state.items():
        desired = state_weights_v04(str(state))
        actual, removed = apply_health_gating_to_weights(desired, health)
        daily_return = sum(
            actual.get(component, 0.0) * returns.loc[date, component]
            for component in V04_ROUTER_COMPONENTS
        )
        router_ret.append(float(daily_return))
        for component in V04_ROUTER_COMPONENTS:
            desired_weight_sums[component] += float(desired.get(component, 0.0))
            actual_weight_sums[component] += float(actual.get(component, 0.0))
            removed_weight_sums[component] += float(removed.get(component, 0.0))
        allocation_rows.append(
            {
                "Date": date,
                "state": str(state_series.loc[date]),
                "applied_state": str(state),
                "desired_old_pool_a_weight": desired["OLD_POOL_A_CHAMPION_ONLY"],
                "desired_pool_b_weight": desired["POOL_B_RECOVERY_ONLY"],
                "desired_low_vol_sector_weight": desired["LOW_VOL_SECTOR_ONLY"],
                "desired_defensive_sleeve_weight": desired["DEFENSIVE_SLEEVE_BUY_HOLD"],
                "old_pool_a_weight": actual["OLD_POOL_A_CHAMPION_ONLY"],
                "pool_b_weight": actual["POOL_B_RECOVERY_ONLY"],
                "low_vol_sector_weight": actual["LOW_VOL_SECTOR_ONLY"],
                "defensive_sleeve_weight": actual["DEFENSIVE_SLEEVE_BUY_HOLD"],
                "cash_weight": actual["cash"],
                "reallocated_to_defensive_sleeve": removed["reallocated_to_defensive_sleeve"],
                "exposure_pct": (1.0 - actual["cash"]) * 100.0,
            }
        )

    output = pd.DataFrame(index=components.index)
    output["NIFTY_BUY_HOLD"] = normalize_curve(components["NIFTY_BUY_HOLD"])
    output["GOLD_BUY_HOLD"] = normalize_curve(components["GOLD_BUY_HOLD"])
    output["DEFENSIVE_SLEEVE_ONLY"] = normalize_curve(components["DEFENSIVE_SLEEVE_BUY_HOLD"])
    output["OLD_POOL_A_CHAMPION_ONLY"] = normalize_curve(components["OLD_POOL_A_CHAMPION_ONLY"])
    output["POOL_B_RECOVERY_ONLY"] = normalize_curve(components["POOL_B_RECOVERY_ONLY"])
    output["LOW_VOL_SECTOR_ONLY"] = normalize_curve(components["LOW_VOL_SECTOR_ONLY"])
    output["STATIC_50_OLD_POOL_A_50_DEFENSIVE"] = curve_from_weighted_returns(
        0.50 * returns["OLD_POOL_A_CHAMPION_ONLY"]
        + 0.50 * returns["DEFENSIVE_SLEEVE_BUY_HOLD"]
    )
    output["FULL_SYSTEM_V0_4_ROUTER"] = build_v04_router_curves(components, states)[0]["FULL_SYSTEM_V0_4_ROUTER"]
    output["FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER"] = curve_from_weighted_returns(
        pd.Series(router_ret, index=components.index)
    )

    allocation = pd.DataFrame(allocation_rows).set_index("Date")
    days = max(len(allocation), 1)
    audit_rows: list[dict[str, Any]] = []
    for component in V04_ROUTER_COMPONENTS:
        engine = engine_for_component(component)
        info = health.get(engine, {})
        desired_avg = desired_weight_sums[component] / days
        actual_avg = actual_weight_sums[component] / days
        removed_avg = removed_weight_sums[component] / days
        audit_rows.append(
            {
                "engine": engine,
                "component": component,
                "health_status": info.get("health_status", "RESEARCH_ONLY"),
                "router_permission": info.get("router_permission", "reports_only"),
                "desired_allocation_avg": round(desired_avg * 100.0, 2),
                "actual_allocation_avg": round(actual_avg * 100.0, 2),
                "capped_or_excluded": bool(removed_avg > 0.000001),
                "reallocated_to": "DEFENSIVE_SLEEVE" if removed_avg > 0.000001 else "",
                "reason_codes": info.get("reason_codes", ""),
            }
        )
    for _, row in health_snapshot.iterrows():
        engine = str(row.get("engine_name", ""))
        if engine in {item["engine"] for item in audit_rows}:
            continue
        audit_rows.append(
            {
                "engine": engine,
                "component": "",
                "health_status": str(row.get("health_status", "RESEARCH_ONLY")),
                "router_permission": str(row.get("router_permission", "reports_only")),
                "desired_allocation_avg": 0.0,
                "actual_allocation_avg": 0.0,
                "capped_or_excluded": False,
                "reallocated_to": "",
                "reason_codes": str(row.get("reason_codes", "")),
            }
        )

    exposure_map = {col: pd.Series(100.0, index=output.index) for col in output.columns}
    exposure_map["FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER"] = allocation["exposure_pct"].reindex(output.index).ffill()
    audit = pd.DataFrame(audit_rows)
    return output.dropna(how="all"), allocation, audit, exposure_map


def build_v05_summary(curves: pd.DataFrame, exposure_map: dict[str, pd.Series]) -> pd.DataFrame:
    summary_curves = curves.rename(columns={"DEFENSIVE_SLEEVE_ONLY": "DEFENSIVE_SLEEVE_BUY_HOLD"})
    summary_exposure_map = {
        ("DEFENSIVE_SLEEVE_BUY_HOLD" if key == "DEFENSIVE_SLEEVE_ONLY" else key): value
        for key, value in exposure_map.items()
    }
    base = build_v03_summary(summary_curves, summary_exposure_map)
    if base.empty:
        return base
    base["variant"] = base["variant"].replace({"DEFENSIVE_SLEEVE_BUY_HOLD": "DEFENSIVE_SLEEVE_ONLY"})
    old_curve = curves["OLD_POOL_A_CHAMPION_ONLY"] if "OLD_POOL_A_CHAMPION_ONLY" in curves.columns else pd.Series(dtype=float)
    yearly = yearly_returns_from_curves(curves).set_index("year") if not curves.empty else pd.DataFrame()
    old_total_cache: dict[str, float] = {}
    old_dd_cache: dict[str, float] = {}
    years_beating_old: list[int] = []
    excess_old: list[float] = []
    dd_improvement_old: list[float] = []
    for _, row in base.iterrows():
        variant = str(row["variant"])
        curve = pd.to_numeric(curves.get(variant, pd.Series(dtype=float)), errors="coerce").dropna()
        if curve.empty or old_curve.empty:
            years_beating_old.append(0)
            excess_old.append(np.nan)
            dd_improvement_old.append(np.nan)
            continue
        aligned = pd.concat([curve.rename("variant"), old_curve.rename("old")], axis=1).dropna()
        if len(aligned) < 2:
            years_beating_old.append(0)
            excess_old.append(np.nan)
            dd_improvement_old.append(np.nan)
            continue
        old_total = old_total_cache.get(variant)
        if old_total is None:
            old_total = total_return_pct(aligned["old"])
            old_total_cache[variant] = old_total
        variant_total = total_return_pct(aligned["variant"])
        old_dd = old_dd_cache.get(variant)
        if old_dd is None:
            old_dd = float(drawdown_from_curve(aligned["old"]).min())
            old_dd_cache[variant] = old_dd
        variant_dd = float(drawdown_from_curve(aligned["variant"]).min())
        if variant == "OLD_POOL_A_CHAMPION_ONLY":
            years_beating_old.append(0)
        else:
            yr = yearly[[variant, "OLD_POOL_A_CHAMPION_ONLY"]].dropna() if variant in yearly.columns and "OLD_POOL_A_CHAMPION_ONLY" in yearly.columns else pd.DataFrame()
            years_beating_old.append(int((yr[variant] > yr["OLD_POOL_A_CHAMPION_ONLY"]).sum()) if not yr.empty else 0)
        excess_old.append(round(float(variant_total - old_total), 2) if variant_total is not None and old_total is not None else np.nan)
        dd_improvement_old.append(round(float(variant_dd - old_dd), 2) if old_dd is not None else np.nan)
    base["years_beating_old_pool_a"] = years_beating_old
    base["excess_return_vs_old_pool_a_pct"] = excess_old
    base["drawdown_improvement_vs_old_pool_a_pct"] = dd_improvement_old
    return base


def build_v06_router_curves(
    components: pd.DataFrame,
    states: pd.DataFrame,
    health_snapshot: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, pd.Series]]:
    returns = components.pct_change().fillna(0.0)
    state_series, applied_state = build_applied_state_series(states, components.index)
    health = health_lookup(health_snapshot)
    policy = "STATE_AWARE_V0_6_REALLOCATION"

    allocation_rows: list[dict[str, Any]] = []
    router_returns: list[float] = []
    desired_weight_sums = {component: 0.0 for component in V04_ROUTER_COMPONENTS}
    actual_weight_sums = {component: 0.0 for component in V04_ROUTER_COMPONENTS}
    removed_weight_sums = {component: 0.0 for component in V04_ROUTER_COMPONENTS}
    reallocated_old_sum = {component: 0.0 for component in V04_ROUTER_COMPONENTS}
    reallocated_def_sum = {component: 0.0 for component in V04_ROUTER_COMPONENTS}

    for date, state in applied_state.items():
        desired = state_weights_v04(str(state))
        actual, removed, destinations = apply_health_gating_to_weights_with_policy(
            desired=desired,
            health=health,
            state=str(state),
            policy=policy,
        )
        daily_return = sum(
            actual.get(component, 0.0) * returns.loc[date, component]
            for component in V04_ROUTER_COMPONENTS
        )
        router_returns.append(float(daily_return))
        removed_total = sum(removed.values())
        for component in V04_ROUTER_COMPONENTS:
            desired_weight_sums[component] += float(desired.get(component, 0.0))
            actual_weight_sums[component] += float(actual.get(component, 0.0))
            removed_weight_sums[component] += float(removed.get(component, 0.0))
        for component, removed_amount in removed.items():
            if removed_total > 0:
                reallocated_old_sum[component] += destinations.get("OLD_POOL_A_CHAMPION_ONLY", 0.0) * removed_amount / removed_total
                reallocated_def_sum[component] += destinations.get("DEFENSIVE_SLEEVE_BUY_HOLD", 0.0) * removed_amount / removed_total
        allocation_rows.append(
            {
                "Date": date,
                "state": str(state_series.loc[date]),
                "applied_state": str(state),
                "desired_old_pool_a_weight": desired["OLD_POOL_A_CHAMPION_ONLY"],
                "desired_pool_b_weight": desired["POOL_B_RECOVERY_ONLY"],
                "desired_low_vol_sector_weight": desired["LOW_VOL_SECTOR_ONLY"],
                "desired_defensive_sleeve_weight": desired["DEFENSIVE_SLEEVE_BUY_HOLD"],
                "old_pool_a_weight": actual["OLD_POOL_A_CHAMPION_ONLY"],
                "pool_b_weight": actual["POOL_B_RECOVERY_ONLY"],
                "low_vol_sector_weight": actual["LOW_VOL_SECTOR_ONLY"],
                "defensive_sleeve_weight": actual["DEFENSIVE_SLEEVE_BUY_HOLD"],
                "cash_weight": actual["cash"],
                "removed_total": removed_total,
                "removed_low_vol_sector": removed.get("LOW_VOL_SECTOR_ONLY", 0.0),
                "removed_pool_b": removed.get("POOL_B_RECOVERY_ONLY", 0.0),
                "reallocated_to_old_pool_a": destinations.get("OLD_POOL_A_CHAMPION_ONLY", 0.0),
                "reallocated_to_defensive_sleeve": destinations.get("DEFENSIVE_SLEEVE_BUY_HOLD", 0.0),
                "reallocated_to_cash": destinations.get("cash", 0.0),
                "exposure_pct": (1.0 - actual["cash"]) * 100.0,
            }
        )

    policy_curves, _policy_allocations = build_reallocation_policy_curves(components, states, health_snapshot)
    output = pd.DataFrame(index=components.index)
    output["NIFTY_BUY_HOLD"] = normalize_curve(components["NIFTY_BUY_HOLD"])
    output["GOLD_BUY_HOLD"] = normalize_curve(components["GOLD_BUY_HOLD"])
    output["DEFENSIVE_SLEEVE_ONLY"] = normalize_curve(components["DEFENSIVE_SLEEVE_BUY_HOLD"])
    output["OLD_POOL_A_CHAMPION_ONLY"] = normalize_curve(components["OLD_POOL_A_CHAMPION_ONLY"])
    output["POOL_B_RECOVERY_ONLY"] = normalize_curve(components["POOL_B_RECOVERY_ONLY"])
    output["LOW_VOL_SECTOR_ONLY"] = normalize_curve(components["LOW_VOL_SECTOR_ONLY"])
    output["STATIC_50_OLD_POOL_A_50_DEFENSIVE"] = curve_from_weighted_returns(
        0.50 * returns["OLD_POOL_A_CHAMPION_ONLY"]
        + 0.50 * returns["DEFENSIVE_SLEEVE_BUY_HOLD"]
    )
    output["SPLIT_50_OLD_POOL_A_50_DEFENSIVE_POLICY"] = policy_curves["SPLIT_50_OLD_POOL_A_50_DEFENSIVE"]
    output["FULL_SYSTEM_V0_4_ROUTER"] = build_v04_router_curves(components, states)[0]["FULL_SYSTEM_V0_4_ROUTER"]
    output["FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER"] = policy_curves["REALLOCATE_TO_DEFENSIVE_SLEEVE"]
    output["FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER"] = curve_from_weighted_returns(
        pd.Series(router_returns, index=components.index)
    )

    allocation = pd.DataFrame(allocation_rows).set_index("Date")
    days = max(len(allocation), 1)
    audit_rows: list[dict[str, Any]] = []
    for component in V04_ROUTER_COMPONENTS:
        engine = engine_for_component(component)
        info = health.get(engine, {})
        desired_avg = desired_weight_sums[component] / days
        actual_avg = actual_weight_sums[component] / days
        removed_avg = removed_weight_sums[component] / days
        audit_rows.append(
            {
                "engine": engine,
                "component": component,
                "health_status": info.get("health_status", "RESEARCH_ONLY"),
                "desired_allocation_avg": round(desired_avg * 100.0, 2),
                "actual_allocation_avg": round(actual_avg * 100.0, 2),
                "capped_or_excluded": bool(removed_avg > 0.000001),
                "removed_allocation_avg": round(removed_avg * 100.0, 2),
                "reallocated_to_old_pool_a_avg": round((reallocated_old_sum[component] / days) * 100.0, 2),
                "reallocated_to_defensive_avg": round((reallocated_def_sum[component] / days) * 100.0, 2),
                "reason_codes": info.get("reason_codes", ""),
            }
        )
    for _, row in health_snapshot.iterrows():
        engine = str(row.get("engine_name", ""))
        if engine in {item["engine"] for item in audit_rows}:
            continue
        audit_rows.append(
            {
                "engine": engine,
                "component": "",
                "health_status": str(row.get("health_status", "RESEARCH_ONLY")),
                "desired_allocation_avg": 0.0,
                "actual_allocation_avg": 0.0,
                "capped_or_excluded": False,
                "removed_allocation_avg": 0.0,
                "reallocated_to_old_pool_a_avg": 0.0,
                "reallocated_to_defensive_avg": 0.0,
                "reason_codes": str(row.get("reason_codes", "")),
            }
        )
    exposure_map = {col: pd.Series(100.0, index=output.index) for col in output.columns}
    exposure_map["FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER"] = allocation["exposure_pct"].reindex(output.index).ffill()
    exposure_map["FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER"] = pd.Series(100.0, index=output.index)
    audit = pd.DataFrame(audit_rows)
    return output.dropna(how="all"), allocation, audit, exposure_map


def build_v06_summary(curves: pd.DataFrame, exposure_map: dict[str, pd.Series]) -> pd.DataFrame:
    base = build_v05_summary(curves, exposure_map)
    if base.empty:
        return base
    v04_curve = curves["FULL_SYSTEM_V0_4_ROUTER"] if "FULL_SYSTEM_V0_4_ROUTER" in curves.columns else pd.Series(dtype=float)
    yearly = yearly_returns_from_curves(curves).set_index("year") if not curves.empty else pd.DataFrame()
    years_beating_v04: list[int] = []
    excess_v04: list[float] = []
    dd_improvement_v04: list[float] = []
    for _, row in base.iterrows():
        variant = str(row["variant"])
        curve = pd.to_numeric(curves.get(variant, pd.Series(dtype=float)), errors="coerce").dropna()
        if curve.empty or v04_curve.empty:
            years_beating_v04.append(0)
            excess_v04.append(np.nan)
            dd_improvement_v04.append(np.nan)
            continue
        aligned = pd.concat([curve.rename("variant"), v04_curve.rename("v04")], axis=1).dropna()
        if len(aligned) < 2:
            years_beating_v04.append(0)
            excess_v04.append(np.nan)
            dd_improvement_v04.append(np.nan)
            continue
        if variant == "FULL_SYSTEM_V0_4_ROUTER":
            years_beating_v04.append(0)
        else:
            yr = yearly[[variant, "FULL_SYSTEM_V0_4_ROUTER"]].dropna() if variant in yearly.columns and "FULL_SYSTEM_V0_4_ROUTER" in yearly.columns else pd.DataFrame()
            years_beating_v04.append(int((yr[variant] > yr["FULL_SYSTEM_V0_4_ROUTER"]).sum()) if not yr.empty else 0)
        variant_total = total_return_pct(aligned["variant"])
        v04_total = total_return_pct(aligned["v04"])
        variant_dd = float(drawdown_from_curve(aligned["variant"]).min())
        v04_dd = float(drawdown_from_curve(aligned["v04"]).min())
        excess_v04.append(round(float(variant_total - v04_total), 2))
        dd_improvement_v04.append(round(float(variant_dd - v04_dd), 2))
    base["years_beating_v0_4"] = years_beating_v04
    base["excess_return_vs_v0_4_pct"] = excess_v04
    base["drawdown_improvement_vs_v0_4_pct"] = dd_improvement_v04
    return base


def state_weights_v07(state: str) -> dict[str, float]:
    mapping = {
        "NORMAL_RISK_ON": v04_router_weight(0.60, 0.10, 0.15, 0.15),
        "REDUCED_EXPOSURE": v04_router_weight(0.40, 0.15, 0.15, 0.30),
        "DEFENSIVE_CASH": v04_router_weight(0.15, 0.15, 0.10, 0.60),
        "NO_NEW_ENTRIES": v04_router_weight(0.00, 0.00, 0.00, 1.00),
    }
    return mapping.get(str(state), mapping["NORMAL_RISK_ON"]).copy()


def hmm_ge4_posture(regime: str, score: int) -> str:
    if score >= 4:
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


def hmm_posture_scaler(posture: str, strict: bool = False) -> float:
    if strict:
        return {
            "FULL_RISK": 1.00,
            "PARTIAL_RISK": 0.60,
            "DEFENSIVE_TILT": 0.30,
            "RISK_OFF": 0.00,
        }.get(str(posture), 0.30)
    return {
        "FULL_RISK": 1.00,
        "PARTIAL_RISK": 0.80,
        "DEFENSIVE_TILT": 0.50,
        "RISK_OFF": 0.20,
    }.get(str(posture), 0.50)


def load_v07_components_from_v06_curve() -> pd.DataFrame:
    df = read_csv_safe(OUTPUT_DIR / "full_system_v0_6_equity_curve.csv")
    required = {
        "Date",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
        "DEFENSIVE_SLEEVE_ONLY",
        "OLD_POOL_A_CHAMPION_ONLY",
        "POOL_B_RECOVERY_ONLY",
        "LOW_VOL_SECTOR_ONLY",
        "FULL_SYSTEM_V0_4_ROUTER",
        "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER",
        "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER",
    }
    if df.empty or not required.issubset(df.columns):
        raise ValueError("Cannot build v0.7: full_system_v0_6_equity_curve.csv is missing required component curves.")
    df = normalize_date_index(df, "Date")
    out = pd.DataFrame(index=df.index)
    out["NIFTY_BUY_HOLD"] = pd.to_numeric(df["NIFTY_BUY_HOLD"], errors="coerce")
    out["GOLD_BUY_HOLD"] = pd.to_numeric(df["GOLD_BUY_HOLD"], errors="coerce")
    out["DEFENSIVE_SLEEVE_BUY_HOLD"] = pd.to_numeric(df["DEFENSIVE_SLEEVE_ONLY"], errors="coerce")
    out["OLD_POOL_A_CHAMPION_ONLY"] = pd.to_numeric(df["OLD_POOL_A_CHAMPION_ONLY"], errors="coerce")
    out["POOL_B_RECOVERY_ONLY"] = pd.to_numeric(df["POOL_B_RECOVERY_ONLY"], errors="coerce")
    out["LOW_VOL_SECTOR_ONLY"] = pd.to_numeric(df["LOW_VOL_SECTOR_ONLY"], errors="coerce")
    out["FULL_SYSTEM_V0_4_ROUTER"] = pd.to_numeric(df["FULL_SYSTEM_V0_4_ROUTER"], errors="coerce")
    out["FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER"] = pd.to_numeric(df["FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER"], errors="coerce")
    out["FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER"] = pd.to_numeric(df["FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER"], errors="coerce")
    return out.dropna()


def reconstruct_hmm_ge4_posture(index: pd.Index) -> pd.DataFrame:
    states = read_csv_safe(HMM_REGIME_STATES)
    recovery = read_csv_safe(HMM_RECOVERY_FEATURES)
    tuning = read_csv_safe(HMM_BULL_TUNING_SUMMARY)
    if states.empty or recovery.empty:
        raise ValueError("Cannot build v0.7: HMM base states or recovery features are missing.")
    if tuning.empty or "HMM_3_STATE_RECOVERY_SCORE_GE_4" not in set(tuning.get("variant", pd.Series(dtype=str)).astype(str)):
        raise ValueError("Cannot build v0.7: HMM_3_STATE_RECOVERY_SCORE_GE_4 tuning result is missing.")

    states["date"] = pd.to_datetime(states["date"], errors="coerce").dt.tz_localize(None)
    states = states[(states["model_variant"] == "HMM_3_STATE")].dropna(subset=["date"]).sort_values("date")
    recovery["Date"] = pd.to_datetime(recovery["Date"], errors="coerce").dt.tz_localize(None)
    recovery = recovery.dropna(subset=["Date"]).sort_values("Date")
    if states.empty or recovery.empty:
        raise ValueError("Cannot build v0.7: HMM_3_STATE rows or recovery feature rows are empty.")

    merged = states.merge(
        recovery[["Date", "recovery_confirmation_score"]],
        left_on="date",
        right_on="Date",
        how="left",
    )
    merged["recovery_confirmation_score"] = pd.to_numeric(
        merged["recovery_confirmation_score"], errors="coerce"
    ).fillna(0).astype(int)
    merged["hmm_posture"] = [
        hmm_ge4_posture(str(regime), int(score))
        for regime, score in zip(merged["semantic_state"], merged["recovery_confirmation_score"])
    ]
    posture = (
        merged.drop_duplicates("date", keep="last")
        .set_index("date")[["semantic_state", "recovery_confirmation_score", "hmm_posture"]]
        .sort_index()
    )
    aligned = posture.reindex(index).ffill()
    if aligned["hmm_posture"].isna().all():
        raise ValueError("Cannot build v0.7: HMM posture cannot be aligned to replay dates.")
    aligned["hmm_posture"] = aligned["hmm_posture"].fillna("DEFENSIVE_TILT")
    aligned["semantic_state"] = aligned["semantic_state"].fillna("UNKNOWN")
    aligned["recovery_confirmation_score"] = pd.to_numeric(
        aligned["recovery_confirmation_score"], errors="coerce"
    ).fillna(0).astype(int)
    return aligned


def allocation_cap_for_health_v07(status: str, desired_weight: float, watch_cap: float) -> float:
    status = str(status)
    if status == "ACTIVE":
        return desired_weight
    if status == "REDUCED":
        return min(desired_weight, 0.50 * desired_weight)
    if status == "WATCH":
        return min(desired_weight, watch_cap)
    return 0.0


def health_gate_v07(
    desired: dict[str, float],
    health: dict[str, dict[str, str]],
    watch_cap: float,
) -> tuple[dict[str, float], dict[str, float]]:
    actual: dict[str, float] = {}
    removed: dict[str, float] = {}
    for component in V04_ROUTER_COMPONENTS:
        desired_weight = float(desired.get(component, 0.0))
        engine = engine_for_component(component)
        status = health.get(engine, {}).get("health_status", "RESEARCH_ONLY")
        allowed = allocation_cap_for_health_v07(status, desired_weight, watch_cap)
        actual[component] = allowed
        removed[component] = max(desired_weight - allowed, 0.0)
    actual["cash"] = float(desired.get("cash", 0.0))
    return actual, removed


def reallocate_v07_removed(
    actual: dict[str, float],
    removed_total: float,
    state: str,
) -> dict[str, float]:
    destinations = {component: 0.0 for component in V04_ROUTER_COMPONENTS + ["cash"]}
    if removed_total <= 0:
        return destinations
    if state == "NORMAL_RISK_ON":
        old_add, defensive_add = 0.70 * removed_total, 0.30 * removed_total
    elif state == "REDUCED_EXPOSURE":
        old_add, defensive_add = 0.50 * removed_total, 0.50 * removed_total
    else:
        old_add, defensive_add = 0.0, removed_total
    actual["OLD_POOL_A_CHAMPION_ONLY"] = actual.get("OLD_POOL_A_CHAMPION_ONLY", 0.0) + old_add
    actual["DEFENSIVE_SLEEVE_BUY_HOLD"] = actual.get("DEFENSIVE_SLEEVE_BUY_HOLD", 0.0) + defensive_add
    destinations["OLD_POOL_A_CHAMPION_ONLY"] = old_add
    destinations["DEFENSIVE_SLEEVE_BUY_HOLD"] = defensive_add
    return destinations


def apply_hmm_scaler_v07(
    actual: dict[str, float],
    posture: str,
    strict: bool = False,
) -> tuple[dict[str, float], float, float]:
    scaled = actual.copy()
    scaler = hmm_posture_scaler(posture, strict=strict)
    cut_total = 0.0
    for component in ["OLD_POOL_A_CHAMPION_ONLY", "POOL_B_RECOVERY_ONLY", "LOW_VOL_SECTOR_ONLY"]:
        before = float(scaled.get(component, 0.0))
        after = before * scaler
        scaled[component] = after
        cut_total += before - after
    scaled["DEFENSIVE_SLEEVE_BUY_HOLD"] = scaled.get("DEFENSIVE_SLEEVE_BUY_HOLD", 0.0) + cut_total
    total = sum(scaled.get(component, 0.0) for component in V04_ROUTER_COMPONENTS) + scaled.get("cash", 0.0)
    if total > 0:
        for component in V04_ROUTER_COMPONENTS + ["cash"]:
            scaled[component] = scaled.get(component, 0.0) / total
    return scaled, scaler, cut_total


def build_v07_router_variant(
    name: str,
    components: pd.DataFrame,
    applied_state: pd.Series,
    health: dict[str, dict[str, str]],
    hmm_posture: pd.Series,
    watch_cap: float,
    use_hmm: bool,
    strict_hmm: bool = False,
) -> tuple[pd.Series, pd.DataFrame]:
    returns = components.pct_change().fillna(0.0)
    daily_returns: list[float] = []
    rows: list[dict[str, Any]] = []
    for date, state in applied_state.items():
        desired = state_weights_v07(str(state))
        health_actual, removed = health_gate_v07(desired, health, watch_cap)
        destinations = reallocate_v07_removed(health_actual, sum(removed.values()), str(state))
        posture = str(hmm_posture.reindex(components.index).ffill().shift(1).fillna("DEFENSIVE_TILT").loc[date])
        if use_hmm:
            actual, scaler, hmm_cut = apply_hmm_scaler_v07(health_actual, posture, strict=strict_hmm)
        else:
            actual = health_actual.copy()
            total = sum(actual.get(component, 0.0) for component in V04_ROUTER_COMPONENTS) + actual.get("cash", 0.0)
            if total > 0:
                for component in V04_ROUTER_COMPONENTS + ["cash"]:
                    actual[component] = actual.get(component, 0.0) / total
            scaler, hmm_cut = 1.0, 0.0
            posture = "NO_HMM"
        daily_return = sum(actual.get(component, 0.0) * returns.loc[date, component] for component in V04_ROUTER_COMPONENTS)
        daily_returns.append(float(daily_return))
        rows.append(
            {
                "Date": date,
                "variant": name,
                "applied_state": str(state),
                "hmm_posture": posture,
                "hmm_scaler": scaler,
                "desired_old_pool_a_weight": desired["OLD_POOL_A_CHAMPION_ONLY"],
                "desired_pool_b_weight": desired["POOL_B_RECOVERY_ONLY"],
                "desired_low_vol_sector_weight": desired["LOW_VOL_SECTOR_ONLY"],
                "desired_defensive_sleeve_weight": desired["DEFENSIVE_SLEEVE_BUY_HOLD"],
                "health_old_pool_a_weight": health_actual.get("OLD_POOL_A_CHAMPION_ONLY", 0.0),
                "health_pool_b_weight": health_actual.get("POOL_B_RECOVERY_ONLY", 0.0),
                "health_low_vol_sector_weight": health_actual.get("LOW_VOL_SECTOR_ONLY", 0.0),
                "health_defensive_sleeve_weight": health_actual.get("DEFENSIVE_SLEEVE_BUY_HOLD", 0.0),
                "old_pool_a_weight": actual.get("OLD_POOL_A_CHAMPION_ONLY", 0.0),
                "pool_b_weight": actual.get("POOL_B_RECOVERY_ONLY", 0.0),
                "low_vol_sector_weight": actual.get("LOW_VOL_SECTOR_ONLY", 0.0),
                "defensive_sleeve_weight": actual.get("DEFENSIVE_SLEEVE_BUY_HOLD", 0.0),
                "cash_weight": actual.get("cash", 0.0),
                "removed_total": sum(removed.values()),
                "hmm_scaled_to_defensive": hmm_cut,
                "reallocated_to_old_pool_a": destinations.get("OLD_POOL_A_CHAMPION_ONLY", 0.0),
                "reallocated_to_defensive_sleeve": destinations.get("DEFENSIVE_SLEEVE_BUY_HOLD", 0.0),
                "watch_cap_pct": watch_cap * 100.0,
                "exposure_pct": (1.0 - actual.get("cash", 0.0)) * 100.0,
                "daily_return": daily_return,
            }
        )
    curve = curve_from_weighted_returns(pd.Series(daily_returns, index=components.index))
    allocation = pd.DataFrame(rows).set_index("Date")
    return curve, allocation


def build_v07_router_curves(
    components: pd.DataFrame,
    states: pd.DataFrame,
    health_snapshot: pd.DataFrame,
    hmm: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, pd.Series]]:
    state_series, applied_state = build_applied_state_series(states, components.index)
    health = health_lookup(health_snapshot)
    hmm_posture = hmm["hmm_posture"].reindex(components.index).ffill()
    variants = [
        ("FULL_SYSTEM_V0_7_HMM_ADVISOR_CAP_5", 0.05, True, False),
        ("FULL_SYSTEM_V0_7_HMM_ADVISOR_CAP_10", 0.10, True, False),
        ("FULL_SYSTEM_V0_7_HMM_ADVISOR_CAP_15", 0.15, True, False),
        ("FULL_SYSTEM_V0_7_NO_HMM_CAP_10", 0.10, False, False),
        ("FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10", 0.10, True, True),
    ]
    router_curves: dict[str, pd.Series] = {}
    allocations: list[pd.DataFrame] = []
    for name, cap, use_hmm, strict in variants:
        curve, allocation = build_v07_router_variant(
            name=name,
            components=components,
            applied_state=applied_state,
            health=health,
            hmm_posture=hmm_posture,
            watch_cap=cap,
            use_hmm=use_hmm,
            strict_hmm=strict,
        )
        router_curves[name] = curve
        allocation["state"] = state_series.reindex(allocation.index).ffill()
        allocations.append(allocation)

    output = pd.DataFrame(index=components.index)
    for name, curve in router_curves.items():
        output[name] = curve
    output["FULL_SYSTEM_V0_4_ROUTER"] = normalize_curve(components["FULL_SYSTEM_V0_4_ROUTER"])
    output["FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER"] = normalize_curve(components["FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER"])
    output["FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER"] = normalize_curve(components["FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER"])
    output["OLD_POOL_A_CHAMPION_ONLY"] = normalize_curve(components["OLD_POOL_A_CHAMPION_ONLY"])
    output["DEFENSIVE_SLEEVE_ONLY"] = normalize_curve(components["DEFENSIVE_SLEEVE_BUY_HOLD"])
    output["POOL_B_RECOVERY_ONLY"] = normalize_curve(components["POOL_B_RECOVERY_ONLY"])
    output["LOW_VOL_SECTOR_ONLY"] = normalize_curve(components["LOW_VOL_SECTOR_ONLY"])
    output["NIFTY_BUY_HOLD"] = normalize_curve(components["NIFTY_BUY_HOLD"])
    output["GOLD_BUY_HOLD"] = normalize_curve(components["GOLD_BUY_HOLD"])
    allocation_df = pd.concat(allocations).sort_index()

    days_by_variant = allocation_df.groupby("variant").size().to_dict()
    health_rows: list[dict[str, Any]] = []
    for variant, group in allocation_df.groupby("variant"):
        days = max(days_by_variant.get(variant, len(group)), 1)
        for component in V04_ROUTER_COMPONENTS:
            engine = engine_for_component(component)
            info = health.get(engine, {})
            desired_col = {
                "OLD_POOL_A_CHAMPION_ONLY": "desired_old_pool_a_weight",
                "POOL_B_RECOVERY_ONLY": "desired_pool_b_weight",
                "LOW_VOL_SECTOR_ONLY": "desired_low_vol_sector_weight",
                "DEFENSIVE_SLEEVE_BUY_HOLD": "desired_defensive_sleeve_weight",
            }[component]
            actual_col = {
                "OLD_POOL_A_CHAMPION_ONLY": "old_pool_a_weight",
                "POOL_B_RECOVERY_ONLY": "pool_b_weight",
                "LOW_VOL_SECTOR_ONLY": "low_vol_sector_weight",
                "DEFENSIVE_SLEEVE_BUY_HOLD": "defensive_sleeve_weight",
            }[component]
            health_col = {
                "OLD_POOL_A_CHAMPION_ONLY": "health_old_pool_a_weight",
                "POOL_B_RECOVERY_ONLY": "health_pool_b_weight",
                "LOW_VOL_SECTOR_ONLY": "health_low_vol_sector_weight",
                "DEFENSIVE_SLEEVE_BUY_HOLD": "health_defensive_sleeve_weight",
            }[component]
            desired_avg = float(group[desired_col].mean())
            health_avg = float(group[health_col].mean())
            actual_avg = float(group[actual_col].mean())
            health_rows.append(
                {
                    "variant": variant,
                    "engine": engine,
                    "component": component,
                    "health_status": info.get("health_status", "RESEARCH_ONLY"),
                    "router_permission": info.get("router_permission", "reports_only"),
                    "desired_allocation_avg": round(desired_avg * 100.0, 2),
                    "health_gated_allocation_avg": round(health_avg * 100.0, 2),
                    "actual_allocation_avg": round(actual_avg * 100.0, 2),
                    "capped_or_excluded": bool((group[desired_col] - group[health_col]).mean() > 0.000001),
                    "hmm_scaled": bool((group[health_col] - group[actual_col]).mean() > 0.000001),
                    "reason_codes": info.get("reason_codes", ""),
                    "days": int(days),
                }
            )
    health_audit = pd.DataFrame(health_rows)

    advisor_rows: list[dict[str, Any]] = []
    returns = components.pct_change().fillna(0.0)
    for variant, group in allocation_df.groupby("variant"):
        for posture, block in group.groupby("hmm_posture"):
            dates = block.index
            router_ret = pd.to_numeric(block["daily_return"], errors="coerce").fillna(0.0)
            nifty_ret = returns.loc[dates, "NIFTY_BUY_HOLD"] if len(dates) else pd.Series(dtype=float)
            old_ret = returns.loc[dates, "OLD_POOL_A_CHAMPION_ONLY"] if len(dates) else pd.Series(dtype=float)
            advisor_rows.append(
                {
                    "variant": variant,
                    "hmm_posture": posture,
                    "days": int(len(block)),
                    "avg_old_pool_a_allocation_pct": round(float(block["old_pool_a_weight"].mean() * 100.0), 2),
                    "avg_pool_b_allocation_pct": round(float(block["pool_b_weight"].mean() * 100.0), 2),
                    "avg_low_vol_allocation_pct": round(float(block["low_vol_sector_weight"].mean() * 100.0), 2),
                    "avg_defensive_sleeve_allocation_pct": round(float(block["defensive_sleeve_weight"].mean() * 100.0), 2),
                    "avg_hmm_scaler": round(float(block["hmm_scaler"].mean()), 4),
                    "nifty_return_during_posture_pct": round(float((1.0 + nifty_ret).prod() - 1.0) * 100.0, 2) if len(nifty_ret) else np.nan,
                    "old_pool_a_return_during_posture_pct": round(float((1.0 + old_ret).prod() - 1.0) * 100.0, 2) if len(old_ret) else np.nan,
                    "v0_7_return_contribution_pct": round(float((1.0 + router_ret).prod() - 1.0) * 100.0, 2),
                }
            )
    advisor_audit = pd.DataFrame(advisor_rows)
    exposure_map = {col: pd.Series(100.0, index=output.index) for col in output.columns}
    for variant, group in allocation_df.groupby("variant"):
        exposure_map[variant] = group["exposure_pct"].reindex(output.index).ffill()
    return output.dropna(how="all"), allocation_df, health_audit, advisor_audit, exposure_map


def router_weight(c466: float, sector: float, pool_b: float, sleeve: float, cash: float = 0.0) -> dict[str, float]:
    return {
        "C466_DEFENSIVE_ONLY": c466,
        "LOW_VOL_SECTOR_ONLY": sector,
        "POOL_B_RECOVERY_ONLY": pool_b,
        "DEFENSIVE_SLEEVE_BUY_HOLD": sleeve,
        "cash": cash,
    }


def router_sweep_weight_tables() -> dict[str, dict[str, dict[str, float]]]:
    current_states = ["NORMAL_RISK_ON", "REDUCED_EXPOSURE", "DEFENSIVE_CASH", "NO_NEW_ENTRIES"]
    return {
        "CURRENT_ROUTER": {state: state_weights(state) for state in current_states},
        "DEFENSIVE_HEAVY": {
            "NORMAL_RISK_ON": router_weight(0.40, 0.20, 0.10, 0.30),
            "REDUCED_EXPOSURE": router_weight(0.20, 0.15, 0.20, 0.45),
            "DEFENSIVE_CASH": router_weight(0.00, 0.05, 0.15, 0.80),
            "NO_NEW_ENTRIES": router_weight(0.00, 0.00, 0.00, 1.00),
        },
        "POOLB_HEAVY_IN_BEAR": {
            "NORMAL_RISK_ON": router_weight(0.60, 0.25, 0.05, 0.10),
            "REDUCED_EXPOSURE": router_weight(0.20, 0.15, 0.40, 0.25),
            "DEFENSIVE_CASH": router_weight(0.00, 0.05, 0.50, 0.45),
            "NO_NEW_ENTRIES": router_weight(0.00, 0.00, 0.00, 1.00),
        },
        "C466_HEAVY_IN_BULL": {
            "NORMAL_RISK_ON": router_weight(0.75, 0.15, 0.00, 0.10),
            "REDUCED_EXPOSURE": router_weight(0.40, 0.15, 0.15, 0.30),
            "DEFENSIVE_CASH": router_weight(0.00, 0.10, 0.20, 0.70),
            "NO_NEW_ENTRIES": router_weight(0.00, 0.00, 0.00, 1.00),
        },
        "SECTOR_HEAVY_IN_CHOP": {
            "NORMAL_RISK_ON": router_weight(0.45, 0.45, 0.00, 0.10),
            "REDUCED_EXPOSURE": router_weight(0.20, 0.45, 0.10, 0.25),
            "DEFENSIVE_CASH": router_weight(0.00, 0.25, 0.10, 0.65),
            "NO_NEW_ENTRIES": router_weight(0.00, 0.00, 0.00, 1.00),
        },
        "BALANCED_25_EACH": {
            "NORMAL_RISK_ON": router_weight(0.25, 0.25, 0.25, 0.25),
            "REDUCED_EXPOSURE": router_weight(0.25, 0.25, 0.25, 0.25),
            "DEFENSIVE_CASH": router_weight(0.25, 0.25, 0.25, 0.25),
            "NO_NEW_ENTRIES": router_weight(0.25, 0.25, 0.25, 0.25),
        },
        "DEFENSIVE_SLEEVE_BENCHMARK": {
            "NORMAL_RISK_ON": router_weight(0.00, 0.00, 0.00, 1.00),
            "REDUCED_EXPOSURE": router_weight(0.00, 0.00, 0.00, 1.00),
            "DEFENSIVE_CASH": router_weight(0.00, 0.00, 0.00, 1.00),
            "NO_NEW_ENTRIES": router_weight(0.00, 0.00, 0.00, 1.00),
        },
        "RISK_PARITY_STYLE_APPROX": {
            "NORMAL_RISK_ON": router_weight(0.30, 0.15, 0.25, 0.30),
            "REDUCED_EXPOSURE": router_weight(0.25, 0.10, 0.30, 0.35),
            "DEFENSIVE_CASH": router_weight(0.10, 0.05, 0.35, 0.50),
            "NO_NEW_ENTRIES": router_weight(0.00, 0.00, 0.00, 1.00),
        },
    }


def router_curve_from_table(returns: pd.DataFrame, applied_state: pd.Series, table: dict[str, dict[str, float]]) -> pd.Series:
    daily_returns: list[float] = []
    for date, state in applied_state.items():
        weights = table.get(str(state), table["NORMAL_RISK_ON"])
        daily_return = sum(weights.get(component, 0.0) * returns.loc[date, component] for component in ROUTER_COMPONENTS)
        daily_returns.append(float(daily_return))
    return curve_from_weighted_returns(pd.Series(daily_returns, index=returns.index))


def count_years_beating(yearly: pd.DataFrame, variant: str, benchmark: str) -> int:
    if variant not in yearly.columns or benchmark not in yearly.columns:
        return 0
    paired = yearly[[variant, benchmark]].dropna()
    return int((paired[variant] > paired[benchmark]).sum())


def build_v03_router_sweep(components: pd.DataFrame, states: pd.DataFrame) -> pd.DataFrame:
    renamed = prepare_v03_components(components)
    returns = renamed.pct_change().fillna(0.0)
    _, applied_state = build_applied_state_series(states, renamed.index)

    sweep_curves = pd.DataFrame(index=renamed.index)
    for variant, table in router_sweep_weight_tables().items():
        sweep_curves[variant] = router_curve_from_table(returns, applied_state, table)

    benchmark_curves = pd.DataFrame(index=renamed.index)
    benchmark_curves["NIFTY_BUY_HOLD"] = normalize_curve(renamed["NIFTY_BUY_HOLD"])
    benchmark_curves["GOLD_BUY_HOLD"] = normalize_curve(renamed["GOLD_BUY_HOLD"])
    benchmark_curves["DEFENSIVE_SLEEVE_BUY_HOLD"] = normalize_curve(renamed["DEFENSIVE_SLEEVE_BUY_HOLD"])

    comparison_curves = pd.concat([sweep_curves, benchmark_curves], axis=1).dropna(how="all")
    yearly = yearly_returns_from_curves(comparison_curves).set_index("year")
    nifty_total = (benchmark_curves["NIFTY_BUY_HOLD"].dropna().iloc[-1] / benchmark_curves["NIFTY_BUY_HOLD"].dropna().iloc[0] - 1.0) * 100.0
    gold_total = (benchmark_curves["GOLD_BUY_HOLD"].dropna().iloc[-1] / benchmark_curves["GOLD_BUY_HOLD"].dropna().iloc[0] - 1.0) * 100.0
    sleeve_total = (
        benchmark_curves["DEFENSIVE_SLEEVE_BUY_HOLD"].dropna().iloc[-1]
        / benchmark_curves["DEFENSIVE_SLEEVE_BUY_HOLD"].dropna().iloc[0]
        - 1.0
    ) * 100.0
    nifty_dd = float(drawdown_from_curve(benchmark_curves["NIFTY_BUY_HOLD"].dropna()).min())
    gold_dd = float(drawdown_from_curve(benchmark_curves["GOLD_BUY_HOLD"].dropna()).min())
    sleeve_dd = float(drawdown_from_curve(benchmark_curves["DEFENSIVE_SLEEVE_BUY_HOLD"].dropna()).min())

    rows: list[dict[str, Any]] = []
    for variant in sweep_curves.columns:
        curve = sweep_curves[variant].dropna()
        total_return = (curve.iloc[-1] / curve.iloc[0] - 1.0) * 100.0
        years = annualized_years(curve.index)
        cagr = ((curve.iloc[-1] / curve.iloc[0]) ** (1.0 / years) - 1.0) * 100.0 if years > 0 else np.nan
        drawdown = drawdown_from_curve(curve)
        max_dd = float(drawdown.min())
        year_values = yearly[variant].dropna() if variant in yearly.columns else pd.Series(dtype=float)
        rows.append(
            {
                "variant": variant,
                "total_return_pct": round(float(total_return), 2),
                "cagr_pct": round(float(cagr), 2) if not pd.isna(cagr) else np.nan,
                "max_drawdown_pct": round(max_dd, 2),
                "return_drawdown_score": round(float(total_return) / abs(max_dd), 3) if max_dd < 0 else np.nan,
                "return_2022_pct": round(float(yearly.loc[2022, variant]), 2) if 2022 in yearly.index else np.nan,
                "return_2023_pct": round(float(yearly.loc[2023, variant]), 2) if 2023 in yearly.index else np.nan,
                "return_2024_pct": round(float(yearly.loc[2024, variant]), 2) if 2024 in yearly.index else np.nan,
                "return_2025_pct": round(float(yearly.loc[2025, variant]), 2) if 2025 in yearly.index else np.nan,
                "years_beating_nifty": count_years_beating(yearly, variant, "NIFTY_BUY_HOLD"),
                "years_beating_defensive_sleeve": count_years_beating(yearly, variant, "DEFENSIVE_SLEEVE_BUY_HOLD"),
                "years_beating_gold": count_years_beating(yearly, variant, "GOLD_BUY_HOLD"),
                "excess_return_vs_nifty_pct": round(float(total_return - nifty_total), 2),
                "excess_return_vs_defensive_sleeve_pct": round(float(total_return - sleeve_total), 2),
                "excess_return_vs_gold_pct": round(float(total_return - gold_total), 2),
                "benchmark_nifty_max_drawdown_pct": round(nifty_dd, 2),
                "benchmark_defensive_sleeve_max_drawdown_pct": round(sleeve_dd, 2),
                "benchmark_gold_max_drawdown_pct": round(gold_dd, 2),
                "worst_year_pct": round(float(year_values.min()), 2) if not year_values.empty else np.nan,
                "best_year_pct": round(float(year_values.max()), 2) if not year_values.empty else np.nan,
            }
        )
    return pd.DataFrame(rows)


def write_v03_router_sweep_report(sweep: pd.DataFrame, out_path: Path) -> None:
    if sweep.empty:
        out_path.write_text("# Full System v0.3 Router Sweep\n\n_No sweep rows available._\n", encoding="utf-8")
        return

    router_rows = sweep[sweep["variant"] != "DEFENSIVE_SLEEVE_BENCHMARK"].copy()
    best_return = sweep.loc[sweep["total_return_pct"].idxmax()]
    best_risk = sweep.loc[sweep["return_drawdown_score"].idxmax()]
    best_drawdown = sweep.loc[sweep["max_drawdown_pct"].idxmax()]
    sleeve_row = sweep[sweep["variant"] == "DEFENSIVE_SLEEVE_BENCHMARK"]
    sleeve_return = float(sleeve_row.iloc[0]["total_return_pct"]) if not sleeve_row.empty else np.nan
    nifty_dd = float(sweep.iloc[0].get("benchmark_nifty_max_drawdown_pct", np.nan))
    sleeve_beaters = router_rows[router_rows["total_return_pct"] > sleeve_return] if not pd.isna(sleeve_return) else pd.DataFrame()
    nifty_lower_dd = router_rows[
        (router_rows["excess_return_vs_nifty_pct"] > 0)
        & (router_rows["max_drawdown_pct"] > nifty_dd)
    ]

    if not sleeve_beaters.empty:
        recommendation = sleeve_beaters.loc[sleeve_beaters["return_drawdown_score"].idxmax()]["variant"]
        recommendation_text = f"Candidate v0.4 router: **{recommendation}**, because it beats the defensive sleeve and has the best drawdown-adjusted score among sleeve beaters."
    elif not nifty_lower_dd.empty:
        recommendation = nifty_lower_dd.loc[nifty_lower_dd["return_drawdown_score"].idxmax()]["variant"]
        recommendation_text = f"Candidate v0.4 router: **{recommendation}**, because it beats NIFTY with lower drawdown. The defensive sleeve remains a harder benchmark."
    else:
        recommendation = router_rows.loc[router_rows["return_drawdown_score"].idxmax()]["variant"] if not router_rows.empty else "N/A"
        recommendation_text = f"Candidate v0.4 router: **{recommendation}** for research continuity, but no non-benchmark router beats the defensive sleeve in this sweep."

    lines = [
        "# Full System v0.3 Router Allocation Sweep",
        "",
        "## Purpose",
        "Test whether the v0.3 regime router is under-allocating to the Gold/Bharat Bond defensive sleeve.",
        "",
        "## Variants Tested",
        markdown_table(sweep),
        "",
        "## Best Return Variant",
        f"**{best_return['variant']}** with total return **{best_return['total_return_pct']}%** and max drawdown **{best_return['max_drawdown_pct']}%**.",
        "",
        "## Best Risk-Adjusted Variant",
        f"**{best_risk['variant']}** with return/drawdown score **{best_risk['return_drawdown_score']}**.",
        "",
        "## Best Drawdown Variant",
        f"**{best_drawdown['variant']}** with max drawdown **{best_drawdown['max_drawdown_pct']}%**.",
        "",
        "## Defensive Sleeve Hurdle",
        f"Non-benchmark routers beating Defensive Sleeve: **{len(sleeve_beaters)}**.",
        "",
        "## NIFTY Lower-Drawdown Hurdle",
        f"Routers beating NIFTY with lower drawdown than NIFTY: **{len(nifty_lower_dd)}**.",
        "",
        "## Recommendation For v0.4 Router",
        recommendation_text,
        "",
        "## Interpretation",
        "- More defensive sleeve exposure can improve total return in this sample because Gold/Bharat Bond was a very strong defensive asset mix.",
        "- More C466 exposure keeps clean-bull participation but can lag the defensive sleeve when Gold dominates.",
        "- More Pool B exposure helps bear/correction behavior but must be compared against the sleeve's opportunity cost.",
        "- This is research-only and does not alter production routing.",
        "",
        "> Research-only disclaimer: no orders are placed, no broker/execution modules are called, and no production JSON state is mutated.",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def plot_v04_router_sweep(sweep: pd.DataFrame, out_path: Path) -> None:
    if sweep.empty:
        return
    work = sweep.copy().reset_index(drop=True)
    if HAS_MATPLOTLIB and plt is not None:
        fig, ax1 = plt.subplots(figsize=(14, 7))
        x = np.arange(len(work))
        ax1.bar(x, work["total_return_pct"], color="#2563eb", alpha=0.78, label="Total return")
        ax1.set_ylabel("Total return (%)", color="#2563eb")
        ax1.tick_params(axis="y", labelcolor="#2563eb")
        ax1.set_xticks(x)
        ax1.set_xticklabels(work["variant"], rotation=45, ha="right")
        ax1.grid(True, axis="y", alpha=0.25)

        ax2 = ax1.twinx()
        ax2.plot(x, work["max_drawdown_pct"], color="#dc2626", marker="o", linewidth=2, label="Max drawdown")
        ax2.set_ylabel("Max drawdown (%)", color="#dc2626")
        ax2.tick_params(axis="y", labelcolor="#dc2626")
        plt.title("Full System v0.4 Router Sweep - Return vs Drawdown")
        fig.tight_layout()
        plt.savefig(out_path, dpi=150)
        plt.close()
        return

    fallback = work[["total_return_pct", "max_drawdown_pct"]].copy()
    fallback["max_drawdown_abs_pct"] = fallback["max_drawdown_pct"].abs()
    fallback = fallback.drop(columns=["max_drawdown_pct"])
    write_simple_line_png(fallback, out_path)


def write_v04_router_sweep_report(
    sweep: pd.DataFrame,
    allocation_table: pd.DataFrame,
    out_path: Path,
) -> None:
    if sweep.empty:
        out_path.write_text(
            "# Full System v0.4 Router Sweep\n\n_No sweep rows available._\n",
            encoding="utf-8",
        )
        return

    baseline = sweep[sweep["variant"] == "CURRENT_V0_4_ROUTER"]
    router_candidates = sweep[
        ~sweep["variant"].str.contains("BENCHMARK|STATIC", regex=True)
    ].copy()
    best_return = sweep.loc[sweep["total_return_pct"].idxmax()]
    best_risk = sweep.loc[sweep["return_drawdown_score"].idxmax()]
    old_beaters = sweep[sweep["beats_old_pool_a_return_with_lower_drawdown"] == True]  # noqa: E712
    nifty_lower_dd = sweep[sweep["beats_nifty_return_with_lower_drawdown"] == True]  # noqa: E712
    best_vs_old = (
        old_beaters.loc[old_beaters["return_drawdown_score"].idxmax()]
        if not old_beaters.empty
        else sweep.loc[sweep["excess_return_vs_old_pool_a_pct"].idxmax()]
    )
    router_old_beaters = router_candidates[router_candidates["beats_old_pool_a_return_with_lower_drawdown"] == True]  # noqa: E712
    if not router_old_beaters.empty:
        recommended = router_old_beaters.loc[router_old_beaters["return_drawdown_score"].idxmax()]
        recommendation = (
            f"Recommended v0.5 router candidate: **{recommended['variant']}** because it beats Old Pool A "
            "on total return while improving drawdown."
        )
    else:
        recommended = router_candidates.loc[router_candidates["return_drawdown_score"].idxmax()]
        recommendation = (
            f"Recommended v0.5 router candidate: **{recommended['variant']}** as the best drawdown-adjusted "
            "state router. No non-static state router beat Old Pool A return with lower drawdown in this sweep."
        )

    current_2022 = float(baseline.iloc[0]["return_2022_pct"]) if not baseline.empty else np.nan
    poolb_variant = sweep[sweep["variant"] == "POOLB_HEAVY_IN_WEAK_MARKET"]
    poolb_2022 = float(poolb_variant.iloc[0]["return_2022_pct"]) if not poolb_variant.empty else np.nan
    defensive_variant = sweep[sweep["variant"] == "DEFENSIVE_SLEEVE_HEAVY"]
    defensive_text = "Defensive sleeve comparison unavailable."
    if not defensive_variant.empty and not baseline.empty:
        defensive_text = (
            f"DEFENSIVE_SLEEVE_HEAVY returned {defensive_variant.iloc[0]['total_return_pct']}% with "
            f"{defensive_variant.iloc[0]['max_drawdown_pct']}% max DD versus CURRENT_V0_4_ROUTER at "
            f"{baseline.iloc[0]['total_return_pct']}% / {baseline.iloc[0]['max_drawdown_pct']}%."
        )

    lines = [
        "# Full System v0.4 Router Allocation Sweep",
        "",
        "## 1. Purpose",
        "Test whether alternate allocation tables improve the Old Pool A Champion based full-system router without touching production trading logic.",
        "",
        "## 2. Current v0.4 Baseline",
        markdown_table(baseline),
        "",
        "## 3. Variant Allocation Table",
        markdown_table(allocation_table),
        "",
        "## 4. Sweep Results Table",
        markdown_table(sweep),
        "",
        "## 5. Best Raw Return Variant",
        markdown_table(pd.DataFrame([best_return])),
        "",
        "## 6. Best Drawdown-Adjusted Variant",
        markdown_table(pd.DataFrame([best_risk])),
        "",
        "## 7. Best Variant vs Old Pool A",
        markdown_table(pd.DataFrame([best_vs_old])),
        "",
        "## 8. Old Pool A Hurdle",
        f"Variants beating Old Pool A return with lower drawdown: **{len(old_beaters)}**.",
        "",
        "## 9. NIFTY Lower-Drawdown Hurdle",
        f"Variants beating NIFTY return with lower drawdown than NIFTY: **{len(nifty_lower_dd)}**.",
        "",
        "## 10. Defensive Sleeve Interpretation",
        defensive_text,
        "The defensive sleeve is useful as a drawdown dampener and crisis allocation, but heavy sleeve allocation can cap upside when Old Pool A is in a strong year.",
        "",
        "## 11. Pool B Weak-Market Interpretation",
        f"CURRENT_V0_4_ROUTER 2022 return: **{current_2022:.2f}%**. POOLB_HEAVY_IN_WEAK_MARKET 2022 return: **{poolb_2022:.2f}%**.",
        "Pool B exposure is valuable in weak markets when it improves 2022-style behavior without permanently crowding out Old Pool A.",
        "",
        "## 12. Recommended v0.5 Router Candidate",
        recommendation,
        "",
        "## 13. Limitations",
        "- This is still mixed frequency because Low-Vol Sector Rotation is monthly true.",
        "- Pool B remains research-grade and not fully production-certified.",
        "- The sweep tests allocation tables only; it does not change strategy entries/exits.",
        "- Current fundamentals, valuation, sentiment, and LLM agents remain excluded from historical returns.",
        "",
        "## 14. Research-Only Disclaimer",
        "No live trading is enabled. No orders are placed. No broker/execution modules are called. No production JSON state or approved universe file is mutated.",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def source_audit_v03(results: list[CurveLoadResult]) -> pd.DataFrame:
    rows = []
    for item in results:
        curve = item.curve
        rows.append(
            {
                "component": item.name,
                "source": item.source,
                "quality": item.quality,
                "available": curve is not None and not curve.empty,
                "rows": int(len(curve.dropna())) if curve is not None and not curve.empty else 0,
                "start_date": curve.dropna().index.min().strftime("%Y-%m-%d") if curve is not None and not curve.dropna().empty else "",
                "end_date": curve.dropna().index.max().strftime("%Y-%m-%d") if curve is not None and not curve.dropna().empty else "",
                "notes": item.notes,
            }
        )
    rows.append(
        {
            "component": "DEFENSIVE_CASH_STATES",
            "source": str(DEFENSIVE_STATE),
            "quality": "DAILY_TRUE",
            "available": DEFENSIVE_STATE.exists(),
            "rows": len(read_csv_safe(DEFENSIVE_STATE)),
            "start_date": "",
            "end_date": "",
            "notes": "Daily state router input; not a standalone return curve.",
        }
    )
    return pd.DataFrame(rows)


def build_data_availability_audit(
    results: list[CurveLoadResult],
    requested_start: pd.Timestamp,
    requested_end: pd.Timestamp,
) -> pd.DataFrame:
    effective_end = min(requested_end, pd.Timestamp.today().normalize())
    start_tolerance = requested_start + pd.Timedelta(days=7)
    end_tolerance = effective_end - pd.Timedelta(days=7)
    rows: list[dict[str, Any]] = []
    for item in results:
        curve = item.curve.dropna() if item.curve is not None and not item.curve.empty else pd.Series(dtype=float)
        actual_start = curve.index.min() if not curve.empty else pd.NaT
        actual_end = curve.index.max() if not curve.empty else pd.NaT
        has_start = not pd.isna(actual_start) and actual_start <= start_tolerance
        has_end = not pd.isna(actual_end) and actual_end >= end_tolerance
        usable = bool(has_start and has_end and len(curve) > 0)
        if curve.empty:
            reason = "No usable curve rows."
        elif not has_start:
            reason = f"Starts later than requested start ({actual_start.strftime('%Y-%m-%d')})."
        elif not has_end:
            reason = f"Ends before effective requested end ({actual_end.strftime('%Y-%m-%d')})."
        else:
            reason = "Covers requested period within market-calendar tolerance."
        rows.append(
            {
                "component_name": item.name,
                "requested_start": requested_start.strftime("%Y-%m-%d"),
                "requested_end": requested_end.strftime("%Y-%m-%d"),
                "actual_start": actual_start.strftime("%Y-%m-%d") if not pd.isna(actual_start) else "",
                "actual_end": actual_end.strftime("%Y-%m-%d") if not pd.isna(actual_end) else "",
                "rows": int(len(curve)),
                "usable_for_2016_2026": "yes" if usable else "no",
                "data_quality_level": item.quality,
                "reason_if_limited": reason,
            }
        )
    return pd.DataFrame(rows)


def build_corporate_action_audit(results: list[CurveLoadResult]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for item in results:
        source = str(item.source)
        is_yfinance = "yfinance:" in source
        is_curve_report = "portfolio_equity_curve" in source or "sector_rotation" in source or "pool_b_production" in source
        uses_adjusted = "yes" if is_yfinance else "partial" if is_curve_report else "unknown"
        dividend_handling = (
            "Adjusted close proxy from yfinance auto_adjust=True; cash dividends not separately booked."
            if is_yfinance
            else "Inherited from source curve; explicit dividend cash booking not independently verified."
        )
        split_handling = (
            "Split-adjusted through yfinance auto_adjust=True."
            if is_yfinance
            else "Inherited from source curve/adjusted OHLCV assumptions."
        )
        guard_available = "partial" if item.name in {"C466_DEFENSIVE_OVERLAY", "POOL_B_RECOVERY_TREND", "LOW_VOL_SECTOR_ROTATION"} else "no"
        rows.append(
            {
                "price_source": item.name,
                "uses_adjusted_prices": uses_adjusted,
                "dividend_handling": dividend_handling,
                "split_handling": split_handling,
                "explicit_cash_dividends": "no",
                "known_limitation": "Corporate actions are approximated through adjusted price curves; point-in-time corporate-action reports are not fully replayed.",
                "corporate_action_guard_available": guard_available,
            }
        )
    return pd.DataFrame(rows)


def build_agent_audit_v03() -> pd.DataFrame:
    rows = [
        {
            "component_name": "Market Regime Critic",
            "role": "regime/routing",
            "replay_status": "REPLAYED_APPROXIMATION",
            "included_in_v0_3": "yes",
            "used_as_gate": "yes",
            "used_as_alpha": "no",
            "point_in_time_safe": "partial",
            "limitation": "Represented through price-derived historical regime/routing inputs, not discretionary agent judgement.",
        },
        {
            "component_name": "Volatility Diagnostics",
            "role": "high-vol / low-vol regime",
            "replay_status": "REPLAYED_DETERMINISTIC",
            "included_in_v0_3": "yes",
            "used_as_gate": "yes",
            "used_as_alpha": "no",
            "point_in_time_safe": "yes",
            "limitation": "Computed from historical prices; no fundamentals, news, or future information used.",
        },
        {
            "component_name": "Defensive Cash Classifier",
            "role": "exposure governor",
            "replay_status": "REPLAYED_DETERMINISTIC",
            "included_in_v0_3": "yes",
            "used_as_gate": "yes",
            "used_as_alpha": "no",
            "point_in_time_safe": "yes",
            "limitation": "State history drives router allocation; DEFENSIVE_CASH allocates to the defensive ETF sleeve.",
        },
        {
            "component_name": "Data Quality Agent",
            "role": "block stale/bad data",
            "replay_status": "REPLAYED_APPROXIMATION",
            "included_in_v0_3": "yes",
            "used_as_gate": "partial",
            "used_as_alpha": "no",
            "point_in_time_safe": "partial",
            "limitation": "Component curves are source-audited, but full point-in-time daily data-quality reports are not available for every date.",
        },
        {
            "component_name": "Corporate Action/Data Guard",
            "role": "block contaminated OHLCV",
            "replay_status": "REPLAYED_APPROXIMATION",
            "included_in_v0_3": "yes",
            "used_as_gate": "partial",
            "used_as_alpha": "no",
            "point_in_time_safe": "partial",
            "limitation": "Adjusted OHLCV is used where available; point-in-time corporate-action event guards are not fully replayed.",
        },
        {
            "component_name": "Fundamental Scorecard v2",
            "role": "quality filter/context",
            "replay_status": "ANNOTATION_ONLY",
            "included_in_v0_3": "no",
            "used_as_gate": "no",
            "used_as_alpha": "no",
            "point_in_time_safe": "no",
            "limitation": "Current fundamentals are not point-in-time safe, so they do not alter historical returns.",
        },
        {
            "component_name": "Reverse DCF Valuation Model",
            "role": "valuation context",
            "replay_status": "ANNOTATION_ONLY",
            "included_in_v0_3": "no",
            "used_as_gate": "no",
            "used_as_alpha": "no",
            "point_in_time_safe": "no",
            "limitation": "Current cashflow and valuation data are not point-in-time safe, so valuation remains context only.",
        },
        {
            "component_name": "Sentiment/News Agent",
            "role": "risk annotation",
            "replay_status": "NOT_AVAILABLE_HISTORICALLY",
            "included_in_v0_3": "no",
            "used_as_gate": "no",
            "used_as_alpha": "no",
            "point_in_time_safe": "no",
            "limitation": "No deep point-in-time historical headline/news dataset is available for fair replay.",
        },
        {
            "component_name": "AI Review/Journal Agent",
            "role": "explanation/post-trade review",
            "replay_status": "EXCLUDED_LOOKAHEAD_RISK",
            "included_in_v0_3": "no",
            "used_as_gate": "no",
            "used_as_alpha": "no",
            "point_in_time_safe": "no",
            "limitation": "LLM review could judge past trades using current knowledge, so it is excluded from trade decisions.",
        },
    ]
    return pd.DataFrame(rows)


def build_v03_summary(curves: pd.DataFrame, exposure_map: dict[str, pd.Series]) -> pd.DataFrame:
    benchmark_nifty = curves["NIFTY_BUY_HOLD"] if "NIFTY_BUY_HOLD" in curves.columns else pd.Series(dtype=float)
    benchmark_gold = curves["GOLD_BUY_HOLD"] if "GOLD_BUY_HOLD" in curves.columns else pd.Series(dtype=float)
    benchmark_sleeve = curves["DEFENSIVE_SLEEVE_BUY_HOLD"] if "DEFENSIVE_SLEEVE_BUY_HOLD" in curves.columns else pd.Series(dtype=float)
    yearly = yearly_returns_from_curves(curves).set_index("year") if not curves.empty else pd.DataFrame()
    rows: list[dict[str, Any]] = []
    for col in curves.columns:
        clean = pd.to_numeric(curves[col], errors="coerce").dropna()
        if clean.empty:
            continue
        total_return = total_return_pct(clean)
        cagr = cagr_from_series(clean)
        dd = drawdown_from_curve(clean)
        max_dd = float(dd.min()) if not dd.empty else np.nan
        rd_score = total_return / abs(max_dd) if max_dd and not pd.isna(max_dd) else np.nan
        yr = yearly[col].dropna() if col in yearly.columns else pd.Series(dtype=float)
        nifty_yr = yearly["NIFTY_BUY_HOLD"].reindex(yr.index) if "NIFTY_BUY_HOLD" in yearly.columns else pd.Series(dtype=float)
        gold_yr = yearly["GOLD_BUY_HOLD"].reindex(yr.index) if "GOLD_BUY_HOLD" in yearly.columns else pd.Series(dtype=float)
        sleeve_yr = yearly["DEFENSIVE_SLEEVE_BUY_HOLD"].reindex(yr.index) if "DEFENSIVE_SLEEVE_BUY_HOLD" in yearly.columns else pd.Series(dtype=float)
        nifty_aligned = normalize_curve(benchmark_nifty.reindex(clean.index).ffill().dropna())
        gold_aligned = normalize_curve(benchmark_gold.reindex(clean.index).ffill().dropna())
        sleeve_aligned = normalize_curve(benchmark_sleeve.reindex(clean.index).ffill().dropna())
        nifty_total = total_return_pct(nifty_aligned) if not nifty_aligned.empty else np.nan
        gold_total = total_return_pct(gold_aligned) if not gold_aligned.empty else np.nan
        sleeve_total = total_return_pct(sleeve_aligned) if not sleeve_aligned.empty else np.nan
        exposure = exposure_map.get(col, pd.Series(dtype=float)).reindex(clean.index).ffill()
        rows.append(
            {
                "variant": col,
                "total_return_pct": round(total_return, 2),
                "cagr_pct": round(cagr, 2) if not pd.isna(cagr) else np.nan,
                "max_drawdown_pct": round(max_dd, 2),
                "return_drawdown_score": round(rd_score, 3) if not pd.isna(rd_score) else np.nan,
                "return_2022_pct": round(float(yr.get(2022, np.nan)), 2) if not pd.isna(yr.get(2022, np.nan)) else np.nan,
                "return_2023_pct": round(float(yr.get(2023, np.nan)), 2) if not pd.isna(yr.get(2023, np.nan)) else np.nan,
                "return_2024_pct": round(float(yr.get(2024, np.nan)), 2) if not pd.isna(yr.get(2024, np.nan)) else np.nan,
                "return_2025_pct": round(float(yr.get(2025, np.nan)), 2) if not pd.isna(yr.get(2025, np.nan)) else np.nan,
                "years_beating_nifty": int((yr > nifty_yr).sum()) if not nifty_yr.empty else 0,
                "years_beating_defensive_sleeve": int((yr > sleeve_yr).sum()) if not sleeve_yr.empty else 0,
                "years_beating_gold": int((yr > gold_yr).sum()) if not gold_yr.empty else 0,
                "excess_return_vs_nifty_pct": round(total_return - nifty_total, 2) if not pd.isna(nifty_total) else np.nan,
                "excess_return_vs_defensive_sleeve_pct": round(total_return - sleeve_total, 2) if not pd.isna(sleeve_total) else np.nan,
                "excess_return_vs_gold_pct": round(total_return - gold_total, 2) if not pd.isna(gold_total) else np.nan,
                "worst_year_pct": round(float(yr.min()), 2) if not yr.empty else np.nan,
                "best_year_pct": round(float(yr.max()), 2) if not yr.empty else np.nan,
                "average_exposure_pct": round(float(exposure.mean()), 2) if not exposure.dropna().empty else np.nan,
            }
        )
    return pd.DataFrame(rows)


def build_benchmark_period_curves(nifty: CurveLoadResult, gold: CurveLoadResult, defensive_sleeve: CurveLoadResult) -> pd.DataFrame:
    pieces: list[pd.Series] = []
    for item in [nifty, gold, defensive_sleeve]:
        if item.curve is not None and not item.curve.empty:
            pieces.append(normalize_curve(item.curve).rename(item.name))
    if not pieces:
        return pd.DataFrame()
    return pd.concat(pieces, axis=1).sort_index().dropna(how="all")


def build_basic_exposure_map(curves: pd.DataFrame) -> dict[str, pd.Series]:
    return {col: pd.Series(100.0, index=curves.index) for col in curves.columns}


def plot_state_timeline_v03(allocation: pd.DataFrame, out_path: Path) -> None:
    if allocation.empty:
        return
    state_order = {
        "NO_NEW_ENTRIES": 0,
        "DEFENSIVE_CASH": 1,
        "REDUCED_EXPOSURE": 2,
        "NORMAL_RISK_ON": 3,
    }
    codes = allocation["applied_state"].map(state_order).fillna(3)
    if HAS_MATPLOTLIB and plt is not None:
        fig, ax1 = plt.subplots(figsize=(13, 4.8))
        ax1.step(codes.index, codes.values, where="post", color="#6f42c1", label="Applied defensive state")
        ax1.set_yticks(list(state_order.values()))
        ax1.set_yticklabels(list(state_order.keys()))
        ax1.set_ylim(-0.3, 3.3)
        ax1.grid(True, alpha=0.25)
        ax1.set_xlabel("Date")
        ax1.set_title("Full System v0.3 - Defensive State Timeline")

        ax2 = ax1.twinx()
        ax2.plot(allocation.index, allocation["exposure_pct"], color="#0f766e", alpha=0.55, label="Router exposure %")
        ax2.set_ylabel("Router exposure (%)")
        ax2.set_ylim(0, 105)
        fig.tight_layout()
        plt.savefig(out_path, dpi=150)
        plt.close()
        return
    fallback = pd.DataFrame({"state_code": codes, "exposure_pct": allocation["exposure_pct"]}, index=allocation.index)
    write_simple_line_png(fallback, out_path)


def write_v03_html(
    trust_level: str,
    summary: pd.DataFrame,
    agent_audit: pd.DataFrame,
    data_availability: pd.DataFrame,
    corporate_action_audit: pd.DataFrame,
    out_path: Path,
) -> None:
    router = summary[summary["variant"] == "FULL_SYSTEM_V0_3_ROUTER"]
    router_line = ""
    if not router.empty:
        row = router.iloc[0]
        router_line = f"Return {row['total_return_pct']}%, Max DD {row['max_drawdown_pct']}%"
    agent_table = agent_audit.to_html(index=False, escape=True) if not agent_audit.empty else "<p>No agent audit rows available.</p>"
    availability_table = data_availability.to_html(index=False, escape=True) if not data_availability.empty else "<p>No data availability rows available.</p>"
    corporate_table = corporate_action_audit.to_html(index=False, escape=True) if not corporate_action_audit.empty else "<p>No corporate-action audit rows available.</p>"
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Full System Historical Replay v0.3</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 28px; line-height: 1.45; color: #1f2933; }}
    h1, h2 {{ color: #0f172a; }}
    .badge {{ display: inline-block; padding: 4px 10px; border-radius: 12px; background: #eef2ff; }}
    img {{ max-width: 100%; border: 1px solid #d9e2ec; margin: 12px 0 28px; }}
    table {{ border-collapse: collapse; width: 100%; font-size: 13px; margin: 12px 0 28px; }}
    th, td {{ border: 1px solid #d9e2ec; padding: 8px; vertical-align: top; }}
    th {{ background: #f8fafc; }}
  </style>
</head>
<body>
  <h1>Full System Historical Replay v0.3</h1>
  <p><strong>Trust level:</strong> <span class="badge">{trust_level}</span></p>
  <p><strong>Router:</strong> <span class="badge">{router_line}</span></p>
  <h2>Data Coverage</h2>
  {availability_table}
  <h2>Dividend, Split, and Corporate Action Handling</h2>
  {corporate_table}
  <h2>Agents and Guardrails</h2>
  <p>Only price-derived regime, volatility, defensive state, component curves, and the defensive sleeve affect historical returns.</p>
  {agent_table}
  <h2>Equity Curve</h2>
  <img src="full_system_v0_3_equity_curve.png" alt="Full system v0.3 equity curve">
  <h2>Drawdown Curve</h2>
  <img src="full_system_v0_3_drawdown_curve.png" alt="Full system v0.3 drawdown curve">
  <h2>State Timeline</h2>
  <img src="full_system_v0_3_state_timeline.png" alt="Full system v0.3 state timeline">
  <p><em>Research-only. No live trading, broker routing, or production state mutation.</em></p>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")


def write_v03_report(
    audit: pd.DataFrame,
    agent_audit: pd.DataFrame,
    data_availability: pd.DataFrame,
    corporate_action_audit: pd.DataFrame,
    benchmark_summary: pd.DataFrame,
    benchmark_yearly: pd.DataFrame,
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    chart_validation: pd.DataFrame,
    allocation: pd.DataFrame,
    trust_level: str,
    requested_start: pd.Timestamp,
    requested_end: pd.Timestamp,
    common_start: pd.Timestamp,
    common_end: pd.Timestamp,
    out_path: Path,
) -> None:
    router = summary[summary["variant"] == "FULL_SYSTEM_V0_3_ROUTER"]
    nifty = summary[summary["variant"] == "NIFTY_BUY_HOLD"]
    gold = summary[summary["variant"] == "GOLD_BUY_HOLD"]
    sleeve = summary[summary["variant"] == "DEFENSIVE_SLEEVE_BUY_HOLD"]
    router_row = router.iloc[0].to_dict() if not router.empty else {}
    nifty_row = nifty.iloc[0].to_dict() if not nifty.empty else {}
    gold_row = gold.iloc[0].to_dict() if not gold.empty else {}
    sleeve_row = sleeve.iloc[0].to_dict() if not sleeve.empty else {}
    beats_nifty = bool(router_row and router_row.get("excess_return_vs_nifty_pct", np.nan) > 0)
    beats_gold = bool(router_row and router_row.get("excess_return_vs_gold_pct", np.nan) > 0)
    sleeve_gap = (
        router_row.get("total_return_pct", np.nan) - sleeve_row.get("total_return_pct", np.nan)
        if router_row and sleeve_row
        else np.nan
    )
    risk_adjusted = ""
    if router_row:
        risk_adjusted = (
            f"Router return/drawdown score {router_row.get('return_drawdown_score')} "
            f"versus NIFTY {nifty_row.get('return_drawdown_score', 'N/A')} and Gold {gold_row.get('return_drawdown_score', 'N/A')}."
        )

    state_counts = allocation["applied_state"].value_counts().rename_axis("state").reset_index(name="days") if not allocation.empty else pd.DataFrame()
    lines = [
        "# Full System Historical Replay v0.3",
        "",
        "## 1. Executive Verdict",
        f"FULL_SYSTEM_V0_3_ROUTER is a mixed-frequency research replay with trust level **{trust_level}**.",
        f"Router total return: **{router_row.get('total_return_pct', 'N/A')}%**. Router max drawdown: **{router_row.get('max_drawdown_pct', 'N/A')}%**.",
        "",
        "## 2. What Changed From v0.1/v0.2",
        "v0.1 combined C466 Defensive Overlay and Low-Vol Sector Rotation, but missed Pool B. v0.2 established the design gap. v0.3 includes the production-faithful research Pool B curve and routes capital by defensive cash state.",
        "",
        "## 2A. Correction: Defensive State Uses Gold + Bharat Bond, Not Cash",
        "`DEFENSIVE_CASH` remains the state name, but the allocation destination is now `DEFENSIVE_SLEEVE`: 70% Gold / GOLDBEES and 30% Bharat Bond ETF. The previous cash-only version understated the actual protection design because it ignored the return stream from the defensive ETF sleeve. This also makes the Gold comparison more nuanced: Gold is both a standalone benchmark and a 70% component of the defensive sleeve.",
        "",
        "## 3. Input Source Audit Table",
        markdown_table(audit),
        "",
        "## 4. Backtest Window and Data Coverage",
        f"Requested period: **{requested_start.strftime('%Y-%m-%d')} to {requested_end.strftime('%Y-%m-%d')}**.",
        f"Actual full-system common component period: **{common_start.strftime('%Y-%m-%d')} to {common_end.strftime('%Y-%m-%d')}**.",
        "The benchmark-only layer can cover the broader requested window when benchmark data exists. The full-system replay starts at the latest common valid component date, so no component is silently forward-filled into fake early history.",
        "",
        markdown_table(data_availability),
        "",
        "## 5. Benchmark-Only Period Summary",
        "This section covers NIFTY, Gold, and the 70/30 defensive sleeve over their available requested-window history. If Bharat Bond starts after 2016, the sleeve begins at the actual Bharat Bond availability date rather than being fabricated backward.",
        "",
        markdown_table(benchmark_summary),
        "",
        "## 6. Benchmark-Only Yearly Returns",
        markdown_table(benchmark_yearly),
        "",
        "## 7. Dividend, Split, and Corporate Action Handling",
        "Adjusted OHLCV is used as the research proxy where yfinance `auto_adjust=True` or adjusted local/report curves are used. Dividends are **not** explicitly booked as cash unless the source component already did so internally. Splits are handled through adjusted OHLCV where available, but still require guardrail checks before final certification. Corporate Action/Data Guard is treated as an approximation unless point-in-time corporate-action reports exist for each historical date.",
        "",
        markdown_table(corporate_action_audit),
        "",
        "## 8. Why Pool B Inclusion Matters",
        "Pool B is the bear/correction mean-reversion component. Without it, the replay overstates dependence on breakout/sector behavior and understates the system's intended defensive complement.",
        "",
        "## 9. Router Rules",
        "- NORMAL_RISK_ON: 60% C466 Defensive, 30% Low-Vol Sector, 10% Defensive Sleeve.",
        "- REDUCED_EXPOSURE: 30% C466 Defensive, 20% Low-Vol Sector, 20% Pool B, 30% Defensive Sleeve.",
        "- DEFENSIVE_CASH: 70% Defensive Sleeve, 20% Pool B, 10% Low-Vol Sector.",
        "- NO_NEW_ENTRIES: 100% Defensive Sleeve; no risky equity entries.",
        "- The router applies prior-day defensive state to the next curve return to reduce lookahead risk.",
        "- The router uses only price-derived regime, volatility, defensive state, available component curves, and the defensive sleeve.",
        "",
        "## 10. Agents and Guardrails in This Replay",
        "Deterministic price-derived agents can be replayed or approximated because their inputs are historical prices and historical state files. Current-data agents are annotation-only because using today's fundamentals, valuation, or LLM judgement in an old trade would create lookahead bias. Sentiment/news is not replayed because no deep point-in-time headline dataset is available. Fundamental Scorecard v2, Reverse DCF, Sentiment, and AI Review do **not** alter v0.3 historical returns.",
        "",
        markdown_table(agent_audit),
        "",
        "## 11. Common-Period Variant Summary Table",
        markdown_table(summary),
        "",
        "## 12. Common-Period Year-By-Year Table",
        markdown_table(yearly),
        "",
        "## 13. 2022 Analysis",
        f"Router 2022 return: **{router_row.get('return_2022_pct', 'N/A')}%**. This year matters because Pool B is designed to help during bear/correction environments.",
        "",
        "## 14. 2023 Upside Retention",
        f"Router 2023 return: **{router_row.get('return_2023_pct', 'N/A')}%**. Compare this with component-only curves to see how much upside the state router retains.",
        "",
        "## 15. Drawdown Analysis",
        f"Router max drawdown: **{router_row.get('max_drawdown_pct', 'N/A')}%**. NIFTY max drawdown: **{nifty_row.get('max_drawdown_pct', 'N/A')}%**. Gold max drawdown: **{gold_row.get('max_drawdown_pct', 'N/A')}%**.",
        "",
        "## 16. NIFTY Comparison",
        f"Router excess return versus NIFTY: **{router_row.get('excess_return_vs_nifty_pct', 'N/A')}%**. Beats NIFTY: **{beats_nifty}**.",
        "",
        "## 17. Gold Comparison",
        f"Router excess return versus Gold: **{router_row.get('excess_return_vs_gold_pct', 'N/A')}%**. Beats Gold: **{beats_gold}**.",
        "",
        "## 17A. Defensive Sleeve Comparison",
        f"Defensive Sleeve total return: **{sleeve_row.get('total_return_pct', 'N/A')}%**. Defensive Sleeve max drawdown: **{sleeve_row.get('max_drawdown_pct', 'N/A')}%**. Router return minus defensive sleeve return: **{round(sleeve_gap, 2) if not pd.isna(sleeve_gap) else 'N/A'}%**.",
        "",
        "## 18. Risk-Adjusted Performance",
        risk_adjusted,
        "",
        "## 19. Component Contribution Interpretation",
        "C466 carries clean-trend participation, Pool B contributes correction/bear-market mean reversion, Low-Vol Sector Rotation adds choppy-market leadership exposure, and the Gold/Bharat Bond defensive sleeve replaces idle cash during defensive states.",
        "",
        "## 20. Defensive State Mix",
        markdown_table(state_counts),
        "",
        "## 21. State Allocation Sample",
        markdown_table(allocation.reset_index().tail(20)),
        "",
        "## 22. Chart Validation",
        markdown_table(chart_validation),
        "",
        "## 23. Major Limitations",
        "- Mixed frequency: C466 and Pool B are daily/event curves, while Low-Vol Sector Rotation is monthly true and forward-filled.",
        "- Pool B is research-grade production-faithful replay, not final certified production history.",
        "- Bharat Bond ETF data quality is explicitly audited; if unavailable the defensive sleeve is labeled `PARTIAL_GOLD_ONLY`.",
        "- Current universe and adjusted OHLCV can still introduce survivorship/corporate-action assumptions.",
        "- No point-in-time fundamentals or valuation discipline is included.",
        "- LLM review agents, current-data fundamentals, Reverse DCF, and sentiment/news filters are not used as historical gates or alpha inputs.",
        "",
        "## 24. Trust Level",
        f"**{trust_level}**. HIGH would require all curves to be true daily production-faithful curves. This v0.3 replay is mixed frequency but built from real component curves, so MEDIUM is the maximum appropriate rating.",
        "",
        "## 25. Next Tasks",
        "- Production-certify the Pool B simulator against live scanner behavior.",
        "- Add Gold as a possible defensive allocation candidate, not only a benchmark.",
        "- Create a daily sector rotation curve if possible.",
        "- Add point-in-time fundamentals/valuation discipline.",
        "- Extend the backtest further if clean historical data allows.",
        "",
        "> Research-only disclaimer: this script does not place orders, call execution_router, mutate production JSON state, or change Pool A/Pool B logic.",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def write_v04_html(
    trust_level: str,
    summary: pd.DataFrame,
    out_path: Path,
) -> None:
    router = summary[summary["variant"] == "FULL_SYSTEM_V0_4_ROUTER"]
    router_line = ""
    if not router.empty:
        row = router.iloc[0]
        router_line = f"Return {row['total_return_pct']}%, Max DD {row['max_drawdown_pct']}%"
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Full System Historical Replay v0.4</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 28px; line-height: 1.45; color: #1f2933; }}
    h1, h2 {{ color: #0f172a; }}
    .badge {{ display: inline-block; padding: 4px 10px; border-radius: 12px; background: #eef2ff; }}
    img {{ max-width: 100%; border: 1px solid #d9e2ec; margin: 12px 0 28px; }}
  </style>
</head>
<body>
  <h1>Full System Historical Replay v0.4</h1>
  <p><strong>Status:</strong> <span class="badge">Research replay</span></p>
  <p><strong>Trust level:</strong> <span class="badge">{trust_level}</span></p>
  <p><strong>Router:</strong> {router_line}</p>
  <h2>Equity Curve</h2>
  <img src="full_system_v0_4_equity_curve.png" alt="Full system v0.4 equity curve">
  <h2>Drawdown Curve</h2>
  <img src="full_system_v0_4_drawdown_curve.png" alt="Full system v0.4 drawdown curve">
  <h2>State Timeline</h2>
  <img src="full_system_v0_4_state_timeline.png" alt="Full system v0.4 state timeline">
  <p><em>Research-only. No live trading, broker routing, or production state mutation.</em></p>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")


def write_v04_report(
    audit: pd.DataFrame,
    agent_audit: pd.DataFrame,
    curves: pd.DataFrame,
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    chart_validation: pd.DataFrame,
    allocation: pd.DataFrame,
    trust_level: str,
    common_start: pd.Timestamp,
    common_end: pd.Timestamp,
    out_path: Path,
) -> None:
    router = summary[summary["variant"] == "FULL_SYSTEM_V0_4_ROUTER"]
    nifty = summary[summary["variant"] == "NIFTY_BUY_HOLD"]
    gold = summary[summary["variant"] == "GOLD_BUY_HOLD"]
    sleeve = summary[summary["variant"] == "DEFENSIVE_SLEEVE_BUY_HOLD"]
    old_pool = summary[summary["variant"] == "OLD_POOL_A_CHAMPION_ONLY"]
    previous = summary[summary["variant"] == "PREVIOUS_V0_3_ROUTER"]
    router_row = router.iloc[0].to_dict() if not router.empty else {}
    nifty_row = nifty.iloc[0].to_dict() if not nifty.empty else {}
    gold_row = gold.iloc[0].to_dict() if not gold.empty else {}
    sleeve_row = sleeve.iloc[0].to_dict() if not sleeve.empty else {}
    old_row = old_pool.iloc[0].to_dict() if not old_pool.empty else {}
    previous_row = previous.iloc[0].to_dict() if not previous.empty else {}

    beats = {
        "NIFTY": bool(router_row and router_row.get("excess_return_vs_nifty_pct", np.nan) > 0),
        "Gold": bool(router_row and router_row.get("excess_return_vs_gold_pct", np.nan) > 0),
        "Defensive Sleeve": bool(router_row and router_row.get("excess_return_vs_defensive_sleeve_pct", np.nan) > 0),
        "Old Pool A": bool(
            router_row
            and old_row
            and router_row.get("total_return_pct", np.nan) > old_row.get("total_return_pct", np.nan)
        ),
    }
    v03_delta = (
        router_row.get("total_return_pct", np.nan) - previous_row.get("total_return_pct", np.nan)
        if router_row and previous_row
        else np.nan
    )
    v03_common_line = "Previous v0.3 router unavailable for direct overlap comparison."
    if {"FULL_SYSTEM_V0_4_ROUTER", "PREVIOUS_V0_3_ROUTER"}.issubset(curves.columns):
        overlap = curves[["FULL_SYSTEM_V0_4_ROUTER", "PREVIOUS_V0_3_ROUTER"]].dropna()
        if not overlap.empty:
            overlap_returns = (overlap.iloc[-1] / overlap.iloc[0] - 1.0) * 100.0
            overlap_gap = overlap_returns["FULL_SYSTEM_V0_4_ROUTER"] - overlap_returns["PREVIOUS_V0_3_ROUTER"]
            v03_common_line = (
                f"Direct overlap period: **{overlap.index.min().strftime('%Y-%m-%d')} to "
                f"{overlap.index.max().strftime('%Y-%m-%d')}**. "
                f"v0.4 return on that overlap: **{overlap_returns['FULL_SYSTEM_V0_4_ROUTER']:.2f}%**. "
                f"v0.3 return: **{overlap_returns['PREVIOUS_V0_3_ROUTER']:.2f}%**. "
                f"Overlap gap: **{overlap_gap:.2f}%**."
            )
    state_counts = allocation["applied_state"].value_counts().rename_axis("state").reset_index(name="days") if not allocation.empty else pd.DataFrame()

    lines = [
        "# Full System Historical Replay v0.4",
        "",
        "## 1. Executive Verdict",
        f"FULL_SYSTEM_V0_4_ROUTER is a mixed-frequency research replay with trust level **{trust_level}**.",
        f"Router total return: **{router_row.get('total_return_pct', 'N/A')}%**. Router max drawdown: **{router_row.get('max_drawdown_pct', 'N/A')}%**.",
        "",
        "## 2. What Changed From v0.3",
        "v0.4 replaces C466 as the primary Pool A sleeve with `OLD_POOL_A_CHAMPION_EXACT_REPLAY`. C466 remains a challenger/satellite outside this router because the old champion replay now matches the original walk-forward record exactly.",
        "",
        "## 3. Why Replacing C466 Matters",
        "The old Pool A Champion preserves the proven edge: ranked probability entries, SMA200-aware probability thresholds, ATR risk sizing, volume veto, max position/capital caps, and hard TP/SL/time exits. This is now the correct Pool A research sleeve for full-system replay.",
        "",
        "## 4. Input Source Audit Table",
        markdown_table(audit),
        "",
        "## 5. Actual Common Period",
        f"Common valid component period: **{common_start.strftime('%Y-%m-%d')} to {common_end.strftime('%Y-%m-%d')}**. No early history was faked.",
        "",
        "## 6. Router Rules",
        "- NORMAL_RISK_ON: 70% Old Pool A Champion, 20% Low-Vol Sector, 10% Defensive Sleeve.",
        "- REDUCED_EXPOSURE: 40% Old Pool A Champion, 20% Pool B Recovery, 10% Low-Vol Sector, 30% Defensive Sleeve.",
        "- DEFENSIVE_CASH: 20% Pool B Recovery, 10% Low-Vol Sector, 70% Defensive Sleeve.",
        "- NO_NEW_ENTRIES: 100% Defensive Sleeve.",
        "- The router applies the prior-day defensive state to reduce same-day lookahead risk.",
        "",
        "## 7. Variant Summary Table",
        markdown_table(summary),
        "",
        "## 8. Yearly Returns Table",
        markdown_table(yearly),
        "",
        "## 9. 2022 Analysis",
        f"Router 2022 return: **{router_row.get('return_2022_pct', 'N/A')}%**. Old Pool A 2022 return: **{old_row.get('return_2022_pct', 'N/A')}%**. Pool B and the defensive sleeve are included specifically to help weak-bull/correction years.",
        "",
        "## 10. 2023 Upside Retention",
        f"Router 2023 return: **{router_row.get('return_2023_pct', 'N/A')}%**. Old Pool A 2023 return: **{old_row.get('return_2023_pct', 'N/A')}%**.",
        "",
        "## 11. Drawdown Analysis",
        f"Router max drawdown: **{router_row.get('max_drawdown_pct', 'N/A')}%**. Old Pool A max drawdown: **{old_row.get('max_drawdown_pct', 'N/A')}%**. NIFTY max drawdown: **{nifty_row.get('max_drawdown_pct', 'N/A')}%**.",
        "",
        "## 12. Benchmark Comparisons",
        f"Beats NIFTY: **{beats['NIFTY']}**. Beats Gold: **{beats['Gold']}**. Beats Defensive Sleeve: **{beats['Defensive Sleeve']}**. Beats Old Pool A alone: **{beats['Old Pool A']}**.",
        "",
        "## 13. Defensive Sleeve Comparison",
        f"Defensive Sleeve total return: **{sleeve_row.get('total_return_pct', 'N/A')}%**. Defensive Sleeve max drawdown: **{sleeve_row.get('max_drawdown_pct', 'N/A')}%**.",
        "",
        "## 14. v0.3 Comparison",
        f"Previous v0.3 router total return on its available span: **{previous_row.get('total_return_pct', 'N/A')}%**. Full-span v0.4 minus available-span v0.3 return gap: **{round(v03_delta, 2) if not pd.isna(v03_delta) else 'N/A'}%**.",
        v03_common_line,
        "",
        "## 15. Component Contribution Interpretation",
        "Old Pool A supplies the proven probability-ranked momentum sleeve. Pool B adds bear/correction mean reversion. Low-Vol Sector Rotation adds monthly choppy-market leadership exposure. The Gold/Bharat Bond defensive sleeve replaces idle cash during defensive states.",
        "",
        "## 16. Agents and Guardrails in This Replay",
        "The agent/guardrail treatment from v0.3 is retained: deterministic price-derived regime/volatility components can be replayed or approximated; current fundamentals, Reverse DCF, sentiment, and LLM review are annotation-only or excluded from returns to avoid lookahead bias.",
        "",
        markdown_table(agent_audit),
        "",
        "## 17. Defensive State Mix",
        markdown_table(state_counts),
        "",
        "## 18. State Allocation Sample",
        markdown_table(allocation.reset_index().tail(20)),
        "",
        "## 19. Chart Validation",
        markdown_table(chart_validation),
        "",
        "## 20. Limitations",
        "- Mixed frequency remains: Old Pool A and Pool B are daily curves; Low-Vol Sector Rotation is monthly true and forward-filled.",
        "- Pool B is research-grade and still needs production certification.",
        "- Benchmark and ETF curves use adjusted-price research assumptions; dividends are not explicitly booked unless embedded in the source data.",
        "- No point-in-time fundamentals or valuation are used.",
        "- LLM/news agents are excluded from historical returns.",
        "",
        "## 21. Trust Level",
        f"**{trust_level}**. HIGH is not allowed here because the replay mixes daily and monthly component curves and Pool B is research-grade.",
        "",
        "## 22. Next Tasks",
        "- Run a v0.4 router sweep using Old Pool A Champion.",
        "- Test defensive sleeve allocation variations.",
        "- Certify Pool B production replay.",
        "- Create a daily sector rotation curve.",
        "",
        "> Research-only disclaimer: this script does not place orders, call execution_router, mutate production JSON state, or change Pool A/Pool B logic.",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def write_v05_html(
    trust_level: str,
    summary: pd.DataFrame,
    out_path: Path,
) -> None:
    router = summary[summary["variant"] == "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER"]
    router_line = ""
    if not router.empty:
        row = router.iloc[0]
        router_line = f"Return {row['total_return_pct']}%, Max DD {row['max_drawdown_pct']}%"
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Full System Historical Replay v0.5</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 28px; line-height: 1.45; color: #1f2933; }}
    h1, h2 {{ color: #0f172a; }}
    .badge {{ display: inline-block; padding: 4px 10px; border-radius: 12px; background: #eef2ff; }}
    img {{ max-width: 100%; border: 1px solid #d9e2ec; margin: 12px 0 28px; }}
  </style>
</head>
<body>
  <h1>Full System Historical Replay v0.5</h1>
  <p><strong>Status:</strong> <span class="badge">Research replay with Strategy Health gating</span></p>
  <p><strong>Trust level:</strong> <span class="badge">{trust_level}</span></p>
  <p><strong>Router:</strong> {router_line}</p>
  <h2>Equity Curve</h2>
  <img src="full_system_v0_5_equity_curve.png" alt="Full system v0.5 equity curve">
  <h2>Drawdown Curve</h2>
  <img src="full_system_v0_5_drawdown_curve.png" alt="Full system v0.5 drawdown curve">
  <h2>State Timeline</h2>
  <img src="full_system_v0_5_state_timeline.png" alt="Full system v0.5 state timeline">
  <p><em>Research-only. No live trading, broker routing, or production state mutation.</em></p>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")


def write_v05_report(
    audit: pd.DataFrame,
    agent_audit: pd.DataFrame,
    health_snapshot: pd.DataFrame,
    health_audit: pd.DataFrame,
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    chart_validation: pd.DataFrame,
    allocation: pd.DataFrame,
    trust_level: str,
    common_start: pd.Timestamp,
    common_end: pd.Timestamp,
    out_path: Path,
) -> None:
    def row_dict(variant: str) -> dict[str, Any]:
        row = summary[summary["variant"] == variant]
        return row.iloc[0].to_dict() if not row.empty else {}

    router_row = row_dict("FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER")
    v04_row = row_dict("FULL_SYSTEM_V0_4_ROUTER")
    old_row = row_dict("OLD_POOL_A_CHAMPION_ONLY")
    sleeve_row = row_dict("DEFENSIVE_SLEEVE_ONLY")
    nifty_row = row_dict("NIFTY_BUY_HOLD")
    gold_row = row_dict("GOLD_BUY_HOLD")

    def total(row: dict[str, Any]) -> float:
        return float(row.get("total_return_pct", np.nan)) if row else np.nan

    def max_dd(row: dict[str, Any]) -> float:
        return float(row.get("max_drawdown_pct", np.nan)) if row else np.nan

    beats_nifty = bool(router_row and total(router_row) > total(nifty_row))
    beats_gold = bool(router_row and total(router_row) > total(gold_row))
    beats_sleeve = bool(router_row and total(router_row) > total(sleeve_row))
    beats_old = bool(router_row and total(router_row) > total(old_row))
    beats_v04 = bool(router_row and total(router_row) > total(v04_row))
    dd_vs_old = max_dd(router_row) - max_dd(old_row) if router_row and old_row else np.nan
    dd_vs_v04 = max_dd(router_row) - max_dd(v04_row) if router_row and v04_row else np.nan
    return_vs_v04 = total(router_row) - total(v04_row) if router_row and v04_row else np.nan

    allocation_example_cols = [
        "desired_old_pool_a_weight",
        "desired_pool_b_weight",
        "desired_low_vol_sector_weight",
        "desired_defensive_sleeve_weight",
        "old_pool_a_weight",
        "pool_b_weight",
        "low_vol_sector_weight",
        "defensive_sleeve_weight",
        "cash_weight",
    ]
    allocation_examples = pd.DataFrame()
    if not allocation.empty:
        allocation_examples = allocation.groupby("applied_state")[allocation_example_cols].mean().reset_index()
        for col in allocation_example_cols:
            allocation_examples[col] = (allocation_examples[col] * 100.0).round(2)

    health_cols = [
        "engine_name",
        "health_status",
        "router_permission",
        "data_quality_level",
        "total_return_pct",
        "max_drawdown_pct",
        "reason_codes",
    ]
    health_snapshot_display = health_snapshot[[col for col in health_cols if col in health_snapshot.columns]].copy()
    capped = health_audit[health_audit["capped_or_excluded"] == True] if not health_audit.empty else pd.DataFrame()  # noqa: E712
    excluded = health_audit[
        health_audit["health_status"].astype(str).isin(["RESEARCH_ONLY", "DISABLED"])
    ] if not health_audit.empty else pd.DataFrame()

    risk_line = "Health gating impact could not be classified."
    if router_row and v04_row:
        if return_vs_v04 >= 0 and dd_vs_v04 >= 0:
            risk_line = "Health gating improved or preserved return while improving drawdown versus v0.4."
        elif return_vs_v04 < 0 and dd_vs_v04 >= 0:
            risk_line = "Health gating reduced risk but constrained return versus v0.4."
        elif return_vs_v04 >= 0 and dd_vs_v04 < 0:
            risk_line = "Health gating improved return but increased drawdown versus v0.4."
        else:
            risk_line = "Health gating constrained return and did not improve drawdown versus v0.4."

    state_counts = allocation["applied_state"].value_counts().rename_axis("state").reset_index(name="days") if not allocation.empty else pd.DataFrame()

    lines = [
        "# Full System Historical Replay v0.5",
        "",
        "## 1. Executive Verdict",
        f"FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER is a research replay with Strategy Health Monitor permissions applied. Trust level: **{trust_level}**.",
        f"Router total return: **{router_row.get('total_return_pct', 'N/A')}%**. Router max drawdown: **{router_row.get('max_drawdown_pct', 'N/A')}%**.",
        risk_line,
        "",
        "## 2. What Changed From v0.4",
        "v0.4 routed capital to all configured sleeves. v0.5 keeps the same desired state router, then applies Strategy Health permissions before capital is allocated.",
        "ACTIVE engines keep normal allocation, WATCH engines are capped at 5%, RESEARCH_ONLY engines receive 0% router capital, DISABLED engines receive 0%, and capped/excluded capital flows to the Defensive Sleeve by default.",
        "",
        "## 3. Strategy Health Snapshot Used",
        markdown_table(health_snapshot_display),
        "",
        "## 4. Health Gating Rules",
        "- ACTIVE: normal allocation allowed.",
        "- REDUCED: capped allocation.",
        "- WATCH: capped at 5% maximum allocation.",
        "- DISABLED: zero allocation.",
        "- RESEARCH_ONLY: reports only, zero router allocation.",
        "- Removed/capped allocation flows to Defensive Sleeve when the sleeve is ACTIVE or REDUCED.",
        "",
        "## 5. Before/After Allocation Examples",
        markdown_table(allocation_examples),
        "",
        "## 6. Health Gating Audit",
        markdown_table(health_audit),
        "",
        "## 7. Variant Summary Table",
        markdown_table(summary),
        "",
        "## 8. Yearly Returns Table",
        markdown_table(yearly),
        "",
        "## 9. 2022 Analysis",
        f"v0.5 2022 return: **{router_row.get('return_2022_pct', 'N/A')}%**. Old Pool A 2022 return: **{old_row.get('return_2022_pct', 'N/A')}%**. Pool B is capped because it is WATCH, so most removed weak-market allocation flows to Defensive Sleeve.",
        "",
        "## 10. 2023 Upside Retention",
        f"v0.5 2023 return: **{router_row.get('return_2023_pct', 'N/A')}%**. Old Pool A 2023 return: **{old_row.get('return_2023_pct', 'N/A')}%**.",
        "",
        "## 11. Drawdown Analysis",
        f"v0.5 max drawdown: **{router_row.get('max_drawdown_pct', 'N/A')}%**. Old Pool A max drawdown: **{old_row.get('max_drawdown_pct', 'N/A')}%**. v0.4 max drawdown: **{v04_row.get('max_drawdown_pct', 'N/A')}%**.",
        f"Drawdown improvement versus Old Pool A: **{round(dd_vs_old, 2) if not pd.isna(dd_vs_old) else 'N/A'} pct points**. Drawdown change versus v0.4: **{round(dd_vs_v04, 2) if not pd.isna(dd_vs_v04) else 'N/A'} pct points**.",
        "",
        "## 12. Benchmark And Router Comparisons",
        f"Beats NIFTY: **{beats_nifty}**. Beats Gold: **{beats_gold}**. Beats Defensive Sleeve: **{beats_sleeve}**. Beats Old Pool A: **{beats_old}**. Beats v0.4 router: **{beats_v04}**.",
        "",
        "## 13. Risk Constraint Interpretation",
        risk_line,
        "If v0.5 lags v0.4, the likely reason is intentional: Low-Vol Sector Rotation is RESEARCH_ONLY and Pool B is capped at WATCH size. This is governance discipline, not a signal rewrite.",
        "",
        "## 14. Engines Blocked Or Capped",
        markdown_table(pd.concat([capped, excluded]).drop_duplicates() if not capped.empty or not excluded.empty else pd.DataFrame()),
        "",
        "## 15. Input Source Audit",
        markdown_table(audit),
        "",
        "## 16. Agents And Guardrails",
        "The v0.3/v0.4 agent treatment is retained. Price-derived regime, volatility, and defensive state inputs can affect routing. Current fundamentals, Reverse DCF, sentiment/news, and LLM review do not alter historical returns because they are not point-in-time safe.",
        markdown_table(agent_audit),
        "",
        "## 17. Defensive State Mix",
        markdown_table(state_counts),
        "",
        "## 18. State Allocation Sample",
        markdown_table(allocation.reset_index().tail(20)),
        "",
        "## 19. Chart Validation",
        markdown_table(chart_validation),
        "",
        "## 20. Limitations",
        "- This is still a research replay, not production trading logic.",
        "- Low-Vol Sector Rotation is monthly true and RESEARCH_ONLY, so it is excluded from v0.5 router capital.",
        "- Pool B Recovery is research-grade and WATCH, so it is capped at 5%.",
        "- Defensive Sleeve uses audited benchmark curves and adjusted-price assumptions; dividends are not separately booked unless embedded in the source.",
        "- No point-in-time fundamentals, valuation, sentiment, or LLM judgement is used as historical alpha.",
        "",
        "## 21. Trust Level",
        f"**{trust_level}**. HIGH is not appropriate because v0.5 still includes mixed-frequency comparison curves and Pool B is not yet production-certified.",
        "",
        "## 22. Next Tasks",
        "- Add rolling Strategy Health Monitor history and dynamic health status updates.",
        "- Certify Pool B replay so POOL_B_RECOVERY can move from WATCH toward ACTIVE.",
        "- Create a daily sector rotation curve so LOW_VOL_SECTOR_ROTATION can move from RESEARCH_ONLY toward WATCH or ACTIVE.",
        "- Build v0.6 dynamic health gating using historical health snapshots rather than a single current snapshot.",
        "",
        "> Research-only disclaimer: this script does not place orders, call execution_router, mutate production JSON state, or change Pool A/Pool B logic.",
        f"\nCommon valid component period: **{common_start.strftime('%Y-%m-%d')} to {common_end.strftime('%Y-%m-%d')}**.",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def write_v05_reallocation_policy_report(
    failure_analysis: pd.DataFrame,
    policy_sweep: pd.DataFrame,
    health_audit: pd.DataFrame,
    out_path: Path,
) -> None:
    if policy_sweep.empty:
        out_path.write_text(
            "# Full System v0.5 Reallocation Policy Analysis\n\n_No policy sweep rows available._\n",
            encoding="utf-8",
        )
        return

    best_return = policy_sweep.loc[policy_sweep["total_return_pct"].idxmax()]
    best_score = policy_sweep.loc[policy_sweep["return_drawdown_score"].idxmax()]
    current = policy_sweep[policy_sweep["policy"] == "REALLOCATE_TO_DEFENSIVE_SLEEVE"]
    cash = policy_sweep[policy_sweep["policy"] == "REALLOCATE_TO_TRUE_CASH"]
    vol_aware = policy_sweep[policy_sweep["policy"] == "VOLATILITY_AWARE_REALLOCATION"]
    by_year = failure_analysis[failure_analysis["record_type"] == "YEAR"] if "record_type" in failure_analysis.columns else pd.DataFrame()
    by_state = failure_analysis[failure_analysis["record_type"] == "STATE"] if "record_type" in failure_analysis.columns else pd.DataFrame()
    year_cols = [
        "year",
        "v0_4_return_pct",
        "v0_5_return_pct",
        "return_diff_v05_minus_v04_pct",
        "v0_4_max_drawdown_pct",
        "v0_5_max_drawdown_pct",
        "drawdown_diff_v05_minus_v04_pct",
        "largest_allocation_change",
        "sleeve_contribution_delta_pct",
        "pool_b_contribution_delta_pct",
        "low_vol_sector_contribution_delta_pct",
    ]
    state_cols = [
        "state",
        "days",
        "v04_old_pool_a_weight_pct",
        "v05_old_pool_a_weight_pct",
        "v04_pool_b_weight_pct",
        "v05_pool_b_weight_pct",
        "v04_low_vol_sector_weight_pct",
        "v05_low_vol_sector_weight_pct",
        "v04_defensive_sleeve_weight_pct",
        "v05_defensive_sleeve_weight_pct",
        "removed_allocation_pct",
        "v04_contribution_pct",
        "v05_contribution_pct",
        "contribution_diff_v05_minus_v04_pct",
    ]
    by_year_display = by_year[[col for col in year_cols if col in by_year.columns]].copy()
    by_state_display = by_state[[col for col in state_cols if col in by_state.columns]].copy()
    low_vol = health_audit[health_audit["engine"] == "LOW_VOL_SECTOR_ROTATION"]
    pool_b = health_audit[health_audit["engine"] == "POOL_B_RECOVERY"]

    current_row = current.iloc[0].to_dict() if not current.empty else {}
    cash_row = cash.iloc[0].to_dict() if not cash.empty else {}
    vol_row = vol_aware.iloc[0].to_dict() if not vol_aware.empty else {}
    best_policy = str(best_score["policy"])
    recommendation = (
        f"Recommended v0.6 candidate: **{best_policy}** as the best return/drawdown policy in this sweep."
    )
    if best_policy == "REALLOCATE_TO_DEFENSIVE_SLEEVE":
        recommendation += " The current destination remains best in this sample, but the sleeve must still be treated as a risk asset."
    elif best_policy == "REALLOCATE_TO_TRUE_CASH":
        recommendation += " This suggests capped research capital should move to true cash when governance removes a sleeve."
    elif "OLD_POOL_A" in best_policy or best_policy == "VOLATILITY_AWARE_REALLOCATION":
        recommendation += " This suggests removed capital should not automatically become defensive-sleeve risk; state-aware routing is preferable."

    lines = [
        "# Full System v0.5 Reallocation Policy Analysis",
        "",
        "## 1. Purpose",
        "Diagnose why Strategy Health gating underperformed v0.4 and test better destinations for allocation removed from capped or excluded engines.",
        "",
        "## 2. Core Finding",
        "**Health gating worked mechanically, but the naive reallocation policy reduced return and did not reduce drawdown.**",
        "The issue was not the health monitor concept. The issue was that removed/capped allocation was pushed mostly into Defensive Sleeve, which is a real risk asset rather than cash.",
        "",
        "## 3. Why v0.5 Worsened",
        f"Current v0.5 policy return: **{current_row.get('total_return_pct', 'N/A')}%** with max DD **{current_row.get('max_drawdown_pct', 'N/A')}%**.",
        "Low-Vol Sector Rotation was excluded because it is RESEARCH_ONLY, and Pool B was capped because it is WATCH. Most of that capital went into Defensive Sleeve.",
        f"Low-Vol actual allocation: **{low_vol.iloc[0]['actual_allocation_avg'] if not low_vol.empty else 'N/A'}%** from desired **{low_vol.iloc[0]['desired_allocation_avg'] if not low_vol.empty else 'N/A'}%**.",
        f"Pool B actual allocation: **{pool_b.iloc[0]['actual_allocation_avg'] if not pool_b.empty else 'N/A'}%** from desired **{pool_b.iloc[0]['desired_allocation_avg'] if not pool_b.empty else 'N/A'}%**.",
        "The largest drag came from losing Low-Vol Sector exposure in high-return years such as 2021 and 2023. The extra Defensive Sleeve helped in 2022 and 2025, but it did not act like cash and did not consistently reduce drawdown.",
        "",
        "## 4. Failure Attribution By Year",
        markdown_table(by_year_display),
        "",
        "## 5. Allocation Audit By State",
        markdown_table(by_state_display),
        "",
        "## 6. Reallocation Policy Sweep",
        markdown_table(policy_sweep),
        "",
        "## 7. Best Total Return Policy",
        markdown_table(pd.DataFrame([best_return])),
        "",
        "## 8. Best Return/Drawdown Policy",
        markdown_table(pd.DataFrame([best_score])),
        "",
        "## 9. Policy Interpretation",
        f"True-cash policy result: **{cash_row.get('total_return_pct', 'N/A')}%**, max DD **{cash_row.get('max_drawdown_pct', 'N/A')}%**.",
        f"Volatility-aware policy result: **{vol_row.get('total_return_pct', 'N/A')}%**, max DD **{vol_row.get('max_drawdown_pct', 'N/A')}%**.",
        "If cash improves drawdown materially, the defensive sleeve was adding risk during removed-allocation periods. If Old Pool A/state-aware reallocation improves return without a large drawdown penalty, governance should preserve alpha exposure in constructive states.",
        "",
        "## 10. Pool B WATCH Cap",
        "The 5% WATCH cap is conservative. It avoids treating research-grade Pool B as production-ready, but it also reduces a component that helped weak-market years in standalone replay. The cap should stay until Pool B is certified, but v0.6 can test separate WATCH caps such as 5%, 10%, and 15% in research.",
        "",
        "## 11. Low-Vol Exclusion",
        "Excluding Low-Vol Sector Rotation likely hurt return because the monthly curve had useful contribution in several years. It should remain RESEARCH_ONLY for governance, but the next technical task is a daily/production-quality curve so it can graduate to WATCH.",
        "",
        "## 12. Defensive Sleeve Treatment",
        "Defensive Sleeve should not be treated as cash. It has its own return stream and drawdown. Reallocated capital sent to it is still risk allocation, just defensive-asset risk.",
        "",
        "## 13. Recommendation",
        recommendation,
        "",
        "## 14. Research-Only Disclaimer",
        "No live trading is enabled. No orders are placed. No broker/execution modules are called. No production JSON state or approved universe file is mutated.",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def write_v06_html(
    trust_level: str,
    summary: pd.DataFrame,
    out_path: Path,
) -> None:
    router = summary[summary["variant"] == "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER"]
    router_line = ""
    if not router.empty:
        row = router.iloc[0]
        router_line = f"Return {row['total_return_pct']}%, Max DD {row['max_drawdown_pct']}%"
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Full System Historical Replay v0.6</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 28px; line-height: 1.45; color: #1f2933; }}
    h1, h2 {{ color: #0f172a; }}
    .badge {{ display: inline-block; padding: 4px 10px; border-radius: 12px; background: #eef2ff; }}
    img {{ max-width: 100%; border: 1px solid #d9e2ec; margin: 12px 0 28px; }}
  </style>
</head>
<body>
  <h1>Full System Historical Replay v0.6</h1>
  <p><strong>Status:</strong> <span class="badge">Research replay with state-aware health gating</span></p>
  <p><strong>Trust level:</strong> <span class="badge">{trust_level}</span></p>
  <p><strong>Router:</strong> {router_line}</p>
  <h2>Equity Curve</h2>
  <img src="full_system_v0_6_equity_curve.png" alt="Full system v0.6 equity curve">
  <h2>Drawdown Curve</h2>
  <img src="full_system_v0_6_drawdown_curve.png" alt="Full system v0.6 drawdown curve">
  <h2>State Timeline</h2>
  <img src="full_system_v0_6_state_timeline.png" alt="Full system v0.6 state timeline">
  <p><em>Research-only. No live trading, broker routing, or production state mutation.</em></p>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")


def write_v07_html(
    trust_level: str,
    summary: pd.DataFrame,
    out_path: Path,
) -> None:
    candidates = summary[summary["variant"].astype(str).str.startswith("FULL_SYSTEM_V0_7")]
    router_line = ""
    if not candidates.empty:
        best = candidates.sort_values("return_drawdown_score", ascending=False).iloc[0]
        router_line = f"{best['variant']}: Return {best['total_return_pct']}%, Max DD {best['max_drawdown_pct']}%"
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Full System Historical Replay v0.7</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 28px; line-height: 1.45; color: #1f2933; }}
    h1, h2 {{ color: #0f172a; }}
    .badge {{ display: inline-block; padding: 4px 10px; border-radius: 12px; background: #eef2ff; }}
    img {{ max-width: 100%; border: 1px solid #d9e2ec; margin: 12px 0 28px; }}
  </style>
</head>
<body>
  <h1>Full System Historical Replay v0.7</h1>
  <p><strong>Status:</strong> <span class="badge">Research replay with HMM advisor/scaler</span></p>
  <p><strong>Trust level:</strong> <span class="badge">{trust_level}</span></p>
  <p><strong>Best v0.7 candidate:</strong> {router_line}</p>
  <h2>Equity Curve</h2>
  <img src="full_system_v0_7_equity_curve.png" alt="Full system v0.7 equity curve">
  <h2>Drawdown Curve</h2>
  <img src="full_system_v0_7_drawdown_curve.png" alt="Full system v0.7 drawdown curve">
  <h2>State Timeline</h2>
  <img src="full_system_v0_7_state_timeline.png" alt="Full system v0.7 state timeline">
  <p><em>Research-only. No live trading, broker routing, or production state mutation.</em></p>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")


def write_v07_report(
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    health_snapshot: pd.DataFrame,
    health_audit: pd.DataFrame,
    hmm_audit: pd.DataFrame,
    allocation: pd.DataFrame,
    chart_validation: pd.DataFrame,
    trust_level: str,
    common_start: pd.Timestamp,
    common_end: pd.Timestamp,
    out_path: Path,
) -> None:
    def row_dict(variant: str) -> dict[str, Any]:
        row = summary[summary["variant"] == variant]
        return row.iloc[0].to_dict() if not row.empty else {}

    v07_candidates = summary[summary["variant"].astype(str).str.startswith("FULL_SYSTEM_V0_7")].copy()
    best = v07_candidates.sort_values("return_drawdown_score", ascending=False).iloc[0].to_dict() if not v07_candidates.empty else {}
    v04 = row_dict("FULL_SYSTEM_V0_4_ROUTER")
    v05 = row_dict("FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER")
    v06 = row_dict("FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER")
    old = row_dict("OLD_POOL_A_CHAMPION_ONLY")
    sleeve = row_dict("DEFENSIVE_SLEEVE_ONLY")
    nifty = row_dict("NIFTY_BUY_HOLD")
    gold = row_dict("GOLD_BUY_HOLD")

    def total(row: dict[str, Any]) -> float:
        return float(row.get("total_return_pct", np.nan)) if row else np.nan

    def max_dd(row: dict[str, Any]) -> float:
        return float(row.get("max_drawdown_pct", np.nan)) if row else np.nan

    comparison_rows = []
    for label, row in [
        ("v0.4", v04),
        ("v0.5", v05),
        ("v0.6", v06),
        ("Old Pool A", old),
        ("Defensive Sleeve", sleeve),
        ("NIFTY", nifty),
        ("Gold", gold),
    ]:
        comparison_rows.append(
            {
                "benchmark": label,
                "best_v0_7_beats_return": bool(best and total(best) > total(row)),
                "return_gap_pct_points": round(total(best) - total(row), 2) if best and row else np.nan,
                "drawdown_improvement_pct_points": round(max_dd(best) - max_dd(row), 2) if best and row else np.nan,
            }
        )
    comparisons = pd.DataFrame(comparison_rows)

    posture_counts = (
        allocation[allocation["variant"] == best.get("variant", "")]
        .groupby("hmm_posture")
        .size()
        .rename_axis("hmm_posture")
        .reset_index(name="days")
        if best
        else pd.DataFrame()
    )
    avg_alloc = pd.DataFrame()
    if best:
        alloc_block = allocation[allocation["variant"] == best["variant"]]
        avg_alloc = (
            alloc_block.groupby("hmm_posture")[
                ["old_pool_a_weight", "pool_b_weight", "low_vol_sector_weight", "defensive_sleeve_weight", "hmm_scaler"]
            ]
            .mean()
            .reset_index()
        )
        for col in ["old_pool_a_weight", "pool_b_weight", "low_vol_sector_weight", "defensive_sleeve_weight"]:
            avg_alloc[col] = (avg_alloc[col] * 100.0).round(2)
        avg_alloc["hmm_scaler"] = avg_alloc["hmm_scaler"].round(4)

    health_display_cols = [
        "engine_name",
        "health_status",
        "router_permission",
        "data_quality_level",
        "reason_codes",
    ]
    health_display = health_snapshot[[col for col in health_display_cols if col in health_snapshot.columns]].copy()
    if "reason_codes" in health_display.columns:
        health_display["reason_codes"] = health_display["reason_codes"].astype(str).str.replace("|", "; ", regex=False)
    health_audit_display = health_audit.copy()
    if "reason_codes" in health_audit_display.columns:
        health_audit_display["reason_codes"] = health_audit_display["reason_codes"].astype(str).str.replace("|", "; ", regex=False)

    lines = [
        "# Full System Historical Replay v0.7",
        "",
        "Research/backtest simulation only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify live Pool A/Pool B execution, or change `approved_universe.json`.",
        "",
        "## 1. Executive Verdict",
        f"Best v0.7 candidate: **{best.get('variant', 'N/A')}**.",
        f"Return: **{best.get('total_return_pct', 'N/A')}%**. Max DD: **{best.get('max_drawdown_pct', 'N/A')}%**. Return/DD: **{best.get('return_drawdown_score', 'N/A')}**.",
        f"Trust level: **{trust_level}**.",
        "",
        "## 2. Why HMM_3_STATE_RECOVERY_SCORE_GE_4 Was Used",
        "`HMM_3_STATE_RECOVERY_SCORE_GE_4` was selected by the robustness audit because it can be reconstructed from persisted base HMM states and recovery features, improves 2023 bull participation, and keeps drawdown better than Old Pool A.",
        "",
        "## 3. Why HMM_3_TRAIN_EXPANDING Was Not Used",
        "`HMM_3_TRAIN_EXPANDING` remains promising, but its daily state/posture curve was not persisted. v0.7 therefore does not use it.",
        "",
        "## 4. HMM Advisor/Scaler Rules",
        "- FULL_RISK: keep risk sleeves unchanged.",
        "- PARTIAL_RISK: normal scaler 0.80, strict scaler 0.60.",
        "- DEFENSIVE_TILT: normal scaler 0.50, strict scaler 0.30.",
        "- RISK_OFF: normal scaler 0.20, strict scaler 0.00.",
        "- HMM only scales Old Pool A, Pool B, and Low-Vol Sector exposure down; reduced exposure moves to Defensive Sleeve.",
        "- HMM does not override Strategy Health permissions.",
        "",
        "## 5. Strategy Health Permissions Used",
        markdown_table(health_display),
        "",
        "## 6. Watch Cap Sweep Result",
        markdown_table(v07_candidates),
        "",
        "## 7. Variant Comparison",
        markdown_table(summary),
        "",
        "## 8. Yearly Returns",
        markdown_table(yearly),
        "",
        "## 9. 2022 Analysis",
        f"Best v0.7 2022 return: **{best.get('return_2022_pct', 'N/A')}%**. v0.4 2022 return: **{v04.get('return_2022_pct', 'N/A')}%**. Old Pool A 2022 return: **{old.get('return_2022_pct', 'N/A')}%**.",
        "",
        "## 10. 2023 Bull Participation Analysis",
        f"Best v0.7 2023 return: **{best.get('return_2023_pct', 'N/A')}%**. The advisor uses the GE4 posture chosen because it raised 2023 participation while remaining reconstructable.",
        markdown_table(posture_counts),
        "",
        "## 11. Drawdown Analysis",
        f"Best v0.7 max DD: **{best.get('max_drawdown_pct', 'N/A')}%**. v0.4: **{v04.get('max_drawdown_pct', 'N/A')}%**. Old Pool A: **{old.get('max_drawdown_pct', 'N/A')}%**.",
        "",
        "## 12. Benchmark Comparison",
        markdown_table(comparisons),
        "",
        "## 13. HMM Advisor Impact",
        "If HMM helped, HMM advisor variants should improve return/DD versus the no-HMM cap-10 variant or reduce drawdown without severe return sacrifice.",
        markdown_table(hmm_audit),
        "",
        "## 14. Average Allocation By HMM Posture",
        markdown_table(avg_alloc),
        "",
        "## 15. Recommended v0.7 Candidate",
        f"Recommended research candidate: **{best.get('variant', 'N/A')}**. This is a research candidate only, not a production router.",
        "",
        "## 16. HMM Advisor Status",
        "HMM should remain **ADVISOR_CANDIDATE**. It should not become a hard gate and should not bypass Strategy Health Monitor.",
        "",
        "## 17. Health Gating Audit",
        markdown_table(health_audit_display),
        "",
        "## 18. Limitations",
        "- Mixed-frequency inherited component curves remain a limitation.",
        "- Pool B is WATCH, not production-certified.",
        "- Low-Vol Sector is WATCH but still not a fully production-certified daily strategy.",
        "- HMM_3_TRAIN_EXPANDING is excluded until daily state/posture curves are persisted.",
        "- Current universe, adjusted OHLCV, and benchmark assumptions are inherited from upstream research.",
        "",
        "## 19. Next Tasks",
        "- P0/P1 roadmap reconciliation audit.",
        "- Turnover/cost sensitivity reporting.",
        "- Data guard rollout.",
        "- Persisted daily curve for HMM_3_TRAIN_EXPANDING before reconsideration.",
        "",
        "## 20. Chart Validation",
        markdown_table(chart_validation),
        "",
        f"Common valid period: **{common_start.strftime('%Y-%m-%d')} to {common_end.strftime('%Y-%m-%d')}**.",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def write_v06_report(
    audit: pd.DataFrame,
    agent_audit: pd.DataFrame,
    health_snapshot: pd.DataFrame,
    health_audit: pd.DataFrame,
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    chart_validation: pd.DataFrame,
    allocation: pd.DataFrame,
    trust_level: str,
    common_start: pd.Timestamp,
    common_end: pd.Timestamp,
    out_path: Path,
) -> None:
    def row_dict(variant: str) -> dict[str, Any]:
        row = summary[summary["variant"] == variant]
        return row.iloc[0].to_dict() if not row.empty else {}

    router_row = row_dict("FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER")
    v05_row = row_dict("FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER")
    v04_row = row_dict("FULL_SYSTEM_V0_4_ROUTER")
    old_row = row_dict("OLD_POOL_A_CHAMPION_ONLY")
    sleeve_row = row_dict("DEFENSIVE_SLEEVE_ONLY")
    nifty_row = row_dict("NIFTY_BUY_HOLD")
    gold_row = row_dict("GOLD_BUY_HOLD")
    split_row = row_dict("SPLIT_50_OLD_POOL_A_50_DEFENSIVE_POLICY")

    def total(row: dict[str, Any]) -> float:
        return float(row.get("total_return_pct", np.nan)) if row else np.nan

    def max_dd(row: dict[str, Any]) -> float:
        return float(row.get("max_drawdown_pct", np.nan)) if row else np.nan

    beats = {
        "v0.5": bool(router_row and total(router_row) > total(v05_row)),
        "v0.4": bool(router_row and total(router_row) > total(v04_row)),
        "Old Pool A": bool(router_row and total(router_row) > total(old_row)),
        "Defensive Sleeve": bool(router_row and total(router_row) > total(sleeve_row)),
        "NIFTY": bool(router_row and total(router_row) > total(nifty_row)),
        "Gold": bool(router_row and total(router_row) > total(gold_row)),
    }
    dd_change_v05 = max_dd(router_row) - max_dd(v05_row) if router_row and v05_row else np.nan
    dd_change_v04 = max_dd(router_row) - max_dd(v04_row) if router_row and v04_row else np.nan
    return_change_v05 = total(router_row) - total(v05_row) if router_row and v05_row else np.nan
    return_change_v04 = total(router_row) - total(v04_row) if router_row and v04_row else np.nan
    governance_baseline = bool(router_row and v05_row and total(router_row) > total(v05_row) and max_dd(router_row) > max_dd(v05_row))

    allocation_example_cols = [
        "desired_old_pool_a_weight",
        "desired_pool_b_weight",
        "desired_low_vol_sector_weight",
        "desired_defensive_sleeve_weight",
        "old_pool_a_weight",
        "pool_b_weight",
        "low_vol_sector_weight",
        "defensive_sleeve_weight",
        "cash_weight",
        "removed_total",
        "reallocated_to_old_pool_a",
        "reallocated_to_defensive_sleeve",
    ]
    allocation_examples = pd.DataFrame()
    if not allocation.empty:
        allocation_examples = allocation.groupby("applied_state")[allocation_example_cols].mean().reset_index()
        for col in allocation_example_cols:
            allocation_examples[col] = (allocation_examples[col] * 100.0).round(2)

    health_cols = [
        "engine_name",
        "health_status",
        "router_permission",
        "data_quality_level",
        "total_return_pct",
        "max_drawdown_pct",
        "reason_codes",
    ]
    health_snapshot_display = health_snapshot[[col for col in health_cols if col in health_snapshot.columns]].copy()
    state_counts = allocation["applied_state"].value_counts().rename_axis("state").reset_index(name="days") if not allocation.empty else pd.DataFrame()

    lines = [
        "# Full System Historical Replay v0.6",
        "",
        "## 1. Executive Verdict",
        f"FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER is a research replay with state-aware health-gated reallocation. Trust level: **{trust_level}**.",
        f"Router total return: **{router_row.get('total_return_pct', 'N/A')}%**. Router max drawdown: **{router_row.get('max_drawdown_pct', 'N/A')}%**.",
        f"Return change versus v0.5: **{round(return_change_v05, 2) if not pd.isna(return_change_v05) else 'N/A'} pct points**. Drawdown change versus v0.5: **{round(dd_change_v05, 2) if not pd.isna(dd_change_v05) else 'N/A'} pct points**.",
        "",
        "## 2. What Changed From v0.5",
        "v0.5 sent removed/capped allocation mostly into Defensive Sleeve. v0.6 keeps Strategy Health gating but reallocates removed capital by state so constructive regimes preserve some Old Pool A exposure.",
        "",
        "## 3. Why Naive v0.5 Failed",
        "Health gating worked mechanically, but naive reallocation reduced return and did not reduce drawdown. Defensive Sleeve is not cash; it is a risk asset with its own drawdown. Excluding Low-Vol Sector also removed upside in 2021 and 2023.",
        "",
        "## 4. State-Aware Reallocation Rules",
        "- NORMAL_RISK_ON: 70% of removed allocation to Old Pool A, 30% to Defensive Sleeve.",
        "- REDUCED_EXPOSURE: 50% of removed allocation to Old Pool A, 50% to Defensive Sleeve.",
        "- DEFENSIVE_CASH: 100% of removed allocation to Defensive Sleeve.",
        "- NO_NEW_ENTRIES: 100% of removed allocation to Defensive Sleeve.",
        "- ACTIVE engines keep desired allocation, WATCH engines are capped at 5%, RESEARCH_ONLY and DISABLED engines receive 0%, and REDUCED engines receive 50% of desired allocation.",
        "",
        "## 5. Strategy Health Snapshot Used",
        markdown_table(health_snapshot_display),
        "",
        "## 6. Allocation Before/After Table",
        markdown_table(allocation_examples),
        "",
        "## 7. Health Gating Audit",
        markdown_table(health_audit),
        "",
        "## 8. Variant Summary",
        markdown_table(summary),
        "",
        "## 9. Yearly Returns",
        markdown_table(yearly),
        "",
        "## 10. 2022 Analysis",
        f"v0.6 2022 return: **{router_row.get('return_2022_pct', 'N/A')}%**. v0.5: **{v05_row.get('return_2022_pct', 'N/A')}%**. v0.4: **{v04_row.get('return_2022_pct', 'N/A')}%**.",
        "",
        "## 11. 2023 Upside Retention",
        f"v0.6 2023 return: **{router_row.get('return_2023_pct', 'N/A')}%**. v0.5: **{v05_row.get('return_2023_pct', 'N/A')}%**. Old Pool A: **{old_row.get('return_2023_pct', 'N/A')}%**.",
        "",
        "## 12. Drawdown Analysis",
        f"v0.6 max drawdown: **{router_row.get('max_drawdown_pct', 'N/A')}%**. v0.5: **{v05_row.get('max_drawdown_pct', 'N/A')}%**. v0.4: **{v04_row.get('max_drawdown_pct', 'N/A')}%**. Old Pool A: **{old_row.get('max_drawdown_pct', 'N/A')}%**.",
        f"Drawdown change versus v0.4: **{round(dd_change_v04, 2) if not pd.isna(dd_change_v04) else 'N/A'} pct points**.",
        "",
        "## 13. Benchmark And Router Comparisons",
        f"Beats v0.5: **{beats['v0.5']}**. Beats v0.4: **{beats['v0.4']}**. Beats Old Pool A: **{beats['Old Pool A']}**. Beats Defensive Sleeve: **{beats['Defensive Sleeve']}**. Beats NIFTY: **{beats['NIFTY']}**. Beats Gold: **{beats['Gold']}**.",
        f"Return change versus v0.4: **{round(return_change_v04, 2) if not pd.isna(return_change_v04) else 'N/A'} pct points**.",
        "",
        "## 14. Split Policy Comparison",
        f"SPLIT_50_OLD_POOL_A_50_DEFENSIVE_POLICY return: **{split_row.get('total_return_pct', 'N/A')}%**. Max DD: **{split_row.get('max_drawdown_pct', 'N/A')}%**.",
        "",
        "## 15. Did v0.6 Fix v0.5 Weakness?",
        "v0.6 fixes the most obvious v0.5 design flaw by avoiding automatic all-in reallocation to Defensive Sleeve during risk-on states. It should be judged against both v0.5 and the split-policy benchmark, not against v0.4 alone, because v0.4 still allocates to research-only Low-Vol Sector.",
        "",
        "## 16. Governance Baseline Decision",
        f"v0.6 governance baseline candidate: **{governance_baseline}**. It should become the governance baseline only if it improves v0.5 return/drawdown and preserves the health monitor rule that RESEARCH_ONLY sleeves do not receive router capital.",
        "",
        "## 17. Input Source Audit",
        markdown_table(audit),
        "",
        "## 18. Agents And Guardrails",
        "The v0.3-v0.5 treatment is retained: price-derived regime/volatility/state inputs can affect routing; current fundamentals, Reverse DCF, sentiment/news, and LLM review do not alter historical returns.",
        markdown_table(agent_audit),
        "",
        "## 19. Defensive State Mix",
        markdown_table(state_counts),
        "",
        "## 20. Chart Validation",
        markdown_table(chart_validation),
        "",
        "## 21. Limitations",
        "- This is research-only and does not change production routing.",
        "- Pool B remains WATCH because it is not production-certified.",
        "- Low-Vol Sector remains RESEARCH_ONLY because the curve is monthly true, not daily production quality.",
        "- Defensive Sleeve uses benchmark curves and adjusted-price assumptions; explicit dividend cash booking is not separately modeled.",
        "- No point-in-time fundamentals, valuation, sentiment, or LLM judgement is used as historical alpha.",
        "",
        "## 22. Next Tasks",
        "- Certify Pool B replay so POOL_B_RECOVERY can move from WATCH to ACTIVE.",
        "- Build a daily Low-Vol Sector curve so it can move from RESEARCH_ONLY to WATCH.",
        "- Add rolling Strategy Health Monitor history.",
        "- Build v0.7 dynamic health monitor based on trailing windows.",
        "",
        "> Research-only disclaimer: this script does not place orders, call execution_router, mutate production JSON state, or change Pool A/Pool B logic.",
        f"\nCommon valid component period: **{common_start.strftime('%Y-%m-%d')} to {common_end.strftime('%Y-%m-%d')}**.",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")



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


def plot_equity(curves: pd.DataFrame, out_path: Path, title: str = "Full System Historical Replay v0.1 - Equity Curves") -> None:
    if HAS_MATPLOTLIB and plt is not None:
        plt.figure(figsize=(13, 7))
        for col in curves.columns:
            plt.plot(curves.index, curves[col], label=col, linewidth=2)
        plt.title(title)
        plt.ylabel("Normalized Equity (Base 100)")
        plt.xlabel("Date")
        plt.grid(True, alpha=0.25)
        plt.legend()
        plt.tight_layout()
        plt.savefig(out_path, dpi=150)
        plt.close()
        return
    write_simple_line_png(curves, out_path)


def plot_drawdown(drawdowns: pd.DataFrame, out_path: Path, title: str = "Full System Historical Replay v0.1 - Drawdown") -> None:
    if HAS_MATPLOTLIB and plt is not None:
        plt.figure(figsize=(13, 7))
        for col in drawdowns.columns:
            plt.plot(drawdowns.index, drawdowns[col], label=col, linewidth=2)
        plt.title(title)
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


def run_historical_replay_v03(start_year: int = DEFAULT_START_YEAR, end_year: int = DEFAULT_END_YEAR) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    set_replay_window(start_year, end_year)

    c466_baseline = load_portfolio_curve()
    if c466_baseline.curve is None or c466_baseline.curve.empty:
        raise ValueError("Cannot build v0.3: portfolio_equity_curve.csv is missing or unusable.")

    c466_defensive, c466_exposure = load_defensive_overlay_curve(c466_baseline.curve)
    sector_rotation = load_sector_rotation_curve()
    pool_b_recovery, pool_b_exposure = load_pool_b_recovery_curve()
    nifty = load_or_download_benchmark("^NSEI", NIFTY_CACHE, "NIFTY_BUY_HOLD")
    gold = load_or_download_benchmark("GOLDBEES.NS", GOLD_CACHE, "GOLD_BUY_HOLD")
    bharat_bond = load_bharat_bond_curve()
    defensive_sleeve = build_defensive_sleeve_curve(gold, bharat_bond)

    audit_results = [nifty, gold, bharat_bond, defensive_sleeve, c466_defensive, sector_rotation, pool_b_recovery]
    component_results = [nifty, gold, c466_defensive, sector_rotation, pool_b_recovery, defensive_sleeve]
    audit = source_audit_v03(audit_results)
    agent_audit = build_agent_audit_v03()
    data_availability = build_data_availability_audit(audit_results, START_DATE, END_DATE)
    corporate_action_audit = build_corporate_action_audit(audit_results)
    benchmark_curves = build_benchmark_period_curves(nifty, gold, defensive_sleeve)
    benchmark_drawdowns = build_drawdown_frame(benchmark_curves) if not benchmark_curves.empty else pd.DataFrame()
    benchmark_summary = build_v03_summary(benchmark_curves, build_basic_exposure_map(benchmark_curves)) if not benchmark_curves.empty else pd.DataFrame()
    benchmark_yearly = yearly_returns_from_curves(benchmark_curves) if not benchmark_curves.empty else pd.DataFrame()
    components = common_component_frame(component_results)
    components = components[(components.index >= START_DATE) & (components.index <= END_DATE)].dropna()
    if components.empty:
        raise ValueError("Cannot build v0.3: aligned component frame is empty.")

    defensive_states = load_defensive_states()
    curves, allocation, exposure_map = build_v03_router_curves(
        components=components,
        states=defensive_states,
        c466_exposure=c466_exposure,
        pool_b_exposure=pool_b_exposure,
    )
    curves = curves.dropna(how="all")
    drawdowns = build_drawdown_frame(curves)
    summary = build_v03_summary(curves, exposure_map)
    quality_map = {
        "NIFTY_BUY_HOLD": "DAILY_TRUE",
        "GOLD_BUY_HOLD": "DAILY_TRUE",
        "DEFENSIVE_SLEEVE_BUY_HOLD": defensive_sleeve.quality,
        "70_GOLD_30_BHARAT_BOND_BUY_HOLD": defensive_sleeve.quality,
        "NIFTY_GOLD_50_50": "DAILY_TRUE_BENCHMARK_BLEND",
        "C466_DEFENSIVE_ONLY": "DAILY_EVENT_TRUE",
        "LOW_VOL_SECTOR_ONLY": "MONTHLY_TRUE",
        "POOL_B_RECOVERY_ONLY": "DAILY_TRUE_RESEARCH_REPLAY",
        "STATIC_50_C466_50_POOLB": "MIXED_DAILY_RESEARCH_REPLAY",
        "STATIC_40_C466_40_POOLB_20_SECTOR": "MIXED_FREQUENCY_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_3_ROUTER": "MIXED_FREQUENCY_RESEARCH_REPLAY",
    }
    summary.insert(1, "data_quality", summary["variant"].map(quality_map).fillna("UNKNOWN"))
    yearly = yearly_returns_from_curves(curves)
    router_sweep = build_v03_router_sweep(components, defensive_states)

    curves.index.name = "Date"
    drawdowns.index.name = "Date"
    allocation.index.name = "Date"
    benchmark_curves.index.name = "Date"
    benchmark_drawdowns.index.name = "Date"
    curves.to_csv(OUTPUT_DIR / "full_system_v0_3_equity_curve.csv")
    drawdowns.to_csv(OUTPUT_DIR / "full_system_v0_3_drawdown.csv")
    allocation.to_csv(OUTPUT_DIR / "full_system_v0_3_state_allocation.csv")
    yearly.to_csv(OUTPUT_DIR / "full_system_v0_3_yearly_returns.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "full_system_v0_3_summary.csv", index=False)
    agent_audit.to_csv(OUTPUT_DIR / "full_system_v0_3_agent_audit.csv", index=False)
    router_sweep.to_csv(OUTPUT_DIR / "full_system_v0_3_router_sweep.csv", index=False)
    write_v03_router_sweep_report(router_sweep, OUTPUT_DIR / "full_system_v0_3_router_sweep_report.md")
    data_availability.to_csv(OUTPUT_DIR / "full_system_v0_3_data_availability.csv", index=False)
    corporate_action_audit.to_csv(OUTPUT_DIR / "full_system_v0_3_corporate_action_audit.csv", index=False)
    benchmark_curves.to_csv(OUTPUT_DIR / "full_system_v0_3_benchmark_period_equity_curve.csv")
    benchmark_drawdowns.to_csv(OUTPUT_DIR / "full_system_v0_3_benchmark_period_drawdown.csv")
    benchmark_summary.to_csv(OUTPUT_DIR / "full_system_v0_3_benchmark_period_summary.csv", index=False)
    benchmark_yearly.to_csv(OUTPUT_DIR / "full_system_v0_3_benchmark_period_yearly_returns.csv", index=False)

    equity_cols = [
        "FULL_SYSTEM_V0_3_ROUTER",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
        "DEFENSIVE_SLEEVE_BUY_HOLD",
        "C466_DEFENSIVE_ONLY",
        "POOL_B_RECOVERY_ONLY",
        "LOW_VOL_SECTOR_ONLY",
    ]
    drawdown_cols = [
        "FULL_SYSTEM_V0_3_ROUTER",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
        "DEFENSIVE_SLEEVE_BUY_HOLD",
        "POOL_B_RECOVERY_ONLY",
    ]
    equity_plot = curves[[col for col in equity_cols if col in curves.columns]]
    drawdown_plot = drawdowns[[col for col in drawdown_cols if col in drawdowns.columns]]

    plot_equity(
        equity_plot,
        OUTPUT_DIR / "full_system_v0_3_equity_curve.png",
        "Full System Historical Replay v0.3 - Equity Curves",
    )
    plot_drawdown(
        drawdown_plot,
        OUTPUT_DIR / "full_system_v0_3_drawdown_curve.png",
        "Full System Historical Replay v0.3 - Drawdown",
    )
    plot_state_timeline_v03(allocation, OUTPUT_DIR / "full_system_v0_3_state_timeline.png")
    window_label = f"{START_DATE.year}_{END_DATE.year}"
    plot_equity(
        benchmark_curves,
        OUTPUT_DIR / f"full_system_v0_3_equity_curve_{window_label}.png",
        f"Full System v0.3 - Benchmark Period {window_label}",
    )
    plot_drawdown(
        benchmark_drawdowns,
        OUTPUT_DIR / f"full_system_v0_3_drawdown_curve_{window_label}.png",
        f"Full System v0.3 - Benchmark Drawdown {window_label}",
    )
    plot_equity(
        equity_plot,
        OUTPUT_DIR / "full_system_v0_3_equity_curve_common_period.png",
        "Full System v0.3 - Common Component Period",
    )
    plot_drawdown(
        drawdown_plot,
        OUTPUT_DIR / "full_system_v0_3_drawdown_curve_common_period.png",
        "Full System v0.3 - Common Component Drawdown",
    )

    chart_validation = pd.DataFrame(
        [
            validate_chart(OUTPUT_DIR / "full_system_v0_3_equity_curve.png", equity_plot),
            validate_chart(OUTPUT_DIR / "full_system_v0_3_drawdown_curve.png", drawdown_plot),
            validate_chart(OUTPUT_DIR / "full_system_v0_3_state_timeline.png", allocation),
            validate_chart(OUTPUT_DIR / f"full_system_v0_3_equity_curve_{window_label}.png", benchmark_curves),
            validate_chart(OUTPUT_DIR / f"full_system_v0_3_drawdown_curve_{window_label}.png", benchmark_drawdowns),
            validate_chart(OUTPUT_DIR / "full_system_v0_3_equity_curve_common_period.png", equity_plot),
            validate_chart(OUTPUT_DIR / "full_system_v0_3_drawdown_curve_common_period.png", drawdown_plot),
        ]
    )

    trust_level = "MEDIUM"
    if any(audit["quality"].astype(str).str.contains("UNUSABLE|BLOCKED|PARTIAL", regex=True)):
        trust_level = "LOW"
    elif sector_rotation.quality == "MONTHLY_TRUE":
        trust_level = "MEDIUM"

    write_v03_report(
        audit=audit,
        agent_audit=agent_audit,
        data_availability=data_availability,
        corporate_action_audit=corporate_action_audit,
        benchmark_summary=benchmark_summary,
        benchmark_yearly=benchmark_yearly,
        summary=summary,
        yearly=yearly,
        chart_validation=chart_validation,
        allocation=allocation,
        trust_level=trust_level,
        requested_start=START_DATE,
        requested_end=END_DATE,
        common_start=curves.index.min(),
        common_end=curves.index.max(),
        out_path=OUTPUT_DIR / "full_system_v0_3_report.md",
    )
    write_v03_html(
        trust_level,
        summary,
        agent_audit,
        data_availability,
        corporate_action_audit,
        OUTPUT_DIR / "full_system_v0_3_report.html",
    )

    print("=" * 72)
    print(" Quant Sniper v8 - Full System Historical Replay v0.3")
    print("=" * 72)
    print("Variants tested:")
    for col in curves.columns:
        print(f"  {col:38s} rows={curves[col].dropna().shape[0]}")
    print("-" * 72)
    for name in ["FULL_SYSTEM_V0_3_ROUTER", "NIFTY_BUY_HOLD", "GOLD_BUY_HOLD", "POOL_B_RECOVERY_ONLY"]:
        row = summary[summary["variant"] == name]
        if row.empty:
            print(f"{name:38s}: unavailable")
            continue
        print(
            f"{name:38s}: return={row.iloc[0]['total_return_pct']:>7.2f}% "
            f"max_dd={row.iloc[0]['max_drawdown_pct']:>7.2f}%"
        )
    if not router_sweep.empty:
        best_return = router_sweep.loc[router_sweep["total_return_pct"].idxmax()]
        best_score = router_sweep.loc[router_sweep["return_drawdown_score"].idxmax()]
        print("-" * 72)
        print(
            f"Router sweep best return        : {best_return['variant']} "
            f"({best_return['total_return_pct']:.2f}%, DD {best_return['max_drawdown_pct']:.2f}%)"
        )
        print(
            f"Router sweep best return/DD     : {best_score['variant']} "
            f"(score {best_score['return_drawdown_score']:.3f})"
        )
    print("-" * 72)
    print("Chart validation:")
    for _, row in chart_validation.iterrows():
        print(f"  {row['file']}: {row['size_bytes']} bytes, >10KB={row['size_gt_10kb']}")
    print(f"Trust level: {trust_level}")
    print(f"Output dir : {OUTPUT_DIR}")
    print("=" * 72)


def run_historical_replay_v04(start_year: int = DEFAULT_START_YEAR, end_year: int = DEFAULT_END_YEAR) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    set_replay_window(start_year, end_year)

    old_pool_a = load_old_pool_a_champion_curve()
    if old_pool_a.curve is None or old_pool_a.curve.empty:
        raise ValueError("Cannot build v0.4: exact Old Pool A Champion replay curve is missing or unusable.")

    old_pool_a_component = CurveLoadResult(
        "OLD_POOL_A_CHAMPION_ONLY",
        old_pool_a.curve,
        old_pool_a.quality,
        old_pool_a.source,
        old_pool_a.notes,
    )
    sector_rotation = load_sector_rotation_curve()
    sector_component = CurveLoadResult(
        "LOW_VOL_SECTOR_ONLY",
        sector_rotation.curve,
        sector_rotation.quality,
        sector_rotation.source,
        sector_rotation.notes,
    )
    pool_b_recovery, pool_b_exposure = load_pool_b_recovery_curve()
    pool_b_component = CurveLoadResult(
        "POOL_B_RECOVERY_ONLY",
        pool_b_recovery.curve,
        pool_b_recovery.quality,
        pool_b_recovery.source,
        pool_b_recovery.notes,
    )
    nifty = load_or_download_benchmark("^NSEI", NIFTY_CACHE, "NIFTY_BUY_HOLD")
    gold = load_or_download_benchmark("GOLDBEES.NS", GOLD_CACHE, "GOLD_BUY_HOLD")
    bharat_bond = load_bharat_bond_curve()
    defensive_sleeve = build_defensive_sleeve_curve(gold, bharat_bond)
    previous_v03 = load_previous_v03_router_curve()

    audit_results = [
        nifty,
        gold,
        bharat_bond,
        defensive_sleeve,
        old_pool_a,
        sector_rotation,
        pool_b_recovery,
        previous_v03,
    ]
    audit = source_audit_v03(audit_results)
    agent_audit = build_agent_audit_v03()
    if "included_in_v0_3" in agent_audit.columns:
        agent_audit = agent_audit.rename(columns={"included_in_v0_3": "included_in_v0_4"})

    component_results = [
        nifty,
        gold,
        defensive_sleeve,
        old_pool_a_component,
        sector_component,
        pool_b_component,
    ]
    components = common_component_frame(component_results)
    components = components[(components.index >= START_DATE) & (components.index <= END_DATE)].dropna()
    if components.empty:
        raise ValueError("Cannot build v0.4: aligned component frame is empty.")

    defensive_states = load_defensive_states()
    curves, allocation, exposure_map = build_v04_router_curves(
        components=components,
        states=defensive_states,
        previous_v03=previous_v03,
    )
    curves = curves.dropna(how="all")
    drawdowns = build_drawdown_frame(curves)
    summary = build_v03_summary(curves, exposure_map)
    quality_map = {
        "NIFTY_BUY_HOLD": "DAILY_TRUE",
        "GOLD_BUY_HOLD": "DAILY_TRUE",
        "DEFENSIVE_SLEEVE_BUY_HOLD": defensive_sleeve.quality,
        "OLD_POOL_A_CHAMPION_ONLY": "DAILY_TRUE_EXACT_REPLAY",
        "POOL_B_RECOVERY_ONLY": "DAILY_TRUE_RESEARCH_REPLAY",
        "LOW_VOL_SECTOR_ONLY": "MONTHLY_TRUE",
        "STATIC_50_OLD_POOL_A_50_POOL_B": "MIXED_DAILY_RESEARCH_REPLAY",
        "STATIC_40_OLD_POOL_A_30_POOL_B_30_DEFENSIVE": "MIXED_DAILY_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_4_ROUTER": "MIXED_FREQUENCY_RESEARCH_REPLAY",
        "PREVIOUS_V0_3_ROUTER": "MIXED_FREQUENCY_RESEARCH_REPLAY",
    }
    summary.insert(1, "data_quality", summary["variant"].map(quality_map).fillna("UNKNOWN"))
    yearly = yearly_returns_from_curves(curves)
    router_sweep, router_sweep_allocations = build_v04_router_sweep(components, defensive_states)

    curves.index.name = "Date"
    drawdowns.index.name = "Date"
    allocation.index.name = "Date"
    curves.to_csv(OUTPUT_DIR / "full_system_v0_4_equity_curve.csv")
    drawdowns.to_csv(OUTPUT_DIR / "full_system_v0_4_drawdown.csv")
    allocation.to_csv(OUTPUT_DIR / "full_system_v0_4_state_allocation.csv")
    yearly.to_csv(OUTPUT_DIR / "full_system_v0_4_yearly_returns.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "full_system_v0_4_summary.csv", index=False)
    router_sweep.to_csv(OUTPUT_DIR / "full_system_v0_4_router_sweep.csv", index=False)
    write_v04_router_sweep_report(
        router_sweep,
        router_sweep_allocations,
        OUTPUT_DIR / "full_system_v0_4_router_sweep_report.md",
    )

    equity_cols = [
        "FULL_SYSTEM_V0_4_ROUTER",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
        "DEFENSIVE_SLEEVE_BUY_HOLD",
        "OLD_POOL_A_CHAMPION_ONLY",
        "POOL_B_RECOVERY_ONLY",
        "LOW_VOL_SECTOR_ONLY",
        "PREVIOUS_V0_3_ROUTER",
    ]
    drawdown_cols = [
        "FULL_SYSTEM_V0_4_ROUTER",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
        "DEFENSIVE_SLEEVE_BUY_HOLD",
        "OLD_POOL_A_CHAMPION_ONLY",
        "POOL_B_RECOVERY_ONLY",
    ]
    equity_plot = curves[[col for col in equity_cols if col in curves.columns]]
    drawdown_plot = drawdowns[[col for col in drawdown_cols if col in drawdowns.columns]]

    plot_equity(
        equity_plot,
        OUTPUT_DIR / "full_system_v0_4_equity_curve.png",
        "Full System Historical Replay v0.4 - Equity Curves",
    )
    plot_drawdown(
        drawdown_plot,
        OUTPUT_DIR / "full_system_v0_4_drawdown_curve.png",
        "Full System Historical Replay v0.4 - Drawdown",
    )
    plot_state_timeline_v03(allocation, OUTPUT_DIR / "full_system_v0_4_state_timeline.png")
    plot_v04_router_sweep(router_sweep, OUTPUT_DIR / "full_system_v0_4_router_sweep_return_dd.png")

    chart_validation = pd.DataFrame(
        [
            validate_chart(OUTPUT_DIR / "full_system_v0_4_equity_curve.png", equity_plot),
            validate_chart(OUTPUT_DIR / "full_system_v0_4_drawdown_curve.png", drawdown_plot),
            validate_chart(OUTPUT_DIR / "full_system_v0_4_state_timeline.png", allocation),
            validate_chart(OUTPUT_DIR / "full_system_v0_4_router_sweep_return_dd.png", router_sweep),
        ]
    )

    trust_level = "MEDIUM"
    if any(audit["quality"].astype(str).str.contains("UNUSABLE|BLOCKED|PARTIAL", regex=True)):
        trust_level = "LOW"
    elif sector_rotation.quality == "MONTHLY_TRUE":
        trust_level = "MEDIUM"

    write_v04_report(
        audit=audit,
        agent_audit=agent_audit,
        curves=curves,
        summary=summary,
        yearly=yearly,
        chart_validation=chart_validation,
        allocation=allocation,
        trust_level=trust_level,
        common_start=curves.index.min(),
        common_end=curves.index.max(),
        out_path=OUTPUT_DIR / "full_system_v0_4_report.md",
    )
    write_v04_html(trust_level, summary, OUTPUT_DIR / "full_system_v0_4_report.html")

    print("=" * 72)
    print(" Quant Sniper v8 - Full System Historical Replay v0.4")
    print("=" * 72)
    print(f"Common period: {curves.index.min().strftime('%Y-%m-%d')} to {curves.index.max().strftime('%Y-%m-%d')}")
    print("Variants tested:")
    for col in curves.columns:
        print(f"  {col:48s} rows={curves[col].dropna().shape[0]}")
    print("-" * 72)
    for name in [
        "FULL_SYSTEM_V0_4_ROUTER",
        "OLD_POOL_A_CHAMPION_ONLY",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
        "DEFENSIVE_SLEEVE_BUY_HOLD",
        "PREVIOUS_V0_3_ROUTER",
    ]:
        row = summary[summary["variant"] == name]
        if row.empty:
            print(f"{name:48s}: unavailable")
            continue
        print(
            f"{name:48s}: return={row.iloc[0]['total_return_pct']:>7.2f}% "
            f"max_dd={row.iloc[0]['max_drawdown_pct']:>7.2f}%"
        )
    if not router_sweep.empty:
        best_return = router_sweep.loc[router_sweep["total_return_pct"].idxmax()]
        best_score = router_sweep.loc[router_sweep["return_drawdown_score"].idxmax()]
        old_beaters = router_sweep[router_sweep["beats_old_pool_a_return_with_lower_drawdown"] == True]  # noqa: E712
        print("-" * 72)
        print(
            f"Router sweep best return        : {best_return['variant']} "
            f"({best_return['total_return_pct']:.2f}%, DD {best_return['max_drawdown_pct']:.2f}%)"
        )
        print(
            f"Router sweep best return/DD     : {best_score['variant']} "
            f"(score {best_score['return_drawdown_score']:.3f})"
        )
        print(f"Variants beating Old Pool A with lower DD: {len(old_beaters)}")
    print("-" * 72)
    print("Chart validation:")
    for _, row in chart_validation.iterrows():
        print(f"  {row['file']}: {row['size_bytes']} bytes, >10KB={row['size_gt_10kb']}")
    print(f"Trust level: {trust_level}")
    print(f"Output dir : {OUTPUT_DIR}")
    print("=" * 72)


def run_historical_replay_v05(start_year: int = DEFAULT_START_YEAR, end_year: int = DEFAULT_END_YEAR) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    set_replay_window(start_year, end_year)

    health_snapshot = load_strategy_health_snapshot()
    old_pool_a = load_old_pool_a_champion_curve()
    if old_pool_a.curve is None or old_pool_a.curve.empty:
        raise ValueError("Cannot build v0.5: exact Old Pool A Champion replay curve is missing or unusable.")

    old_pool_a_component = CurveLoadResult(
        "OLD_POOL_A_CHAMPION_ONLY",
        old_pool_a.curve,
        old_pool_a.quality,
        old_pool_a.source,
        old_pool_a.notes,
    )
    sector_rotation = load_sector_rotation_curve()
    sector_component = CurveLoadResult(
        "LOW_VOL_SECTOR_ONLY",
        sector_rotation.curve,
        sector_rotation.quality,
        sector_rotation.source,
        sector_rotation.notes,
    )
    pool_b_recovery, _pool_b_exposure = load_pool_b_recovery_curve()
    pool_b_component = CurveLoadResult(
        "POOL_B_RECOVERY_ONLY",
        pool_b_recovery.curve,
        pool_b_recovery.quality,
        pool_b_recovery.source,
        pool_b_recovery.notes,
    )
    nifty = load_or_download_benchmark("^NSEI", NIFTY_CACHE, "NIFTY_BUY_HOLD")
    gold = load_or_download_benchmark("GOLDBEES.NS", GOLD_CACHE, "GOLD_BUY_HOLD")
    bharat_bond = load_bharat_bond_curve()
    defensive_sleeve = build_defensive_sleeve_curve(gold, bharat_bond)

    audit_results = [
        nifty,
        gold,
        bharat_bond,
        defensive_sleeve,
        old_pool_a,
        sector_rotation,
        pool_b_recovery,
    ]
    audit = source_audit_v03(audit_results)
    agent_audit = build_agent_audit_v03()
    if "included_in_v0_3" in agent_audit.columns:
        agent_audit = agent_audit.rename(columns={"included_in_v0_3": "included_in_v0_5"})

    component_results = [
        nifty,
        gold,
        defensive_sleeve,
        old_pool_a_component,
        sector_component,
        pool_b_component,
    ]
    components = common_component_frame(component_results)
    components = components[(components.index >= START_DATE) & (components.index <= END_DATE)].dropna()
    if components.empty:
        raise ValueError("Cannot build v0.5: aligned component frame is empty.")

    defensive_states = load_defensive_states()
    curves, allocation, health_audit, exposure_map = build_v05_router_curves(
        components=components,
        states=defensive_states,
        health_snapshot=health_snapshot,
    )
    curves = curves.dropna(how="all")
    drawdowns = build_drawdown_frame(curves)
    summary = build_v05_summary(curves, exposure_map)
    quality_map = {
        "NIFTY_BUY_HOLD": "DAILY_TRUE",
        "GOLD_BUY_HOLD": "DAILY_TRUE",
        "DEFENSIVE_SLEEVE_ONLY": defensive_sleeve.quality,
        "OLD_POOL_A_CHAMPION_ONLY": "DAILY_TRUE_EXACT_REPLAY",
        "POOL_B_RECOVERY_ONLY": "DAILY_TRUE_RESEARCH_REPLAY",
        "LOW_VOL_SECTOR_ONLY": "MONTHLY_TRUE_RESEARCH_ONLY",
        "STATIC_50_OLD_POOL_A_50_DEFENSIVE": "MIXED_DAILY_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_4_ROUTER": "MIXED_FREQUENCY_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER": "HEALTH_GATED_MIXED_FREQUENCY_RESEARCH_REPLAY",
    }
    summary.insert(1, "data_quality", summary["variant"].map(quality_map).fillna("UNKNOWN"))
    yearly = yearly_returns_from_curves(curves)
    failure_by_year, allocation_audit_by_state = build_v05_failure_analysis(
        curves=curves,
        allocation=allocation,
        components=components,
    )
    failure_by_year.insert(0, "record_type", "YEAR")
    allocation_audit_by_state.insert(0, "record_type", "STATE")
    failure_analysis = pd.concat([failure_by_year, allocation_audit_by_state], ignore_index=True, sort=False)
    policy_curves, _policy_allocations = build_reallocation_policy_curves(
        components=components,
        states=defensive_states,
        health_snapshot=health_snapshot,
    )
    policy_sweep = build_reallocation_policy_sweep(
        policy_curves=policy_curves,
        comparison_curves=curves[
            [
                col
                for col in [
                    "FULL_SYSTEM_V0_4_ROUTER",
                    "OLD_POOL_A_CHAMPION_ONLY",
                    "DEFENSIVE_SLEEVE_ONLY",
                ]
                if col in curves.columns
            ]
        ],
    )

    curves.index.name = "Date"
    drawdowns.index.name = "Date"
    allocation.index.name = "Date"
    curves.to_csv(OUTPUT_DIR / "full_system_v0_5_equity_curve.csv")
    drawdowns.to_csv(OUTPUT_DIR / "full_system_v0_5_drawdown.csv")
    allocation.to_csv(OUTPUT_DIR / "full_system_v0_5_state_allocation.csv")
    health_audit.to_csv(OUTPUT_DIR / "full_system_v0_5_health_gating_audit.csv", index=False)
    yearly.to_csv(OUTPUT_DIR / "full_system_v0_5_yearly_returns.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "full_system_v0_5_summary.csv", index=False)
    failure_analysis.to_csv(OUTPUT_DIR / "full_system_v0_5_failure_analysis.csv", index=False)
    policy_sweep.to_csv(OUTPUT_DIR / "full_system_v0_5_reallocation_policy_sweep.csv", index=False)

    equity_cols = [
        "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER",
        "FULL_SYSTEM_V0_4_ROUTER",
        "OLD_POOL_A_CHAMPION_ONLY",
        "DEFENSIVE_SLEEVE_ONLY",
        "POOL_B_RECOVERY_ONLY",
        "LOW_VOL_SECTOR_ONLY",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
    ]
    drawdown_cols = [
        "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER",
        "FULL_SYSTEM_V0_4_ROUTER",
        "OLD_POOL_A_CHAMPION_ONLY",
        "DEFENSIVE_SLEEVE_ONLY",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
    ]
    equity_plot = curves[[col for col in equity_cols if col in curves.columns]]
    drawdown_plot = drawdowns[[col for col in drawdown_cols if col in drawdowns.columns]]

    plot_equity(
        equity_plot,
        OUTPUT_DIR / "full_system_v0_5_equity_curve.png",
        "Full System Historical Replay v0.5 - Health-Gated Equity Curves",
    )
    plot_drawdown(
        drawdown_plot,
        OUTPUT_DIR / "full_system_v0_5_drawdown_curve.png",
        "Full System Historical Replay v0.5 - Health-Gated Drawdown",
    )
    plot_state_timeline_v03(allocation, OUTPUT_DIR / "full_system_v0_5_state_timeline.png")

    chart_validation = pd.DataFrame(
        [
            validate_chart(OUTPUT_DIR / "full_system_v0_5_equity_curve.png", equity_plot),
            validate_chart(OUTPUT_DIR / "full_system_v0_5_drawdown_curve.png", drawdown_plot),
            validate_chart(OUTPUT_DIR / "full_system_v0_5_state_timeline.png", allocation),
        ]
    )

    trust_level = "MEDIUM"
    if any(audit["quality"].astype(str).str.contains("UNUSABLE|BLOCKED|PARTIAL", regex=True)):
        trust_level = "LOW"
    elif sector_rotation.quality == "MONTHLY_TRUE":
        trust_level = "MEDIUM"

    write_v05_report(
        audit=audit,
        agent_audit=agent_audit,
        health_snapshot=health_snapshot,
        health_audit=health_audit,
        summary=summary,
        yearly=yearly,
        chart_validation=chart_validation,
        allocation=allocation,
        trust_level=trust_level,
        common_start=curves.index.min(),
        common_end=curves.index.max(),
        out_path=OUTPUT_DIR / "full_system_v0_5_report.md",
    )
    write_v05_reallocation_policy_report(
        failure_analysis=failure_analysis,
        policy_sweep=policy_sweep,
        health_audit=health_audit,
        out_path=OUTPUT_DIR / "full_system_v0_5_reallocation_policy_report.md",
    )
    write_v05_html(trust_level, summary, OUTPUT_DIR / "full_system_v0_5_report.html")

    print("=" * 72)
    print(" Quant Sniper v8 - Full System Historical Replay v0.5")
    print("=" * 72)
    print(f"Common period: {curves.index.min().strftime('%Y-%m-%d')} to {curves.index.max().strftime('%Y-%m-%d')}")
    print("Variants tested:")
    for col in curves.columns:
        print(f"  {col:48s} rows={curves[col].dropna().shape[0]}")
    print("-" * 72)
    for name in [
        "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER",
        "FULL_SYSTEM_V0_4_ROUTER",
        "OLD_POOL_A_CHAMPION_ONLY",
        "DEFENSIVE_SLEEVE_ONLY",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
    ]:
        row = summary[summary["variant"] == name]
        if row.empty:
            print(f"{name:48s}: unavailable")
            continue
        print(
            f"{name:48s}: return={row.iloc[0]['total_return_pct']:>7.2f}% "
            f"max_dd={row.iloc[0]['max_drawdown_pct']:>7.2f}%"
        )
    print("-" * 72)
    print("Health gating audit:")
    for _, row in health_audit.iterrows():
        print(
            f"  {row['engine']:28s} status={row['health_status']:14s} "
            f"desired={row['desired_allocation_avg']:>6.2f}% "
            f"actual={row['actual_allocation_avg']:>6.2f}%"
        )
    if not policy_sweep.empty:
        best_policy = policy_sweep.loc[policy_sweep["return_drawdown_score"].idxmax()]
        print("-" * 72)
        print(
            f"Best reallocation policy          : {best_policy['policy']} "
            f"return={best_policy['total_return_pct']:.2f}% "
            f"max_dd={best_policy['max_drawdown_pct']:.2f}% "
            f"score={best_policy['return_drawdown_score']:.3f}"
        )
    print("-" * 72)
    print("Chart validation:")
    for _, row in chart_validation.iterrows():
        print(f"  {row['file']}: {row['size_bytes']} bytes, >10KB={row['size_gt_10kb']}")
    print(f"Trust level: {trust_level}")
    print(f"Output dir : {OUTPUT_DIR}")
    print("=" * 72)


def run_historical_replay_v06(start_year: int = DEFAULT_START_YEAR, end_year: int = DEFAULT_END_YEAR) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    set_replay_window(start_year, end_year)

    health_snapshot = load_strategy_health_snapshot()
    old_pool_a = load_old_pool_a_champion_curve()
    if old_pool_a.curve is None or old_pool_a.curve.empty:
        raise ValueError("Cannot build v0.6: exact Old Pool A Champion replay curve is missing or unusable.")

    old_pool_a_component = CurveLoadResult(
        "OLD_POOL_A_CHAMPION_ONLY",
        old_pool_a.curve,
        old_pool_a.quality,
        old_pool_a.source,
        old_pool_a.notes,
    )
    sector_rotation = load_sector_rotation_curve()
    sector_component = CurveLoadResult(
        "LOW_VOL_SECTOR_ONLY",
        sector_rotation.curve,
        sector_rotation.quality,
        sector_rotation.source,
        sector_rotation.notes,
    )
    pool_b_recovery, _pool_b_exposure = load_pool_b_recovery_curve()
    pool_b_component = CurveLoadResult(
        "POOL_B_RECOVERY_ONLY",
        pool_b_recovery.curve,
        pool_b_recovery.quality,
        pool_b_recovery.source,
        pool_b_recovery.notes,
    )
    nifty = load_or_download_benchmark("^NSEI", NIFTY_CACHE, "NIFTY_BUY_HOLD")
    gold = load_or_download_benchmark("GOLDBEES.NS", GOLD_CACHE, "GOLD_BUY_HOLD")
    bharat_bond = load_bharat_bond_curve()
    defensive_sleeve = build_defensive_sleeve_curve(gold, bharat_bond)

    audit_results = [
        nifty,
        gold,
        bharat_bond,
        defensive_sleeve,
        old_pool_a,
        sector_rotation,
        pool_b_recovery,
    ]
    audit = source_audit_v03(audit_results)
    agent_audit = build_agent_audit_v03()
    if "included_in_v0_3" in agent_audit.columns:
        agent_audit = agent_audit.rename(columns={"included_in_v0_3": "included_in_v0_6"})

    component_results = [
        nifty,
        gold,
        defensive_sleeve,
        old_pool_a_component,
        sector_component,
        pool_b_component,
    ]
    components = common_component_frame(component_results)
    components = components[(components.index >= START_DATE) & (components.index <= END_DATE)].dropna()
    if components.empty:
        raise ValueError("Cannot build v0.6: aligned component frame is empty.")

    defensive_states = load_defensive_states()
    curves, allocation, health_audit, exposure_map = build_v06_router_curves(
        components=components,
        states=defensive_states,
        health_snapshot=health_snapshot,
    )
    curves = curves.dropna(how="all")
    drawdowns = build_drawdown_frame(curves)
    summary = build_v06_summary(curves, exposure_map)
    quality_map = {
        "NIFTY_BUY_HOLD": "DAILY_TRUE",
        "GOLD_BUY_HOLD": "DAILY_TRUE",
        "DEFENSIVE_SLEEVE_ONLY": defensive_sleeve.quality,
        "OLD_POOL_A_CHAMPION_ONLY": "DAILY_TRUE_EXACT_REPLAY",
        "POOL_B_RECOVERY_ONLY": "DAILY_TRUE_RESEARCH_REPLAY",
        "LOW_VOL_SECTOR_ONLY": "MONTHLY_TRUE_RESEARCH_ONLY",
        "STATIC_50_OLD_POOL_A_50_DEFENSIVE": "MIXED_DAILY_RESEARCH_REPLAY",
        "SPLIT_50_OLD_POOL_A_50_DEFENSIVE_POLICY": "HEALTH_GATED_POLICY_COMPARISON",
        "FULL_SYSTEM_V0_4_ROUTER": "MIXED_FREQUENCY_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER": "HEALTH_GATED_MIXED_FREQUENCY_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER": "STATE_AWARE_HEALTH_GATED_RESEARCH_REPLAY",
    }
    summary.insert(1, "data_quality", summary["variant"].map(quality_map).fillna("UNKNOWN"))
    yearly = yearly_returns_from_curves(curves)

    curves.index.name = "Date"
    drawdowns.index.name = "Date"
    allocation.index.name = "Date"
    curves.to_csv(OUTPUT_DIR / "full_system_v0_6_equity_curve.csv")
    drawdowns.to_csv(OUTPUT_DIR / "full_system_v0_6_drawdown.csv")
    allocation.to_csv(OUTPUT_DIR / "full_system_v0_6_state_allocation.csv")
    health_audit.to_csv(OUTPUT_DIR / "full_system_v0_6_health_gating_audit.csv", index=False)
    yearly.to_csv(OUTPUT_DIR / "full_system_v0_6_yearly_returns.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "full_system_v0_6_summary.csv", index=False)

    equity_cols = [
        "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER",
        "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER",
        "FULL_SYSTEM_V0_4_ROUTER",
        "OLD_POOL_A_CHAMPION_ONLY",
        "DEFENSIVE_SLEEVE_ONLY",
        "SPLIT_50_OLD_POOL_A_50_DEFENSIVE_POLICY",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
    ]
    drawdown_cols = [
        "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER",
        "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER",
        "FULL_SYSTEM_V0_4_ROUTER",
        "OLD_POOL_A_CHAMPION_ONLY",
        "DEFENSIVE_SLEEVE_ONLY",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
    ]
    equity_plot = curves[[col for col in equity_cols if col in curves.columns]]
    drawdown_plot = drawdowns[[col for col in drawdown_cols if col in drawdowns.columns]]

    plot_equity(
        equity_plot,
        OUTPUT_DIR / "full_system_v0_6_equity_curve.png",
        "Full System Historical Replay v0.6 - State-Aware Health-Gated Equity Curves",
    )
    plot_drawdown(
        drawdown_plot,
        OUTPUT_DIR / "full_system_v0_6_drawdown_curve.png",
        "Full System Historical Replay v0.6 - State-Aware Health-Gated Drawdown",
    )
    plot_state_timeline_v03(allocation, OUTPUT_DIR / "full_system_v0_6_state_timeline.png")

    chart_validation = pd.DataFrame(
        [
            validate_chart(OUTPUT_DIR / "full_system_v0_6_equity_curve.png", equity_plot),
            validate_chart(OUTPUT_DIR / "full_system_v0_6_drawdown_curve.png", drawdown_plot),
            validate_chart(OUTPUT_DIR / "full_system_v0_6_state_timeline.png", allocation),
        ]
    )

    trust_level = "MEDIUM"
    if any(audit["quality"].astype(str).str.contains("UNUSABLE|BLOCKED|PARTIAL", regex=True)):
        trust_level = "LOW"
    elif sector_rotation.quality == "MONTHLY_TRUE":
        trust_level = "MEDIUM"

    write_v06_report(
        audit=audit,
        agent_audit=agent_audit,
        health_snapshot=health_snapshot,
        health_audit=health_audit,
        summary=summary,
        yearly=yearly,
        chart_validation=chart_validation,
        allocation=allocation,
        trust_level=trust_level,
        common_start=curves.index.min(),
        common_end=curves.index.max(),
        out_path=OUTPUT_DIR / "full_system_v0_6_report.md",
    )
    write_v06_html(trust_level, summary, OUTPUT_DIR / "full_system_v0_6_report.html")

    print("=" * 72)
    print(" Quant Sniper v8 - Full System Historical Replay v0.6")
    print("=" * 72)
    print(f"Common period: {curves.index.min().strftime('%Y-%m-%d')} to {curves.index.max().strftime('%Y-%m-%d')}")
    print("Variants tested:")
    for col in curves.columns:
        print(f"  {col:52s} rows={curves[col].dropna().shape[0]}")
    print("-" * 72)
    for name in [
        "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER",
        "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER",
        "FULL_SYSTEM_V0_4_ROUTER",
        "OLD_POOL_A_CHAMPION_ONLY",
        "DEFENSIVE_SLEEVE_ONLY",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
    ]:
        row = summary[summary["variant"] == name]
        if row.empty:
            print(f"{name:52s}: unavailable")
            continue
        print(
            f"{name:52s}: return={row.iloc[0]['total_return_pct']:>7.2f}% "
            f"max_dd={row.iloc[0]['max_drawdown_pct']:>7.2f}%"
        )
    print("-" * 72)
    print("Health gating audit:")
    for _, row in health_audit.iterrows():
        print(
            f"  {row['engine']:28s} status={row['health_status']:14s} "
            f"desired={row['desired_allocation_avg']:>6.2f}% "
            f"actual={row['actual_allocation_avg']:>6.2f}% "
            f"removed={row['removed_allocation_avg']:>6.2f}%"
        )
    print("-" * 72)
    print("Chart validation:")
    for _, row in chart_validation.iterrows():
        print(f"  {row['file']}: {row['size_bytes']} bytes, >10KB={row['size_gt_10kb']}")
    print(f"Trust level: {trust_level}")
    print(f"Output dir : {OUTPUT_DIR}")
    print("=" * 72)


def run_historical_replay_v07(start_year: int = DEFAULT_START_YEAR, end_year: int = DEFAULT_END_YEAR) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    set_replay_window(start_year, end_year)

    health_snapshot = load_strategy_health_snapshot()
    components = load_v07_components_from_v06_curve()
    components = components[(components.index >= START_DATE) & (components.index <= END_DATE)].dropna()
    if components.empty:
        raise ValueError("Cannot build v0.7: aligned v0.6 component frame is empty for the requested window.")

    defensive_states = load_defensive_states()
    hmm = reconstruct_hmm_ge4_posture(components.index)
    curves, allocation, health_audit, hmm_audit, exposure_map = build_v07_router_curves(
        components=components,
        states=defensive_states,
        health_snapshot=health_snapshot,
        hmm=hmm,
    )
    curves = curves.dropna(how="all")
    if curves.empty:
        raise ValueError("Cannot build v0.7: no valid HMM advisor/router curves were produced.")

    drawdowns = build_drawdown_frame(curves)
    summary = build_v06_summary(curves, exposure_map)
    quality_map = {
        "FULL_SYSTEM_V0_7_HMM_ADVISOR_CAP_5": "HMM_ADVISOR_HEALTH_GATED_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_7_HMM_ADVISOR_CAP_10": "HMM_ADVISOR_HEALTH_GATED_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_7_HMM_ADVISOR_CAP_15": "HMM_ADVISOR_HEALTH_GATED_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_7_NO_HMM_CAP_10": "HEALTH_GATED_NO_HMM_COMPARISON",
        "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10": "STRICT_HMM_SCALER_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_4_ROUTER": "MIXED_FREQUENCY_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER": "HEALTH_GATED_MIXED_FREQUENCY_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER": "STATE_AWARE_HEALTH_GATED_RESEARCH_REPLAY",
        "OLD_POOL_A_CHAMPION_ONLY": "DAILY_TRUE_EXACT_REPLAY",
        "DEFENSIVE_SLEEVE_ONLY": "DAILY_TRUE_DEFENSIVE_SLEEVE",
        "POOL_B_RECOVERY_ONLY": "DAILY_TRUE_RESEARCH_REPLAY",
        "LOW_VOL_SECTOR_ONLY": "DAILY_MTM_RECONSTRUCTED_WATCH",
        "NIFTY_BUY_HOLD": "DAILY_TRUE",
        "GOLD_BUY_HOLD": "DAILY_TRUE",
    }
    summary.insert(1, "data_quality", summary["variant"].map(quality_map).fillna("UNKNOWN"))
    yearly = yearly_returns_from_curves(curves)

    curves.index.name = "Date"
    drawdowns.index.name = "Date"
    allocation.index.name = "Date"
    curves.to_csv(OUTPUT_DIR / "full_system_v0_7_equity_curve.csv")
    drawdowns.to_csv(OUTPUT_DIR / "full_system_v0_7_drawdown.csv")
    allocation.to_csv(OUTPUT_DIR / "full_system_v0_7_state_allocation.csv")
    health_audit.to_csv(OUTPUT_DIR / "full_system_v0_7_health_gating_audit.csv", index=False)
    hmm_audit.to_csv(OUTPUT_DIR / "full_system_v0_7_hmm_advisor_audit.csv", index=False)
    yearly.to_csv(OUTPUT_DIR / "full_system_v0_7_yearly_returns.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "full_system_v0_7_summary.csv", index=False)

    equity_cols = [
        "FULL_SYSTEM_V0_7_HMM_ADVISOR_CAP_5",
        "FULL_SYSTEM_V0_7_HMM_ADVISOR_CAP_10",
        "FULL_SYSTEM_V0_7_HMM_ADVISOR_CAP_15",
        "FULL_SYSTEM_V0_7_NO_HMM_CAP_10",
        "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10",
        "FULL_SYSTEM_V0_4_ROUTER",
        "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER",
        "OLD_POOL_A_CHAMPION_ONLY",
        "DEFENSIVE_SLEEVE_ONLY",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
    ]
    drawdown_cols = [
        "FULL_SYSTEM_V0_7_HMM_ADVISOR_CAP_10",
        "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10",
        "FULL_SYSTEM_V0_4_ROUTER",
        "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER",
        "OLD_POOL_A_CHAMPION_ONLY",
        "DEFENSIVE_SLEEVE_ONLY",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
    ]
    equity_plot = curves[[col for col in equity_cols if col in curves.columns]]
    drawdown_plot = drawdowns[[col for col in drawdown_cols if col in drawdowns.columns]]

    plot_equity(
        equity_plot,
        OUTPUT_DIR / "full_system_v0_7_equity_curve.png",
        "Full System Historical Replay v0.7 - HMM Advisor/Scaler Equity Curves",
    )
    plot_drawdown(
        drawdown_plot,
        OUTPUT_DIR / "full_system_v0_7_drawdown_curve.png",
        "Full System Historical Replay v0.7 - HMM Advisor/Scaler Drawdown",
    )

    v07_candidates = summary[summary["variant"].astype(str).str.startswith("FULL_SYSTEM_V0_7")].copy()
    best_variant = (
        str(v07_candidates.sort_values("return_drawdown_score", ascending=False).iloc[0]["variant"])
        if not v07_candidates.empty
        else "FULL_SYSTEM_V0_7_HMM_ADVISOR_CAP_10"
    )
    timeline_alloc = allocation[allocation["variant"] == best_variant].copy()
    plot_state_timeline_v03(timeline_alloc, OUTPUT_DIR / "full_system_v0_7_state_timeline.png")

    chart_validation = pd.DataFrame(
        [
            validate_chart(OUTPUT_DIR / "full_system_v0_7_equity_curve.png", equity_plot),
            validate_chart(OUTPUT_DIR / "full_system_v0_7_drawdown_curve.png", drawdown_plot),
            validate_chart(OUTPUT_DIR / "full_system_v0_7_state_timeline.png", timeline_alloc),
        ]
    )

    trust_level = "MEDIUM"
    write_v07_report(
        summary=summary,
        yearly=yearly,
        health_snapshot=health_snapshot,
        health_audit=health_audit,
        hmm_audit=hmm_audit,
        allocation=allocation,
        chart_validation=chart_validation,
        trust_level=trust_level,
        common_start=curves.index.min(),
        common_end=curves.index.max(),
        out_path=OUTPUT_DIR / "full_system_v0_7_report.md",
    )
    write_v07_html(trust_level, summary, OUTPUT_DIR / "full_system_v0_7_report.html")

    print("=" * 72)
    print(" Quant Sniper v8 - Full System Historical Replay v0.7")
    print("=" * 72)
    print(f"Common period: {curves.index.min().strftime('%Y-%m-%d')} to {curves.index.max().strftime('%Y-%m-%d')}")
    print("Variants tested:")
    for col in curves.columns:
        print(f"  {col:52s} rows={curves[col].dropna().shape[0]}")
    print("-" * 72)
    print(f"Best v0.7 candidate: {best_variant}")
    for name in [
        best_variant,
        "FULL_SYSTEM_V0_7_NO_HMM_CAP_10",
        "FULL_SYSTEM_V0_4_ROUTER",
        "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER",
        "OLD_POOL_A_CHAMPION_ONLY",
        "DEFENSIVE_SLEEVE_ONLY",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
    ]:
        row = summary[summary["variant"] == name]
        if row.empty:
            print(f"{name:52s}: unavailable")
            continue
        print(
            f"{name:52s}: return={row.iloc[0]['total_return_pct']:>7.2f}% "
            f"max_dd={row.iloc[0]['max_drawdown_pct']:>7.2f}%"
        )
    print("-" * 72)
    print("HMM advisor audit:")
    for _, row in hmm_audit[hmm_audit["variant"] == best_variant].iterrows():
        print(
            f"  {row['hmm_posture']:16s} days={int(row['days']):4d} "
            f"old={row['avg_old_pool_a_allocation_pct']:>6.2f}% "
            f"poolb={row['avg_pool_b_allocation_pct']:>5.2f}% "
            f"lowvol={row['avg_low_vol_allocation_pct']:>5.2f}% "
            f"sleeve={row['avg_defensive_sleeve_allocation_pct']:>6.2f}%"
        )
    print("-" * 72)
    print("Chart validation:")
    for _, row in chart_validation.iterrows():
        print(f"  {row['file']}: {row['size_bytes']} bytes, >10KB={row['size_gt_10kb']}")
    print(f"Trust level: {trust_level}")
    print(f"Output dir : {OUTPUT_DIR}")
    print("=" * 72)


V08_VARIANT_ORDER = [
    "OLD_POOL_A_FREE_RUN",
    "POOL_A_HMM_RECOVERY_SCORE_SOFT",
    "POOL_A_HMM_RECOVERY_SCORE_STRICT",
    "POOL_A_HMM_TRAIN_EXPANDING_SOFT",
    "POOL_A_HMM_TRAIN_EXPANDING_STRICT",
    "V0_8_SIMPLE_CORE",
    "V0_8_CORE_PLUS_POOLB_5",
    "V0_8_CORE_PLUS_POOLB_10",
    "V0_8_CORE_PLUS_LOWVOL_5",
    "V0_8_CORE_PLUS_POOLB_LOWVOL_5_EACH",
    "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10",
    "FULL_SYSTEM_V0_4_ROUTER",
    "DEFENSIVE_SLEEVE_ONLY",
    "NIFTY_BUY_HOLD",
    "GOLD_BUY_HOLD",
]


V08_INTERNAL_COMPONENTS = [
    "OLD_POOL_A_CHAMPION_ONLY",
    "POOL_B_RECOVERY_ONLY",
    "LOW_VOL_SECTOR_ONLY",
    "DEFENSIVE_SLEEVE_ONLY",
]


def load_v08_components() -> pd.DataFrame:
    df = read_csv_safe(OUTPUT_DIR / "full_system_v0_7_equity_curve.csv")
    required = {
        "Date",
        "OLD_POOL_A_CHAMPION_ONLY",
        "DEFENSIVE_SLEEVE_ONLY",
        "POOL_B_RECOVERY_ONLY",
        "LOW_VOL_SECTOR_ONLY",
        "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10",
        "FULL_SYSTEM_V0_4_ROUTER",
        "NIFTY_BUY_HOLD",
        "GOLD_BUY_HOLD",
    }
    if df.empty or not required.issubset(df.columns):
        raise ValueError("Cannot build v0.8: full_system_v0_7_equity_curve.csv is missing required curves.")
    df = normalize_date_index(df, "Date")
    out = pd.DataFrame(index=df.index)
    for col in required - {"Date"}:
        out[col] = pd.to_numeric(df[col], errors="coerce")
    return out.dropna()


PRIOR_V08_METRICS = {
    "V0_8_SIMPLE_CORE": {
        "prior_total_return_pct": 304.3966,
        "prior_cagr_pct": 30.5562,
        "prior_max_drawdown_pct": -20.8212,
    },
    "V0_8_CORE_PLUS_POOLB_LOWVOL_5_EACH": {
        "prior_total_return_pct": 313.6343,
        "prior_cagr_pct": 31.1201,
        "prior_max_drawdown_pct": -20.8215,
    },
}


def snapshot_symbol_file_name(symbol: str) -> str:
    clean = str(symbol).strip().upper()
    mapping = {
        "^NSEI": "NIFTY.csv",
        "NIFTY": "NIFTY.csv",
        "NIFTY_50": "NIFTY.csv",
        "GOLD": "GOLDBEES.csv",
        "GOLDBEES": "GOLDBEES.csv",
        "GOLDBEES.NS": "GOLDBEES.csv",
        "BHARAT_BOND": "EBBETF0430.csv",
        "EBBETF0430": "EBBETF0430.csv",
        "EBBETF0430.NS": "EBBETF0430.csv",
    }
    if clean in mapping:
        return mapping[clean]
    if clean.endswith(".NS"):
        clean = clean[:-3]
    return f"{clean}.csv"


def required_v08_snapshot_symbols() -> list[str]:
    symbols = ["NIFTY", "GOLDBEES", "EBBETF0430"]
    trades = read_csv_safe(OLD_POOL_A_TRADES)
    if not trades.empty and "ticker" in trades.columns:
        symbols.extend(trades["ticker"].dropna().astype(str).str.upper().tolist())
    return sorted(set(symbols), key=lambda value: (value not in {"NIFTY", "GOLDBEES", "EBBETF0430"}, value))


def inspect_snapshot_symbol(data_dir: Path, symbol: str) -> dict[str, Any]:
    path = data_dir / snapshot_symbol_file_name(symbol)
    row: dict[str, Any] = {
        "record_type": "symbol",
        "symbol": symbol,
        "file_path": str(path),
        "file_exists": path.exists(),
        "row_count": 0,
        "has_date": False,
        "has_close": False,
        "latest_data_date": "",
        "missing_close": "",
        "status": "SNAPSHOT_MISSING_REQUIRED_SYMBOL",
        "reason": "",
        "data_source_mode": "RESEARCH_SNAPSHOT",
    }
    if not path.exists():
        row["reason"] = "Required snapshot CSV is missing."
        return row
    df = read_csv_safe(path)
    row["row_count"] = len(df)
    row["has_date"] = "Date" in df.columns or "date" in df.columns
    row["has_close"] = "Close" in df.columns or "close" in df.columns
    if df.empty:
        row["status"] = "SNAPSHOT_INVALID_REQUIRED_SYMBOL"
        row["reason"] = "Snapshot CSV is empty."
        return row
    if not row["has_date"] or not row["has_close"]:
        row["status"] = "SNAPSHOT_INVALID_REQUIRED_SYMBOL"
        row["reason"] = "Snapshot CSV must contain Date and Close columns."
        return row
    date_col = "Date" if "Date" in df.columns else "date"
    close_col = "Close" if "Close" in df.columns else "close"
    dates = pd.to_datetime(df[date_col], errors="coerce").dt.tz_localize(None)
    closes = pd.to_numeric(df[close_col], errors="coerce")
    row["latest_data_date"] = dates.max().date().isoformat() if not dates.dropna().empty else ""
    row["missing_close"] = int(closes.isna().sum())
    if dates.dropna().empty:
        row["status"] = "SNAPSHOT_INVALID_REQUIRED_SYMBOL"
        row["reason"] = "Snapshot CSV has no parseable dates."
    elif closes.dropna().empty:
        row["status"] = "SNAPSHOT_INVALID_REQUIRED_SYMBOL"
        row["reason"] = "Snapshot CSV has no numeric Close values."
    else:
        row["status"] = "OK"
        row["reason"] = "Snapshot CSV has usable Date and Close data."
    return row


def validate_v08_snapshot_data_dir(data_dir: Path) -> pd.DataFrame:
    return pd.DataFrame([inspect_snapshot_symbol(data_dir, symbol) for symbol in required_v08_snapshot_symbols()])


def load_snapshot_close_curve(data_dir: Path, symbol: str, display_name: str) -> CurveLoadResult:
    path = data_dir / snapshot_symbol_file_name(symbol)
    df = read_csv_safe(path)
    if df.empty:
        return CurveLoadResult(display_name, None, "UNUSABLE_FOR_CURVE", str(path), "Snapshot CSV missing or empty.")
    date_col = "Date" if "Date" in df.columns else "date" if "date" in df.columns else ""
    close_col = "Close" if "Close" in df.columns else "close" if "close" in df.columns else ""
    if not date_col or not close_col:
        return CurveLoadResult(display_name, None, "UNUSABLE_FOR_CURVE", str(path), "Snapshot CSV lacks Date/Close columns.")
    df = normalize_date_index(df[[date_col, close_col]].rename(columns={date_col: "Date", close_col: "Close"}), "Date")
    curve = normalize_curve(df["Close"])
    curve = curve[(curve.index >= START_DATE) & (curve.index <= END_DATE)]
    if curve.empty:
        return CurveLoadResult(display_name, None, "UNUSABLE_FOR_CURVE", str(path), "Snapshot curve has no rows inside replay window.")
    return CurveLoadResult(display_name, curve, "DAILY_TRUE", str(path), "Loaded from research snapshot data directory.")


def apply_v08_snapshot_overrides(components: pd.DataFrame, data_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    validation = validate_v08_snapshot_data_dir(data_dir)
    bad = validation[validation["status"] != "OK"]
    if not bad.empty:
        return components, validation

    nifty = load_snapshot_close_curve(data_dir, "NIFTY", "NIFTY_BUY_HOLD")
    gold = load_snapshot_close_curve(data_dir, "GOLDBEES", "GOLD_BUY_HOLD")
    bond = load_snapshot_close_curve(data_dir, "EBBETF0430", "BHARAT_BOND_BUY_HOLD")
    required = [nifty, gold, bond]
    if any(item.curve is None for item in required):
        for item in required:
            if item.curve is None:
                validation = pd.concat(
                    [
                        validation,
                        pd.DataFrame(
                            [
                                {
                                    "record_type": "curve",
                                    "symbol": item.name,
                                    "file_path": item.source,
                                    "file_exists": Path(item.source).exists(),
                                    "row_count": 0,
                                    "has_date": False,
                                    "has_close": False,
                                    "latest_data_date": "",
                                    "missing_close": "",
                                    "status": "SNAPSHOT_INVALID_REQUIRED_SYMBOL",
                                    "reason": item.notes,
                                    "data_source_mode": "RESEARCH_SNAPSHOT",
                                }
                            ]
                        ),
                    ],
                    ignore_index=True,
                )
        return components, validation

    out = components.copy()
    aligned = pd.DataFrame(index=out.index)
    aligned["NIFTY_BUY_HOLD"] = nifty.curve.reindex(out.index).ffill()
    aligned["GOLD_BUY_HOLD"] = gold.curve.reindex(out.index).ffill()
    aligned["BHARAT_BOND_BUY_HOLD"] = bond.curve.reindex(out.index).ffill()
    sleeve_base = 0.70 * aligned["GOLD_BUY_HOLD"] + 0.30 * aligned["BHARAT_BOND_BUY_HOLD"]
    aligned["DEFENSIVE_SLEEVE_ONLY"] = normalize_curve(sleeve_base)
    out[["NIFTY_BUY_HOLD", "GOLD_BUY_HOLD", "DEFENSIVE_SLEEVE_ONLY"]] = aligned[
        ["NIFTY_BUY_HOLD", "GOLD_BUY_HOLD", "DEFENSIVE_SLEEVE_ONLY"]
    ]
    out = out.dropna()
    validation = pd.concat(
        [
            validation,
            pd.DataFrame(
                [
                    {
                        "record_type": "component_override",
                        "symbol": "NIFTY_GOLD_BHARAT_BOND",
                        "file_path": str(data_dir),
                        "file_exists": data_dir.exists(),
                        "row_count": len(out),
                        "has_date": True,
                        "has_close": True,
                        "latest_data_date": validation["latest_data_date"].dropna().astype(str).max(),
                        "missing_close": "",
                        "status": "OK",
                        "reason": "NIFTY, gold, and defensive sleeve curves replaced from research snapshot.",
                        "data_source_mode": "RESEARCH_SNAPSHOT",
                    },
                    {
                        "record_type": "component_source_note",
                        "symbol": "POOL_A_POOL_B_LOW_VOL_COMPONENTS",
                        "file_path": str(OUTPUT_DIR / "full_system_v0_7_equity_curve.csv"),
                        "file_exists": (OUTPUT_DIR / "full_system_v0_7_equity_curve.csv").exists(),
                        "row_count": len(out),
                        "has_date": True,
                        "has_close": True,
                        "latest_data_date": out.index.max().date().isoformat() if not out.empty else "",
                        "missing_close": "",
                        "status": "OK",
                        "reason": "V0.8 still consumes existing component equity curves; required stock OHLCV snapshot files were validated for traceability.",
                        "data_source_mode": "DEFAULT_COMPONENT_CURVES_WITH_SNAPSHOT_BENCHMARKS",
                    },
                ]
            ),
        ],
        ignore_index=True,
    )
    return out, validation


def load_hmm_train_expanding_posture() -> tuple[pd.Series, pd.Timestamp, pd.Timestamp]:
    df = read_csv_safe(HMM_TRAIN_EXPANDING_POSTURE)
    if df.empty or "date" not in df.columns:
        raise ValueError("Cannot build v0.8: HMM_3_TRAIN_EXPANDING daily posture file is missing.")
    posture_col = "applied_posture" if "applied_posture" in df.columns else "allocation_posture"
    if posture_col not in df.columns:
        raise ValueError("Cannot build v0.8: HMM_3_TRAIN_EXPANDING posture file has no posture column.")
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.tz_localize(None)
    df = df.dropna(subset=["date"]).sort_values("date").drop_duplicates("date", keep="last")
    posture = df.set_index("date")[posture_col].astype(str).replace({"nan": np.nan}).dropna()
    if posture.empty:
        raise ValueError("Cannot build v0.8: HMM_3_TRAIN_EXPANDING posture has no valid rows.")
    return posture, pd.Timestamp(posture.index.min()), pd.Timestamp(posture.index.max())


def load_v08_ge4_applied_posture(index: pd.Index) -> pd.Series:
    ge4 = reconstruct_hmm_ge4_posture(index)
    return ge4["hmm_posture"].reindex(index).ffill().shift(1).fillna("DEFENSIVE_TILT").astype(str)


def align_v08_components_to_common_period(components: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    train_posture, train_start, train_end = load_hmm_train_expanding_posture()
    common = components[(components.index >= max(START_DATE, train_start)) & (components.index <= min(END_DATE, train_end))].copy()
    common = common.dropna()
    if common.empty:
        raise ValueError("Cannot build v0.8: no common period across v0.7 curves and persisted HMM train-expanding posture.")
    train_applied = train_posture.reindex(common.index).ffill()
    common = common[train_applied.notna()]
    train_applied = train_applied.reindex(common.index).ffill()
    if common.empty or train_applied.isna().all():
        raise ValueError("Cannot build v0.8: HMM train-expanding posture cannot be aligned to component curves.")
    return common, train_applied.astype(str)


def build_v08_pool_a_hmm_variant(
    name: str,
    components: pd.DataFrame,
    posture: pd.Series,
    strict: bool,
    pool_b_weight: float = 0.0,
    low_vol_weight: float = 0.0,
) -> tuple[pd.Series, pd.DataFrame]:
    returns = components[V08_INTERNAL_COMPONENTS].pct_change().fillna(0.0)
    pool_b_weight = max(float(pool_b_weight), 0.0)
    low_vol_weight = max(float(low_vol_weight), 0.0)
    old_base = max(1.0 - pool_b_weight - low_vol_weight, 0.0)
    base_risk_sum = old_base + pool_b_weight + low_vol_weight
    if base_risk_sum <= 0:
        old_base = 1.0
        base_risk_sum = 1.0
    old_base /= base_risk_sum
    pool_b_weight /= base_risk_sum
    low_vol_weight /= base_risk_sum

    daily_returns: list[float] = []
    rows: list[dict[str, Any]] = []
    aligned_posture = posture.reindex(components.index).ffill().fillna("DEFENSIVE_TILT").astype(str)
    for date in components.index:
        p = str(aligned_posture.loc[date])
        scaler = hmm_posture_scaler(p, strict=strict)
        old_w = old_base * scaler
        pool_b_w = pool_b_weight * scaler
        low_vol_w = low_vol_weight * scaler
        defensive_w = max(1.0 - old_w - pool_b_w - low_vol_w, 0.0)
        weight_sum = old_w + pool_b_w + low_vol_w + defensive_w
        if weight_sum > 0:
            old_w, pool_b_w, low_vol_w, defensive_w = [x / weight_sum for x in [old_w, pool_b_w, low_vol_w, defensive_w]]
        daily_return = (
            old_w * returns.loc[date, "OLD_POOL_A_CHAMPION_ONLY"]
            + pool_b_w * returns.loc[date, "POOL_B_RECOVERY_ONLY"]
            + low_vol_w * returns.loc[date, "LOW_VOL_SECTOR_ONLY"]
            + defensive_w * returns.loc[date, "DEFENSIVE_SLEEVE_ONLY"]
        )
        daily_returns.append(float(daily_return))
        rows.append(
            {
                "Date": date,
                "variant": name,
                "hmm_posture": p,
                "hmm_scaler": scaler,
                "old_pool_a_weight": old_w,
                "pool_b_weight": pool_b_w,
                "low_vol_sector_weight": low_vol_w,
                "defensive_sleeve_weight": defensive_w,
                "cash_weight": 0.0,
                "daily_return": float(daily_return),
                "pool_b_cap_pct": round(pool_b_weight * 100.0, 2),
                "low_vol_cap_pct": round(low_vol_weight * 100.0, 2),
                "source_hmm": "HMM_3_TRAIN_EXPANDING" if "TRAIN_EXPANDING" in name or name.startswith("V0_8") else "HMM_3_STATE_RECOVERY_SCORE_GE_4",
                "scaler_mode": "STRICT" if strict else "SOFT",
            }
        )
    return curve_from_weighted_returns(pd.Series(daily_returns, index=components.index)), pd.DataFrame(rows).set_index("Date")


def build_v08_static_variant(
    name: str,
    components: pd.DataFrame,
    weights: dict[str, float],
) -> tuple[pd.Series, pd.DataFrame]:
    returns = components[V08_INTERNAL_COMPONENTS].pct_change().fillna(0.0)
    daily_returns: list[float] = []
    rows: list[dict[str, Any]] = []
    for date in components.index:
        daily_return = sum(float(weights.get(component, 0.0)) * returns.loc[date, component] for component in V08_INTERNAL_COMPONENTS)
        daily_returns.append(float(daily_return))
        rows.append(
            {
                "Date": date,
                "variant": name,
                "hmm_posture": "NO_HMM",
                "hmm_scaler": 1.0,
                "old_pool_a_weight": float(weights.get("OLD_POOL_A_CHAMPION_ONLY", 0.0)),
                "pool_b_weight": float(weights.get("POOL_B_RECOVERY_ONLY", 0.0)),
                "low_vol_sector_weight": float(weights.get("LOW_VOL_SECTOR_ONLY", 0.0)),
                "defensive_sleeve_weight": float(weights.get("DEFENSIVE_SLEEVE_ONLY", 0.0)),
                "cash_weight": 0.0,
                "daily_return": float(daily_return),
                "pool_b_cap_pct": round(float(weights.get("POOL_B_RECOVERY_ONLY", 0.0)) * 100.0, 2),
                "low_vol_cap_pct": round(float(weights.get("LOW_VOL_SECTOR_ONLY", 0.0)) * 100.0, 2),
                "source_hmm": "NONE",
                "scaler_mode": "NONE",
            }
        )
    return curve_from_weighted_returns(pd.Series(daily_returns, index=components.index)), pd.DataFrame(rows).set_index("Date")


def build_v08_curves(components: pd.DataFrame, ge4_posture: pd.Series, train_posture: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.Series]]:
    curves = pd.DataFrame(index=components.index)
    allocations: list[pd.DataFrame] = []
    exposure_map: dict[str, pd.Series] = {}

    static_defs = {
        "OLD_POOL_A_FREE_RUN": {"OLD_POOL_A_CHAMPION_ONLY": 1.0},
        "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10": {"EXTERNAL": "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10"},
        "FULL_SYSTEM_V0_4_ROUTER": {"EXTERNAL": "FULL_SYSTEM_V0_4_ROUTER"},
        "DEFENSIVE_SLEEVE_ONLY": {"DEFENSIVE_SLEEVE_ONLY": 1.0},
        "NIFTY_BUY_HOLD": {"EXTERNAL": "NIFTY_BUY_HOLD"},
        "GOLD_BUY_HOLD": {"EXTERNAL": "GOLD_BUY_HOLD"},
    }
    for name, weights in static_defs.items():
        if "EXTERNAL" in weights:
            curves[name] = normalize_curve(components[str(weights["EXTERNAL"])])
            alloc_weights = {
                "OLD_POOL_A_CHAMPION_ONLY": 0.0,
                "POOL_B_RECOVERY_ONLY": 0.0,
                "LOW_VOL_SECTOR_ONLY": 0.0,
                "DEFENSIVE_SLEEVE_ONLY": 0.0,
            }
            if name == "NIFTY_BUY_HOLD" or name == "GOLD_BUY_HOLD":
                pass
            allocation = pd.DataFrame(
                {
                    "variant": name,
                    "hmm_posture": "EXTERNAL",
                    "hmm_scaler": 1.0,
                    "old_pool_a_weight": alloc_weights["OLD_POOL_A_CHAMPION_ONLY"],
                    "pool_b_weight": alloc_weights["POOL_B_RECOVERY_ONLY"],
                    "low_vol_sector_weight": alloc_weights["LOW_VOL_SECTOR_ONLY"],
                    "defensive_sleeve_weight": alloc_weights["DEFENSIVE_SLEEVE_ONLY"],
                    "cash_weight": 0.0,
                    "daily_return": curves[name].pct_change().fillna(0.0),
                    "pool_b_cap_pct": 0.0,
                    "low_vol_cap_pct": 0.0,
                    "source_hmm": "EXTERNAL",
                    "scaler_mode": "EXTERNAL",
                },
                index=components.index,
            )
        else:
            curve, allocation = build_v08_static_variant(name, components, weights)
            curves[name] = curve
        allocations.append(allocation)
        exposure_map[name] = pd.Series(100.0, index=components.index)

    variant_defs = [
        ("POOL_A_HMM_RECOVERY_SCORE_SOFT", ge4_posture, False, 0.0, 0.0),
        ("POOL_A_HMM_RECOVERY_SCORE_STRICT", ge4_posture, True, 0.0, 0.0),
        ("POOL_A_HMM_TRAIN_EXPANDING_SOFT", train_posture, False, 0.0, 0.0),
        ("POOL_A_HMM_TRAIN_EXPANDING_STRICT", train_posture, True, 0.0, 0.0),
        ("V0_8_SIMPLE_CORE", train_posture, True, 0.0, 0.0),
        ("V0_8_CORE_PLUS_POOLB_5", train_posture, True, 0.05, 0.0),
        ("V0_8_CORE_PLUS_POOLB_10", train_posture, True, 0.10, 0.0),
        ("V0_8_CORE_PLUS_LOWVOL_5", train_posture, True, 0.0, 0.05),
        ("V0_8_CORE_PLUS_POOLB_LOWVOL_5_EACH", train_posture, True, 0.05, 0.05),
    ]
    for name, posture, strict, pool_b_cap, low_vol_cap in variant_defs:
        curve, allocation = build_v08_pool_a_hmm_variant(name, components, posture, strict, pool_b_cap, low_vol_cap)
        curves[name] = curve
        allocations.append(allocation)
        exposure_map[name] = pd.Series(100.0, index=components.index)

    allocation_df = pd.concat(allocations).sort_index()
    curves = curves[[col for col in V08_VARIANT_ORDER if col in curves.columns]].dropna(how="all")
    return curves, allocation_df, exposure_map


def build_v08_allocation_summary(allocation: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for variant, group in allocation.groupby("variant"):
        postures = group["hmm_posture"].astype(str)
        switch_count = int((postures != postures.shift(1)).sum() - 1) if len(postures) > 1 else 0
        rows.append(
            {
                "variant": variant,
                "hmm_posture_switch_count": max(switch_count, 0),
                "average_risk_allocation_pct": round(float((group["old_pool_a_weight"] + group["pool_b_weight"] + group["low_vol_sector_weight"]).mean() * 100.0), 2),
                "average_defensive_allocation_pct": round(float(group["defensive_sleeve_weight"].mean() * 100.0), 2),
                "average_old_pool_a_allocation_pct": round(float(group["old_pool_a_weight"].mean() * 100.0), 2),
                "average_pool_b_allocation_pct": round(float(group["pool_b_weight"].mean() * 100.0), 2),
                "average_low_vol_allocation_pct": round(float(group["low_vol_sector_weight"].mean() * 100.0), 2),
                "dominant_hmm_posture": str(postures.mode().iloc[0]) if not postures.mode().empty else "UNKNOWN",
                "rows": int(len(group)),
            }
        )
    return pd.DataFrame(rows)


def enrich_v08_summary(summary: pd.DataFrame, allocation_summary: pd.DataFrame, curves: pd.DataFrame) -> pd.DataFrame:
    if summary.empty:
        return summary
    quality = {
        "OLD_POOL_A_FREE_RUN": "DAILY_TRUE_EXACT_REPLAY",
        "POOL_A_HMM_RECOVERY_SCORE_SOFT": "HMM_GE4_RECONSTRUCTED_ADVISOR",
        "POOL_A_HMM_RECOVERY_SCORE_STRICT": "HMM_GE4_RECONSTRUCTED_ADVISOR",
        "POOL_A_HMM_TRAIN_EXPANDING_SOFT": "HMM_TRAIN_EXPANDING_PERSISTED_POSTURE",
        "POOL_A_HMM_TRAIN_EXPANDING_STRICT": "HMM_TRAIN_EXPANDING_PERSISTED_POSTURE",
        "V0_8_SIMPLE_CORE": "SIMPLIFIED_POOL_A_HMM_RESEARCH_REPLAY",
        "V0_8_CORE_PLUS_POOLB_5": "SIMPLIFIED_CORE_PLUS_WATCH_POOLB",
        "V0_8_CORE_PLUS_POOLB_10": "SIMPLIFIED_CORE_PLUS_WATCH_POOLB",
        "V0_8_CORE_PLUS_LOWVOL_5": "SIMPLIFIED_CORE_PLUS_WATCH_LOWVOL",
        "V0_8_CORE_PLUS_POOLB_LOWVOL_5_EACH": "SIMPLIFIED_CORE_PLUS_WATCH_SATELLITES",
        "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10": "V0_7_REFERENCE_RESEARCH_REPLAY",
        "FULL_SYSTEM_V0_4_ROUTER": "V0_4_REFERENCE_RESEARCH_REPLAY",
        "DEFENSIVE_SLEEVE_ONLY": "DAILY_TRUE_DEFENSIVE_SLEEVE",
        "NIFTY_BUY_HOLD": "DAILY_TRUE",
        "GOLD_BUY_HOLD": "DAILY_TRUE",
    }
    summary = summary.copy()
    summary.insert(1, "data_quality", summary["variant"].map(quality).fillna("UNKNOWN"))
    yearly = yearly_returns_from_curves(curves).set_index("year") if not curves.empty else pd.DataFrame()
    old_curve = curves["OLD_POOL_A_FREE_RUN"] if "OLD_POOL_A_FREE_RUN" in curves.columns else pd.Series(dtype=float)
    v07_curve = (
        curves["FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10"]
        if "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10" in curves.columns
        else pd.Series(dtype=float)
    )
    old_years: list[int] = []
    old_excess: list[float] = []
    old_dd_improvement: list[float] = []
    v07_years: list[int] = []
    v07_excess: list[float] = []
    v07_dd_improvement: list[float] = []
    for _, row in summary.iterrows():
        variant = str(row["variant"])
        curve = pd.to_numeric(curves.get(variant, pd.Series(dtype=float)), errors="coerce").dropna()
        if curve.empty or old_curve.empty:
            old_years.append(0)
            old_excess.append(np.nan)
            old_dd_improvement.append(np.nan)
        else:
            aligned_old = pd.concat([curve.rename("variant"), old_curve.rename("old")], axis=1).dropna()
            if variant == "OLD_POOL_A_FREE_RUN":
                old_years.append(0)
            else:
                old_yr = yearly[[variant, "OLD_POOL_A_FREE_RUN"]].dropna() if variant in yearly.columns and "OLD_POOL_A_FREE_RUN" in yearly.columns else pd.DataFrame()
                old_years.append(int((old_yr[variant] > old_yr["OLD_POOL_A_FREE_RUN"]).sum()) if not old_yr.empty else 0)
            old_excess.append(round(float(total_return_pct(aligned_old["variant"]) - total_return_pct(aligned_old["old"])), 2) if len(aligned_old) >= 2 else np.nan)
            old_dd_improvement.append(
                round(float(drawdown_from_curve(aligned_old["variant"]).min() - drawdown_from_curve(aligned_old["old"]).min()), 2)
                if len(aligned_old) >= 2
                else np.nan
            )
        if curve.empty or v07_curve.empty:
            v07_years.append(0)
            v07_excess.append(np.nan)
            v07_dd_improvement.append(np.nan)
        else:
            aligned_v07 = pd.concat([curve.rename("variant"), v07_curve.rename("v07")], axis=1).dropna()
            if variant == "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10":
                v07_years.append(0)
            else:
                v07_yr = yearly[[variant, "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10"]].dropna() if variant in yearly.columns and "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10" in yearly.columns else pd.DataFrame()
                v07_years.append(int((v07_yr[variant] > v07_yr["FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10"]).sum()) if not v07_yr.empty else 0)
            v07_excess.append(round(float(total_return_pct(aligned_v07["variant"]) - total_return_pct(aligned_v07["v07"])), 2) if len(aligned_v07) >= 2 else np.nan)
            v07_dd_improvement.append(
                round(float(drawdown_from_curve(aligned_v07["variant"]).min() - drawdown_from_curve(aligned_v07["v07"]).min()), 2)
                if len(aligned_v07) >= 2
                else np.nan
            )
    summary["years_beating_old_pool_a"] = old_years
    summary["excess_return_vs_old_pool_a_pct"] = old_excess
    summary["drawdown_improvement_vs_old_pool_a_pct"] = old_dd_improvement
    summary["years_beating_v0_7"] = v07_years
    summary["excess_return_vs_v0_7_pct"] = v07_excess
    summary["drawdown_improvement_vs_v0_7_pct"] = v07_dd_improvement
    merged = summary.merge(allocation_summary, on="variant", how="left")
    return merged


def load_turnover_annualized_map() -> dict[str, float]:
    df = read_csv_safe(TURNOVER_ENGINE_SUMMARY)
    defaults = {
        "OLD_POOL_A_CHAMPION_ONLY": 30.605,
        "POOL_B_RECOVERY_ONLY": 1.222,
        "LOW_VOL_SECTOR_ONLY": 9.744,
        "DEFENSIVE_SLEEVE_ONLY": 0.376,
        "NIFTY_BUY_HOLD": 0.376,
        "GOLD_BUY_HOLD": 0.376,
        "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10": 23.886,
        "FULL_SYSTEM_V0_4_ROUTER": 33.995,
    }
    if df.empty:
        return defaults
    engine_to_component = {
        "OLD_POOL_A_CHAMPION": "OLD_POOL_A_CHAMPION_ONLY",
        "POOL_B_RECOVERY": "POOL_B_RECOVERY_ONLY",
        "LOW_VOL_SECTOR_ROTATION": "LOW_VOL_SECTOR_ONLY",
        "DEFENSIVE_SLEEVE": "DEFENSIVE_SLEEVE_ONLY",
    }
    for _, row in df.iterrows():
        engine = str(row.get("engine", ""))
        turnover = pd.to_numeric(pd.Series([row.get("annualized_turnover")]), errors="coerce").iloc[0]
        if pd.isna(turnover):
            continue
        if engine in engine_to_component:
            defaults[engine_to_component[engine]] = float(turnover)
        else:
            defaults[engine] = float(turnover)
    return defaults


def cost_adjust_v08_curve(
    variant: str,
    raw_curve: pd.Series,
    allocation: pd.DataFrame,
    turnover_map: dict[str, float],
    cost_bps: float = 25.0,
) -> tuple[pd.Series, str, float]:
    raw = pd.to_numeric(raw_curve, errors="coerce").dropna()
    if raw.empty:
        return pd.Series(dtype=float), "UNAVAILABLE", np.nan
    returns = raw.pct_change().fillna(0.0)
    if variant in {"FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10", "FULL_SYSTEM_V0_4_ROUTER", "NIFTY_BUY_HOLD", "GOLD_BUY_HOLD"}:
        annual_turnover = turnover_map.get(variant, turnover_map.get("NIFTY_BUY_HOLD", 0.376))
        daily_turnover = pd.Series(float(annual_turnover) / 252.0, index=raw.index)
        label = "CONSERVATIVE_HALF_TURNOVER_25BPS_APPROX_EXTERNAL"
    else:
        group = allocation[allocation["variant"] == variant].reindex(raw.index)
        if group.empty:
            daily_turnover = pd.Series(0.0, index=raw.index)
            label = "UNKNOWN_TURNOVER_APPROX"
        else:
            component_turnover = (
                group["old_pool_a_weight"].fillna(0.0) * turnover_map.get("OLD_POOL_A_CHAMPION_ONLY", 30.605)
                + group["pool_b_weight"].fillna(0.0) * turnover_map.get("POOL_B_RECOVERY_ONLY", 1.222)
                + group["low_vol_sector_weight"].fillna(0.0) * turnover_map.get("LOW_VOL_SECTOR_ONLY", 9.744)
                + group["defensive_sleeve_weight"].fillna(0.0) * turnover_map.get("DEFENSIVE_SLEEVE_ONLY", 0.376)
            ) / 252.0
            weight_cols = ["old_pool_a_weight", "pool_b_weight", "low_vol_sector_weight", "defensive_sleeve_weight", "cash_weight"]
            allocation_turnover = group[weight_cols].fillna(0.0).diff().abs().sum(axis=1).fillna(0.0) / 2.0
            daily_turnover = component_turnover + allocation_turnover
            label = "CONSERVATIVE_HALF_TURNOVER_25BPS_APPROX_COMPONENT_PLUS_ALLOCATION"
    conservative_turnover = 0.50 * daily_turnover.reindex(raw.index).fillna(0.0)
    stressed_returns = returns - conservative_turnover * (cost_bps / 10000.0)
    return curve_from_weighted_returns(stressed_returns), label, float(conservative_turnover.sum())


def build_v08_cost_adjusted_summary(curves: pd.DataFrame, allocation: pd.DataFrame) -> pd.DataFrame:
    turnover_map = load_turnover_annualized_map()
    rows: list[dict[str, Any]] = []
    for variant in curves.columns:
        raw_curve = curves[variant].dropna()
        cost_curve, label, turnover_total = cost_adjust_v08_curve(variant, raw_curve, allocation, turnover_map)
        raw_total = total_return_pct(raw_curve)
        raw_dd = float(drawdown_from_curve(raw_curve).min()) if not raw_curve.empty else np.nan
        cost_total = total_return_pct(cost_curve)
        cost_dd = float(drawdown_from_curve(cost_curve).min()) if not cost_curve.empty else np.nan
        rows.append(
            {
                "variant": variant,
                "cost_model": label,
                "cost_bps": 25,
                "estimated_conservative_turnover_total": round(turnover_total, 3) if not pd.isna(turnover_total) else np.nan,
                "raw_return_pct": round(float(raw_total), 2) if not pd.isna(raw_total) else np.nan,
                "cost_adjusted_return_pct": round(float(cost_total), 2) if not pd.isna(cost_total) else np.nan,
                "raw_max_drawdown_pct": round(float(raw_dd), 2) if not pd.isna(raw_dd) else np.nan,
                "cost_adjusted_max_drawdown_pct": round(float(cost_dd), 2) if not pd.isna(cost_dd) else np.nan,
                "cost_adjusted_return_drawdown_score": round(float(cost_total) / abs(cost_dd), 3) if not pd.isna(cost_total) and cost_dd < 0 else np.nan,
                "return_loss_pct_points": round(float(cost_total - raw_total), 2) if not pd.isna(cost_total) and not pd.isna(raw_total) else np.nan,
                "data_quality": "APPROX",
            }
        )
    return pd.DataFrame(rows)


def build_v08_satellite_contribution(summary: pd.DataFrame) -> pd.DataFrame:
    if summary.empty:
        return pd.DataFrame()
    lookup = summary.set_index("variant")
    base_variant = "V0_8_SIMPLE_CORE"
    rows: list[dict[str, Any]] = []
    if base_variant not in lookup.index:
        return pd.DataFrame()
    base_return = float(lookup.loc[base_variant, "total_return_pct"])
    base_dd = float(lookup.loc[base_variant, "max_drawdown_pct"])
    for variant in [
        "V0_8_CORE_PLUS_POOLB_5",
        "V0_8_CORE_PLUS_POOLB_10",
        "V0_8_CORE_PLUS_LOWVOL_5",
        "V0_8_CORE_PLUS_POOLB_LOWVOL_5_EACH",
        "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10",
    ]:
        if variant not in lookup.index:
            continue
        rows.append(
            {
                "variant": variant,
                "comparison_base": base_variant,
                "return_delta_vs_simple_core_pct_points": round(float(lookup.loc[variant, "total_return_pct"]) - base_return, 2),
                "drawdown_delta_vs_simple_core_pct_points": round(float(lookup.loc[variant, "max_drawdown_pct"]) - base_dd, 2),
                "interpretation": "adds_value" if float(lookup.loc[variant, "total_return_pct"]) > base_return and float(lookup.loc[variant, "max_drawdown_pct"]) >= base_dd else "does_not_clearly_add_value",
            }
        )
    return pd.DataFrame(rows)


def write_v08_report(
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    cost_summary: pd.DataFrame,
    satellite: pd.DataFrame,
    allocation_summary: pd.DataFrame,
    common_start: pd.Timestamp,
    common_end: pd.Timestamp,
    out_path: Path,
) -> None:
    best_raw = summary.loc[summary["total_return_pct"].idxmax()] if not summary.empty else pd.Series(dtype=object)
    best_cost = cost_summary.loc[cost_summary["cost_adjusted_return_drawdown_score"].idxmax()] if not cost_summary.empty else pd.Series(dtype=object)
    v07 = summary[summary["variant"] == "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10"]
    simple = summary[summary["variant"] == "V0_8_SIMPLE_CORE"]
    complexity_text = "V0.8 simple core beats full v0.7 raw." if not v07.empty and not simple.empty and float(simple.iloc[0]["total_return_pct"]) > float(v07.iloc[0]["total_return_pct"]) else "Full v0.7 remains competitive against the simple core."
    lines = [
        "# Full System Historical Replay v0.8 - Simplified Pool A + HMM Router",
        "",
        "Research/backtest simulation only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, or change `approved_universe.json`.",
        "",
        "## Executive Verdict",
        f"Common period: **{common_start.strftime('%Y-%m-%d')} to {common_end.strftime('%Y-%m-%d')}**.",
        f"Best raw variant: **{best_raw.get('variant', 'N/A')}** with return **{best_raw.get('total_return_pct', np.nan)}%** and max DD **{best_raw.get('max_drawdown_pct', np.nan)}%**.",
        f"Best cost-adjusted variant by return/DD: **{best_cost.get('variant', 'N/A')}** with cost-adjusted return **{best_cost.get('cost_adjusted_return_pct', np.nan)}%** and max DD **{best_cost.get('cost_adjusted_max_drawdown_pct', np.nan)}%**.",
        complexity_text,
        "",
        "## Why v0.8 Tests A Simplified Architecture",
        "The Pool A governance audit showed that HMM-scaled Pool A can challenge the full multi-sleeve v0.7 router. v0.8 therefore tests whether Old Pool A plus HMM posture and Defensive Sleeve is enough before adding Pool B or Low-Vol complexity.",
        "",
        "## HMM_3_TRAIN_EXPANDING Eligibility",
        "The train-expanding HMM daily posture is persisted and eligible for research testing. It remains research-only and cannot bypass Strategy Health Monitor or production routing controls.",
        "",
        "## Raw Comparison",
        markdown_table(summary),
        "",
        "## Cost-Adjusted Comparison",
        "Cost adjustment uses the recommended CONSERVATIVE_HALF_TURNOVER at 25 bps where exact reconstruction is unavailable. Values are labeled APPROX.",
        markdown_table(cost_summary),
        "",
        "## Yearly Returns",
        markdown_table(yearly),
        "",
        "## Allocation Summary",
        markdown_table(allocation_summary),
        "",
        "## Satellite Contribution",
        markdown_table(satellite),
        "",
        "## 2022 Analysis",
        "The HMM-scaled variants are judged partly on whether 2022 stress/chop protection survives. Compare the `return_2022_pct` column against free Pool A and v0.7.",
        "",
        "## 2023 Bull Participation",
        "The train-expanding HMM posture is included because prior HMM tuning improved 2023 participation without discarding stress protection. Compare `return_2023_pct` across simple core, recovery-score HMM, and full v0.7.",
        "",
        "## Drawdown Analysis",
        "The simplified core must earn its place by reducing drawdown versus Old Pool A or by materially improving return/DD versus full v0.7.",
        "",
        "## Recommended Baseline",
        "Use the best cost-adjusted v0.8 candidate as the current research challenger only if the freshness chain is refreshed and the corporate-action/data guard checklist is completed. Until then, treat v0.8 as a research baseline candidate, not production governance.",
        "",
        "## Router Complexity",
        "If Pool B and Low-Vol rows do not improve return or drawdown versus `V0_8_SIMPLE_CORE`, router complexity should be reduced and satellites should stay as watched challengers.",
        "",
        "## Remaining Limitations",
        "- Freshness chain previously carried WARN_STALE.",
        "- Corporate Action/Data Guard is not promoted yet.",
        "- Cost adjustment is approximate and not a broker execution ledger.",
        "- HMM_3_TRAIN_EXPANDING is eligible for research testing only, not production.",
        "",
        "## Next Task",
        "Refresh the v0.8/v0.7 input chain, rerun the data freshness guard, and complete the corporate action/data guard checklist before any governance promotion.",
    ]
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_v08_html(summary: pd.DataFrame, out_path: Path) -> None:
    best = summary.loc[summary["return_drawdown_score"].idxmax()] if not summary.empty else pd.Series(dtype=object)
    html = f"""<!doctype html>
<html><head><meta charset=\"utf-8\"><title>Full System v0.8 Replay</title></head>
<body>
<h1>Full System Historical Replay v0.8</h1>
<p>Research-only simplified Pool A + HMM router.</p>
<p><strong>Best return/DD:</strong> {best.get('variant', 'N/A')} ({best.get('return_drawdown_score', 'N/A')})</p>
</body></html>
"""
    out_path.write_text(html, encoding="utf-8")


def enrich_v08_snapshot_summary(summary: pd.DataFrame, data_dir: Path, validation: pd.DataFrame) -> pd.DataFrame:
    out = summary.copy()
    good_dates = validation.loc[validation["status"] == "OK", "latest_data_date"].dropna().astype(str)
    latest_date = max([value for value in good_dates if value], default="")
    invalid = validation[validation["status"] != "OK"]
    out["data_source_mode"] = "RESEARCH_SNAPSHOT"
    out["data_dir_used"] = str(data_dir)
    out["latest_data_date_used"] = latest_date
    out["missing_symbols"] = ",".join(invalid.loc[invalid["status"] == "SNAPSHOT_MISSING_REQUIRED_SYMBOL", "symbol"].astype(str))
    out["stale_symbols"] = ""
    out["snapshot_validation_status"] = "SNAPSHOT_VALIDATED" if invalid.empty else "SNAPSHOT_INVALID_REQUIRED_SYMBOLS"
    for variant, metrics in PRIOR_V08_METRICS.items():
        mask = out["variant"] == variant
        if not mask.any():
            continue
        for key, value in metrics.items():
            out.loc[mask, key] = value
        out.loc[mask, "return_shift_vs_prior_pct"] = out.loc[mask, "total_return_pct"].astype(float) - metrics["prior_total_return_pct"]
        out.loc[mask, "cagr_shift_vs_prior_pct"] = out.loc[mask, "cagr_pct"].astype(float) - metrics["prior_cagr_pct"]
        out.loc[mask, "max_dd_shift_vs_prior_pct"] = out.loc[mask, "max_drawdown_pct"].astype(float) - metrics["prior_max_drawdown_pct"]
    return out


def write_v08_snapshot_report(
    summary: pd.DataFrame,
    data_chain: pd.DataFrame,
    common_start: pd.Timestamp | None,
    common_end: pd.Timestamp | None,
    out_path: Path,
) -> None:
    invalid = data_chain[data_chain["status"] != "OK"] if not data_chain.empty and "status" in data_chain.columns else pd.DataFrame()
    status = "SNAPSHOT_VALIDATED" if invalid.empty else "SNAPSHOT_INVALID_REQUIRED_SYMBOLS"
    latest_values = data_chain.get("latest_data_date", pd.Series(dtype=str)).dropna().astype(str) if not data_chain.empty else pd.Series(dtype=str)
    latest = max([value for value in latest_values if value], default="")
    lines = [
        "# Full System v0.8 Research Snapshot Replay",
        "",
        "Research/backtest simulation only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify `paper_trades.json`, `master_regime.json`, `approved_universe.json`, root `data_cache`, archive files, or live strategy/execution logic.",
        "",
        "## Executive Verdict",
        f"- Snapshot validation status: `{status}`",
        f"- Latest snapshot data date used: `{latest}`",
        f"- Common replay period: `{common_start.strftime('%Y-%m-%d') if common_start is not None else 'N/A'}` to `{common_end.strftime('%Y-%m-%d') if common_end is not None else 'N/A'}`",
        "- Data source mode: `RESEARCH_SNAPSHOT`",
        "",
    ]
    if not invalid.empty:
        lines.extend(
            [
                "## Fail-Closed Result",
                "The research snapshot is not usable for v0.8 replay because one or more required files are missing or lack usable `Date` and `Close` data. The replay did not fall back to canonical caches.",
                "",
                "## Invalid Required Inputs",
                markdown_table(invalid[["symbol", "file_path", "status", "reason"]].head(100)),
                "",
                "## Exact Next Task",
                "Refresh or repair the research snapshot so every required CSV has parseable `Date` and numeric `Close` columns, then rerun this command.",
            ]
        )
    else:
        compare_cols = [
            col
            for col in [
                "variant",
                "total_return_pct",
                "cagr_pct",
                "max_drawdown_pct",
                "prior_total_return_pct",
                "prior_cagr_pct",
                "prior_max_drawdown_pct",
                "return_shift_vs_prior_pct",
                "cagr_shift_vs_prior_pct",
                "max_dd_shift_vs_prior_pct",
                "snapshot_validation_status",
            ]
            if col in summary.columns
        ]
        lines.extend(
            [
                "## Snapshot Summary",
                markdown_table(summary[compare_cols]),
                "",
                "## Data Chain",
                markdown_table(data_chain.head(120)),
                "",
                "## Interpretation",
                "The snapshot mode validates required stock OHLCV files and replaces NIFTY, GOLDBEES, and defensive sleeve benchmark curves from the supplied research data directory. Existing Pool A, Pool B, and Low-Vol component curves remain report-local research components until their own raw-snapshot rebuilds are implemented.",
                "",
                "## Next Task",
                "Rerun the V0.8 freshness/governance recertification using these snapshot outputs and keep production/tiny-paper permissions blocked until the central gates clear.",
            ]
        )
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_v08_snapshot_failure_outputs(data_dir: Path, data_chain: pd.DataFrame) -> None:
    SNAPSHOT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    summary = pd.DataFrame(
        [
            {
                "variant": "V0_8_SNAPSHOT_REPLAY_BLOCKED",
                "total_return_pct": np.nan,
                "cagr_pct": np.nan,
                "max_drawdown_pct": np.nan,
                "data_source_mode": "RESEARCH_SNAPSHOT",
                "data_dir_used": str(data_dir),
                "latest_data_date_used": "",
                "missing_symbols": ",".join(data_chain.loc[data_chain["status"] == "SNAPSHOT_MISSING_REQUIRED_SYMBOL", "symbol"].astype(str)),
                "stale_symbols": "",
                "snapshot_validation_status": "SNAPSHOT_INVALID_REQUIRED_SYMBOLS",
                "reason_codes": "SNAPSHOT_MISSING_REQUIRED_SYMBOLS;SNAPSHOT_INVALID_REQUIRED_SYMBOLS;NO_CANONICAL_FALLBACK",
            }
        ]
    )
    summary.to_csv(SNAPSHOT_OUTPUT_DIR / "full_system_v0_8_snapshot_summary.csv", index=False)
    pd.DataFrame().to_csv(SNAPSHOT_OUTPUT_DIR / "full_system_v0_8_snapshot_equity_curve.csv", index=False)
    pd.DataFrame().to_csv(SNAPSHOT_OUTPUT_DIR / "full_system_v0_8_snapshot_drawdown.csv", index=False)
    data_chain.to_csv(SNAPSHOT_OUTPUT_DIR / "full_system_v0_8_snapshot_data_chain.csv", index=False)
    write_v08_snapshot_report(summary, data_chain, None, None, SNAPSHOT_OUTPUT_DIR / "full_system_v0_8_snapshot_report.md")


def run_historical_replay_v08(
    start_year: int = DEFAULT_START_YEAR,
    end_year: int = DEFAULT_END_YEAR,
    data_dir: str | None = None,
) -> None:
    output_dir = SNAPSHOT_OUTPUT_DIR if data_dir else OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    set_replay_window(start_year, end_year)

    components = load_v08_components()
    snapshot_validation = pd.DataFrame()
    snapshot_data_dir: Path | None = None
    if data_dir:
        snapshot_data_dir = Path(data_dir)
        if not snapshot_data_dir.is_absolute():
            snapshot_data_dir = ROOT / snapshot_data_dir
        components, snapshot_validation = apply_v08_snapshot_overrides(components, snapshot_data_dir)
        if not snapshot_validation.empty and (snapshot_validation["status"] != "OK").any():
            write_v08_snapshot_failure_outputs(snapshot_data_dir, snapshot_validation)
            print("SNAPSHOT_INVALID_REQUIRED_SYMBOLS: v0.8 replay did not run and did not fall back to canonical caches.")
            print(f"Output dir : {SNAPSHOT_OUTPUT_DIR}")
            return
    components, train_posture = align_v08_components_to_common_period(components)
    ge4_posture = load_v08_ge4_applied_posture(components.index)
    curves, allocation, exposure_map = build_v08_curves(components, ge4_posture, train_posture)
    curves = curves.dropna()
    if curves.empty:
        raise ValueError("Cannot build v0.8: no valid curves were produced.")

    drawdowns = build_drawdown_frame(curves)
    allocation_summary = build_v08_allocation_summary(allocation)
    summary = build_v06_summary(curves, exposure_map)
    summary = enrich_v08_summary(summary, allocation_summary, curves)
    if snapshot_data_dir is not None:
        summary = enrich_v08_snapshot_summary(summary, snapshot_data_dir, snapshot_validation)
    yearly = yearly_returns_from_curves(curves)
    cost_summary = build_v08_cost_adjusted_summary(curves, allocation)
    satellite = build_v08_satellite_contribution(summary)

    curves.index.name = "Date"
    drawdowns.index.name = "Date"
    allocation.index.name = "Date"
    if snapshot_data_dir is not None:
        curves.to_csv(output_dir / "full_system_v0_8_snapshot_equity_curve.csv")
        summary.to_csv(output_dir / "full_system_v0_8_snapshot_summary.csv", index=False)
        drawdowns.to_csv(output_dir / "full_system_v0_8_snapshot_drawdown.csv")
        snapshot_validation.to_csv(output_dir / "full_system_v0_8_snapshot_data_chain.csv", index=False)
    else:
        curves.to_csv(output_dir / "full_system_v0_8_equity_curve.csv")
        summary.to_csv(output_dir / "full_system_v0_8_summary.csv", index=False)
        yearly.to_csv(output_dir / "full_system_v0_8_yearly_returns.csv", index=False)
        drawdowns.to_csv(output_dir / "full_system_v0_8_drawdown.csv")
        allocation_summary.to_csv(output_dir / "full_system_v0_8_allocation_summary.csv", index=False)
        cost_summary.to_csv(output_dir / "full_system_v0_8_cost_adjusted_summary.csv", index=False)
        satellite.to_csv(output_dir / "full_system_v0_8_satellite_contribution.csv", index=False)

    equity_plot = curves[[col for col in V08_VARIANT_ORDER if col in curves.columns]]
    drawdown_plot = drawdowns[[col for col in V08_VARIANT_ORDER if col in drawdowns.columns]]
    if snapshot_data_dir is not None:
        plot_equity(equity_plot, output_dir / "full_system_v0_8_snapshot_equity_curve.png", "Full System v0.8 - Research Snapshot")
        plot_drawdown(drawdown_plot, output_dir / "full_system_v0_8_snapshot_drawdown_curve.png", "Full System v0.8 - Research Snapshot Drawdown")
        write_v08_snapshot_report(
            summary=summary,
            data_chain=snapshot_validation,
            common_start=curves.index.min(),
            common_end=curves.index.max(),
            out_path=output_dir / "full_system_v0_8_snapshot_report.md",
        )
    else:
        plot_equity(equity_plot, output_dir / "full_system_v0_8_equity_curve.png", "Full System v0.8 - Simplified Pool A + HMM Router")
        plot_drawdown(drawdown_plot, output_dir / "full_system_v0_8_drawdown_curve.png", "Full System v0.8 - Drawdown")
        write_v08_report(
            summary=summary,
            yearly=yearly,
            cost_summary=cost_summary,
            satellite=satellite,
            allocation_summary=allocation_summary,
            common_start=curves.index.min(),
            common_end=curves.index.max(),
            out_path=output_dir / "full_system_v0_8_report.md",
        )
        write_v08_html(summary, output_dir / "full_system_v0_8_report.html")

    best_raw = summary.loc[summary["total_return_pct"].idxmax()]
    best_cost = cost_summary.loc[cost_summary["cost_adjusted_return_drawdown_score"].idxmax()]
    print("=" * 72)
    print(" Quant Sniper v8 - Full System Historical Replay v0.8")
    print("=" * 72)
    print(f"Common period: {curves.index.min().strftime('%Y-%m-%d')} to {curves.index.max().strftime('%Y-%m-%d')}")
    print(f"Best raw variant: {best_raw['variant']} return={best_raw['total_return_pct']:.2f}% max_dd={best_raw['max_drawdown_pct']:.2f}%")
    print(
        f"Best cost-adjusted variant: {best_cost['variant']} "
        f"return={best_cost['cost_adjusted_return_pct']:.2f}% "
        f"max_dd={best_cost['cost_adjusted_max_drawdown_pct']:.2f}%"
    )
    print("Variants tested:")
    for col in curves.columns:
        row = summary[summary["variant"] == col]
        if row.empty:
            continue
        print(f"  {col:45s} return={row.iloc[0]['total_return_pct']:>7.2f}% max_dd={row.iloc[0]['max_drawdown_pct']:>7.2f}%")
    if snapshot_data_dir is not None:
        print(f"Data source mode: RESEARCH_SNAPSHOT ({snapshot_data_dir})")
    print(f"Output dir : {output_dir}")
    print("=" * 72)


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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Research-only Full System Historical Replay builder.")
    parser.add_argument(
        "--version",
        choices=["v0.1", "v0.3", "v0.4", "v0.5", "v0.6", "v0.7", "v0.8"],
        default="v0.3",
        help="Replay version to generate. Default v0.3 includes Pool B research replay.",
    )
    parser.add_argument(
        "--start-year",
        type=int,
        default=DEFAULT_START_YEAR,
        help=f"Requested replay start year. Default {DEFAULT_START_YEAR}.",
    )
    parser.add_argument(
        "--end-year",
        type=int,
        default=DEFAULT_END_YEAR,
        help=f"Requested replay end year. Default {DEFAULT_END_YEAR}.",
    )
    parser.add_argument(
        "--data-dir",
        default=None,
        help=(
            "Optional research-only OHLCV snapshot directory for v0.8. "
            "When supplied, v0.8 validates required Date/Close CSVs and writes snapshot outputs under reports/full_system_replay_snapshot."
        ),
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if args.version == "v0.1":
        set_replay_window(args.start_year, args.end_year)
        run_historical_replay()
    elif args.version == "v0.3":
        run_historical_replay_v03(start_year=args.start_year, end_year=args.end_year)
    elif args.version == "v0.4":
        run_historical_replay_v04(start_year=args.start_year, end_year=args.end_year)
    elif args.version == "v0.5":
        run_historical_replay_v05(start_year=args.start_year, end_year=args.end_year)
    elif args.version == "v0.6":
        run_historical_replay_v06(start_year=args.start_year, end_year=args.end_year)
    elif args.version == "v0.7":
        run_historical_replay_v07(start_year=args.start_year, end_year=args.end_year)
    else:
        run_historical_replay_v08(start_year=args.start_year, end_year=args.end_year, data_dir=args.data_dir)
