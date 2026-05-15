"""
Research-only portfolio simulation engine.

This script converts a trade list into a constrained portfolio equity curve.
It does not place orders, call broker/execution routers, or mutate production
JSON state. Outputs are written only under reports/portfolio_simulation/.
"""

from __future__ import annotations

import argparse
import math
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

try:
    import yfinance as yf
except Exception:  # pragma: no cover - optional benchmark dependency
    yf = None

try:
    from standardized_backtest_metrics import (
        compute_basic_metrics,
        normalize_trade_log,
    )
except Exception:
    try:
        from research.standardized_backtest_metrics import (
            compute_basic_metrics,
            normalize_trade_log,
        )
    except Exception:  # pragma: no cover - direct script fallback

        def normalize_trade_log(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
            out = df.copy()
            out.rename(columns=lambda c: c.strip().lower(), inplace=True)
            out.rename(
                columns={
                    "symbol": "ticker",
                    "pnl_pct": "return_pct",
                    "holding_days": "holding_days",
                },
                inplace=True,
            )
            return out, ["standardized_backtest_metrics import failed; used local fallback."]

        def compute_basic_metrics(df: pd.DataFrame) -> dict[str, float]:
            if df is None or df.empty or "return_pct" not in df.columns:
                return {}
            returns = pd.to_numeric(df["return_pct"], errors="coerce").dropna()
            wins = returns[returns > 0]
            losses = returns[returns <= 0]
            gross_profit = wins.sum()
            gross_loss = abs(losses.sum())
            if gross_loss > 0:
                profit_factor = gross_profit / gross_loss
            elif gross_profit > 0:
                profit_factor = math.inf
            else:
                profit_factor = 0.0
            return {
                "trade_count": len(returns),
                "avg_return_pct": float(returns.mean()) if len(returns) else 0.0,
                "win_rate_pct": float((returns > 0).mean() * 100.0) if len(returns) else 0.0,
                "profit_factor": float(profit_factor),
            }


DEFAULT_INPUT = Path("reports/breakout_robustness_experiments/breakout_robustness_trades.csv")
OUTPUT_DIR = Path("reports/portfolio_simulation")
SWEEP_POSITION_SIZE_PCTS = [3.0, 5.0, 7.5, 10.0]
SWEEP_MAX_OPEN_POSITIONS = [5, 8, 10, 12, 15]
REGIME_FILTER_VARIANTS = [
    "BASELINE_NO_FILTER",
    "BULL_TREND_ONLY",
    "AVOID_BEAR_OR_CORRECTION",
    "AVOID_HIGH_VOL",
    "BULL_TREND_AND_AVOID_HIGH_VOL",
    "LOW_VOL_COOLDOWN_ONLY",
    "CONSTRUCTIVE_TREND_OR_LOW_VOL",
    "REDUCE_SIZE_HIGH_VOL",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Research-only constrained portfolio simulator."
    )
    parser.add_argument("--input-file", default=str(DEFAULT_INPUT))
    parser.add_argument("--config-id", type=int, default=466)
    parser.add_argument("--initial-capital", type=float, default=500000.0)
    parser.add_argument("--position-size-pct", type=float, default=argparse.SUPPRESS)
    parser.add_argument("--max-open-positions", type=int, default=argparse.SUPPRESS)
    parser.add_argument("--cost-bps", type=float, default=20.0)
    parser.add_argument("--slippage-bps", type=float, default=10.0)
    parser.add_argument(
        "--returns-are-net",
        action="store_true",
        help="Treat input returns as already net of costs/slippage.",
    )
    parser.add_argument(
        "--apply-costs-to-net",
        action="store_true",
        help="Apply costs even when --returns-are-net is used.",
    )
    parser.add_argument(
        "--sweep",
        action="store_true",
        help="Run exposure/slot sensitivity sweep instead of the detailed single simulation.",
    )
    parser.add_argument(
        "--walk-forward",
        action="store_true",
        help="Run calendar-year walk-forward analysis instead of the detailed single simulation.",
    )
    parser.add_argument(
        "--regime-diagnostics",
        action="store_true",
        help="Run NIFTY regime-conditioned diagnostics instead of the detailed single simulation.",
    )
    parser.add_argument(
        "--regime-filter-sweep",
        action="store_true",
        help="Run research-only regime activation-rule variants instead of the detailed single simulation.",
    )
    parser.add_argument(
        "--losing-year-forensics",
        action="store_true",
        help="Diagnose years where a regime-filtered variant loses to NIFTY.",
    )
    parser.add_argument(
        "--variant",
        default="BULL_TREND_AND_AVOID_HIGH_VOL",
        help="Regime-filter variant used by --losing-year-forensics.",
    )
    return parser.parse_args()


def apply_mode_defaults(args: argparse.Namespace) -> argparse.Namespace:
    mode_count = sum([
        bool(args.sweep),
        bool(args.walk_forward),
        bool(args.regime_diagnostics),
        bool(args.regime_filter_sweep),
        bool(args.losing_year_forensics),
    ])
    if mode_count > 1:
        raise SystemExit(
            "Choose only one mode: --sweep, --walk-forward, --regime-diagnostics, "
            "--regime-filter-sweep, or --losing-year-forensics."
        )
    if not hasattr(args, "position_size_pct"):
        args.position_size_pct = 7.5 if (
            args.walk_forward
            or args.regime_diagnostics
            or args.regime_filter_sweep
            or args.losing_year_forensics
        ) else 5.0
    if not hasattr(args, "max_open_positions"):
        args.max_open_positions = 15 if (
            args.walk_forward
            or args.regime_diagnostics
            or args.regime_filter_sweep
            or args.losing_year_forensics
        ) else 8
    return args


def ensure_output_dir() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def load_trades(path: Path, config_id: int) -> tuple[pd.DataFrame, list[str]]:
    if not path.exists():
        raise FileNotFoundError(f"Input trade file not found: {path}")

    raw = pd.read_csv(path)
    if "Config_ID" in raw.columns:
        raw = raw[pd.to_numeric(raw["Config_ID"], errors="coerce") == config_id].copy()
    elif "config_id" in raw.columns:
        raw = raw[pd.to_numeric(raw["config_id"], errors="coerce") == config_id].copy()
    else:
        raw = raw.copy()

    normalized, warnings = normalize_trade_log(raw)
    if normalized.empty:
        raise ValueError(f"No trades found for config_id={config_id} in {path}")

    required = ["ticker", "entry_date", "exit_date", "return_pct"]
    missing = [col for col in required if col not in normalized.columns]
    if missing:
        raise ValueError(f"Trade file is missing required normalized columns: {missing}")

    normalized["entry_date"] = pd.to_datetime(normalized["entry_date"], errors="coerce")
    normalized["exit_date"] = pd.to_datetime(normalized["exit_date"], errors="coerce")
    normalized["return_pct"] = pd.to_numeric(normalized["return_pct"], errors="coerce")
    normalized["ticker"] = normalized["ticker"].astype(str).str.upper().str.strip()

    if "holding_days" in normalized.columns:
        normalized["holding_days"] = pd.to_numeric(normalized["holding_days"], errors="coerce")
    else:
        normalized["holding_days"] = (
            normalized["exit_date"] - normalized["entry_date"]
        ).dt.days

    if "exit_reason" not in normalized.columns:
        normalized["exit_reason"] = "UNKNOWN"

    before = len(normalized)
    normalized = normalized.dropna(subset=["entry_date", "exit_date", "return_pct"])
    normalized = normalized[normalized["exit_date"] >= normalized["entry_date"]]
    dropped = before - len(normalized)
    if dropped:
        warnings.append(f"Dropped {dropped} malformed trades with bad dates/returns.")

    normalized = normalized.sort_values(
        ["entry_date", "return_pct", "ticker", "exit_date"],
        ascending=[True, False, True, True],
    ).reset_index(drop=True)
    return normalized, warnings


def infer_return_basis(df: pd.DataFrame, args: argparse.Namespace) -> tuple[str, bool, float]:
    if args.returns_are_net:
        apply_costs = bool(args.apply_costs_to_net)
        basis = "net_cli_override"
    else:
        net_like_cols = [
            col for col in df.columns
            if "net" in col.lower() or "cost_adjusted" in col.lower()
        ]
        basis = "net_detected" if net_like_cols else "gross_assumed"
        apply_costs = not net_like_cols

    round_trip_friction_pct = (args.cost_bps + args.slippage_bps) * 2 * 0.01
    if not apply_costs:
        round_trip_friction_pct = 0.0

    return basis, apply_costs, round_trip_friction_pct


def current_equity(cash: float, open_positions: list[dict[str, Any]]) -> float:
    invested = sum(pos["position_value"] for pos in open_positions)
    return cash + invested


def close_position(
    pos: dict[str, Any],
    exit_date: pd.Timestamp,
    cash: float,
    turnover_cumulative: float,
) -> tuple[dict[str, Any], float, float]:
    exit_notional = max(pos["position_value"] + pos["gross_pnl"], 0.0)
    turnover_cumulative += exit_notional
    cash += pos["position_value"] + pos["net_pnl"]

    closed = dict(pos)
    closed.update({
        "status": "TAKEN",
        "actual_exit_date": exit_date.date().isoformat(),
        "exit_notional": round(exit_notional, 2),
        "cash_after_exit": round(cash, 2),
    })
    return closed, cash, turnover_cumulative


def simulate_portfolio(
    trades: pd.DataFrame,
    args: argparse.Namespace,
    return_basis: str,
    round_trip_friction_pct: float,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    start_override = getattr(args, "simulation_start_date", None)
    end_override = getattr(args, "simulation_end_date", None)
    if start_override is not None:
        start_date = pd.Timestamp(start_override).normalize()
    else:
        start_date = trades["entry_date"].min().normalize()
    if end_override is not None:
        end_date = pd.Timestamp(end_override).normalize()
    else:
        end_date = trades["exit_date"].max().normalize()
    all_dates = pd.date_range(start_date, end_date, freq="D")

    cash = float(args.initial_capital)
    open_positions: list[dict[str, Any]] = []
    ledger_rows: list[dict[str, Any]] = []
    equity_rows: list[dict[str, Any]] = []
    turnover_cumulative = 0.0
    skipped_slot = 0
    skipped_cash = 0
    skipped_duplicate = 0

    trades_by_entry = {
        date: day_df.copy()
        for date, day_df in trades.groupby(trades["entry_date"].dt.normalize())
    }

    for current_date in all_dates:
        due = [
            pos for pos in open_positions
            if pd.Timestamp(pos["exit_date"]).normalize() <= current_date
        ]
        if due:
            for pos in sorted(due, key=lambda item: (item["exit_date"], item["ticker"])):
                closed, cash, turnover_cumulative = close_position(
                    pos,
                    current_date,
                    cash,
                    turnover_cumulative,
                )
                ledger_rows.append(closed)
            due_ids = {pos["trade_id"] for pos in due}
            open_positions = [
                pos for pos in open_positions
                if pos["trade_id"] not in due_ids
            ]

        day_trades = trades_by_entry.get(current_date)
        if day_trades is not None and not day_trades.empty:
            day_trades = day_trades.sort_values(
                ["return_pct", "ticker", "exit_date"],
                ascending=[False, True, True],
            )
            signals_on_entry_date = len(day_trades)
            for day_rank, (idx, row) in enumerate(day_trades.iterrows(), start=1):
                ticker = row["ticker"]
                open_tickers = {pos["ticker"] for pos in open_positions}
                base_row = {
                    "trade_id": int(idx),
                    "ticker": ticker,
                    "entry_date": row["entry_date"].date().isoformat(),
                    "planned_exit_date": row["exit_date"].date().isoformat(),
                    "exit_reason": row.get("exit_reason", "UNKNOWN"),
                    "gross_return_pct": round(float(row["return_pct"]), 4),
                    "net_return_pct": round(float(row["return_pct"]) - round_trip_friction_pct, 4),
                    "holding_days": round(float(row.get("holding_days", np.nan)), 2)
                    if not pd.isna(row.get("holding_days", np.nan)) else np.nan,
                    "sim_day_rank": day_rank,
                    "signals_on_entry_date": signals_on_entry_date,
                }

                if ticker in open_tickers:
                    skipped_duplicate += 1
                    ledger_rows.append({
                        **base_row,
                        "status": "SKIPPED",
                        "skip_reason": "DUPLICATE_OPEN_TICKER",
                    })
                    continue

                if len(open_positions) >= args.max_open_positions:
                    skipped_slot += 1
                    ledger_rows.append({
                        **base_row,
                        "status": "SKIPPED",
                        "skip_reason": "MAX_OPEN_POSITIONS",
                    })
                    continue

                equity_before_entry = current_equity(cash, open_positions)
                row_position_size_pct = row.get("position_size_pct_override", args.position_size_pct)
                if pd.isna(row_position_size_pct):
                    row_position_size_pct = args.position_size_pct
                position_value = equity_before_entry * (float(row_position_size_pct) / 100.0)
                if position_value <= 0 or cash < position_value:
                    skipped_cash += 1
                    ledger_rows.append({
                        **base_row,
                        "status": "SKIPPED",
                        "skip_reason": "INSUFFICIENT_CASH",
                        "target_position_value": round(position_value, 2),
                        "cash_available": round(cash, 2),
                    })
                    continue

                gross_pnl = position_value * (float(row["return_pct"]) / 100.0)
                friction_cost = position_value * (round_trip_friction_pct / 100.0)
                net_pnl = gross_pnl - friction_cost

                cash -= position_value
                turnover_cumulative += position_value
                open_positions.append({
                    **base_row,
                    "exit_date": row["exit_date"],
                    "position_value": round(position_value, 2),
                    "gross_pnl": round(gross_pnl, 2),
                    "friction_cost": round(friction_cost, 2),
                    "net_pnl": round(net_pnl, 2),
                    "position_size_pct_used": round(float(row_position_size_pct), 4),
                    "cash_after_entry": round(cash, 2),
                    "return_basis": return_basis,
                })

        invested = sum(pos["position_value"] for pos in open_positions)
        equity = cash + invested
        exposure_pct = (invested / equity * 100.0) if equity > 0 else 0.0
        equity_rows.append({
            "date": current_date.date().isoformat(),
            "cash": round(cash, 2),
            "invested_capital": round(invested, 2),
            "open_positions": len(open_positions),
            "total_equity": round(equity, 2),
            "exposure_pct": round(exposure_pct, 2),
            "turnover_notional_cum": round(turnover_cumulative, 2),
            "turnover_ratio": round(turnover_cumulative / args.initial_capital, 6)
            if args.initial_capital else np.nan,
        })

    if open_positions:
        final_date = all_dates[-1]
        for pos in sorted(open_positions, key=lambda item: (item["exit_date"], item["ticker"])):
            closed, cash, turnover_cumulative = close_position(
                pos,
                final_date,
                cash,
                turnover_cumulative,
            )
            closed["status"] = "FORCED_CLOSED_AT_END"
            ledger_rows.append(closed)

    equity_df = pd.DataFrame(equity_rows)
    equity_df["date"] = pd.to_datetime(equity_df["date"])
    equity_df["daily_return_pct"] = equity_df["total_equity"].pct_change().fillna(0.0) * 100.0
    running_max = equity_df["total_equity"].cummax()
    equity_df["drawdown_pct"] = (equity_df["total_equity"] / running_max - 1.0) * 100.0

    ledger_df = pd.DataFrame(ledger_rows)
    summary = {
        "skipped_slot": skipped_slot,
        "skipped_cash": skipped_cash,
        "skipped_duplicate": skipped_duplicate,
        "skipped_total": skipped_slot + skipped_cash + skipped_duplicate,
        "turnover_cumulative": turnover_cumulative,
    }
    return equity_df, ledger_df, summary


def calculate_profit_factor(pnl: pd.Series) -> float:
    wins = pnl[pnl > 0].sum()
    losses = abs(pnl[pnl <= 0].sum())
    if losses == 0:
        return math.inf if wins > 0 else 0.0
    return float(wins / losses)


def calculate_cagr(start_equity: float, end_equity: float, start_date: pd.Timestamp, end_date: pd.Timestamp) -> float | None:
    days = max((end_date - start_date).days, 0)
    if days <= 365 or start_equity <= 0:
        return None
    years = days / 365.25
    return ((end_equity / start_equity) ** (1.0 / years) - 1.0) * 100.0


def calculate_monthly_extremes(equity_df: pd.DataFrame) -> tuple[str, float | None, str, float | None]:
    if equity_df.empty:
        return "", None, "", None
    monthly = (
        equity_df.set_index("date")["total_equity"]
        .resample("ME")
        .last()
        .pct_change()
        .dropna() * 100.0
    )
    if monthly.empty:
        return "", None, "", None
    best_date = monthly.idxmax().strftime("%Y-%m")
    worst_date = monthly.idxmin().strftime("%Y-%m")
    return best_date, float(monthly.max()), worst_date, float(monthly.min())


def fetch_benchmark_return(start_date: pd.Timestamp, end_date: pd.Timestamp) -> tuple[float | None, str]:
    if yf is None:
        return None, "yfinance unavailable"
    try:
        bench = yf.download(
            "^NSEI",
            start=start_date.date().isoformat(),
            end=(end_date + pd.Timedelta(days=1)).date().isoformat(),
            progress=False,
            auto_adjust=False,
            threads=False,
        )
        if bench is None or bench.empty:
            return None, "No benchmark rows returned"
        if isinstance(bench.columns, pd.MultiIndex):
            bench.columns = bench.columns.get_level_values(0)
        close_col = "Adj Close" if "Adj Close" in bench.columns else "Close"
        closes = pd.to_numeric(bench[close_col], errors="coerce").dropna()
        if len(closes) < 2 or closes.iloc[0] <= 0:
            return None, "Insufficient benchmark closes"
        return float((closes.iloc[-1] / closes.iloc[0] - 1.0) * 100.0), "OK"
    except Exception as exc:
        return None, f"Benchmark fetch failed: {exc}"


def fetch_nifty_regime_features(start_date: pd.Timestamp, end_date: pd.Timestamp) -> tuple[pd.DataFrame, str]:
    if yf is None:
        return pd.DataFrame(), "yfinance unavailable"
    try:
        warmup_start = start_date - pd.Timedelta(days=320)
        nifty = yf.download(
            "^NSEI",
            start=warmup_start.date().isoformat(),
            end=(end_date + pd.Timedelta(days=1)).date().isoformat(),
            progress=False,
            auto_adjust=False,
            threads=False,
        )
        if nifty is None or nifty.empty:
            return pd.DataFrame(), "No NIFTY rows returned"
        if isinstance(nifty.columns, pd.MultiIndex):
            nifty.columns = nifty.columns.get_level_values(0)
        close_col = "Adj Close" if "Adj Close" in nifty.columns else "Close"
        frame = nifty.reset_index().rename(columns={"Date": "date", close_col: "nifty_close"})
        frame["date"] = pd.to_datetime(frame["date"], errors="coerce").dt.normalize()
        frame["nifty_close"] = pd.to_numeric(frame["nifty_close"], errors="coerce")
        frame = frame.dropna(subset=["date", "nifty_close"]).sort_values("date")

        daily_ret = frame["nifty_close"].pct_change()
        frame["nifty_sma50"] = frame["nifty_close"].rolling(50, min_periods=50).mean()
        frame["nifty_sma200"] = frame["nifty_close"].rolling(200, min_periods=200).mean()
        frame["nifty_return_20d_pct"] = frame["nifty_close"].pct_change(20) * 100.0
        frame["nifty_return_60d_pct"] = frame["nifty_close"].pct_change(60) * 100.0
        frame["nifty_realized_vol20"] = daily_ret.rolling(20, min_periods=20).std() * math.sqrt(252) * 100.0
        frame["nifty_realized_vol60"] = daily_ret.rolling(60, min_periods=60).std() * math.sqrt(252) * 100.0
        frame["vol20_vol60_ratio"] = np.where(
            frame["nifty_realized_vol60"] > 0,
            frame["nifty_realized_vol20"] / frame["nifty_realized_vol60"],
            np.nan,
        )

        trend_conditions = [
            (frame["nifty_close"] > frame["nifty_sma200"]) & (frame["nifty_close"] > frame["nifty_sma50"]),
            (frame["nifty_close"] > frame["nifty_sma200"]) & (frame["nifty_close"] <= frame["nifty_sma50"]),
            frame["nifty_close"] < frame["nifty_sma200"],
        ]
        trend_choices = ["BULL_TREND", "WEAK_BULL", "BEAR_OR_CORRECTION"]
        frame["trend_regime"] = np.select(trend_conditions, trend_choices, default="INSUFFICIENT_DATA")

        vol_conditions = [
            frame["vol20_vol60_ratio"] > 1.25,
            frame["vol20_vol60_ratio"] < 0.85,
        ]
        vol_choices = ["HIGH_VOL", "LOW_VOL_COOLDOWN"]
        frame["volatility_regime"] = np.select(vol_conditions, vol_choices, default="NORMAL_VOL")
        frame.loc[frame["vol20_vol60_ratio"].isna(), "volatility_regime"] = "INSUFFICIENT_DATA"

        keep_cols = [
            "date",
            "nifty_close",
            "nifty_sma50",
            "nifty_sma200",
            "nifty_return_20d_pct",
            "nifty_return_60d_pct",
            "nifty_realized_vol20",
            "nifty_realized_vol60",
            "vol20_vol60_ratio",
            "trend_regime",
            "volatility_regime",
        ]
        return frame[keep_cols].reset_index(drop=True), "OK"
    except Exception as exc:
        return pd.DataFrame(), f"NIFTY regime fetch failed: {exc}"


def benchmark_return_from_regime_features(
    regime_df: pd.DataFrame,
    start_date: pd.Timestamp,
    end_date: pd.Timestamp,
) -> tuple[float | None, str]:
    if regime_df.empty:
        return None, "No regime frame available for benchmark"
    start = pd.Timestamp(start_date).normalize()
    end = pd.Timestamp(end_date).normalize()
    window = regime_df[(regime_df["date"] >= start) & (regime_df["date"] <= end)].copy()
    closes = pd.to_numeric(window["nifty_close"], errors="coerce").dropna()
    if len(closes) < 2 or closes.iloc[0] <= 0:
        return None, "Insufficient NIFTY closes in regime frame"
    return float((closes.iloc[-1] / closes.iloc[0] - 1.0) * 100.0), "OK"


def add_entry_regimes(ledger_df: pd.DataFrame, regime_df: pd.DataFrame) -> pd.DataFrame:
    if ledger_df.empty or regime_df.empty:
        out = ledger_df.copy()
        out["trend_regime"] = "INSUFFICIENT_DATA"
        out["volatility_regime"] = "INSUFFICIENT_DATA"
        return out
    left = ledger_df.copy()
    left["entry_dt"] = pd.to_datetime(left["entry_date"], errors="coerce").dt.normalize()
    right = regime_df.sort_values("date").copy()
    enriched = pd.merge_asof(
        left.sort_values("entry_dt"),
        right,
        left_on="entry_dt",
        right_on="date",
        direction="backward",
    )
    enriched["trend_regime"] = enriched["trend_regime"].fillna("INSUFFICIENT_DATA")
    enriched["volatility_regime"] = enriched["volatility_regime"].fillna("INSUFFICIENT_DATA")
    enriched["entry_year"] = enriched["entry_dt"].dt.year
    enriched["entry_month"] = enriched["entry_dt"].dt.strftime("%Y-%m")
    return enriched.drop(columns=["date"], errors="ignore")


def trade_group_metrics(df: pd.DataFrame, group_cols: list[str], section: str) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    rows: list[dict[str, Any]] = []
    work = df.copy()
    work["net_return_pct"] = pd.to_numeric(work["net_return_pct"], errors="coerce")
    work["holding_days"] = pd.to_numeric(work.get("holding_days", pd.Series(dtype=float)), errors="coerce")
    work["net_pnl"] = pd.to_numeric(work.get("net_pnl", pd.Series(dtype=float)), errors="coerce")
    work["analysis_status"] = np.where(work["status"] == "SKIPPED", "SKIPPED", "TAKEN")
    group_keys = group_cols + ["analysis_status"]
    for keys, group in work.groupby(group_keys, dropna=False):
        if not isinstance(keys, tuple):
            keys = (keys,)
        returns = group["net_return_pct"].dropna()
        row: dict[str, Any] = {
            "section": section,
            "count": int(len(group)),
            "win_rate_pct": round(float((returns > 0).mean() * 100.0), 2) if len(returns) else 0.0,
            "avg_return_pct": round(float(returns.mean()), 2) if len(returns) else 0.0,
            "median_return_pct": round(float(returns.median()), 2) if len(returns) else 0.0,
            "profit_factor": round(calculate_profit_factor(returns), 3)
            if len(returns) and not math.isinf(calculate_profit_factor(returns)) else 999.99,
            "avg_holding_days": round(float(group["holding_days"].mean()), 2)
            if group["holding_days"].notna().any() else 0.0,
            "portfolio_pnl_contribution": round(float(group["net_pnl"].sum(skipna=True)), 2)
            if group["net_pnl"].notna().any() else np.nan,
        }
        for col, value in zip(group_keys, keys):
            row["status" if col == "analysis_status" else col] = value
        rows.append(row)
    return pd.DataFrame(rows)


def portfolio_regime_metrics(equity_df: pd.DataFrame, regime_df: pd.DataFrame, group_col: str, section: str) -> pd.DataFrame:
    if equity_df.empty or regime_df.empty:
        return pd.DataFrame()
    equity = equity_df.copy()
    equity["date_dt"] = pd.to_datetime(equity["date"], errors="coerce").dt.normalize()
    merged = pd.merge_asof(
        equity.sort_values("date_dt"),
        regime_df.sort_values("date"),
        left_on="date_dt",
        right_on="date",
        direction="backward",
    )
    merged[group_col] = merged[group_col].fillna("INSUFFICIENT_DATA")
    rows: list[dict[str, Any]] = []
    for regime, group in merged.groupby(group_col, dropna=False):
        daily = pd.to_numeric(group["daily_return_pct"], errors="coerce").fillna(0.0) / 100.0
        compounded = (daily + 1.0).prod() - 1.0
        rows.append({
            "section": section,
            group_col: regime,
            "days": int(len(group)),
            "compounded_equity_return_pct": round(float(compounded * 100.0), 2),
            "avg_daily_return_pct": round(float(daily.mean() * 100.0), 4),
            "min_drawdown_pct": round(float(pd.to_numeric(group["drawdown_pct"], errors="coerce").min()), 2),
            "avg_exposure_pct": round(float(pd.to_numeric(group["exposure_pct"], errors="coerce").mean()), 2),
            "avg_open_positions": round(float(pd.to_numeric(group["open_positions"], errors="coerce").mean()), 2),
        })
    return pd.DataFrame(rows)


def build_summary(
    equity_df: pd.DataFrame,
    ledger_df: pd.DataFrame,
    raw_trades: pd.DataFrame,
    args: argparse.Namespace,
    return_basis: str,
    apply_costs: bool,
    round_trip_friction_pct: float,
    skip_summary: dict[str, Any],
    benchmark_return_pct: float | None,
    benchmark_note: str,
    normalization_warnings: list[str],
) -> dict[str, Any]:
    taken = ledger_df[ledger_df["status"].isin(["TAKEN", "FORCED_CLOSED_AT_END"])].copy()
    start_equity = float(args.initial_capital)
    end_equity = float(equity_df["total_equity"].iloc[-1]) if not equity_df.empty else start_equity
    total_return_pct = (end_equity / start_equity - 1.0) * 100.0 if start_equity else 0.0
    max_drawdown_pct = float(equity_df["drawdown_pct"].min()) if not equity_df.empty else 0.0
    daily_ret = equity_df["daily_return_pct"] / 100.0 if not equity_df.empty else pd.Series(dtype=float)
    sharpe_like = (
        float((daily_ret.mean() / daily_ret.std()) * math.sqrt(252))
        if len(daily_ret) > 2 and daily_ret.std() > 0 else 0.0
    )
    win_rate = float((taken["net_pnl"] > 0).mean() * 100.0) if not taken.empty else 0.0
    profit_factor = calculate_profit_factor(taken["net_pnl"]) if not taken.empty else 0.0
    avg_holding = float(taken["holding_days"].mean()) if not taken.empty else 0.0
    max_open = int(equity_df["open_positions"].max()) if not equity_df.empty else 0
    avg_open = float(equity_df["open_positions"].mean()) if not equity_df.empty else 0.0
    avg_exposure = float(equity_df["exposure_pct"].mean()) if not equity_df.empty else 0.0
    max_exposure = float(equity_df["exposure_pct"].max()) if not equity_df.empty else 0.0
    turnover_ratio = float(equity_df["turnover_ratio"].iloc[-1]) if not equity_df.empty else 0.0
    best_month, best_month_ret, worst_month, worst_month_ret = calculate_monthly_extremes(equity_df)
    cagr = calculate_cagr(
        start_equity,
        end_equity,
        equity_df["date"].min(),
        equity_df["date"].max(),
    ) if not equity_df.empty else None

    raw_basic = compute_basic_metrics(raw_trades) if compute_basic_metrics else {}
    raw_profit_factor = raw_basic.get("profit_factor", np.nan)
    if math.isinf(raw_profit_factor):
        raw_profit_factor = 999.99

    total_friction = float(taken["friction_cost"].sum()) if not taken.empty else 0.0

    return {
        "config_id": args.config_id,
        "input_file": args.input_file,
        "start_equity": round(start_equity, 2),
        "end_equity": round(end_equity, 2),
        "total_return_pct": round(total_return_pct, 2),
        "cagr_pct": round(cagr, 2) if cagr is not None else np.nan,
        "max_drawdown_pct": round(max_drawdown_pct, 2),
        "sharpe_like_daily": round(sharpe_like, 3),
        "win_rate_pct": round(win_rate, 2),
        "profit_factor": round(profit_factor, 3) if not math.isinf(profit_factor) else 999.99,
        "avg_holding_days": round(avg_holding, 2),
        "max_open_positions_used": max_open,
        "avg_open_positions": round(avg_open, 2),
        "turnover_ratio": round(turnover_ratio, 3),
        "trades_loaded": len(raw_trades),
        "trades_taken": len(taken),
        "trades_skipped_total": skip_summary["skipped_total"],
        "skipped_slot": skip_summary["skipped_slot"],
        "skipped_cash": skip_summary["skipped_cash"],
        "skipped_duplicate": skip_summary["skipped_duplicate"],
        "avg_exposure_pct": round(avg_exposure, 2),
        "max_exposure_pct": round(max_exposure, 2),
        "best_month": best_month,
        "best_month_return_pct": round(best_month_ret, 2) if best_month_ret is not None else np.nan,
        "worst_month": worst_month,
        "worst_month_return_pct": round(worst_month_ret, 2) if worst_month_ret is not None else np.nan,
        "benchmark_nifty_return_pct": round(benchmark_return_pct, 2) if benchmark_return_pct is not None else np.nan,
        "benchmark_note": benchmark_note,
        "raw_trade_count": int(raw_basic.get("trade_count", len(raw_trades))),
        "raw_avg_return_pct": round(float(raw_basic.get("avg_return_pct", raw_trades["return_pct"].mean())), 2),
        "raw_win_rate_pct": round(float(raw_basic.get("win_rate_pct", 0.0)), 2),
        "raw_profit_factor": round(float(raw_profit_factor), 3) if not pd.isna(raw_profit_factor) else np.nan,
        "return_basis": return_basis,
        "costs_applied": bool(apply_costs),
        "cost_bps_per_side": args.cost_bps,
        "slippage_bps_per_side": args.slippage_bps,
        "round_trip_friction_pct": round(round_trip_friction_pct, 4),
        "total_friction_cost": round(total_friction, 2),
        "normalization_warnings": " | ".join(normalization_warnings),
        "simulation_mode": "event_based_cost_basis_mtm",
    }


def summarize_trade_subset(df: pd.DataFrame, label: str) -> dict[str, Any]:
    if df.empty:
        return {
            "label": label,
            "count": 0,
            "win_rate_pct": 0.0,
            "avg_return_pct": 0.0,
            "median_return_pct": 0.0,
            "profit_factor": 0.0,
            "avg_holding_days": 0.0,
            "total_approx_return_pct": 0.0,
            "best_trade_pct": np.nan,
            "best_trade_ticker": "",
            "worst_trade_pct": np.nan,
            "worst_trade_ticker": "",
        }

    returns = pd.to_numeric(df["net_return_pct"], errors="coerce").dropna()
    holding = pd.to_numeric(df.get("holding_days", pd.Series(dtype=float)), errors="coerce")
    best_idx = returns.idxmax() if not returns.empty else None
    worst_idx = returns.idxmin() if not returns.empty else None
    profit_factor = calculate_profit_factor(returns)

    return {
        "label": label,
        "count": int(len(returns)),
        "win_rate_pct": round(float((returns > 0).mean() * 100.0), 2) if len(returns) else 0.0,
        "avg_return_pct": round(float(returns.mean()), 2) if len(returns) else 0.0,
        "median_return_pct": round(float(returns.median()), 2) if len(returns) else 0.0,
        "profit_factor": round(profit_factor, 3) if not math.isinf(profit_factor) else 999.99,
        "avg_holding_days": round(float(holding.mean()), 2) if len(holding.dropna()) else 0.0,
        "total_approx_return_pct": round(float(returns.sum()), 2) if len(returns) else 0.0,
        "best_trade_pct": round(float(returns.loc[best_idx]), 2) if best_idx is not None else np.nan,
        "best_trade_ticker": str(df.loc[best_idx, "ticker"]) if best_idx is not None else "",
        "worst_trade_pct": round(float(returns.loc[worst_idx]), 2) if worst_idx is not None else np.nan,
        "worst_trade_ticker": str(df.loc[worst_idx, "ticker"]) if worst_idx is not None else "",
    }


def symbol_group_stats(df: pd.DataFrame, label: str) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    work = df.copy()
    work["net_return_pct"] = pd.to_numeric(work["net_return_pct"], errors="coerce")
    grouped = work.groupby("ticker", dropna=False)
    out = grouped.agg(
        count=("net_return_pct", "size"),
        avg_return_pct=("net_return_pct", "mean"),
        median_return_pct=("net_return_pct", "median"),
        win_rate_pct=("net_return_pct", lambda s: (s > 0).mean() * 100.0),
        best_return_pct=("net_return_pct", "max"),
        worst_return_pct=("net_return_pct", "min"),
    ).reset_index()
    out["section"] = label
    for col in ["avg_return_pct", "median_return_pct", "win_rate_pct", "best_return_pct", "worst_return_pct"]:
        out[col] = out[col].round(2)
    return out


def build_taken_vs_skipped_diagnostics(
    ledger_df: pd.DataFrame,
    args: argparse.Namespace,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    taken = ledger_df[ledger_df["status"].isin(["TAKEN", "FORCED_CLOSED_AT_END"])].copy()
    skipped = ledger_df[ledger_df["status"] == "SKIPPED"].copy()

    taken_summary = summarize_trade_subset(taken, "taken")
    skipped_summary = summarize_trade_subset(skipped, "skipped")

    skip_reason_map = {
        "MAX_OPEN_POSITIONS": "skipped_due_to_max_positions",
        "INSUFFICIENT_CASH": "skipped_due_to_cash",
        "DUPLICATE_OPEN_TICKER": "skipped_due_to_duplicate_ticker",
        "MISSING_DATA": "skipped_due_to_missing_data",
    }
    skip_reasons = skipped.get("skip_reason", pd.Series(dtype=str)).fillna("other")
    skip_breakdown = {
        "skipped_due_to_max_positions": 0,
        "skipped_due_to_cash": 0,
        "skipped_due_to_duplicate_ticker": 0,
        "skipped_due_to_missing_data": 0,
        "other": 0,
    }
    for reason, count in skip_reasons.value_counts().items():
        key = skip_reason_map.get(str(reason), "other")
        skip_breakdown[key] += int(count)

    top_skip_dates = pd.DataFrame()
    if not skipped.empty:
        top_skip_dates = (
            skipped.assign(entry_date=pd.to_datetime(skipped["entry_date"], errors="coerce"))
            .groupby("entry_date")
            .agg(
                skipped_count=("ticker", "size"),
                avg_skipped_return_pct=("net_return_pct", "mean"),
                max_skipped_return_pct=("net_return_pct", "max"),
            )
            .sort_values(["skipped_count", "avg_skipped_return_pct"], ascending=[False, False])
            .head(10)
            .reset_index()
        )
        top_skip_dates["entry_date"] = top_skip_dates["entry_date"].dt.date.astype(str)
        for col in ["avg_skipped_return_pct", "max_skipped_return_pct"]:
            top_skip_dates[col] = top_skip_dates[col].round(2)

    taken_symbols = symbol_group_stats(taken, "top_symbols_by_taken_trades")
    skipped_symbols = symbol_group_stats(skipped, "top_symbols_by_skipped_trades")
    taken_top = (
        taken_symbols.sort_values(["count", "avg_return_pct"], ascending=[False, False]).head(15)
        if not taken_symbols.empty else pd.DataFrame()
    )
    skipped_top = (
        skipped_symbols.sort_values(["count", "avg_return_pct"], ascending=[False, False]).head(15)
        if not skipped_symbols.empty else pd.DataFrame()
    )

    symbol_compare = pd.DataFrame()
    if not taken_symbols.empty or not skipped_symbols.empty:
        if taken_symbols.empty:
            taken_cmp = pd.DataFrame(columns=["ticker", "taken_count", "taken_avg_return_pct"])
        else:
            taken_cmp = taken_symbols.rename(columns={
                "count": "taken_count",
                "avg_return_pct": "taken_avg_return_pct",
            })[["ticker", "taken_count", "taken_avg_return_pct"]]
        if skipped_symbols.empty:
            skipped_cmp = pd.DataFrame(columns=["ticker", "skipped_count", "skipped_avg_return_pct"])
        else:
            skipped_cmp = skipped_symbols.rename(columns={
                "count": "skipped_count",
                "avg_return_pct": "skipped_avg_return_pct",
            })[["ticker", "skipped_count", "skipped_avg_return_pct"]]
        symbol_compare = pd.merge(taken_cmp, skipped_cmp, on="ticker", how="outer")
        for fill_col in ["taken_count", "taken_avg_return_pct", "skipped_count", "skipped_avg_return_pct"]:
            if fill_col in symbol_compare.columns:
                symbol_compare[fill_col] = pd.to_numeric(symbol_compare[fill_col], errors="coerce").fillna(0)
        symbol_compare["skipped_minus_taken_avg_pct"] = (
            symbol_compare["skipped_avg_return_pct"] - symbol_compare["taken_avg_return_pct"]
        ).round(2)
        symbol_compare = symbol_compare.sort_values(
            ["skipped_count", "skipped_minus_taken_avg_pct"],
            ascending=[False, False],
        ).head(25)

    ranking_distribution = pd.DataFrame()
    ranking_note = "sim_day_rank is an internal replay rank based on realized return, not a live scanner rank."
    if "sim_day_rank" in ledger_df.columns:
        rank_bins = [0, 1, 3, 5, 10, np.inf]
        rank_labels = ["rank_1", "rank_2_3", "rank_4_5", "rank_6_10", "rank_11_plus"]
        rank_work = ledger_df.copy()
        rank_work["rank_bucket"] = pd.cut(
            pd.to_numeric(rank_work["sim_day_rank"], errors="coerce"),
            bins=rank_bins,
            labels=rank_labels,
        )
        ranking_distribution = (
            rank_work.groupby(["status", "rank_bucket"], observed=False)
            .agg(
                count=("ticker", "size"),
                avg_return_pct=("net_return_pct", "mean"),
            )
            .reset_index()
        )
        ranking_distribution["avg_return_pct"] = ranking_distribution["avg_return_pct"].round(2)
    else:
        ranking_note = "No entry ranking metadata exists in the input or simulation ledger."

    average_taken_return = taken_summary["avg_return_pct"]
    average_skipped_return = skipped_summary["avg_return_pct"]
    avg_return_gap = round(average_skipped_return - average_taken_return, 2)
    estimated_replacement_return_pct = 0.0
    estimated_replacement_pnl = 0.0
    global_replacement_return_pct = 0.0
    global_replacement_pnl = 0.0
    replacement_pairs = 0
    if not taken.empty and not skipped.empty:
        global_top_skipped = skipped.sort_values("net_return_pct", ascending=False)["net_return_pct"].reset_index(drop=True)
        global_weakest_taken = taken.sort_values("net_return_pct", ascending=True)["net_return_pct"].reset_index(drop=True)
        global_pairs = int(min(len(global_top_skipped), len(global_weakest_taken)))
        global_positive_deltas = (
            global_top_skipped.iloc[:global_pairs] - global_weakest_taken.iloc[:global_pairs]
        ).clip(lower=0)
        global_replacement_return_pct = round(float(global_positive_deltas.sum()), 2)
        global_avg_position_value = pd.to_numeric(
            taken.get("position_value", pd.Series(dtype=float)),
            errors="coerce",
        ).mean()
        if not pd.isna(global_avg_position_value):
            global_replacement_pnl = round(float((global_positive_deltas / 100.0 * global_avg_position_value).sum()), 2)

        taken_day = taken.assign(entry_day=pd.to_datetime(taken["entry_date"], errors="coerce").dt.normalize())
        skipped_day = skipped.assign(entry_day=pd.to_datetime(skipped["entry_date"], errors="coerce").dt.normalize())
        avg_position_value = pd.to_numeric(
            taken.get("position_value", pd.Series(dtype=float)),
            errors="coerce",
        ).mean()
        delta_pct_points: list[float] = []
        delta_pnl_values: list[float] = []
        for entry_day, skipped_group in skipped_day.groupby("entry_day"):
            taken_group = taken_day[taken_day["entry_day"] == entry_day].copy()
            if taken_group.empty:
                continue
            skipped_returns = (
                skipped_group.sort_values("net_return_pct", ascending=False)["net_return_pct"]
                .reset_index(drop=True)
            )
            weakest_taken_group = taken_group.sort_values("net_return_pct", ascending=True).reset_index(drop=True)
            pairs = int(min(len(skipped_returns), len(weakest_taken_group)))
            if pairs <= 0:
                continue
            for pair_idx in range(pairs):
                delta = float(skipped_returns.iloc[pair_idx] - weakest_taken_group.loc[pair_idx, "net_return_pct"])
                if delta <= 0:
                    continue
                replacement_pairs += 1
                delta_pct_points.append(delta)
                position_value = pd.to_numeric(
                    pd.Series([weakest_taken_group.loc[pair_idx, "position_value"]]),
                    errors="coerce",
                ).iloc[0]
                if pd.isna(position_value):
                    position_value = avg_position_value
                if not pd.isna(position_value):
                    delta_pnl_values.append(delta / 100.0 * float(position_value))
        estimated_replacement_return_pct = round(float(sum(delta_pct_points)), 2)
        estimated_replacement_pnl = round(float(sum(delta_pnl_values)), 2)

    repeated_strong_skips = pd.DataFrame()
    if not symbol_compare.empty:
        repeated_strong_skips = symbol_compare[
            (symbol_compare["skipped_count"] >= 3)
            & (symbol_compare["skipped_avg_return_pct"] > taken_summary["avg_return_pct"])
        ].head(10)

    rows: list[dict[str, Any]] = []
    for item in [taken_summary, skipped_summary]:
        rows.append({"section": "taken_vs_skipped_summary", **item})
    for reason, count in skip_breakdown.items():
        rows.append({"section": "skip_reason_breakdown", "label": reason, "count": count})
    for _, row in top_skip_dates.iterrows():
        rows.append({"section": "top_skipped_dates", **row.to_dict()})
    for _, row in taken_top.iterrows():
        rows.append({"section": "top_symbols_by_taken_trades", **row.to_dict()})
    for _, row in skipped_top.iterrows():
        rows.append({"section": "top_symbols_by_skipped_trades", **row.to_dict()})
    for _, row in symbol_compare.iterrows():
        rows.append({"section": "symbol_taken_vs_skipped", **row.to_dict()})
    for _, row in ranking_distribution.iterrows():
        rows.append({"section": "rank_distribution", **row.to_dict()})
    rows.append({
        "section": "opportunity_cost",
        "label": "avg_skipped_minus_avg_taken_return_pct",
        "value": avg_return_gap,
    })
    rows.append({
        "section": "opportunity_cost",
        "label": "same_day_estimated_missed_return_if_top_skipped_replaced_weakest_taken_pct_points",
        "value": estimated_replacement_return_pct,
    })
    rows.append({
        "section": "opportunity_cost",
        "label": "same_day_estimated_missed_pnl_if_top_skipped_replaced_weakest_taken",
        "value": estimated_replacement_pnl,
    })
    rows.append({
        "section": "opportunity_cost",
        "label": "global_hindsight_upper_bound_return_pct_points_not_live_executable",
        "value": global_replacement_return_pct,
    })
    rows.append({
        "section": "opportunity_cost",
        "label": "global_hindsight_upper_bound_pnl_not_live_executable",
        "value": global_replacement_pnl,
    })

    analysis_df = pd.DataFrame(rows)
    diagnostics = {
        "taken_summary": taken_summary,
        "skipped_summary": skipped_summary,
        "skip_breakdown": skip_breakdown,
        "top_skip_dates": top_skip_dates,
        "symbol_compare": symbol_compare,
        "repeated_strong_skips": repeated_strong_skips,
        "ranking_distribution": ranking_distribution,
        "ranking_note": ranking_note,
        "avg_return_gap": avg_return_gap,
        "estimated_replacement_return_pct": estimated_replacement_return_pct,
        "estimated_replacement_pnl": estimated_replacement_pnl,
        "global_replacement_return_pct": global_replacement_return_pct,
        "global_replacement_pnl": global_replacement_pnl,
        "replacement_pairs": replacement_pairs,
    }
    return analysis_df, diagnostics


def write_taken_vs_skipped_report(diagnostics: dict[str, Any]) -> None:
    report_path = OUTPUT_DIR / "taken_vs_skipped_report.md"
    taken = diagnostics["taken_summary"]
    skipped = diagnostics["skipped_summary"]
    skip_breakdown = diagnostics["skip_breakdown"]
    top_dates = diagnostics["top_skip_dates"]
    repeated = diagnostics["repeated_strong_skips"]

    if skipped["avg_return_pct"] > taken["avg_return_pct"]:
        interpretation = "Skipped trades had better average return than taken trades. Selection/ranking needs review."
    elif skipped["count"] and taken["count"]:
        interpretation = "Taken trades had better average return than skipped trades. Underperformance is more likely exposure, edge, or benchmark-relative strength than pure slot selection."
    else:
        interpretation = "Insufficient taken/skipped data for a strong interpretation."

    if skip_breakdown.get("skipped_due_to_duplicate_ticker", 0) > max(skip_breakdown.get("skipped_due_to_max_positions", 0), 0):
        interpretation += " Duplicate ticker skips dominate, so re-entry/cooldown logic deserves review."
    if not top_dates.empty and int(top_dates["skipped_count"].max()) >= 10:
        interpretation += " Skips are clustered on high-signal days, so daily candidate ranking is important."

    top_date_lines = []
    if not top_dates.empty:
        for _, row in top_dates.head(10).iterrows():
            top_date_lines.append(
                f"- {row['entry_date']}: {int(row['skipped_count'])} skipped, "
                f"avg skipped return {row['avg_skipped_return_pct']}%, "
                f"best skipped return {row['max_skipped_return_pct']}%"
            )
    else:
        top_date_lines.append("- No skipped-date clusters found.")

    repeated_lines = []
    if not repeated.empty:
        for _, row in repeated.iterrows():
            repeated_lines.append(
                f"- {row['ticker']}: {int(row['skipped_count'])} skipped, "
                f"skipped avg {row['skipped_avg_return_pct']}%, "
                f"taken avg {row['taken_avg_return_pct']}%"
            )
    else:
        repeated_lines.append("- No repeated strong skipped symbols crossed the current diagnostic threshold.")

    md = f"""# Taken vs Skipped Trade Diagnostics

## Purpose
Explain whether portfolio constraints skipped weak noise or accidentally blocked the better trades.

> [!WARNING]
> Research-only diagnostics. This report does not place orders, call broker/execution code, or mutate production JSON state.

## Taken vs Skipped Summary
| Group | Count | Win Rate | Avg Return | Median Return | Profit Factor | Avg Hold | Approx Total Return | Best | Worst |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Taken | {taken['count']} | {taken['win_rate_pct']}% | {taken['avg_return_pct']}% | {taken['median_return_pct']}% | {taken['profit_factor']} | {taken['avg_holding_days']} | {taken['total_approx_return_pct']}% | {taken['best_trade_pct']}% ({taken['best_trade_ticker']}) | {taken['worst_trade_pct']}% ({taken['worst_trade_ticker']}) |
| Skipped | {skipped['count']} | {skipped['win_rate_pct']}% | {skipped['avg_return_pct']}% | {skipped['median_return_pct']}% | {skipped['profit_factor']} | {skipped['avg_holding_days']} | {skipped['total_approx_return_pct']}% | {skipped['best_trade_pct']}% ({skipped['best_trade_ticker']}) | {skipped['worst_trade_pct']}% ({skipped['worst_trade_ticker']}) |

## Skip Reason Breakdown
- Skipped due to max positions: {skip_breakdown.get('skipped_due_to_max_positions', 0)}
- Skipped due to cash: {skip_breakdown.get('skipped_due_to_cash', 0)}
- Skipped due to duplicate ticker: {skip_breakdown.get('skipped_due_to_duplicate_ticker', 0)}
- Skipped due to missing data: {skip_breakdown.get('skipped_due_to_missing_data', 0)}
- Other: {skip_breakdown.get('other', 0)}

## Date Clustering
{os.linesep.join(top_date_lines)}

## Symbol-Level Opportunity Clues
{os.linesep.join(repeated_lines)}

## Ranking Weakness Check
{diagnostics['ranking_note']}

## Opportunity Cost Estimate
- Average skipped return: {skipped['avg_return_pct']}%
- Average taken return: {taken['avg_return_pct']}%
- Skipped minus taken average return: {diagnostics['avg_return_gap']} percentage points
- Same-day positive replacement pairs tested: {diagnostics['replacement_pairs']}
- Same-day estimated missed return if top skipped trades replaced weakest taken trades: {diagnostics['estimated_replacement_return_pct']} percentage points
- Same-day estimated missed PnL using replaced taken position values: INR {diagnostics['estimated_replacement_pnl']:,.2f}
- Global hindsight upper-bound missed return: {diagnostics['global_replacement_return_pct']} percentage points
- Global hindsight upper-bound missed PnL: INR {diagnostics['global_replacement_pnl']:,.2f}

## Interpretation
{interpretation}

## Limitation
The simulation uses a historical trade-list replay. Its `sim_day_rank` is based on realized return because no live candidate ranking metadata exists in the trade file. This is useful for diagnosing portfolio constraints, but it is not a live-executable ranking rule.
The global hindsight upper-bound replacement estimate is intentionally not live-executable; it only shows how much return dispersion exists between the best skipped trades and weakest taken trades.
"""

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md)


def write_report(
    summary: dict[str, Any],
    args: argparse.Namespace,
    diagnostics: dict[str, Any] | None = None,
) -> None:
    report_path = OUTPUT_DIR / "portfolio_simulation_report.md"
    benchmark_line = (
        f"{summary['benchmark_nifty_return_pct']}%"
        if not pd.isna(summary["benchmark_nifty_return_pct"]) else f"N/A ({summary['benchmark_note']})"
    )
    if diagnostics:
        taken_diag = diagnostics["taken_summary"]
        skipped_diag = diagnostics["skipped_summary"]
        if skipped_diag["avg_return_pct"] > taken_diag["avg_return_pct"]:
            diag_interpretation = "Skipped trades had higher average return than taken trades, so slot ranking/selection needs improvement."
        elif skipped_diag["count"] and taken_diag["count"]:
            diag_interpretation = "Taken trades had higher average return than skipped trades; the remaining issue is more likely signal edge, market exposure, or benchmark-relative strength."
        else:
            diag_interpretation = "Not enough taken/skipped rows to interpret selection quality."
        diagnostics_section = f"""
## 10. Taken vs Skipped Diagnostics
- Taken avg return: {taken_diag['avg_return_pct']}%
- Skipped avg return: {skipped_diag['avg_return_pct']}%
- Taken win rate: {taken_diag['win_rate_pct']}%
- Skipped win rate: {skipped_diag['win_rate_pct']}%
- Skips due to max positions: {diagnostics['skip_breakdown'].get('skipped_due_to_max_positions', 0)}
- Skips due to cash: {diagnostics['skip_breakdown'].get('skipped_due_to_cash', 0)}
- Skips due to duplicate ticker: {diagnostics['skip_breakdown'].get('skipped_due_to_duplicate_ticker', 0)}
- Same-day estimated missed PnL from top-skipped vs weakest-taken replacement: INR {diagnostics['estimated_replacement_pnl']:,.2f}
- Global hindsight upper-bound missed PnL: INR {diagnostics['global_replacement_pnl']:,.2f}

Interpretation: {diag_interpretation}

Detailed files:
- `reports/portfolio_simulation/taken_vs_skipped_analysis.csv`
- `reports/portfolio_simulation/taken_vs_skipped_report.md`
"""
    else:
        diagnostics_section = """
## 10. Taken vs Skipped Diagnostics
Not generated.
"""

    md = f"""# Portfolio Simulation Report

## 1. Purpose
Convert a raw research trade list into a constrained portfolio-level simulation with cash, slots, skipped trades, equity curve, drawdown, turnover, and benchmark context.

> [!WARNING]
> Research-only. This simulator does not place orders, call broker/execution code, or mutate production JSON state.

## 2. Assumptions
- Simulation mode: event-based cost-basis mark-to-market.
- Open positions are valued at entry notional until exit because the robustness trade log does not include daily close prices.
- Same-day candidates are ranked by available trade return, then ticker, then exit date. This is a trade-list replay convenience and can be optimistic versus a live scanner.
- Cost basis: `{summary['return_basis']}`.
- Costs applied: `{summary['costs_applied']}`.
- Round-trip friction used: `{summary['round_trip_friction_pct']}%`.

## 3. Input File Used
- `{args.input_file}`

## 4. Config ID Used
- `{args.config_id}`

## 5. Capital and Sizing Assumptions
- Initial capital: INR {summary['start_equity']:,.2f}
- Position size: {args.position_size_pct:.2f}% of current equity
- Max open positions: {args.max_open_positions}
- Cost bps per side: {args.cost_bps}
- Slippage bps per side: {args.slippage_bps}

## 6. Portfolio Summary
- End equity: INR {summary['end_equity']:,.2f}
- Total return: {summary['total_return_pct']}%
- CAGR: {summary['cagr_pct'] if not pd.isna(summary['cagr_pct']) else 'N/A'}%
- Win rate: {summary['win_rate_pct']}%
- Profit factor: {summary['profit_factor']}
- Trades loaded: {summary['trades_loaded']}
- Trades taken: {summary['trades_taken']}
- Trades skipped: {summary['trades_skipped_total']}

## 7. Drawdown Summary
- Max drawdown: {summary['max_drawdown_pct']}%
- Sharpe-like daily return metric: {summary['sharpe_like_daily']}
- Best month: {summary['best_month']} ({summary['best_month_return_pct']}%)
- Worst month: {summary['worst_month']} ({summary['worst_month_return_pct']}%)

## 8. Turnover / Cost Summary
- Turnover ratio: {summary['turnover_ratio']}
- Average exposure: {summary['avg_exposure_pct']}%
- Total friction cost: INR {summary['total_friction_cost']:,.2f}
- Max open positions used: {summary['max_open_positions_used']}
- Average open positions: {summary['avg_open_positions']}

## 9. Skipped Trade Analysis
- Slot constraint skips: {summary['skipped_slot']}
- Cash constraint skips: {summary['skipped_cash']}
- Duplicate ticker skips: {summary['skipped_duplicate']}

{diagnostics_section}

## 11. Comparison vs Raw Trade Metrics
- Raw trade count: {summary['raw_trade_count']}
- Raw average return per trade: {summary['raw_avg_return_pct']}%
- Raw win rate: {summary['raw_win_rate_pct']}%
- Raw profit factor: {summary['raw_profit_factor']}
- Portfolio return after constraints/costs: {summary['total_return_pct']}%

## 12. Benchmark Comparison
- NIFTY 50 return over same period: {benchmark_line}

## 13. Limitations
- This is not a tick-level or daily price mark-to-market simulator.
- Open position value is approximated at cost until the recorded exit.
- If the input trade list itself has survivorship or lookahead bias, this simulator does not remove it.
- Same-day ranking by realized trade return is useful for stress-testing portfolio constraints, but not a live-executable ranking rule.

## 14. Research-Only Disclaimer
This report is for research/backtest analysis only. It is not an execution instruction and does not alter Pool A, Pool B, broker state, or production JSON state.
"""

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md)


def clone_args(args: argparse.Namespace, **overrides: Any) -> argparse.Namespace:
    values = vars(args).copy()
    values.update(overrides)
    return argparse.Namespace(**values)


def run_portfolio_once(
    trades: pd.DataFrame,
    args: argparse.Namespace,
    normalization_warnings: list[str],
    benchmark_return: float | None = None,
    benchmark_note: str | None = None,
    fetch_benchmark: bool = True,
) -> dict[str, Any]:
    return_basis, apply_costs, friction_pct = infer_return_basis(trades, args)
    equity_df, ledger_df, skip_summary = simulate_portfolio(
        trades,
        args,
        return_basis,
        friction_pct,
    )

    if fetch_benchmark:
        start_date = equity_df["date"].min()
        end_date = equity_df["date"].max()
        benchmark_return, benchmark_note = fetch_benchmark_return(start_date, end_date)
    elif benchmark_note is None:
        benchmark_note = "Benchmark not fetched for this run"

    summary = build_summary(
        equity_df,
        ledger_df,
        trades,
        args,
        return_basis,
        apply_costs,
        friction_pct,
        skip_summary,
        benchmark_return,
        benchmark_note or "",
        normalization_warnings,
    )
    analysis_df, diagnostics = build_taken_vs_skipped_diagnostics(ledger_df, args)
    return {
        "equity_df": equity_df,
        "ledger_df": ledger_df,
        "summary": summary,
        "analysis_df": analysis_df,
        "diagnostics": diagnostics,
    }


def return_over_drawdown(total_return_pct: float, max_drawdown_pct: float) -> float:
    drawdown = abs(max_drawdown_pct)
    if drawdown <= 0:
        return np.nan
    return total_return_pct / drawdown


def markdown_table(df: pd.DataFrame, columns: list[str], max_rows: int = 5) -> str:
    if df.empty:
        return "_None._"
    trimmed = df.loc[:, columns].head(max_rows).copy()
    header = "| " + " | ".join(columns) + " |"
    separator = "| " + " | ".join(["---"] * len(columns)) + " |"
    rows = []
    for _, row in trimmed.iterrows():
        values = []
        for col in columns:
            value = row[col]
            if isinstance(value, float):
                values.append(f"{value:.2f}")
            else:
                values.append(str(value))
        rows.append("| " + " | ".join(values) + " |")
    return "\n".join([header, separator, *rows])


def write_sweep_report(
    sweep_df: pd.DataFrame,
    baseline_row: pd.Series,
    args: argparse.Namespace,
    benchmark_note: str,
) -> None:
    report_path = OUTPUT_DIR / "portfolio_parameter_sweep_report.md"
    best_return = sweep_df.sort_values("total_return_pct", ascending=False)
    best_risk_adjusted = sweep_df.sort_values("return_over_max_drawdown", ascending=False)
    lowest_turnover = sweep_df.sort_values(["turnover_ratio", "total_return_pct"], ascending=[True, False])
    beat_nifty = sweep_df[sweep_df["excess_return_vs_nifty_pct"] > 0].sort_values(
        "excess_return_vs_nifty_pct",
        ascending=False,
    )

    best_row = best_return.iloc[0]
    best_risk_row = best_risk_adjusted.iloc[0]
    exposure_helped = best_row["total_return_pct"] > baseline_row["total_return_pct"]
    drawdown_ratio = (
        abs(best_row["max_drawdown_pct"]) / abs(baseline_row["max_drawdown_pct"])
        if abs(baseline_row["max_drawdown_pct"]) > 0 else np.nan
    )
    beat_count = int(len(beat_nifty))

    if exposure_helped and beat_count:
        recommendation = (
            "Higher exposure improved the result and at least one sweep configuration beat NIFTY. "
            "Candidate settings deserve deeper walk-forward validation before any production change."
        )
    elif exposure_helped:
        recommendation = (
            "More exposure improved absolute return, but the strategy remained benchmark-inferior in this sweep. "
            "Exposure is part of the issue, but not the whole issue."
        )
    else:
        recommendation = (
            "Increasing exposure did not improve the best result versus baseline. "
            "The bottleneck is more likely signal quality, holding profile, or benchmark-relative participation."
        )

    if not pd.isna(drawdown_ratio) and drawdown_ratio > 1.5:
        recommendation += " The best-return configuration also expanded drawdown materially, so risk-adjusted settings should be preferred."

    md = f"""# Portfolio Parameter Sweep Report

## 1. Purpose
Test whether Config {args.config_id} underperformed NIFTY because the constrained portfolio was underexposed, or because the trade signal itself was benchmark-inferior.

> [!WARNING]
> Research-only. This sweep does not place orders, call broker/execution code, or mutate production JSON state.

## 2. Baseline Result
- Baseline position size: {baseline_row['position_size_pct']}%
- Baseline max open positions: {int(baseline_row['max_open_positions'])}
- Baseline max possible exposure: {baseline_row['max_possible_exposure_pct']}%
- Baseline total return: {baseline_row['total_return_pct']}%
- Baseline max drawdown: {baseline_row['max_drawdown_pct']}%
- Baseline avg exposure: {baseline_row['avg_exposure_pct']}%
- Baseline trades taken/skipped: {int(baseline_row['trades_taken'])} / {int(baseline_row['trades_skipped'])}
- NIFTY benchmark: {baseline_row['benchmark_nifty_return_pct']}% ({benchmark_note})

## 3. Best Total Return Configurations
{markdown_table(best_return, ['position_size_pct', 'max_open_positions', 'max_possible_exposure_pct', 'total_return_pct', 'max_drawdown_pct', 'avg_exposure_pct', 'trades_taken', 'excess_return_vs_nifty_pct'])}

## 4. Best Drawdown-Adjusted Configurations
{markdown_table(best_risk_adjusted, ['position_size_pct', 'max_open_positions', 'return_over_max_drawdown', 'total_return_pct', 'max_drawdown_pct', 'avg_exposure_pct', 'turnover_ratio'])}

## 5. Lowest Turnover Configurations
{markdown_table(lowest_turnover, ['position_size_pct', 'max_open_positions', 'turnover_ratio', 'total_return_pct', 'max_drawdown_pct', 'trades_taken', 'total_friction_cost'])}

## 6. Configurations That Beat NIFTY
{markdown_table(beat_nifty, ['position_size_pct', 'max_open_positions', 'total_return_pct', 'benchmark_nifty_return_pct', 'excess_return_vs_nifty_pct', 'max_drawdown_pct'], 10)}

## 7. Exposure Interpretation
- Sweep combinations tested: {len(sweep_df)}
- Best total return configuration: {best_row['position_size_pct']}% position size, {int(best_row['max_open_positions'])} slots.
- Best total return: {best_row['total_return_pct']}% with max drawdown {best_row['max_drawdown_pct']}%.
- Best drawdown-adjusted configuration: {best_risk_row['position_size_pct']}% position size, {int(best_risk_row['max_open_positions'])} slots.
- Best drawdown-adjusted score: {best_risk_row['return_over_max_drawdown']}.
- Configurations beating NIFTY: {beat_count}

## 8. Recommendation
{recommendation}

## 9. Limitations
- This sweep uses the same event-based cost-basis portfolio approximation as the base simulator.
- It changes only portfolio exposure and slot constraints, not the underlying strategy rules.
- If the source trade list contains hindsight, survivorship, or ranking bias, this sweep does not remove it.
- The benchmark comparison uses the same date range as the simulated trade list.
"""

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md)


