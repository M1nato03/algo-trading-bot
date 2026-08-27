"""
regime_manager.py — Single Source of Truth for Market Regime  (v2 — Edge-Case Hardened)
═════════════════════════════════════════════════════════════════════════════════════════
All files (paper_trader.py, pool_b_scanner.py, daily_updater.py, dashboard.py)
must import from this module.  Nobody calculates NIFTY 200-SMA independently.

CACHE LOGIC:
  - After a successful fetch, result is written to master_regime.json with a
    timestamp.
  - On subsequent reads, if the cached timestamp is from today AND after
    15:20 IST (market close window), the cache is considered valid and
    no yfinance download is performed.
  - If the cache is stale (pre-15:20 from today, or from a previous day),
    a fresh download is forced.

2-DAY CONFIRMATION LOGIC  (v2 addition):
  - A regime flip (BULL→BEAR or BEAR→BULL) requires CONFIRMATION_DAYS=2
    consecutive daily closes on the new side of the 200-SMA before
    master_regime.json reflects the change.
  - This prevents single-bar whipsaws from triggering a regime switch.
  - Confirmation progress is persisted inside master_regime.json so it
    survives weekend gaps and GitHub Actions restarts.
  - If the price oscillates back before confirmation, the counter resets.

EDGE CASES HANDLED  (v2 additions):
  1. Oscillation around SMA  → confirmation counter resets if price crosses back
  2. Weekend / Holiday gaps  → state persisted across non-trading days
  3. Data latency / failure  → fail-safe: maintain LAST KNOWN confirmed regime
  4. SMA boundary (|close − SMA| < 0.01%)  → maintain current regime + warning
  5. Stale state file (>3 trading days)     → warning emitted, never crashes

RETURNED DICT (get_regime()) always has these keys:
  {
    "regime":              "BULL" | "BEAR",
    "is_bull":             True | False,
    "is_bear":             True | False,
    "nifty":               float,    # latest daily close
    "sma200":              float,    # 200-day SMA value
    "gap_pct":             float,    # (nifty - sma200) / sma200 * 100
    "timestamp":           str,      # ISO-8601 IST timestamp of last calculation
    "source":              "live" | "cache",
    # ------- v2 fields (new) -------
    "pending_regime":      "BULL" | "BEAR" | None,   # regime waiting for confirmation
    "confirmation_count":  int,      # consecutive closes confirming pending regime
    "regime_changed":      bool,     # True only in the run where flip was confirmed
    "warning":             str | None  # any edge-case warning message
  }
"""

import os
import json
import logging
from datetime import datetime, time as dtime, timedelta

import pytz
import yfinance as yf

from runtime_utils import configure_utf8, safe_load_json, safe_write_json

configure_utf8()

logger = logging.getLogger(__name__)

# ─── Config ───────────────────────────────────────────────────────────────────
SCRIPT_DIR        = os.path.dirname(os.path.abspath(__file__))
MASTER_CACHE      = os.path.join(SCRIPT_DIR, "master_regime.json")
BENCHMARK         = "^NSEI"
SMA_PERIOD        = 200
DATA_PERIOD       = "18mo"          # ~18 months — enough for 200-SMA + buffer
IST               = pytz.timezone("Asia/Kolkata")

# Confirmation: require N consecutive closes on the new side before flipping
CONFIRMATION_DAYS = 2

# Time after which the current day's cache is considered valid
MARKET_CLOSE_TIME = dtime(15, 20, 0)  # 15:20 IST

# SMA boundary tolerance — avoid regime noise when price is virtually AT SMA
SMA_BOUNDARY_PCT  = 0.0001           # 0.01% of SMA value

# If the cache is older than this many calendar days, emit a stale-data warning
STALE_THRESHOLD_DAYS = 3


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _default_regime(source: str = "cache") -> dict:
    """Safe default: BULL so Pool A runs normally and Pool B stays idle."""
    return {
        "regime":             "BULL",
        "is_bull":            True,
        "is_bear":            False,
        "nifty":              0.0,
        "sma200":             0.0,
        "gap_pct":            0.0,
        "timestamp":          datetime.now(IST).isoformat(),
        "source":             source,
        # v2 confirmation fields
        "pending_regime":     None,
        "confirmation_count": 0,
        "regime_changed":     False,
        "warning":            None,
    }


def _load_cache() -> dict | None:
    """Read master_regime.json.  Returns None if missing or corrupt."""
    if not os.path.exists(MASTER_CACHE):
        return None
    cached = safe_load_json(MASTER_CACHE, None, create_if_missing=False)
    return cached if isinstance(cached, dict) else None


def _save_cache(payload: dict) -> None:
    """Write to master_regime.json atomically via a temp file."""
    safe_write_json(MASTER_CACHE, payload)


