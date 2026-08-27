"""Failures must look like failures.

Five places where something going wrong produced a normal-looking result, fixed
2026-08-15 after the main debug pass:

  * `_has_sell_after` inferred "this position was closed" from a date STRING, so
    a SELL with a missing or malformed date read as "never sold" and triggered a
    wholesale rollback of cash, positions and trade_history to the backup. It
    also skipped PARTIAL_SELL entirely. Third instance of the same
    infer-from-a-date bug in this codebase, after G8 in qs_validate and a first
    cut of `_slot_t2_cash`.
  * `validate_pool_b_sync_state` hardcoded `is_valid: True`, so it could never
    say no about anything.
  * PARTIAL_SELL P&L was dropped from every summary.
  * An empty Pool B universe saved a fresh status file and returned, so the
    CRITICAL stage recorded PASS on a day nothing was scanned.
  * `master_moc_pipeline` printed SUCCESSFULLY and exited 0 even when zero
    tickers produced features.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("TRADING_MODE", "paper")
os.environ.setdefault("LIVE_TRADING_ENABLED", "false")

import pool_b_scanner as scanner  # noqa: E402
from state_validator import StateValidator  # noqa: E402

ENTRY = "2026-08-01"


def _hist(*trades):
    return {"trade_history": list(trades)}


# --- a rollback is destructive; it needs real evidence ----------------------

def test_sell_with_missing_date_counts_as_closed():
    """`"" >= "2026-08-01"` is False, which used to mean "never sold"."""
    pf = _hist({"ticker": "X", "action": "SELL"})
    assert scanner._has_sell_after(pf, "X", ENTRY) is True


def test_sell_with_malformed_date_counts_as_closed():
    pf = _hist({"ticker": "X", "action": "SELL", "date": "10-Aug-26"})
    assert scanner._has_sell_after(pf, "X", ENTRY) is True


def test_partial_sell_counts_as_closed():
    pf = _hist({"ticker": "X", "action": "PARTIAL_SELL", "date": "2026-08-09"})
    assert scanner._has_sell_after(pf, "X", ENTRY) is True


def test_sell_from_a_previous_cycle_does_not_count():
    """The guard must still catch a genuinely lost position."""
    pf = _hist({"ticker": "X", "action": "SELL", "date": "2026-01-05"})
    assert scanner._has_sell_after(pf, "X", ENTRY) is False


def test_no_sell_at_all_does_not_count():
    pf = _hist({"ticker": "X", "action": "BUY", "date": ENTRY})
    assert scanner._has_sell_after(pf, "X", ENTRY) is False


# --- the sync validator can now say no --------------------------------------

def test_sync_validator_fails_on_inconsistent_source():
    v = StateValidator()
    bad = {"positions": {"X": {"total_shares": 100, "shares_t1": 30,
                               "shares_t2": 30, "shares_t3": 0}}}
    out = v.validate_pool_b_sync_state(bad)
    assert out["is_valid"] is False
    assert "total_shares 100" in out["source_errors"][0]


def test_sync_validator_passes_a_consistent_source():
    v = StateValidator()
    good = {"positions": {"X": {"total_shares": 60, "shares_t1": 30,
                                "shares_t2": 30, "shares_t3": 0}}}
    assert v.validate_pool_b_sync_state(good)["is_valid"] is True


def test_stale_display_file_warns_but_does_not_gate():
    """A stale dashboard file is not a trading hazard — the scanner reads the
    source of truth. It must warn without blocking."""
    v = StateValidator()
    out = v.validate_pool_b_sync_state(
        {"positions": {"X": {"total_shares": 60, "shares_t1": 60}}})
    assert out["is_valid"] is True
    assert "derived-file drift only warns" in out["checks"]


# --- an empty universe is an incident, not a quiet day ----------------------

def test_empty_universe_raises(monkeypatch):
    monkeypatch.setattr(scanner, "load_universe", lambda: [])
    with pytest.raises(RuntimeError, match="universe is empty"):
        scanner.run_scan()


# --- PARTIAL_SELL is money and must be counted ------------------------------

def test_partial_sell_is_in_the_realised_stats():
    """Dormant while POOL_B_EXIT_MODE is 'baseline'; a live hole the moment
    hybrid_partial is switched on."""
    import inspect
    src = inspect.getsource(scanner)
    sell_only = src.count('t.get("action") == "SELL"]')
    assert sell_only == 0, "a summary still filters SELL only, dropping PARTIAL_SELL"