def run_parameter_sweep(
    trades: pd.DataFrame,
    args: argparse.Namespace,
    normalization_warnings: list[str],
) -> tuple[pd.DataFrame, pd.Series]:
    start_date = trades["entry_date"].min().normalize()
    end_date = trades["exit_date"].max().normalize()
    benchmark_return, benchmark_note = fetch_benchmark_return(start_date, end_date)

    rows: list[dict[str, Any]] = []
    for position_size_pct in SWEEP_POSITION_SIZE_PCTS:
        for max_open_positions in SWEEP_MAX_OPEN_POSITIONS:
            sweep_args = clone_args(
                args,
                position_size_pct=position_size_pct,
                max_open_positions=max_open_positions,
            )
            result = run_portfolio_once(
                trades,
                sweep_args,
                normalization_warnings,
                benchmark_return=benchmark_return,
                benchmark_note=benchmark_note,
                fetch_benchmark=False,
            )
            summary = result["summary"]
            total_return = float(summary["total_return_pct"])
            max_drawdown = float(summary["max_drawdown_pct"])
            benchmark_value = summary["benchmark_nifty_return_pct"]
            excess_return = (
                total_return - float(benchmark_value)
                if not pd.isna(benchmark_value) else np.nan
            )
            rows.append({
                "config_id": args.config_id,
                "initial_capital": args.initial_capital,
                "position_size_pct": position_size_pct,
                "max_open_positions": max_open_positions,
                "max_possible_exposure_pct": min(round(position_size_pct * max_open_positions, 2), 100.0),
                "final_equity": summary["end_equity"],
                "total_return_pct": total_return,
                "cagr_pct": summary["cagr_pct"],
                "max_drawdown_pct": max_drawdown,
                "return_over_max_drawdown": round(return_over_drawdown(total_return, max_drawdown), 3),
                "trades_taken": summary["trades_taken"],
                "trades_skipped": summary["trades_skipped_total"],
                "avg_exposure_pct": summary["avg_exposure_pct"],
                "max_exposure_pct": summary["max_exposure_pct"],
                "turnover_ratio": summary["turnover_ratio"],
                "total_friction_cost": summary["total_friction_cost"],
                "benchmark_nifty_return_pct": benchmark_value,
                "excess_return_vs_nifty_pct": round(excess_return, 2) if not pd.isna(excess_return) else np.nan,
            })

    sweep_df = pd.DataFrame(rows)
    baseline_mask = (
        (sweep_df["position_size_pct"] == args.position_size_pct)
        & (sweep_df["max_open_positions"] == args.max_open_positions)
    )
    if baseline_mask.any():
        baseline_row = sweep_df[baseline_mask].iloc[0]
    else:
        default_mask = (
            (sweep_df["position_size_pct"] == 5.0)
            & (sweep_df["max_open_positions"] == 8)
        )
        baseline_row = sweep_df[default_mask].iloc[0] if default_mask.any() else sweep_df.iloc[0]

    sweep_out = OUTPUT_DIR / "portfolio_parameter_sweep.csv"
    sweep_df.to_csv(sweep_out, index=False)
    write_sweep_report(sweep_df, baseline_row, args, benchmark_note)
    return sweep_df, baseline_row


