"""The live kill switches must actually stop things.

Three defects fixed on 2026-08-15, each of which made a control look like
protection it did not provide:

  * `MAX_DRAWDOWN_PCT` is consumed as a FRACTION but named `_PCT`. Setting it to
    15 — the obvious reading — meant a 1500% limit, so the drawdown halt could
    never fire however carefully it was armed.
  * A portfolio more than 14 days stale was WIPED and replaced with a fresh
    Rs5,00,000 book, positions and all, and the run reported success.
  * `get_stock_df` validated emptiness, columns and bar count but never
    recency, so a holiday or a lagging feed had the scanner book a previous
    session's price stamped with today's date.
"""
from __future__ import annotations

import importlib
import json
import os
import tempfile
from datetime import date, timedelta

import pandas as pd
import pytest

os.environ.setdefault("TRADING_MODE", "paper")
os.environ.setdefault("LIVE_TRADING_ENABLED", "false")


@pytest.fixture
def rt(monkeypatch):
    import runtime_utils
    monkeypatch.delenv("MAX_DRAWDOWN_PCT", raising=False)
    monkeypatch.delenv("TRADING_HALTED", raising=False)
    return importlib.reload(runtime_utils)


# --- drawdown limit units ----------------------------------------------------

PEAK = 559_919.0


@pytest.mark.parametrize("raw", ["15", "0.15"])
def test_fifteen_percent_means_fifteen_percent(rt, monkeypatch, raw):
    """Both spellings must arm the same limit."""
    monkeypatch.setenv("MAX_DRAWDOWN_PCT", raw)
    assert rt.risk_setting("max_drawdown_pct", "MAX_DRAWDOWN_PCT") == pytest.approx(0.15)


def test_drawdown_halt_fires_past_the_limit(rt, monkeypatch):
    monkeypatch.setenv("MAX_DRAWDOWN_PCT", "15")
    halted, why = rt.drawdown_halt(450_000.0, PEAK)      # -19.6%
    assert halted is True
    assert "19.6%" in why and "15.0%" in why


def test_drawdown_halt_silent_inside_the_limit(rt, monkeypatch):
    monkeypatch.setenv("MAX_DRAWDOWN_PCT", "15")
    assert rt.drawdown_halt(544_614.0, PEAK)[0] is False   # -2.7%, today's book


def test_drawdown_halt_disabled_when_unset(rt):
    """Safe by default: no limit configured means no halt, not a halt at 0."""
    assert rt.drawdown_halt(450_000.0, PEAK) == (False, "")


# --- the remote kill switch --------------------------------------------------

def test_env_halt_stops_new_entries(rt, monkeypatch):
    """This is the path trading_bot.yml wires to the TRADING_HALTED repo
    variable, because runtime_control.json is gitignored and therefore absent
    from the Actions checkout — the dashboard button cannot reach a scheduled
    run."""
    monkeypatch.setenv("TRADING_HALTED", "1")
    monkeypatch.setenv("TRADING_HALT_REASON", "halted from the repo variable")
    rt2 = importlib.reload(rt)
    halted, why = rt2.trading_halted()
    assert halted is True
    assert "repo variable" in why


def test_no_halt_by_default(rt):
    assert rt.trading_halted() == (False, "")


# --- stale state halts instead of wiping ------------------------------------

@pytest.fixture
def scanner(monkeypatch):
    import pool_b_scanner
    monkeypatch.delenv("POOL_B_ACCEPT_STALE_STATE", raising=False)
    return pool_b_scanner


def _write(path, payload):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)


STALE = "2026-01-01"


def test_stale_state_with_positions_halts(scanner, monkeypatch, tmp_path):
    """Eight positions and Rs5.44L must never become a fresh book silently."""
    f = tmp_path / "t.json"
    _write(f, {"last_scan": STALE, "current_equity": 544_614.0, "cash": 1_000.0,
               "positions": {"A": {"shares": 1}, "B": {"shares": 2}},
               "trade_history": []})
    monkeypatch.setattr(scanner, "TRADES_FILE", str(f))
    with pytest.raises(scanner.StalePortfolioError) as err:
        scanner.load_portfolio()
    assert "2 open position" in str(err.value)


def test_stale_but_empty_state_may_reset(scanner, monkeypatch, tmp_path):
    """Wiping is only safe when there is nothing to lose."""
    f = tmp_path / "t.json"
    _write(f, {"last_scan": STALE, "cash": 1_000.0, "positions": {}, "trade_history": []})
    monkeypatch.setattr(scanner, "TRADES_FILE", str(f))
    assert scanner.load_portfolio()["positions"] == {}


def test_override_resumes_on_stale_state(scanner, monkeypatch, tmp_path):
    f = tmp_path / "t.json"
    _write(f, {"last_scan": STALE, "cash": 1_000.0,
               "positions": {"A": {"shares": 1}}, "trade_history": []})
    monkeypatch.setattr(scanner, "TRADES_FILE", str(f))
    monkeypatch.setenv("POOL_B_ACCEPT_STALE_STATE", "1")
    assert len(scanner.load_portfolio()["positions"]) == 1


# --- market data must be current --------------------------------------------

def _frame(days_old):
    idx = pd.date_range(end=pd.Timestamp(date.today() - timedelta(days=days_old)),
                        periods=3, freq="D")
    return pd.DataFrame({"Close": [1.0, 2.0, 3.0]}, index=idx)


@pytest.mark.parametrize("age,stale", [(0, False), (4, False), (8, True), (30, True)])
def test_bar_age_decides_staleness(scanner, age, stale):
    assert (scanner._bar_age_days(_frame(age)) > scanner.MAX_BAR_AGE_DAYS) is stale


def test_a_friday_bar_read_on_tuesday_is_still_usable(scanner):
    """Weekend plus one holiday must not blind the scanner."""
    assert scanner._bar_age_days(_frame(4)) <= scanner.MAX_BAR_AGE_DAYS


# --- T2 sizing ---------------------------------------------------------------

def test_t2_budget_ignores_a_previous_closed_cycle(scanner):
    """A name sold and re-bought must not carry its old spend forward."""
    pf = {"positions": {"X": {"entry_date": "2026-08-01"}},
          "trade_history": [
              {"ticker": "X", "tranche": 1, "action": "BUY",
               "date": "2026-01-05", "cost_incl_comm": 54_000.0},
              {"ticker": "X", "tranche": 1, "action": "BUY",
               "date": "2026-08-01", "cost_incl_comm": 27_000.0}]}
    assert scanner._slot_t2_cash(pf, "X") == pytest.approx(scanner.SLOT_BUDGET - 27_000.0)


def test_t2_budget_counts_a_record_with_no_date(scanner):
    """Missing date must read as current, not ancient.

    A first version used `date >= entry_date`, so an undated record compared
    "" >= "2026-08-01" = False, was dropped, and handed T2 a full empty slot.
    test_vault_logic caught it — the same infer-from-a-date-string bug this
    audit flagged elsewhere.
    """
    pf = {"positions": {"Y": {"entry_date": "2026-08-01"}},
          "trade_history": [{"ticker": "Y", "tranche": 1, "action": "BUY",
                             "cost_incl_comm": scanner.SLOT_BUDGET}]}
    assert scanner._slot_t2_cash(pf, "Y") == 0.0