def _is_cache_valid(cached: dict) -> bool:
    """
    Cache is VALID only if:
      1. The timestamp is from today (IST date matches).
      2. The timestamp is at or after 15:20 IST.
    Any pre-market or mid-session cache is stale and must be refreshed.
    """
    try:
        ts_str = cached.get("timestamp", "")
        if not ts_str:
            return False

        ts = datetime.fromisoformat(ts_str)
        if ts.tzinfo is None:
            ts = IST.localize(ts)
        else:
            ts = ts.astimezone(IST)

        now_ist = datetime.now(IST)
        today   = now_ist.date()

        if ts.date() != today:
            return False

        if ts.time() < MARKET_CLOSE_TIME:
            return False

        return True
    except Exception:
        return False


def _is_state_stale(cached: dict) -> tuple[bool, int]:
    """
    Returns (is_stale, days_old).
    Stale = cache timestamp is more than STALE_THRESHOLD_DAYS calendar days old.
    """
    try:
        ts_str = cached.get("timestamp", "")
        if not ts_str:
            return True, 999

        ts = datetime.fromisoformat(ts_str)
        if ts.tzinfo is None:
            ts = IST.localize(ts)
        else:
            ts = ts.astimezone(IST)

        now_ist  = datetime.now(IST)
        days_old = (now_ist - ts).days
        return days_old > STALE_THRESHOLD_DAYS, days_old
    except Exception:
        return True, 999


def _fix_columns(df):
    """Flatten MultiIndex columns produced by yfinance v0.2+."""
    import pandas as pd
    if isinstance(df.columns, pd.MultiIndex):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except (KeyError, TypeError):
            try:
                df.columns = df.columns.droplevel(-1)
            except Exception:
                pass
    return df


# ─── Core Confirmation Logic ───────────────────────────────────────────────────

def _apply_confirmation_logic(cached: dict, data: dict) -> dict:
    """
    Apply the 2-day confirmation regime transition logic.

    Rules:
      • A *confirmed* regime switch requires CONFIRMATION_DAYS consecutive
        closes on the opposite side of the 200-SMA.
      • If price oscillates back before confirmation, reset pending counter.
      • If price is exactly at SMA boundary, maintain current regime.

    Args:
        cached:  The previously persisted regime state dict.
        data:    Fresh market data dict with keys: last_close, sma200.

    Returns:
        Updated regime state dict (not yet saved to disk).
    """
    last_close       = data["last_close"]
    sma200           = data["sma200"]

    current_regime   = cached.get("regime", "BULL")
    pending_regime   = cached.get("pending_regime", None)
    confirmation_count = int(cached.get("confirmation_count", 0))
    warning          = None
    regime_changed   = False

    # CONFIRMATION_DAYS counts BARS, not evaluations. Nothing recorded which bar
    # had already been counted: the same-day cache guard covered a repeat run on
    # one date, but not an NSE weekday HOLIDAY, where the date differs, the
    # cache is invalid, yfinance returns the SAME previous-session bar, and the
    # counter advanced on data it had already seen. CONFIRMATION_DAYS is 2, so a
    # flip could be "confirmed" by one real bar plus one holiday re-read of it —
    # and that flip switches Pool A between momentum and gold/debt and turns
    # Pool B on or off entirely.
    bar_id = data.get("last_bar_date") or data.get("as_of") or None
    if bar_id and cached.get("last_counted_bar") == bar_id:
        logger.info("regime: bar %s already counted; leaving confirmation at %d",
                    bar_id, confirmation_count)
        cached["warning"] = None
        return cached
    if bar_id:
        cached["last_counted_bar"] = bar_id

    # ── Edge Case: price exactly at SMA boundary ──────────────────────────────
    boundary = sma200 * SMA_BOUNDARY_PCT
    if abs(last_close - sma200) < boundary:
        warning = (
            f"⚠️  NIFTY exactly at 200-SMA boundary "
            f"(Close ₹{last_close:,.2f} vs SMA ₹{sma200:,.2f}) — "
            f"maintaining current {current_regime} regime"
        )
        logger.warning(warning)
        # Don't change anything — preserve current confirmed state
        cached["warning"] = warning
        cached["regime_changed"] = False
        return cached

    above_sma = last_close > sma200

    # ── Determine what the "target" regime would be based on today's close ────
    signal_regime = "BULL" if above_sma else "BEAR"
    opposite_regime = "BEAR" if current_regime == "BULL" else "BULL"

    if signal_regime == current_regime:
        # ── Price confirms existing regime ────────────────────────────────────
        if pending_regime is not None and pending_regime != current_regime:
            # We were tracking a flip signal, but price returned — RESET
            warning = (
                f"🔄 Oscillation detected: {opposite_regime} signal cancelled "
                f"(price back on {current_regime} side of SMA). Counter reset."
            )
            logger.info(warning)
            pending_regime     = None
            confirmation_count = 0
        else:
            # Normal continuation — increment stability counter
            confirmation_count = min(confirmation_count + 1, 999)      # cap to avoid overflow
        # Pending cleared; no flip
    else:
        # ── Price signals a potential regime change ───────────────────────────
        if pending_regime == signal_regime:
            # Consecutive day in new direction — increment confirmation
            confirmation_count += 1
            if confirmation_count >= CONFIRMATION_DAYS:
                # ✅ CONFIRMED FLIP
                logger.info(
                    f"{'🐂' if signal_regime == 'BULL' else '🐻'} REGIME FLIP CONFIRMED: "
                    f"{current_regime} → {signal_regime} "
                    f"({CONFIRMATION_DAYS} consecutive closes confirmed)"
                )
                current_regime     = signal_regime
                pending_regime     = None
                confirmation_count = 0
                regime_changed     = True
            else:
                # Not yet confirmed
                warning = (
                    f"⏳ {signal_regime} signal detected — "
                    f"Day {confirmation_count}/{CONFIRMATION_DAYS} confirming. "
                    f"Current regime unchanged: {current_regime}"
                )
                logger.info(warning)
        else:
            # First day of new signal (or counter was None/different)
            pending_regime     = signal_regime
            confirmation_count = 1
            warning = (
                f"👀 Potential {signal_regime} regime emerging "
                f"(Day 1/{CONFIRMATION_DAYS}) — current regime: {current_regime}"
            )
            logger.info(warning)

    # ── Build updated state ───────────────────────────────────────────────────
    is_bull = (current_regime == "BULL")
    cached.update({
        "regime":             current_regime,
        "is_bull":            is_bull,
        "is_bear":            not is_bull,
        "nifty":              round(last_close, 2),
        "sma200":             round(sma200, 2),
        "gap_pct":            round((last_close - sma200) / sma200 * 100, 2),
        "timestamp":          datetime.now(IST).isoformat(),
        "source":             "live",
        "pending_regime":     pending_regime,
        "confirmation_count": confirmation_count,
        "regime_changed":     regime_changed,
        "warning":            warning,
    })
    return cached