def write_walk_forward_report(walk_df: pd.DataFrame, args: argparse.Namespace) -> None:
    report_path = OUTPUT_DIR / "portfolio_walk_forward_report.md"
    if walk_df.empty:
        md = "# Portfolio Walk-Forward Yearly Report\n\nNo yearly rows were generated.\n"
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(md)
        return

    beat_mask = walk_df["beat_benchmark"] == "YES"
    years_tested = len(walk_df)
    years_beating = int(beat_mask.sum())
    best_year = walk_df.sort_values("total_return_pct", ascending=False).iloc[0]
    worst_year = walk_df.sort_values("total_return_pct", ascending=True).iloc[0]
    avg_return = float(walk_df["total_return_pct"].mean())
    avg_drawdown = float(walk_df["max_drawdown_pct"].mean())
    consistency_score = round((years_beating / years_tested) * 100.0, 2) if years_tested else 0.0
    positive_sum = float(walk_df.loc[walk_df["total_return_pct"] > 0, "total_return_pct"].sum())
    best_year_dominance = (
        round(float(best_year["total_return_pct"]) / positive_sum * 100.0, 2)
        if positive_sum > 0 and best_year["total_return_pct"] > 0 else 0.0
    )
    worst_drawdown = float(walk_df["max_drawdown_pct"].min())

    if worst_drawdown <= -25.0:
        interpretation = (
            "Risky: weak years carry large drawdowns, so higher exposure may be too aggressive without "
            "a stronger regime filter."
        )
        recommendation = "Downgrade risk or test defensive variants before considering production."
    elif best_year_dominance >= 50.0:
        interpretation = (
            "Partially fragile: it beats the benchmark in a majority of tested years, but the best year "
            "dominates the positive return pool. The edge may be period-dependent."
        )
        recommendation = "Keep as a shadow strategy and test adjacent configs plus broader market regimes."
    elif consistency_score >= 60.0:
        interpretation = (
            "Robust enough for continued shadow tracking: it beats the benchmark in most tested years "
            "without a catastrophic yearly drawdown under this approximation."
        )
        recommendation = "Keep as a shadow strategy and validate more configs before production changes."
    else:
        interpretation = (
            "Mixed: yearly returns are not dominated by one year, but benchmark consistency is not strong enough "
            "to call it robust yet."
        )
        recommendation = "Keep as shadow strategy and compare adjacent exposure settings."

    table_cols = [
        "year",
        "trades_available",
        "trades_taken",
        "total_return_pct",
        "max_drawdown_pct",
        "benchmark_return_pct",
        "excess_return_vs_benchmark",
        "beat_benchmark",
    ]

    md = f"""# Portfolio Walk-Forward Yearly Report

## 1. Purpose
Test whether Config {args.config_id} performance is consistent across calendar entry years or concentrated in one favorable period.

> [!WARNING]
> Research-only. This walk-forward analysis does not place orders, call broker/execution code, or mutate production JSON state.

## 2. Config Tested
- Initial capital per year: INR {args.initial_capital:,.2f}
- Position size: {args.position_size_pct:.2f}% of current equity
- Max open positions: {args.max_open_positions}
- Cost bps per side: {args.cost_bps}
- Slippage bps per side: {args.slippage_bps}
- Entry-year filtering: trades are grouped by `entry_date` calendar year.

## 3. Year-by-Year Table
{markdown_table(walk_df, table_cols, max_rows=len(walk_df))}

## 4. Years Beating NIFTY
- Years tested: {years_tested}
- Years beating benchmark: {years_beating}
- Consistency score: {consistency_score}%

## 5. Best Year
- Year: {int(best_year['year'])}
- Return: {best_year['total_return_pct']}%
- Benchmark: {best_year['benchmark_return_pct']}%
- Excess: {best_year['excess_return_vs_benchmark']}%

## 6. Worst Year
- Year: {int(worst_year['year'])}
- Return: {worst_year['total_return_pct']}%
- Benchmark: {worst_year['benchmark_return_pct']}%
- Excess: {worst_year['excess_return_vs_benchmark']}%

## 7. Average Annual Return
- Average annual return: {round(avg_return, 2)}%

## 8. Average Annual Max Drawdown
- Average annual max drawdown: {round(avg_drawdown, 2)}%

## 9. Consistency Score
- Benchmark beat rate: {consistency_score}%
- Best-year dominance of positive returns: {best_year_dominance}%

## 10. Interpretation
{interpretation}

## 11. Recommendation
{recommendation}

## 12. Limitations
- This is a yearly cohort replay, not a live retraining walk-forward model.
- Trades are selected by entry year but can exit after year-end if the source trade log does so.
- The latest calendar year may be partial if the source trade log does not contain a full year of observations.
- The simulator still uses event-based cost-basis mark-to-market because the source trade list does not contain daily price paths.
- This analysis changes only research reporting, not production Pool A or Pool B behavior.
"""

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md)


