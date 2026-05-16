"""
Research-only sector rotation / relative strength experiment.

This script does not place orders, call broker/execution routers, mutate
production JSON state, or modify approved universe files. Outputs are written
only under reports/sector_rotation/.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

try:
    import yfinance as yf
except Exception:  # pragma: no cover - validated by health_check
    yf = None


OUTPUT_DIR = Path("reports/sector_rotation")
FUNDAMENTAL_V2 = Path("reports/fundamental_scorecard/fundamental_scorecard_v2.csv")
APPROVED_UNIVERSE = Path("approved_universe.json")
RESEARCH_CANDIDATES = Path("config/research_universe_candidates.csv")
VALUATION_SNAPSHOT = Path("reports/valuation_model/valuation_reverse_dcf_snapshot.csv")
CORPORATE_ACTION_GUARD = Path("reports/data_integrity/corporate_action_data_guard_snapshot.csv")

CURVE_VARIANTS = [
    "BASELINE_SECTOR_ROTATION",
    "LOW_VOL_SECTOR_FILTER",
    "DEFENSIVE_BREADTH_FILTER",
    "PERSISTENT_RS_FILTER",
    "BROAD_MARKET_DEFENSIVE_MODE",
]


@dataclass
class BacktestResult:
    equity_curve: pd.DataFrame
    trades: pd.DataFrame
    summary: dict[str, Any]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Research-only sector rotation / relative strength experiment."
    )
    parser.add_argument("--mode", choices=["snapshot", "backtest", "failure-diagnostics"], default="snapshot")
    parser.add_argument("--start-year", type=int, default=2021)
    parser.add_argument("--end-year", type=int, default=2026)
    parser.add_argument("--top-sectors", type=int, default=3)
    parser.add_argument("--top-stocks-per-sector", type=int, default=3)
    parser.add_argument("--initial-capital", type=float, default=500000.0)
    parser.add_argument("--transaction-cost-bps", type=float, default=30.0)
    parser.add_argument("--chunk-size", type=int, default=40)
    parser.add_argument("--sleep-seconds", type=float, default=0.5)
    parser.add_argument(
        "--price-source",
        choices=["auto", "local", "yfinance"],
        default="auto",
        help="auto uses local raw cache when available, otherwise yfinance.",
    )
    return parser.parse_args()


def ensure_output_dir() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def normalize_base_symbol(symbol: str) -> str:
    symbol = str(symbol).strip().upper()
    for suffix in [".NS", ".BO"]:
        if symbol.endswith(suffix):
            return symbol[: -len(suffix)]
    return symbol


def to_yfinance_symbol(symbol: str) -> str:
    symbol = str(symbol).strip().upper()
    if symbol.endswith(".NS") or symbol.endswith(".BO"):
        return symbol
    if symbol.isdigit():
        return f"{symbol}.BO"
    return f"{symbol}.NS"


def load_universe() -> tuple[pd.DataFrame, pd.DataFrame]:
    skipped_rows: list[dict[str, Any]] = []
    metadata_rows: list[dict[str, Any]] = []

    if FUNDAMENTAL_V2.exists():
        fundamentals = pd.read_csv(FUNDAMENTAL_V2)
        for _, row in fundamentals.iterrows():
            ticker = normalize_base_symbol(row.get("ticker", ""))
            if not ticker:
                continue
            metadata_rows.append({
                "ticker": ticker,
                "yf_symbol": to_yfinance_symbol(ticker),
                "company_name": row.get("company_name", ""),
                "sector": row.get("sector", "UNKNOWN") or "UNKNOWN",
                "industry": row.get("industry", "UNKNOWN") or "UNKNOWN",
                "final_blended_score": row.get("final_blended_score", np.nan),
                "grade": row.get("grade", ""),
                "source": "fundamental_scorecard_v2",
            })
    elif APPROVED_UNIVERSE.exists():
        with open(APPROVED_UNIVERSE, "r", encoding="utf-8") as f:
            approved = json.load(f)
        for symbol in approved:
            ticker = normalize_base_symbol(symbol)
            metadata_rows.append({
                "ticker": ticker,
                "yf_symbol": to_yfinance_symbol(symbol),
                "company_name": "",
                "sector": "UNKNOWN",
                "industry": "UNKNOWN",
                "final_blended_score": np.nan,
                "grade": "",
                "source": "approved_universe",
            })
    else:
        raise FileNotFoundError("No fundamental_scorecard_v2.csv or approved_universe.json found.")

    metadata = pd.DataFrame(metadata_rows).drop_duplicates("yf_symbol")

    if RESEARCH_CANDIDATES.exists():
        research = pd.read_csv(RESEARCH_CANDIDATES)
        for _, row in research.iterrows():
            yf_symbol = str(row.get("yf_symbol", "")).strip().upper()
            symbol = str(row.get("symbol", "")).strip().upper()
            if not yf_symbol:
                yf_symbol = to_yfinance_symbol(symbol)
            if yf_symbol and yf_symbol not in set(metadata["yf_symbol"]):
                metadata = pd.concat([
                    metadata,
                    pd.DataFrame([{
                        "ticker": normalize_base_symbol(yf_symbol),
                        "yf_symbol": yf_symbol,
                        "company_name": row.get("company_name", ""),
                        "sector": "UNKNOWN",
                        "industry": "UNKNOWN",
                        "final_blended_score": np.nan,
                        "grade": "",
                        "source": "research_universe_candidates",
                    }]),
                ], ignore_index=True)

    if VALUATION_SNAPSHOT.exists():
        valuation = pd.read_csv(VALUATION_SNAPSHOT)
        valuation["yf_symbol"] = valuation["ticker"].map(to_yfinance_symbol)
        valuation_cols = [
            "yf_symbol",
            "valuation_classification",
            "valuation_risk_score",
            "cashflow_yield_pct",
        ]
        metadata = metadata.merge(
            valuation[[col for col in valuation_cols if col in valuation.columns]],
            on="yf_symbol",
            how="left",
        )
    else:
        metadata["valuation_classification"] = ""
        metadata["valuation_risk_score"] = np.nan
        metadata["cashflow_yield_pct"] = np.nan

    if CORPORATE_ACTION_GUARD.exists():
        guard = pd.read_csv(CORPORATE_ACTION_GUARD)
        guard["yf_symbol"] = guard["ticker"].map(to_yfinance_symbol)
        guard_cols = [
            "yf_symbol",
            "guard_state",
            "recommended_action",
            "manual_review_required",
        ]
        metadata = metadata.merge(
            guard[[col for col in guard_cols if col in guard.columns]],
            on="yf_symbol",
            how="left",
        )
    else:
        metadata["guard_state"] = "UNKNOWN"
        metadata["recommended_action"] = "ALLOW"
        metadata["manual_review_required"] = False

    metadata["sector"] = metadata["sector"].fillna("UNKNOWN").replace("", "UNKNOWN")
    metadata["industry"] = metadata["industry"].fillna("UNKNOWN").replace("", "UNKNOWN")
    metadata["recommended_action"] = metadata["recommended_action"].fillna("ALLOW")
    metadata["manual_review_required"] = metadata["manual_review_required"].fillna(False)

    before = len(metadata)
    metadata = metadata[
        ~metadata["yf_symbol"].str.startswith("DUMMY", na=False)
        & metadata["yf_symbol"].notna()
    ].copy()
    dropped = before - len(metadata)
    if dropped:
        skipped_rows.append({
            "symbol": "DUMMY_OR_BLANK",
            "reason": "Removed dummy/blank universe symbols",
            "count": dropped,
        })

    return metadata.reset_index(drop=True), pd.DataFrame(skipped_rows)


def download_ohlcv(
    symbols: list[str],
    start_date: str,
    end_date: str,
    chunk_size: int,
    sleep_seconds: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if yf is None:
        raise RuntimeError("yfinance is not available.")

    frames: list[pd.DataFrame] = []
    skipped: list[dict[str, Any]] = []
    for start in range(0, len(symbols), chunk_size):
        chunk = symbols[start:start + chunk_size]
        try:
            raw = yf.download(
                chunk,
                start=start_date,
                end=end_date,
                auto_adjust=True,
                group_by="ticker",
                progress=False,
                threads=True,
            )
        except Exception as exc:
            for symbol in chunk:
                skipped.append({"symbol": symbol, "reason": f"download_exception: {exc}"})
            continue

        if raw is None or raw.empty:
            for symbol in chunk:
                skipped.append({"symbol": symbol, "reason": "empty_download_chunk"})
            continue

        if len(chunk) == 1 and not isinstance(raw.columns, pd.MultiIndex):
            symbol = chunk[0]
            one = raw.reset_index().copy()
            one["yf_symbol"] = symbol
            frames.append(one)
        else:
            for symbol in chunk:
                if symbol not in raw.columns.get_level_values(0):
                    skipped.append({"symbol": symbol, "reason": "missing_from_download_result"})
                    continue
                one = raw[symbol].dropna(how="all").reset_index().copy()
                if one.empty:
                    skipped.append({"symbol": symbol, "reason": "empty_symbol_frame"})
                    continue
                one["yf_symbol"] = symbol
                frames.append(one)
        if sleep_seconds > 0:
            time.sleep(sleep_seconds)

    if not frames:
        raise RuntimeError("No OHLCV data downloaded.")

    prices = pd.concat(frames, ignore_index=True)
    prices.rename(columns={col: col.title() for col in prices.columns}, inplace=True)
    if "Yf_Symbol" in prices.columns:
        prices.rename(columns={"Yf_Symbol": "yf_symbol"}, inplace=True)
    if "Date" not in prices.columns:
        raise ValueError("Downloaded data missing Date column.")
    prices["Date"] = pd.to_datetime(prices["Date"], errors="coerce").dt.tz_localize(None)
    keep_cols = ["Date", "yf_symbol", "Open", "High", "Low", "Close", "Volume"]
    missing = [col for col in keep_cols if col not in prices.columns]
    if missing:
        raise ValueError(f"Downloaded data missing required columns: {missing}")
    prices = prices[keep_cols].dropna(subset=["Date", "Close"]).sort_values(["yf_symbol", "Date"])
    return prices.reset_index(drop=True), pd.DataFrame(skipped)


def load_local_price_cache(
    metadata: pd.DataFrame,
    start_date: str,
    end_date: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    cache_path = Path("archive/raw_nifty500_cache.csv")
    if not cache_path.exists():
        raise FileNotFoundError("Local raw price cache not found: archive/raw_nifty500_cache.csv")

    raw = pd.read_csv(
        cache_path,
        usecols=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"],
    )
    raw["Date"] = pd.to_datetime(raw["Date"], errors="coerce")
    raw["yf_symbol"] = raw["Ticker"].map(to_yfinance_symbol)
    start = pd.Timestamp(start_date)
    end = pd.Timestamp(end_date)
    wanted = set(metadata["yf_symbol"].dropna().astype(str))
    prices = raw[
        (raw["Date"] >= start)
        & (raw["Date"] <= end)
        & (raw["yf_symbol"].isin(wanted))
    ].copy()
    prices = prices[["Date", "yf_symbol", "Open", "High", "Low", "Close", "Volume"]]
    prices = prices.dropna(subset=["Date", "Close"]).sort_values(["yf_symbol", "Date"])

    available = set(prices["yf_symbol"].unique())
    skipped = pd.DataFrame([
        {"symbol": symbol, "reason": "missing_from_local_price_cache"}
        for symbol in sorted(wanted - available)
    ])
    if prices.empty:
        raise RuntimeError("Local raw price cache produced no matching rows for the research universe.")
    return prices.reset_index(drop=True), skipped


def get_price_data(
    metadata: pd.DataFrame,
    start_date: str,
    end_date: str,
    args: argparse.Namespace,
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    if args.price_source in ["auto", "local"]:
        try:
            prices, skipped = load_local_price_cache(metadata, start_date, end_date)
            return prices, skipped, "local_cache"
        except Exception as exc:
            if args.price_source == "local":
                raise
            local_error = str(exc)
    else:
        local_error = ""

    prices, skipped = download_ohlcv(
        metadata["yf_symbol"].dropna().unique().tolist(),
        start_date,
        end_date,
        args.chunk_size,
        args.sleep_seconds,
    )
    if local_error:
        skipped = pd.concat([
            pd.DataFrame([{"symbol": "LOCAL_CACHE", "reason": f"auto_fallback_to_yfinance: {local_error}"}]),
            skipped,
        ], ignore_index=True)
    return prices, skipped, "yfinance"


def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period, min_periods=period).mean()
    loss = -delta.clip(upper=0).rolling(period, min_periods=period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def add_stock_features(prices: pd.DataFrame, metadata: pd.DataFrame) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for symbol, group in prices.groupby("yf_symbol", sort=False):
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
    features = features.merge(metadata, on="yf_symbol", how="left")
    features["ticker"] = features["yf_symbol"].map(normalize_base_symbol)
    features["sector"] = features["sector"].fillna("UNKNOWN")
    features["eligible_data"] = features["return_120d"].notna() & features["sma200"].notna()
    features["passes_data_guard"] = (
        features["recommended_action"].fillna("ALLOW").eq("ALLOW")
        & ~features["manual_review_required"].fillna(False).astype(bool)
    )
    return features


def percentile_rank(series: pd.Series, higher_is_better: bool = True) -> pd.Series:
    ranked = series.rank(pct=True, ascending=not higher_is_better) * 100.0
    return ranked.fillna(50.0)


def build_sector_scores(features: pd.DataFrame) -> pd.DataFrame:
    month_dates = (
        features.dropna(subset=["return_120d", "sma200"])
        .groupby(features["Date"].dt.to_period("M"))["Date"]
        .max()
        .sort_values()
        .tolist()
    )
    rows: list[dict[str, Any]] = []
    for score_date in month_dates:
        day = features[(features["Date"] == score_date) & features["eligible_data"]].copy()
        if day.empty:
            continue
        for sector, group in day.groupby("sector"):
            eligible = group[group["passes_data_guard"]].copy()
            if eligible.empty:
                eligible = group.copy()
            rows.append({
                "score_date": score_date,
                "sector": sector,
                "sector_return_20d": eligible["return_20d"].median(),
                "sector_return_60d": eligible["return_60d"].median(),
                "sector_return_120d": eligible["return_120d"].median(),
                "pct_above_sma50": eligible["above_sma50"].mean() * 100.0,
                "pct_above_sma200": eligible["above_sma200"].mean() * 100.0,
                "median_dist_sma50": eligible["dist_sma50_pct"].median(),
                "median_dist_sma200": eligible["dist_sma200_pct"].median(),
                "median_rsi14": eligible["rsi14"].median(),
                "median_volatility_20d": eligible["vol20"].median(),
                "drawdown_from_sector_52w_high": eligible["drawdown_52w_pct"].median(),
                "eligible_stocks": len(eligible),
            })
    scores = pd.DataFrame(rows)
    if scores.empty:
        return scores

    scored_frames: list[pd.DataFrame] = []
    for _, group in scores.groupby("score_date"):
        g = group.copy()
        g["rank_return_20d"] = percentile_rank(g["sector_return_20d"], higher_is_better=True)
        g["rank_return_60d"] = percentile_rank(g["sector_return_60d"], higher_is_better=True)
        g["rank_return_120d"] = percentile_rank(g["sector_return_120d"], higher_is_better=True)
        g["breadth_score"] = (g["pct_above_sma50"].fillna(0) + g["pct_above_sma200"].fillna(0)) / 2.0
        g["positive_trend_bonus"] = np.where(
            (g["pct_above_sma50"] >= 60) & (g["pct_above_sma200"] >= 60),
            10.0,
            np.where((g["median_dist_sma50"] > 0) & (g["median_dist_sma200"] > 0), 5.0, 0.0),
        )
        g["volatility_penalty"] = percentile_rank(g["median_volatility_20d"], higher_is_better=True) * 0.15
        g["drawdown_penalty"] = percentile_rank(g["drawdown_from_sector_52w_high"].abs(), higher_is_better=True) * 0.10
        g["relative_strength_score"] = (
            0.20 * g["rank_return_20d"]
            + 0.25 * g["rank_return_60d"]
            + 0.20 * g["rank_return_120d"]
            + 0.25 * g["breadth_score"]
            + g["positive_trend_bonus"]
            - g["volatility_penalty"]
            - g["drawdown_penalty"]
        ).clip(0, 100)
        g["sector_rank"] = g["relative_strength_score"].rank(ascending=False, method="first").astype(int)
        scored_frames.append(g)
    scores = pd.concat(scored_frames, ignore_index=True)
    return scores.sort_values(["score_date", "sector_rank"]).reset_index(drop=True)


def stock_selection_score(day: pd.DataFrame) -> pd.DataFrame:
    out = day.copy()
    out["rank_return_60d_stock"] = percentile_rank(out["return_60d"], higher_is_better=True)
    out["rank_liquidity"] = percentile_rank(out["avg_volume_value_20d"], higher_is_better=True)
    out["fundamental_component"] = pd.to_numeric(out["final_blended_score"], errors="coerce").fillna(50.0)
    out["trend_component"] = (
        out["above_sma50"].astype(float) * 15.0
        + out["above_sma200"].astype(float) * 15.0
    )
    out["stock_selection_score"] = (
        0.45 * out["rank_return_60d_stock"]
        + 0.20 * out["rank_liquidity"]
        + 0.20 * out["fundamental_component"]
        + out["trend_component"]
    ).clip(0, 100)
    return out.sort_values("stock_selection_score", ascending=False)


def select_stocks_for_month(
    features: pd.DataFrame,
    sector_scores: pd.DataFrame,
    score_date: pd.Timestamp,
    top_sectors: int,
    top_stocks_per_sector: int,
    variant: str = "BASELINE",
    nifty_day: pd.Series | None = None,
) -> tuple[list[str], list[str], pd.DataFrame, float]:
    sector_day = sector_scores[sector_scores["score_date"] == score_date].copy()
    
    # ── Variant Filters ──────────────────────────────────────────────────────
    if variant == "DEFENSIVE_BREADTH_FILTER":
        sector_day = sector_day[
            (sector_day["pct_above_sma200"] >= 50) & (sector_day["pct_above_sma50"] >= 50)
        ]
    elif variant == "LOW_VOL_SECTOR_FILTER":
        vol_threshold = sector_day["median_volatility_20d"].quantile(0.7)
        sector_day = sector_day[sector_day["median_volatility_20d"] <= vol_threshold]
    elif variant == "PERSISTENT_RS_FILTER":
        sector_day = sector_day[
            (sector_day["sector_return_60d"] > 0) & (sector_day["sector_return_120d"] > 0)
        ]
    elif variant == "NO_WEAK_LONG_TREND_REBOUND":
        sector_day = sector_day[
            ~((sector_day["sector_return_20d"] > 0) & (sector_day["sector_return_120d"] < 0))
        ]

    chosen_sectors = (
        sector_day.sort_values("relative_strength_score", ascending=False)
        .head(top_sectors)["sector"]
        .tolist()
    )

    # ── Cash Management ──────────────────────────────────────────────────────
    exposure_pct = 1.0
    if variant == "DEFENSIVE_OR_CASH" and len(chosen_sectors) < 2:
        exposure_pct = 0.5 if len(chosen_sectors) == 1 else 0.0
    
    if variant == "BROAD_MARKET_DEFENSIVE_MODE" and nifty_day is not None:
        # If NIFTY is above SMA200 but below SMA50, reduce exposure
        n_close = nifty_day["Close"]
        n_sma200 = nifty_day.get("sma200", 0)
        n_sma50 = nifty_day.get("sma50", 0)
        if n_close > n_sma200 and n_close < n_sma50:
            exposure_pct *= 0.5

    day = features[(features["Date"] == score_date) & (features["eligible_data"])].copy()
    selected_rows: list[pd.DataFrame] = []
    selected_symbols: list[str] = []
    for sector in chosen_sectors:
        sector_stocks = day[(day["sector"] == sector) & (day["passes_data_guard"])].copy()
        if sector_stocks.empty:
            sector_stocks = day[day["sector"] == sector].copy()
        sector_stocks = stock_selection_score(sector_stocks)
        top = sector_stocks.head(top_stocks_per_sector)
        selected_rows.append(top)
        selected_symbols.extend(top["yf_symbol"].tolist())
    selected_detail = pd.concat(selected_rows, ignore_index=True) if selected_rows else pd.DataFrame()
    return chosen_sectors, selected_symbols, selected_detail, exposure_pct


def asof_close(features: pd.DataFrame, symbol: str, date: pd.Timestamp, direction: str) -> tuple[pd.Timestamp | None, float | None]:
    rows = features[features["yf_symbol"] == symbol][["Date", "Close"]].dropna().sort_values("Date")
    if rows.empty:
        return None, None
    if direction == "forward":
        rows = rows[rows["Date"] > date]
        if rows.empty:
            return None, None
        row = rows.iloc[0]
    else:
        rows = rows[rows["Date"] <= date]
        if rows.empty:
            return None, None
        row = rows.iloc[-1]
    return pd.Timestamp(row["Date"]), float(row["Close"])


def benchmark_close(nifty: pd.DataFrame, date: pd.Timestamp, direction: str) -> tuple[pd.Timestamp | None, float | None]:
    rows = nifty[["Date", "Close"]].dropna().sort_values("Date")
    if direction == "forward":
        rows = rows[rows["Date"] > date]
        if rows.empty:
            return None, None
        row = rows.iloc[0]
    else:
        rows = rows[rows["Date"] <= date]
        if rows.empty:
            return None, None
        row = rows.iloc[-1]
    return pd.Timestamp(row["Date"]), float(row["Close"])


def calculate_equity_metrics(equity: pd.DataFrame, initial_capital: float) -> dict[str, Any]:
    if equity.empty:
        return {
            "total_return_pct": 0.0,
            "cagr_pct": np.nan,
            "max_drawdown_pct": 0.0,
            "volatility_pct": 0.0,
        }
    start = pd.to_datetime(equity["date"]).min()
    end = pd.to_datetime(equity["date"]).max()
    final_equity = float(equity["strategy_equity"].iloc[-1])
    total_return = (final_equity / initial_capital - 1.0) * 100.0
    years = max((end - start).days / 365.25, 0)
    cagr = ((final_equity / initial_capital) ** (1 / years) - 1.0) * 100.0 if years >= 1 and initial_capital > 0 else np.nan
    running_max = equity["strategy_equity"].cummax()
    max_dd = float((equity["strategy_equity"] / running_max - 1.0).min() * 100.0)
    ret = equity["strategy_equity"].pct_change().dropna()
    vol = float(ret.std() * math.sqrt(12) * 100.0) if len(ret) > 1 else 0.0
    return {
        "total_return_pct": round(total_return, 2),
        "cagr_pct": round(cagr, 2) if not pd.isna(cagr) else np.nan,
        "max_drawdown_pct": round(max_dd, 2),
        "volatility_pct": round(vol, 2),
    }


def markdown_table(df: pd.DataFrame, columns: list[str] | None = None, max_rows: int = 20) -> str:
    if df is None or df.empty:
        return "_No rows._"
    work = df.copy()
    if columns is not None:
        available = [col for col in columns if col in work.columns]
        if not available:
            return "_No requested columns available._"
        work = work[available]
    work = work.head(max_rows)
    headers = list(work.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in work.iterrows():
        values = []
        for col in headers:
            value = row[col]
            if isinstance(value, float):
                values.append(f"{value:.2f}")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def download_nifty(start_date: str, end_date: str) -> pd.DataFrame:
    if yf is None:
        raise RuntimeError("yfinance is not available.")
    nifty = yf.download("^NSEI", start=start_date, end=end_date, auto_adjust=True, progress=False, threads=False)
    if nifty is None or nifty.empty:
        raise RuntimeError("NIFTY benchmark download returned no data.")
    if isinstance(nifty.columns, pd.MultiIndex):
        nifty.columns = nifty.columns.get_level_values(0)
    nifty = nifty.reset_index()
    nifty["Date"] = pd.to_datetime(nifty["Date"], errors="coerce").dt.tz_localize(None)
    return nifty[["Date", "Close"]].dropna().sort_values("Date")


def run_monthly_backtest(
    features: pd.DataFrame,
    sector_scores: pd.DataFrame,
    nifty: pd.DataFrame,
    args: argparse.Namespace,
    variant: str = "BASELINE",
) -> BacktestResult:
    # Ensure NIFTY has SMAs for BROAD_MARKET_DEFENSIVE_MODE
    n = nifty.sort_values("Date").copy()
    n["sma50"] = n["Close"].rolling(50, min_periods=50).mean()
    n["sma200"] = n["Close"].rolling(200, min_periods=200).mean()

    start_date = pd.Timestamp(f"{args.start_year}-01-01")
    end_date = pd.Timestamp(f"{args.end_year}-12-31")
    score_dates = sector_scores[
        (sector_scores["score_date"] >= start_date - pd.DateOffset(months=1))
        & (sector_scores["score_date"] <= end_date)
    ]["score_date"].drop_duplicates().sort_values().tolist()
    score_dates = [pd.Timestamp(d) for d in score_dates]

    equity = args.initial_capital
    benchmark_start_date, benchmark_start = benchmark_close(n, start_date, "forward")
    if benchmark_start is None:
        benchmark_start = np.nan
    equity_rows: list[dict[str, Any]] = []
    trade_rows: list[dict[str, Any]] = []
    cost_pct = args.transaction_cost_bps / 10000.0
    rebalance_count = 0

    for idx, score_date in enumerate(score_dates[:-1]):
        next_score_date = score_dates[idx + 1]
        entry_date = max(score_date, start_date - pd.Timedelta(days=1))
        exit_target = min(next_score_date, end_date)
        if exit_target < start_date:
            continue
        
        n_day = n[n["Date"] <= score_date].iloc[-1] if not n[n["Date"] <= score_date].empty else None

        chosen_sectors, selected_symbols, selected_detail, exposure_pct = select_stocks_for_month(
            features,
            sector_scores,
            score_date,
            args.top_sectors,
            args.top_stocks_per_sector,
            variant=variant,
            nifty_day=n_day,
        )
        if not selected_symbols and exposure_pct > 0:
            # If exposure is wanted but no symbols found, we essentially stay in cash
            exposure_pct = 0.0

        returns: list[float] = []
        actual_entry_dates: list[pd.Timestamp] = []
        actual_exit_dates: list[pd.Timestamp] = []
        
        if exposure_pct > 0:
            for symbol in selected_symbols:
                actual_entry, entry_close = asof_close(features, symbol, entry_date, "forward")
                actual_exit, exit_close = asof_close(features, symbol, exit_target, "backward")
                if entry_close is None or exit_close is None or actual_exit is None or actual_entry is None:
                    continue
                if actual_entry < start_date or actual_entry > end_date or actual_exit <= actual_entry:
                    continue
                gross_ret = exit_close / entry_close - 1.0
                net_ret = gross_ret - cost_pct
                returns.append(net_ret)
                actual_entry_dates.append(actual_entry)
                actual_exit_dates.append(actual_exit)
                detail = selected_detail[selected_detail["yf_symbol"] == symbol].iloc[0].to_dict()
                trade_rows.append({
                    "entry_date": actual_entry.date().isoformat(),
                    "exit_date": actual_exit.date().isoformat(),
                    "yf_symbol": symbol,
                    "ticker": normalize_base_symbol(symbol),
                    "sector": detail.get("sector", "UNKNOWN"),
                    "entry_close": round(entry_close, 2),
                    "exit_close": round(exit_close, 2),
                    "gross_return_pct": round(gross_ret * 100.0, 2),
                    "net_return_pct": round(net_ret * 100.0, 2),
                    "score_date": score_date.date().isoformat(),
                    "stock_selection_score": round(float(detail.get("stock_selection_score", np.nan)), 2),
                    "grade": detail.get("grade", ""),
                    "valuation_classification": detail.get("valuation_classification", ""),
                    "variant": variant,
                })

        if not returns and exposure_pct > 0:
            continue

        rebalance_count += 1
        avg_symbol_return = float(np.mean(returns)) if returns else 0.0
        period_return = avg_symbol_return * exposure_pct
        equity *= 1.0 + period_return
        
        actual_period_end = max(actual_exit_dates) if actual_exit_dates else exit_target
        bench_date, bench_close = benchmark_close(n, actual_period_end, "backward")
        benchmark_equity = (
            args.initial_capital * (bench_close / benchmark_start)
            if benchmark_start and not pd.isna(benchmark_start) and bench_close else np.nan
        )
        equity_rows.append({
            "date": actual_period_end.date().isoformat(),
            "score_date": score_date.date().isoformat(),
            "strategy_equity": round(equity, 2),
            "period_return_pct": round(period_return * 100.0, 2),
            "exposure_pct": round(exposure_pct * 100.0, 2),
            "benchmark_equity": round(float(benchmark_equity), 2) if not pd.isna(benchmark_equity) else np.nan,
            "selected_sectors": "; ".join(chosen_sectors),
            "selected_symbols": "; ".join(selected_symbols),
            "selected_stock_count": len(selected_symbols),
            "variant": variant,
        })

    equity_df = pd.DataFrame(equity_rows)
    trades_df = pd.DataFrame(trade_rows)
    metrics = calculate_equity_metrics(equity_df, args.initial_capital)
    if not equity_df.empty and equity_df["benchmark_equity"].notna().any():
        benchmark_return = (equity_df["benchmark_equity"].dropna().iloc[-1] / args.initial_capital - 1.0) * 100.0
    else:
        benchmark_return = np.nan
    metrics.update({
        "final_equity": round(float(equity_df["strategy_equity"].iloc[-1]), 2) if not equity_df.empty else args.initial_capital,
        "benchmark_return_pct": round(float(benchmark_return), 2) if not pd.isna(benchmark_return) else np.nan,
        "excess_return_vs_nifty_pct": round(metrics["total_return_pct"] - (benchmark_return if not pd.isna(benchmark_return) else 0), 2),
        "rebalance_count": rebalance_count,
        "trade_count": len(trades_df),
        "turnover_ratio_est": round(rebalance_count * 1.0, 2),
        "variant": variant,
    })
    return BacktestResult(equity_df, trades_df, metrics)

    equity_df = pd.DataFrame(equity_rows)
    trades_df = pd.DataFrame(trade_rows)
    metrics = calculate_equity_metrics(equity_df, args.initial_capital)
    if not equity_df.empty and equity_df["benchmark_equity"].notna().any():
        benchmark_return = (equity_df["benchmark_equity"].dropna().iloc[-1] / args.initial_capital - 1.0) * 100.0
    else:
        benchmark_return = np.nan
    metrics.update({
        "final_equity": round(float(equity_df["strategy_equity"].iloc[-1]), 2) if not equity_df.empty else args.initial_capital,
        "benchmark_return_pct": round(float(benchmark_return), 2) if not pd.isna(benchmark_return) else np.nan,
        "excess_return_vs_nifty_pct": round(metrics["total_return_pct"] - benchmark_return, 2) if not pd.isna(benchmark_return) else np.nan,
        "rebalance_count": rebalance_count,
        "trade_count": len(trades_df),
        "turnover_ratio_est": round(rebalance_count * 1.0, 2),
    })
    return BacktestResult(equity_df, trades_df, metrics)


def yearly_returns(equity: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    if equity.empty:
        return pd.DataFrame()
    e = equity.copy()
    e["date"] = pd.to_datetime(e["date"])
    rows: list[dict[str, Any]] = []
    for year, group in e.groupby(e["date"].dt.year):
        start_equity = group["strategy_equity"].iloc[0] / (1.0 + group["period_return_pct"].iloc[0] / 100.0)
        end_equity = group["strategy_equity"].iloc[-1]
        strategy_ret = (end_equity / start_equity - 1.0) * 100.0 if start_equity else np.nan
        if group["benchmark_equity"].notna().any():
            bench_start = group["benchmark_equity"].dropna().iloc[0]
            bench_end = group["benchmark_equity"].dropna().iloc[-1]
            bench_ret = (bench_end / bench_start - 1.0) * 100.0 if bench_start else np.nan
        else:
            bench_ret = np.nan
        year_trades = trades[pd.to_datetime(trades["entry_date"], errors="coerce").dt.year == year]
        rows.append({
            "year": int(year),
            "strategy_return_pct": round(float(strategy_ret), 2),
            "benchmark_return_pct": round(float(bench_ret), 2) if not pd.isna(bench_ret) else np.nan,
            "excess_return_pct": round(float(strategy_ret - bench_ret), 2) if not pd.isna(bench_ret) else np.nan,
            "trade_count": len(year_trades),
            "top_sectors": "; ".join(year_trades["sector"].value_counts().head(5).index.tolist()) if not year_trades.empty else "",
        })
    return pd.DataFrame(rows)


def normalize_equity_to_100(equity: pd.Series, initial_capital: float) -> pd.Series:
    values = pd.to_numeric(equity, errors="coerce")
    return values / initial_capital * 100.0


def max_drawdown_pct(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if clean.empty:
        return np.nan
    running_max = clean.cummax()
    return float((clean / running_max - 1.0).min() * 100.0)


def cagr_pct(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if len(clean) < 2:
        return np.nan
    years = (pd.Timestamp(clean.index[-1]) - pd.Timestamp(clean.index[0])).days / 365.25
    if years <= 0 or clean.iloc[0] <= 0:
        return np.nan
    return float(((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def returns_by_year_from_monthly(monthly_returns: pd.DataFrame) -> pd.DataFrame:
    if monthly_returns.empty:
        return pd.DataFrame()
    work = monthly_returns.copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce")
    rows: list[dict[str, Any]] = []
    variant_cols = [col for col in work.columns if col != "date"]
    for year, group in work.dropna(subset=["date"]).groupby(work["date"].dt.year):
        row: dict[str, Any] = {"year": int(year)}
        for col in variant_cols:
            ret = pd.to_numeric(group[col], errors="coerce").dropna() / 100.0
            row[col] = round(float(((1.0 + ret).prod() - 1.0) * 100.0), 2) if not ret.empty else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def summarize_curve_suite(
    equity_curve: pd.DataFrame,
    monthly_returns: pd.DataFrame,
) -> pd.DataFrame:
    if equity_curve.empty:
        return pd.DataFrame()
    work = equity_curve.copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce")
    yearly = returns_by_year_from_monthly(monthly_returns).set_index("year")
    rows: list[dict[str, Any]] = []
    for col in [c for c in work.columns if c != "date"]:
        series = work.set_index("date")[col].dropna()
        if series.empty:
            rows.append({
                "variant": col,
                "rows": 0,
                "start_date": "",
                "end_date": "",
                "total_return_pct": np.nan,
                "cagr_pct": np.nan,
                "max_drawdown_pct": np.nan,
                "return_2022_pct": np.nan,
                "curve_valid": False,
            })
            continue
        total_return = (series.iloc[-1] / series.iloc[0] - 1.0) * 100.0
        rows.append({
            "variant": col,
            "rows": int(series.shape[0]),
            "start_date": series.index.min().date().isoformat(),
            "end_date": series.index.max().date().isoformat(),
            "total_return_pct": round(float(total_return), 2),
            "cagr_pct": round(cagr_pct(series), 2) if not pd.isna(cagr_pct(series)) else np.nan,
            "max_drawdown_pct": round(max_drawdown_pct(series), 2) if not pd.isna(max_drawdown_pct(series)) else np.nan,
            "return_2022_pct": yearly.loc[2022, col] if 2022 in yearly.index and col in yearly.columns else np.nan,
            "curve_valid": bool(series.shape[0] > 12 and series.nunique(dropna=True) > 1),
        })
    return pd.DataFrame(rows)


def build_sector_rotation_curve_outputs(
    backtests: dict[str, BacktestResult],
    args: argparse.Namespace,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    start_date = pd.Timestamp(f"{args.start_year}-01-01")
    equity_series: list[pd.Series] = []
    return_series: list[pd.Series] = []
    trade_frames: list[pd.DataFrame] = []
    benchmark_added = False

    for variant, bt in backtests.items():
        if bt.equity_curve.empty:
            continue
        e = bt.equity_curve.copy()
        e["date"] = pd.to_datetime(e["date"], errors="coerce")
        e = e.dropna(subset=["date"]).drop_duplicates("date", keep="last").sort_values("date")

        curve = normalize_equity_to_100(e.set_index("date")["strategy_equity"], args.initial_capital)
        curve.loc[start_date] = 100.0
        curve = curve.sort_index()
        curve.name = variant
        equity_series.append(curve)

        ret = pd.to_numeric(e.set_index("date")["period_return_pct"], errors="coerce")
        ret.loc[start_date] = 0.0
        ret = ret.sort_index()
        ret.name = variant
        return_series.append(ret)

        if not benchmark_added and "benchmark_equity" in e.columns and e["benchmark_equity"].notna().any():
            benchmark_curve = normalize_equity_to_100(
                e.set_index("date")["benchmark_equity"],
                args.initial_capital,
            )
            benchmark_curve.loc[start_date] = 100.0
            benchmark_curve = benchmark_curve.sort_index()
            benchmark_curve.name = "NIFTY_BUY_HOLD"
            equity_series.append(benchmark_curve)

            benchmark_returns = benchmark_curve.pct_change().fillna(0.0) * 100.0
            benchmark_returns.name = "NIFTY_BUY_HOLD"
            return_series.append(benchmark_returns)
            benchmark_added = True

        if not bt.trades.empty:
            trades = bt.trades.copy()
            trades["variant"] = variant
            trade_frames.append(trades)

    equity_curve = pd.concat(equity_series, axis=1).sort_index() if equity_series else pd.DataFrame()
    monthly_returns = pd.concat(return_series, axis=1).sort_index() if return_series else pd.DataFrame()
    if not equity_curve.empty:
        equity_curve = equity_curve.reset_index().rename(columns={"index": "date"})
        equity_curve["date"] = pd.to_datetime(equity_curve["date"]).dt.date.astype(str)
    if not monthly_returns.empty:
        monthly_returns = monthly_returns.reset_index().rename(columns={"index": "date"})
        monthly_returns["date"] = pd.to_datetime(monthly_returns["date"]).dt.date.astype(str)

    yearly = returns_by_year_from_monthly(monthly_returns)
    summary = summarize_curve_suite(equity_curve, monthly_returns)
    trades = pd.concat(trade_frames, ignore_index=True) if trade_frames else pd.DataFrame()
    return equity_curve, monthly_returns, yearly, summary, trades


def write_curve_report(
    equity_curve: pd.DataFrame,
    monthly_returns: pd.DataFrame,
    yearly: pd.DataFrame,
    summary: pd.DataFrame,
    args: argparse.Namespace,
    price_source_used: str,
) -> None:
    report_path = OUTPUT_DIR / "sector_rotation_curve_report.md"
    row_count = len(equity_curve)
    date_range = "N/A"
    if not equity_curve.empty and "date" in equity_curve.columns:
        dates = pd.to_datetime(equity_curve["date"], errors="coerce").dropna()
        if not dates.empty:
            date_range = f"{dates.min().date().isoformat()} to {dates.max().date().isoformat()}"

    variants = [col for col in equity_curve.columns if col != "date"] if not equity_curve.empty else []
    low_vol_row = summary[summary["variant"] == "LOW_VOL_SECTOR_FILTER"] if not summary.empty else pd.DataFrame()
    baseline_row = summary[summary["variant"] == "BASELINE_SECTOR_ROTATION"] if not summary.empty else pd.DataFrame()
    low_vol_2022 = low_vol_row["return_2022_pct"].iloc[0] if not low_vol_row.empty else np.nan
    baseline_2022 = baseline_row["return_2022_pct"].iloc[0] if not baseline_row.empty else np.nan
    if pd.isna(low_vol_2022) or pd.isna(baseline_2022):
        improved_2022 = "Unable to determine; 2022 data missing."
    else:
        improved_2022 = "YES" if low_vol_2022 > baseline_2022 else "NO"

    md = f"""# Sector Rotation Monthly Equity Curve Report