# ─── Public API ───────────────────────────────────────────────────────────────

def get_regime(force_refresh: bool = False) -> dict:
    """
    Single entry-point for all regime consumers.

    Args:
        force_refresh: Skip the 15:20 validity check and always download fresh data.

    Returns:
        dict with keys documented in this module's docstring.
        The 'regime', 'is_bull', 'is_bear', 'nifty', 'sma200', 'gap_pct',
        'timestamp', and 'source' keys are always present (backward-compatible
        with pool_b_scanner.py's thin adapter).
    """
    # ── 1. Try valid cache first (unless forced) ──────────────────────────────
    if not force_refresh:
        cached = _load_cache()
        if cached and _is_cache_valid(cached):
            cached["source"] = "cache"
            cached.setdefault("pending_regime", None)
            cached.setdefault("confirmation_count", 0)
            cached.setdefault("regime_changed", False)
            cached.setdefault("warning", None)
            print(
                f"✅ [REGIME] Using cached regime: {cached['regime']} "
                f"(NIFTY {cached.get('nifty', 0):,.0f} vs SMA {cached.get('sma200', 0):,.0f})"
            )
            return cached

    # ── 2. Load existing state (fallback if fetch fails) ─────────────────────
    existing_state = _load_cache() or _default_regime("cache")

    # ── 2a. Stale-data warning (cosmetic – never blocks execution) ────────────
    is_stale, days_old = _is_state_stale(existing_state)
    if is_stale:
        stale_warning = (
            f"⚠️  Regime state is {days_old} calendar days old "
            f"(threshold: {STALE_THRESHOLD_DAYS} days). "
            f"Force-refresh recommended."
        )
        logger.warning(stale_warning)
        print(f"  {stale_warning}")

    # ── 3. Fetch fresh NIFTY data from yfinance ───────────────────────────────
    print(f"🌐 [REGIME] Fetching fresh NIFTY data from yfinance...")
    try:
        df = yf.download(BENCHMARK, period=DATA_PERIOD, progress=False)
        df = _fix_columns(df)
        df.dropna(inplace=True)
        if df.index.tz is not None:
            df.index = df.index.tz_localize(None)

        if len(df) < SMA_PERIOD:
            print(
                f"  ⚠️  Only {len(df)} bars — insufficient for 200-SMA. "
                f"Maintaining last known regime."
            )
            existing_state["source"] = "cache"
            existing_state.setdefault("warning", f"Insufficient data: {len(df)} bars")
            return existing_state

        last_close = float(df["Close"].iloc[-1])
        sma200     = float(df["Close"].rolling(SMA_PERIOD).mean().iloc[-1])

        # ── 4. Apply 2-day confirmation logic ─────────────────────────────────
        # Carry the BAR's own date so the confirmation counter can tell one bar
        # from one evaluation. Without it a holiday re-read of the previous
        # session advanced the count on data already seen.
        try:
            last_bar_date = df.index[-1].date().isoformat()
        except Exception:
            last_bar_date = None
        market_data = {"last_close": last_close, "sma200": sma200,
                       "last_bar_date": last_bar_date}
        updated_state = _apply_confirmation_logic(dict(existing_state), market_data)

        # ── 5. Persist updated state ──────────────────────────────────────────
        _save_cache(updated_state)

        regime     = updated_state["regime"]
        gap_pct    = updated_state["gap_pct"]
        conf_count = updated_state["confirmation_count"]
        pending    = updated_state.get("pending_regime")

        print(
            f"✅ [REGIME] {regime}: NIFTY ₹{last_close:,.0f} vs 200-SMA ₹{sma200:,.0f} "
            f"({gap_pct:+.2f}%) | Confirm: {conf_count}/{CONFIRMATION_DAYS}"
            + (f" | Pending: {pending}" if pending else "")
            + " — cached to master_regime.json"
        )
        if updated_state.get("regime_changed"):
            print(f"  🔔 REGIME CHANGED: {existing_state.get('regime', '?')} → {regime}")

        return updated_state

    except Exception as e:
        # ── 6. Graceful degradation: maintain last known regime ───────────────
        error_warning = (
            f"🔴 [REGIME] yfinance fetch failed: {e}. "
            f"Maintaining last known regime: {existing_state.get('regime', 'BULL')}"
        )
        print(f"  ❌ {error_warning}")
        logger.error(error_warning)

        existing_state["source"]  = "cache"
        existing_state["warning"] = error_warning
        existing_state["regime_changed"] = False
        existing_state.setdefault("pending_regime", None)
        existing_state.setdefault("confirmation_count", 0)
        return existing_state


