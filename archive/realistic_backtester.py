"""
realistic_backtester.py - Quant Sniper v8 INR Net PnL Backtester

This script tests the 20-day XGBoost signal under realistic NSE delivery
friction and hard stop-loss behavior.

Core rules:
    - Train only on the first 80% of dates, infer on the final 20%.
    - Hold at most 10 concurrent positions.
    - Reserve capital when a trade opens; cash cannot be reused until exit.
    - Inspect each ticker's own next 20 rows for take-profit and stop-loss exits.
    - Charge a hard 0.4% round-trip friction tax on every executed trade.
    - Sweep bull-market probability thresholds to find the least-bad gate.
"""

from __future__ import annotations

import json
import math
import sys
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

try:
    from xgboost import XGBClassifier
except ModuleNotFoundError as exc:
    raise SystemExit(
        "Missing required package: xgboost. "
        "Install dependencies with: pip install pandas numpy scikit-learn xgboost"
    ) from exc

from risk_manager import calculate_position_size

warnings.filterwarnings("ignore")

ARCHIVE_DIR = Path(__file__).resolve().parent
INPUT_FILE = ARCHIVE_DIR / "xgboost_training_matrix.csv"
RAW_PRICE_CACHE_FILE = ARCHIVE_DIR / "raw_nifty500_cache.csv"
MODEL_FILE = ARCHIVE_DIR / "xgboost_meta_classifier.json"
LEDGER_FILE = ARCHIVE_DIR / "realistic_ledger.csv"
BEST_PARAMS_FILE = ARCHIVE_DIR / "xgboost_best_params.json"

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
CATEGORICAL_FEATURES = ["Sector"]
NUMERIC_FEATURE_COLUMNS = [
    col for col in FEATURE_COLUMNS if col not in CATEGORICAL_FEATURES
]

TARGET_COLUMN = "Is_Prof_20D"
ATR_COLUMN = "ATR_14"
REGIME_COLUMN = "Nifty_Regime_Bull"
INITIAL_CAPITAL = 1_000_000.0
BULL_BUY_THRESHOLDS = [0.60, 0.65, 0.70, 0.75, 0.80]
BEAR_BUY_THRESHOLD = 0.75
MAX_OPEN_POSITIONS = 10
TRADE_RISK_PCT = 0.10
FRICTION_PCT = 0.004
HOLD_DAYS = 20
TAKE_PROFIT_MULTIPLIER = 3.0
RANDOM_STATE = 42

XGB_FALLBACK_PARAMS = {
    "n_estimators": 100,
    "max_depth": 4,
    "learning_rate": 0.05,
    "subsample": 0.8,
    "colsample_bytree": 0.5,
}

XGB_FIXED_PARAMS = {
    "objective": "binary:logistic",
    "eval_metric": "auc",
    "min_child_weight": 5,
    "gamma": 0.1,
    "reg_alpha": 0.05,
    "reg_lambda": 2.0,
    "tree_method": "hist",
    "enable_categorical": True,
    "random_state": RANDOM_STATE,
    "n_jobs": -1,
}


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def load_best_params() -> dict[str, float | int]:
    try:
        with BEST_PARAMS_FILE.open("r", encoding="utf-8") as f:
            payload = json.load(f)

        best_params = payload.get("best_params", payload)
        if not isinstance(best_params, dict):
            raise ValueError("best_params is not a dictionary.")

        tuned_target = payload.get("target_column") if isinstance(payload, dict) else None
        if tuned_target and tuned_target != TARGET_COLUMN:
            raise ValueError(
                f"best params were tuned for {tuned_target}, not {TARGET_COLUMN}."
            )

        params = XGB_FALLBACK_PARAMS.copy()
        for key in XGB_FALLBACK_PARAMS:
            if key in best_params:
                params[key] = best_params[key]

        print(f"Loaded tuned XGBoost params: {BEST_PARAMS_FILE}")
        return params
    except FileNotFoundError:
        print(f"WARN: {BEST_PARAMS_FILE.name} not found; using baseline XGBoost params.")
        return XGB_FALLBACK_PARAMS.copy()
    except Exception as exc:
        print(
            f"WARN: Could not load {BEST_PARAMS_FILE.name}: {exc}. "
            "Using baseline XGBoost params."
        )
        return XGB_FALLBACK_PARAMS.copy()