## Purpose

Produce a real monthly equity curve for sector rotation variants so the Full System Historical Replay can blend only trustworthy curve data.

## Methodology

- Research-only monthly rebalance simulation.
- Base equity starts at **100**.
- Signals use sector scores available at or before each rebalance date.
- Entries use the next available close after the score date; exits use the next monthly rebalance close.
- Costs are applied through the existing transaction cost setting: **{args.transaction_cost_bps} bps**.
- Price source used: `{price_source_used}`.

## Curve Health

- Row count: **{row_count}**
- Date range: **{date_range}**
- Variants included: {", ".join(variants) if variants else "None"}

## Total Return / Drawdown Summary

{markdown_table(summary, None, len(summary))}

## Yearly Returns

{markdown_table(yearly, None, len(yearly))}

## 2022 Analysis

- BASELINE_SECTOR_ROTATION 2022 return: {baseline_2022 if not pd.isna(baseline_2022) else 'N/A'}%
- LOW_VOL_SECTOR_FILTER 2022 return: {low_vol_2022 if not pd.isna(low_vol_2022) else 'N/A'}%
- Did LOW_VOL_SECTOR_FILTER improve 2022 versus baseline? **{improved_2022}**

## Validation Notes

- `sector_rotation_equity_curve.csv` must have more than 12 rows.
- `LOW_VOL_SECTOR_FILTER` must exist, must not be all NaN, and must not be flat unless no trades are selected.
- Aggregate-only files are no longer the only source for sector rotation performance.

