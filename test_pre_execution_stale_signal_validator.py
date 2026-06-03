from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from research.pre_execution_stale_signal_validator import (
    ALLOW,
    BLOCK,
    WATCH,
    validate_trade_sheet,
)


def make_ohlcv(end: date, *, days: int = 260, trend: str = "up", volume_ratio: float = 1.2) -> pd.DataFrame:
    rows = []
    base = 100.0
    for i in range(days):
        day = end - timedelta(days=days - i - 1)
        if trend == "up":
            close = base + i * 0.4
        elif trend == "down":
            close = base + (days - i) * 0.4
        else:
            close = base + i * 0.02
        volume = 1000.0
        rows.append({"Date": day, "Open": close, "High": close * 1.01, "Low": close * 0.99, "Close": close, "Volume": volume})
    rows[-1]["Volume"] = 1000.0 * volume_ratio
    return pd.DataFrame(rows)


def provider_from(mapping: dict[str, pd.DataFrame]):
    def _provider(symbol: str) -> pd.DataFrame:
        return mapping.get(symbol, pd.DataFrame())

    return _provider


def buy_sheet(day: date, symbol: str = "ITC") -> dict:
    return {
        "status": "PASS",
        "trade_sheet_type": "SCANNER_CANDIDATES_ONLY",
        "diagnostic_only": False,
        "as_of_date": day.isoformat(),
        "buy_orders_for_tomorrow": [{"ticker": symbol, "action": "BUY", "shares": 10}],
        "exit_orders_for_tomorrow": [],
    }


def first_row(sheet: dict, current: date, provider, **kwargs):
    rows, _ = validate_trade_sheet(sheet, current_date=current, ohlcv_provider=provider, **kwargs)
    assert rows
    return rows[0]


def test_previous_cycle_buy_is_blocked():
    current = date(2026, 5, 29)
    row = first_row(
        buy_sheet(current - timedelta(days=1)),
        current,
        provider_from({"ITC": make_ohlcv(current)}),
    )
    assert row["classification"] == BLOCK
    assert "STALE_SIGNAL" in row["reason_codes"]


def test_current_day_fresh_buy_with_good_technicals_allowed():
    current = date(2026, 5, 29)
    row = first_row(
        buy_sheet(current),
        current,
        provider_from({"ITC": make_ohlcv(current, trend="up", volume_ratio=1.4)}),
        external_technical_states={"ITC": "NEUTRAL"},
    )
    assert row["classification"] == ALLOW
    assert row["promotable"] is True
    assert "FRESH_SIGNAL" in row["reason_codes"]
    assert "DATA_FRESH" in row["reason_codes"]
    assert "VALIDATION_ALLOW" in row["reason_codes"]


def test_strong_sell_external_state_blocks_buy():
    current = date(2026, 5, 29)
    row = first_row(
        buy_sheet(current),
        current,
        provider_from({"ITC": make_ohlcv(current)}),
        external_technical_states={"ITC": "STRONG_SELL"},
    )
    assert row["classification"] == BLOCK
    assert "EXTERNAL_STRONG_SELL_VETO" in row["reason_codes"]


def test_bull_regime_does_not_override_symbol_strong_sell():
    current = date(2026, 5, 29)
    row = first_row(
        buy_sheet(current),
        current,
        provider_from({"ITC": make_ohlcv(current)}),
        external_technical_states={"ITC": "STRONG_SELL"},
        broad_regime="BULL",
    )
    assert row["classification"] == BLOCK
    assert "BULL_REGIME_NOT_SYMBOL_OVERRIDE" in row["reason_codes"]


def test_diagnostic_sheet_blocks_all_candidates():
    current = date(2026, 5, 29)
    sheet = buy_sheet(current)
    sheet["status"] = "WARN_EXTERNAL_DATA"
    sheet["trade_sheet_type"] = "DIAGNOSTIC_ONLY"
    sheet["diagnostic_only"] = True
    row = first_row(sheet, current, provider_from({"ITC": make_ohlcv(current)}))
    assert row["classification"] == BLOCK
    assert "DIAGNOSTIC_SHEET_NON_TRADABLE" in row["reason_codes"]


def test_missing_ohlcv_blocks_candidate():
    current = date(2026, 5, 29)
    row = first_row(buy_sheet(current), current, provider_from({}))
    assert row["classification"] == BLOCK
    assert row["promotable"] is False
    assert "DATA_MISSING" in row["reason_codes"]


def test_stale_ohlcv_blocks_candidate():
    current = date(2026, 5, 29)
    row = first_row(
        buy_sheet(current),
        current,
        provider_from({"ITC": make_ohlcv(current - timedelta(days=3))}),
    )
    assert row["classification"] == BLOCK
    assert row["promotable"] is False
    assert "DATA_STALE" in row["reason_codes"]
    assert "PROMOTION_BLOCKED_STALE_DATA" in row["reason_codes"]


def test_sell_exit_orders_are_reported_not_converted_to_buy():
    current = date(2026, 5, 29)
    sheet = {
        "status": "PASS",
        "as_of_date": current.isoformat(),
        "exit_orders_for_tomorrow": [{"ticker": "ITC", "action": "SELL", "shares": 10}],
        "buy_orders_for_tomorrow": [],
    }
    row = first_row(sheet, current, provider_from({"ITC": make_ohlcv(current)}))
    assert row["action"] == "SELL"
    assert row["classification"] == WATCH
    assert row["not_converted_to_order"] is True
    assert "EXIT_ORDER_REPORTED_ONLY" in row["reason_codes"]


def test_validator_output_contains_reason_codes():
    current = date(2026, 5, 29)
    row = first_row(buy_sheet(current), current, provider_from({"ITC": make_ohlcv(current)}))
    assert row["reason_codes"]
    assert "VALIDATION_" in row["reason_codes"]