def get_regime_from_cache() -> dict:
    """
    Read-only cache accessor for the dashboard and lightweight consumers.
    Does NOT trigger a yfinance download under any circumstances.
    Returns a default BULL dict if cache is missing.
    """
    cached = _load_cache()
    if cached:
        cached["source"] = "cache"
        cached.setdefault("pending_regime", None)
        cached.setdefault("confirmation_count", 0)
        cached.setdefault("regime_changed", False)
        cached.setdefault("warning", None)
        return cached
    return _default_regime("cache")


# ─── Convenience helpers ───────────────────────────────────────────────────────

def is_bull_market() -> bool:
    """Returns True if the current confirmed regime is BULL."""
    return get_regime_from_cache().get("regime", "BULL") == "BULL"


def is_bear_market() -> bool:
    """Returns True if the current confirmed regime is BEAR."""
    return get_regime_from_cache().get("regime", "BULL") == "BEAR"


def get_confirmation_status() -> str:
    """
    Human-readable confirmation progress string.
    e.g.  'BULL (stable 47/47)'  or  'BULL → BEAR pending (1/2 days)'
    """
    state = get_regime_from_cache()
    confirmed = state.get("regime", "BULL")
    pending   = state.get("pending_regime")
    count     = state.get("confirmation_count", 0)

    if pending:
        return f"{confirmed} → {pending} pending ({count}/{CONFIRMATION_DAYS} days)"
    return f"{confirmed} (stable {count}/{CONFIRMATION_DAYS})"


# ─── CLI test ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    # Ensure UTF-8 output on Windows terminals that default to cp1252
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    force = "--force" in sys.argv

    r = get_regime(force_refresh=force)

    print(f"\n{'─'*60}")
    print(f"{'REGIME DETECTION REPORT':^60}")
    print(f"{'─'*60}")
    print(f"Confirmed Regime  : {r['regime']}")
    print(f"NIFTY Close       : ₹{r['nifty']:,.2f}")
    print(f"200-SMA           : ₹{r['sma200']:,.2f}")
    print(f"Gap               : {r['gap_pct']:+.2f}%")
    print(f"Source            : {r['source']}")
    print(f"Timestamp         : {r['timestamp']}")
    print(f"Regime Changed    : {r.get('regime_changed', False)}")
    print(f"Pending Regime    : {r.get('pending_regime', 'None')}")
    print(f"Confirmation      : {r.get('confirmation_count', 0)}/{CONFIRMATION_DAYS} days")
    if r.get("warning"):
        print(f"\n⚠️  Warning: {r['warning']}")
    print(f"\nConfirmation Status: {get_confirmation_status()}")
    print(f"{'─'*60}")
