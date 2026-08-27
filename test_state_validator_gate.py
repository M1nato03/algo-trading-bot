"""The pre-trade state gate must be able to fail.

`validate_state_before_trading` is stage 3 of the daily bot and is marked
`critical=True` (`run_daily_paper_bot_ci.py`), and `pool_b_scanner._new_entries_allowed`
depends on it. On 2026-08-15 it could not fail for Pool A:

  * `detect_orphaned_trades` read `state.get("trades", [])`. Neither state file
    has a `trades` key — Pool A's is cash/positions/trade_history/last_rebalance
    — so the loop never executed and it always returned []. Every check inside
    was dead. It also dereferenced `state["portfolio"]`, which does not exist
    either, so the first real record would have raised KeyError.
  * `validate_capital_accounting` read `current_equity`, which Pool A does not
    carry. `total_capital` came out 0, was overwritten with the computed total,
    and was then compared against itself: variance 0, shrinkage test always
    False, unconditional PASS.

Each test below fails against that old behaviour.
"""
from __future__ import annotations

import pytest

from state_validator import StateValidator


@pytest.fixture
def v():
    return StateValidator()


# --- detect_orphaned_trades reads the keys that actually exist ---------------

def test_finds_malformed_open_position(v):
    """A position with no shares and no entry price must be reported."""
    state = {
        "cash": 100_000.0,
        "positions": {"ACME": {"shares": 0, "entry_price": 0}},
        "trade_history": [],
    }
    issues = v.detect_orphaned_trades(state, "probe")
    assert len(issues) == 1
    flat = " ".join(issues[0]["issues"])
    assert "no shares" in flat
    assert "no entry price" in flat


def test_finds_position_larger_than_the_book(v):
    state = {
        "cash": 1_000.0,
        "current_equity": 50_000.0,
        "positions": {"ACME": {"shares": 100, "entry_price": 5_000.0,
                               "entry_date": "2026-01-01"}},
        "trade_history": [],
    }
    issues = v.detect_orphaned_trades(state, "probe")
    assert any("exceeds capital" in i for x in issues for i in x["issues"])


def test_accepts_either_ticker_or_symbol_in_history(v):
    """Pool A history keys the instrument as `symbol`, Pool B as `ticker`.

    Requiring `ticker` flagged all 25 genuine Pool A records — the same
    wrong-key-name bug this function exists to catch, committed again.
    """
    pool_a = {"cash": 1.0, "positions": {},
              "trade_history": [{"symbol": "ACME", "action": "BUY", "date": "2026-01-01"}]}
    pool_b = {"cash": 1.0, "positions": {},
              "trade_history": [{"ticker": "ACME", "action": "BUY", "date": "2026-01-01"}]}
    assert v.detect_orphaned_trades(pool_a, "A") == []
    assert v.detect_orphaned_trades(pool_b, "B") == []


def test_flags_history_record_with_no_instrument(v):
    state = {"cash": 1.0, "positions": {}, "trade_history": [{"pnl": 5}]}
    issues = v.detect_orphaned_trades(state, "probe")
    assert len(issues) == 1
    assert "ticker/symbol" in issues[0]["issues"][0]


def test_does_not_flag_a_healthy_book(v):
    """The gate must not cry wolf: universe membership is NOT an error.

    Pool B's real universe is the live NIFTY-200 fetch, not the 78-symbol
    approved_universe.json fallback, and Pool A holds GOLDBEES/EBBETF0430 by
    design. A first pass flagged all of them.
    """
    state = {
        "cash": 10_000.0,
        "current_equity": 60_000.0,
        "positions": {"GOLDBEES": {"shares": 10, "entry_price": 50.0,
                                   "entry_date": "2026-01-01"}},
        "trade_history": [{"symbol": "GOLDBEES", "action": "BUY", "date": "2026-01-01"}],
    }
    assert v.detect_orphaned_trades(state, "probe") == []


# --- capital accounting must not validate against a number it invented -------

def test_missing_equity_is_unverified_not_verified(v):
    state = {"cash": 500.0, "positions": {}, "trade_history": []}
    out = v.validate_capital_accounting(state, "Pool A")
    assert out["capital_verifiable"] is False
    assert "UNVERIFIED" in out["note"]


def test_overstated_equity_fails(v):
    """Rs900k claimed against Rs1k of real assets must not pass."""
    state = {"cash": 1_000.0, "current_equity": 900_000.0,
             "positions": {}, "trade_history": []}
    assert v.validate_capital_accounting(state, "probe")["is_valid"] is False


def test_consistent_equity_passes(v):
    state = {"cash": 10_000.0, "current_equity": 60_000.0,
             "positions": {"ACME": {"shares": 10, "entry_price": 5_000.0,
                                    "current_price": 5_000.0}},
             "trade_history": []}
    out = v.validate_capital_accounting(state, "probe")
    assert out["capital_verifiable"] is True
    assert out["is_valid"] is True


# --- the vault alarm exists AND covers the state the book is in --------------

def test_vault_alarm_fires_when_depleted_with_t3_open(v):
    """The live state on 2026-08-15: Rs3,761 of Rs50,000 with 2 T3 positions.

    `_generate_vault_warning` was never called from the report, and it also had
    no branch for "nearly empty AND rescues live" — the most dangerous case,
    because the next rescue cannot be funded.
    """
    msg = v._generate_vault_warning(3_761.66, [{"t3": True}, {"t3": True}])
    assert msg is not None
    assert "cannot be funded" in msg


def test_vault_alarm_fires_when_depleted_with_no_t3(v):
    assert v._generate_vault_warning(3_761.66, []) is not None


def test_vault_alarm_silent_when_healthy(v):
    assert v._generate_vault_warning(50_000.0, []) is None


def test_report_surfaces_the_vault_and_unverified_warnings(v):
    """End to end: both signals must reach the report a human reads."""
    report = v.generate_validation_report()
    joined = " ".join(str(w) for w in report["warnings"])
    assert "Vault nearly depleted" in joined
    assert "UNVERIFIED" in joined
