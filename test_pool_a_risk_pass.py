"""Unit tests for paper_trader._pool_a_risk_pass (Pool A stop-loss + kill switch).

All network (get_current_price) and broker (route_dummy_order) calls are mocked;
these tests never hit yfinance or write broker logs.
"""
from unittest.mock import patch

import pytest

import paper_trader as pt


def _pf(cash, positions):
    return {"cash": float(cash), "positions": positions, "trade_history": []}


def _pos(entry, shares, strategy="MOM"):
    return {"entry_price": float(entry), "shares": shares, "strategy": strategy, "rationale": "t"}


def test_noop_when_no_flags(monkeypatch):
    for k in ("POOL_A_STOP_PCT", "MAX_DRAWDOWN_PCT", "TRADING_HALTED"):
        monkeypatch.delenv(k, raising=False)
    pf = _pf(1000, {"AAA": _pos(100, 10)})
    with patch.object(pt, "get_current_price") as gp:
        halted, reason = pt._pool_a_risk_pass(pf)
    assert halted is False and reason == ""
    assert "AAA" in pf["positions"]          # untouched
    gp.assert_not_called()                    # no price fetch when fully inactive


def test_stop_loss_triggers(monkeypatch):
    monkeypatch.setenv("POOL_A_STOP_PCT", "0.20")
    monkeypatch.delenv("MAX_DRAWDOWN_PCT", raising=False)
    monkeypatch.delenv("TRADING_HALTED", raising=False)
    pf = _pf(1000, {"AAA": _pos(100, 10)})
    with patch.object(pt, "get_current_price", return_value=75.0), \
         patch.object(pt, "route_dummy_order") as ro:
        halted, _ = pt._pool_a_risk_pass(pf)   # -25% <= -20% -> stop out
    assert "AAA" not in pf["positions"]
    # Proceeds NET of execution cost. This asserted the gross `1000 + 75 * 10`,
    # which encoded the defect: Pool A charged nothing to trade while Pool B
    # charged 10bps and the Pool A daily sheet charged 40bps, so the two pools'
    # equity curves were never comparable with each other or with any backtest.
    # Rates now come from broker_fee_config_assumptions.csv via live_costs.
    # Asserting the exact net figure keeps this a guard that costs ARE charged,
    # rather than loosening it to a tolerance.
    proceeds = 75 * 10
    assert pf["cash"] == pytest.approx(1000 + proceeds - pt.execution_cost(proceeds, "sell"))
    assert pf["trade_history"][-1]["pnl"] < (75 - 100) * 10, "P&L must include the fee"
    assert pf["trade_history"][-1]["reason"].startswith("STOP_LOSS")
    ro.assert_called_once()
    assert halted is False


def test_stop_not_triggered_on_small_drop(monkeypatch):
    monkeypatch.setenv("POOL_A_STOP_PCT", "0.20")
    monkeypatch.delenv("MAX_DRAWDOWN_PCT", raising=False)
    monkeypatch.delenv("TRADING_HALTED", raising=False)
    pf = _pf(1000, {"AAA": _pos(100, 10)})
    with patch.object(pt, "get_current_price", return_value=90.0):   # -10% > -20%
        pt._pool_a_risk_pass(pf)
    assert "AAA" in pf["positions"]


def test_defensive_etf_never_stopped(monkeypatch):
    monkeypatch.setenv("POOL_A_STOP_PCT", "0.10")
    monkeypatch.delenv("MAX_DRAWDOWN_PCT", raising=False)
    monkeypatch.delenv("TRADING_HALTED", raising=False)
    pf = _pf(1000, {"GOLDBEES": _pos(100, 10, strategy="BEAR_ETF")})
    with patch.object(pt, "get_current_price", return_value=50.0):   # -50% but defensive
        pt._pool_a_risk_pass(pf)
    assert "GOLDBEES" in pf["positions"]


def test_manual_kill_switch_blocks_but_does_not_force_sell(monkeypatch):
    monkeypatch.setenv("TRADING_HALTED", "true")
    monkeypatch.delenv("POOL_A_STOP_PCT", raising=False)
    monkeypatch.delenv("MAX_DRAWDOWN_PCT", raising=False)
    pf = _pf(1000, {"AAA": _pos(100, 10)})
    with patch.object(pt, "get_current_price", return_value=100.0):
        halted, reason = pt._pool_a_risk_pass(pf)
    assert halted is True and reason
    assert "AAA" in pf["positions"]           # halt gates NEW deployment, not exits


def test_drawdown_halt(monkeypatch):
    monkeypatch.setenv("MAX_DRAWDOWN_PCT", "0.20")
    monkeypatch.delenv("POOL_A_STOP_PCT", raising=False)
    monkeypatch.delenv("TRADING_HALTED", raising=False)
    pf = _pf(1000, {"AAA": _pos(100, 5)})     # mtm 500 -> equity 1500
    pf["peak_equity"] = 2000.0                 # 1500 is 25% below peak
    with patch.object(pt, "get_current_price", return_value=100.0):
        halted, reason = pt._pool_a_risk_pass(pf)
    assert halted is True
    assert "drawdown" in reason.lower()
