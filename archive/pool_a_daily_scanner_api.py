"""
pool_a_daily_scanner_api.py - Quant Sniper v8 Pool A AI execution endpoint.

This module exposes a Flask blueprint and a standalone Flask app for the
20-day XGBoost swing strategy. It reads Pool A state from paper_trades.json,
evaluates open-position exits, scans the current Nifty 50 universe, and returns
a next-session trade sheet without mutating portfolio state.
"""

from __future__ import annotations

import json
import math
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from runtime_utils import configure_utf8, safe_load_json, safe_write_json

configure_utf8()

try:
    import yfinance as yf
except ModuleNotFoundError as exc:
    raise SystemExit("Missing dependency: pip install yfinance") from exc

try:
    from flask import Blueprint, Flask, jsonify
except ModuleNotFoundError as exc:
    raise SystemExit("Missing dependency: pip install flask") from exc

try:
    from flask_cors import CORS
except ModuleNotFoundError:  # pragma: no cover - CORS is optional for same-origin apps.
    CORS = None

try:
    from xgboost import XGBClassifier
except ModuleNotFoundError as exc:
    raise SystemExit("Missing dependency: pip install xgboost") from exc

try:
    from .risk_manager import calculate_position_size
except ImportError:  # Allows direct `python archive/pool_a_daily_scanner_api.py`.
    from risk_manager import calculate_position_size


BASE_DIR = Path(__file__).resolve().parents[1]
ARCHIVE_DIR = Path(__file__).resolve().parent

STATE_FILE = BASE_DIR / "paper_trades.json"
MODEL_FILE = ARCHIVE_DIR / "xgboost_meta_classifier.json"
METADATA_FILE = ARCHIVE_DIR / "universe_metadata.json"
MATRIX_FILE = ARCHIVE_DIR / "xgboost_training_matrix.csv"
LATEST_SHEET_FILE = ARCHIVE_DIR / "pool_a_daily_trade_sheet.json"

NIFTY50_URL = "https://archives.nseindia.com/content/indices/ind_nifty50list.csv"
LOOKBACK_PERIOD = "2y"
MAX_OPEN_POSITIONS = 10
BUY_THRESHOLD = 0.60
HOLD_DAYS = 20
TRADE_RISK_PCT = 0.10
STOP_ATR_MULTIPLIER = 2.0
TAKE_PROFIT_MULTIPLIER = 3.0

NIFTY_50_SYMBOLS = [
    "ADANIENT.NS",
    "ADANIPORTS.NS",
    "APOLLOHOSP.NS",
    "ASIANPAINT.NS",
    "AXISBANK.NS",
    "BAJAJ-AUTO.NS",
    "BAJAJFINSV.NS",
    "BAJFINANCE.NS",
    "BEL.NS",
    "BHARTIARTL.NS",
    "CIPLA.NS",
    "COALINDIA.NS",
    "DRREDDY.NS",
    "EICHERMOT.NS",
    "ETERNAL.NS",
    "GRASIM.NS",
    "HCLTECH.NS",
    "HDFCBANK.NS",
    "HDFCLIFE.NS",
    "HINDALCO.NS",
    "HINDUNILVR.NS",
    "ICICIBANK.NS",
    "INDIGO.NS",
    "INFY.NS",
    "ITC.NS",
    "JIOFIN.NS",
    "JSWSTEEL.NS",
    "KOTAKBANK.NS",
    "LT.NS",
    "M&M.NS",
    "MARUTI.NS",
    "MAXHEALTH.NS",
    "NESTLEIND.NS",
    "NTPC.NS",
    "ONGC.NS",
    "POWERGRID.NS",
    "RELIANCE.NS",
    "SBILIFE.NS",
    "SBIN.NS",
    "SHRIRAMFIN.NS",
    "SUNPHARMA.NS",
    "TATACONSUM.NS",
    "TATAMOTORS.NS",
    "TATASTEEL.NS",
    "TCS.NS",
    "TECHM.NS",
    "TITAN.NS",
    "TMPV.NS",
    "TRENT.NS",
    "ULTRACEMCO.NS",
    "WIPRO.NS",
]
NIFTY50_FALLBACK_SYMBOLS = [symbol.replace(".NS", "") for symbol in NIFTY_50_SYMBOLS]