def run_walk_forward_yearly(
    trades: pd.DataFrame,
    args: argparse.Namespace,
    normalization_warnings: list[str],
) -> pd.DataFrame:
    years = sorted(pd.to_datetime(trades["entry_date"], errors="coerce").dt.year.dropna().astype(int).unique())
    rows: list[dict[str, Any]] = []
    for year in years:
        year_trades = trades[pd.to_datetime(trades["entry_date"], errors="coerce").dt.year == year].copy()
        if year_trades.empty:
            continue
        result = run_portfolio_once(year_trades, args, normalization_warnings, fetch_benchmark=True)
        equity_df = result["equity_df"]
        summary = result["summary"]
        total_return = float(summary["total_return_pct"])
        max_drawdown = float(summary["max_drawdown_pct"])
        benchmark_value = summary["benchmark_nifty_return_pct"]
        excess_return = (
            total_return - float(benchmark_value)
            if not pd.isna(benchmark_value) else np.nan
        )
        beat_benchmark = (
            "YES" if not pd.isna(excess_return) and excess_return > 0
            else "NO" if not pd.isna(excess_return)
            else "UNKNOWN"
        )
        rows.append({
            "year": year,
            "start_date": equity_df["date"].min().date().isoformat(),
            "end_date": equity_df["date"].max().date().isoformat(),
            "trades_available": len(year_trades),
            "trades_taken": summary["trades_taken"],
            "trades_skipped": summary["trades_skipped_total"],
            "final_equity": summary["end_equity"],
            "total_return_pct": total_return,
            "max_drawdown_pct": max_drawdown,
            "return_drawdown_score": round(return_over_drawdown(total_return, max_drawdown), 3),
            "avg_exposure_pct": summary["avg_exposure_pct"],
            "turnover_ratio": summary["turnover_ratio"],
            "friction_cost": summary["total_friction_cost"],
            "benchmark_return_pct": benchmark_value,
            "excess_return_vs_benchmark": round(excess_return, 2) if not pd.isna(excess_return) else np.nan,
            "beat_benchmark": beat_benchmark,
        })

    walk_df = pd.DataFrame(rows)
    walk_out = OUTPUT_DIR / "portfolio_walk_forward_yearly.csv"
    walk_df.to_csv(walk_out, index=False)
    write_walk_forward_report(walk_df, args)
    return walk_df