def build_model(best_params: dict[str, float | int]) -> XGBClassifier:
    return XGBClassifier(**best_params, **XGB_FIXED_PARAMS)


def require_columns(df: pd.DataFrame) -> None:
    required_columns = [
        "Date",
        "Ticker",
        "Close",
        "High",
        "Low",
        ATR_COLUMN,
        REGIME_COLUMN,
        *FEATURE_COLUMNS,
        TARGET_COLUMN,
    ]
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(
            f"Training matrix is missing required columns: {missing}. "
            "Regenerate it with archive/xgboost_fusion_matrix.py after adding ATR_14 and Nifty_Regime_Bull."
        )


def hydrate_high_from_raw_cache(df: pd.DataFrame) -> pd.DataFrame:
    if "High" in df.columns:
        return df

    if not RAW_PRICE_CACHE_FILE.exists():
        return df

    try:
        highs = pd.read_csv(RAW_PRICE_CACHE_FILE, usecols=["Date", "Ticker", "High"])
    except Exception as exc:
        print(f"WARN: Could not hydrate High from {RAW_PRICE_CACHE_FILE.name}: {exc}")
        return df

    highs["Date"] = pd.to_datetime(highs["Date"], errors="coerce").dt.normalize()
    highs["Ticker"] = highs["Ticker"].astype(str).str.upper().str.strip()
    highs["Ticker"] = highs["Ticker"].str.replace(".NS", "", regex=False)
    highs["Ticker"] = highs["Ticker"].str.replace(".BO", "", regex=False)
    highs["High"] = pd.to_numeric(highs["High"], errors="coerce")
    highs = highs.dropna(subset=["Date", "Ticker", "High"])
    highs = highs.drop_duplicates(subset=["Date", "Ticker"], keep="last")

    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.normalize()
    df["Ticker"] = df["Ticker"].astype(str).str.upper().str.strip()
    return df.merge(highs, on=["Date", "Ticker"], how="left")


def load_matrix() -> pd.DataFrame:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Missing {INPUT_FILE}. Run archive/xgboost_fusion_matrix.py first."
        )

    df = pd.read_csv(INPUT_FILE)
    df = hydrate_high_from_raw_cache(df)
    require_columns(df)

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Ticker"] = df["Ticker"].astype(str).str.upper().str.strip()
    df["Sector"] = df["Sector"].fillna("Unknown").astype(str).str.strip()
    df.loc[df["Sector"] == "", "Sector"] = "Unknown"
    df["Sector"] = df["Sector"].astype("category")

    numeric_columns = [
        "Close",
        "High",
        "Low",
        ATR_COLUMN,
        REGIME_COLUMN,
        *NUMERIC_FEATURE_COLUMNS,
        TARGET_COLUMN,
    ]
    for col in numeric_columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["Date", "Ticker", "Close", "Low"])
    df = df.dropna(subset=["High"])
    df = df.sort_values(["Date", "Ticker"]).reset_index(drop=True)
    if df.empty:
        raise ValueError("Training matrix has no valid dated OHLC rows.")

    return df