FEATURE_COLUMNS = [
    "RSI_14",
    "MACD_Hist",
    "HV_20",
    "Dist_SMA_200",
    "india_vix",
    "brent_crude_pct",
    "usdinr_change",
    "volume_ratio_20d",
    "price_to_52w_high",
    "sector_relative_strength",
    "Sector",
    "Log_Market_Cap",
    "Sector_Relative_RSI",
    "BBW_20",
    "OBV_ROC_5D",
    "Sentiment_Score_Lag1",
]
NUMERIC_FEATURE_COLUMNS = [col for col in FEATURE_COLUMNS if col != "Sector"]

pool_a_ai_bp = Blueprint("pool_a_ai", __name__)


def clean_symbol(symbol: str) -> str:
    return str(symbol).strip().upper().replace(".NS", "")


def to_yfinance_symbol(symbol: str) -> str:
    clean = clean_symbol(symbol)
    return clean if clean.startswith("^") else f"{clean}.NS"


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if pd.isna(value):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def load_json_file(path: Path, default: Any) -> Any:
    return safe_load_json(path, default, create_if_missing=False)


def load_pool_a_state() -> dict[str, Any]:
    state = load_json_file(STATE_FILE, {"cash": 0.0, "positions": {}, "trade_history": []})
    if not isinstance(state, dict):
        return {"cash": 0.0, "positions": {}, "trade_history": []}
    state.setdefault("cash", 0.0)
    state.setdefault("positions", {})
    state.setdefault("trade_history", [])
    return state


def load_metadata() -> dict[str, dict[str, Any]]:
    raw = load_json_file(METADATA_FILE, {})
    if not isinstance(raw, dict):
        return {}

    metadata: dict[str, dict[str, Any]] = {}
    for key, value in raw.items():
        if not isinstance(value, dict):
            continue
        clean = clean_symbol(value.get("ticker", key))
        metadata[clean] = {
            "sector": value.get("sector") or "Unknown",
            "marketCap": safe_float(value.get("marketCap"), 0.0),
        }
    return metadata


def fetch_nifty50_universe() -> list[str]:
    loaded_symbols: list[str] = []

    try:
        table = pd.read_csv(NIFTY50_URL)
        loaded_symbols = table["Symbol"].dropna().astype(str).map(clean_symbol).tolist()
        if len(set(loaded_symbols)) >= 50:
            return sorted(set(loaded_symbols))
    except Exception:
        pass

    if MATRIX_FILE.exists():
        try:
            matrix_tickers = pd.read_csv(MATRIX_FILE, usecols=["Ticker"])["Ticker"]
            matrix_symbols = (
                matrix_tickers.dropna().astype(str).map(clean_symbol).unique().tolist()
            )
            loaded_symbols = sorted(set(loaded_symbols) | set(matrix_symbols))
        except Exception:
            pass

    symbols = sorted(set(loaded_symbols) | set(NIFTY50_FALLBACK_SYMBOLS))
    if len(symbols) < 50:
        raise RuntimeError(
            "Could not load a complete Nifty 50 universe from NSE, matrix, "
            "or hardcoded fallback."
        )

    print(f"Loaded Pool A scanner universe: {len(symbols)} symbols", flush=True)
    return symbols