def regime_best_worst(analysis_df: pd.DataFrame, section: str) -> tuple[pd.Series | None, pd.Series | None]:
    subset = analysis_df[
        (analysis_df["section"] == section)
        & (analysis_df.get("status", "") == "TAKEN")
        & (pd.to_numeric(analysis_df.get("count", 0), errors="coerce") > 0)
    ].copy()
    if subset.empty:
        return None, None
    subset["avg_return_pct"] = pd.to_numeric(subset["avg_return_pct"], errors="coerce")
    return (
        subset.sort_values("avg_return_pct", ascending=False).iloc[0],
        subset.sort_values("avg_return_pct", ascending=True).iloc[0],
    )


def build_bad_year_regime_notes(enriched_ledger: pd.DataFrame, analysis_df: pd.DataFrame) -> list[str]:
    year_rows = analysis_df[
        (analysis_df["section"] == "trade_by_year")
        & (analysis_df.get("status", "") == "TAKEN")
    ].copy()
    if year_rows.empty:
        return ["No yearly taken-trade regime notes available."]
    year_rows["avg_return_pct"] = pd.to_numeric(year_rows["avg_return_pct"], errors="coerce")
    weak_years = year_rows[year_rows["avg_return_pct"] < 0].sort_values("avg_return_pct")
    if weak_years.empty:
        return ["No negative average-return taken-trade years in the regime ledger."]

    notes: list[str] = []
    taken = enriched_ledger[enriched_ledger["status"].isin(["TAKEN", "FORCED_CLOSED_AT_END"])].copy()
    for _, row in weak_years.iterrows():
        year = int(row["entry_year"])
        year_taken = taken[taken["entry_year"] == year]
        if year_taken.empty:
            continue
        dominant_trend = year_taken["trend_regime"].value_counts().idxmax()
        dominant_vol = year_taken["volatility_regime"].value_counts().idxmax()
        notes.append(
            f"- {year}: avg taken return {row['avg_return_pct']}%, "
            f"dominant trend `{dominant_trend}`, dominant volatility `{dominant_vol}`."
        )
    return notes or ["No bad-year regime overlap found."]


def activation_rule_candidates(analysis_df: pd.DataFrame) -> list[str]:
    trend_taken = analysis_df[
        (analysis_df["section"] == "trade_by_trend_regime")
        & (analysis_df.get("status", "") == "TAKEN")
    ].copy()
    vol_taken = analysis_df[
        (analysis_df["section"] == "trade_by_volatility_regime")
        & (analysis_df.get("status", "") == "TAKEN")
    ].copy()
    candidates: list[str] = []

    if not trend_taken.empty:
        trend_taken["avg_return_pct"] = pd.to_numeric(trend_taken["avg_return_pct"], errors="coerce")
        bull = trend_taken[trend_taken["trend_regime"] == "BULL_TREND"]
        bear = trend_taken[trend_taken["trend_regime"] == "BEAR_OR_CORRECTION"]
        if not bull.empty and not bear.empty and float(bear["avg_return_pct"].iloc[0]) < float(bull["avg_return_pct"].iloc[0]):
            candidates.append("Candidate: prefer/overweight entries when NIFTY is above SMA200 and SMA50.")
        if not bear.empty and float(bear["avg_return_pct"].iloc[0]) < 0:
            candidates.append("Candidate: avoid or reduce new entries during BEAR_OR_CORRECTION.")

    if not vol_taken.empty:
        vol_taken["avg_return_pct"] = pd.to_numeric(vol_taken["avg_return_pct"], errors="coerce")
        high = vol_taken[vol_taken["volatility_regime"] == "HIGH_VOL"]
        normal = vol_taken[vol_taken["volatility_regime"] == "NORMAL_VOL"]
        if not high.empty and not normal.empty and float(high["avg_return_pct"].iloc[0]) < float(normal["avg_return_pct"].iloc[0]):
            candidates.append("Candidate: reduce sizing during HIGH_VOL regimes.")
        low = vol_taken[vol_taken["volatility_regime"] == "LOW_VOL_COOLDOWN"]
        if not low.empty and not normal.empty and float(low["avg_return_pct"].iloc[0]) > float(normal["avg_return_pct"].iloc[0]):
            candidates.append("Candidate: allow normal sizing during LOW_VOL_COOLDOWN if trend regime is constructive.")

    if not candidates:
        candidates.append("No obvious activation rule candidate from this regime split yet.")
    return candidates


def write_regime_report(
    analysis_df: pd.DataFrame,
    enriched_ledger: pd.DataFrame,
    summary: dict[str, Any],
    args: argparse.Namespace,
    nifty_note: str,
) -> None:
    report_path = OUTPUT_DIR / "regime_conditioned_report.md"
    trend_best, trend_worst = regime_best_worst(analysis_df, "trade_by_trend_regime")
    vol_best, vol_worst = regime_best_worst(analysis_df, "trade_by_volatility_regime")
    trend_rows = analysis_df[analysis_df["section"] == "trade_by_trend_regime"].copy()
    vol_rows = analysis_df[analysis_df["section"] == "trade_by_volatility_regime"].copy()
    portfolio_trend = analysis_df[analysis_df["section"] == "portfolio_by_trend_regime"].copy()
    portfolio_vol = analysis_df[analysis_df["section"] == "portfolio_by_volatility_regime"].copy()
    bad_year_notes = build_bad_year_regime_notes(enriched_ledger, analysis_df)
    rule_candidates = activation_rule_candidates(analysis_df)

    def regime_label(row: pd.Series | None, col: str) -> str:
        if row is None:
            return "N/A"
        return f"{row[col]} ({row['avg_return_pct']}% avg, {int(row['count'])} trades)"

    md = f"""# Regime-Conditioned Portfolio Diagnostics

## 1. Purpose
Diagnose which NIFTY trend and volatility regimes help or hurt Config {args.config_id}, without changing any trading rule.

> [!WARNING]
> Research-only. This report does not place orders, call broker/execution code, or mutate production JSON state.

## 2. Methodology
- Portfolio config: {args.position_size_pct:.2f}% position size, {args.max_open_positions} max positions, INR {args.initial_capital:,.2f} initial capital.
- NIFTY features are calculated with rolling windows available at or before each entry date.
- Trend regime:
  - `BULL_TREND`: NIFTY close > SMA200 and > SMA50
  - `WEAK_BULL`: NIFTY close > SMA200 and <= SMA50
  - `BEAR_OR_CORRECTION`: NIFTY close < SMA200
- Volatility regime:
  - `HIGH_VOL`: vol20 / vol60 > 1.25
  - `LOW_VOL_COOLDOWN`: vol20 / vol60 < 0.85
  - `NORMAL_VOL`: otherwise
- NIFTY regime fetch status: {nifty_note}

## 3. Performance by NIFTY Trend Regime
{markdown_table(trend_rows, ['section', 'trend_regime', 'status', 'count', 'win_rate_pct', 'avg_return_pct', 'median_return_pct', 'profit_factor', 'portfolio_pnl_contribution'], 20)}

## 4. Performance by Volatility Regime
{markdown_table(vol_rows, ['section', 'volatility_regime', 'status', 'count', 'win_rate_pct', 'avg_return_pct', 'median_return_pct', 'profit_factor', 'portfolio_pnl_contribution'], 20)}

## 5. Best/Worst Regimes for Config 466
- Best trend regime: {regime_label(trend_best, 'trend_regime')}
- Worst trend regime: {regime_label(trend_worst, 'trend_regime')}
- Best volatility regime: {regime_label(vol_best, 'volatility_regime')}
- Worst volatility regime: {regime_label(vol_worst, 'volatility_regime')}

## 6. Bad Years vs Bad Regimes
{os.linesep.join(bad_year_notes)}

## 7. Portfolio-Level Regime Analysis
Trend-regime equity periods:

{markdown_table(portfolio_trend, ['section', 'trend_regime', 'days', 'compounded_equity_return_pct', 'min_drawdown_pct', 'avg_exposure_pct', 'avg_open_positions'], 20)}

Volatility-regime equity periods:

{markdown_table(portfolio_vol, ['section', 'volatility_regime', 'days', 'compounded_equity_return_pct', 'min_drawdown_pct', 'avg_exposure_pct', 'avg_open_positions'], 20)}

## 8. Suggested Activation Rule Candidates
{os.linesep.join(f"- {item}" for item in rule_candidates)}

These are diagnostics only. No activation rule has been implemented.

## 9. Limitations
- Regime labels use NIFTY daily data, not intraday state.
- This is an entry-date attribution and portfolio-period approximation, not causal proof.
- Breadth was not added unless already present in the trade log; no production breadth files were mutated.
- Portfolio equity remains event-based cost-basis mark-to-market because the source trade list lacks daily price paths.

## 10. Research-Only Disclaimer
This report is for backtest research only. It does not alter Pool A, Pool B, broker state, execution routing, or production JSON state.
"""

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md)


