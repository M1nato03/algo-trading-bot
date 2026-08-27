"""
test_regime_manager.py — Unit Tests for Regime Manager v2
══════════════════════════════════════════════════════════
Covers:
  - Core BULL / BEAR detection
  - 2-day confirmation transitions (BULL→BEAR, BEAR→BULL)
  - Oscillation around SMA (counter reset)
  - SMA boundary handling (|close − SMA| < 0.01%)
  - Stale-data warning generation
  - Data-fetch failure graceful degradation
  - Convenience helpers (is_bull_market, is_bear_market, get_confirmation_status)
  - Cache validity logic

Run with:
    python -m pytest test_regime_manager.py -v
    # or
    python test_regime_manager.py
"""

import json
import os
import sys
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytz

# ── Make sure project root is on the path ────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

IST = pytz.timezone("Asia/Kolkata")


# ─────────────────────────────────────────────────────────────────────────────
# Helper: build a cache state dict for tests
# ─────────────────────────────────────────────────────────────────────────────
def _make_state(
    regime="BULL",
    nifty=20500.0,
    sma200=20000.0,
    pending=None,
    conf_count=0,
    hours_ago=0,
):
    """Return a synthetic master_regime.json payload."""
    ts = datetime.now(IST) - timedelta(hours=hours_ago)
    return {
        "regime":             regime,
        "is_bull":            regime == "BULL",
        "is_bear":            regime == "BEAR",
        "nifty":              nifty,
        "sma200":             sma200,
        "gap_pct":            round((nifty - sma200) / sma200 * 100, 2),
        "timestamp":          ts.isoformat(),
        "source":             "live",
        "pending_regime":     pending,
        "confirmation_count": conf_count,
        "regime_changed":     False,
        "warning":            None,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Test class
# ─────────────────────────────────────────────────────────────────────────────
class TestRegimeManager(unittest.TestCase):
    """Comprehensive unit tests for regime_manager.py v2."""

    # ── setUp / tearDown ──────────────────────────────────────────────────────

    def setUp(self):
        """
        Redirect MASTER_CACHE to a temp file so tests never touch the real
        master_regime.json, and import a fresh copy of regime_manager with
        the patched path.
        """
        self.tmp_dir  = tempfile.mkdtemp()
        self.tmp_cache = os.path.join(self.tmp_dir, "master_regime.json")

        # Patch MASTER_CACHE before importing (module-level constant)
        import regime_manager as rm
        self._original_cache  = rm.MASTER_CACHE
        rm.MASTER_CACHE = self.tmp_cache
        self.rm = rm

    def tearDown(self):
        """Restore original path and clean temp directory."""
        self.rm.MASTER_CACHE = self._original_cache
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _write_cache(self, state: dict):
        """Helper: write a state dict to the temp cache file."""
        with open(self.tmp_cache, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)

    def _read_cache(self) -> dict:
        """Helper: read the temp cache file back as a dict."""
        with open(self.tmp_cache, "r", encoding="utf-8") as f:
            return json.load(f)

    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 1 — Core Logic (_apply_confirmation_logic)
    # ═════════════════════════════════════════════════════════════════════════

    def test_bull_above_sma_stable(self):
        """BULL regime stays BULL when price is clearly above SMA."""
        state = _make_state(regime="BULL", nifty=20500, sma200=20000)
        result = self.rm._apply_confirmation_logic(state, {"last_close": 20500, "sma200": 20000})

        self.assertEqual(result["regime"], "BULL")
        self.assertTrue(result["is_bull"])
        self.assertFalse(result["is_bear"])
        self.assertFalse(result["regime_changed"])
        self.assertIsNone(result["pending_regime"])

    def test_bear_below_sma_stable(self):
        """BEAR regime stays BEAR when price is clearly below SMA."""
        state = _make_state(regime="BEAR", nifty=19500, sma200=20000)
        result = self.rm._apply_confirmation_logic(state, {"last_close": 19500, "sma200": 20000})

        self.assertEqual(result["regime"], "BEAR")
        self.assertTrue(result["is_bear"])
        self.assertFalse(result["is_bull"])
        self.assertFalse(result["regime_changed"])

    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 2 — 2-Day Confirmation: BULL → BEAR
    # ═════════════════════════════════════════════════════════════════════════

    def test_bull_to_bear_day1_pending(self):
        """First close below SMA from BULL sets pending=BEAR but doesn't flip."""
        # Use -50 from SMA (20000), well outside the 0.01% boundary zone (±2)
        state = _make_state(regime="BULL", nifty=20500, sma200=20000,
                            pending=None, conf_count=0)
        result = self.rm._apply_confirmation_logic(state, {"last_close": 19950, "sma200": 20000})

        self.assertEqual(result["regime"], "BULL", "Regime must NOT flip on day 1")
        self.assertEqual(result["pending_regime"], "BEAR")
        self.assertEqual(result["confirmation_count"], 1)
        self.assertFalse(result["regime_changed"])
        self.assertIsNotNone(result["warning"])   # warning should explain pending

    def test_bull_to_bear_day2_confirmed(self):
        """Second consecutive close below SMA confirms BEAR flip."""
        # Simulate state after Day 1 (pending=BEAR, count=1)
        state = _make_state(regime="BULL", nifty=19999, sma200=20000,
                            pending="BEAR", conf_count=1)
        result = self.rm._apply_confirmation_logic(state, {"last_close": 19950, "sma200": 20000})

        self.assertEqual(result["regime"], "BEAR", "Regime must flip to BEAR on day 2")
        self.assertTrue(result["is_bear"])
        self.assertFalse(result["is_bull"])
        self.assertTrue(result["regime_changed"], "regime_changed must be True on flip")
        self.assertIsNone(result["pending_regime"], "pending should clear after confirmation")
        self.assertEqual(result["confirmation_count"], 0, "Counter resets after flip")

    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 3 — 2-Day Confirmation: BEAR → BULL
    # ═════════════════════════════════════════════════════════════════════════

    def test_bear_to_bull_day1_pending(self):
        """First close above SMA from BEAR sets pending=BULL but doesn't flip."""
        # Use +50 from SMA (20000), well outside the 0.01% boundary zone (±2)
        state = _make_state(regime="BEAR", nifty=19500, sma200=20000,
                            pending=None, conf_count=0)
        result = self.rm._apply_confirmation_logic(state, {"last_close": 20050, "sma200": 20000})

        self.assertEqual(result["regime"], "BEAR", "Regime must NOT flip on day 1")
        self.assertEqual(result["pending_regime"], "BULL")
        self.assertEqual(result["confirmation_count"], 1)
        self.assertFalse(result["regime_changed"])

    def test_bear_to_bull_day2_confirmed(self):
        """Second consecutive close above SMA confirms BULL flip."""
        state = _make_state(regime="BEAR", nifty=20001, sma200=20000,
                            pending="BULL", conf_count=1)
        result = self.rm._apply_confirmation_logic(state, {"last_close": 20050, "sma200": 20000})

        self.assertEqual(result["regime"], "BULL")
        self.assertTrue(result["is_bull"])
        self.assertTrue(result["regime_changed"])
        self.assertIsNone(result["pending_regime"])
        self.assertEqual(result["confirmation_count"], 0)

    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 4 — Oscillation / Whipsaw Protection
    # ═════════════════════════════════════════════════════════════════════════

    def test_oscillation_resets_bear_counter(self):
        """
        BULL regime:
          Day 1: below SMA → pending=BEAR, count=1
          Day 2: back above SMA → counter reset, pending=None, still BULL
        """
        # Day 1 already applied — state after Day 1
        state = _make_state(regime="BULL", nifty=19999, sma200=20000,
                            pending="BEAR", conf_count=1)

        # Day 2: price back above SMA (oscillation)
        result = self.rm._apply_confirmation_logic(state, {"last_close": 20100, "sma200": 20000})

        self.assertEqual(result["regime"], "BULL", "Must stay BULL after oscillation")
        self.assertIsNone(result["pending_regime"], "Pending must clear after oscillation")
        self.assertEqual(result["confirmation_count"], 0, "Counter must reset")
        self.assertFalse(result["regime_changed"])
        # Warning should mention oscillation
        self.assertIsNotNone(result["warning"])
        self.assertIn("Oscillation", result["warning"])

    def test_oscillation_resets_bull_counter(self):
        """
        BEAR regime:
          Day 1: above SMA → pending=BULL, count=1
          Day 2: back below SMA → counter reset, still BEAR
        """
        state = _make_state(regime="BEAR", nifty=20001, sma200=20000,
                            pending="BULL", conf_count=1)

        result = self.rm._apply_confirmation_logic(state, {"last_close": 19800, "sma200": 20000})

        self.assertEqual(result["regime"], "BEAR")
        self.assertIsNone(result["pending_regime"])
        self.assertEqual(result["confirmation_count"], 0)
        self.assertFalse(result["regime_changed"])

    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 5 — SMA Boundary Edge Case
    # ═════════════════════════════════════════════════════════════════════════

    def test_price_exactly_at_sma_boundary(self):
        """
        When |close − SMA| < SMA * SMA_BOUNDARY_PCT, the regime must not
        change and a warning must be emitted.
        """
        sma = 20000.0
        # Within 0.01% → boundary = 20000 * 0.0001 = 2.0
        close_at_boundary = sma + 0.5   # 0.5 < 2.0 → inside boundary

        state = _make_state(regime="BULL", nifty=sma, sma200=sma,
                            conf_count=5)
        result = self.rm._apply_confirmation_logic(
            state, {"last_close": close_at_boundary, "sma200": sma}
        )

        self.assertEqual(result["regime"], "BULL", "Regime must not change at SMA boundary")
        self.assertFalse(result["regime_changed"])
        self.assertIsNotNone(result["warning"])
        self.assertIn("boundary", result["warning"].lower())

    def test_price_just_outside_sma_boundary_triggers_pending(self):
        """
        A BULL price that drops just OUTSIDE the boundary zone should
        start the confirmation counter (Day 1 pending BEAR).
        """
        sma = 20000.0
        # SMA_BOUNDARY_PCT = 0.0001 → boundary = 2.0; go 3 below SMA
        close_outside = sma - 3.0

        state = _make_state(regime="BULL", nifty=sma, sma200=sma, conf_count=5)
        result = self.rm._apply_confirmation_logic(
            state, {"last_close": close_outside, "sma200": sma}
        )

        # Should NOT immediately flip — only start pending
        self.assertEqual(result["regime"], "BULL")
        self.assertEqual(result["pending_regime"], "BEAR")
        self.assertEqual(result["confirmation_count"], 1)

    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 6 — Cache Validity Logic
    # ═════════════════════════════════════════════════════════════════════════

    def test_cache_invalid_old_date(self):
        """Cache from yesterday is never valid."""
        yesterday = (datetime.now(IST) - timedelta(days=1)).isoformat()
        cached = _make_state(regime="BULL")
        cached["timestamp"] = yesterday
        self.assertFalse(self.rm._is_cache_valid(cached))

    def test_cache_invalid_today_pre_close(self):
        """Cache stamped at 14:00 today (before 15:20) is invalid."""
        today_14 = datetime.now(IST).replace(hour=14, minute=0, second=0, microsecond=0)
        cached = _make_state()
        cached["timestamp"] = today_14.isoformat()
        self.assertFalse(self.rm._is_cache_valid(cached))

    def test_cache_valid_today_post_close(self):
        """Cache stamped at 15:25 today is valid."""
        today_1525 = datetime.now(IST).replace(hour=15, minute=25, second=0, microsecond=0)
        cached = _make_state()
        cached["timestamp"] = today_1525.isoformat()
        self.assertTrue(self.rm._is_cache_valid(cached))

    def test_cache_invalid_missing_timestamp(self):
        """Cache with no timestamp key is always invalid."""
        cached = _make_state()
        cached.pop("timestamp")
        self.assertFalse(self.rm._is_cache_valid(cached))

    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 7 — Stale Data Warning
    # ═════════════════════════════════════════════════════════════════════════

    def test_stale_detection_old_cache(self):
        """State older than 3 days triggers stale flag."""
        old_state = _make_state(hours_ago=96)  # 4 days old
        is_stale, days_old = self.rm._is_state_stale(old_state)
        self.assertTrue(is_stale)
        self.assertGreater(days_old, 3)

    def test_stale_detection_fresh_cache(self):
        """State from today is NOT stale."""
        fresh_state = _make_state(hours_ago=1)
        is_stale, _ = self.rm._is_state_stale(fresh_state)
        self.assertFalse(is_stale)

    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 8 — get_regime() Integration (mocked yfinance)
    # ═════════════════════════════════════════════════════════════════════════

    def _mock_yf_download(self, close_values, sma=20000.0, end=None):
        """
        Build a mock pd.DataFrame with a proper DatetimeIndex and 'Close' column,
        containing enough rows for the 200-SMA, with the last 'close_values' appended.

        `end` anchors the newest bar. It exists because the confirmation counter
        now counts BARS rather than evaluations: it records the last bar it
        counted and refuses to advance twice on the same one, which is what
        stopped an NSE weekday holiday — where yfinance returns the previous
        session again — from "confirming" a regime flip on data already seen.
        Tests that model consecutive trading days must therefore advance the
        date, as consecutive days actually do. Defaults to today so every other
        test is unaffected.
        """
        import pandas as pd
        import numpy as np

        # Build the index first, then size all columns to the ACTUAL index length.
        # pandas 3.0's date_range can return n-1 rows for freq='B' with a tz-aware
        # end anchor, so deriving n from len(idx) keeps data and index aligned.
        n = self.rm.SMA_PERIOD + 20
        anchor = pd.Timestamp(end) if end is not None else pd.Timestamp.today()
        idx = pd.date_range(end=anchor, periods=n, freq='B', tz='UTC')
        n = len(idx)
        closes = [sma] * n
        for i, v in enumerate(close_values):
            closes[-(len(close_values) - i)] = v

        df = pd.DataFrame(
            {"Close": closes, "Open": closes, "High": closes, "Low": closes, "Volume": [1e6]*n},
            index=idx,
        )
        return df

    @patch("regime_manager.yf.download")
    def test_get_regime_live_bull(self, mock_download):
        """get_regime() returns BULL when price > SMA after 2 confirmations."""
        # Write initial BULL state (count=1, pending=None, no history)
        initial = _make_state(regime="BULL", nifty=20500, sma200=20000,
                              pending=None, conf_count=5)
        self._write_cache(initial)

        # Mock: last close above SMA
        mock_download.return_value = self._mock_yf_download([20500.0], sma=20000.0)

        result = self.rm.get_regime(force_refresh=True)
        self.assertEqual(result["regime"], "BULL")
        self.assertTrue(result["is_bull"])
        self.assertFalse(result["is_bear"])
        self.assertEqual(result["source"], "live")

    @patch("regime_manager.yf.download")
    def test_get_regime_data_failure_maintains_last_known(self, mock_download):
        """When yfinance raises, last confirmed regime is preserved."""
        # Seed a valid BULL state
        initial = _make_state(regime="BULL", nifty=20500, sma200=20000, conf_count=5)
        self._write_cache(initial)

        # Make the download raise
        mock_download.side_effect = RuntimeError("Network error")

        result = self.rm.get_regime(force_refresh=True)

        # Must return the preserved BULL regime, NOT crash
        self.assertEqual(result["regime"], "BULL")
        self.assertEqual(result["source"], "cache")
        self.assertIsNotNone(result["warning"])
        self.assertIn("fetch failed", result["warning"].lower() if result["warning"] else "")

    @patch("regime_manager.yf.download")
    def test_get_regime_insufficient_data_fallback(self, mock_download):
        """Fewer than 200 bars returns last known regime (not crash)."""
        import pandas as pd

        initial = _make_state(regime="BULL", conf_count=5)
        self._write_cache(initial)

        # Only 50 rows — insufficient for SMA
        short_df = pd.DataFrame({"Close": [20000.0] * 50})
        mock_download.return_value = short_df

        result = self.rm.get_regime(force_refresh=True)
        self.assertEqual(result["regime"], "BULL")  # maintains last known

    @patch("regime_manager.yf.download")
    def test_full_bear_flip_cycle(self, mock_download):
        """
        Full cycle test:
          Start BULL → Day 1 below SMA (pending BEAR) → Day 2 below SMA (BEAR confirmed)
        """
        sma_val = 20000.0

        # ── Run 1: BULL, price drops below SMA for the first time ────────────
        initial = _make_state(regime="BULL", nifty=20500, sma200=sma_val, conf_count=10)
        self._write_cache(initial)
        mock_download.return_value = self._mock_yf_download(
            [19990.0], sma=sma_val, end="2026-08-12")

        r1 = self.rm.get_regime(force_refresh=True)
        self.assertEqual(r1["regime"], "BULL",   "Must NOT flip yet on Day 1")
        self.assertEqual(r1["pending_regime"], "BEAR")
        self.assertEqual(r1["confirmation_count"], 1)
        self.assertFalse(r1["regime_changed"])

        # ── Run 2: price stays below SMA → BEAR confirmed ────────────────────
        mock_download.return_value = self._mock_yf_download(
            [19950.0], sma=sma_val, end="2026-08-13")

        r2 = self.rm.get_regime(force_refresh=True)
        self.assertEqual(r2["regime"], "BEAR",   "Must flip to BEAR on Day 2")
        self.assertTrue(r2["regime_changed"])
        self.assertIsNone(r2["pending_regime"])
        self.assertEqual(r2["confirmation_count"], 0)

    @patch("regime_manager.yf.download")
    def test_oscillation_no_false_flip(self, mock_download):
        """
        BULL regime:
          Day 1: below SMA (pending BEAR, count=1)
          Day 2: back above SMA → counter reset, stays BULL (no false flip)
        """
        sma_val = 20000.0
        initial = _make_state(regime="BULL", nifty=20500, sma200=sma_val, conf_count=10)
        self._write_cache(initial)

        # Day 1: below SMA (well outside boundary zone)
        mock_download.return_value = self._mock_yf_download(
            [19900.0], sma=sma_val, end="2026-08-12")
        r1 = self.rm.get_regime(force_refresh=True)
        self.assertEqual(r1["regime"], "BULL")
        self.assertEqual(r1["pending_regime"], "BEAR")

        # Day 2: back above SMA → oscillation reset
        mock_download.return_value = self._mock_yf_download(
            [20200.0], sma=sma_val, end="2026-08-13")
        r2 = self.rm.get_regime(force_refresh=True)
        self.assertEqual(r2["regime"], "BULL", "No false flip after oscillation")
        self.assertIsNone(r2["pending_regime"], "Pending cleared after oscillation")
        self.assertFalse(r2["regime_changed"])


    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 9 — Convenience Helpers
    # ═════════════════════════════════════════════════════════════════════════

    def test_is_bull_market_true(self):
        """is_bull_market() returns True when cache says BULL."""
        self._write_cache(_make_state(regime="BULL"))
        self.assertTrue(self.rm.is_bull_market())
        self.assertFalse(self.rm.is_bear_market())

    def test_is_bear_market_true(self):
        """is_bear_market() returns True when cache says BEAR."""
        self._write_cache(_make_state(regime="BEAR"))
        self.assertTrue(self.rm.is_bear_market())
        self.assertFalse(self.rm.is_bull_market())

    def test_is_bull_market_no_cache(self):
        """is_bull_market() defaults to True when no cache file exists."""
        # Don't write any cache file
        if os.path.exists(self.tmp_cache):
            os.remove(self.tmp_cache)
        self.assertTrue(self.rm.is_bull_market())  # safe default

    def test_get_confirmation_status_stable(self):
        """get_confirmation_status() shows 'stable' when no pending regime."""
        self._write_cache(_make_state(regime="BULL", pending=None, conf_count=10))
        status = self.rm.get_confirmation_status()
        self.assertIn("BULL", status)
        self.assertIn("stable", status)

    def test_get_confirmation_status_pending(self):
        """get_confirmation_status() shows pending regime details when transitioning."""
        self._write_cache(_make_state(regime="BULL", pending="BEAR", conf_count=1))
        status = self.rm.get_confirmation_status()
        self.assertIn("BULL", status)
        self.assertIn("BEAR", status)
        self.assertIn("pending", status)

    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 10 — get_regime_from_cache()
    # ═════════════════════════════════════════════════════════════════════════

    def test_get_regime_from_cache_returns_dict(self):
        """get_regime_from_cache() always returns a dict with required keys."""
        self._write_cache(_make_state(regime="BEAR"))
        r = self.rm.get_regime_from_cache()
        required_keys = ["regime", "is_bull", "is_bear", "nifty", "sma200",
                         "gap_pct", "timestamp", "source",
                         "pending_regime", "confirmation_count", "regime_changed", "warning"]
        for key in required_keys:
            self.assertIn(key, r, f"Key '{key}' missing from get_regime_from_cache()")

    def test_get_regime_from_cache_no_file(self):
        """get_regime_from_cache() with no file returns safe BULL default."""
        if os.path.exists(self.tmp_cache):
            os.remove(self.tmp_cache)
        r = self.rm.get_regime_from_cache()
        self.assertEqual(r["regime"], "BULL")  # safe default

    def test_get_regime_from_cache_corrupt_file(self):
        """get_regime_from_cache() with corrupt JSON returns safe BULL default."""
        with open(self.tmp_cache, "w") as f:
            f.write("{invalid json !!$$")
        r = self.rm.get_regime_from_cache()
        self.assertEqual(r["regime"], "BULL")  # safe default


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 65)
    print("  REGIME MANAGER v2 — EDGE CASE TEST SUITE")
    print("=" * 65)
    unittest.main(verbosity=2)