def download_yfinance_long(symbols: list[str], period: str = LOOKBACK_PERIOD) -> pd.DataFrame:
    if not symbols:
        return pd.DataFrame()

    try:
        downloaded = yf.download(
            symbols,
            period=period,
            interval="1d",
            group_by="ticker",
            auto_adjust=False,
            progress=False,
            threads=True,
            timeout=20,
        )
    except Exception as exc:
        print(
            "WARN: yfinance batch download failed "
            f"symbols={len(symbols)} period={period} "
            f"error={type(exc).__name__}: {exc}",
            flush=True,
        )
        return pd.DataFrame()
    if downloaded.empty:
        print(
            f"WARN: yfinance returned empty data symbols={len(symbols)} period={period}",
            flush=True,
        )
        return pd.DataFrame()

    frames: list[pd.DataFrame] = []
    if isinstance(downloaded.columns, pd.MultiIndex):
        top_level = downloaded.columns.get_level_values(0)
        for symbol in symbols:
            if symbol not in top_level:
                continue
            ticker_frame = downloaded[symbol].copy()
            ticker_frame["YF_Symbol"] = symbol
            frames.append(ticker_frame)
    else:
        ticker_frame = downloaded.copy()
        ticker_frame["YF_Symbol"] = symbols[0]
        frames.append(ticker_frame)

    if not frames:
        print(
            f"WARN: yfinance returned no usable ticker frames symbols={len(symbols)}",
            flush=True,
        )
        return pd.DataFrame()

    data = pd.concat(frames)
    data = data.reset_index().rename(columns={"index": "Date"})
    data["Date"] = pd.to_datetime(data["Date"]).dt.tz_localize(None)
    data["Ticker"] = data["YF_Symbol"].map(clean_symbol)

    required = ["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]
    for column in required:
        if column not in data.columns:
            data[column] = np.nan
    return data[required].dropna(subset=["Date", "Ticker", "High", "Low", "Close"])


def rsi_wilder(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def build_macro_features() -> pd.DataFrame:
    macro_symbols = ["^INDIAVIX", "BZ=F", "INR=X", "^NSEI"]
    macro_raw = download_yfinance_long(macro_symbols, period=LOOKBACK_PERIOD)
    if macro_raw.empty:
        return pd.DataFrame()

    pivot = macro_raw.pivot(index="Date", columns="Ticker", values="Close").sort_index()
    macro = pd.DataFrame(index=pivot.index)
    macro["india_vix"] = pivot.get("^INDIAVIX", pd.Series(index=pivot.index, dtype=float))
    macro["brent_crude_pct"] = pivot.get("BZ=F", pd.Series(index=pivot.index, dtype=float)).pct_change()
    macro["usdinr_change"] = pivot.get("INR=X", pd.Series(index=pivot.index, dtype=float)).pct_change()
    nifty = pivot.get("^NSEI", pd.Series(index=pivot.index, dtype=float))
    macro["nifty_return_20d"] = nifty.pct_change(20)
    return macro.replace([np.inf, -np.inf], np.nan).ffill()


def engineer_single_ticker(group: pd.DataFrame, macro: pd.DataFrame) -> pd.DataFrame:
    group = group.sort_values("Date").copy()
    close = group["Close"]
    high = group["High"]
    low = group["Low"]
    volume = group["Volume"]

    group["RSI_14"] = rsi_wilder(close, 14)
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()
    group["MACD_Hist"] = macd - signal

    group["HV_20"] = close.pct_change().rolling(20, min_periods=20).std() * math.sqrt(252)
    sma20 = close.rolling(20, min_periods=20).mean()
    std20 = close.rolling(20, min_periods=20).std()
    group["BBW_20"] = ((sma20 + 2 * std20) - (sma20 - 2 * std20)) / sma20.replace(0, np.nan)

    sma200 = close.rolling(200, min_periods=200).mean()
    group["Dist_to_SMA200"] = (close - sma200) / sma200
    group["Dist_SMA_200"] = group["Dist_to_SMA200"] * 100.0
    group["volume_ratio_20d"] = volume / volume.rolling(20, min_periods=20).mean()
    group["price_to_52w_high"] = close / close.rolling(252, min_periods=60).max()

    close_delta = close.diff()
    obv_step = np.select([close_delta > 0, close_delta < 0], [volume, -volume], default=0)
    group["OBV"] = pd.Series(obv_step, index=group.index).cumsum()
    shifted_obv = group["OBV"].shift(5)
    group["OBV_ROC_5D"] = (
        (group["OBV"] - shifted_obv) / shifted_obv.abs().replace(0, np.nan)
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)

    previous_close = close.shift(1)
    true_range = pd.concat(
        [(high - low), (high - previous_close).abs(), (low - previous_close).abs()],
        axis=1,
    ).max(axis=1)
    group["ATR_14"] = true_range.rolling(14, min_periods=14).mean()

    group = group.set_index("Date")
    aligned_macro = macro.reindex(group.index, method="ffill") if not macro.empty else pd.DataFrame(index=group.index)
    for column in ["india_vix", "brent_crude_pct", "usdinr_change"]:
        group[column] = aligned_macro.get(column, pd.Series(0.0, index=group.index)).fillna(0.0)
    nifty_return = aligned_macro.get("nifty_return_20d", pd.Series(0.0, index=group.index)).fillna(0.0)
    group["sector_relative_strength"] = close.set_axis(group.index).pct_change(20).fillna(0.0) - nifty_return
    group["Sentiment_Score_Lag1"] = 0.0
    return group.reset_index()


def build_live_feature_matrix(symbols: list[str], metadata: dict[str, dict[str, Any]]) -> pd.DataFrame:
    yf_symbols = [to_yfinance_symbol(symbol) for symbol in symbols]
    prices = download_yfinance_long(yf_symbols, period=LOOKBACK_PERIOD)
    if prices.empty:
        raise RuntimeError("yfinance returned no live price data for the Nifty 50 universe.")

    macro = build_macro_features()
    engineered: list[pd.DataFrame] = []
    for raw_ticker, group in prices.groupby("Ticker", sort=True):
        ticker = clean_symbol(str(raw_ticker).replace(".NS", ""))

        if group.empty:
            print(f"WARN: Skipping {ticker}: no yfinance rows.", flush=True)
            continue
        if len(group) < 220:
            print(
                f"WARN: Skipping {ticker}: only {len(group)} rows; "
                "need at least 220 for live 200-SMA features.",
                flush=True,
            )
            continue

        try:
            ticker_features = engineer_single_ticker(group, macro)
            ticker_features["Ticker"] = ticker
            engineered.append(ticker_features)
        except Exception as exc:
            print(f"WARN: Skipping {ticker}: feature engineering failed: {exc}", flush=True)
            continue

    if not engineered:
        raise RuntimeError("No ticker had enough history to build 200-SMA live features.")

    matrix = pd.concat(engineered, ignore_index=True)
    matrix["Ticker_Base"] = matrix["Ticker"].astype(str).str.upper().str.replace(".NS", "", regex=False)
    matrix["Ticker"] = matrix["Ticker_Base"]
    matrix["Sector"] = matrix["Ticker_Base"].map(
        lambda ticker: metadata.get(ticker, {}).get("sector", "Unknown")
    )
    matrix["Market_Cap"] = matrix["Ticker_Base"].map(
        lambda ticker: metadata.get(ticker, {}).get("marketCap", 0.0)
    )
    matrix["Sector"] = matrix["Sector"].fillna("Unknown").astype(str)
    matrix["Log_Market_Cap"] = np.log(pd.to_numeric(matrix["Market_Cap"], errors="coerce").clip(lower=1.0))

    grouped_rsi = matrix.groupby(["Date", "Sector"], observed=True)["RSI_14"]
    sector_mean = grouped_rsi.transform("mean")
    sector_std = grouped_rsi.transform("std").replace(0, np.nan)
    matrix["Sector_Relative_RSI"] = ((matrix["RSI_14"] - sector_mean) / sector_std).fillna(0.0)

    latest_date = matrix["Date"].max()
    latest = matrix[matrix["Date"] == latest_date].copy()
    latest[NUMERIC_FEATURE_COLUMNS] = latest[NUMERIC_FEATURE_COLUMNS].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    latest["Sector"] = latest["Sector"].astype("category")
    return latest.sort_values("Ticker").reset_index(drop=True)


def load_model() -> XGBClassifier:
    if not MODEL_FILE.exists():
        raise FileNotFoundError(f"Missing trained model: {MODEL_FILE}")

    model = XGBClassifier(enable_categorical=True)
    model.load_model(MODEL_FILE)
    return model


def predict_probabilities(feature_matrix: pd.DataFrame) -> pd.DataFrame:
    model = load_model()
    prediction_frame = feature_matrix.copy()
    df = prediction_frame[FEATURE_COLUMNS]

    print("--- PIPELINE DEBUG ---", flush=True)
    print(f"Total rows before dropna: {len(df)}", flush=True)
    print("Null counts per column:", flush=True)
    print(df.isna().sum(), flush=True)
    print("----------------------", flush=True)

    prediction_frame["probability"] = model.predict_proba(df)[:, 1]
    return prediction_frame.sort_values("probability", ascending=False).reset_index(drop=True)


def diagnostic_payload(
    state: dict[str, Any],
    *,
    status: str,
    reason: str,
    warnings: list[str],
    exc: Exception | None = None,
) -> dict[str, Any]:
    today = datetime.now().strftime("%Y-%m-%d")
    open_positions = []
    for ticker, position in state.get("positions", {}).items():
        shares = int(safe_float(position.get("shares"), 0.0))
        entry_price = safe_float(position.get("entry_price"), 0.0)
        open_positions.append(
            {
                "ticker": clean_symbol(ticker),
                "shares": shares,
                "entry_date": position.get("entry_date"),
                "entry_price": round(entry_price, 2),
                "current_price": round(safe_float(position.get("current_price"), entry_price), 2),
                "diagnostic": "live market data unavailable; using state values only",
                "trade_allowed": False,
                "source": "DIAGNOSTIC_STATE_ONLY",
            }
        )

    payload = {
        "status": status,
        "trade_sheet_type": "DIAGNOSTIC_ONLY",
        "diagnostic_only": True,
        "trade_allowed": False,
        "paper_execution_allowed": False,
        "shadow_allowed": False,
        "contains_executable_orders": False,
        "requires_human_review": True,
        "order_intent": "NONE",
        "as_of_date": today,
        "date": today,
        "max_positions": MAX_OPEN_POSITIONS,
        "strategy": {
            "name": "Quant Sniper v8 Pool A AI",
            "horizon_days": HOLD_DAYS,
            "buy_threshold": BUY_THRESHOLD,
            "max_open_positions": MAX_OPEN_POSITIONS,
            "trade_risk_pct": TRADE_RISK_PCT,
            "stop_atr_multiplier": STOP_ATR_MULTIPLIER,
            "take_profit_atr_multiplier": TAKE_PROFIT_MULTIPLIER,
        },
        "portfolio_equity": round(
            safe_float(state.get("cash"), 0.0)
            + sum(
                safe_float(pos.get("shares"), 0.0)
                * safe_float(pos.get("current_price"), safe_float(pos.get("entry_price"), 0.0))
                for pos in state.get("positions", {}).values()
            ),
            2,
        ),
        "open_positions": open_positions,
        "exit_orders_for_tomorrow": [],
        "buy_orders_for_tomorrow": [],
        "top_signals": [],
        "warnings": warnings,
        "diagnostic_reason": reason,
        "exception_type": type(exc).__name__ if exc else None,
        "traceback": traceback.format_exc() if exc else None,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }
    safe_write_json(LATEST_SHEET_FILE, payload)
    return payload


def current_equity(state: dict[str, Any], latest_by_ticker: dict[str, dict[str, Any]]) -> float:
    cash = safe_float(state.get("cash"), 0.0)
    equity = cash
    for ticker, position in state.get("positions", {}).items():
        latest = latest_by_ticker.get(clean_symbol(ticker), {})
        mark = safe_float(latest.get("Close"), safe_float(position.get("entry_price"), 0.0))
        equity += safe_float(position.get("shares"), 0.0) * mark
    return equity


def evaluate_open_positions(
    state: dict[str, Any],
    latest_by_ticker: dict[str, dict[str, Any]],
    as_of_date: pd.Timestamp,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    open_positions: list[dict[str, Any]] = []
    exit_orders: list[dict[str, Any]] = []

    for raw_ticker, position in state.get("positions", {}).items():
        ticker = clean_symbol(raw_ticker)
        shares = int(safe_float(position.get("shares"), 0.0))
        entry_price = safe_float(position.get("entry_price"), 0.0)
        entry_date = pd.to_datetime(position.get("entry_date"), errors="coerce")
        latest = latest_by_ticker.get(ticker, {})
        current_price = safe_float(latest.get("Close"), entry_price)
        latest_high = safe_float(latest.get("High"), current_price)
        latest_low = safe_float(latest.get("Low"), current_price)
        atr = safe_float(
            position.get("ATR_14", position.get("atr_14", latest.get("ATR_14"))),
            safe_float(latest.get("ATR_14"), 0.0),
        )

        stop_loss = safe_float(position.get("stop_loss_price"), entry_price - STOP_ATR_MULTIPLIER * atr)
        take_profit = safe_float(position.get("take_profit_price"), entry_price + TAKE_PROFIT_MULTIPLIER * atr)
        days_held = 0 if pd.isna(entry_date) else max(0, int((as_of_date.normalize() - entry_date.normalize()).days))
        unrealized_pnl = (current_price - entry_price) * shares
        unrealized_pct = (current_price / entry_price - 1.0) if entry_price > 0 else 0.0

        open_row = {
            "ticker": ticker,
            "shares": shares,
            "entry_date": None if pd.isna(entry_date) else entry_date.strftime("%Y-%m-%d"),
            "days_held": days_held,
            "entry_price": round(entry_price, 2),
            "current_price": round(current_price, 2),
            "stop_loss_price": round(stop_loss, 2),
            "take_profit_price": round(take_profit, 2),
            "unrealized_pnl": round(unrealized_pnl, 2),
            "unrealized_pnl_pct": round(unrealized_pct, 4),
        }
        open_positions.append(open_row)

        exit_reason = None
        exit_price = None
        if atr > 0 and latest_low <= stop_loss:
            exit_reason = "STOP_LOSS"
            exit_price = stop_loss
        elif atr > 0 and latest_high >= take_profit:
            exit_reason = "TAKE_PROFIT"
            exit_price = take_profit
        elif days_held >= HOLD_DAYS:
            exit_reason = "TIME_EXIT"
            exit_price = current_price

        if exit_reason:
            gross_pnl = (exit_price - entry_price) * shares
            notional = entry_price * shares
            friction = notional * 0.004
            exit_orders.append(
                {
                    "ticker": ticker,
                    "action": "SELL",
                    "exit_reason": exit_reason,
                    "shares": shares,
                    "entry_price": round(entry_price, 2),
                    "suggested_exit_price": round(exit_price, 2),
                    "gross_pnl": round(gross_pnl, 2),
                    "estimated_friction": round(friction, 2),
                    "estimated_net_pnl": round(gross_pnl - friction, 2),
                }
            )

    return open_positions, exit_orders


def generate_buy_orders(
    predictions: pd.DataFrame,
    state: dict[str, Any],
    exit_orders: list[dict[str, Any]],
    portfolio_equity: float,
) -> list[dict[str, Any]]:
    open_tickers = {clean_symbol(ticker) for ticker in state.get("positions", {})}
    exiting_tickers = {order["ticker"] for order in exit_orders}
    projected_open_count = max(0, len(open_tickers - exiting_tickers))
    available_slots = max(0, MAX_OPEN_POSITIONS - projected_open_count)
    if available_slots == 0:
        return []

    candidates = predictions[
        (predictions["probability"] > BUY_THRESHOLD)
        & (~predictions["Ticker"].isin(open_tickers - exiting_tickers))
    ].sort_values("probability", ascending=False)

    buy_orders: list[dict[str, Any]] = []
    for _, row in candidates.head(available_slots).iterrows():
        entry_price = safe_float(row["Close"], 0.0)
        atr = safe_float(row["ATR_14"], 0.0)
        if entry_price <= 0 or atr <= 0:
            continue

        try:
            sizing = calculate_position_size(
                account_balance=portfolio_equity,
                risk_per_trade_pct=TRADE_RISK_PCT,
                entry_price=entry_price,
                atr_value=atr,
                atr_multiplier=STOP_ATR_MULTIPLIER,
                max_capital_per_trade_pct=TRADE_RISK_PCT,
            )
        except ValueError:
            continue

        shares = int(sizing["shares_to_buy"])
        if shares <= 0:
            continue

        take_profit = entry_price + (atr * TAKE_PROFIT_MULTIPLIER)
        buy_orders.append(
            {
                "ticker": row["Ticker"],
                "action": "BUY",
                "probability": round(safe_float(row["probability"]), 4),
                "shares": shares,
                "target_shares": shares,
                "current_price": round(entry_price, 2),
                "entry_reference_price": round(entry_price, 2),
                "position_value": round(shares * entry_price, 2),
                "target_allocation": round(shares * entry_price, 2),
                "atr_14": round(atr, 2),
                "stop_loss_price": round(safe_float(sizing["stop_loss_price"]), 2),
                "take_profit_price": round(take_profit, 2),
                "risk_pct": TRADE_RISK_PCT,
                "holding_period_days": HOLD_DAYS,
            }
        )

    return buy_orders


def run_daily_scanner() -> dict[str, Any]:
    state = load_pool_a_state()
    metadata = load_metadata()
    open_position_tickers = [
        to_yfinance_symbol(ticker) for ticker in state.get("positions", {}).keys()
    ]
    all_symbols = sorted(set(NIFTY_50_SYMBOLS + open_position_tickers))
    nifty50_clean_symbols = {clean_symbol(symbol) for symbol in NIFTY_50_SYMBOLS}

    print(
        f"Downloading {len(all_symbols)} symbols "
        f"({len(NIFTY_50_SYMBOLS)} Nifty 50 + {len(open_position_tickers)} open)",
        flush=True,
    )

    try:
        features = build_live_feature_matrix(all_symbols, metadata)
    except RuntimeError as exc:
        reason = str(exc)
        print(
            "WARN: Pool A live feature build unavailable; "
            f"writing diagnostic trade sheet instead. reason={reason}",
            flush=True,
        )
        return diagnostic_payload(
            state,
            status="WARN_EXTERNAL_DATA",
            reason=reason,
            warnings=[reason],
            exc=exc,
        )

    predictions = predict_probabilities(features)
    universe_predictions = predictions[
        predictions["Ticker"].isin(nifty50_clean_symbols)
    ].copy()
    if universe_predictions.empty:
        universe_predictions = predictions.copy()
    universe_predictions = universe_predictions.sort_values(
        "probability", ascending=False
    ).reset_index(drop=True)
    buy_predictions = universe_predictions.copy()
    print(f"Scoring {len(universe_predictions)} tickers", flush=True)
    top_signals = (
        universe_predictions.head(5)
        .assign(
            ticker=lambda frame: frame["Ticker"],
            current_price=lambda frame: frame["Close"].round(2),
            probability=lambda frame: frame["probability"].round(4),
        )[["ticker", "current_price", "probability"]]
        .to_dict(orient="records")
    )
    as_of_date = pd.to_datetime(features["Date"].max())
    latest_by_ticker = features.set_index("Ticker").to_dict(orient="index")

    open_positions, exit_orders = evaluate_open_positions(state, latest_by_ticker, as_of_date)
    equity = current_equity(state, latest_by_ticker)
    buy_orders = generate_buy_orders(buy_predictions, state, exit_orders, equity)

    payload = {
        "status": "PASS",
        "trade_sheet_type": "SCANNER_CANDIDATES_ONLY",
        "diagnostic_only": False,
        "trade_allowed": False,
        "paper_execution_allowed": False,
        "shadow_allowed": True,
        "contains_executable_orders": False,
        "requires_human_review": True,
        "order_intent": "RESEARCH_SCANNER_CANDIDATES",
        "as_of_date": as_of_date.strftime("%Y-%m-%d"),
        "date": as_of_date.strftime("%Y-%m-%d"),
        "max_positions": MAX_OPEN_POSITIONS,
        "strategy": {
            "name": "Quant Sniper v8 Pool A AI",
            "horizon_days": HOLD_DAYS,
            "buy_threshold": BUY_THRESHOLD,
            "max_open_positions": MAX_OPEN_POSITIONS,
            "trade_risk_pct": TRADE_RISK_PCT,
            "stop_atr_multiplier": STOP_ATR_MULTIPLIER,
            "take_profit_atr_multiplier": TAKE_PROFIT_MULTIPLIER,
        },
        "portfolio_equity": round(equity, 2),
        "open_positions": open_positions,
        "exit_orders_for_tomorrow": exit_orders,
        "buy_orders_for_tomorrow": buy_orders,
        "top_signals": top_signals,
        "warnings": [],
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }

    try:
        safe_write_json(LATEST_SHEET_FILE, payload)
    except OSError:
        pass

    return payload


@pool_a_ai_bp.route("/api/pool_a/daily_scanner", methods=["GET", "POST"])
def pool_a_daily_scanner():
    try:
        return jsonify(run_daily_scanner())
    except Exception as exc:
        return jsonify({"error": str(exc), "generated_at": datetime.now().isoformat(timespec="seconds")}), 500


def create_app() -> Flask:
    app = Flask(__name__)
    if CORS is not None:
        CORS(app)
    app.register_blueprint(pool_a_ai_bp)
    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5000, debug=False)
