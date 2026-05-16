"""
Production-faithful Pool B historical simulator.

Research-only script. It mirrors the current Pool B scanner mechanics as
closely as possible without importing broker/execution modules or mutating
production JSON state.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from runtime_utils import configure_utf8, safe_load_json
except Exception:  # pragma: no cover - fallback for isolated research runs
    def configure_utf8() -> None:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass

    def safe_load_json(path: str | Path, default: Any, **_: Any) -> Any:
        try:
            return json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception:
            return default


configure_utf8()

APPROVED_UNIVERSE_FILE = ROOT_DIR / "approved_universe.json"
RAW_CACHE_FILE = ROOT_DIR / "archive" / "raw_nifty500_cache.csv"
MASTER_PARQUET_FILE = ROOT_DIR / "archive" / "nifty50_master_history.parquet"
FULL_SYSTEM_CURVE_FILE = ROOT_DIR / "reports" / "full_system_replay" / "full_system_equity_curve.csv"
ASSUMPTION_REPLAY_SUMMARY = ROOT_DIR / "reports" / "pool_b_replay" / "pool_b_replay_summary.csv"

OUT_DIR = ROOT_DIR / "reports" / "pool_b_production_replay"
EQUITY_CSV = OUT_DIR / "pool_b_production_equity_curve.csv"
TRADES_CSV = OUT_DIR / "pool_b_production_trades.csv"
POSITIONS_CSV = OUT_DIR / "pool_b_production_positions.csv"
YEARLY_CSV = OUT_DIR / "pool_b_production_yearly_returns.csv"
SUMMARY_CSV = OUT_DIR / "pool_b_production_summary.csv"
REPORT_MD = OUT_DIR / "pool_b_production_replay_report.md"

# Mirrored from pool_b_scanner.py. Do not import the scanner; it is an
# execution script with optional broker/alert sidecars.
POOL_B_CAPITAL = 500_000.0
EMERGENCY_VAULT = 50_000.0
STANDARD_CAPITAL = 450_000.0
MAX_POSITIONS = 8
SLOT_BUDGET = STANDARD_CAPITAL / MAX_POSITIONS
MIN_TRADE_VALUE = 5_000.0

STOP_LOSS_PCT = 0.28
SMA_PERIOD = 200
EXIT_DAYS_ABOVE = 2
SMA_T1 = 0.95
SMA_T2 = 0.90
SMA_T3 = 0.85
RSI_T2 = 40
RSI_T3 = 35
T1_FRAC = 0.50
T2_FRAC = 0.50

ATR_PERIOD = 14
ATR_MULTIPLIER = 3.0

VALID_EXIT_VARIANTS = {"A_BASELINE", "B_RECOVERY_TREND", "C_HYBRID_PARTIAL"}


@dataclass(frozen=True)
class PriceBundle:
    prices: dict[str, pd.DataFrame]
    skipped_symbols: list[str]
    source_note: str


def _base_symbol(ticker: str) -> str:
    value = str(ticker).strip().upper()
    for suffix in (".NS", ".BO"):
        if value.endswith(suffix):
            return value[: -len(suffix)]
    return value


def _ticker_from_base(symbol: str) -> str:
    symbol = str(symbol).strip().upper()
    if symbol.endswith((".NS", ".BO")):
        return symbol
    return f"{symbol}.NS"


def _is_valid_symbol(ticker: str) -> tuple[bool, str]:
    base = _base_symbol(ticker)
    if not base:
        return False, "blank symbol"
    if base.startswith("DUMMY"):
        return False, "dummy placeholder"
    if ticker.endswith(".BO"):
        return False, "BSE ticker excluded from NSE Pool B replay"
    if any(ch.isspace() for ch in ticker):
        return False, "contains whitespace"
    return True, ""


def load_universe(max_symbols: int | None) -> tuple[list[str], list[str]]:
    raw = safe_load_json(APPROVED_UNIVERSE_FILE, [], create_if_missing=False, backup_corrupt=False)
    warnings: list[str] = []
    symbols: list[str] = []
    seen: set[str] = set()
    if not isinstance(raw, list):
        return [], ["approved_universe.json was not a JSON list"]

    for entry in raw:
        ticker = _ticker_from_base(str(entry))
        valid, reason = _is_valid_symbol(ticker)
        if not valid:
            warnings.append(f"{ticker}: {reason}")
            continue
        if ticker in seen:
            continue
        symbols.append(ticker)
        seen.add(ticker)
        if max_symbols and len(symbols) >= max_symbols:
            break
    return symbols, warnings


def _standardize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    out = out.dropna(subset=["Date"])
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=["Open", "High", "Low", "Close"])
    out = out.sort_values("Date").drop_duplicates("Date", keep="last")
    out = out.set_index("Date")
    return out[["Open", "High", "Low", "Close", "Volume"]]


def _calc_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    up = delta.clip(lower=0)
    down = -delta.clip(upper=0)
    ema_up = up.ewm(com=period - 1, adjust=False).mean()
    ema_down = down.ewm(com=period - 1, adjust=False).mean()
    rs = ema_up / ema_down.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    out = df.sort_index().copy()
    out["SMA200"] = out["Close"].rolling(SMA_PERIOD).mean()
    prev_close = out["Close"].shift(1)
    tr = pd.concat(
        [
            out["High"] - out["Low"],
            (out["High"] - prev_close).abs(),
            (out["Low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    out["ATR14"] = tr.rolling(ATR_PERIOD).mean()
    out["RSI14"] = _calc_rsi(out["Close"])
    out["dist_to_sma200_pct"] = (out["Close"] - out["SMA200"]) / out["SMA200"] * 100.0
    return out.dropna(subset=["SMA200", "ATR14", "RSI14"])


def _load_raw_cache() -> pd.DataFrame:
    if not RAW_CACHE_FILE.exists():
        return pd.DataFrame()
    cols = ["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]
    return pd.read_csv(RAW_CACHE_FILE, usecols=cols)


def _load_master_parquet() -> pd.DataFrame:
    if not MASTER_PARQUET_FILE.exists():
        return pd.DataFrame()
    try:
        df = pd.read_parquet(MASTER_PARQUET_FILE)
    except Exception:
        return pd.DataFrame()
    needed = ["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]
    if not set(needed).issubset(df.columns):
        return pd.DataFrame()
    return df[needed]


def load_price_bundle(universe: list[str], start_year: int, end_year: int, price_source: str) -> PriceBundle:
    skipped: list[str] = []
    source_note_parts: list[str] = []
    raw = pd.DataFrame()
    if price_source in {"auto", "local"}:
        raw = _load_raw_cache()
        if raw.empty:
            raw = _load_master_parquet()
        if not raw.empty:
            source_note_parts.append("local archive OHLCV")

    by_base: dict[str, pd.DataFrame] = {}
    if not raw.empty:
        raw["Ticker"] = raw["Ticker"].astype(str).str.upper().str.replace(".NS", "", regex=False)
        warmup_start = pd.Timestamp(start_year - 2, 1, 1)
        end_date = pd.Timestamp(end_year, 12, 31)
        raw["Date"] = pd.to_datetime(raw["Date"], errors="coerce")
        raw = raw[(raw["Date"] >= warmup_start) & (raw["Date"] <= end_date)].copy()
        for base, grp in raw.groupby("Ticker", sort=False):
            by_base[str(base).upper()] = grp

    prices: dict[str, pd.DataFrame] = {}
    for ticker in universe:
        base = _base_symbol(ticker)
        frame = pd.DataFrame()
        if base in by_base:
            frame = _standardize_ohlcv(by_base[base])
        elif price_source in {"auto", "yfinance"}:
            frame = _download_yfinance_symbol(ticker, start_year, end_year)
        if frame.empty:
            skipped.append(f"{ticker}: no OHLCV data")
            continue
        enriched = add_indicators(frame)
        if enriched.empty:
            skipped.append(f"{ticker}: insufficient rows after SMA/ATR/RSI")
            continue
        prices[ticker] = enriched

    if not source_note_parts and price_source == "yfinance":
        source_note_parts.append("yfinance OHLCV")
    if not source_note_parts:
        source_note_parts.append("mixed/fallback OHLCV")
    return PriceBundle(prices=prices, skipped_symbols=skipped, source_note=", ".join(source_note_parts))


def _download_yfinance_symbol(ticker: str, start_year: int, end_year: int) -> pd.DataFrame:
    try:
        import yfinance as yf
    except Exception:
        return pd.DataFrame()
    try:
        start = f"{start_year - 2}-01-01"
        end = f"{end_year + 1}-01-10"
        df = yf.download(ticker, start=start, end=end, auto_adjust=True, progress=False, threads=False)
    except Exception:
        return pd.DataFrame()
    if df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except Exception:
            df.columns = df.columns.droplevel(-1)
    df = df.reset_index()
    if "Date" not in df.columns:
        return pd.DataFrame()
    needed = ["Date", "Open", "High", "Low", "Close", "Volume"]
    if not set(needed).issubset(df.columns):
        return pd.DataFrame()
    return _standardize_ohlcv(df[needed])


def load_nifty_regime(start_year: int, end_year: int) -> tuple[pd.DataFrame, str]:
    df = _download_yfinance_symbol("^NSEI", start_year, end_year)
    source = "yfinance ^NSEI"
    if df.empty and FULL_SYSTEM_CURVE_FILE.exists():
        curve = pd.read_csv(FULL_SYSTEM_CURVE_FILE)
        if {"Date", "NIFTY_BUY_HOLD"}.issubset(curve.columns):
            df = pd.DataFrame(
                {
                    "Date": pd.to_datetime(curve["Date"], errors="coerce"),
                    "Open": pd.to_numeric(curve["NIFTY_BUY_HOLD"], errors="coerce"),
                    "High": pd.to_numeric(curve["NIFTY_BUY_HOLD"], errors="coerce"),
                    "Low": pd.to_numeric(curve["NIFTY_BUY_HOLD"], errors="coerce"),
                    "Close": pd.to_numeric(curve["NIFTY_BUY_HOLD"], errors="coerce"),
                    "Volume": 0.0,
                }
            )
            df = _standardize_ohlcv(df)
            source = "full_system_replay normalized NIFTY proxy"
    if df.empty:
        return pd.DataFrame(), "missing"
    out = df.sort_index().copy()
    out["SMA200"] = out["Close"].rolling(SMA_PERIOD).mean()
    out["is_bear"] = out["Close"] < out["SMA200"]
    out["nifty_gap_pct"] = (out["Close"] - out["SMA200"]) / out["SMA200"] * 100.0
    return out, source


def check_tranche_conditions(close: float, sma200: float, rsi: float) -> set[int]:
    triggered: set[int] = set()
    if close <= sma200 * SMA_T1:
        triggered.add(1)
    if close <= sma200 * SMA_T2 and rsi < RSI_T2:
        triggered.add(2)
    if close <= sma200 * SMA_T3 and rsi < RSI_T3:
        triggered.add(3)
    return triggered


def candidate_sort_key(candidate: dict[str, Any]) -> tuple[Any, ...]:
    tranche = int(candidate.get("target_tranche", 0))
    dist = float(candidate.get("dist_to_sma200_pct", 0.0))
    depth = max(-dist, 0.0)
    rsi = float(candidate.get("rsi", 100.0))
    symbol = str(candidate.get("ticker", "")).upper()
    return (-tranche, -depth, rsi, symbol)


def fresh_portfolio(initial_capital: float) -> dict[str, Any]:
    return {
        "cash": float(initial_capital),
        "vault_balance": EMERGENCY_VAULT,
        "positions": {},
        "trade_history": [],
        "closed_positions": [],
        "realized_pnl": 0.0,
    }


def slot_t1_cash() -> float:
    return SLOT_BUDGET * T1_FRAC


def slot_t2_cash(portfolio: dict[str, Any], ticker: str) -> float:
    t1_spent = 0.0
    for trade in portfolio["trade_history"]:
        if trade.get("ticker") == ticker and trade.get("action") == "BUY" and int(trade.get("tranche", 0)) == 1:
            t1_spent += float(trade.get("cost_incl_comm", 0.0))
    return max(SLOT_BUDGET - t1_spent, 0.0)


def vault_t3_cash(portfolio: dict[str, Any]) -> float:
    vault_balance = float(portfolio.get("vault_balance", 0.0))
    if vault_balance <= 0:
        return 0.0
    return min(vault_balance, 25_000.0)


def _cost_rate(cost_bps: float) -> float:
    return cost_bps / 10_000.0


def estimate_tranche_fill(close: float, std_cash: float, vault_cash: float, cost_bps: float, slippage_bps: float) -> dict[str, float]:
    alloc_cash = std_cash + vault_cash
    margin_price = close * 1.02
    shares = int(alloc_cash / margin_price) if margin_price > 0 else 0
    fill_price = close * (1.0 + slippage_bps / 10_000.0)
    trade_value = shares * fill_price
    actual_cost = trade_value * (1.0 + _cost_rate(cost_bps))
    if vault_cash > 0:
        std_cost_capacity = min(actual_cost, std_cash * (1.0 + _cost_rate(cost_bps)))
        vault_used = max(actual_cost - std_cost_capacity, 0.0)
    else:
        vault_used = 0.0
    min_value = max(MIN_TRADE_VALUE, close)
    return {
        "shares": float(shares),
        "fill_price": fill_price,
        "trade_value": trade_value,
        "actual_cost": actual_cost,
        "vault_used": vault_used,
        "min_value": min_value,
    }


def validate_buy(
    portfolio: dict[str, Any],
    ticker: str,
    tranche_num: int,
    close: float,
    cost_bps: float,
    slippage_bps: float,
) -> tuple[bool, str, float, float, dict[str, float]]:
    pos = portfolio["positions"].get(ticker)
    is_open = bool(pos and pos.get("total_shares", 0) > 0)
    if tranche_num > 1 and not is_open:
        return False, "Ticker not open for T2/T3", 0.0, 0.0, {}
    if tranche_num == 2 and not pos.get("t1"):
        return False, "T1 missing for T2", 0.0, 0.0, {}
    if tranche_num == 3 and not pos.get("t2"):
        return False, "T2 missing for T3", 0.0, 0.0, {}
    if tranche_num > 1 and pos.get(f"t{tranche_num}"):
        return False, f"T{tranche_num} already executed", 0.0, 0.0, {}

    std_cash = 0.0
    vault_cash = 0.0
    margin_price = close * 1.02
    if tranche_num == 1:
        std_cash = slot_t1_cash()
    elif tranche_num == 2:
        std_cash = slot_t2_cash(portfolio, ticker)
        if std_cash < margin_price:
            vault_needed = margin_price - std_cash
            vault_cash = min(vault_needed, float(portfolio.get("vault_balance", 0.0)))
    elif tranche_num == 3:
        vault_cash = vault_t3_cash(portfolio)
    else:
        return False, "Unknown tranche", 0.0, 0.0, {}

    alloc_cash = std_cash + vault_cash
    if alloc_cash <= 0:
        return False, "Insufficient tranche budget", 0.0, 0.0, {}

    max_ticker_alloc = SLOT_BUDGET + 25_000.0
    current_cost = float(pos.get("total_cost", 0.0)) if pos else 0.0
    if current_cost + alloc_cash > max_ticker_alloc:
        excess = (current_cost + alloc_cash) - max_ticker_alloc
        if tranche_num > 1:
            vault_cash = max(0.0, vault_cash - excess)
        alloc_cash = std_cash + vault_cash
        if alloc_cash <= 0:
            return False, "Max ticker allocation cap reached", 0.0, 0.0, {}

    if portfolio["cash"] < alloc_cash * (1.0 + _cost_rate(cost_bps)):
        return False, "Insufficient cash", 0.0, 0.0, {}

    fill = estimate_tranche_fill(close, std_cash, vault_cash, cost_bps, slippage_bps)
    if int(fill["shares"]) < 1 or fill["trade_value"] < fill["min_value"]:
        return (
            False,
            f"trade value {fill['trade_value']:.2f} below minimum meaningful value {fill['min_value']:.2f}",
            0.0,
            0.0,
            fill,
        )
    if portfolio["cash"] < fill["actual_cost"]:
        return False, "Insufficient cash for final fill", 0.0, 0.0, fill
    if vault_cash > 0 and fill["vault_used"] > portfolio.get("vault_balance", 0.0) + 1e-9:
        return False, "Insufficient vault for final fill", 0.0, 0.0, fill
    return True, "", std_cash, vault_cash, fill


def buy_tranche(
    portfolio: dict[str, Any],
    candidate: dict[str, Any],
    date: pd.Timestamp,
    cost_bps: float,
    slippage_bps: float,
) -> bool:
    ticker = candidate["ticker"]
    tranche_num = int(candidate["target_tranche"])
    close = float(candidate["close"])
    valid, reason, std_cash, vault_cash, fill = validate_buy(portfolio, ticker, tranche_num, close, cost_bps, slippage_bps)
    if not valid:
        portfolio["trade_history"].append(
            {
                "date": date.date().isoformat(),
                "action": "SKIP",
                "ticker": ticker,
                "tranche": tranche_num,
                "reason": reason,
            }
        )
        return False

    shares = int(fill["shares"])
    fill_price = float(fill["fill_price"])
    trade_value = float(fill["trade_value"])
    actual_cost = float(fill["actual_cost"])
    vault_used = float(fill["vault_used"])

    portfolio["cash"] -= actual_cost
    if vault_cash > 0:
        portfolio["vault_balance"] = max(float(portfolio.get("vault_balance", EMERGENCY_VAULT)) - vault_used, 0.0)

    pos = portfolio["positions"].setdefault(
        ticker,
        {
            "ticker": ticker,
            "name": _base_symbol(ticker),
            "total_shares": 0,
            "avg_entry": 0.0,
            "total_cost": 0.0,
            "t1": False,
            "t2": False,
            "t3": False,
            "shares_t1": 0,
            "shares_t2": 0,
            "shares_t3": 0,
            "entry_date": date.date().isoformat(),
            "days_above_sma": 0,
            "vault_amount_used": 0.0,
            "tranches": [],
            "last_close": close,
        },
    )

    prev_cost = float(pos["total_cost"])
    new_cost = trade_value
    total_shares = int(pos["total_shares"]) + shares
    pos["avg_entry"] = (prev_cost + new_cost) / total_shares if total_shares > 0 else fill_price
    pos["total_shares"] = total_shares
    pos["total_cost"] = prev_cost + new_cost
    pos[f"t{tranche_num}"] = True
    pos[f"shares_t{tranche_num}"] = int(pos.get(f"shares_t{tranche_num}", 0)) + shares
    pos["last_close"] = close
    if vault_used > 0:
        pos["vault_amount_used"] = float(pos.get("vault_amount_used", 0.0)) + vault_used
    pos["tranches"].append(
        {
            "tranche": tranche_num,
            "date": date.date().isoformat(),
            "shares": shares,
            "price": round(fill_price, 4),
            "trade_value": round(trade_value, 2),
            "cost_incl_comm": round(actual_cost, 2),
            "vault_used": round(vault_used, 2),
        }
    )

    portfolio["trade_history"].append(
        {
            "date": date.date().isoformat(),
            "action": "BUY",
            "ticker": ticker,
            "tranche": tranche_num,
            "shares": shares,
            "entry_price": round(fill_price, 4),
            "signal_close": round(close, 4),
            "avg_entry": round(pos["avg_entry"], 4),
            "sma200": round(float(candidate["sma200"]), 4),
            "rsi": round(float(candidate["rsi"]), 4),
            "dist_sma_pct": round(float(candidate["dist_to_sma200_pct"]), 4),
            "trade_value": round(trade_value, 2),
            "cost_incl_comm": round(actual_cost, 2),
            "vault_used": round(vault_used, 2),
            "capital_source": "STANDARD + VAULT" if vault_used > 0 and std_cash > 0 else ("VAULT" if vault_used > 0 else "STANDARD"),
        }
    )
    return True


def sell_position(
    portfolio: dict[str, Any],
    ticker: str,
    date: pd.Timestamp,
    close: float,
    reason: str,
    cost_bps: float,
    slippage_bps: float,
) -> bool:
    pos = portfolio["positions"].get(ticker)
    if not pos or int(pos.get("total_shares", 0)) <= 0:
        return False
    shares = int(pos["total_shares"])
    avg_entry = float(pos["avg_entry"])
    sell_price = close * (1.0 - slippage_bps / 10_000.0)
    proceeds = shares * sell_price * (1.0 - _cost_rate(cost_bps))
    pnl = proceeds - float(pos["total_cost"])
    pnl_pct = pnl / float(pos["total_cost"]) * 100.0 if float(pos["total_cost"]) > 0 else 0.0
    portfolio["cash"] += proceeds
    portfolio["realized_pnl"] += pnl

    vault_used = float(pos.get("vault_amount_used", 0.0))
    vault_recharged = 0.0
    if vault_used > 0 and pnl >= 0:
        prev = float(portfolio.get("vault_balance", EMERGENCY_VAULT))
        portfolio["vault_balance"] = min(prev + vault_used, EMERGENCY_VAULT)
        vault_recharged = portfolio["vault_balance"] - prev

    row = {
        "date": date.date().isoformat(),
        "action": "SELL",
        "ticker": ticker,
        "shares": shares,
        "exit_price": round(sell_price, 4),
        "signal_close": round(close, 4),
        "avg_entry": round(avg_entry, 4),
        "proceeds": round(proceeds, 2),
        "pnl": round(pnl, 2),
        "pnl_pct": round(pnl_pct, 4),
        "reason": reason,
        "vault_recharged": round(vault_recharged, 2),
    }
    portfolio["trade_history"].append(row)
    portfolio["closed_positions"].append(position_summary(pos, date, sell_price, proceeds, pnl, pnl_pct, reason, "CLOSED"))
    del portfolio["positions"][ticker]
    return True


def partial_sell_position(
    portfolio: dict[str, Any],
    ticker: str,
    date: pd.Timestamp,
    close: float,
    sell_shares: int,
    reason: str,
    cost_bps: float,
    slippage_bps: float,
) -> bool:
    pos = portfolio["positions"].get(ticker)
    if not pos or int(pos.get("total_shares", 0)) <= 0 or sell_shares <= 0:
        return False
    total_shares = int(pos["total_shares"])
    sell_shares = min(sell_shares, total_shares)
    avg_entry = float(pos["avg_entry"])
    sell_price = close * (1.0 - slippage_bps / 10_000.0)
    sold_cost = avg_entry * sell_shares
    proceeds = sell_shares * sell_price * (1.0 - _cost_rate(cost_bps))
    pnl = proceeds - sold_cost
    pnl_pct = pnl / sold_cost * 100.0 if sold_cost > 0 else 0.0
    portfolio["cash"] += proceeds
    portfolio["realized_pnl"] += pnl
    pos["total_shares"] = total_shares - sell_shares
    pos["total_cost"] = max(float(pos["total_cost"]) - sold_cost, 0.0)
    pos["partial_exit_done"] = True
    portfolio["trade_history"].append(
        {
            "date": date.date().isoformat(),
            "action": "PARTIAL_SELL",
            "ticker": ticker,
            "shares": sell_shares,
            "exit_price": round(sell_price, 4),
            "signal_close": round(close, 4),
            "avg_entry": round(avg_entry, 4),
            "proceeds": round(proceeds, 2),
            "pnl": round(pnl, 2),
            "pnl_pct": round(pnl_pct, 4),
            "reason": reason,
            "remaining_shares": int(pos["total_shares"]),
        }
    )
    return True


def position_summary(
    pos: dict[str, Any],
    exit_date: pd.Timestamp | None,
    exit_price: float | None,
    proceeds: float,
    pnl: float,
    pnl_pct: float,
    reason: str,
    status: str,
) -> dict[str, Any]:
    entry = pd.Timestamp(pos.get("entry_date"))
    exit_dt = exit_date if exit_date is not None else pd.NaT
    holding_days = int((exit_dt.normalize() - entry.normalize()).days) if pd.notna(exit_dt) else ""
    return {
        "ticker": pos.get("ticker"),
        "status": status,
        "entry_date": pos.get("entry_date"),
        "exit_date": exit_date.date().isoformat() if exit_date is not None else "",
        "holding_days": holding_days,
        "shares": int(pos.get("total_shares", 0)),
        "avg_entry": round(float(pos.get("avg_entry", 0.0)), 4),
        "exit_price": round(float(exit_price), 4) if exit_price is not None else "",
        "total_cost": round(float(pos.get("total_cost", 0.0)), 2),
        "proceeds": round(proceeds, 2),
        "pnl": round(pnl, 2),
        "pnl_pct": round(pnl_pct, 4),
        "exit_reason": reason,
        "t1": bool(pos.get("t1")),
        "t2": bool(pos.get("t2")),
        "t3": bool(pos.get("t3")),
        "vault_amount_used": round(float(pos.get("vault_amount_used", 0.0)), 2),
        "recovered_above_sma": bool(pos.get("recovered_above_sma", False)),
        "partial_exit_done": bool(pos.get("partial_exit_done", False)),
        "tranche_count": len(pos.get("tranches", [])),
    }


def evaluate_exit(
    portfolio: dict[str, Any],
    ticker: str,
    row: pd.Series,
    date: pd.Timestamp,
    exit_variant: str,
    cost_bps: float,
    slippage_bps: float,
) -> tuple[bool, str]:
    pos = portfolio["positions"].get(ticker)
    if not pos:
        return False, ""
    close = float(row["Close"])
    sma200 = float(row["SMA200"])
    atr = float(row["ATR14"])
    pos["last_close"] = close
    avg_entry = float(pos["avg_entry"])
    loss_pct = (close - avg_entry) / avg_entry if avg_entry > 0 else 0.0
    if loss_pct <= -STOP_LOSS_PCT:
        reason = f"STOP_LOSS {loss_pct * 100.0:.1f}%"
        sell_position(portfolio, ticker, date, close, reason, cost_bps, slippage_bps)
        return True, reason

    if exit_variant == "A_BASELINE":
        if close > sma200:
            pos["days_above_sma"] = int(pos.get("days_above_sma", 0)) + 1
        else:
            pos["days_above_sma"] = 0
        if int(pos.get("days_above_sma", 0)) >= EXIT_DAYS_ABOVE:
            reason = "SMA200_MEAN_REVERSION"
            sell_position(portfolio, ticker, date, close, reason, cost_bps, slippage_bps)
            return True, reason
        return False, ""

    recovered = bool(pos.get("recovered_above_sma", False))
    if not recovered:
        if close > sma200:
            if exit_variant == "C_HYBRID_PARTIAL":
                total_shares = int(pos.get("total_shares", 0))
                sell_qty = total_shares // 2
                if sell_qty >= 1 and total_shares >= 2:
                    partial_sell_position(
                        portfolio,
                        ticker,
                        date,
                        close,
                        sell_qty,
                        "HYBRID_PARTIAL_50PCT_RECOVERY",
                        cost_bps,
                        slippage_bps,
                    )
            pos["recovered_above_sma"] = True
            pos["recovery_date"] = date.date().isoformat()
            pos["highest_close_since_recovery"] = close
            pos["exit_mode"] = exit_variant
        return False, ""

    prev_high = float(pos.get("highest_close_since_recovery", close))
    if close > prev_high:
        prev_high = close
        pos["highest_close_since_recovery"] = prev_high
    trailing_stop = prev_high - ATR_MULTIPLIER * atr
    pos["trailing_stop"] = round(trailing_stop, 4)

    if close < sma200:
        reason = "SMA200_BREAKDOWN_AFTER_RECOVERY"
        sell_position(portfolio, ticker, date, close, reason, cost_bps, slippage_bps)
        return True, reason
    if close <= trailing_stop:
        reason = f"ATR_TRAILING_STOP {trailing_stop:.2f}"
        sell_position(portfolio, ticker, date, close, reason, cost_bps, slippage_bps)
        return True, reason
    return False, ""


def open_position_count(portfolio: dict[str, Any]) -> int:
    return sum(1 for pos in portfolio["positions"].values() if int(pos.get("total_shares", 0)) > 0)


def collect_candidates(portfolio: dict[str, Any], price_data: dict[str, pd.DataFrame], date: pd.Timestamp) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for ticker, df in price_data.items():
        if date not in df.index:
            continue
        row = df.loc[date]
        close = float(row["Close"])
        sma200 = float(row["SMA200"])
        rsi = float(row["RSI14"])
        if not math.isfinite(close) or not math.isfinite(sma200) or close >= sma200:
            continue
        triggered = check_tranche_conditions(close, sma200, rsi)
        if not triggered:
            continue
        pos = portfolio["positions"].get(ticker)
        needs_t1 = 1 in triggered and not (pos and pos.get("t1"))
        needs_t2 = 2 in triggered and (pos and pos.get("t1") and not pos.get("t2"))
        needs_t3 = 3 in triggered and (pos and pos.get("t2") and not pos.get("t3"))
        target = 3 if needs_t3 else (2 if needs_t2 else (1 if needs_t1 else None))
        if target is None:
            continue
        candidates.append(
            {
                "ticker": ticker,
                "target_tranche": target,
                "close": close,
                "sma200": sma200,
                "rsi": rsi,
                "dist_to_sma200_pct": float(row["dist_to_sma200_pct"]),
            }
        )
    return sorted(candidates, key=candidate_sort_key)


def mark_to_market(portfolio: dict[str, Any], price_data: dict[str, pd.DataFrame], date: pd.Timestamp) -> tuple[float, float, float]:
    invested = 0.0
    unrealized = 0.0
    for ticker, pos in portfolio["positions"].items():
        df = price_data.get(ticker)
        if df is not None and date in df.index:
            close = float(df.loc[date, "Close"])
            pos["last_close"] = close
        else:
            close = float(pos.get("last_close", pos.get("avg_entry", 0.0)))
        shares = int(pos.get("total_shares", 0))
        market_value = shares * close
        invested += market_value
        unrealized += market_value - float(pos.get("total_cost", 0.0))
    total_equity = float(portfolio["cash"]) + invested
    return invested, unrealized, total_equity


def build_trading_dates(price_data: dict[str, pd.DataFrame], start_year: int, end_year: int) -> list[pd.Timestamp]:
    start = pd.Timestamp(start_year, 1, 1)
    end = pd.Timestamp(end_year, 12, 31)
    dates: set[pd.Timestamp] = set()
    for df in price_data.values():
        idx = df[(df.index >= start) & (df.index <= end)].index
        dates.update(pd.Timestamp(d).normalize() for d in idx)
    return sorted(dates)


def run_simulation(args: argparse.Namespace) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, list[str]]:
    universe, universe_warnings = load_universe(args.max_symbols)
    price_bundle = load_price_bundle(universe, args.start_year, args.end_year, args.price_source)
    nifty, nifty_source = load_nifty_regime(args.start_year, args.end_year)
    warnings = universe_warnings + price_bundle.skipped_symbols

    if not price_bundle.prices:
        raise RuntimeError("No usable Pool B price data found.")
    if nifty.empty:
        warnings.append("NIFTY regime unavailable; entries blocked because activation cannot be verified.")

    dates = build_trading_dates(price_bundle.prices, args.start_year, args.end_year)
    portfolio = fresh_portfolio(args.initial_capital)
    equity_rows: list[dict[str, Any]] = []
    daily_candidate_counts: list[int] = []
    daily_buy_counts: list[int] = []
    daily_sell_counts: list[int] = []
    daily_partial_counts: list[int] = []

    for date in dates:
        exits_today = 0
        partials_before = sum(1 for t in portfolio["trade_history"] if t.get("action") == "PARTIAL_SELL")
        for ticker in list(portfolio["positions"].keys()):
            df = price_bundle.prices.get(ticker)
            if df is None or date not in df.index:
                continue
            exited, _ = evaluate_exit(
                portfolio,
                ticker,
                df.loc[date],
                date,
                args.exit_variant,
                args.transaction_cost_bps,
                args.slippage_bps,
            )
            if exited:
                exits_today += 1
        partials_after = sum(1 for t in portfolio["trade_history"] if t.get("action") == "PARTIAL_SELL")
        partials_today = partials_after - partials_before

        is_bear = False
        nifty_close = np.nan
        nifty_sma = np.nan
        nifty_gap = np.nan
        if not nifty.empty:
            nifty_row = nifty.reindex(nifty.index.union([date])).sort_index().ffill().loc[date]
            is_bear = bool(nifty_row.get("is_bear", False)) if pd.notna(nifty_row.get("SMA200", np.nan)) else False
            nifty_close = float(nifty_row.get("Close", np.nan))
            nifty_sma = float(nifty_row.get("SMA200", np.nan))
            nifty_gap = float(nifty_row.get("nifty_gap_pct", np.nan))

        candidates = collect_candidates(portfolio, price_bundle.prices, date) if is_bear else []
        buys_today = 0
        skipped_slot = 0
        for candidate in candidates:
            ticker = candidate["ticker"]
            tranche = int(candidate["target_tranche"])
            pos = portfolio["positions"].get(ticker)
            is_new = not (pos and int(pos.get("total_shares", 0)) > 0)
            if tranche == 1 and is_new and open_position_count(portfolio) >= args.max_positions:
                skipped_slot += 1
                portfolio["trade_history"].append(
                    {
                        "date": date.date().isoformat(),
                        "action": "SKIP",
                        "ticker": ticker,
                        "tranche": tranche,
                        "reason": "all slots occupied",
                    }
                )
                continue
            if buy_tranche(portfolio, candidate, date, args.transaction_cost_bps, args.slippage_bps):
                buys_today += 1

        invested, unrealized, total_equity = mark_to_market(portfolio, price_bundle.prices, date)
        equity_rows.append(
            {
                "Date": date.date().isoformat(),
                "exit_variant": args.exit_variant,
                "cash": round(float(portfolio["cash"]), 2),
                "vault_balance": round(float(portfolio.get("vault_balance", 0.0)), 2),
                "invested_value": round(invested, 2),
                "open_positions": open_position_count(portfolio),
                "total_equity": round(total_equity, 2),
                "realized_pnl": round(float(portfolio.get("realized_pnl", 0.0)), 2),
                "unrealized_pnl": round(unrealized, 2),
                "is_bear_regime": is_bear,
                "nifty_close": round(nifty_close, 4) if pd.notna(nifty_close) else np.nan,
                "nifty_sma200": round(nifty_sma, 4) if pd.notna(nifty_sma) else np.nan,
                "nifty_gap_pct": round(nifty_gap, 4) if pd.notna(nifty_gap) else np.nan,
                "candidate_count": len(candidates),
                "buys_today": buys_today,
                "full_exits_today": exits_today,
                "partial_exits_today": partials_today,
                "slot_skips_today": skipped_slot,
            }
        )
        daily_candidate_counts.append(len(candidates))
        daily_buy_counts.append(buys_today)
        daily_sell_counts.append(exits_today)
        daily_partial_counts.append(partials_today)

    # Mark still-open positions for the positions table without liquidating them.
    last_date = dates[-1] if dates else pd.Timestamp(args.end_year, 12, 31)
    for ticker, pos in portfolio["positions"].items():
        close = float(pos.get("last_close", pos.get("avg_entry", 0.0)))
        market_value = int(pos.get("total_shares", 0)) * close
        pnl = market_value - float(pos.get("total_cost", 0.0))
        pnl_pct = pnl / float(pos.get("total_cost", 0.0)) * 100.0 if float(pos.get("total_cost", 0.0)) > 0 else 0.0
        portfolio["closed_positions"].append(position_summary(pos, last_date, close, market_value, pnl, pnl_pct, "END_OF_DATA_MTM", "OPEN_MTM"))

    equity = pd.DataFrame(equity_rows)
    if not equity.empty:
        running_max = equity["total_equity"].cummax()
        equity["drawdown_pct"] = (equity["total_equity"] / running_max - 1.0) * 100.0
        equity["daily_return_pct"] = equity["total_equity"].pct_change().fillna(0.0) * 100.0

    trades = pd.DataFrame(portfolio["trade_history"])
    positions = pd.DataFrame(portfolio["closed_positions"])
    yearly = yearly_returns(equity)
    summary = build_summary(
        args,
        equity,
        trades,
        positions,
        warnings,
        price_bundle.source_note,
        nifty_source,
        len(universe),
        len(price_bundle.prices),
    )
    return equity, trades, positions, yearly, summary, warnings


def yearly_returns(equity: pd.DataFrame) -> pd.DataFrame:
    if equity.empty:
        return pd.DataFrame()
    df = equity.copy()
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    rows = []
    for year, grp in df.groupby(df["Date"].dt.year):
        grp = grp.sort_values("Date")
        if len(grp) < 2:
            continue
        start_eq = float(grp["total_equity"].iloc[0])
        end_eq = float(grp["total_equity"].iloc[-1])
        ret = (end_eq / start_eq - 1.0) * 100.0 if start_eq else np.nan
        rows.append(
            {
                "year": int(year),
                "start_equity": round(start_eq, 2),
                "end_equity": round(end_eq, 2),
                "return_pct": round(ret, 2),
                "max_drawdown_pct": round(float(grp["drawdown_pct"].min()), 2),
                "avg_open_positions": round(float(grp["open_positions"].mean()), 2),
                "bear_regime_days": int(grp["is_bear_regime"].sum()),
                "buys": int(grp["buys_today"].sum()),
                "full_exits": int(grp["full_exits_today"].sum()),
                "partial_exits": int(grp["partial_exits_today"].sum()),
            }
        )
    return pd.DataFrame(rows)


def _annualized_years(equity: pd.DataFrame) -> float:
    dates = pd.to_datetime(equity["Date"], errors="coerce").dropna()
    if len(dates) < 2:
        return 0.0
    return max((dates.max() - dates.min()).days / 365.25, 0.0)


def _profit_factor(sells: pd.DataFrame) -> float | str:
    if sells.empty or "pnl" not in sells.columns:
        return np.nan
    pnl = pd.to_numeric(sells["pnl"], errors="coerce").fillna(0.0)
    wins = pnl[pnl > 0].sum()
    losses = pnl[pnl < 0].sum()
    if abs(losses) == 0:
        return "inf" if wins > 0 else 0.0
    return round(float(wins / abs(losses)), 3)


def build_summary(
    args: argparse.Namespace,
    equity: pd.DataFrame,
    trades: pd.DataFrame,
    positions: pd.DataFrame,
    warnings: list[str],
    price_source: str,
    nifty_source: str,
    universe_count: int,
    price_symbol_count: int,
) -> pd.DataFrame:
    if equity.empty:
        return pd.DataFrame()
    start_eq = float(args.initial_capital)
    end_eq = float(equity["total_equity"].iloc[-1])
    total_return = (end_eq / start_eq - 1.0) * 100.0 if start_eq else np.nan
    years = _annualized_years(equity)
    cagr = ((end_eq / start_eq) ** (1.0 / years) - 1.0) * 100.0 if years > 0 and start_eq > 0 else np.nan
    max_dd = float(equity["drawdown_pct"].min()) if "drawdown_pct" in equity.columns else np.nan
    sells = trades[trades.get("action", pd.Series(dtype=str)).isin(["SELL", "PARTIAL_SELL"])] if not trades.empty else pd.DataFrame()
    closed = positions[positions.get("status", pd.Series(dtype=str)) == "CLOSED"] if not positions.empty else pd.DataFrame()
    buys = trades[trades.get("action", pd.Series(dtype=str)) == "BUY"] if not trades.empty else pd.DataFrame()
    skips = trades[trades.get("action", pd.Series(dtype=str)) == "SKIP"] if not trades.empty else pd.DataFrame()
    win_rate = float((pd.to_numeric(closed.get("pnl", pd.Series(dtype=float)), errors="coerce") > 0).mean() * 100.0) if not closed.empty else np.nan
    avg_holding = float(pd.to_numeric(closed.get("holding_days", pd.Series(dtype=float)), errors="coerce").mean()) if not closed.empty else np.nan
    row = {
        "exit_variant": args.exit_variant,
        "status": "PRODUCTION_FAITHFUL_RESEARCH_CURVE",
        "start_date": equity["Date"].iloc[0],
        "end_date": equity["Date"].iloc[-1],
        "initial_capital": round(start_eq, 2),
        "final_equity": round(end_eq, 2),
        "total_return_pct": round(total_return, 2),
        "cagr_pct": round(cagr, 2) if not pd.isna(cagr) else np.nan,
        "max_drawdown_pct": round(max_dd, 2),
        "closed_positions": len(closed),
        "open_mtm_positions": int((positions.get("status", pd.Series(dtype=str)) == "OPEN_MTM").sum()) if not positions.empty else 0,
        "buy_tranches": len(buys),
        "sell_events": int((trades.get("action", pd.Series(dtype=str)) == "SELL").sum()) if not trades.empty else 0,
        "partial_sell_events": int((trades.get("action", pd.Series(dtype=str)) == "PARTIAL_SELL").sum()) if not trades.empty else 0,
        "skip_events": len(skips),
        "win_rate_pct": round(win_rate, 2) if not pd.isna(win_rate) else np.nan,
        "profit_factor": _profit_factor(sells),
        "avg_holding_days": round(avg_holding, 1) if not pd.isna(avg_holding) else np.nan,
        "avg_open_positions": round(float(equity["open_positions"].mean()), 2),
        "max_open_positions": int(equity["open_positions"].max()),
        "avg_bear_regime": round(float(equity["is_bear_regime"].mean() * 100.0), 2),
        "transaction_cost_bps": args.transaction_cost_bps,
        "slippage_bps": args.slippage_bps,
        "universe_symbols": universe_count,
        "priced_symbols": price_symbol_count,
        "price_source": price_source,
        "nifty_regime_source": nifty_source,
        "warning_count": len(warnings),
    }
    return pd.DataFrame([row])


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in cols) + " |")
    return "\n".join(lines)


def load_assumption_comparison(exit_variant: str) -> pd.DataFrame:
    if not ASSUMPTION_REPLAY_SUMMARY.exists():
        return pd.DataFrame()
    df = pd.read_csv(ASSUMPTION_REPLAY_SUMMARY)
    return df[df["variant"].astype(str) == exit_variant].copy()


def write_report(
    args: argparse.Namespace,
    equity: pd.DataFrame,
    trades: pd.DataFrame,
    positions: pd.DataFrame,
    yearly: pd.DataFrame,
    summary: pd.DataFrame,
    warnings: list[str],
) -> None:
    assumption = load_assumption_comparison(args.exit_variant)
    skip_breakdown = pd.DataFrame()
    if not trades.empty and "action" in trades.columns:
        skips = trades[trades["action"] == "SKIP"]
        if not skips.empty:
            skip_breakdown = skips["reason"].value_counts().rename_axis("reason").reset_index(name="count")

    lines = [
        "# Pool B Production-Faithful Historical Replay",
        "",
        "## 1. Purpose",
        "",
        "Replay Pool B historically using the current scanner's capital routing, tranche gates, ranking, slot limits, and exit modes as closely as possible without importing execution modules.",
        "",
        "## 2. Difference Versus Assumption-Based Pool B Replay",
        "",
        "The earlier Pool B replay consumed pre-generated exit-experiment trades. This simulator rebuilds entries and exits day by day from OHLCV, keeps cash and vault accounting, ranks candidates daily, enforces slots, and marks open positions to market.",
        "",
        "## 3. Exact Pool B Rules Mirrored",
        "",
        "- Activation: new entries only when NIFTY closes below its SMA200.",
        "- T1: stock close <= SMA200 * 0.95.",
        "- T2: stock close <= SMA200 * 0.90 and RSI14 < 40, only after T1 exists.",
        "- T3: stock close <= SMA200 * 0.85 and RSI14 < 35, only after T2 exists.",
        "- Ranking: T3 before T2 before T1, deeper SMA200 discount, lower RSI, then ticker tie-breaker.",
        f"- Capital: INR {args.initial_capital:,.0f} starting capital, INR {EMERGENCY_VAULT:,.0f} vault, {args.max_positions} max slots.",
        f"- Minimum meaningful trade value: INR {MIN_TRADE_VALUE:,.0f}, or one share if the stock price itself is above that floor.",
        "- T1 uses 50% of slot budget. T2 uses remaining slot budget with small vault top-up if needed. T3 uses vault rescue capital.",
        "- Baseline exit: 28% close-based stop or 2 consecutive closes above SMA200.",
        "- Recovery trend exit: 28% stop, then SMA200 recovery, then SMA breakdown or 3x ATR trail.",
        "- Hybrid partial exit: 50% partial on SMA200 recovery when share count permits, then SMA breakdown or 3x ATR trail.",
        "",
        "## 4. Assumptions",
        "",
        f"- Price source: {summary.iloc[0].get('price_source', '') if not summary.empty else ''}.",
        f"- NIFTY regime source: {summary.iloc[0].get('nifty_regime_source', '') if not summary.empty else ''}.",
        f"- Transaction cost: {args.transaction_cost_bps} bps per buy/sell event.",
        f"- Slippage: {args.slippage_bps} bps directional price worsening.",
        "- Corporate actions are assumed to be handled by adjusted/local OHLCV source.",
        "- No sector-level Pool B activation is added because that is not production-like yet.",
        "",
        "## 5. Variant Summary",
        "",
        markdown_table(summary),
        "",
        "## 6. Yearly Returns",
        "",
        markdown_table(yearly),
        "",
        "## 7. Trade Count And Open Position Behavior",
        "",
        f"- Trade log rows: {len(trades)}",
        f"- Position rows: {len(positions)}",
        f"- Max open positions used: {summary.iloc[0].get('max_open_positions', '') if not summary.empty else ''}",
        f"- Average open positions: {summary.iloc[0].get('avg_open_positions', '') if not summary.empty else ''}",
        "",
        "## 8. Skip Breakdown",
        "",
        markdown_table(skip_breakdown),
        "",
        "## 9. 2022 / Bear-Market Analysis",
        "",
        "Pool B is expected to be most useful in bear/correction environments. The yearly table should be read alongside `bear_regime_days`; strong 2022 behavior is a sign that Pool B is doing its intended complementary job.",
        "",
        "## 10. Comparison Versus Assumption-Based Replay",
        "",
        markdown_table(assumption),
        "",
        "The production-faithful replay is expected to differ from the assumption-based replay because it rebuilds candidate ranking, cash, vault, slots, costs, and mark-to-market from daily data instead of consuming already-formed trades.",
        "",
        "## 11. Full System v0.3 Readiness",
        "",
        "This curve is materially stronger than the assumption-based Pool B replay for architecture work. It is suitable for a Full System Replay v0.3 research integration if the documented assumptions are accepted. It is not a live-trading certification artifact.",
        "",
        "## 12. Limitations",
        "",
        "- It does not import the live scanner to avoid execution side effects, so constants are mirrored in this file.",
        "- NIFTY regime may use a normalized local proxy if yfinance is unavailable.",
        "- Intraday stop execution is not modeled; exits are close-based because production Pool B uses close-based checks.",
        "- Liquidity/market-impact modelling remains simple.",
        "- Ticker universe is current `approved_universe.json`; this can still carry historical universe survivorship assumptions.",
        "",
        "## 13. Warnings",
        "",
    ]
    if warnings:
        lines.extend(f"- {w}" for w in warnings[:80])
        if len(warnings) > 80:
            lines.append(f"- ... plus {len(warnings) - 80} more warnings")
    else:
        lines.append("- None.")
    lines.extend(
        [
            "",
            "## 14. Research-Only Disclaimer",
            "",
            "No live trading, broker routing, Telegram alerts, production JSON state, Pool A/Pool B execution code, or approved universe files were modified.",
            "",
        ]
    )
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")


def write_outputs(
    args: argparse.Namespace,
    equity: pd.DataFrame,
    trades: pd.DataFrame,
    positions: pd.DataFrame,
    yearly: pd.DataFrame,
    summary: pd.DataFrame,
    warnings: list[str],
) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    equity.to_csv(EQUITY_CSV, index=False)
    trades.to_csv(TRADES_CSV, index=False)
    positions.to_csv(POSITIONS_CSV, index=False)
    yearly.to_csv(YEARLY_CSV, index=False)
    summary.to_csv(SUMMARY_CSV, index=False)
    write_report(args, equity, trades, positions, yearly, summary, warnings)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Research-only Pool B production-faithful historical simulator.")
    parser.add_argument("--start-year", type=int, default=2021)
    parser.add_argument("--end-year", type=int, default=2026)
    parser.add_argument("--exit-variant", choices=sorted(VALID_EXIT_VARIANTS), default="A_BASELINE")
    parser.add_argument("--max-symbols", type=int, default=200)
    parser.add_argument("--max-positions", type=int, default=MAX_POSITIONS)
    parser.add_argument("--initial-capital", type=float, default=POOL_B_CAPITAL)
    parser.add_argument("--transaction-cost-bps", type=float, default=20.0)
    parser.add_argument("--slippage-bps", type=float, default=10.0)
    parser.add_argument("--price-source", choices=["auto", "local", "yfinance"], default="auto")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    equity, trades, positions, yearly, summary, warnings = run_simulation(args)
    write_outputs(args, equity, trades, positions, yearly, summary, warnings)

    row = summary.iloc[0] if not summary.empty else {}
    print("=" * 72)
    print(" Quant Sniper v8 - Pool B Production Historical Simulator")
    print("=" * 72)
    print(f"Exit Variant        : {args.exit_variant}")
    print(f"Date Range          : {args.start_year} to {args.end_year}")
    print(f"Universe/Priced     : {row.get('universe_symbols', 0)} / {row.get('priced_symbols', 0)}")
    print(f"Final Equity        : INR {row.get('final_equity', 0):,.2f}")
    print(f"Total Return        : {row.get('total_return_pct', 0):.2f}%")
    print(f"Max Drawdown        : {row.get('max_drawdown_pct', 0):.2f}%")
    print(f"Buy Tranches        : {row.get('buy_tranches', 0)}")
    print(f"Closed Positions    : {row.get('closed_positions', 0)}")
    print(f"Open MTM Positions  : {row.get('open_mtm_positions', 0)}")
    print(f"Warnings            : {len(warnings)}")
    print(f"Output Dir          : {OUT_DIR}")
    print("=" * 72)


if __name__ == "__main__":
    main()
