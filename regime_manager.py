"""
regime_manager.py — Single Source of Truth for Market Regime
═════════════════════════════════════════════════════════════
All files (paper_trader.py, pool_b_scanner.py, daily_updater.py, dashboard.py)
must import from this module. Nobody calculates NIFTY 200-SMA independently.

CACHE LOGIC:
  - After a successful fetch, result is written to master_regime.json with a
    timestamp.
  - On subsequent reads, if the cached timestamp is from today AND after
    15:20 IST (market close window), the cache is considered valid and
    no yfinance download is performed.
  - If the cache is stale (pre-15:20 from today, or from a previous day),
    a fresh download is forced.

RETURNED DICT (get_regime()) always has these keys:
  {
    "regime":    "BULL" | "BEAR",
    "is_bull":   True | False,
    "is_bear":   True | False,
    "nifty":     float,    # latest daily close
    "sma200":    float,    # 200-day SMA value
    "gap_pct":   float,    # (nifty - sma200) / sma200 * 100
    "timestamp": str,      # ISO-8601 UTC timestamp of last calculation
    "source":    "live" | "cache"
  }
"""

import os
import json
from datetime import datetime, time as dtime
import pytz
import yfinance as yf

# ─── Config ───────────────────────────────────────────────────────────────────
SCRIPT_DIR    = os.path.dirname(os.path.abspath(__file__))
MASTER_CACHE  = os.path.join(SCRIPT_DIR, "master_regime.json")
BENCHMARK     = "^NSEI"
SMA_PERIOD    = 200
DATA_PERIOD   = "18mo"
IST           = pytz.timezone("Asia/Kolkata")

# The "valid after" time — once the 3:20 PM candle is published, data is fresh
MARKET_CLOSE_TIME = dtime(15, 20, 0)  # 15:20 IST


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _default_regime(source: str = "cache") -> dict:
    """Safe default: BULL so Pool A runs normally and Pool B stays idle."""
    return {
        "regime":    "BULL",
        "is_bull":   True,
        "is_bear":   False,
        "nifty":     0.0,
        "sma200":    0.0,
        "gap_pct":   0.0,
        "timestamp": datetime.now(IST).isoformat(),
        "source":    source,
    }


def _load_cache() -> dict | None:
    """Read master_regime.json. Returns None if missing or corrupt."""
    if not os.path.exists(MASTER_CACHE):
        return None
    try:
        with open(MASTER_CACHE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _save_cache(payload: dict) -> None:
    """Write to master_regime.json atomically."""
    tmp = MASTER_CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    os.replace(tmp, MASTER_CACHE)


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

        # Must be today
        if ts.date() != today:
            return False

        # Must be after 15:20
        if ts.time() < MARKET_CLOSE_TIME:
            return False

        return True
    except Exception:
        return False


def _fix_columns(df):
    """Flatten MultiIndex columns produced by yfinance v0.2+."""
    if hasattr(df.columns, "droplevel"):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except (KeyError, TypeError):
            try:
                if isinstance(df.columns, __import__("pandas").MultiIndex):
                    df.columns = df.columns.droplevel(-1)
            except Exception:
                pass
    return df


# ─── Public API ───────────────────────────────────────────────────────────────

def get_regime(force_refresh: bool = False) -> dict:
    """
    Single entry point for all regime consumers.

    Args:
        force_refresh: Skip validity check and always download fresh data.

    Returns:
        dict with keys: regime, is_bull, is_bear, nifty, sma200, gap_pct,
                        timestamp, source
    """
    # 1. Try cache first (unless forced)
    if not force_refresh:
        cached = _load_cache()
        if cached and _is_cache_valid(cached):
            cached["source"] = "cache"
            print(f"✅ [REGIME] Using cached regime: {cached['regime']} "
                  f"(NIFTY {cached['nifty']:,.0f} vs SMA {cached['sma200']:,.0f})")
            return cached

    # 2. Fetch fresh from yfinance
    print(f"🌐 [REGIME] Fetching fresh NIFTY data from yfinance...")
    try:
        df = yf.download(BENCHMARK, period=DATA_PERIOD, progress=False)
        df = _fix_columns(df)
        df.dropna(inplace=True)
        if df.index.tz is not None:
            df.index = df.index.tz_localize(None)

        if len(df) < SMA_PERIOD:
            print(f"  ⚠️  Only {len(df)} bars — insufficient for 200-SMA. Using cache/default.")
            cached = _load_cache()
            return cached if cached else _default_regime("cache")

        nifty_close = round(float(df["Close"].iloc[-1]), 2)
        sma200      = round(float(df["Close"].rolling(SMA_PERIOD).mean().iloc[-1]), 2)
        gap_pct     = round((nifty_close - sma200) / sma200 * 100, 2)
        is_bull     = nifty_close > sma200

        payload = {
            "regime":    "BULL" if is_bull else "BEAR",
            "is_bull":   is_bull,
            "is_bear":   not is_bull,
            "nifty":     nifty_close,
            "sma200":    sma200,
            "gap_pct":   gap_pct,
            "timestamp": datetime.now(IST).isoformat(),
            "source":    "live",
        }

        _save_cache(payload)
        print(f"✅ [REGIME] {payload['regime']}: NIFTY {nifty_close:,.0f} vs 200-SMA {sma200:,.0f} "
              f"({gap_pct:+.2f}%) — cached to master_regime.json")
        return payload

    except Exception as e:
        print(f"  ❌ [REGIME] yfinance fetch failed: {e}")
        cached = _load_cache()
        if cached:
            print(f"  ↩️  [REGIME] Falling back to last cached regime: {cached['regime']}")
            cached["source"] = "cache"
            return cached
        print(f"  ↩️  [REGIME] No cache available — defaulting to BULL (safe)")
        return _default_regime("live")


def get_regime_from_cache() -> dict:
    """
    Read-only cache accessor for the dashboard and lightweight consumers.
    Does NOT trigger a yfinance download under any circumstances.
    Returns None-filled dict if cache is missing.
    """
    cached = _load_cache()
    if cached:
        cached["source"] = "cache"
        return cached
    return _default_regime("cache")


# ─── CLI test ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    r = get_regime(force_refresh=True)
    print(f"\n{'─'*50}")
    print(f"Regime  : {r['regime']}")
    print(f"NIFTY   : ₹{r['nifty']:,.2f}")
    print(f"200-SMA : ₹{r['sma200']:,.2f}")
    print(f"Gap     : {r['gap_pct']:+.2f}%")
    print(f"Source  : {r['source']}")
    print(f"Time    : {r['timestamp']}")