def run_regime_diagnostics(
    trades: pd.DataFrame,
    args: argparse.Namespace,
    normalization_warnings: list[str],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    result = run_portfolio_once(trades, args, normalization_warnings)
    equity_df = result["equity_df"]
    ledger_df = result["ledger_df"]
    summary = result["summary"]

    start_date = min(pd.to_datetime(trades["entry_date"]).min(), pd.to_datetime(equity_df["date"]).min())
    end_date = max(pd.to_datetime(trades["exit_date"]).max(), pd.to_datetime(equity_df["date"]).max())
    regime_df, nifty_note = fetch_nifty_regime_features(start_date, end_date)
    enriched = add_entry_regimes(ledger_df, regime_df)

    frames = [
        trade_group_metrics(enriched, ["trend_regime"], "trade_by_trend_regime"),
        trade_group_metrics(enriched, ["volatility_regime"], "trade_by_volatility_regime"),
        trade_group_metrics(enriched, ["entry_year"], "trade_by_year"),
        trade_group_metrics(enriched, ["entry_month"], "trade_by_month"),
        trade_group_metrics(enriched, ["trend_regime", "volatility_regime"], "trade_by_trend_and_volatility"),
        portfolio_regime_metrics(equity_df, regime_df, "trend_regime", "portfolio_by_trend_regime"),
        portfolio_regime_metrics(equity_df, regime_df, "volatility_regime", "portfolio_by_volatility_regime"),
    ]
    analysis_df = pd.concat([frame for frame in frames if not frame.empty], ignore_index=True)
    analysis_out = OUTPUT_DIR / "regime_conditioned_trade_analysis.csv"
    analysis_df.to_csv(analysis_out, index=False)
    write_regime_report(analysis_df, enriched, summary, args, nifty_note)

    trend_best, trend_worst = regime_best_worst(analysis_df, "trade_by_trend_regime")
    vol_best, vol_worst = regime_best_worst(analysis_df, "trade_by_volatility_regime")
    diagnostics = {
        "summary": summary,
        "nifty_note": nifty_note,
        "trend_best": trend_best,
        "trend_worst": trend_worst,
        "vol_best": vol_best,
        "vol_worst": vol_worst,
        "analysis_rows": len(analysis_df),
        "trend_groups": int(enriched["trend_regime"].nunique()) if "trend_regime" in enriched else 0,
        "volatility_groups": int(enriched["volatility_regime"].nunique()) if "volatility_regime" in enriched else 0,
    }
    return analysis_df, diagnostics


def build_regime_variant_trades(
    enriched_trades: pd.DataFrame,
    variant_name: str,
    base_position_size_pct: float,
) -> tuple[pd.DataFrame, str]:
    work = enriched_trades.copy()
    trend = work["trend_regime"]
    vol = work["volatility_regime"]

    if variant_name == "BASELINE_NO_FILTER":
        mask = pd.Series(True, index=work.index)
        description = "No entry filter; current portfolio simulator behavior."
    elif variant_name == "BULL_TREND_ONLY":
        mask = trend == "BULL_TREND"
        description = "Only allow entries when NIFTY is above SMA200 and SMA50."
    elif variant_name == "AVOID_BEAR_OR_CORRECTION":
        mask = trend != "BEAR_OR_CORRECTION"
        description = "Block entries when NIFTY is below SMA200."
    elif variant_name == "AVOID_HIGH_VOL":
        mask = vol != "HIGH_VOL"
        description = "Block entries when NIFTY vol20/vol60 is above 1.25."
    elif variant_name == "BULL_TREND_AND_AVOID_HIGH_VOL":
        mask = (trend == "BULL_TREND") & (vol != "HIGH_VOL")
        description = "Only allow BULL_TREND entries and block HIGH_VOL."
    elif variant_name == "LOW_VOL_COOLDOWN_ONLY":
        mask = vol == "LOW_VOL_COOLDOWN"
        description = "Only allow entries when NIFTY volatility is cooling down."
    elif variant_name == "CONSTRUCTIVE_TREND_OR_LOW_VOL":
        mask = (trend == "BULL_TREND") | ((vol == "LOW_VOL_COOLDOWN") & (trend != "BEAR_OR_CORRECTION"))
        description = "Allow BULL_TREND entries plus LOW_VOL_COOLDOWN when trend is not bearish."
    elif variant_name == "REDUCE_SIZE_HIGH_VOL":
        mask = pd.Series(True, index=work.index)
        work["position_size_pct_override"] = np.where(
            vol == "HIGH_VOL",
            base_position_size_pct * 0.5,
            base_position_size_pct,
        )
        description = "Allow all entries, but cut position size by 50% during HIGH_VOL."
    else:
        raise ValueError(f"Unknown regime filter variant: {variant_name}")

    return work[mask].copy(), description


def count_years_beating_benchmark(
    allowed_trades: pd.DataFrame,
    source_trades: pd.DataFrame,
    args: argparse.Namespace,
    normalization_warnings: list[str],
    regime_df: pd.DataFrame,
) -> tuple[int, int]:
    years = sorted(pd.to_datetime(source_trades["entry_date"], errors="coerce").dt.year.dropna().astype(int).unique())
    beat_count = 0
    tested_count = 0
    for year in years:
        source_year = source_trades[pd.to_datetime(source_trades["entry_date"], errors="coerce").dt.year == year]
        if source_year.empty:
            continue
        tested_count += 1
        year_start = pd.to_datetime(source_year["entry_date"]).min().normalize()
        year_end = pd.to_datetime(source_year["exit_date"]).max().normalize()
        benchmark_return, _ = benchmark_return_from_regime_features(regime_df, year_start, year_end)
        allowed_year = allowed_trades[pd.to_datetime(allowed_trades["entry_date"], errors="coerce").dt.year == year].copy()
        if allowed_year.empty:
            strategy_return = 0.0
        else:
            year_args = clone_args(
                args,
                simulation_start_date=year_start,
                simulation_end_date=year_end,
            )
            result = run_portfolio_once(
                allowed_year,
                year_args,
                normalization_warnings,
                benchmark_return=benchmark_return,
                benchmark_note="OK",
                fetch_benchmark=False,
            )
            strategy_return = float(result["summary"]["total_return_pct"])
        if benchmark_return is not None and strategy_return > benchmark_return:
            beat_count += 1
    return beat_count, tested_count


def write_regime_filter_sweep_report(sweep_df: pd.DataFrame, args: argparse.Namespace, nifty_note: str) -> None:
    report_path = OUTPUT_DIR / "regime_filter_sweep_report.md"
    baseline = sweep_df[sweep_df["variant"] == "BASELINE_NO_FILTER"].iloc[0]
    best_total = sweep_df.sort_values("total_return_pct", ascending=False).iloc[0]
    best_risk = sweep_df.sort_values("return_drawdown_score", ascending=False).iloc[0]
    lowest_drawdown = sweep_df.sort_values("max_drawdown_pct", ascending=False).iloc[0]
    best_excess = sweep_df.sort_values("excess_return_vs_benchmark", ascending=False).iloc[0]
    avoid_high_vol = sweep_df[sweep_df["variant"] == "AVOID_HIGH_VOL"].iloc[0]
    bull_only = sweep_df[sweep_df["variant"] == "BULL_TREND_ONLY"].iloc[0]
    reduce_high_vol = sweep_df[sweep_df["variant"] == "REDUCE_SIZE_HIGH_VOL"].iloc[0]

    rule_improved = best_total["total_return_pct"] > baseline["total_return_pct"]
    high_vol_helped = (
        avoid_high_vol["max_drawdown_pct"] > baseline["max_drawdown_pct"]
        or avoid_high_vol["total_return_pct"] > baseline["total_return_pct"]
    )
    bull_too_restrictive = (
        bull_only["trades_taken"] < baseline["trades_taken"] * 0.65
        or bull_only["total_return_pct"] < baseline["total_return_pct"]
    )
    reduced_better_than_blocking = (
        reduce_high_vol["total_return_pct"] >= avoid_high_vol["total_return_pct"]
        and reduce_high_vol["max_drawdown_pct"] >= avoid_high_vol["max_drawdown_pct"]
    )

    recommendation_bits = []
    if rule_improved:
        recommendation_bits.append(
            f"Rule-based activation improved the baseline: `{best_total['variant']}` produced "
            f"{best_total['total_return_pct']}% vs baseline {baseline['total_return_pct']}%."
        )
    else:
        recommendation_bits.append("None of the regime filters improved total return versus baseline.")

    if high_vol_helped:
        recommendation_bits.append(
            f"Blocking HIGH_VOL helped on at least one key metric: AVOID_HIGH_VOL returned "
            f"{avoid_high_vol['total_return_pct']}% with {avoid_high_vol['max_drawdown_pct']}% max drawdown."
        )
    else:
        recommendation_bits.append("Blocking HIGH_VOL did not clearly improve return or drawdown versus baseline.")

    if bull_too_restrictive:
        recommendation_bits.append("BULL_TREND_ONLY appears too restrictive or return-reducing versus baseline.")
    else:
        recommendation_bits.append("BULL_TREND_ONLY did not look obviously too restrictive in this replay.")

    if reduced_better_than_blocking:
        recommendation_bits.append("Reducing HIGH_VOL size looks better than fully blocking HIGH_VOL in this sweep.")
    else:
        recommendation_bits.append("Full HIGH_VOL blocking looks better than simple 50% HIGH_VOL size reduction.")

    table_cols = [
        "variant",
        "trades_allowed",
        "trades_taken",
        "total_return_pct",
        "max_drawdown_pct",
        "return_drawdown_score",
        "avg_exposure_pct",
        "turnover_ratio",
        "excess_return_vs_benchmark",
        "years_beating_benchmark",
    ]

    md = f"""# Regime Filter Sweep Report

## 1. Purpose
Test candidate NIFTY regime activation rules for Config {args.config_id} without implementing them in production.

> [!WARNING]
> Research-only. This sweep does not place orders, call broker/execution code, alter Pool A/B execution, or mutate production JSON state.

## 2. Baseline Comparison
- Baseline variant: `BASELINE_NO_FILTER`
- Position size: {args.position_size_pct:.2f}%
- Max open positions: {args.max_open_positions}
- Baseline return: {baseline['total_return_pct']}%
- Baseline max drawdown: {baseline['max_drawdown_pct']}%
- Baseline benchmark excess: {baseline['excess_return_vs_benchmark']}%
- NIFTY regime data status: {nifty_note}

## 3. Variant Table
{markdown_table(sweep_df, table_cols, max_rows=len(sweep_df))}

## 4. Best Total Return Variant
- `{best_total['variant']}`: {best_total['total_return_pct']}% return, {best_total['max_drawdown_pct']}% max drawdown.

## 5. Best Drawdown-Adjusted Variant
- `{best_risk['variant']}`: score {best_risk['return_drawdown_score']}, return {best_risk['total_return_pct']}%, max drawdown {best_risk['max_drawdown_pct']}%.

## 6. Lowest Drawdown Variant
- `{lowest_drawdown['variant']}`: max drawdown {lowest_drawdown['max_drawdown_pct']}%, return {lowest_drawdown['total_return_pct']}%.

## 7. Best Benchmark-Excess Variant
- `{best_excess['variant']}`: excess return {best_excess['excess_return_vs_benchmark']}%.

## 8. Recommendation
{os.linesep.join(f"- {item}" for item in recommendation_bits)}

No activation rule has been implemented. These are candidates for later validation only.

## 9. Research-Only Disclaimer
This report is for research/backtest reporting only. It does not alter live trading, broker routing, Pool A, Pool B, or production JSON state.
"""

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md)


def run_regime_filter_sweep(
    trades: pd.DataFrame,
    args: argparse.Namespace,
    normalization_warnings: list[str],
) -> pd.DataFrame:
    full_start = pd.to_datetime(trades["entry_date"]).min().normalize()
    full_end = pd.to_datetime(trades["exit_date"]).max().normalize()
    regime_df, nifty_note = fetch_nifty_regime_features(full_start, full_end)
    enriched = add_entry_regimes(trades, regime_df)
    benchmark_return, benchmark_note = benchmark_return_from_regime_features(regime_df, full_start, full_end)
    if benchmark_return is None:
        benchmark_return, benchmark_note = fetch_benchmark_return(full_start, full_end)

    rows: list[dict[str, Any]] = []
    for variant in REGIME_FILTER_VARIANTS:
        allowed, description = build_regime_variant_trades(enriched, variant, args.position_size_pct)
        blocked_count = len(enriched) - len(allowed)
        variant_args = clone_args(
            args,
            simulation_start_date=full_start,
            simulation_end_date=full_end,
        )
        result = run_portfolio_once(
            allowed,
            variant_args,
            normalization_warnings,
            benchmark_return=benchmark_return,
            benchmark_note=benchmark_note,
            fetch_benchmark=False,
        )
        summary = result["summary"]
        total_return = float(summary["total_return_pct"])
        max_drawdown = float(summary["max_drawdown_pct"])
        excess_return = (
            total_return - float(summary["benchmark_nifty_return_pct"])
            if not pd.isna(summary["benchmark_nifty_return_pct"]) else np.nan
        )
        years_beating, years_tested = count_years_beating_benchmark(
            allowed,
            enriched,
            args,
            normalization_warnings,
            regime_df,
        )
        rows.append({
            "variant": variant,
            "description": description,
            "trades_available": len(enriched),
            "trades_allowed": len(allowed),
            "trades_blocked_by_filter": blocked_count,
            "trades_taken": summary["trades_taken"],
            "trades_skipped": summary["trades_skipped_total"] + blocked_count,
            "simulator_skips_after_filter": summary["trades_skipped_total"],
            "final_equity": summary["end_equity"],
            "total_return_pct": total_return,
            "cagr_pct": summary["cagr_pct"],
            "max_drawdown_pct": max_drawdown,
            "return_drawdown_score": round(return_over_drawdown(total_return, max_drawdown), 3),
            "avg_exposure_pct": summary["avg_exposure_pct"],
            "turnover_ratio": summary["turnover_ratio"],
            "friction_cost": summary["total_friction_cost"],
            "benchmark_return_pct": summary["benchmark_nifty_return_pct"],
            "excess_return_vs_benchmark": round(excess_return, 2) if not pd.isna(excess_return) else np.nan,
            "years_beating_benchmark": years_beating,
            "years_tested": years_tested,
        })

    sweep_df = pd.DataFrame(rows)
    sweep_out = OUTPUT_DIR / "regime_filter_sweep.csv"
    sweep_df.to_csv(sweep_out, index=False)
    write_regime_filter_sweep_report(sweep_df, args, nifty_note)
    return sweep_df


def safe_profit_factor_from_returns(returns: pd.Series) -> float:
    returns = pd.to_numeric(returns, errors="coerce").dropna()
    if returns.empty:
        return 0.0
    value = calculate_profit_factor(returns)
    return 999.99 if math.isinf(value) else round(float(value), 3)