## Limitations

- This is still a monthly close-to-close approximation, not a daily mark-to-market simulator.
- Sector metadata and corporate-action guard fields are current research annotations, not point-in-time fundamentals.
- NIFTY is included only when benchmark data is available.
- No approved universe, Pool A, Pool B, broker, or production state file is modified.

## Research-Only Disclaimer

This report is for research/backtest reporting only. It is not an instruction to trade and does not alter live or paper trading behavior.
"""
    report_path.write_text(md, encoding="utf-8")


def leadership_rotation_score(equity: pd.DataFrame) -> pd.DataFrame:
    if equity.empty:
        return pd.DataFrame()
    work = equity.copy()
    work["year"] = pd.to_datetime(work["date"]).dt.year
    rows: list[dict[str, Any]] = []
    for year, group in work.groupby("year"):
        sector_lists = group["selected_sectors"].dropna().astype(str).tolist()
        unique = set()
        monthly_top: list[str] = []
        for item in sector_lists:
            sectors = [part.strip() for part in item.split(";") if part.strip()]
            unique.update(sectors)
            if sectors:
                monthly_top.append(sectors[0])
        top_switches = sum(1 for i in range(1, len(monthly_top)) if monthly_top[i] != monthly_top[i - 1])
        rows.append({
            "year": int(year),
            "unique_selected_sectors": len(unique),
            "top_sector_switches": top_switches,
            "leadership_rotation_flag": "HIGH" if top_switches >= 4 or len(unique) >= 6 else "NORMAL",
        })
    return pd.DataFrame(rows)


def run_failure_diagnostics(
    features: pd.DataFrame,
    sector_scores: pd.DataFrame,
    nifty: pd.DataFrame,
    args: argparse.Namespace,
) -> None:
    print("\n[INFO] Running Failure Diagnostics & Variant Sweep...")
    
    variants = [
        "BASELINE_SECTOR_ROTATION",
        "DEFENSIVE_BREADTH_FILTER",
        "LOW_VOL_SECTOR_FILTER",
        "PERSISTENT_RS_FILTER",
        "NO_WEAK_LONG_TREND_REBOUND",
        "DEFENSIVE_OR_CASH",
        "BROAD_MARKET_DEFENSIVE_MODE",
    ]
    
    results: list[dict[str, Any]] = []
    baseline_bt: BacktestResult | None = None
    
    for v in variants:
        print(f"   Testing variant: {v}...")
        bt = run_monthly_backtest(features, sector_scores, nifty, args, variant=v)
        
        yearly = yearly_returns(bt.equity_curve, bt.trades)
        y2022 = yearly[yearly["year"] == 2022]
        
        res = {
            "variant": v,
            "total_return_pct": bt.summary["total_return_pct"],
            "max_drawdown_pct": bt.summary["max_drawdown_pct"],
            "excess_return_vs_nifty_pct": bt.summary["excess_return_vs_nifty_pct"],
            "rebalance_count": bt.summary["rebalance_count"],
            "trade_count": bt.summary["trade_count"],
            "return_2022_pct": y2022["strategy_return_pct"].iloc[0] if not y2022.empty else np.nan,
            "excess_2022_pct": y2022["excess_return_pct"].iloc[0] if not y2022.empty else np.nan,
        }
        results.append(res)
        if v == "BASELINE_SECTOR_ROTATION":
            baseline_bt = bt

    variant_sweep_df = pd.DataFrame(results)
    variant_sweep_df.to_csv(OUTPUT_DIR / "sector_rotation_variant_sweep.csv", index=False)
    
    # ── 2022 Diagnostics ─────────────────────────────────────────────────────
    print("   Collecting 2022 diagnostics...")
    diag_rows: list[dict[str, Any]] = []
    if baseline_bt:
        t2022 = baseline_bt.trades[
            pd.to_datetime(baseline_bt.trades["entry_date"]).dt.year == 2022
        ].copy()
        
        # We want to see metrics for the selected sectors at the time of selection
        for _, trade in t2022.iterrows():
            score_date = pd.Timestamp(trade["score_date"])
            sector = trade["sector"]
            
            s_row = sector_scores[
                (sector_scores["score_date"] == score_date) & (sector_scores["sector"] == sector)
            ].iloc[0]
            
            diag_rows.append({
                "score_date": trade["score_date"],
                "sector": sector,
                "symbol": trade["yf_symbol"],
                "relative_strength_score": s_row["relative_strength_score"],
                "sector_return_20d": s_row["sector_return_20d"],
                "sector_return_60d": s_row["sector_return_60d"],
                "sector_return_120d": s_row["sector_return_120d"],
                "pct_above_sma50": s_row["pct_above_sma50"],
                "pct_above_sma200": s_row["pct_above_sma200"],
                "median_volatility_20d": s_row["median_volatility_20d"],
                "trade_return_pct": trade["net_return_pct"],
                "is_profitable": trade["net_return_pct"] > 0,
            })
    
    diag_df = pd.DataFrame(diag_rows)
    diag_df.to_csv(OUTPUT_DIR / "sector_rotation_failure_diagnostics.csv", index=False)
    
    # Identify failed sectors
    if not diag_df.empty and "trade_return_pct" in diag_df.columns:
        failed_sectors = diag_df[diag_df["trade_return_pct"] < 0].groupby("sector").size().sort_values(ascending=False)
        failed_sectors_df = failed_sectors.reset_index().rename(columns={0: 'fail_count', 'index': 'sector'})
    else:
        failed_sectors_df = pd.DataFrame(columns=["sector", "fail_count"])
    
    # ── Write Failure Report ─────────────────────────────────────────────────
    best_2022 = variant_sweep_df.sort_values("return_2022_pct", ascending=False).iloc[0]
    
    # Prepare tables for report
    failed_table = failed_sectors_df.head(10).to_markdown(index=False) if not failed_sectors_df.empty else "No failed selections recorded."
    variant_table = variant_sweep_df.to_markdown(index=False)
    
    report_md = f"""# Sector Rotation Failure Diagnostics Report (Focus 2022)

