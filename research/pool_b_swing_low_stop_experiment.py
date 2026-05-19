"""
Research-only Pool B swing-low structural stop experiment.

This script does not import broker/execution modules, place orders, send alerts,
or mutate production JSON state. It reuses Pool B historical data/loading helpers
and writes only to reports/pool_b_swing_low_stop/.
"""

from __future__ import annotations

import argparse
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
    from research.pool_b_production_historical_simulator import (
        EMERGENCY_VAULT,
        EXIT_DAYS_ABOVE,
        MAX_POSITIONS,
        POOL_B_CAPITAL,
        STOP_LOSS_PCT,
        buy_tranche,
        build_trading_dates,
        candidate_sort_key,
        check_tranche_conditions,
        fresh_portfolio,
        load_price_bundle,
        load_universe,
        mark_to_market,
        open_position_count,
    )
except ModuleNotFoundError:  # pragma: no cover - direct script fallback
    from pool_b_production_historical_simulator import (  # type: ignore
        EMERGENCY_VAULT,
        EXIT_DAYS_ABOVE,
        MAX_POSITIONS,
        POOL_B_CAPITAL,
        STOP_LOSS_PCT,
        buy_tranche,
        build_trading_dates,
        candidate_sort_key,
        check_tranche_conditions,
        fresh_portfolio,
        load_price_bundle,
        load_universe,
        mark_to_market,
        open_position_count,
    )


OUT_DIR = ROOT_DIR / "reports" / "pool_b_swing_low_stop"
SUMMARY_CSV = OUT_DIR / "pool_b_swing_low_stop_summary.csv"
TRADES_CSV = OUT_DIR / "pool_b_swing_low_stop_trades.csv"
REPORT_MD = OUT_DIR / "pool_b_swing_low_stop_report.md"
FULL_SYSTEM_CURVE_FILE = ROOT_DIR / "reports" / "full_system_replay" / "full_system_equity_curve.csv"


@dataclass(frozen=True)
class VariantConfig:
    name: str
    family: str
    pivot_n: int = 2
    atr_buffer: float = 0.5
    use_catastrophic_stop: bool = False
    use_sma200_exit: bool = True
    use_swing_exit: bool = False
    use_stop_add_gate: bool = False
    swing_exit_after_recovery_only: bool = False


def default_variants() -> list[VariantConfig]:
    """Core A-D variants plus a narrow ATR/pivot sensitivity sweep."""
    return [
        VariantConfig(
            name="A_BASELINE_28PCT_CLOSE",
            family="A_BASELINE",
            use_catastrophic_stop=True,
            use_sma200_exit=True,
        ),
        VariantConfig(
            name="B_SWING_EXIT_N2_ATR0.50",
            family="B_SWING_EXIT",
            pivot_n=2,
            atr_buffer=0.50,
            use_swing_exit=True,
            use_sma200_exit=True,
        ),
        VariantConfig(
            name="B_SWING_EXIT_N3_ATR0.50",
            family="B_SWING_EXIT",
            pivot_n=3,
            atr_buffer=0.50,
            use_swing_exit=True,
            use_sma200_exit=True,
        ),
        VariantConfig(
            name="B_SWING_EXIT_N2_ATR0.25",
            family="B_SWING_EXIT_SENSITIVITY",
            pivot_n=2,
            atr_buffer=0.25,
            use_swing_exit=True,
            use_sma200_exit=True,
        ),
        VariantConfig(
            name="B_SWING_EXIT_N2_ATR0.75",
            family="B_SWING_EXIT_SENSITIVITY",
            pivot_n=2,
            atr_buffer=0.75,
            use_swing_exit=True,
            use_sma200_exit=True,
        ),
        VariantConfig(
            name="C_STOP_ADD_GATE_N2_ATR0.50",
            family="C_STOP_ADD_GATE",
            pivot_n=2,
            atr_buffer=0.50,
            use_catastrophic_stop=True,
            use_sma200_exit=True,
            use_stop_add_gate=True,
        ),
        VariantConfig(
            name="D_HYBRID_N2_ATR0.50",
            family="D_HYBRID",
            pivot_n=2,
            atr_buffer=0.50,
            use_catastrophic_stop=True,
            use_sma200_exit=True,
            use_swing_exit=True,
            use_stop_add_gate=True,
            swing_exit_after_recovery_only=True,
        ),
    ]


def _cost_rate(cost_bps: float) -> float:
    return cost_bps / 10_000.0


def _safe_float(value: Any, default: float = np.nan) -> float:
    try:
        out = float(value)
        return out if math.isfinite(out) else default
    except Exception:
        return default


def _date_key(date: pd.Timestamp) -> str:
    return pd.Timestamp(date).date().isoformat()


def _position_key(pos: dict[str, Any]) -> str:
    return f"{pos.get('ticker')}|{pos.get('entry_date')}"