def environment_profile(regime_window: pd.DataFrame) -> dict[str, Any]:
    if regime_window.empty:
        return {
            "pct_days_above_sma200": np.nan,
            "pct_days_above_sma50": np.nan,
            "avg_nifty_return_20d_pct": np.nan,
            "avg_nifty_return_60d_pct": np.nan,
            "avg_realized_vol20": np.nan,
            "avg_vol20_vol60_ratio": np.nan,
            "high_vol_days": 0,
            "low_vol_cooldown_days": 0,
            "bull_trend_days": 0,
            "weak_bull_days": 0,
            "bear_or_correction_days": 0,
        }
    valid_sma200 = regime_window["nifty_sma200"].notna()
    valid_sma50 = regime_window["nifty_sma50"].notna()
    return {
        "pct_days_above_sma200": round(float((regime_window.loc[valid_sma200, "nifty_close"] > regime_window.loc[valid_sma200, "nifty_sma200"]).mean() * 100.0), 2)
        if valid_sma200.any() else np.nan,
        "pct_days_above_sma50": round(float((regime_window.loc[valid_sma50, "nifty_close"] > regime_window.loc[valid_sma50, "nifty_sma50"]).mean() * 100.0), 2)
        if valid_sma50.any() else np.nan,
        "avg_nifty_return_20d_pct": round(float(regime_window["nifty_return_20d_pct"].mean()), 2),
        "avg_nifty_return_60d_pct": round(float(regime_window["nifty_return_60d_pct"].mean()), 2),
        "avg_realized_vol20": round(float(regime_window["nifty_realized_vol20"].mean()), 2),
        "avg_vol20_vol60_ratio": round(float(regime_window["vol20_vol60_ratio"].mean()), 3),
        "high_vol_days": int((regime_window["volatility_regime"] == "HIGH_VOL").sum()),
        "low_vol_cooldown_days": int((regime_window["volatility_regime"] == "LOW_VOL_COOLDOWN").sum()),
        "bull_trend_days": int((regime_window["trend_regime"] == "BULL_TREND").sum()),
        "weak_bull_days": int((regime_window["trend_regime"] == "WEAK_BULL").sum()),
        "bear_or_correction_days": int((regime_window["trend_regime"] == "BEAR_OR_CORRECTION").sum()),
    }


def drawdown_loss_shape(taken: pd.DataFrame) -> str:
    if taken.empty or "net_pnl" not in taken.columns:
        return "INCONCLUSIVE"
    losses = pd.to_numeric(taken["net_pnl"], errors="coerce")
    losses = losses[losses < 0].abs().sort_values(ascending=False)
    if losses.empty:
        return "NO_CLOSED_LOSSES"
    top3_share = float(losses.head(3).sum() / losses.sum()) if losses.sum() > 0 else 0.0
    if len(losses) >= 8 and top3_share < 0.5:
        return "MANY_SMALL_LOSSES"
    if top3_share >= 0.6:
        return "FEW_LARGE_LOSSES"
    return "MIXED_LOSS_PROFILE"


def diagnose_losing_year(
    row: dict[str, Any],
    env: dict[str, Any],
    taken: pd.DataFrame,
    blocked_candidates: pd.DataFrame,
) -> list[str]:
    labels: list[str] = []
    strategy_return = float(row.get("total_return_pct", 0.0))
    benchmark_return = float(row.get("benchmark_return_pct", 0.0))
    avg_exposure = float(row.get("avg_exposure_pct", 0.0))
    max_drawdown = float(row.get("max_drawdown_pct", 0.0))
    avg_hold = float(row.get("avg_holding_days", 0.0))
    friction = float(row.get("friction_cost", 0.0))
    initial_capital = float(row.get("initial_capital", 500000.0))

    high_vol_days = int(env.get("high_vol_days", 0))
    weak_bull_days = int(env.get("weak_bull_days", 0))
    bear_days = int(env.get("bear_or_correction_days", 0))
    bull_days = int(env.get("bull_trend_days", 0))
    low_vol_days = int(env.get("low_vol_cooldown_days", 0))
    total_trend_days = max(high_vol_days + low_vol_days, 1)
    vol_ratio = env.get("avg_vol20_vol60_ratio", np.nan)
    above_sma200 = env.get("pct_days_above_sma200", np.nan)

    returns = pd.to_numeric(taken.get("net_return_pct", pd.Series(dtype=float)), errors="coerce").dropna()
    median_return = float(returns.median()) if not returns.empty else 0.0
    win_rate = float((returns > 0).mean() * 100.0) if not returns.empty else 0.0
    blocked_returns = pd.to_numeric(blocked_candidates.get("return_pct", pd.Series(dtype=float)), errors="coerce").dropna()

    if (
        (high_vol_days / total_trend_days > 0.30 or (not pd.isna(vol_ratio) and vol_ratio > 1.15))
        and strategy_return < benchmark_return
    ):
        labels.append("HIGH_VOL_FALSE_BREAKOUTS")
    if weak_bull_days > bull_days * 0.4 and median_return < 0:
        labels.append("CHOPPY_BREAKOUT_FAILURE")
    if benchmark_return > 5 and strategy_return < benchmark_return and avg_exposure < 65:
        labels.append("MARKET_GRIND_WITH_LOW_SIGNAL_CAPTURE")
    if not pd.isna(above_sma200) and above_sma200 < 45 and strategy_return < benchmark_return:
        labels.append("BENCHMARK_CONCENTRATION_ADVANTAGE")
    if avg_exposure < 45 and benchmark_return > strategy_return:
        labels.append("TOO_LOW_EXPOSURE")
    if avg_exposure > 85 and max_drawdown < -18:
        labels.append("TOO_HIGH_EXPOSURE")
    if avg_hold < 25 and benchmark_return > strategy_return:
        labels.append("EXIT_TOO_EARLY")
    if friction / initial_capital > 0.025 and strategy_return < benchmark_return:
        labels.append("COST_DRAG")
    if bear_days > bull_days and strategy_return < benchmark_return:
        labels.append("BENCHMARK_CONCENTRATION_ADVANTAGE")
    if not blocked_returns.empty and blocked_returns.mean() > (returns.mean() if not returns.empty else 0.0) + 2:
        labels.append("SECTOR_LEADERSHIP_MISSED")
    if win_rate < 35 and median_return < 0 and "CHOPPY_BREAKOUT_FAILURE" not in labels:
        labels.append("CHOPPY_BREAKOUT_FAILURE")
    if not labels:
        labels.append("INCONCLUSIVE")
    return sorted(set(labels))


def recommendations_for_labels(labels: list[str]) -> list[str]:
    recs: list[str] = []
    if "HIGH_VOL_FALSE_BREAKOUTS" in labels:
        recs.append("Keep the HIGH_VOL block and test stricter volatility thresholds.")
    if "CHOPPY_BREAKOUT_FAILURE" in labels:
        recs.append("Add breadth confirmation or stronger relative-strength ranking before allowing breakout entries.")
    if "MARKET_GRIND_WITH_LOW_SIGNAL_CAPTURE" in labels:
        recs.append("Build a complementary trend-following / index exposure model for broad grind-up years.")
    if "SECTOR_LEADERSHIP_MISSED" in labels:
        recs.append("Build a sector rotation model so breakout exposure follows market leadership.")
    if "BENCHMARK_CONCENTRATION_ADVANTAGE" in labels:
        recs.append("Compare against a benchmark-concentration proxy and consider index overlay when leadership is narrow.")
    if "TOO_LOW_EXPOSURE" in labels:
        recs.append("Test slightly higher exposure only inside confirmed constructive regimes.")
    if "TOO_HIGH_EXPOSURE" in labels:
        recs.append("Reduce exposure during fragile regimes before changing entries or exits.")
    if "EXIT_TOO_EARLY" in labels:
        recs.append("Test exit-ladder variants, but do not modify production exits yet.")
    if "COST_DRAG" in labels:
        recs.append("Reduce turnover or require stronger signal quality to offset friction.")
    if not recs:
        recs.append("Keep Config 466 in shadow mode and gather more evidence before modifying rules.")
    return recs


def append_forensic_rows(rows: list[dict[str, Any]], section: str, year: int, data: dict[str, Any]) -> None:
    for key, value in data.items():
        rows.append({"section": section, "year": year, "metric": key, "value": value})


def write_losing_year_forensics_report(
    yearly_df: pd.DataFrame,
    forensics_df: pd.DataFrame,
    losing_years: list[int],
    args: argparse.Namespace,
    variant_description: str,
) -> None:
    report_path = OUTPUT_DIR / "losing_year_forensics_report.md"
    yearly_table = markdown_table(
        yearly_df,
        ["year", "total_return_pct", "benchmark_return_pct", "excess_return_pct", "max_drawdown_pct", "trades_taken", "avg_exposure_pct"],
        max_rows=len(yearly_df),
    )
    sections: list[str] = []
    for year in losing_years:
        year_rows = forensics_df[forensics_df["year"] == year]
        env = year_rows[year_rows["section"] == "environment"].set_index("metric")["value"].to_dict()
        trade = year_rows[year_rows["section"] == "trade_behavior"].set_index("metric")["value"].to_dict()
        labels = year_rows[year_rows["section"] == "diagnosis_labels"]["value"].tolist()
        recs = year_rows[year_rows["section"] == "recommendations"]["value"].tolist()
        month_rows = year_rows[year_rows["section"] == "month_pnl"].head(12)
        symbol_rows = year_rows[year_rows["section"] == "symbol_pnl"].head(10)
        lag_rows = year_rows[year_rows["section"] == "nifty_up_strategy_lag_month"].head(10)

        sections.append(f"""## Losing Year {year}

### Environment Profile
- Days above SMA200: {env.get('pct_days_above_sma200', 'N/A')}%
- Days above SMA50: {env.get('pct_days_above_sma50', 'N/A')}%
- Avg NIFTY 20D return: {env.get('avg_nifty_return_20d_pct', 'N/A')}%
- Avg NIFTY 60D return: {env.get('avg_nifty_return_60d_pct', 'N/A')}%
- Avg realized vol20: {env.get('avg_realized_vol20', 'N/A')}
- Avg vol20/vol60 ratio: {env.get('avg_vol20_vol60_ratio', 'N/A')}
- HIGH_VOL days: {env.get('high_vol_days', 'N/A')}
- LOW_VOL_COOLDOWN days: {env.get('low_vol_cooldown_days', 'N/A')}
- BULL_TREND days: {env.get('bull_trend_days', 'N/A')}
- WEAK_BULL days: {env.get('weak_bull_days', 'N/A')}
- BEAR_OR_CORRECTION days: {env.get('bear_or_correction_days', 'N/A')}

### Trade Behavior
- Win rate: {trade.get('win_rate_pct', 'N/A')}%
- Profit factor: {trade.get('profit_factor', 'N/A')}
- Avg trade return: {trade.get('avg_trade_return_pct', 'N/A')}%
- Median trade return: {trade.get('median_trade_return_pct', 'N/A')}%
- Avg holding period: {trade.get('avg_holding_days', 'N/A')} days
- Loss shape: {trade.get('loss_shape', 'N/A')}

### Symbols Contributing / Hurting Most
{markdown_table(symbol_rows.rename(columns={'metric': 'symbol', 'value': 'net_pnl'}), ['symbol', 'net_pnl'], 10)}

### Month-by-Month PnL
{markdown_table(month_rows.rename(columns={'metric': 'month', 'value': 'net_pnl'}), ['month', 'net_pnl'], 12)}

### Months Where NIFTY Gained But Strategy Lagged
{markdown_table(lag_rows.rename(columns={'metric': 'month', 'value': 'strategy_minus_nifty_pct'}), ['month', 'strategy_minus_nifty_pct'], 10)}

### Diagnosis Labels
{os.linesep.join(f"- {label}" for label in labels)}

### Recommendation
{os.linesep.join(f"- {rec}" for rec in recs)}
""")

    if not sections:
        sections.append("No losing years were found for the selected variant.")

    md = f"""# Losing-Year Environment Forensics

## 1. Purpose
Identify why a regime-filtered Config {args.config_id} variant lost to NIFTY in any calendar year.

> [!WARNING]
> Research-only. This report does not place orders, call broker/execution code, alter Pool A/B execution, or mutate production JSON state.

## 2. Variant Tested
- Variant: `{args.variant}`
- Description: {variant_description}
- Position size: {args.position_size_pct:.2f}%
- Max open positions: {args.max_open_positions}

## 3. Yearly Comparison Table
{yearly_table}

## 4. Losing Year(s)
{", ".join(str(year) for year in losing_years) if losing_years else "None"}

{os.linesep.join(sections)}

## Missed Leadership Analysis
Full NIFTY constituent/sector leadership was not reconstructed in this run. The report uses the research trade log as a proxy for available candidates and documents blocked/skipped high-return candidates where available.

## Should Config 466 Be Improved Or Paired?
If the losing-year labels show market grind or concentration advantage, Config 466 should be paired with a complementary trend-following/index exposure or sector rotation model rather than overfitted. If labels show high-vol false breakouts, improve the activation filter rather than the core breakout entry.

## Proposed Next Model
The most useful complement is a market/sector trend-following allocation model that can participate in broad grind-up or concentrated benchmark leadership years when 52-week breakout candidates are sparse.

## Research-Only Disclaimer
This is backtest research only. No production trading rule, broker route, Pool A logic, Pool B logic, or production JSON state was changed.
"""

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md)