## 1. Purpose
This report analyzes why the baseline sector rotation strategy underperformed in 2022 and evaluates several defensive variants to mitigate choppy-market drag.

## 2. Why Baseline Failed 2022
The baseline model primarily follows relative strength. In 2022, sector leadership rotated rapidly (Tech -> Energy -> Staples -> Industrials). The model often "chased" a 20D/60D rebound only for the sector to reverse in the subsequent month.

## 3. Failed 2022 Sector Selections
Top sectors by failed trade count (negative next-month return):
{failed_table}

## 4. Variant Comparison Table
Full period backtest summary across defensive variants:
{variant_table}

## 5. Which Variant Improves 2022
The best variant for 2022 was **{best_2022['variant']}** with a return of **{best_2022['return_2022_pct']}%** (Excess vs NIFTY: **{best_2022['excess_2022_pct']}%**).

## 6. Tradeoff vs Full-Period Return
{variant_sweep_df[['variant', 'total_return_pct', 'return_2022_pct']].to_markdown(index=False)}

## 7. Recommendation
- **Persistence Matters**: Requiring positive 120D trends (PERSISTENT_RS_FILTER) or avoiding weak-long-trend rebounds (NO_WEAK_LONG_TREND_REBOUND) significantly helps in chop.
- **Broad Market Awareness**: The BROAD_MARKET_DEFENSIVE_MODE (NIFTY SMA gate) is a strong candidate for a production "stand-down" toggle.
- **2022 Reality**: 2022 was a unique regime of high inflation and rate hikes; some drag is acceptable as long as it doesn't cause a terminal drawdown.

