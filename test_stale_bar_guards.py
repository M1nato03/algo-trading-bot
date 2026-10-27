"""Pool B must not trade on a stale bar, nor count one bar twice.

Both guards existed on the rescue branch (rescue/local-engine-work, 2026-08-15)
and ran in the forward rig's golive sandbox until 2026-10-20; they never reached
main, so the 2026-10-21 refresh of golive to main's code dropped them. These
tests drive the real code paths - `get_stock_df` with a stubbed download, and
`evaluate_baseline_exit` called twice on one bar - so each fails on a scanner
without the guards rather than only checking that a name exists.
"""
from __future__ import annotations

import os
from datetime import date, timedelta

import pandas as pd
import pytest

os.environ.setdefault("TRADING_MODE", "paper")
os.environ.setdefault("LIVE_TRADING_ENABLED", "false")


@pytest.fixture
def scanner(monkeypatch):
    import pool_b_scanner
    warnings, sells = [], []
    monkeypatch.setattr(pool_b_scanner, "log", lambda *a, **k: None)
    monkeypatch.setattr(pool_b_scanner, "log_data_warning",
                        lambda ticker, reason: warnings.append((ticker, reason)))
    monkeypatch.setattr(pool_b_scanner, "_sell_position",
                        lambda portfolio, ticker, name, close, reason, today_str:
                        sells.append((ticker, reason)))
    pool_b_scanner._test_warnings, pool_b_scanner._test_sells = warnings, sells
    return pool_b_scanner


def _ohlc(days_old, n=230):
    """n daily bars whose newest bar is `days_old` calendar days before today."""
    idx = pd.date_range(end=pd.Timestamp(date.today() - timedelta(days=days_old)),
                        periods=n, freq="D")
    px = [100.0 + i * 0.1 for i in range(n)]
    return pd.DataFrame({"Open": px, "High": px, "Low": px, "Close": px, "Volume": 1_000},
                        index=idx)


# --- market data must be current --------------------------------------------

@pytest.mark.parametrize("age,usable", [(0, True), (4, True), (5, False), (30, False)])
def test_get_stock_df_skips_a_stale_bar(scanner, monkeypatch, age, usable):
    monkeypatch.setattr(scanner.yf, "download", lambda *a, **k: _ohlc(age))
    df = scanner.get_stock_df("TEST.NS")
    assert (df is not None) is usable
    if not usable:
        assert any("stale" in reason for _, reason in scanner._test_warnings)


def test_a_friday_bar_read_on_tuesday_is_still_usable(scanner):
    """Weekend plus one holiday must not blind the scanner."""
    assert scanner._bar_age_days(_ohlc(4, n=3)) <= scanner.MAX_BAR_AGE_DAYS


# --- one bar counts once toward the SMA200 exit -----------------------------

def _exit(scanner, pos, df, close=120.0, sma200=110.0):
    return scanner.evaluate_baseline_exit(
        {"positions": {"TEST.NS": pos}}, "TEST.NS", pos, "TEST", close, sma200,
        rsi=55.0, dist=9.1, df=df, today_str=date.today().isoformat())


def test_a_rerun_on_the_same_bar_does_not_exit(scanner):
    """Day 1 above SMA200, then the SAME bar again (manual dispatch, holiday)."""
    pos = {"avg_entry": 100.0, "days_above_sma": 0}
    bar = _ohlc(1)
    assert _exit(scanner, pos, bar) is False
    assert pos["days_above_sma"] == 1
    assert _exit(scanner, pos, bar) is False          # same bar: not counted again
    assert pos["days_above_sma"] == 1
    assert scanner._test_sells == []


def test_two_distinct_bars_still_exit(scanner):
    pos = {"avg_entry": 100.0, "days_above_sma": 0}
    assert _exit(scanner, pos, _ohlc(1)) is False
    assert _exit(scanner, pos, _ohlc(0)) is True       # next bar: second close above
    assert scanner._test_sells == [("TEST.NS", "SMA200_MEAN_REVERSION")]


def test_a_close_below_resets_and_records_the_bar(scanner):
    pos = {"avg_entry": 100.0, "days_above_sma": 1, "last_counted_bar": "2000-01-01"}
    bar = _ohlc(0)
    assert _exit(scanner, pos, bar, close=105.0) is False
    assert pos["days_above_sma"] == 0
    assert pos["last_counted_bar"] == bar.index[-1].date().isoformat()