def load_local_nifty_regime(start_year: int, end_year: int) -> tuple[pd.DataFrame, str]:
    """Load a local NIFTY proxy first; no network is needed for the default run."""
    if not FULL_SYSTEM_CURVE_FILE.exists():
        return pd.DataFrame(), "missing"
    curve = pd.read_csv(FULL_SYSTEM_CURVE_FILE)
    if not {"Date", "NIFTY_BUY_HOLD"}.issubset(curve.columns):
        return pd.DataFrame(), "missing"
    df = pd.DataFrame(
        {
            "Date": pd.to_datetime(curve["Date"], errors="coerce"),
            "Close": pd.to_numeric(curve["NIFTY_BUY_HOLD"], errors="coerce"),
        }
    ).dropna()
    if df.empty:
        return pd.DataFrame(), "missing"
    df = df[(df["Date"] >= pd.Timestamp(start_year - 2, 1, 1)) & (df["Date"] <= pd.Timestamp(end_year, 12, 31))]
    df = df.sort_values("Date").drop_duplicates("Date", keep="last").set_index("Date")
    df["SMA200"] = df["Close"].rolling(200).mean()
    df["is_bear"] = df["Close"] < df["SMA200"]
    df["nifty_gap_pct"] = (df["Close"] - df["SMA200"]) / df["SMA200"] * 100.0
    return df.dropna(subset=["SMA200"]), "full_system_replay NIFTY proxy"


def is_bear_regime(nifty: pd.DataFrame, date: pd.Timestamp, require_nifty_bear: bool) -> bool:
    if not require_nifty_bear:
        return True
    if nifty.empty:
        return False
    try:
        row = nifty.reindex(nifty.index.union([date])).sort_index().ffill().loc[date]
    except Exception:
        return False
    return bool(row.get("is_bear", False))


def _confirmed_pivot_low(df: pd.DataFrame, pivot_pos: int, n: int) -> bool:
    if pivot_pos - n < 0 or pivot_pos + n >= len(df):
        return False
    low = _safe_float(df.iloc[pivot_pos]["Low"])
    window = pd.to_numeric(df.iloc[pivot_pos - n : pivot_pos + n + 1]["Low"], errors="coerce")
    if not math.isfinite(low) or window.isna().any():
        return False
    return bool(low <= float(window.min()))


def _init_swing_fields(pos: dict[str, Any], config: VariantConfig) -> None:
    pos.setdefault("variant_position_key", _position_key(pos))
    pos.setdefault("swing_low", np.nan)
    pos.setdefault("swing_low_date", "")
    pos.setdefault("structural_stop", np.nan)
    pos.setdefault("swing_below_count", 0)
    pos.setdefault("swing_stop_triggered", False)
    pos.setdefault("swing_stop_trigger_date", "")
    pos.setdefault("swing_gate_active", False)
    pos.setdefault("swing_gate_start_date", "")
    pos.setdefault("swing_gate_resume_count", 0)
    pos.setdefault("avoided_t2_t3_adds", 0)
    pos.setdefault("recovered_after_stop_trigger", False)
    pos.setdefault("recovered_above_sma", False)
    pos.setdefault("recovery_date", "")
    pos.setdefault("max_adverse_excursion_pct", 0.0)
    pos.setdefault("min_close_since_entry", float(pos.get("avg_entry", 0.0)))
    pos.setdefault("pivot_n", config.pivot_n)
    pos.setdefault("atr_buffer", config.atr_buffer)


def _update_swing_state(pos: dict[str, Any], df: pd.DataFrame, date: pd.Timestamp, config: VariantConfig) -> None:
    _init_swing_fields(pos, config)
    if not (config.use_swing_exit or config.use_stop_add_gate):
        return
    try:
        current_pos = int(df.index.get_loc(date))
    except Exception:
        return
    pivot_pos = current_pos - config.pivot_n
    if pivot_pos <= config.pivot_n:
        return

    pivot_date = pd.Timestamp(df.index[pivot_pos])
    entry_date = pd.Timestamp(pos.get("entry_date"))
    if pivot_date <= entry_date:
        return
    if not _confirmed_pivot_low(df, pivot_pos, config.pivot_n):
        return

    pivot_low = _safe_float(df.iloc[pivot_pos]["Low"])
    pivot_atr = _safe_float(df.iloc[pivot_pos]["ATR14"])
    if not math.isfinite(pivot_low) or not math.isfinite(pivot_atr) or pivot_atr <= 0:
        return

    old_low = _safe_float(pos.get("swing_low"))
    old_stop = _safe_float(pos.get("structural_stop"))
    higher_low = math.isfinite(old_low) and pivot_low > old_low
    candidate_stop = pivot_low - config.atr_buffer * pivot_atr

    if not math.isfinite(old_stop) or candidate_stop > old_stop:
        pos["swing_low"] = round(pivot_low, 4)
        pos["swing_low_date"] = _date_key(pivot_date)
        pos["structural_stop"] = round(candidate_stop, 4)

    close = _safe_float(df.loc[date, "Close"])
    active_low = _safe_float(pos.get("swing_low"))
    if bool(pos.get("swing_gate_active")) and (higher_low or (math.isfinite(active_low) and close > active_low)):
        pos["swing_gate_active"] = False
        pos["swing_gate_resume_count"] = int(pos.get("swing_gate_resume_count", 0)) + 1