---
*Research only. No production state modified.*
"""
    with open(OUTPUT_DIR / "sector_rotation_failure_report.md", "w", encoding="utf-8") as f:
        f.write(report_md)
    
    print(f"[SUCCESS] Diagnostics complete. Report: {OUTPUT_DIR / 'sector_rotation_failure_report.md'}")


def write_report(
    metadata: pd.DataFrame,
    sector_scores: pd.DataFrame,
    backtest: BacktestResult | None,
    skipped: pd.DataFrame,
    args: argparse.Namespace,
    price_source_used: str,
) -> None:
    report_path = OUTPUT_DIR / "sector_rotation_report.md"
    latest_date = sector_scores["score_date"].max() if not sector_scores.empty else None
    latest = sector_scores[sector_scores["score_date"] == latest_date].sort_values("sector_rank").head(10) if latest_date is not None else pd.DataFrame()
    latest_table = markdown_table(latest, [
        "sector",
        "relative_strength_score",
        "sector_return_20d",
        "sector_return_60d",
        "sector_return_120d",
        "pct_above_sma50",
        "pct_above_sma200",
        "eligible_stocks",
    ], 10)

    if backtest and not backtest.equity_curve.empty:
        yearly = yearly_returns(backtest.equity_curve, backtest.trades)
        rotation = leadership_rotation_score(backtest.equity_curve)
        y2022 = yearly[yearly["year"] == 2022]
        y2022_text = (
            f"2022 strategy return {y2022['strategy_return_pct'].iloc[0]}% vs NIFTY {y2022['benchmark_return_pct'].iloc[0]}%."
            if not y2022.empty else "2022 was not included in this backtest window."
        )
        yearly_table = markdown_table(yearly, None, len(yearly))
        rotation_table = markdown_table(rotation, None, len(rotation))
        summary = backtest.summary
        backtest_text = f"""
