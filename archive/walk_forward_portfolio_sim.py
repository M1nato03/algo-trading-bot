"""
walk_forward_portfolio_sim.py - Quant Sniper v8 OOS portfolio simulator.

Consumes walk-forward OOS probabilities and the master Nifty 50 OHLCV history,
then runs an event-driven daily backtest with max 10 open positions, ATR risk
parity sizing, volume vetoes, hard ATR exits, and round-trip friction.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ARCHIVE_DIR = Path(__file__).resolve().parent
SIGNALS_FILE = ARCHIVE_DIR / "walk_forward_oos_signals.parquet"
PRICE_FILE = ARCHIVE_DIR / "nifty50_master_history.parquet"
TRADES_FILE = ARCHIVE_DIR / "walk_forward_trades.csv"
EQUITY_FILE = ARCHIVE_DIR / "walk_forward_equity.csv"

INITIAL_CAPITAL = 1_000_000.0
MAX_OPEN_POSITIONS = 10
RISK_PER_TRADE_PCT = 0.02
MAX_POSITION_FRACTION = 0.20
MIN_ENTRY_VOLUME = 500_000
BULL_BUY_THRESHOLD = 0.50
BEAR_BUY_THRESHOLD = 0.65
SMA_WINDOW = 200
TAKE_PROFIT_MULTIPLIER = 3.0
STOP_LOSS_MULTIPLIER = 2.0
HOLD_DAYS = 20
FRICTION_PCT = 0.0015


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def clean_ticker(value: object) -> str:
    return str(value).strip().upper().replace(".NS", "")


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame]:
    if not SIGNALS_FILE.exists():
        raise FileNotFoundError(
            f"Missing OOS signals: {SIGNALS_FILE}. Run archive/walk_forward_engine.py first."
        )
    if not PRICE_FILE.exists():
        raise FileNotFoundError(
            f"Missing price history: {PRICE_FILE}. Run archive/build_master_dataset.py first."
        )

    signals = pd.read_parquet(SIGNALS_FILE)
    prices = pd.read_parquet(PRICE_FILE)

    required_signal_cols = ["Date", "Ticker", "Close", "ATR_14", "Probability"]
    required_price_cols = ["Date", "Ticker", "High", "Low", "Close", "Volume"]
    missing_signals = [col for col in required_signal_cols if col not in signals.columns]
    missing_prices = [col for col in required_price_cols if col not in prices.columns]
    if missing_signals:
        raise ValueError(f"Signal file is missing columns: {missing_signals}")
    if missing_prices:
        raise ValueError(f"Price file is missing columns: {missing_prices}")

    signals = signals.copy()
    prices = prices.copy()
    signals["Date"] = pd.to_datetime(signals["Date"], errors="coerce").dt.tz_localize(None)
    prices["Date"] = pd.to_datetime(prices["Date"], errors="coerce").dt.tz_localize(None)
    signals["Ticker"] = signals["Ticker"].map(clean_ticker)
    prices["Ticker"] = prices["Ticker"].map(clean_ticker)

    for column in ["Close", "ATR_14", "Probability"]:
        signals[column] = pd.to_numeric(signals[column], errors="coerce")
    for column in ["High", "Low", "Close", "Volume"]:
        prices[column] = pd.to_numeric(prices[column], errors="coerce")

    signals = signals.dropna(subset=required_signal_cols)
    prices = prices.dropna(subset=required_price_cols)
    signals = signals.sort_values(["Date", "Ticker"]).reset_index(drop=True)
    prices = prices.sort_values(["Ticker", "Date"]).reset_index(drop=True)

    prices["SMA_200"] = prices.groupby("Ticker", observed=True)["Close"].transform(
        lambda series: series.rolling(SMA_WINDOW, min_periods=SMA_WINDOW).mean()
    )
    prices["Dist_SMA_200"] = (prices["Close"] - prices["SMA_200"]) / prices["SMA_200"]

    trend_frame = prices[["Date", "Ticker", "SMA_200", "Dist_SMA_200", "Volume"]].copy()
    signals = signals.merge(trend_frame, on=["Date", "Ticker"], how="left")
    signals["Volume"] = pd.to_numeric(signals["Volume"], errors="coerce")
    signals["Trend_Regime"] = np.where(signals["Dist_SMA_200"] > 0, "BULL", "BEAR")
    signals["Dynamic_Threshold"] = np.where(
        signals["Dist_SMA_200"] > 0,
        BULL_BUY_THRESHOLD,
        BEAR_BUY_THRESHOLD,
    )
    return signals, prices


def build_price_lookups(
    prices: pd.DataFrame,
) -> tuple[
    dict[str, pd.DataFrame],
    dict[tuple[str, pd.Timestamp], int],
    dict[pd.Timestamp, dict[str, dict[str, float]]],
]:
    ticker_frames: dict[str, pd.DataFrame] = {}
    row_lookup: dict[tuple[str, pd.Timestamp], int] = {}
    daily_price_lookup: dict[pd.Timestamp, dict[str, dict[str, float]]] = {}

    for ticker, group in prices.groupby("Ticker", sort=False):
        ticker_df = group.sort_values("Date").reset_index(drop=True)
        ticker_frames[ticker] = ticker_df
        for row_index, row in ticker_df.iterrows():
            date = pd.Timestamp(row["Date"])
            row_lookup[(ticker, date)] = int(row_index)
            daily_price_lookup.setdefault(date, {})[ticker] = {
                "High": float(row["High"]),
                "Low": float(row["Low"]),
                "Close": float(row["Close"]),
                "Volume": float(row["Volume"]),
            }

    return ticker_frames, row_lookup, daily_price_lookup


def mark_to_market(
    open_positions: list[dict[str, Any]],
    daily_prices: dict[str, dict[str, float]],
) -> float:
    market_value = 0.0
    for position in open_positions:
        ticker = position["ticker"]
        close = daily_prices.get(ticker, {}).get("Close")
        if close is None or not np.isfinite(close):
            close = position.get("last_close", position["entry_price"])
        position["last_close"] = float(close)
        market_value += position["shares"] * float(close)
    return market_value


def total_equity(
    cash: float,
    open_positions: list[dict[str, Any]],
    daily_prices: dict[str, dict[str, float]],
) -> float:
    return cash + mark_to_market(open_positions, daily_prices)


def close_position(
    *,
    position: dict[str, Any],
    exit_date: pd.Timestamp,
    exit_price: float,
    exit_reason: str,
    cash: float,
    trades: list[dict[str, Any]],
) -> float:
    shares = int(position["shares"])
    entry_price = float(position["entry_price"])
    entry_value = float(position["entry_value"])
    exit_value = shares * float(exit_price)
    gross_pnl = (float(exit_price) - entry_price) * shares
    friction_cost = entry_value * FRICTION_PCT
    net_pnl = gross_pnl - friction_cost
    new_cash = cash + exit_value - friction_cost

    trades.append(
        {
            "entry_date": position["entry_date"].strftime("%Y-%m-%d"),
            "exit_date": exit_date.strftime("%Y-%m-%d"),
            "ticker": position["ticker"],
            "entry_probability": round(float(position["probability"]), 6),
            "entry_threshold": round(float(position.get("entry_threshold", np.nan)), 6),
            "entry_regime": position.get("entry_regime"),
            "dist_sma_200": round(float(position.get("dist_sma_200", np.nan)), 6),
            "entry_volume": round(float(position.get("entry_volume", np.nan)), 2),
            "risk_amount": round(float(position.get("risk_amount", np.nan)), 2),
            "risk_per_share": round(float(position.get("risk_per_share", np.nan)), 4),
            "capital_cap": round(float(position.get("capital_cap", np.nan)), 2),
            "shares": shares,
            "entry_price": round(entry_price, 4),
            "exit_price": round(float(exit_price), 4),
            "exit_reason": exit_reason,
            "atr_14": round(float(position["atr_14"]), 4),
            "initial_stop_loss_price": round(float(position.get("initial_stop_loss_price", position["stop_loss_price"])), 4),
            "stop_loss_price": round(float(position["stop_loss_price"]), 4),
            "take_profit_price": round(float(position["take_profit_price"]), 4),
            "trail_state": position.get("trail_state", "NONE"),
            "holding_days": int(position.get("holding_days", 0)),
            "entry_value": round(entry_value, 2),
            "exit_value": round(exit_value, 2),
            "gross_pnl": round(gross_pnl, 2),
            "friction_cost": round(friction_cost, 2),
            "net_pnl": round(net_pnl, 2),
            "cash_after_exit": round(new_cash, 2),
            "fold": position.get("fold"),
            "test_year": position.get("test_year"),
        }
    )
    return new_cash


def process_exits(
    *,
    current_date: pd.Timestamp,
    open_positions: list[dict[str, Any]],
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    cash: float,
    trades: list[dict[str, Any]],
) -> float:
    survivors: list[dict[str, Any]] = []

    for position in open_positions:
        ticker = position["ticker"]
        ticker_df = ticker_frames.get(ticker)
        current_idx = row_lookup.get((ticker, current_date))
        if ticker_df is None or current_idx is None:
            survivors.append(position)
            continue

        entry_idx = int(position["entry_index"])
        days_held = current_idx - entry_idx
        if days_held <= 0:
            survivors.append(position)
            continue

        row = ticker_df.iloc[current_idx]
        high = float(row["High"])
        low = float(row["Low"])
        close = float(row["Close"])
        position["last_close"] = close
        position["holding_days"] = int(days_held)

        exit_reason = None
        exit_price = None
        if low <= position["stop_loss_price"]:
            exit_reason = "STOP_LOSS"
            exit_price = position["stop_loss_price"]
        elif high >= position["take_profit_price"]:
            exit_reason = "TAKE_PROFIT"
            exit_price = position["take_profit_price"]
        elif days_held >= HOLD_DAYS:
            exit_reason = "TIME_EXIT"
            exit_price = close

        if exit_reason is None:
            survivors.append(position)
            continue

        cash = close_position(
            position=position,
            exit_date=current_date,
            exit_price=float(exit_price),
            exit_reason=exit_reason,
            cash=cash,
            trades=trades,
        )

    open_positions[:] = survivors
    return cash


def open_new_positions(
    *,
    current_date: pd.Timestamp,
    day_signals: pd.DataFrame,
    cash: float,
    open_positions: list[dict[str, Any]],
    daily_prices: dict[str, dict[str, float]],
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
) -> float:
    available_slots = MAX_OPEN_POSITIONS - len(open_positions)
    if available_slots <= 0 or day_signals.empty:
        return cash

    current_equity = total_equity(cash, open_positions, daily_prices)
    open_tickers = {position["ticker"] for position in open_positions}
    candidates = day_signals[
        (day_signals["Probability"] >= day_signals["Dynamic_Threshold"])
        & (day_signals["Volume"] >= MIN_ENTRY_VOLUME)
        & (~day_signals["Ticker"].isin(open_tickers))
    ].sort_values("Probability", ascending=False)

    for _, signal in candidates.iterrows():
        if len(open_positions) >= MAX_OPEN_POSITIONS:
            break

        ticker = clean_ticker(signal["Ticker"])
        if ticker in {position["ticker"] for position in open_positions}:
            continue

        entry_idx = row_lookup.get((ticker, current_date))
        if entry_idx is None or ticker not in ticker_frames:
            continue

        entry_price = float(signal["Close"])
        atr_value = float(signal["ATR_14"])
        if entry_price <= 0 or atr_value <= 0 or not np.isfinite(entry_price + atr_value):
            continue

        risk_amount = current_equity * RISK_PER_TRADE_PCT
        risk_per_share = STOP_LOSS_MULTIPLIER * atr_value
        capital_cap = current_equity * MAX_POSITION_FRACTION
        risk_shares = math.floor(risk_amount / risk_per_share)
        cap_shares = math.floor(capital_cap / entry_price)
        cash_shares = math.floor(cash / entry_price)
        shares = min(risk_shares, cap_shares, cash_shares)
        if shares <= 0:
            continue

        entry_value = shares * entry_price
        initial_stop = entry_price - (STOP_LOSS_MULTIPLIER * atr_value)
        cash -= entry_value
        open_positions.append(
            {
                "ticker": ticker,
                "entry_date": current_date,
                "entry_index": int(entry_idx),
                "entry_price": entry_price,
                "shares": int(shares),
                "entry_value": entry_value,
                "atr_14": atr_value,
                "initial_stop_loss_price": initial_stop,
                "stop_loss_price": initial_stop,
                "take_profit_price": entry_price + (TAKE_PROFIT_MULTIPLIER * atr_value),
                "probability": float(signal["Probability"]),
                "entry_threshold": float(signal["Dynamic_Threshold"]),
                "entry_regime": str(signal["Trend_Regime"]),
                "dist_sma_200": float(signal["Dist_SMA_200"]) if pd.notna(signal["Dist_SMA_200"]) else np.nan,
                "entry_volume": float(signal["Volume"]),
                "risk_amount": risk_amount,
                "risk_per_share": risk_per_share,
                "capital_cap": capital_cap,
                "trail_state": "NONE",
                "last_close": entry_price,
                "holding_days": 0,
                "fold": int(signal["Fold"]) if "Fold" in signal.index and pd.notna(signal["Fold"]) else None,
                "test_year": int(signal["Test_Year"]) if "Test_Year" in signal.index and pd.notna(signal["Test_Year"]) else None,
            }
        )
        open_tickers.add(ticker)

    return cash


def force_close_remaining(
    *,
    final_date: pd.Timestamp,
    open_positions: list[dict[str, Any]],
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    cash: float,
    trades: list[dict[str, Any]],
) -> float:
    for position in list(open_positions):
        ticker = position["ticker"]
        ticker_df = ticker_frames.get(ticker)
        if ticker_df is None:
            continue

        current_idx = row_lookup.get((ticker, final_date))
        if current_idx is None:
            current_idx = len(ticker_df) - 1
        row = ticker_df.iloc[current_idx]
        position["holding_days"] = max(0, int(current_idx) - int(position["entry_index"]))
        cash = close_position(
            position=position,
            exit_date=pd.Timestamp(row["Date"]),
            exit_price=float(row["Close"]),
            exit_reason="FORCED_FINAL_EXIT",
            cash=cash,
            trades=trades,
        )
    open_positions.clear()
    return cash


def run_simulation() -> tuple[pd.DataFrame, pd.DataFrame]:
    signals, prices = load_inputs()
    ticker_frames, row_lookup, daily_price_lookup = build_price_lookups(prices)
    signals_by_date = {
        pd.Timestamp(date): group.copy()
        for date, group in signals.groupby("Date", sort=True)
    }

    start_date = pd.Timestamp(signals["Date"].min())
    final_signal_date = pd.Timestamp(signals["Date"].max())
    final_price_date = pd.Timestamp(prices["Date"].max())
    all_dates = sorted(
        date for date in daily_price_lookup.keys() if start_date <= date <= final_price_date
    )

    cash = INITIAL_CAPITAL
    open_positions: list[dict[str, Any]] = []
    trades: list[dict[str, Any]] = []
    equity_rows: list[dict[str, Any]] = []

    print(f"Simulation date range : {start_date.date()} to {final_price_date.date()}")
    print(f"Signal date range     : {start_date.date()} to {final_signal_date.date()}")
    print(f"Trading days          : {len(all_dates):,}")

    for day_number, current_date in enumerate(all_dates, start=1):
        daily_prices = daily_price_lookup.get(current_date, {})
        cash = process_exits(
            current_date=current_date,
            open_positions=open_positions,
            ticker_frames=ticker_frames,
            row_lookup=row_lookup,
            cash=cash,
            trades=trades,
        )

        if current_date <= final_signal_date:
            cash = open_new_positions(
                current_date=current_date,
                day_signals=signals_by_date.get(current_date, pd.DataFrame()),
                cash=cash,
                open_positions=open_positions,
                daily_prices=daily_prices,
                ticker_frames=ticker_frames,
                row_lookup=row_lookup,
            )

        open_market_value = mark_to_market(open_positions, daily_prices)
        total = cash + open_market_value
        equity_rows.append(
            {
                "Date": current_date.strftime("%Y-%m-%d"),
                "Cash": round(cash, 2),
                "Open_Positions": len(open_positions),
                "Open_Market_Value": round(open_market_value, 2),
                "Total_Equity": round(total, 2),
            }
        )

        if day_number % 250 == 0:
            print(
                f"  {current_date.date()} | equity INR {total:,.2f} | "
                f"open {len(open_positions)} | trades {len(trades)}"
            )

    if open_positions:
        cash = force_close_remaining(
            final_date=final_price_date,
            open_positions=open_positions,
            ticker_frames=ticker_frames,
            row_lookup=row_lookup,
            cash=cash,
            trades=trades,
        )
        final_prices = daily_price_lookup.get(final_price_date, {})
        equity_rows.append(
            {
                "Date": final_price_date.strftime("%Y-%m-%d"),
                "Cash": round(cash, 2),
                "Open_Positions": 0,
                "Open_Market_Value": 0.0,
                "Total_Equity": round(cash, 2),
            }
        )

    equity = pd.DataFrame(equity_rows)
    equity["Date"] = pd.to_datetime(equity["Date"])
    equity = equity.drop_duplicates(subset=["Date"], keep="last").sort_values("Date")
    equity["Running_Max"] = equity["Total_Equity"].cummax()
    equity["Drawdown_Pct"] = (
        equity["Total_Equity"] / equity["Running_Max"] - 1.0
    ) * 100.0

    trades_df = pd.DataFrame(trades)
    return trades_df, equity


def print_summary(trades: pd.DataFrame, equity: pd.DataFrame) -> None:
    total_trades = len(trades)
    win_rate = 0.0
    if total_trades and "net_pnl" in trades.columns:
        win_rate = (trades["net_pnl"] > 0).mean() * 100.0

    ending_capital = float(equity["Total_Equity"].iloc[-1]) if not equity.empty else INITIAL_CAPITAL
    final_return = (ending_capital / INITIAL_CAPITAL - 1.0) * 100.0
    max_drawdown = float(equity["Drawdown_Pct"].min()) if not equity.empty else 0.0

    print("\n" + "=" * 80)
    print(" Walk-Forward Portfolio Simulation Summary")
    print("=" * 80)
    print(f"Total Trades      : {total_trades:,}")
    print(f"Win Rate          : {win_rate:.2f}%")
    print(f"Starting Capital  : INR {INITIAL_CAPITAL:,.2f}")
    print(f"Ending Capital    : INR {ending_capital:,.2f}")
    print(f"Final Return      : {final_return:.2f}%")
    print(f"Max Drawdown      : {max_drawdown:.2f}%")
    print(f"Trades CSV        : {TRADES_FILE}")
    print(f"Equity CSV        : {EQUITY_FILE}")
    print("=" * 80)


def main() -> None:
    configure_stdout()
    print("=" * 80)
    print(" Quant Sniper v8 - Walk-Forward Portfolio Simulator")
    print("=" * 80)
    print(f"Initial capital     : INR {INITIAL_CAPITAL:,.2f}")
    print(
        "Buy thresholds      : "
        f"Bull {BULL_BUY_THRESHOLD:.2%} / Bear {BEAR_BUY_THRESHOLD:.2%}"
    )
    print(f"Max open positions  : {MAX_OPEN_POSITIONS}")
    print(f"Risk per trade      : {RISK_PER_TRADE_PCT:.2%} of equity")
    print(f"Max capital / trade : {MAX_POSITION_FRACTION:.2%} of equity")
    print(f"Min entry volume    : {MIN_ENTRY_VOLUME:,} shares")
    print(f"TP / SL             : {TAKE_PROFIT_MULTIPLIER:.1f}x ATR / {STOP_LOSS_MULTIPLIER:.1f}x ATR")
    print("Trailing stop       : DISABLED (hard TP/SL/time exits only)")
    print(f"Round-trip friction : {FRICTION_PCT:.2%}")
    print("-" * 80)

    trades, equity = run_simulation()
    trades.to_csv(TRADES_FILE, index=False)
    equity.to_csv(EQUITY_FILE, index=False)
    print_summary(trades, equity)


if __name__ == "__main__":
    main()