def _update_path_stats(pos: dict[str, Any], row: pd.Series) -> None:
    close = _safe_float(row.get("Close"))
    sma200 = _safe_float(row.get("SMA200"))
    avg_entry = _safe_float(pos.get("avg_entry"))
    if not math.isfinite(close) or not math.isfinite(avg_entry) or avg_entry <= 0:
        return
    pos["last_close"] = close
    pos["min_close_since_entry"] = min(_safe_float(pos.get("min_close_since_entry"), close), close)
    adverse = (close - avg_entry) / avg_entry * 100.0
    pos["max_adverse_excursion_pct"] = min(_safe_float(pos.get("max_adverse_excursion_pct"), 0.0), adverse)
    if math.isfinite(sma200) and close > sma200:
        pos["recovered_above_sma"] = True
        pos.setdefault("recovery_date", "")
        if not pos["recovery_date"]:
            pos["recovery_date"] = str(row.name.date())
    if bool(pos.get("swing_stop_triggered")) and math.isfinite(sma200) and close > sma200:
        pos["recovered_after_stop_trigger"] = True


def _false_stop_recovered_later(df: pd.DataFrame, exit_date: pd.Timestamp, lookahead_days: int = 120) -> bool:
    future = df[df.index > exit_date].head(lookahead_days)
    if future.empty or "SMA200" not in future.columns:
        return False
    return bool((future["Close"] > future["SMA200"]).any())


def _position_outcome_row(
    pos: dict[str, Any],
    config: VariantConfig,
    status: str,
    exit_date: pd.Timestamp,
    exit_price: float,
    proceeds: float,
    pnl: float,
    pnl_pct: float,
    reason: str,
    df: pd.DataFrame | None,
) -> dict[str, Any]:
    entry_date = pd.Timestamp(pos.get("entry_date"))
    false_recovered = False
    if df is not None and reason.startswith("SWING_LOW"):
        false_recovered = _false_stop_recovered_later(df, exit_date)
    return {
        "variant": config.name,
        "family": config.family,
        "ticker": pos.get("ticker"),
        "position_key": _position_key(pos),
        "status": status,
        "entry_date": entry_date.date().isoformat(),
        "exit_date": _date_key(exit_date),
        "holding_days": int((pd.Timestamp(exit_date) - entry_date).days),
        "exit_reason": reason,
        "shares": int(pos.get("total_shares", 0)),
        "avg_entry": round(_safe_float(pos.get("avg_entry")), 4),
        "exit_price": round(exit_price, 4),
        "total_cost": round(_safe_float(pos.get("total_cost")), 2),
        "proceeds_or_mtm": round(proceeds, 2),
        "pnl": round(pnl, 2),
        "pnl_pct": round(pnl_pct, 4),
        "t1": bool(pos.get("t1")),
        "t2": bool(pos.get("t2")),
        "t3": bool(pos.get("t3")),
        "tranche_count": int(bool(pos.get("t1"))) + int(bool(pos.get("t2"))) + int(bool(pos.get("t3"))),
        "pivot_n": int(pos.get("pivot_n", config.pivot_n)),
        "atr_buffer": float(pos.get("atr_buffer", config.atr_buffer)),
        "swing_low": round(_safe_float(pos.get("swing_low")), 4) if math.isfinite(_safe_float(pos.get("swing_low"))) else np.nan,
        "swing_low_date": pos.get("swing_low_date", ""),
        "structural_stop": round(_safe_float(pos.get("structural_stop")), 4)
        if math.isfinite(_safe_float(pos.get("structural_stop")))
        else np.nan,
        "swing_stop_triggered": bool(pos.get("swing_stop_triggered")),
        "swing_stop_trigger_date": pos.get("swing_stop_trigger_date", ""),
        "recovered_after_stop_trigger": bool(pos.get("recovered_after_stop_trigger")),
        "false_stop_recovered_above_sma200": false_recovered,
        "avoided_t2_t3_adds": int(pos.get("avoided_t2_t3_adds", 0)),
        "gate_resume_count": int(pos.get("swing_gate_resume_count", 0)),
        "max_adverse_excursion_pct": round(_safe_float(pos.get("max_adverse_excursion_pct"), 0.0), 4),
        "min_close_since_entry": round(_safe_float(pos.get("min_close_since_entry")), 4),
    }


