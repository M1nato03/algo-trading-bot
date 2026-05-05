"""
risk_manager.py - Quant Sniper v8 ATR-Based Position Sizer

Position sizing rule:
    stop_distance = atr_value * atr_multiplier
    shares = floor(cash_risk_allowed / stop_distance)

Capital safety rule:
    position_value <= max_capital_per_trade_pct of account balance

This module is intentionally dependency-free so it can be imported by live,
paper, and backtest execution paths.
"""

from __future__ import annotations

import math
from typing import Dict


def _validate_fraction(value: float, name: str) -> None:
    if value <= 0 or value > 1:
        raise ValueError(f"{name} must be a fraction between 0 and 1.")


def calculate_position_size(
    *,
    account_balance: float,
    risk_per_trade_pct: float = 0.01,
    entry_price: float,
    atr_value: float,
    atr_multiplier: float = 2.0,
    max_capital_per_trade_pct: float = 0.20,
) -> Dict[str, float | int]:
    """
    Calculate NSE-compatible whole-share position size using an ATR stop.

    Parameters
    ----------
    account_balance:
        Total account equity/capital.
    risk_per_trade_pct:
        Fraction of account equity risked per trade. Pass 0.01 for 1%.
    entry_price:
        Planned buy price.
    atr_value:
        Average True Range value in INR for the traded instrument.
    atr_multiplier:
        ATR multiple used to place the stop. Default is 2.0.
    max_capital_per_trade_pct:
        Fraction of account equity deployable into one trade. Pass 0.20 for 20%.

    Returns
    -------
    dict with shares_to_buy, position_value, actual_capital_risk,
    stop_loss_price, and risk_percentage_used.
    """
    if account_balance <= 0:
        raise ValueError("account_balance must be positive.")
    if entry_price <= 0:
        raise ValueError("entry_price must be positive.")
    if atr_value <= 0:
        raise ValueError("atr_value must be positive.")
    if atr_multiplier <= 0:
        raise ValueError("atr_multiplier must be positive.")

    _validate_fraction(risk_per_trade_pct, "risk_per_trade_pct")
    _validate_fraction(max_capital_per_trade_pct, "max_capital_per_trade_pct")

    stop_distance = atr_value * atr_multiplier
    stop_loss_price = entry_price - stop_distance
    if stop_loss_price <= 0:
        raise ValueError(
            "ATR stop would place stop_loss_price at or below zero. "
            "Reduce atr_multiplier or validate the ATR input."
        )

    cash_risk_allowed = account_balance * risk_per_trade_pct
    raw_shares = math.floor(cash_risk_allowed / stop_distance)

    max_position_value = account_balance * max_capital_per_trade_pct
    max_shares_by_capital = math.floor(max_position_value / entry_price)

    shares_to_buy = max(0, min(raw_shares, max_shares_by_capital))
    position_value = shares_to_buy * entry_price
    actual_capital_risk = shares_to_buy * stop_distance
    risk_percentage_used = actual_capital_risk / account_balance

    return {
        "shares_to_buy": shares_to_buy,
        "position_value": round(position_value, 2),
        "actual_capital_risk": round(actual_capital_risk, 2),
        "stop_loss_price": round(stop_loss_price, 2),
        "risk_percentage_used": round(risk_percentage_used, 6),
    }


def print_position_case(
    *,
    label: str,
    account_balance: float,
    entry_price: float,
    atr_value: float,
    risk_per_trade_pct: float = 0.01,
    atr_multiplier: float = 2.0,
    max_capital_per_trade_pct: float = 0.20,
) -> None:
    result = calculate_position_size(
        account_balance=account_balance,
        risk_per_trade_pct=risk_per_trade_pct,
        entry_price=entry_price,
        atr_value=atr_value,
        atr_multiplier=atr_multiplier,
        max_capital_per_trade_pct=max_capital_per_trade_pct,
    )

    stop_distance = atr_value * atr_multiplier

    print(f"\n{label}")
    print("-" * 72)
    print(f"Account Balance       : INR {account_balance:,.2f}")
    print(f"Entry Price           : INR {entry_price:,.2f}")
    print(f"ATR Value             : INR {atr_value:,.2f}")
    print(f"ATR Multiplier        : {atr_multiplier:.2f}x")
    print(f"Stop Distance         : INR {stop_distance:,.2f}")
    print(f"Stop Loss             : INR {result['stop_loss_price']:,.2f}")
    print(f"Risk Budget           : {risk_per_trade_pct:.2%}")
    print(f"Max Capital Per Trade : {max_capital_per_trade_pct:.2%}")
    print(f"Shares To Buy         : {result['shares_to_buy']:,}")
    print(f"Position Value        : INR {result['position_value']:,.2f}")
    print(f"Actual Capital Risk   : INR {result['actual_capital_risk']:,.2f}")
    print(f"Risk Percentage Used  : {result['risk_percentage_used']:.2%}")


def main() -> None:
    print("=" * 72)
    print(" Quant Sniper v8 - ATR-Based Position Sizer")
    print("=" * 72)

    account_balance = 1_000_000

    print_position_case(
        label="Test A: Slow Stock",
        account_balance=account_balance,
        entry_price=3000,
        atr_value=40,
    )

    print_position_case(
        label="Test B: Volatile Stock",
        account_balance=account_balance,
        entry_price=100,
        atr_value=8,
    )


if __name__ == "__main__":
    main()