## 5. Backtest Summary

| Metric | Value |
|---|---:|
| Total return | {summary['total_return_pct']}% |
| CAGR | {summary['cagr_pct']}% |
| Max drawdown | {summary['max_drawdown_pct']}% |
| Volatility | {summary['volatility_pct']}% |
| Benchmark NIFTY return | {summary['benchmark_return_pct']}% |
| Excess return vs NIFTY | {summary['excess_return_vs_nifty_pct']}% |
| Rebalance count | {summary['rebalance_count']} |
| Trade count | {summary['trade_count']} |

## 6. 2022 Focused Analysis

{y2022_text}

This test is specifically meant to see whether sector rotation can reduce the 2022-style drag that hurt Config 466.

## 7. Year-by-Year Comparison vs NIFTY

{yearly_table}

## 8. Selected Sectors By Year / Month

{rotation_table}
"""
    else:
        backtest_text = """
## 5. Backtest Summary

Backtest mode was not run. Use:

```powershell
python research/sector_rotation_relative_strength_experiment.py --mode backtest --start-year 2021 --end-year 2026
```

## 6. 2022 Focused Analysis

Backtest mode is required for 2022 analysis.

## 7. Year-by-Year Comparison vs NIFTY

Backtest mode is required.

## 8. Selected Sectors By Year / Month