def _close_position(
    portfolio: dict[str, Any],
    ticker: str,
    date: pd.Timestamp,
    close: float,
    reason: str,
    config: VariantConfig,
    cost_bps: float,
    slippage_bps: float,
    df: pd.DataFrame,
) -> bool:
    pos = portfolio["positions"].get(ticker)
    if not pos or int(pos.get("total_shares", 0)) <= 0:
        return False
    shares = int(pos["total_shares"])
    sell_price = close * (1.0 - slippage_bps / 10_000.0)
    proceeds = shares * sell_price * (1.0 - _cost_rate(cost_bps))
    total_cost = _safe_float(pos.get("total_cost"), 0.0)
    pnl = proceeds - total_cost
    pnl_pct = pnl / total_cost * 100.0 if total_cost > 0 else 0.0
    portfolio["cash"] += proceeds
    portfolio["realized_pnl"] = float(portfolio.get("realized_pnl", 0.0)) + pnl

    vault_used = _safe_float(pos.get("vault_amount_used"), 0.0)
    vault_recharged = 0.0
    if vault_used > 0 and pnl >= 0:
        previous_vault = _safe_float(portfolio.get("vault_balance"), EMERGENCY_VAULT)
        portfolio["vault_balance"] = min(previous_vault + vault_used, EMERGENCY_VAULT)
        vault_recharged = _safe_float(portfolio.get("vault_balance"), previous_vault) - previous_vault

    portfolio["trade_history"].append(
        {
            "date": _date_key(date),
            "variant": config.name,
            "action": "SELL",
            "ticker": ticker,
            "shares": shares,
            "exit_price": round(sell_price, 4),
            "signal_close": round(close, 4),
            "avg_entry": round(_safe_float(pos.get("avg_entry")), 4),
            "proceeds": round(proceeds, 2),
            "pnl": round(pnl, 2),
            "pnl_pct": round(pnl_pct, 4),
            "reason": reason,
            "vault_recharged": round(vault_recharged, 2),
        }
    )
    portfolio["closed_positions"].append(
        _position_outcome_row(pos, config, "CLOSED", date, sell_price, proceeds, pnl, pnl_pct, reason, df)
    )
    del portfolio["positions"][ticker]
    return True


def evaluate_exit(
    portfolio: dict[str, Any],
    ticker: str,
    df: pd.DataFrame,
    date: pd.Timestamp,
    config: VariantConfig,
    cost_bps: float,
    slippage_bps: float,
) -> tuple[bool, str]:
    pos = portfolio["positions"].get(ticker)
    if not pos:
        return False, ""
    row = df.loc[date]
    close = _safe_float(row["Close"])
    sma200 = _safe_float(row["SMA200"])
    _update_swing_state(pos, df, date, config)
    _update_path_stats(pos, row)

    avg_entry = _safe_float(pos.get("avg_entry"))
    if config.use_catastrophic_stop and math.isfinite(avg_entry) and avg_entry > 0:
        loss_pct = (close - avg_entry) / avg_entry
        if loss_pct <= -STOP_LOSS_PCT:
            reason = f"STOP_LOSS_28PCT_CLOSE {loss_pct * 100.0:.1f}%"
            _close_position(portfolio, ticker, date, close, reason, config, cost_bps, slippage_bps, df)
            return True, reason

    structural_stop = _safe_float(pos.get("structural_stop"))
    if math.isfinite(structural_stop):
        if close < structural_stop:
            pos["swing_below_count"] = int(pos.get("swing_below_count", 0)) + 1
            if not bool(pos.get("swing_stop_triggered")):
                pos["swing_stop_triggered"] = True
                pos["swing_stop_trigger_date"] = _date_key(date)
            if config.use_stop_add_gate and not bool(pos.get("swing_gate_active")):
                pos["swing_gate_active"] = True
                pos["swing_gate_start_date"] = _date_key(date)
        else:
            pos["swing_below_count"] = 0

        can_swing_exit = config.use_swing_exit and int(pos.get("swing_below_count", 0)) >= 2
        if can_swing_exit and config.swing_exit_after_recovery_only:
            can_swing_exit = bool(pos.get("recovered_above_sma"))
        if can_swing_exit:
            reason = f"SWING_LOW_2CLOSE_EXIT stop={structural_stop:.2f}"
            _close_position(portfolio, ticker, date, close, reason, config, cost_bps, slippage_bps, df)
            return True, reason

    if config.use_sma200_exit and math.isfinite(sma200):
        if close > sma200:
            pos["days_above_sma"] = int(pos.get("days_above_sma", 0)) + 1
        else:
            pos["days_above_sma"] = 0
        if int(pos.get("days_above_sma", 0)) >= EXIT_DAYS_ABOVE:
            reason = "SMA200_MEAN_REVERSION"
            _close_position(portfolio, ticker, date, close, reason, config, cost_bps, slippage_bps, df)
            return True, reason

    return False, ""