def run_losing_year_forensics(
    trades: pd.DataFrame,
    args: argparse.Namespace,
    normalization_warnings: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame, list[int]]:
    if args.variant not in REGIME_FILTER_VARIANTS:
        raise ValueError(f"Unknown variant {args.variant}. Valid variants: {', '.join(REGIME_FILTER_VARIANTS)}")

    full_start = pd.to_datetime(trades["entry_date"]).min().normalize()
    full_end = pd.to_datetime(trades["exit_date"]).max().normalize()
    regime_df, _ = fetch_nifty_regime_features(full_start, full_end)
    enriched = add_entry_regimes(trades, regime_df)
    allowed_all, variant_description = build_regime_variant_trades(enriched, args.variant, args.position_size_pct)

    yearly_rows: list[dict[str, Any]] = []
    forensic_rows: list[dict[str, Any]] = []
    losing_years: list[int] = []
    years = sorted(pd.to_datetime(enriched["entry_date"], errors="coerce").dt.year.dropna().astype(int).unique())

    for year in years:
        source_year = enriched[pd.to_datetime(enriched["entry_date"], errors="coerce").dt.year == year].copy()
        allowed_year = allowed_all[pd.to_datetime(allowed_all["entry_date"], errors="coerce").dt.year == year].copy()
        if source_year.empty:
            continue
        year_start = pd.to_datetime(source_year["entry_date"]).min().normalize()
        year_end = pd.to_datetime(source_year["exit_date"]).max().normalize()
        benchmark_return, benchmark_note = benchmark_return_from_regime_features(regime_df, year_start, year_end)
        if benchmark_return is None:
            benchmark_return, benchmark_note = fetch_benchmark_return(year_start, year_end)

        if allowed_year.empty:
            result = None
            summary = {
                "total_return_pct": 0.0,
                "max_drawdown_pct": 0.0,
                "trades_taken": 0,
                "trades_skipped_total": 0,
                "avg_exposure_pct": 0.0,
                "turnover_ratio": 0.0,
                "total_friction_cost": 0.0,
                "win_rate_pct": 0.0,
                "profit_factor": 0.0,
                "avg_holding_days": 0.0,
            }
            ledger_df = pd.DataFrame()
            equity_df = pd.DataFrame()
        else:
            year_args = clone_args(args, simulation_start_date=year_start, simulation_end_date=year_end)
            result = run_portfolio_once(
                allowed_year,
                year_args,
                normalization_warnings,
                benchmark_return=benchmark_return,
                benchmark_note=benchmark_note,
                fetch_benchmark=False,
            )
            summary = result["summary"]
            ledger_df = result["ledger_df"]
            equity_df = result["equity_df"]

        total_return = float(summary["total_return_pct"])
        benchmark_value = float(benchmark_return) if benchmark_return is not None else np.nan
        excess = total_return - benchmark_value if not pd.isna(benchmark_value) else np.nan
        yearly_row = {
            "year": year,
            "strategy_return_pct": round(total_return, 2),
            "total_return_pct": round(total_return, 2),
            "benchmark_return_pct": round(benchmark_value, 2) if not pd.isna(benchmark_value) else np.nan,
            "excess_return_pct": round(excess, 2) if not pd.isna(excess) else np.nan,
            "max_drawdown_pct": summary["max_drawdown_pct"],
            "trades_available": len(source_year),
            "trades_allowed": len(allowed_year),
            "trades_taken": summary["trades_taken"],
            "trades_skipped": summary["trades_skipped_total"] + (len(source_year) - len(allowed_year)),
            "avg_exposure_pct": summary["avg_exposure_pct"],
            "turnover_ratio": summary["turnover_ratio"],
            "friction_cost": summary["total_friction_cost"],
            "benchmark_note": benchmark_note,
        }
        yearly_rows.append(yearly_row)

        if not pd.isna(excess) and excess < 0:
            losing_years.append(year)
            taken = ledger_df[ledger_df.get("status", pd.Series(dtype=str)).isin(["TAKEN", "FORCED_CLOSED_AT_END"])].copy()
            returns = pd.to_numeric(taken.get("net_return_pct", pd.Series(dtype=float)), errors="coerce").dropna()
            env_window = regime_df[(regime_df["date"] >= year_start) & (regime_df["date"] <= year_end)].copy()
            env = environment_profile(env_window)
            blocked_candidates = source_year[~source_year.index.isin(allowed_year.index)].copy()
            loss_shape = drawdown_loss_shape(taken)

            trade_behavior = {
                "win_rate_pct": round(float((returns > 0).mean() * 100.0), 2) if len(returns) else 0.0,
                "profit_factor": safe_profit_factor_from_returns(returns),
                "avg_trade_return_pct": round(float(returns.mean()), 2) if len(returns) else 0.0,
                "median_trade_return_pct": round(float(returns.median()), 2) if len(returns) else 0.0,
                "avg_holding_days": round(float(pd.to_numeric(taken.get("holding_days", pd.Series(dtype=float)), errors="coerce").mean()), 2)
                if not taken.empty else 0.0,
                "loss_shape": loss_shape,
            }
            append_forensic_rows(forensic_rows, "year_summary", year, yearly_row)
            append_forensic_rows(forensic_rows, "environment", year, env)
            append_forensic_rows(forensic_rows, "trade_behavior", year, trade_behavior)

            if not taken.empty:
                best_trade = taken.sort_values("net_return_pct", ascending=False).head(3)
                worst_trade = taken.sort_values("net_return_pct", ascending=True).head(3)
                for _, item in best_trade.iterrows():
                    forensic_rows.append({
                        "section": "best_taken_trade",
                        "year": year,
                        "metric": item["ticker"],
                        "value": item["net_return_pct"],
                        "extra": item.get("actual_exit_date", ""),
                    })
                for _, item in worst_trade.iterrows():
                    forensic_rows.append({
                        "section": "worst_taken_trade",
                        "year": year,
                        "metric": item["ticker"],
                        "value": item["net_return_pct"],
                        "extra": item.get("actual_exit_date", ""),
                    })
                symbol_pnl = (
                    taken.groupby("ticker")["net_pnl"].sum().sort_values(ascending=False)
                )
                for ticker, pnl in pd.concat([symbol_pnl.head(5), symbol_pnl.tail(5)]).items():
                    forensic_rows.append({"section": "symbol_pnl", "year": year, "metric": ticker, "value": round(float(pnl), 2)})

                month_pnl = taken.copy()
                month_pnl["exit_month"] = pd.to_datetime(month_pnl["actual_exit_date"], errors="coerce").dt.strftime("%Y-%m")
                month_group = month_pnl.groupby("exit_month")["net_pnl"].sum().sort_index()
                for month, pnl in month_group.items():
                    forensic_rows.append({"section": "month_pnl", "year": year, "metric": month, "value": round(float(pnl), 2)})

            if not equity_df.empty and not env_window.empty:
                equity_month = (
                    equity_df.set_index("date")["total_equity"].resample("ME").last().pct_change().dropna() * 100.0
                )
                nifty_month = (
                    env_window.set_index("date")["nifty_close"].resample("ME").last().pct_change().dropna() * 100.0
                )
                month_compare = pd.DataFrame({"strategy": equity_month, "nifty": nifty_month}).dropna()
                lag_months = month_compare[(month_compare["nifty"] > 0) & (month_compare["strategy"] < month_compare["nifty"])]
                for month, item in lag_months.iterrows():
                    forensic_rows.append({
                        "section": "nifty_up_strategy_lag_month",
                        "year": year,
                        "metric": month.strftime("%Y-%m"),
                        "value": round(float(item["strategy"] - item["nifty"]), 2),
                        "extra": f"strategy={item['strategy']:.2f}, nifty={item['nifty']:.2f}",
                    })

            if not blocked_candidates.empty:
                blocked_returns = pd.to_numeric(blocked_candidates["return_pct"], errors="coerce")
                top_blocked = blocked_candidates.assign(return_pct=blocked_returns).sort_values("return_pct", ascending=False).head(5)
                for _, item in top_blocked.iterrows():
                    forensic_rows.append({
                        "section": "missed_candidate_proxy",
                        "year": year,
                        "metric": item["ticker"],
                        "value": round(float(item["return_pct"]), 2),
                        "extra": "blocked_by_variant_filter",
                    })
            else:
                forensic_rows.append({
                    "section": "missed_leadership_limitation",
                    "year": year,
                    "metric": "full_universe_leadership",
                    "value": "not_reconstructed",
                    "extra": "Only research trade-log candidates were available.",
                })

            labels = diagnose_losing_year(yearly_row, env, taken, blocked_candidates)
            for label in labels:
                forensic_rows.append({"section": "diagnosis_labels", "year": year, "metric": "label", "value": label})
            for rec in recommendations_for_labels(labels):
                forensic_rows.append({"section": "recommendations", "year": year, "metric": "recommendation", "value": rec})

    yearly_df = pd.DataFrame(yearly_rows)
    forensics_df = pd.DataFrame(forensic_rows)
    combined = pd.concat([
        yearly_df.assign(section="yearly_comparison").rename(columns={"year": "year"}),
        forensics_df,
    ], ignore_index=True, sort=False)
    combined.to_csv(OUTPUT_DIR / "losing_year_forensics.csv", index=False)
    write_losing_year_forensics_report(yearly_df, forensics_df, losing_years, args, variant_description)
    return yearly_df, forensics_df, losing_years


def main() -> None:
    args = apply_mode_defaults(parse_args())
    ensure_output_dir()

    input_path = Path(args.input_file)
    trades, normalization_warnings = load_trades(input_path, args.config_id)

    if args.losing_year_forensics:
        yearly_df, forensics_df, losing_years = run_losing_year_forensics(
            trades,
            args,
            normalization_warnings,
        )
        print("=" * 80)
        print(" Quant Sniper v8 - Losing-Year Environment Forensics")
        print("=" * 80)
        print(f"Input trades loaded       : {len(trades):,}")
        print(f"Variant tested            : {args.variant}")
        print(f"Years tested              : {len(yearly_df):,}")
        print(f"Losing years              : {', '.join(str(year) for year in losing_years) if losing_years else 'None'}")
        if losing_years:
            first_loss = yearly_df[yearly_df["year"] == losing_years[0]].iloc[0]
            print(
                "First losing year         : "
                f"{int(first_loss['year'])} -> "
                f"{first_loss['total_return_pct']:.2f}% vs "
                f"{first_loss['benchmark_return_pct']:.2f}%"
            )
        print("-" * 80)
        print(f"Forensics CSV             : {OUTPUT_DIR / 'losing_year_forensics.csv'}")
        print(f"Forensics report          : {OUTPUT_DIR / 'losing_year_forensics_report.md'}")
        print("=" * 80)
        return

    if args.regime_filter_sweep:
        sweep_df = run_regime_filter_sweep(trades, args, normalization_warnings)
        best_total = sweep_df.sort_values("total_return_pct", ascending=False).iloc[0]
        best_risk = sweep_df.sort_values("return_drawdown_score", ascending=False).iloc[0]
        lowest_drawdown = sweep_df.sort_values("max_drawdown_pct", ascending=False).iloc[0]
        beat_count = int((sweep_df["excess_return_vs_benchmark"] > 0).sum())

        print("=" * 80)
        print(" Quant Sniper v8 - Regime Filter Sweep")
        print("=" * 80)
        print(f"Input trades loaded       : {len(trades):,}")
        print(f"Variants tested           : {len(sweep_df):,}")
        print(
            "Best total return         : "
            f"{best_total['variant']} -> {best_total['total_return_pct']:.2f}%"
        )
        print(
            "Best return/DD            : "
            f"{best_risk['variant']} -> {best_risk['return_drawdown_score']:.3f}"
        )
        print(
            "Lowest drawdown           : "
            f"{lowest_drawdown['variant']} -> {lowest_drawdown['max_drawdown_pct']:.2f}%"
        )
        print(f"Variants beating NIFTY    : {beat_count}")
        print("-" * 80)
        print(f"Regime filter CSV         : {OUTPUT_DIR / 'regime_filter_sweep.csv'}")
        print(f"Regime filter report      : {OUTPUT_DIR / 'regime_filter_sweep_report.md'}")
        print("=" * 80)
        return

    if args.regime_diagnostics:
        analysis_df, diagnostics = run_regime_diagnostics(trades, args, normalization_warnings)
        trend_best = diagnostics["trend_best"]
        trend_worst = diagnostics["trend_worst"]
        vol_best = diagnostics["vol_best"]
        vol_worst = diagnostics["vol_worst"]

        print("=" * 80)
        print(" Quant Sniper v8 - Regime-Conditioned Portfolio Diagnostics")
        print("=" * 80)
        print(f"Input trades loaded       : {len(trades):,}")
        print(f"Portfolio return          : {diagnostics['summary']['total_return_pct']:.2f}%")
        print(f"Portfolio max drawdown    : {diagnostics['summary']['max_drawdown_pct']:.2f}%")
        print(f"Trend regime groups       : {diagnostics['trend_groups']}")
        print(f"Volatility regime groups  : {diagnostics['volatility_groups']}")
        if trend_best is not None:
            print(f"Best trend regime         : {trend_best['trend_regime']} ({trend_best['avg_return_pct']}% avg)")
        if trend_worst is not None:
            print(f"Worst trend regime        : {trend_worst['trend_regime']} ({trend_worst['avg_return_pct']}% avg)")
        if vol_best is not None:
            print(f"Best volatility regime    : {vol_best['volatility_regime']} ({vol_best['avg_return_pct']}% avg)")
        if vol_worst is not None:
            print(f"Worst volatility regime   : {vol_worst['volatility_regime']} ({vol_worst['avg_return_pct']}% avg)")
        print(f"NIFTY regime data         : {diagnostics['nifty_note']}")
        print("-" * 80)
        print(f"Regime analysis CSV       : {OUTPUT_DIR / 'regime_conditioned_trade_analysis.csv'}")
        print(f"Regime report             : {OUTPUT_DIR / 'regime_conditioned_report.md'}")
        print("=" * 80)
        return

    if args.walk_forward:
        walk_df = run_walk_forward_yearly(trades, args, normalization_warnings)
        beat_count = int((walk_df["beat_benchmark"] == "YES").sum()) if not walk_df.empty else 0
        best_year = walk_df.sort_values("total_return_pct", ascending=False).iloc[0] if not walk_df.empty else None
        worst_year = walk_df.sort_values("total_return_pct", ascending=True).iloc[0] if not walk_df.empty else None
        consistency = round((beat_count / len(walk_df)) * 100.0, 2) if len(walk_df) else 0.0

        print("=" * 80)
        print(" Quant Sniper v8 - Portfolio Walk-Forward Yearly Analysis")
        print("=" * 80)
        print(f"Input trades loaded       : {len(trades):,}")
        print(f"Years tested              : {len(walk_df):,}")
        print(f"Config tested             : {args.position_size_pct:.2f}% size / {args.max_open_positions} slots")
        print(f"Years beating benchmark   : {beat_count}")
        print(f"Consistency score         : {consistency:.2f}%")
        if best_year is not None:
            print(
                "Best year                 : "
                f"{int(best_year['year'])} -> {best_year['total_return_pct']:.2f}%"
            )
        if worst_year is not None:
            print(
                "Worst year                : "
                f"{int(worst_year['year'])} -> {worst_year['total_return_pct']:.2f}%"
            )
        print("-" * 80)
        print(f"Walk-forward CSV          : {OUTPUT_DIR / 'portfolio_walk_forward_yearly.csv'}")
        print(f"Walk-forward report       : {OUTPUT_DIR / 'portfolio_walk_forward_report.md'}")
        print("=" * 80)
        return

    if args.sweep:
        sweep_df, baseline_row = run_parameter_sweep(trades, args, normalization_warnings)
        best_return = sweep_df.sort_values("total_return_pct", ascending=False).iloc[0]
        best_risk = sweep_df.sort_values("return_over_max_drawdown", ascending=False).iloc[0]
        beat_nifty_count = int((sweep_df["excess_return_vs_nifty_pct"] > 0).sum())

        print("=" * 80)
        print(" Quant Sniper v8 - Portfolio Exposure/Slot Parameter Sweep")
        print("=" * 80)
        print(f"Input trades loaded       : {len(trades):,}")
        print(f"Sweep combinations tested : {len(sweep_df):,}")
        print(
            "Baseline                  : "
            f"{baseline_row['position_size_pct']}% size / "
            f"{int(baseline_row['max_open_positions'])} slots -> "
            f"{baseline_row['total_return_pct']:.2f}% return"
        )
        print(
            "Best total return         : "
            f"{best_return['position_size_pct']}% size / "
            f"{int(best_return['max_open_positions'])} slots -> "
            f"{best_return['total_return_pct']:.2f}% return, "
            f"{best_return['max_drawdown_pct']:.2f}% max DD"
        )
        print(
            "Best return/DD            : "
            f"{best_risk['position_size_pct']}% size / "
            f"{int(best_risk['max_open_positions'])} slots -> "
            f"{best_risk['return_over_max_drawdown']:.3f}"
        )
        print(f"Configurations beat NIFTY : {beat_nifty_count}")
        print("-" * 80)
        print(f"Sweep CSV                 : {OUTPUT_DIR / 'portfolio_parameter_sweep.csv'}")
        print(f"Sweep report              : {OUTPUT_DIR / 'portfolio_parameter_sweep_report.md'}")
        print("=" * 80)
        return

    result = run_portfolio_once(trades, args, normalization_warnings)
    equity_df = result["equity_df"]
    ledger_df = result["ledger_df"]
    summary = result["summary"]
    analysis_df = result["analysis_df"]
    diagnostics = result["diagnostics"]
    benchmark_return = (
        None if pd.isna(summary["benchmark_nifty_return_pct"])
        else float(summary["benchmark_nifty_return_pct"])
    )
    benchmark_note = summary["benchmark_note"]

    equity_out = OUTPUT_DIR / "portfolio_equity_curve.csv"
    trades_out = OUTPUT_DIR / "portfolio_simulation_trades.csv"
    summary_out = OUTPUT_DIR / "portfolio_simulation_summary.csv"
    taken_skipped_out = OUTPUT_DIR / "taken_vs_skipped_analysis.csv"
    taken_skipped_report = OUTPUT_DIR / "taken_vs_skipped_report.md"

    equity_df.to_csv(equity_out, index=False)
    ledger_df.to_csv(trades_out, index=False)
    pd.DataFrame([summary]).to_csv(summary_out, index=False)
    analysis_df.to_csv(taken_skipped_out, index=False)
    write_taken_vs_skipped_report(diagnostics)
    write_report(summary, args, diagnostics)

    print("=" * 80)
    print(" Quant Sniper v8 - Research Portfolio Simulation")
    print("=" * 80)
    print(f"Input trades loaded : {len(trades):,}")
    print(f"Trades taken        : {summary['trades_taken']:,}")
    print(f"Trades skipped      : {summary['trades_skipped_total']:,}")
    print(f"Final equity        : INR {summary['end_equity']:,.2f}")
    print(f"Total return        : {summary['total_return_pct']:.2f}%")
    print(f"Max drawdown        : {summary['max_drawdown_pct']:.2f}%")
    print(f"Turnover ratio      : {summary['turnover_ratio']:.3f}")
    if benchmark_return is None:
        print(f"NIFTY benchmark     : N/A ({benchmark_note})")
    else:
        print(f"NIFTY benchmark     : {benchmark_return:.2f}%")
    print("-" * 80)
    print(f"Equity curve        : {equity_out}")
    print(f"Trade ledger        : {trades_out}")
    print(f"Summary             : {summary_out}")
    print(f"Taken/skipped CSV   : {taken_skipped_out}")
    print(f"Taken/skipped report: {taken_skipped_report}")
    print(f"Report              : {OUTPUT_DIR / 'portfolio_simulation_report.md'}")
    print("=" * 80)


if __name__ == "__main__":
    main()