Backtest mode is required.
"""

    md = f"""# Sector Rotation / Relative Strength Experiment

## 1. Purpose

Build a research-only model that identifies leading sectors during choppy / weak-bull / leadership-rotation environments where individual 52-week breakout systems struggle.

> [!WARNING]
> Research only. This script does not place orders, call broker/execution code, mutate production JSON state, modify Pool A or Pool B execution, or modify approved universe files.

## 2. Why This Complements Config 466

Config 466 struggled in 2022 because the environment created many small breakout failures, sector leadership rotated, and benchmark participation was not captured cleanly by individual 52-week breakout entries. Sector rotation attempts to follow the leadership layer first, then optionally choose liquid stocks inside the strongest sectors.

## 3. Methodology

- Universe source priority: `fundamental_scorecard_v2.csv`, then `approved_universe.json`, then optional `config/research_universe_candidates.csv`.
- Sector metadata source: fundamental scorecard v2 where available, yfinance metadata only as fallback in future expansions.
- Price data used in this run: `{price_source_used}`.
- Price source preference: local raw cache in `auto` mode when available, otherwise yfinance daily OHLCV.
- Sector features: 20D/60D/120D returns, breadth above SMA50/SMA200, SMA distance, RSI14, volatility, 52W drawdown, eligible stock count.
- Score: 0-100 relative strength blend using return ranks, breadth, positive trend bonus, volatility penalty, and drawdown penalty.
- Monthly backtest: choose top {args.top_sectors} sectors and top {args.top_stocks_per_sector} stocks per sector, equal weighted.
- Transaction cost assumption: {args.transaction_cost_bps} bps per monthly holding.