def collect_candidates_with_gate(
    portfolio: dict[str, Any],
    price_data: dict[str, pd.DataFrame],
    date: pd.Timestamp,
    config: VariantConfig,
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for ticker, df in price_data.items():
        if date not in df.index:
            continue
        row = df.loc[date]
        close = _safe_float(row["Close"])
        sma200 = _safe_float(row["SMA200"])
        rsi = _safe_float(row["RSI14"])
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

        if target in {2, 3} and pos and config.use_stop_add_gate and bool(pos.get("swing_gate_active")):
            pos["avoided_t2_t3_adds"] = int(pos.get("avoided_t2_t3_adds", 0)) + 1
            portfolio["trade_history"].append(
                {
                    "date": _date_key(date),
                    "variant": config.name,
                    "action": "SKIP",
                    "ticker": ticker,
                    "tranche": target,
                    "reason": "SWING_STOP_ADD_GATE",
                    "close": round(close, 4),
                    "structural_stop": round(_safe_float(pos.get("structural_stop")), 4),
                }
            )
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


def _open_position_outcomes(
    portfolio: dict[str, Any],
    price_data: dict[str, pd.DataFrame],
    last_date: pd.Timestamp,
    config: VariantConfig,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for ticker, pos in portfolio["positions"].items():
        df = price_data.get(ticker)
        close = _safe_float(pos.get("last_close"), _safe_float(pos.get("avg_entry"), 0.0))
        if df is not None:
            available = df[df.index <= last_date]
            if not available.empty:
                close = _safe_float(available.iloc[-1]["Close"], close)
        shares = int(pos.get("total_shares", 0))
        mtm_value = shares * close
        total_cost = _safe_float(pos.get("total_cost"), 0.0)
        pnl = mtm_value - total_cost
        pnl_pct = pnl / total_cost * 100.0 if total_cost > 0 else 0.0
        rows.append(_position_outcome_row(pos, config, "OPEN_MTM", last_date, close, mtm_value, pnl, pnl_pct, "OPEN_MARK_TO_MARKET", df))
    return rows


def simulate_variant(
    config: VariantConfig,
    price_data: dict[str, pd.DataFrame],
    nifty_regime: pd.DataFrame,
    dates: list[pd.Timestamp],
    args: argparse.Namespace,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    portfolio = fresh_portfolio(args.initial_capital)
    equity_rows: list[dict[str, Any]] = []

    for date in dates:
        exits_today = 0
        for ticker in list(portfolio["positions"].keys()):
            df = price_data.get(ticker)
            if df is None or date not in df.index:
                continue
            exited, _ = evaluate_exit(portfolio, ticker, df, date, config, args.transaction_cost_bps, args.slippage_bps)
            if exited:
                exits_today += 1

        is_bear = is_bear_regime(nifty_regime, date, bool(args.require_nifty_bear))
        candidates = collect_candidates_with_gate(portfolio, price_data, date, config) if is_bear else []
        buys_today = 0
        slot_skips = 0
        for candidate in candidates:
            ticker = candidate["ticker"]
            tranche = int(candidate["target_tranche"])
            pos = portfolio["positions"].get(ticker)
            is_new = not (pos and int(pos.get("total_shares", 0)) > 0)
            if tranche == 1 and is_new and open_position_count(portfolio) >= args.max_positions:
                slot_skips += 1
                portfolio["trade_history"].append(
                    {
                        "date": _date_key(date),
                        "variant": config.name,
                        "action": "SKIP",
                        "ticker": ticker,
                        "tranche": tranche,
                        "reason": "all slots occupied",
                    }
                )
                continue
            if buy_tranche(portfolio, candidate, date, args.transaction_cost_bps, args.slippage_bps):
                buys_today += 1
                current_pos = portfolio["positions"].get(ticker)
                if current_pos:
                    _init_swing_fields(current_pos, config)

        invested, unrealized, total_equity = mark_to_market(portfolio, price_data, date)
        equity_rows.append(
            {
                "Date": _date_key(date),
                "variant": config.name,
                "cash": round(float(portfolio["cash"]), 2),
                "vault_balance": round(float(portfolio.get("vault_balance", 0.0)), 2),
                "invested_value": round(invested, 2),
                "open_positions": open_position_count(portfolio),
                "total_equity": round(total_equity, 2),
                "realized_pnl": round(float(portfolio.get("realized_pnl", 0.0)), 2),
                "unrealized_pnl": round(unrealized, 2),
                "is_bear_regime": is_bear,
                "candidate_count": len(candidates),
                "buys_today": buys_today,
                "full_exits_today": exits_today,
                "slot_skips_today": slot_skips,
            }
        )

    outcomes = list(portfolio["closed_positions"])
    if dates:
        outcomes.extend(_open_position_outcomes(portfolio, price_data, dates[-1], config))
    trades = pd.DataFrame(outcomes)
    events = pd.DataFrame(portfolio["trade_history"])
    if not events.empty:
        events["variant"] = events.get("variant", config.name).fillna(config.name)
    return pd.DataFrame(equity_rows), trades, events


def _max_drawdown(equity: pd.DataFrame) -> float:
    if equity.empty or "total_equity" not in equity.columns:
        return np.nan
    total = pd.to_numeric(equity["total_equity"], errors="coerce").dropna()
    if total.empty:
        return np.nan
    drawdown = total / total.cummax() - 1.0
    return float(drawdown.min() * 100.0)


def _cagr(equity: pd.DataFrame) -> float:
    if equity.empty:
        return np.nan
    dates = pd.to_datetime(equity["Date"], errors="coerce")
    values = pd.to_numeric(equity["total_equity"], errors="coerce")
    valid = pd.DataFrame({"Date": dates, "value": values}).dropna()
    if len(valid) < 2:
        return np.nan
    years = max((valid["Date"].iloc[-1] - valid["Date"].iloc[0]).days / 365.25, 1e-9)
    start = float(valid["value"].iloc[0])
    end = float(valid["value"].iloc[-1])
    if start <= 0 or end <= 0:
        return np.nan
    return float(((end / start) ** (1.0 / years) - 1.0) * 100.0)


def _capital_saved_vs_baseline(trades: pd.DataFrame, baseline: pd.DataFrame) -> float:
    if trades.empty or baseline.empty:
        return 0.0
    cols = ["position_key", "pnl"]
    if not set(cols).issubset(trades.columns) or not set(cols).issubset(baseline.columns):
        return 0.0
    merged = trades[cols].merge(baseline[cols], on="position_key", suffixes=("", "_baseline"))
    if merged.empty:
        return 0.0
    diff = pd.to_numeric(merged["pnl"], errors="coerce") - pd.to_numeric(merged["pnl_baseline"], errors="coerce")
    return float(diff.clip(lower=0).sum())


def summarize_variant(
    config: VariantConfig,
    equity: pd.DataFrame,
    trades: pd.DataFrame,
    events: pd.DataFrame,
    baseline_trades: pd.DataFrame,
) -> dict[str, Any]:
    final_equity = _safe_float(equity["total_equity"].iloc[-1]) if not equity.empty else np.nan
    total_return = (final_equity / POOL_B_CAPITAL - 1.0) * 100.0 if math.isfinite(final_equity) else np.nan
    closed = trades[trades["status"] == "CLOSED"].copy() if not trades.empty else pd.DataFrame()
    losers = closed[pd.to_numeric(closed.get("pnl", np.nan), errors="coerce") < 0] if not closed.empty else pd.DataFrame()
    swing_triggered = trades[trades.get("swing_stop_triggered", False) == True] if not trades.empty else pd.DataFrame()  # noqa: E712
    swing_exits = closed[closed["exit_reason"].astype(str).str.startswith("SWING_LOW")] if not closed.empty else pd.DataFrame()
    avoided_adds = 0
    if not events.empty and "reason" in events.columns:
        avoided_adds = int((events["reason"].astype(str) == "SWING_STOP_ADD_GATE").sum())

    worst_trade_pct = np.nan
    worst_trade_ticker = ""
    if not closed.empty:
        pnl_pct = pd.to_numeric(closed["pnl_pct"], errors="coerce")
        if pnl_pct.notna().any():
            idx = pnl_pct.idxmin()
            worst_trade_pct = float(pnl_pct.loc[idx])
            worst_trade_ticker = str(closed.loc[idx, "ticker"])

    return {
        "variant": config.name,
        "family": config.family,
        "pivot_n": config.pivot_n,
        "atr_buffer": config.atr_buffer,
        "final_equity": round(final_equity, 2) if math.isfinite(final_equity) else np.nan,
        "total_return_pct": round(total_return, 4) if math.isfinite(total_return) else np.nan,
        "cagr_pct": round(_cagr(equity), 4),
        "max_drawdown_pct": round(_max_drawdown(equity), 4),
        "closed_trade_count": int(len(closed)),
        "open_mtm_count": int((trades["status"] == "OPEN_MTM").sum()) if not trades.empty else 0,
        "avg_loss_per_losing_trade": round(float(pd.to_numeric(losers["pnl"], errors="coerce").mean()), 2)
        if not losers.empty
        else 0.0,
        "avg_loss_pct_losing_trade": round(float(pd.to_numeric(losers["pnl_pct"], errors="coerce").mean()), 4)
        if not losers.empty
        else 0.0,
        "worst_trade_pct": round(worst_trade_pct, 4) if math.isfinite(worst_trade_pct) else np.nan,
        "worst_trade_ticker": worst_trade_ticker,
        "avg_holding_days": round(float(pd.to_numeric(closed["holding_days"], errors="coerce").mean()), 2)
        if not closed.empty
        else np.nan,
        "recovery_rate_after_stop_trigger_pct": round(
            float(swing_triggered["recovered_after_stop_trigger"].mean() * 100.0), 4
        )
        if not swing_triggered.empty and "recovered_after_stop_trigger" in swing_triggered.columns
        else np.nan,
        "false_stop_rate_pct": round(float(swing_exits["false_stop_recovered_above_sma200"].mean() * 100.0), 4)
        if not swing_exits.empty and "false_stop_recovered_above_sma200" in swing_exits.columns
        else np.nan,
        "swing_stop_trigger_count": int(len(swing_triggered)),
        "swing_exit_count": int(len(swing_exits)),
        "capital_saved_vs_baseline": round(_capital_saved_vs_baseline(trades, baseline_trades), 2),
        "avoided_t2_t3_adds": avoided_adds,
        "event_count": int(len(events)),
    }


def _fmt_pct(value: Any) -> str:
    val = _safe_float(value)
    return "n/a" if not math.isfinite(val) else f"{val:.2f}%"


def _fmt_money(value: Any) -> str:
    val = _safe_float(value)
    return "n/a" if not math.isfinite(val) else f"INR {val:,.0f}"


def _markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    out = df.copy()
    out = out.fillna("n/a")
    headers = [str(col) for col in out.columns]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for _, row in out.iterrows():
        values = [str(row[col]) for col in out.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def build_report(
    summary: pd.DataFrame,
    trades: pd.DataFrame,
    args: argparse.Namespace,
    source_note: str,
    nifty_source: str,
    warnings: list[str],
) -> str:
    baseline = summary[summary["variant"] == "A_BASELINE_28PCT_CLOSE"]
    baseline_row = baseline.iloc[0] if not baseline.empty else pd.Series(dtype=object)
    core = summary[summary["family"].isin(["A_BASELINE", "B_SWING_EXIT", "C_STOP_ADD_GATE", "D_HYBRID"])].copy()

    best_return = summary.sort_values(["total_return_pct", "max_drawdown_pct"], ascending=[False, False]).iloc[0]
    best_dd = summary.sort_values("max_drawdown_pct", ascending=False).iloc[0]
    best_worst = summary.sort_values("worst_trade_pct", ascending=False).iloc[0]

    b_main = summary[summary["variant"] == "B_SWING_EXIT_N2_ATR0.50"]
    c_main = summary[summary["variant"] == "C_STOP_ADD_GATE_N2_ATR0.50"]
    d_main = summary[summary["variant"] == "D_HYBRID_N2_ATR0.50"]

    def delta(row_df: pd.DataFrame, col: str) -> float:
        if row_df.empty or baseline_row.empty:
            return np.nan
        return _safe_float(row_df.iloc[0].get(col)) - _safe_float(baseline_row.get(col))

    reduce_worst = delta(b_main, "worst_trade_pct")
    reduce_dd = delta(b_main, "max_drawdown_pct")
    gate_vs_exit = "gate/hybrid" if (not c_main.empty and not b_main.empty and _safe_float(c_main.iloc[0]["total_return_pct"]) >= _safe_float(b_main.iloc[0]["total_return_pct"])) else "full swing exit"
    false_rate = _safe_float(b_main.iloc[0].get("false_stop_rate_pct")) if not b_main.empty else np.nan

    lines: list[str] = []
    lines.append("# Pool B Swing-Low Structural Stop Experiment")
    lines.append("")
    lines.append("Research-only report. No live trading, broker routing, Telegram alerting, or production JSON mutation is performed by this module.")
    lines.append("")
    lines.append("## Setup")
    lines.append("")
    lines.append(f"- Period: {args.start_year}-{args.end_year}")
    lines.append(f"- Max symbols: {args.max_symbols}")
    lines.append(f"- Price source: {args.price_source} ({source_note})")
    lines.append(f"- NIFTY bear-regime gate: {'on' if args.require_nifty_bear else 'off'} ({nifty_source})")
    lines.append(f"- Initial Pool B capital: {_fmt_money(args.initial_capital)}")
    lines.append(f"- Max positions: {args.max_positions}")
    lines.append(f"- Transaction cost: {args.transaction_cost_bps:.2f} bps, slippage: {args.slippage_bps:.2f} bps")
    lines.append("- Entry model: Pool B-style below-SMA200 tranche triggers using T1/T2/T3 thresholds and RSI gates.")
    lines.append("- Note: this is a stop-logic experiment, not a live execution change.")
    if warnings:
        lines.append(f"- Data warnings/skipped symbols: {len(warnings)}")
    lines.append("")

    lines.append("## Core Variant Metrics")
    lines.append("")
    display_cols = [
        "variant",
        "total_return_pct",
        "cagr_pct",
        "max_drawdown_pct",
        "worst_trade_pct",
        "closed_trade_count",
        "false_stop_rate_pct",
        "avoided_t2_t3_adds",
        "capital_saved_vs_baseline",
    ]
    core_table = core[display_cols].copy()
    lines.append(_markdown_table(core_table))
    lines.append("")

    lines.append("## Direct Answers")
    lines.append("")
    if math.isfinite(reduce_worst):
        direction = "yes" if reduce_worst > 0 else "no"
        lines.append(
            f"1. Does swing-low stop reduce worst losses? **{direction.upper()} in this run**. "
            f"The main swing-exit variant changed worst-trade loss by {reduce_worst:.2f} percentage points versus baseline, "
            f"and changed max drawdown by {reduce_dd:.2f} percentage points."
        )
    else:
        lines.append("1. Does swing-low stop reduce worst losses? Not enough matched data to answer cleanly.")

    if math.isfinite(false_rate):
        if false_rate > 35:
            verdict = "It is stopping too many names before recovery."
        elif false_rate > 15:
            verdict = "It has meaningful false-stop risk and should not be promoted blindly."
        else:
            verdict = "False-stop risk looks tolerable in this sample."
        lines.append(f"2. Does it stop too many trades before recovery? **{verdict}** Main false-stop rate: {_fmt_pct(false_rate)}.")
    else:
        lines.append("2. Does it stop too many trades before recovery? No swing exits occurred, so false-stop rate is not measurable.")

    lines.append(
        f"3. Is it better as full exit or only stop-add gate? **{gate_vs_exit.upper()} looks better from this pass**. "
        "The gate is especially useful if it cuts T2/T3 adds without forcing premature liquidation."
    )

    buffer_rows = summary[summary["variant"].str.contains("B_SWING_EXIT", regex=False)].copy()
    if not buffer_rows.empty:
        buffer_pick = buffer_rows.sort_values(["max_drawdown_pct", "total_return_pct"], ascending=[False, False]).iloc[0]
        lines.append(
            f"4. What ATR buffer works best without overfitting? **{buffer_pick['variant']}** had the best drawdown-first profile "
            f"in this narrow sweep. Treat this as a robustness hint, not a tuned parameter."
        )
    else:
        lines.append("4. What ATR buffer works best without overfitting? No swing buffer variants were available.")

    promote = False
    if not d_main.empty and not baseline_row.empty:
        d = d_main.iloc[0]
        promote = (
            _safe_float(d.get("max_drawdown_pct")) >= _safe_float(baseline_row.get("max_drawdown_pct"))
            and _safe_float(d.get("worst_trade_pct")) >= _safe_float(baseline_row.get("worst_trade_pct"))
            and _safe_float(d.get("total_return_pct")) >= _safe_float(baseline_row.get("total_return_pct")) - 3.0
        )
    recommendation = (
        "Run the hybrid/gate in shadow mode next, then consider production."
        if promote
        else "Do not promote to production yet. Keep it research/shadow until it proves lower drawdown without cash drag."
    )
    lines.append(f"5. Should this become Pool B production logic later? **{recommendation}**")
    lines.append("")

    lines.append("## Best/Notable Rows")
    lines.append("")
    lines.append(f"- Best total return: `{best_return['variant']}` at {_fmt_pct(best_return['total_return_pct'])}.")
    lines.append(f"- Best max drawdown: `{best_dd['variant']}` at {_fmt_pct(best_dd['max_drawdown_pct'])}.")
    lines.append(f"- Best worst-trade control: `{best_worst['variant']}` at {_fmt_pct(best_worst['worst_trade_pct'])}.")
    if not trades.empty:
        swing_exits = trades[trades["exit_reason"].astype(str).str.startswith("SWING_LOW")]
        lines.append(f"- Swing exits observed: {len(swing_exits)}.")
    lines.append("")

    lines.append("## Blunt Caveats")
    lines.append("")
    lines.append("- This is a historical research harness. It is not wired into live Pool B.")
    lines.append("- A structural stop can reduce ugly losses and still reduce long-term returns if it kills mean-reversion winners.")
    lines.append("- The stop-add gate is often the more natural Pool B first step because Pool B is a staged averaging engine.")
    lines.append("- Any production candidate should run in shadow mode beside the current 28% close-based stop before replacing it.")
    lines.append("")
    return "\n".join(lines)


def run_experiment(args: argparse.Namespace) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    universe, universe_warnings = load_universe(args.max_symbols)
    bundle = load_price_bundle(universe, args.start_year, args.end_year, args.price_source)
    nifty_regime, nifty_source = load_local_nifty_regime(args.start_year, args.end_year)
    if not bundle.prices:
        raise RuntimeError("No usable Pool B OHLCV data found for the swing-low experiment.")
    if args.require_nifty_bear and nifty_regime.empty:
        universe_warnings.append("NIFTY bear-regime proxy missing; entries are blocked under production-style gate.")

    dates = build_trading_dates(bundle.prices, args.start_year, args.end_year)
    if not dates:
        raise RuntimeError("No trading dates available for the selected period.")

    variants = default_variants()
    summary_rows: list[dict[str, Any]] = []
    all_trades: list[pd.DataFrame] = []
    baseline_trades = pd.DataFrame()

    for config in variants:
        equity, trades, events = simulate_variant(config, bundle.prices, nifty_regime, dates, args)
        if config.name == "A_BASELINE_28PCT_CLOSE":
            baseline_trades = trades.copy()
        summary_rows.append(summarize_variant(config, equity, trades, events, baseline_trades))
        all_trades.append(trades)

    summary = pd.DataFrame(summary_rows)
    trades_df = pd.concat(all_trades, ignore_index=True) if all_trades else pd.DataFrame()
    warnings = universe_warnings + bundle.skipped_symbols
    report = build_report(summary, trades_df, args, bundle.source_note, nifty_source, warnings)
    return summary, trades_df, report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Research-only Pool B swing-low stop experiment")
    parser.add_argument("--start-year", type=int, default=2021)
    parser.add_argument("--end-year", type=int, default=2026)
    parser.add_argument("--max-symbols", type=int, default=80)
    parser.add_argument("--max-positions", type=int, default=MAX_POSITIONS)
    parser.add_argument("--initial-capital", type=float, default=POOL_B_CAPITAL)
    parser.add_argument("--transaction-cost-bps", type=float, default=10.0)
    parser.add_argument("--slippage-bps", type=float, default=5.0)
    parser.add_argument("--price-source", choices=["local", "auto", "yfinance"], default="local")
    parser.add_argument("--require-nifty-bear", action=argparse.BooleanOptionalAction, default=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    summary, trades, report = run_experiment(args)
    summary.to_csv(SUMMARY_CSV, index=False)
    trades.to_csv(TRADES_CSV, index=False)
    REPORT_MD.write_text(report, encoding="utf-8")
    print(f"Wrote {SUMMARY_CSV}")
    print(f"Wrote {TRADES_CSV}")
    print(f"Wrote {REPORT_MD}")
    print(summary[["variant", "total_return_pct", "max_drawdown_pct", "worst_trade_pct", "avoided_t2_t3_adds"]].to_string(index=False))


if __name__ == "__main__":
    main()