def chronological_split(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    unique_dates = np.array(sorted(df["Date"].dropna().unique()))
    if len(unique_dates) < 10:
        raise ValueError("Not enough unique dates for a meaningful 80/20 split.")

    split_idx = int(len(unique_dates) * 0.80)
    split_idx = min(max(split_idx, 1), len(unique_dates) - 1)

    train_dates = set(unique_dates[:split_idx])
    oos_dates = set(unique_dates[split_idx:])

    train_df = df[df["Date"].isin(train_dates)].copy()
    oos_df = df[df["Date"].isin(oos_dates)].copy()
    if train_df.empty or oos_df.empty:
        raise ValueError("Chronological split produced an empty train or OOS set.")

    return train_df, oos_df


def train_and_reload_model(train_df: pd.DataFrame, best_params: dict[str, float | int]) -> XGBClassifier:
    train_clean = train_df.dropna(subset=[*FEATURE_COLUMNS, TARGET_COLUMN]).copy()
    train_clean[TARGET_COLUMN] = train_clean[TARGET_COLUMN].astype(int)

    class_count = train_clean[TARGET_COLUMN].nunique()
    if train_clean.empty or class_count < 2:
        raise ValueError(
            f"Training data for {TARGET_COLUMN} must contain both classes."
        )

    model = build_model(best_params)
    model.fit(train_clean[FEATURE_COLUMNS], train_clean[TARGET_COLUMN])
    model.save_model(MODEL_FILE)

    reloaded = build_model(best_params)
    reloaded.load_model(MODEL_FILE)
    return reloaded


def build_ticker_lookup(
    df: pd.DataFrame,
) -> tuple[dict[str, pd.DataFrame], dict[tuple[str, pd.Timestamp], int]]:
    ticker_frames: dict[str, pd.DataFrame] = {}
    row_lookup: dict[tuple[str, pd.Timestamp], int] = {}

    for ticker, group in df.groupby("Ticker", sort=False):
        ticker_df = group.sort_values("Date").reset_index(drop=True)
        ticker_frames[ticker] = ticker_df
        for pos, row in ticker_df.iterrows():
            key = (ticker, row["Date"])
            row_lookup.setdefault(key, int(pos))

    return ticker_frames, row_lookup


def resolve_exit(
    row: pd.Series,
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
    stop_loss_price: float,
    take_profit_price: float,
) -> dict[str, Any] | None:
    ticker = row["Ticker"]
    entry_date = row["Date"]
    ticker_df = ticker_frames.get(ticker)
    entry_pos = row_lookup.get((ticker, entry_date))
    if ticker_df is None or entry_pos is None:
        return None

    forward_window = ticker_df.iloc[entry_pos + 1 : entry_pos + 1 + HOLD_DAYS]
    if len(forward_window) < HOLD_DAYS:
        return None

    min_forward_low = float(forward_window["Low"].min())
    max_forward_high = float(forward_window["High"].max())

    for _, day in forward_window.iterrows():
        if float(day["High"]) >= take_profit_price:
            return {
                "exit_date": day["Date"],
                "exit_price": take_profit_price,
                "exit_reason": "TAKE_PROFIT",
                "min_forward_low": min_forward_low,
                "max_forward_high": max_forward_high,
            }

        if float(day["Low"]) <= stop_loss_price:
            return {
                "exit_date": day["Date"],
                "exit_price": stop_loss_price,
                "exit_reason": "STOP_LOSS",
                "min_forward_low": min_forward_low,
                "max_forward_high": max_forward_high,
            }

    horizon_exit = forward_window.iloc[HOLD_DAYS - 1]
    return {
        "exit_date": horizon_exit["Date"],
        "exit_price": float(horizon_exit["Close"]),
        "exit_reason": "HORIZON_EXIT",
        "min_forward_low": min_forward_low,
        "max_forward_high": max_forward_high,
    }


def reserved_capital(open_positions: list[dict[str, Any]]) -> float:
    return float(sum(position["position_value"] for position in open_positions))


def portfolio_equity(cash_balance: float, open_positions: list[dict[str, Any]]) -> float:
    return float(cash_balance + reserved_capital(open_positions))


def close_due_positions(
    open_positions: list[dict[str, Any]],
    current_date: pd.Timestamp,
    cash_balance: float,
    ledger_rows: list[dict[str, Any]],
) -> float:
    due_positions = [
        position
        for position in open_positions
        if position["exit_date"] <= current_date
    ]
    if not due_positions:
        return cash_balance

    for position in sorted(due_positions, key=lambda item: item["exit_date"]):
        cash_balance += position["position_value"] + position["net_pnl"]
        open_positions.remove(position)
        position["cash_after_exit"] = round(cash_balance, 2)
        position["running_equity"] = round(
            cash_balance + reserved_capital(open_positions),
            2,
        )
        ledger_rows.append(position)

    return cash_balance


def open_trade(
    row: pd.Series,
    cash_balance: float,
    open_positions: list[dict[str, Any]],
    ticker_frames: dict[str, pd.DataFrame],
    row_lookup: dict[tuple[str, pd.Timestamp], int],
) -> tuple[float, dict[str, Any] | None]:
    entry_price = float(row["Close"])
    if entry_price <= 0:
        return cash_balance, None

    atr_value = float(row[ATR_COLUMN])
    if not np.isfinite(atr_value) or atr_value <= 0:
        return cash_balance, None

    probability = float(row["Buy_Probability"])
    trade_risk_pct = TRADE_RISK_PCT
    current_equity = portfolio_equity(cash_balance, open_positions)
    if current_equity <= 0:
        return cash_balance, None

    sizing = calculate_position_size(
        account_balance=current_equity,
        risk_per_trade_pct=trade_risk_pct,
        entry_price=entry_price,
        atr_value=atr_value,
        max_capital_per_trade_pct=TRADE_RISK_PCT,
    )
    shares = int(sizing["shares_to_buy"])
    stop_loss_price = float(sizing["stop_loss_price"])
    take_profit_price = entry_price + (atr_value * TAKE_PROFIT_MULTIPLIER)
    affordable_shares = math.floor(cash_balance / entry_price)
    max_position_value = current_equity * TRADE_RISK_PCT
    max_shares_by_equity = math.floor(max_position_value / entry_price)
    shares = min(shares, affordable_shares, max_shares_by_equity)
    if shares <= 0:
        return cash_balance, None

    position_value = shares * entry_price
    if position_value > cash_balance + 1e-9:
        return cash_balance, None

    exit_details = resolve_exit(
        row=row,
        ticker_frames=ticker_frames,
        row_lookup=row_lookup,
        stop_loss_price=stop_loss_price,
        take_profit_price=take_profit_price,
    )
    if exit_details is None:
        return cash_balance, None

    cash_balance -= position_value
    exit_price = float(exit_details["exit_price"])
    gross_pnl = (exit_price - entry_price) * shares
    friction_cost = position_value * FRICTION_PCT
    net_pnl = gross_pnl - friction_cost

    trade = {
        "entry_date": row["Date"],
        "exit_date": exit_details["exit_date"],
        "ticker": row["Ticker"],
        "probability": probability,
        "buy_threshold": float(row.get("Buy_Threshold", np.nan)),
        "sweep_threshold": float(row.get("Sweep_Threshold", np.nan)),
        "nifty_regime_bull": int(row.get(REGIME_COLUMN, 0)),
        "risk_pct_used": trade_risk_pct,
        "portfolio_equity_at_entry": current_equity,
        "exit_reason": exit_details["exit_reason"],
        "entry_price": entry_price,
        "exit_price": exit_price,
        "stop_loss_price": stop_loss_price,
        "take_profit_price": take_profit_price,
        "atr_14": atr_value,
        "min_forward_low": exit_details["min_forward_low"],
        "max_forward_high": exit_details["max_forward_high"],
        "shares": shares,
        "position_value": position_value,
        "gross_pnl": gross_pnl,
        "friction_cost": friction_cost,
        "net_pnl": net_pnl,
        "cash_after_entry": cash_balance,
        "cash_after_exit": np.nan,
        "running_equity": np.nan,
    }

    open_positions.append(trade)
    return cash_balance, trade


def run_backtest(
    df: pd.DataFrame,
    oos_df: pd.DataFrame,
    model: XGBClassifier,
    bull_buy_threshold: float,
) -> pd.DataFrame:
    ticker_frames, row_lookup = build_ticker_lookup(df)

    oos_ready = oos_df.dropna(subset=FEATURE_COLUMNS).copy()
    if oos_ready.empty:
        raise ValueError("No OOS rows remain after dropping missing feature values.")

    oos_ready["Buy_Probability"] = model.predict_proba(
        oos_ready[FEATURE_COLUMNS]
    )[:, 1]
    oos_ready = oos_ready.sort_values(["Date", "Ticker"]).reset_index(drop=True)

    cash_balance = INITIAL_CAPITAL
    open_positions: list[dict[str, Any]] = []
    ledger_rows: list[dict[str, Any]] = []

    for current_date, day_frame in oos_ready.groupby("Date", sort=True):
        cash_balance = close_due_positions(
            open_positions=open_positions,
            current_date=current_date,
            cash_balance=cash_balance,
            ledger_rows=ledger_rows,
        )

        regime_values = day_frame[REGIME_COLUMN].dropna()
        nifty_regime_bull = int(regime_values.iloc[0]) if not regime_values.empty else 0
        buy_threshold = (
            bull_buy_threshold
            if nifty_regime_bull == 1
            else BEAR_BUY_THRESHOLD
        )

        signals = day_frame[day_frame["Buy_Probability"] >= buy_threshold].copy()
        signals["Buy_Threshold"] = buy_threshold
        signals["Sweep_Threshold"] = bull_buy_threshold
        signals[REGIME_COLUMN] = nifty_regime_bull
        signals = signals.sort_values("Buy_Probability", ascending=False)

        for _, signal_row in signals.iterrows():
            if len(open_positions) >= MAX_OPEN_POSITIONS:
                break

            open_tickers = {position["ticker"] for position in open_positions}
            if signal_row["Ticker"] in open_tickers:
                continue

            cash_balance, _ = open_trade(
                row=signal_row,
                cash_balance=cash_balance,
                open_positions=open_positions,
                ticker_frames=ticker_frames,
                row_lookup=row_lookup,
            )

    for position in sorted(open_positions, key=lambda item: item["exit_date"]):
        cash_balance += position["position_value"] + position["net_pnl"]
        position["cash_after_exit"] = round(cash_balance, 2)
        open_positions.remove(position)
        position["running_equity"] = round(
            cash_balance + reserved_capital(open_positions),
            2,
        )
        ledger_rows.append(position)

    ledger = pd.DataFrame(ledger_rows)
    if ledger.empty:
        return ledger

    date_columns = ["entry_date", "exit_date"]
    for col in date_columns:
        ledger[col] = pd.to_datetime(ledger[col]).dt.strftime("%Y-%m-%d")

    numeric_columns = [
        "probability",
        "buy_threshold",
        "sweep_threshold",
        "nifty_regime_bull",
        "risk_pct_used",
        "portfolio_equity_at_entry",
        "entry_price",
        "exit_price",
        "stop_loss_price",
        "take_profit_price",
        "atr_14",
        "min_forward_low",
        "max_forward_high",
        "position_value",
        "gross_pnl",
        "friction_cost",
        "net_pnl",
        "cash_after_entry",
        "cash_after_exit",
        "running_equity",
    ]
    for col in numeric_columns:
        ledger[col] = ledger[col].astype(float).round(4)

    ledger["shares"] = ledger["shares"].astype(int)
    return ledger.sort_values(["entry_date", "ticker"]).reset_index(drop=True)


def calculate_buy_hold_return(oos_df: pd.DataFrame) -> float:
    if oos_df.empty:
        return 0.0

    first_date = oos_df["Date"].min()
    first_close = (
        oos_df[oos_df["Date"] == first_date][["Ticker", "Close"]]
        .dropna()
        .drop_duplicates("Ticker")
        .rename(columns={"Close": "first_close"})
    )
    last_close = (
        oos_df.sort_values("Date")
        .groupby("Ticker", as_index=False)
        .tail(1)[["Ticker", "Close"]]
        .dropna()
        .rename(columns={"Close": "last_close"})
    )

    benchmark = first_close.merge(last_close, on="Ticker", how="inner")
    benchmark = benchmark[benchmark["first_close"] > 0]
    if benchmark.empty:
        return 0.0

    returns = (benchmark["last_close"] / benchmark["first_close"]) - 1.0
    return float(returns.mean())


def summarize_threshold_result(threshold: float, ledger: pd.DataFrame) -> dict[str, Any]:
    total_trades = len(ledger)
    take_profit_trades = (
        int((ledger["exit_reason"] == "TAKE_PROFIT").sum()) if total_trades else 0
    )
    stop_loss_trades = (
        int((ledger["exit_reason"] == "STOP_LOSS").sum()) if total_trades else 0
    )
    time_exit_trades = (
        int((ledger["exit_reason"] == "HORIZON_EXIT").sum()) if total_trades else 0
    )
    total_gross_pnl = float(ledger["gross_pnl"].sum()) if total_trades else 0.0
    total_friction = float(ledger["friction_cost"].sum()) if total_trades else 0.0
    total_net_pnl = float(ledger["net_pnl"].sum()) if total_trades else 0.0
    net_ending_capital = INITIAL_CAPITAL + total_net_pnl
    net_return_pct = (net_ending_capital / INITIAL_CAPITAL - 1.0) * 100.0

    return {
        "Threshold": threshold,
        "Total Trades": total_trades,
        "Take Profit": take_profit_trades,
        "Stop Loss": stop_loss_trades,
        "Time Exit": time_exit_trades,
        "Gross Profit": total_gross_pnl,
        "Friction Burned": total_friction,
        "Net Return": net_return_pct,
    }


def print_sweep_summary(
    df: pd.DataFrame,
    train_df: pd.DataFrame,
    oos_df: pd.DataFrame,
    summary_df: pd.DataFrame,
) -> None:
    benchmark_return_pct = calculate_buy_hold_return(oos_df) * 100.0

    print("\n" + "=" * 76)
    print(" Quant Sniper v8 - Realistic 20D Threshold Sweep")
    print("=" * 76)
    print(f"Matrix Rows                 : {len(df):,}")
    print(f"Tickers                     : {df['Ticker'].nunique():,}")
    print(
        "Full Date Range             : "
        f"{df['Date'].min().date()} to {df['Date'].max().date()}"
    )
    print(
        "Train Date Range            : "
        f"{train_df['Date'].min().date()} to {train_df['Date'].max().date()}"
    )
    print(
        "OOS Date Range              : "
        f"{oos_df['Date'].min().date()} to {oos_df['Date'].max().date()}"
    )
    print("-" * 76)
    print(f"Target Column               : {TARGET_COLUMN}")
    print(f"Bull Threshold Sweep        : {', '.join(f'{x:.0%}' for x in BULL_BUY_THRESHOLDS)}")
    print(f"Bear Buy Threshold          : {BEAR_BUY_THRESHOLD:.2%}")
    print("Stop Engine                 : ATR_14 x 2.00")
    print(f"Take-Profit Engine          : ATR_14 x {TAKE_PROFIT_MULTIPLIER:.2f}")
    print(f"Hold Days                   : {HOLD_DAYS}")
    print(f"Max Open Positions          : {MAX_OPEN_POSITIONS}")
    print(f"Target Allocation Per Trade : {TRADE_RISK_PCT:.2%} of current equity")
    print(f"Round-Trip Friction         : {FRICTION_PCT:.2%}")
    print(f"Initial Capital             : INR {INITIAL_CAPITAL:,.2f}")
    print(f"Naive Buy & Hold Benchmark  : {benchmark_return_pct:,.2f}%")
    print("-" * 76)

    print("Threshold | Trades | TP | SL | Time | Gross Profit   | Friction Burned | Net Return")
    print("-" * 76)
    for _, row in summary_df.sort_values("Threshold").iterrows():
        print(
            f"{row['Threshold']:>8.0%} | "
            f"{int(row['Total Trades']):>6,} | "
            f"{int(row['Take Profit']):>2,} | "
            f"{int(row['Stop Loss']):>2,} | "
            f"{int(row['Time Exit']):>4,} | "
            f"INR {row['Gross Profit']:>10,.2f} | "
            f"INR {row['Friction Burned']:>12,.2f} | "
            f"{row['Net Return']:>9.2f}%"
        )
    print("-" * 76)
    print(f"Model File                  : {MODEL_FILE}")
    print(f"Ledger File                 : {LEDGER_FILE}")
    print("=" * 76)


def save_ledger(ledger: pd.DataFrame) -> None:
    columns = [
        "entry_date",
        "exit_date",
        "ticker",
        "probability",
        "buy_threshold",
        "sweep_threshold",
        "nifty_regime_bull",
        "risk_pct_used",
        "portfolio_equity_at_entry",
        "exit_reason",
        "entry_price",
        "exit_price",
        "stop_loss_price",
        "take_profit_price",
        "atr_14",
        "min_forward_low",
        "max_forward_high",
        "shares",
        "position_value",
        "gross_pnl",
        "friction_cost",
        "net_pnl",
        "cash_after_entry",
        "cash_after_exit",
        "running_equity",
    ]
    if ledger.empty:
        pd.DataFrame(columns=columns).to_csv(LEDGER_FILE, index=False)
        return

    ledger[columns].to_csv(LEDGER_FILE, index=False)


def main() -> None:
    configure_stdout()
    best_params = load_best_params()
    df = load_matrix()
    train_df, oos_df = chronological_split(df)
    model = train_and_reload_model(train_df, best_params)

    ledgers = []
    summary_rows = []
    for threshold in BULL_BUY_THRESHOLDS:
        ledger = run_backtest(
            df=df,
            oos_df=oos_df,
            model=model,
            bull_buy_threshold=threshold,
        )
        ledgers.append(ledger)
        summary_rows.append(summarize_threshold_result(threshold, ledger))

    combined_ledger = (
        pd.concat(ledgers, ignore_index=True)
        if any(not ledger.empty for ledger in ledgers)
        else pd.DataFrame()
    )
    summary_df = pd.DataFrame(summary_rows)

    save_ledger(combined_ledger)
    print_sweep_summary(
        df=df,
        train_df=train_df,
        oos_df=oos_df,
        summary_df=summary_df,
    )


if __name__ == "__main__":
    main()