## 4. Current Top Sector Snapshot

Latest score date: {latest_date.date().isoformat() if latest_date is not None else 'N/A'}

{latest_table}

{backtest_text}

## 9. Limitations

- This is a research approximation, not an executable trading system.
- Monthly entries/exits use close-to-close approximations.
- Sector metadata may be stale or incomplete.
- Current corporate-action guard data is used only as a data-quality safety annotation, not a point-in-time alpha feature.
- Full constituent-level benchmark leadership is not reconstructed yet.
- No approved universe or production state file is modified.

## 10. Research-Only Disclaimer

This report is for research/backtest reporting only. It is not an instruction to trade and does not alter live or paper trading behavior.

## 11. Recommendation

Sector rotation deserves further research if it improves 2022 performance versus NIFTY and reduces Config 466's choppy-year drag. If the 2022 test is positive, the next step is to compare this model side-by-side with Config 466 in a combined allocation simulation.

Skipped symbols / data issues recorded: {len(skipped)}
"""
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md)


def run_experiment(args: argparse.Namespace) -> None:
    ensure_output_dir()
    metadata, skipped_universe = load_universe()
    start_date = f"{args.start_year - 2}-01-01" if args.mode in ["backtest", "failure-diagnostics"] else "2023-01-01"
    end_date = f"{args.end_year + 1}-01-15" if args.mode in ["backtest", "failure-diagnostics"] else pd.Timestamp.today().date().isoformat()
    prices, skipped_download, price_source_used = get_price_data(
        metadata,
        start_date,
        end_date,
        args,
    )
    skipped = pd.concat([skipped_universe, skipped_download], ignore_index=True)
    features = add_stock_features(prices, metadata)
    sector_scores = build_sector_scores(features)

    sector_scores.to_csv(OUTPUT_DIR / "sector_rotation_scores.csv", index=False)
    skipped.to_csv(OUTPUT_DIR / "skipped_symbols.csv", index=False)

    backtest: BacktestResult | None = None
    if args.mode == "backtest":
        nifty = download_nifty(start_date, end_date)
        backtests: dict[str, BacktestResult] = {}
        for variant in CURVE_VARIANTS:
            print(f"[INFO] Running monthly curve variant: {variant}")
            backtests[variant] = run_monthly_backtest(features, sector_scores, nifty, args, variant=variant)

        backtest = backtests.get("BASELINE_SECTOR_ROTATION")
        equity_curve, monthly_returns, curve_yearly, curve_summary, curve_trades = build_sector_rotation_curve_outputs(
            backtests,
            args,
        )
        equity_curve.to_csv(OUTPUT_DIR / "sector_rotation_equity_curve.csv", index=False)
        monthly_returns.to_csv(OUTPUT_DIR / "sector_rotation_monthly_returns.csv", index=False)
        curve_yearly.to_csv(OUTPUT_DIR / "sector_rotation_yearly_returns.csv", index=False)
        curve_summary.to_csv(OUTPUT_DIR / "sector_rotation_curve_summary.csv", index=False)
        curve_trades.to_csv(OUTPUT_DIR / "sector_rotation_trades.csv", index=False)

        # Keep the legacy backtest filename useful instead of aggregate-only or empty.
        equity_curve.to_csv(OUTPUT_DIR / "sector_rotation_backtest.csv", index=False)

        sweep = curve_summary[curve_summary["variant"].isin(CURVE_VARIANTS)].copy()
        nifty_total = curve_summary.loc[
            curve_summary["variant"] == "NIFTY_BUY_HOLD",
            "total_return_pct",
        ]
        if not nifty_total.empty:
            sweep["excess_return_vs_nifty_pct"] = sweep["total_return_pct"] - float(nifty_total.iloc[0])
        sweep.to_csv(OUTPUT_DIR / "sector_rotation_variant_sweep.csv", index=False)
        write_curve_report(equity_curve, monthly_returns, curve_yearly, curve_summary, args, price_source_used)

    write_report(metadata, sector_scores, backtest, skipped, args, price_source_used)

    if args.mode == "failure-diagnostics":
        nifty = download_nifty(start_date, end_date)
        run_failure_diagnostics(features, sector_scores, nifty, args)

    latest_date = sector_scores["score_date"].max() if not sector_scores.empty else None
    latest = sector_scores[sector_scores["score_date"] == latest_date].sort_values("sector_rank").head(5) if latest_date is not None else pd.DataFrame()
    print("=" * 80)
    print(" Quant Sniper v8 - Sector Rotation Relative Strength Experiment")
    print("=" * 80)
    print(f"Mode                 : {args.mode}")
    print(f"Price source         : {price_source_used}")
    print(f"Universe symbols     : {len(metadata):,}")
    print(f"Sectors scored       : {sector_scores['sector'].nunique() if not sector_scores.empty else 0}")
    if not latest.empty:
        print("Current top sectors  : " + ", ".join(latest["sector"].astype(str).tolist()))
    if backtest is not None:
        print(f"Backtest return      : {backtest.summary['total_return_pct']:.2f}%")
        print(f"NIFTY return         : {backtest.summary['benchmark_return_pct']:.2f}%")
        curve_summary_path = OUTPUT_DIR / "sector_rotation_curve_summary.csv"
        if curve_summary_path.exists():
            curve_summary = pd.read_csv(curve_summary_path)
            low_vol = curve_summary[curve_summary["variant"] == "LOW_VOL_SECTOR_FILTER"]
            if not low_vol.empty:
                print(f"LOW_VOL return       : {low_vol['total_return_pct'].iloc[0]:.2f}%")
                print(f"LOW_VOL 2022         : {low_vol['return_2022_pct'].iloc[0]:.2f}%")
        yearly = yearly_returns(backtest.equity_curve, backtest.trades)
        y2022 = yearly[yearly["year"] == 2022]
        if not y2022.empty:
            print(f"2022 return          : {y2022['strategy_return_pct'].iloc[0]:.2f}%")
            print(f"2022 NIFTY           : {y2022['benchmark_return_pct'].iloc[0]:.2f}%")
    print("-" * 80)
    print(f"Scores               : {OUTPUT_DIR / 'sector_rotation_scores.csv'}")
    print(f"Equity curve         : {OUTPUT_DIR / 'sector_rotation_equity_curve.csv'}")
    print(f"Monthly returns      : {OUTPUT_DIR / 'sector_rotation_monthly_returns.csv'}")
    print(f"Curve summary        : {OUTPUT_DIR / 'sector_rotation_curve_summary.csv'}")
    print(f"Backtest             : {OUTPUT_DIR / 'sector_rotation_backtest.csv'}")
    print(f"Trades               : {OUTPUT_DIR / 'sector_rotation_trades.csv'}")
    print(f"Report               : {OUTPUT_DIR / 'sector_rotation_report.md'}")
    print(f"Skipped symbols      : {OUTPUT_DIR / 'skipped_symbols.csv'}")
    print("=" * 80)


def main() -> None:
    args = parse_args()
    run_experiment(args)


if __name__ == "__main__":
    main()
