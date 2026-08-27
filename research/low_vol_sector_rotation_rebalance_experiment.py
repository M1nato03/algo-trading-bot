"""Low-Vol Sector Rotation rebalance frequency experiment.

Research-only backtest comparing monthly, biweekly, weekly, confirmed weekly,
and monthly-with-weekly-risk-check variants. Outputs are written under
reports/sector_rotation_rebalance/ only.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import math
import os
import sys

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
# repo convention (see old_pool_a_pit_evidence_candidate_importer.py): put the
# project root on the path so `research.*` resolves when run as a script
sys.path.insert(0, str(ROOT))
from research.pit_sector_membership import (  # noqa: E402
    attach_sectors, attach_sectors_frozen, proven_from, UNPROVEN,
)
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "sector_rotation_rebalance"

RAW_PRICE_CACHE = ROOT / "archive" / "raw_nifty500_cache.csv"
FUNDAMENTAL_V2 = REPORTS / "fundamental_scorecard" / "fundamental_scorecard_v2.csv"
SECTOR_TRADES = REPORTS / "sector_rotation" / "sector_rotation_trades.csv"
DAILY_BASELINE = REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_equity_curve.csv"
DAILY_BASELINE_REBALANCE = REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_rebalance_log.csv"
NIFTY_CACHE = REPORTS / "full_system_replay" / "nifty_benchmark_cache.csv"

START_DATE = pd.Timestamp("2021-01-01")
END_DATE = pd.Timestamp("2026-04-30")

# "PIT"    -> dated NSE index membership (low_vol_pit_sector_membership.csv)
# "STATIC" -> the pre-2026-08 behaviour: one undated `sector` column from the
#             scorecard, merged on Ticker only. Kept solely so the two can be
#             run through identical code and the difference measured; it is a
#             look-ahead map and must never be the default.
# "STATIC_NSE" -> NSE membership frozen at END_DATE and applied to every date.
#             Also a look-ahead map, but in the SAME taxonomy as PIT, so
#             STATIC_NSE-vs-PIT isolates the dating from the taxonomy change.
SECTOR_SOURCE = os.environ.get("LOW_VOL_SECTOR_SOURCE", "PIT").upper()
if SECTOR_SOURCE not in ("PIT", "STATIC", "STATIC_NSE"):
    raise ValueError(f"LOW_VOL_SECTOR_SOURCE must be PIT, STATIC or STATIC_NSE, "
                     f"got {SECTOR_SOURCE!r}")
# nothing is proven before this, so a PIT run before it produces empty baskets
# rather than an error — the comparison window is clamped to it deliberately.
PROVEN_START = pd.Timestamp("2022-04-01")
WARMUP_START = pd.Timestamp("2020-01-01")
TOP_SECTORS = 3
TOP_STOCKS_PER_SECTOR = 3
COST_PCT = 0.003
BASE_EQUITY = 100.0

VARIANTS = [
    "MONTHLY_BASELINE",
    "BIWEEKLY",
    "WEEKLY",
    "WEEKLY_2_CONFIRM",
    "MONTHLY_WITH_WEEKLY_RISK_CHECK",
]


def read_csv_safe(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def round_or_nan(value: Any, digits: int = 2) -> float:
    try:
        if pd.isna(value):
            return np.nan
        return round(float(value), digits)
    except Exception:
        return np.nan


def normalize_base_symbol(symbol: str) -> str:
    text = str(symbol).strip().upper()
    if text.endswith(".NS"):
        text = text[:-3]
    return text


def to_yf_symbol(symbol: str) -> str:
    base = normalize_base_symbol(symbol)
    return f"{base}.NS"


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


def percentile_rank(series: pd.Series, higher_is_better: bool = True) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().sum() == 0:
        return pd.Series(50.0, index=series.index)
    rank = numeric.rank(pct=True, ascending=not higher_is_better) * 100.0
    return rank.fillna(50.0)


def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period, min_periods=period).mean()
    loss = -delta.clip(upper=0).rolling(period, min_periods=period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def load_metadata() -> pd.DataFrame:
    scorecard = read_csv_safe(FUNDAMENTAL_V2)
    if scorecard.empty or "ticker" not in scorecard.columns:
        raise ValueError("fundamental_scorecard_v2.csv is required for sector metadata.")
    # `sector` deliberately NOT taken from here any more. The scorecard is a
    # single undated snapshot, so using it applied today's sector labels to
    # trades from years ago. Score and grade stay — those are legitimately
    # date-invariant company attributes for this purpose.
    cols = ["ticker", "final_blended_score", "grade"]
    if SECTOR_SOURCE == "STATIC" and "sector" in scorecard.columns:
        cols.append("sector")
    meta = scorecard[cols].copy()
    if "sector" in meta.columns:
        # named `static_sector` so the PIT arm cannot pick it up by accident
        meta = meta.rename(columns={"sector": "static_sector"})
        meta["static_sector"] = meta["static_sector"].fillna("UNKNOWN")
    meta["Ticker"] = meta["ticker"].map(normalize_base_symbol)
    meta["yf_symbol"] = meta["Ticker"].map(to_yf_symbol)
    meta["final_blended_score"] = pd.to_numeric(meta["final_blended_score"], errors="coerce").fillna(50.0)
    return meta.drop_duplicates(subset=["Ticker"])


def load_prices(symbols: set[str]) -> pd.DataFrame:
    if not RAW_PRICE_CACHE.exists():
        raise FileNotFoundError(f"Local raw price cache not found: {RAW_PRICE_CACHE}")
    prices = pd.read_csv(
        RAW_PRICE_CACHE,
        usecols=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"],
    )
    prices["Date"] = pd.to_datetime(prices["Date"], errors="coerce")
    prices["Ticker"] = prices["Ticker"].astype(str).str.upper()
    prices = prices[
        (prices["Ticker"].isin(symbols))
        & (prices["Date"] >= WARMUP_START)
        & (prices["Date"] <= END_DATE)
    ].copy()
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        prices[col] = pd.to_numeric(prices[col], errors="coerce")
    prices = prices.dropna(subset=["Date", "Ticker", "Close"]).sort_values(["Ticker", "Date"])
    if prices.empty:
        raise ValueError("Price cache returned no usable rows.")
    return prices


def build_features(prices: pd.DataFrame, metadata: pd.DataFrame) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for symbol, group in prices.groupby("Ticker", sort=False):
        g = group.sort_values("Date").copy()
        ret = g["Close"].pct_change()
        g["return_20d"] = g["Close"].pct_change(20) * 100.0
        g["return_60d"] = g["Close"].pct_change(60) * 100.0
        g["return_120d"] = g["Close"].pct_change(120) * 100.0
        g["sma50"] = g["Close"].rolling(50, min_periods=50).mean()
        g["sma200"] = g["Close"].rolling(200, min_periods=200).mean()
        g["above_sma50"] = g["Close"] > g["sma50"]
        g["above_sma200"] = g["Close"] > g["sma200"]
        g["dist_sma50_pct"] = (g["Close"] / g["sma50"] - 1.0) * 100.0
        g["dist_sma200_pct"] = (g["Close"] / g["sma200"] - 1.0) * 100.0
        g["rsi14"] = compute_rsi(g["Close"])
        g["vol20"] = ret.rolling(20, min_periods=20).std() * math.sqrt(252) * 100.0
        g["high_252d"] = g["Close"].rolling(252, min_periods=120).max()
        g["drawdown_52w_pct"] = (g["Close"] / g["high_252d"] - 1.0) * 100.0
        g["avg_volume_value_20d"] = (g["Close"] * g["Volume"]).rolling(20, min_periods=5).mean()
        frames.append(g)
    features = pd.concat(frames, ignore_index=True)
    features = features.merge(
        metadata[["Ticker", "yf_symbol", "final_blended_score", "grade"]],
        on="Ticker",
        how="left",
    )
    # Dated sector attachment. This FANS ROWS OUT ~1.75x: 137 of 270 symbols sit
    # in two or more NSE indices at once (ONGC and NTPC in five), because the
    # thematic indices deliberately overlap the pure sector ones. That is correct
    # for sector scoring — a stock does contribute to every index it belongs to —
    # but anything that later equal-weights must de-duplicate first.
    if SECTOR_SOURCE == "STATIC":
        features = features.merge(
            metadata[["Ticker", "static_sector"]], on="Ticker", how="left"
        ).rename(columns={"static_sector": "sector"})
        features["sector"] = features["sector"].fillna("UNKNOWN")
    else:
        before = len(features)
        if SECTOR_SOURCE == "STATIC_NSE":
            features = attach_sectors_frozen(features, END_DATE,
                                             date_col="Date", symbol_col="Ticker")
        else:
            features = attach_sectors(features, date_col="Date", symbol_col="Ticker")
        ratio = len(features) / max(before, 1)
        if not 1.0 <= ratio <= 3.0:
            raise ValueError(f"sector attachment changed row count by {ratio:.2f}x "
                             f"({before} -> {len(features)}); expected ~1.75x. "
                             f"A join bug should fail here, not propagate.")
    features["yf_symbol"] = features["yf_symbol"].fillna(features["Ticker"].map(to_yf_symbol))
    features["final_blended_score"] = pd.to_numeric(features["final_blended_score"], errors="coerce").fillna(50.0)
    features["eligible_data"] = features["return_120d"].notna() & features["sma200"].notna()
    return features.sort_values(["Date", "Ticker"]).reset_index(drop=True)


def score_sectors(day: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    eligible_day = day[day["eligible_data"]].copy()
    for sector, group in eligible_day.groupby("sector"):
        # UNKNOWN = absent from the scorecard (legacy). UNPROVEN = no dated NSE
        # membership at this date. Kept distinct so a coverage gap is never
        # mistaken for a universe choice.
        if sector in ("UNKNOWN", UNPROVEN) or group.empty:
            continue
        rows.append(
            {
                "sector": sector,
                "sector_return_20d": group["return_20d"].median(),
                "sector_return_60d": group["return_60d"].median(),
                "sector_return_120d": group["return_120d"].median(),
                "pct_above_sma50": group["above_sma50"].mean() * 100.0,
                "pct_above_sma200": group["above_sma200"].mean() * 100.0,
                "median_dist_sma50": group["dist_sma50_pct"].median(),
                "median_dist_sma200": group["dist_sma200_pct"].median(),
                "median_rsi14": group["rsi14"].median(),
                "median_volatility_20d": group["vol20"].median(),
                "drawdown_from_sector_52w_high": group["drawdown_52w_pct"].median(),
                "eligible_stocks": len(group),
            }
        )
    scores = pd.DataFrame(rows)
    if scores.empty:
        return scores
    scores["rank_return_20d"] = percentile_rank(scores["sector_return_20d"], True)
    scores["rank_return_60d"] = percentile_rank(scores["sector_return_60d"], True)
    scores["rank_return_120d"] = percentile_rank(scores["sector_return_120d"], True)
    scores["breadth_score"] = (scores["pct_above_sma50"] + scores["pct_above_sma200"]) / 2.0
    scores["positive_trend_bonus"] = np.where(
        (scores["median_dist_sma50"] > 0) & (scores["median_dist_sma200"] > 0), 5.0, 0.0
    )
    scores["volatility_penalty"] = percentile_rank(scores["median_volatility_20d"], True) * 0.15
    scores["drawdown_penalty"] = percentile_rank(scores["drawdown_from_sector_52w_high"].abs(), True) * 0.10
    scores["relative_strength_score"] = (
        0.20 * scores["rank_return_20d"]
        + 0.25 * scores["rank_return_60d"]
        + 0.20 * scores["rank_return_120d"]
        + 0.25 * scores["breadth_score"]
        + scores["positive_trend_bonus"]
        - scores["volatility_penalty"]
        - scores["drawdown_penalty"]
    ).clip(0, 100)
    return scores.sort_values("relative_strength_score", ascending=False)


def stock_selection_score(day: pd.DataFrame) -> pd.DataFrame:
    out = day.copy()
    out["rank_return_60d_stock"] = percentile_rank(out["return_60d"], True)
    out["rank_liquidity"] = percentile_rank(out["avg_volume_value_20d"], True)
    out["trend_component"] = out["above_sma50"].astype(float) * 15.0 + out["above_sma200"].astype(float) * 15.0
    out["stock_selection_score"] = (
        0.45 * out["rank_return_60d_stock"]
        + 0.20 * out["rank_liquidity"]
        + 0.20 * out["final_blended_score"]
        + out["trend_component"]
    ).clip(0, 100)
    return out.sort_values("stock_selection_score", ascending=False)


def build_feature_day_map(features: pd.DataFrame) -> dict[pd.Timestamp, pd.DataFrame]:
    return {pd.Timestamp(date): group.copy() for date, group in features.groupby("Date")}


def build_price_map(prices: pd.DataFrame) -> dict[str, pd.Series]:
    out: dict[str, pd.Series] = {}
    for symbol, group in prices.groupby("Ticker", sort=False):
        out[str(symbol)] = group.dropna(subset=["Date", "Close"]).sort_values("Date").set_index("Date")["Close"]
    return out


def select_basket(
    feature_days: dict[pd.Timestamp, pd.DataFrame],
    score_date: pd.Timestamp,
) -> tuple[tuple[str, ...], tuple[str, ...], pd.DataFrame]:
    day = feature_days.get(pd.Timestamp(score_date), pd.DataFrame()).copy()
    if day.empty:
        return tuple(), tuple(), pd.DataFrame()
    sector_scores = score_sectors(day)
    if sector_scores.empty:
        return tuple(), tuple(), pd.DataFrame()
    vol_threshold = sector_scores["median_volatility_20d"].quantile(0.7)
    sector_scores = sector_scores[sector_scores["median_volatility_20d"] <= vol_threshold]
    chosen_sectors = tuple(sector_scores.head(TOP_SECTORS)["sector"].astype(str).tolist())
    selected: list[pd.DataFrame] = []
    for sector in chosen_sectors:
        sector_stocks = day[(day["sector"] == sector) & (day["eligible_data"])].copy()
        if sector_stocks.empty:
            continue
        selected.append(stock_selection_score(sector_stocks).head(TOP_STOCKS_PER_SECTOR))
    detail = pd.concat(selected, ignore_index=True) if selected else pd.DataFrame()
    # THE CORRECTNESS FIX. Under dated NSE membership a stock can be picked by
    # two chosen sectors at once — Energy, Oil & Gas and PSE rank together and
    # ONGC/BPCL/IOC are in all three. `basket_period_return` equal-weights the
    # symbol list, so a duplicate silently receives 2x weight and reads as alpha.
    # Keep the first (highest-ranked) occurrence.
    if not detail.empty:
        detail = detail.drop_duplicates(subset=["Ticker"], keep="first").reset_index(drop=True)
    symbols = tuple(detail["Ticker"].astype(str).tolist()) if not detail.empty else tuple()
    assert len(symbols) == len(set(symbols)), "duplicate symbols would double-weight"
    return chosen_sectors, symbols, detail


def trading_dates_from_prices(prices: pd.DataFrame) -> pd.DatetimeIndex:
    dates = pd.DatetimeIndex(sorted(prices["Date"].drop_duplicates()))
    return dates[(dates >= START_DATE) & (dates <= END_DATE)]


def next_trading_day(dates: pd.DatetimeIndex, date: pd.Timestamp) -> pd.Timestamp | None:
    future = dates[dates >= date]
    return pd.Timestamp(future[0]) if len(future) else None


def previous_trading_day(dates: pd.DatetimeIndex, date: pd.Timestamp, strict: bool = True) -> pd.Timestamp | None:
    past = dates[dates < date] if strict else dates[dates <= date]
    return pd.Timestamp(past[-1]) if len(past) else None


def schedule_entries(dates: pd.DatetimeIndex, frequency: str) -> list[pd.Timestamp]:
    entries: list[pd.Timestamp] = [pd.Timestamp(dates[0])]
    if frequency == "weekly":
        anchors = pd.date_range(START_DATE, END_DATE, freq="W-MON")
    elif frequency == "biweekly":
        anchors = pd.date_range(START_DATE, END_DATE, freq="2W-MON")
    else:
        anchors = pd.date_range(START_DATE, END_DATE, freq="MS")
    for anchor in anchors:
        day = next_trading_day(dates, pd.Timestamp(anchor))
        if day is not None and day not in entries:
            entries.append(day)
    entries = sorted(set(entries))
    return [d for d in entries if START_DATE <= d <= END_DATE]


def price_series(
    price_map: dict[str, pd.Series],
    symbol: str,
    period_dates: pd.DatetimeIndex,
) -> pd.Series:
    base = price_map.get(symbol)
    if base is None or base.empty:
        return pd.Series(index=period_dates, dtype=float)
    series = base.reindex(period_dates).ffill()
    if series.isna().all():
        return series
    if pd.isna(series.iloc[0]):
        series = series.bfill()
    return pd.to_numeric(series, errors="coerce")


def basket_period_return(
    price_map: dict[str, pd.Series],
    trading_dates: pd.DatetimeIndex,
    symbols: tuple[str, ...],
    entry_date: pd.Timestamp,
    exit_date: pd.Timestamp,
    cost_pct: float = COST_PCT,
) -> tuple[pd.Series, float]:
    period_dates = trading_dates[(trading_dates >= entry_date) & (trading_dates <= exit_date)]
    if not symbols or period_dates.empty:
        return pd.Series(dtype=float), 0.0
    gross_frames: list[pd.Series] = []
    for symbol in symbols:
        series = price_series(price_map, symbol, period_dates)
        if series.empty or series.isna().all():
            continue
        first = series.dropna().iloc[0]
        if first <= 0:
            continue
        gross_frames.append(series / first - 1.0)
    if not gross_frames:
        return pd.Series(dtype=float), 0.0
    gross = pd.concat(gross_frames, axis=1).mean(axis=1, skipna=True)
    net = gross - cost_pct
    net.iloc[0] = 0.0
    return net, float(net.iloc[-1])


def load_nifty() -> pd.DataFrame:
    df = read_csv_safe(NIFTY_CACHE)
    if df.empty:
        return pd.DataFrame()
    date_col = "Date" if "Date" in df.columns else "date"
    value_col = "Close" if "Close" in df.columns else "NIFTY_BUY_HOLD" if "NIFTY_BUY_HOLD" in df.columns else ""
    if not value_col:
        return pd.DataFrame()
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    df[value_col] = pd.to_numeric(df[value_col], errors="coerce")
    return df[[date_col, value_col]].dropna().rename(columns={date_col: "Date", value_col: "Close"})


def nifty_return(nifty: pd.DataFrame, entry_date: pd.Timestamp, exit_date: pd.Timestamp) -> float:
    if nifty.empty:
        return np.nan
    rows = nifty[(nifty["Date"] >= entry_date) & (nifty["Date"] <= exit_date)].copy()
    if len(rows) < 2:
        return np.nan
    start = rows["Close"].iloc[0]
    end = rows["Close"].iloc[-1]
    return float(end / start - 1.0) if start else np.nan


def simulate_frequency_variant(
    variant: str,
    feature_days: dict[pd.Timestamp, pd.DataFrame],
    price_map: dict[str, pd.Series],
    dates: pd.DatetimeIndex,
    nifty: pd.DataFrame,
    basket_cache: dict[pd.Timestamp, tuple[tuple[str, ...], tuple[str, ...], pd.DataFrame]],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if variant == "BIWEEKLY":
        frequency = "biweekly"
    elif "WEEKLY" in variant:
        frequency = "weekly"
    else:
        frequency = "monthly"
    entries = schedule_entries(dates, frequency)
    equity = BASE_EQUITY
    current_symbols: tuple[str, ...] = tuple()
    current_sectors: tuple[str, ...] = tuple()
    pending_sectors: tuple[str, ...] | None = None
    pending_symbols: tuple[str, ...] | None = None
    daily_rows: list[dict[str, Any]] = []
    rebalance_rows: list[dict[str, Any]] = []
    whipsaw_rows: list[dict[str, Any]] = []

    for idx, entry_date in enumerate(entries):
        next_entry = entries[idx + 1] if idx + 1 < len(entries) else None
        exit_date = previous_trading_day(dates, next_entry, strict=True) if next_entry is not None else dates[-1]
        if exit_date is None or exit_date <= entry_date:
            continue
        score_date = previous_trading_day(dates, entry_date, strict=True)
        if score_date is None:
            continue
        if score_date not in basket_cache:
            basket_cache[score_date] = select_basket(feature_days, score_date)
        desired_sectors, desired_symbols, _detail = basket_cache[score_date]
        accepted_switch = False
        if not current_symbols:
            current_symbols = desired_symbols
            current_sectors = desired_sectors
            accepted_switch = True
        elif variant == "WEEKLY_2_CONFIRM":
            if desired_sectors != current_sectors:
                if pending_sectors == desired_sectors and pending_symbols == desired_symbols:
                    current_symbols = desired_symbols
                    current_sectors = desired_sectors
                    accepted_switch = True
                    pending_sectors = None
                    pending_symbols = None
                else:
                    pending_sectors = desired_sectors
                    pending_symbols = desired_symbols
            else:
                pending_sectors = None
                pending_symbols = None
        else:
            if desired_symbols != current_symbols:
                accepted_switch = True
            current_symbols = desired_symbols
            current_sectors = desired_sectors

        period_cost = COST_PCT if variant != "WEEKLY_2_CONFIRM" or accepted_switch else 0.0
        net_path, period_ret = basket_period_return(
            price_map,
            dates,
            current_symbols,
            entry_date,
            exit_date,
            cost_pct=period_cost,
        )
        if net_path.empty:
            continue
        prev_symbols_return = np.nan
        if accepted_switch and rebalance_rows:
            prev_path, prev_ret = basket_period_return(
                price_map,
                dates,
                tuple(rebalance_rows[-1]["symbols_tuple"]),
                entry_date,
                exit_date,
                cost_pct=0.0,
            )
            prev_symbols_return = prev_ret if not prev_path.empty else np.nan
        nifty_ret = nifty_return(nifty, entry_date, exit_date)
        whipsaw = bool(
            accepted_switch
            and (
                (not pd.isna(prev_symbols_return) and period_ret < prev_symbols_return)
                or (not pd.isna(nifty_ret) and period_ret < nifty_ret)
            )
        )
        start_equity = equity
        equity_path = start_equity * (1.0 + net_path)
        for date, value in equity_path.items():
            daily_rows.append(
                {
                    "date": date,
                    "variant": variant,
                    "equity": float(value),
                    "entry_date": entry_date,
                    "exit_date": exit_date,
                    "selected_sectors": "; ".join(current_sectors),
                    "selected_symbols": "; ".join(current_symbols),
                    "open_positions": len(current_symbols),
                }
            )
        equity = float(equity_path.iloc[-1])
        period_dd = float((equity_path / start_equity - 1.0).min() * 100.0)
        rebalance_rows.append(
            {
                "variant": variant,
                "entry_date": entry_date.date().isoformat(),
                "exit_date": exit_date.date().isoformat(),
                "score_date": score_date.date().isoformat(),
                "selected_sectors": "; ".join(current_sectors),
                "selected_symbols": "; ".join(current_symbols),
                "symbols_tuple": current_symbols,
                "sector_switch": accepted_switch,
                "period_return_pct": round(period_ret * 100.0, 4),
                "period_drawdown_pct": round(period_dd, 4),
                "holdings": len(current_symbols),
                "nifty_return_pct": round_or_nan(nifty_ret * 100.0 if not pd.isna(nifty_ret) else np.nan, 4),
                "previous_basket_return_pct": round_or_nan(
                    prev_symbols_return * 100.0 if not pd.isna(prev_symbols_return) else np.nan, 4
                ),
                "whipsaw": whipsaw,
            }
        )
        whipsaw_rows.append(
            {
                "variant": variant,
                "entry_date": entry_date.date().isoformat(),
                "exit_date": exit_date.date().isoformat(),
                "sector_switch": accepted_switch,
                "period_return_pct": round(period_ret * 100.0, 4),
                "nifty_return_pct": round_or_nan(nifty_ret * 100.0 if not pd.isna(nifty_ret) else np.nan, 4),
                "previous_basket_return_pct": round_or_nan(
                    prev_symbols_return * 100.0 if not pd.isna(prev_symbols_return) else np.nan, 4
                ),
                "whipsaw": whipsaw,
            }
        )

    daily = pd.DataFrame(daily_rows)
    if not daily.empty:
        daily = daily.drop_duplicates(subset=["date", "variant"], keep="last").sort_values(["variant", "date"])
        daily["drawdown_pct"] = daily.groupby("variant")["equity"].transform(lambda s: drawdown_from_curve(s))
    rebalance = pd.DataFrame(rebalance_rows).drop(columns=["symbols_tuple"], errors="ignore")
    return daily, rebalance, pd.DataFrame(whipsaw_rows)


def simulate_monthly_with_weekly_risk_check(
    baseline_daily: pd.DataFrame,
    baseline_rebalance: pd.DataFrame,
    price_map: dict[str, pd.Series],
    dates: pd.DatetimeIndex,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rows: list[dict[str, Any]] = []
    rebalance_rows: list[dict[str, Any]] = []
    whipsaw_rows: list[dict[str, Any]] = []
    equity = BASE_EQUITY
    for _, period in baseline_rebalance.iterrows():
        entry_date = pd.Timestamp(period["entry_date"])
        exit_date = pd.Timestamp(period["exit_date"])
        symbols = tuple(normalize_base_symbol(s) for s in str(period["selected_symbols"]).split("; ") if s)
        sectors = str(period.get("selected_sectors", ""))
        net_path, period_ret = basket_period_return(price_map, dates, symbols, entry_date, exit_date)
        if net_path.empty:
            continue
        start_equity = equity
        risk_triggered = False
        risk_date = None
        adjusted_path = net_path.copy()
        weekly_checks = [d for d in adjusted_path.index if pd.Timestamp(d).weekday() == 4]
        for check_date in weekly_checks:
            if check_date <= adjusted_path.index[0]:
                continue
            current_ret = float(adjusted_path.loc[check_date])
            trailing = adjusted_path.loc[:check_date]
            current_dd = float((1.0 + trailing).min() - 1.0)
            if current_ret < -0.06 or current_dd < -0.08:
                risk_triggered = True
                risk_date = check_date
                freeze = adjusted_path.loc[check_date]
                adjusted_path.loc[adjusted_path.index >= check_date] = freeze
                break
        equity_path = start_equity * (1.0 + adjusted_path)
        for date, value in equity_path.items():
            rows.append(
                {
                    "date": date,
                    "variant": "MONTHLY_WITH_WEEKLY_RISK_CHECK",
                    "equity": float(value),
                    "entry_date": entry_date,
                    "exit_date": exit_date,
                    "selected_sectors": sectors,
                    "selected_symbols": "; ".join(symbols),
                    "open_positions": len(symbols) if not risk_triggered or date < risk_date else 0,
                }
            )
        equity = float(equity_path.iloc[-1])
        rebalance_rows.append(
            {
                "variant": "MONTHLY_WITH_WEEKLY_RISK_CHECK",
                "entry_date": entry_date.date().isoformat(),
                "exit_date": exit_date.date().isoformat(),
                "score_date": period.get("score_date", ""),
                "selected_sectors": sectors,
                "selected_symbols": "; ".join(symbols),
                "sector_switch": True,
                "period_return_pct": round(float(adjusted_path.iloc[-1]) * 100.0, 4),
                "period_drawdown_pct": round(float((equity_path / start_equity - 1.0).min() * 100.0), 4),
                "holdings": len(symbols),
                "risk_triggered": risk_triggered,
                "risk_date": risk_date.date().isoformat() if risk_date is not None else "",
                "whipsaw": False,
            }
        )
        whipsaw_rows.append(
            {
                "variant": "MONTHLY_WITH_WEEKLY_RISK_CHECK",
                "entry_date": entry_date.date().isoformat(),
                "exit_date": exit_date.date().isoformat(),
                "sector_switch": True,
                "period_return_pct": round(float(adjusted_path.iloc[-1]) * 100.0, 4),
                "whipsaw": False,
                "risk_triggered": risk_triggered,
            }
        )
    daily = pd.DataFrame(rows)
    if not daily.empty:
        daily = daily.drop_duplicates(subset=["date", "variant"], keep="last").sort_values(["variant", "date"])
        daily["drawdown_pct"] = daily.groupby("variant")["equity"].transform(lambda s: drawdown_from_curve(s))
    return daily, pd.DataFrame(rebalance_rows), pd.DataFrame(whipsaw_rows)


def load_monthly_baseline() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    daily = read_csv_safe(DAILY_BASELINE)
    rebalance = read_csv_safe(DAILY_BASELINE_REBALANCE)
    if daily.empty or rebalance.empty:
        raise ValueError("Run low_vol_sector_rotation_daily_curve_builder.py before this experiment.")
    daily["date"] = pd.to_datetime(daily["date"], errors="coerce")
    daily = daily.dropna(subset=["date"]).copy()
    daily["variant"] = "MONTHLY_BASELINE"
    daily["selected_sectors"] = daily.get("selected_sectors", "")
    daily["selected_symbols"] = ""
    rebalance = rebalance.copy()
    rebalance["variant"] = "MONTHLY_BASELINE"
    if "daily_mtm_return_pct" in rebalance.columns:
        rebalance["period_return_pct"] = pd.to_numeric(rebalance["daily_mtm_return_pct"], errors="coerce")
    rebalance["sector_switch"] = rebalance["selected_sectors"].ne(rebalance["selected_sectors"].shift(1)).fillna(True)
    rebalance["whipsaw"] = False
    whipsaw = rebalance[
        ["variant", "entry_date", "exit_date", "sector_switch", "daily_mtm_return_pct", "whipsaw"]
    ].rename(columns={"daily_mtm_return_pct": "period_return_pct"})
    return daily, rebalance, whipsaw


def yearly_returns(daily: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for variant, group in daily.groupby("variant"):
        g = group.sort_values("date").copy()
        for year, block in g.groupby(g["date"].dt.year):
            if len(block) < 2:
                continue
            rows.append(
                {
                    "variant": variant,
                    "year": int(year),
                    "return_pct": round_or_nan((block["equity"].iloc[-1] / block["equity"].iloc[0] - 1.0) * 100.0),
                    "max_drawdown_pct": round_or_nan(drawdown_from_curve(block["equity"]).min()),
                }
            )
    return pd.DataFrame(rows)


def summarize(
    daily: pd.DataFrame,
    rebalance: pd.DataFrame,
    whipsaw: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    yearly = yearly_returns(daily)
    yearly_wide = yearly.pivot(index="year", columns="variant", values="return_pct").reset_index()
    drawdown = daily[["date", "variant", "equity", "drawdown_pct"]].copy()
    turnover_rows: list[dict[str, Any]] = []
    whipsaw_rows: list[dict[str, Any]] = []
    summary_rows: list[dict[str, Any]] = []

    yearly_index = yearly.set_index(["variant", "year"]) if not yearly.empty else pd.DataFrame()
    for variant, group in daily.groupby("variant"):
        g = group.sort_values("date")
        metrics = metrics_from_curve(g.set_index("date")["equity"])
        r = rebalance[rebalance["variant"] == variant].copy()
        w = whipsaw[whipsaw["variant"] == variant].copy()
        switches = int(pd.to_numeric(r.get("sector_switch", pd.Series(dtype=bool)), errors="coerce").fillna(False).sum())
        rebalances = int(len(r))
        avg_holding = np.nan
        if not r.empty:
            entry = pd.to_datetime(r["entry_date"], errors="coerce")
            exit_ = pd.to_datetime(r["exit_date"], errors="coerce")
            avg_holding = (exit_ - entry).dt.days.mean()
        period_returns = pd.to_numeric(r.get("period_return_pct", r.get("daily_mtm_return_pct", pd.Series(dtype=float))), errors="coerce")
        win_rate = (period_returns > 0).mean() * 100.0 if len(period_returns.dropna()) else np.nan
        whipsaws = int(pd.to_numeric(w.get("whipsaw", pd.Series(dtype=bool)), errors="coerce").fillna(False).sum())
        whipsaw_rate = whipsaws / max(switches, 1) * 100.0
        max_intra = round_or_nan(pd.to_numeric(r.get("period_drawdown_pct", r.get("intramonth_max_drawdown_pct", pd.Series(dtype=float))), errors="coerce").min())
        cost_events = switches if variant == "WEEKLY_2_CONFIRM" else rebalances
        cost_drag = cost_events * COST_PCT * 100.0
        row = {
            "variant": variant,
            "total_return_pct": metrics["total_return_pct"],
            "cagr_pct": metrics["cagr_pct"],
            "max_drawdown_pct": metrics["max_drawdown_pct"],
            "return_drawdown_score": metrics["return_drawdown_score"],
            "return_2021_pct": yearly_index.loc[(variant, 2021), "return_pct"] if (variant, 2021) in yearly_index.index else np.nan,
            "return_2022_pct": yearly_index.loc[(variant, 2022), "return_pct"] if (variant, 2022) in yearly_index.index else np.nan,
            "return_2023_pct": yearly_index.loc[(variant, 2023), "return_pct"] if (variant, 2023) in yearly_index.index else np.nan,
            "return_2024_pct": yearly_index.loc[(variant, 2024), "return_pct"] if (variant, 2024) in yearly_index.index else np.nan,
            "return_2025_pct": yearly_index.loc[(variant, 2025), "return_pct"] if (variant, 2025) in yearly_index.index else np.nan,
            "period_win_rate_pct": round_or_nan(win_rate),
            "turnover_estimate": rebalances,
            "rebalance_count": rebalances,
            "sector_switches": switches,
            "average_holding_days": round_or_nan(avg_holding),
            "whipsaw_count": whipsaws,
            "whipsaw_rate_pct": round_or_nan(whipsaw_rate),
            "cost_drag_estimate_pct": round_or_nan(cost_drag),
            "max_intraperiod_drawdown_pct": max_intra,
        }
        summary_rows.append(row)
        turnover_rows.append(
            {
                "variant": variant,
                "rebalance_count": rebalances,
                "sector_switches": switches,
                "average_holding_days": round_or_nan(avg_holding),
                "cost_drag_estimate_pct": round_or_nan(cost_drag),
                "avg_holdings": round_or_nan(pd.to_numeric(r.get("holdings", pd.Series(dtype=float)), errors="coerce").mean()),
            }
        )
        whipsaw_rows.append(
            {
                "variant": variant,
                "switches": switches,
                "whipsaw_count": whipsaws,
                "whipsaw_rate_pct": round_or_nan(whipsaw_rate),
                "avg_period_return_pct": round_or_nan(period_returns.mean()),
                "negative_periods": int((period_returns < 0).sum()),
            }
        )
    return (
        pd.DataFrame(summary_rows).sort_values("return_drawdown_score", ascending=False),
        yearly_wide,
        drawdown,
        pd.DataFrame(turnover_rows),
        pd.DataFrame(whipsaw_rows),
    )


def write_report(
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    turnover: pd.DataFrame,
    whipsaw: pd.DataFrame,
) -> None:
    best_return = summary.sort_values("total_return_pct", ascending=False).head(1)
    best_score = summary.sort_values("return_drawdown_score", ascending=False).head(1)
    turnover_adj = summary.copy()
    turnover_adj["turnover_adjusted_score"] = turnover_adj["return_drawdown_score"] / (
        1.0 + turnover_adj["turnover_estimate"] / 100.0
    )
    best_turnover = turnover_adj.sort_values("turnover_adjusted_score", ascending=False).head(1)
    best_return_name = best_return.iloc[0]["variant"] if not best_return.empty else "UNKNOWN"
    best_score_name = best_score.iloc[0]["variant"] if not best_score.empty else "UNKNOWN"
    best_turnover_name = best_turnover.iloc[0]["variant"] if not best_turnover.empty else "UNKNOWN"
    weekly_row = summary.loc[summary["variant"] == "WEEKLY"].head(1)
    monthly_row = summary.loc[summary["variant"] == "MONTHLY_BASELINE"].head(1)
    weekly_helped = "unknown"
    if not weekly_row.empty and not monthly_row.empty:
        weekly_helped = (
            "yes"
            if float(weekly_row.iloc[0]["return_drawdown_score"]) > float(monthly_row.iloc[0]["return_drawdown_score"])
            else "no"
        )
    recommended = best_turnover_name if best_turnover_name in {"MONTHLY_BASELINE", "BIWEEKLY"} else best_score_name
    report = [
        "# Low-Vol Sector Rotation Rebalance Frequency Experiment",
        "",
        "Research-only backtest. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, or modify `approved_universe.json`.",
        "",
        "## 1. Purpose",
        "Test whether faster Low-Vol Sector Rotation rebalancing improves performance during choppy sector leadership without creating excessive turnover or whipsaw.",
        "",
        "## 2. Why Monthly May Be Too Slow",
        "Sector leadership can rotate faster than a calendar month. Monthly rebalancing may sit in weakening baskets too long during chop.",
        "",
        "## 3. Why Weekly May Overtrade",
        "Weekly checks can chase short-lived moves, increase cost drag, and trigger whipsaws when leadership is noisy.",
        "",
        "## 4. Variant Definitions",
        "- `MONTHLY_BASELINE`: existing certified daily MTM monthly basket.",
        "- `BIWEEKLY`: recompute Low-Vol sector/stock basket every two weeks.",
        "- `WEEKLY`: recompute every week.",
        "- `WEEKLY_2_CONFIRM`: switch only after a new sector set appears in two consecutive weekly checks.",
        "- `MONTHLY_WITH_WEEKLY_RISK_CHECK`: keep monthly holdings but de-risk to cash when weekly drawdown/return risk rules trigger.",
        "",
        "## 5. Results Table",
        markdown_table(summary),
        "",
        "## 6. Drawdown / Turnover Comparison",
        markdown_table(turnover),
        "",
        "## 7. Whipsaw Analysis",
        markdown_table(whipsaw),
        "",
        "## 8. Yearly Returns",
        markdown_table(yearly),
        "",
        "## 9. 2022 Chop Analysis",
        "Use the 2022 rows to judge whether faster rebalancing reduced weak-bull/chop damage. A useful variant should improve 2022 without sacrificing too much 2021/2023 upside.",
        "",
        "## 10. 2023 Upside Analysis",
        "2023 was a leadership year where Low-Vol helped the full system. Faster rebalancing should preserve that upside if it is genuinely better.",
        "",
        "## 11. Best Variants",
        f"- Best raw return: **{best_return_name}**.",
        f"- Best return/DD: **{best_score_name}**.",
        f"- Best turnover-adjusted: **{best_turnover_name}**.",
        f"- Did weekly improve return/DD versus monthly? **{weekly_helped}**.",
        "",
        "## 12. Recommendation",
        f"Recommended rebalance frequency for next research pass: **{recommended}**.",
        "Low-Vol can remain a WATCH candidate after daily MTM review, but this experiment should not auto-update Strategy Health.",
        "",
        "## 13. Remaining Blockers",
        "- Current fundamentals/sector metadata are not point-in-time certified.",
        "- Corporate-action/data guard integration remains partial.",
        "- Weekly/biweekly variants are reconstructed approximations, not production implementations.",
        "- Equal-weight assumption remains.",
        "",
        "> Research-only disclaimer: no live trading, no order placement, no execution_router/broker calls, no production JSON mutation, and no Pool A/Pool B production logic changes.",
    ]
    (OUT_DIR / "low_vol_rebalance_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metadata = load_metadata()
    prices = load_prices(set(metadata["Ticker"]))
    features = build_features(prices, metadata)
    dates = trading_dates_from_prices(prices)
    feature_days = build_feature_day_map(features)
    price_map = build_price_map(prices)
    basket_cache: dict[pd.Timestamp, tuple[tuple[str, ...], tuple[str, ...], pd.DataFrame]] = {}
    nifty = load_nifty()

    all_daily: list[pd.DataFrame] = []
    all_rebalance: list[pd.DataFrame] = []
    all_whipsaw: list[pd.DataFrame] = []

    monthly_daily, monthly_rebalance, monthly_whipsaw = load_monthly_baseline()
    all_daily.append(monthly_daily)
    all_rebalance.append(monthly_rebalance)
    all_whipsaw.append(monthly_whipsaw)

    for variant in ["BIWEEKLY", "WEEKLY", "WEEKLY_2_CONFIRM"]:
        daily, rebalance, whipsaw = simulate_frequency_variant(
            variant,
            feature_days,
            price_map,
            dates,
            nifty,
            basket_cache,
        )
        all_daily.append(daily)
        all_rebalance.append(rebalance)
        all_whipsaw.append(whipsaw)

    risk_daily, risk_rebalance, risk_whipsaw = simulate_monthly_with_weekly_risk_check(
        monthly_daily,
        monthly_rebalance,
        price_map,
        dates,
    )
    all_daily.append(risk_daily)
    all_rebalance.append(risk_rebalance)
    all_whipsaw.append(risk_whipsaw)

    daily = pd.concat(all_daily, ignore_index=True)
    daily["date"] = pd.to_datetime(daily["date"], errors="coerce")
    rebalance = pd.concat(all_rebalance, ignore_index=True)
    whipsaw = pd.concat(all_whipsaw, ignore_index=True)

    summary, yearly, drawdown, turnover, whipsaw_summary = summarize(daily, rebalance, whipsaw)

    summary.to_csv(OUT_DIR / "low_vol_rebalance_summary.csv", index=False)
    yearly.to_csv(OUT_DIR / "low_vol_rebalance_yearly_returns.csv", index=False)
    drawdown.to_csv(OUT_DIR / "low_vol_rebalance_drawdown.csv", index=False)
    turnover.to_csv(OUT_DIR / "low_vol_rebalance_turnover.csv", index=False)
    whipsaw_summary.to_csv(OUT_DIR / "low_vol_rebalance_whipsaw_analysis.csv", index=False)
    write_report(summary, yearly, turnover, whipsaw_summary)

    best_return = summary.sort_values("total_return_pct", ascending=False).iloc[0]
    best_score = summary.sort_values("return_drawdown_score", ascending=False).iloc[0]
    print("=" * 72)
    print(" Low-Vol Sector Rotation Rebalance Frequency Experiment")
    print("=" * 72)
    print(f"Variants tested : {', '.join(VARIANTS)}")
    print(f"Best raw return : {best_return['variant']} ({best_return['total_return_pct']}%)")
    print(f"Best return/DD  : {best_score['variant']} ({best_score['return_drawdown_score']})")
    print("Outputs written under reports/sector_rotation_rebalance/")
    print("No production state mutation performed.")


if __name__ == "__main__":
    main()
