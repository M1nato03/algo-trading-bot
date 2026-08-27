"""
pool_b_scanner.py — Pool B: Bear Market Dip Buyer (Live Scanner)
═══════════════════════════════════════════════════════════════════
Runs daily Mon-Fri at 16:05 (4:05 PM IST) after NSE close.
Independent from pool_a (paper_trader.py).

WHAT IT DOES (every run):
  1. Check NIFTY regime — Daily Close vs 200-SMA.
     ▶ BULL regime → Pool B sits idle (scanner exits early).
     ▶ BEAR regime → proceed with scan.

  2. Scan approved_universe.json stocks for 3-tranche DCA signals:
       T1: Price ≤ SMA200 × 0.95  (−5%  below 200-SMA)  — RSI bypass
       T2: Price ≤ SMA200 × 0.90  (−10% below 200-SMA)  + RSI < 40
       T3: Price ≤ SMA200 × 0.85  (−15% below 200-SMA)  + RSI < 35

  3. Check existing Pool B positions for EXIT signals:
       • Stock closes above its own 200-SMA for 2 consecutive days
       • OR 28% stop-loss from average entry price is hit

  4. Execute paper buys/sells and update dip_buyer_trades.json.

  5. Export dip_buyer_status.json → Streamlit dashboard reads this.

CAPITAL SPLIT (Emergency Vault Architecture):
  ┌─────────────────────────────────────────────────────────┐
  │  TOTAL CAPITAL       = ₹5,00,000                        │
  │  EMERGENCY VAULT     = ₹  50,000  (T3 rescue only)      │
  │  STANDARD CAPITAL    = ₹4,50,000  (T1 / T2 entries)     │
  │  MAX POSITIONS       = 8 slots                          │
  │  SLOT BUDGET         = ₹4,50,000 ÷ 8 = ₹56,250 / slot  │
  └─────────────────────────────────────────────────────────┘
TRANCHES:
  T1 (−5%  dip): Deploy from SLOT_BUDGET  → new positions only
  T2 (−10% dip): Average down using remaining SLOT_BUDGET only
  T3 (−15% dip): Unlock EMERGENCY_VAULT → rescue existing pos
COMMISSION: 0.1% per trade (Zerodha delivery estimate)

State files:
  dip_buyer_trades.json  ← live portfolio state (read/write)
  dip_buyer_status.json  ← dashboard export (write-only)
  dip_buyer_log.txt      ← append-only run log

Built by: Jenil (IITRAM) — Quant Sniper v8 | Pool B Engine
"""

import json
import os
import sys
import shutil
import copy
from datetime import datetime, date, timedelta
from io import StringIO

import yfinance as yf
import pandas as pd
import requests

from runtime_utils import configure_utf8, safe_load_json, safe_write_json, trading_halted, drawdown_halt

configure_utf8()

from state_validator import validate_state_before_trading

# ─── Optional integrations (fail-silently so scanner always runs) ───────────
try:
    from execution_router import route_dummy_order
    _ROUTER_OK = True
except ImportError:
    _ROUTER_OK = False
    def route_dummy_order(*a, **kw): pass   # no-op if router missing

try:
    from regime_manager import get_regime as _get_regime
    def get_nifty_regime():
        """Thin adapter: unwraps regime_manager dict into pool_b's 4-tuple format."""
        r = _get_regime()
        return r["is_bear"], r["nifty"], r["sma200"], r["gap_pct"]
except ImportError:
    # regime_manager not yet present — fall back to inline yfinance call
    def get_nifty_regime():
        """Fallback inline regime check (regime_manager.py missing)."""
        try:
            import yfinance as _yf
            _df = _yf.download("^NSEI", period="18mo", progress=False)
            if hasattr(_df.columns, "droplevel"):
                try: _df.columns = _df.columns.droplevel("Ticker")
                except Exception: pass
            _df.dropna(inplace=True)
            if len(_df) < 200:
                return False, 0.0, 0.0, 0.0
            _c = float(_df["Close"].iloc[-1])
            _s = float(_df["Close"].rolling(200).mean().iloc[-1])
            _g = (_c - _s) / _s * 100
            return _c < _s, _c, _s, round(_g, 2)
        except Exception:
            return False, 0.0, 0.0, 0.0

try:
    from notifier import send_telegram_alert
    _NOTIFIER_OK = True
except ImportError:
    _NOTIFIER_OK = False
    def send_telegram_alert(msg): pass      # no-op if Telegram not configured

_SENTIMENT_OK = False
_DATA_WARNINGS_SEEN = set()


def log_data_warning(ticker, reason):
    key = (str(ticker), str(reason)[:120])
    if key in _DATA_WARNINGS_SEEN:
        return
    _DATA_WARNINGS_SEEN.add(key)
    log(f"DATA WARN | ticker={ticker} | {reason}")

# ─── Pool B History & Analytics (fail-silently) ──────────────────────────────
try:
    from pool_b_history import on_buy as _hist_on_buy, on_sell as _hist_on_sell
    from pool_b_history import run_analytics as _hist_run_analytics
    _HISTORY_OK = True
except ImportError:
    _HISTORY_OK = False
    def _hist_on_buy(*a, **kw): return ""   # no-op
    def _hist_on_sell(*a, **kw): pass        # no-op
    def _hist_run_analytics(): pass          # no-op

try:
    from pool_b_swing_low_guard import (
        SwingLowGuardConfig,
        config_from_env as _swing_low_config_from_env,
        evaluate_swing_low_guard,
        next_add_tranche_for_position,
    )
    _SWING_LOW_GUARD_OK = True
except ImportError:
    _SWING_LOW_GUARD_OK = False
    SwingLowGuardConfig = None

    def _swing_low_config_from_env():
        return None

    def evaluate_swing_low_guard(*a, **kw):
        return {
            "guard_enabled": False,
            "shadow_mode": True,
            "structure_state": "UNAVAILABLE",
            "would_block_add": False,
            "enforced_block": False,
            "reason": "GUARD_MODULE_UNAVAILABLE",
        }

    def next_add_tranche_for_position(position):
        return None

# ─── Paths ────────────────────────────────────────────────────────────────────
SCRIPT_DIR    = os.path.dirname(os.path.abspath(__file__))
UNIVERSE_FILE = os.path.join(SCRIPT_DIR, "approved_universe.json")
TRADES_FILE   = os.path.join(SCRIPT_DIR, "dip_buyer_trades.json")
STATUS_FILE   = os.path.join(SCRIPT_DIR, "dip_buyer_status.json")
LOG_FILE      = os.path.join(SCRIPT_DIR, "dip_buyer_log.txt")
CACHE_DIR     = os.path.join(SCRIPT_DIR, "data_cache")

# ─── Constants ────────────────────────────────────────────────────────────────
# ── Master Capital Split ──────────────────────────────────────────────────────
POOL_B_CAPITAL   = 5_00_000.0  # ₹5,00,000 total capital (Pool B)
EMERGENCY_VAULT  =   50_000.0  # ₹50,000 strictly reserved for T3 rescue ops
STANDARD_CAPITAL = 4_50_000.0  # ₹4,50,000 for all T1 / T2 standard entries
MAX_POSITIONS    = 8           # max concurrent stock slots
# Each new T1 entry gets an equal share of STANDARD_CAPITAL
SLOT_BUDGET      = STANDARD_CAPITAL / MAX_POSITIONS  # = ₹56,250 per slot
POOL_B_DRY_RUN   = os.getenv("POOL_B_DRY_RUN", "").strip().lower() in {"1", "true", "yes", "y"}
MIN_TRADE_VALUE  = 5_000.0     # ignore tiny top-up tranches that do not move exposure

# ── Trade mechanics ───────────────────────────────────────────────────────────
COMMISSION      = 0.001        # 0.1% per trade (Zerodha delivery)
STOP_LOSS_PCT   = 0.28         # 28% hard stop from weighted avg entry price
SMA_PERIOD      = 200          # 200-day SMA for both NIFTY and stocks
EXIT_DAYS_ABOVE = 2            # consecutive closes above SMA to trigger exit

# ── Tranche entry thresholds (SMA distance) ───────────────────────────────────
SMA_T1 = 0.95   # T1 fires when price ≤ SMA200 × 0.95  (−5%  dip)
SMA_T2 = 0.90   # T2 fires when price ≤ SMA200 × 0.90  (−10% dip)
SMA_T3 = 0.85   # T3 fires when price ≤ SMA200 × 0.85  (−15% crash)

# ── RSI gating per tranche ────────────────────────────────────────────────────
RSI_T1 = 999    # T1: RSI bypass — price dip alone is sufficient
RSI_T2 = 40     # T2: requires RSI < 40 (moderately oversold)
RSI_T3 = 35     # T3: requires RSI < 35 (severely oversold crash)

# ── Tranche fractions (T1/T2 share SLOT_BUDGET 50/50) ──────────────────────────
T1_FRAC = 0.50
T2_FRAC = 0.50
T3_FRAC = 1.00  # T3 uses vault, doesn't share


BENCHMARK = "^NSEI"

# ── Exit mode configuration ──────────────────────────────────────────────────
# POOL_B_EXIT_MODE env var selects which exit strategy is active.
# Default is "baseline" which preserves the original production behavior.
ATR_PERIOD       = 14
ATR_MULTIPLIER   = 3.0
VALID_EXIT_MODES = {"baseline", "recovery_trend", "hybrid_partial"}


def get_pool_b_exit_mode():
    """Read POOL_B_EXIT_MODE from env. Default 'baseline'. Warn on invalid."""
    raw = os.getenv("POOL_B_EXIT_MODE", "baseline").strip().lower()
    if raw in VALID_EXIT_MODES:
        return raw
    print(f"  ⚠️  Invalid POOL_B_EXIT_MODE='{raw}' — falling back to 'baseline'")
    return "baseline"


POOL_B_EXIT_MODE = get_pool_b_exit_mode()


POOL_B_SWING_LOW_CONFIG = _swing_low_config_from_env()
POOL_B_SWING_LOW_GUARD_ENABLED = bool(
    getattr(POOL_B_SWING_LOW_CONFIG, "enabled", False)
)
POOL_B_SWING_LOW_SHADOW_MODE = bool(
    getattr(POOL_B_SWING_LOW_CONFIG, "shadow_mode", True)
)
POOL_B_SWING_LOW_PIVOT_N = int(getattr(POOL_B_SWING_LOW_CONFIG, "pivot_n", 2))
POOL_B_SWING_LOW_ATR_BUFFER = float(getattr(POOL_B_SWING_LOW_CONFIG, "atr_buffer", 0.5))
POOL_B_SWING_LOW_CONFIRM_CLOSES = int(getattr(POOL_B_SWING_LOW_CONFIG, "confirm_closes", 2))
SWING_LOW_SHADOW_BLOCKED_ADDS = []


# ─────────────────────────────────────────────────────────────────────────────
# 1. INR Formatter
# ─────────────────────────────────────────────────────────────────────────────
def fmt_inr(val):
    """Format a number in Indian lakh/crore style with ₹ prefix."""
    try:
        val = float(val)
        if abs(val) >= 1e7:
            return f"₹{val/1e7:.2f} Cr"
        elif abs(val) >= 1e5:
            return f"₹{val/1e5:.2f} L"
        else:
            return f"₹{val:,.2f}"
    except Exception:
        return str(val)


# ─────────────────────────────────────────────────────────────────────────────
# 2. Append-only logger (writes to console AND dip_buyer_log.txt)
# ─────────────────────────────────────────────────────────────────────────────
def log(msg, prefix=""):
    """Print and append to the daily run log."""
    line = f"  {prefix}{msg}"
    print(line)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass  # log failure should never abort the scanner


# ─────────────────────────────────────────────────────────────────────────────
# 3. Portfolio State I/O  (dip_buyer_trades.json)
# ─────────────────────────────────────────────────────────────────────────────
class StalePortfolioError(RuntimeError):
    """State is too old to trade on, and too valuable to discard.

    Raised instead of silently resetting a book that still holds positions.
    `stage_pool_b` is a CRITICAL stage, so this stops the daily run rather than
    publishing a healthy-looking report over a destroyed portfolio.
    """


def _fresh_portfolio():
    """Return a clean Pool B portfolio dict with starting capital and vault state."""
    return {
        "current_equity":     POOL_B_CAPITAL,
        # Cash is split logically: standard pool + vault both live inside `cash`.
        # vault_balance tracks how much of the ₹50,000 vault is still available.
        "cash":               POOL_B_CAPITAL,
        "vault_balance":      EMERGENCY_VAULT,   # ₹50,000 — T3 rescue reserve
        "positions":          {},                # {ticker: position_dict}
        "trade_history":      [],
        "last_scan":          None,
        "scan_count":         0,
    }

def _open_position_tickers(portfolio):
    positions = portfolio.get("positions", {})
    return {
        ticker
        for ticker, pos in positions.items()
        if isinstance(pos, dict) and pos.get("total_shares", 0) > 0
    }


def _parse_date(value):
    """Date from a record, or None when it cannot be read."""
    try:
        return datetime.strptime(str(value).strip()[:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _has_sell_after(portfolio, ticker, entry_date):
    """Did the primary file record this position being closed?

    True means "yes, legitimately closed" — so the caller does NOT roll the whole
    portfolio back to the backup. False triggers a wholesale restore of cash,
    positions and trade_history, which is by far the more destructive outcome.

    Two defects made False too easy to reach:

    * `sell_date >= str(entry_date)` on raw strings. A SELL with a missing or
      malformed date compared `"" >= "2026-08-01"` = False, so a real exit read
      as "never closed" and triggered the rollback. Same infer-from-a-date-string
      bug as G8 in qs_validate and as a first cut of `_slot_t2_cash` — three
      places in one codebase.
    * `action != "SELL"` skipped `PARTIAL_SELL` outright, so a position wound
      down in parts was invisible here.

    An unreadable date now counts the sell rather than discounting it. A SELL
    record for this ticker existing at all is real evidence; a rollback on a
    formatting problem is not a trade-off worth taking.
    """
    entry = _parse_date(entry_date)
    for trade in portfolio.get("trade_history", []):
        if trade.get("ticker") != ticker:
            continue
        if trade.get("action") not in ("SELL", "PARTIAL_SELL"):
            continue
        if entry is None:
            return True                    # no entry date to compare against
        sold = _parse_date(trade.get("date"))
        if sold is None or sold >= entry:   # unreadable -> count it
            return True
    return False


def _backup_has_unclosed_positions(primary, backup):
    primary_open = _open_position_tickers(primary)
    backup_open = _open_position_tickers(backup)
    missing = backup_open - primary_open
    if not missing:
        return False, []

    suspicious = []
    backup_positions = backup.get("positions", {})
    backup_trades = backup.get("trade_history", [])
    for ticker in sorted(missing):
        entry_date = backup_positions.get(ticker, {}).get("entry_date")
        has_backup_buy = any(
            trade.get("ticker") == ticker and trade.get("action") == "BUY"
            for trade in backup_trades
        )
        if has_backup_buy and not _has_sell_after(primary, ticker, entry_date):
            suspicious.append(ticker)
    return bool(suspicious), suspicious


def _load_backup_if_primary_lost_positions(primary):
    backup = TRADES_FILE + ".bak"
    if not os.path.exists(backup):
        return None
    try:
        backup_data = safe_load_json(backup, None, create_if_missing=False)
        if not isinstance(backup_data, dict):
            return None
    except ValueError:
        return None

    should_restore, missing = _backup_has_unclosed_positions(primary, backup_data)
    if should_restore:
        log(
            "SAFETY: primary Pool B state is missing unclosed backup position(s): "
            + ", ".join(missing)
            + ". Loading backup instead.",
            "",
        )
        return backup_data
    return None


def load_portfolio():
    backup = TRADES_FILE + ".bak"
    for path in (TRADES_FILE, backup):
        if os.path.exists(path):
            try:
                data = safe_load_json(path, None, create_if_missing=False)
                if not isinstance(data, dict):
                    raise ValueError("portfolio JSON is not an object")

                # Live safety date guard.
                #
                # This used to WIPE: more than 14 days old -> return
                # _fresh_portfolio(). It ran for the primary file AND the backup,
                # before the backup-recovery path below, and save_portfolio()
                # then overwrote both. Eight open positions and Rs5.44L of equity
                # would become a fresh Rs5,00,000 book, and the run would report
                # success — the "pipeline that succeeds with nothing in it"
                # failure mode, implemented as a feature. GitHub disables
                # scheduled workflows after 60 days idle; a two-week outage,
                # holiday or branch rename is enough to trigger it.
                #
                # Stale state is a reason to STOP, not to reset. Wiping is only
                # safe when there is nothing to lose.
                last_str = data.get("last_scan")
                if last_str:
                    try:
                        last_date = datetime.strptime(last_str, "%Y-%m-%d").date()
                        age = (date.today() - last_date).days
                        accept_stale = os.getenv(
                            "POOL_B_ACCEPT_STALE_STATE", "").strip().lower() in {
                                "1", "true", "yes", "on"}
                        if age > 14 and accept_stale:
                            log(f"⚠️  {path} is {age} days old; "
                                f"POOL_B_ACCEPT_STALE_STATE is set, resuming on it.", "")
                        elif age > 14:
                            held = data.get("positions") or {}
                            if held:
                                raise StalePortfolioError(
                                    f"{path} is {age} days old and holds {len(held)} "
                                    f"open position(s) worth Rs"
                                    f"{float(data.get('current_equity', 0) or 0):,.0f}. "
                                    f"Refusing to trade on stale state, and refusing "
                                    f"to wipe it. Investigate why the bot stopped "
                                    f"running, then set POOL_B_ACCEPT_STALE_STATE=1 "
                                    f"for one run to resume, or restore a good file."
                                )
                            log(f"🛑 [SAFETY] {path} is {age} days old with no open "
                                f"positions — starting fresh.", "")
                            return _fresh_portfolio()
                    except ValueError:
                        pass

                if path == TRADES_FILE:
                    recovered = _load_backup_if_primary_lost_positions(data)
                    if recovered:
                        return recovered

                if path == backup:
                    log("⚠️  Primary trades file corrupt — loaded from backup", "")
                return data
            except ValueError:
                log(f"⚠️  Parse error in {path} — will try next", "")
    log("ℹ️  No trades file found — initialising fresh Pool B portfolio", "")
    return _fresh_portfolio()


def save_portfolio(portfolio):
    safe_write_json(TRADES_FILE, portfolio)
    try:
        shutil.copy2(TRADES_FILE, TRADES_FILE + ".bak")
    except Exception:
        pass  # backup is best-effort


# ─────────────────────────────────────────────────────────────────────────────
# 4. Universe Loader
# ─────────────────────────────────────────────────────────────────────────────
def _is_valid_universe_symbol(ticker, name=None):
    """Filter obvious placeholders without rejecting valid NSE symbols like M&M."""
    clean = str(name or ticker).replace(".NS", "").replace(".BO", "").strip().upper()
    if not clean:
        return False, "blank symbol"
    if clean.startswith("DUMMY"):
        return False, "dummy placeholder"
    allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-&")
    if any(ch not in allowed for ch in clean):
        return False, "invalid characters"
    return True, ""


def _dedupe_and_filter_universe(universe):
    """Keep first occurrence of real symbols and drop obvious bad placeholders."""
    filtered = []
    seen = set()
    skipped = []
    for ticker, name in universe:
        valid, reason = _is_valid_universe_symbol(ticker, name)
        clean_ticker = str(ticker).strip().upper()
        if not valid:
            skipped.append((clean_ticker, reason))
            continue
        if clean_ticker in seen:
            continue
        seen.add(clean_ticker)
        filtered.append((ticker, name))

    if skipped:
        sample = ", ".join(f"{sym} ({reason})" for sym, reason in skipped[:8])
        more = f", +{len(skipped) - 8} more" if len(skipped) > 8 else ""
        log(f"Skipped {len(skipped)} invalid universe symbol(s): {sample}{more}")
    return filtered


def load_universe():
    """
    Load tickers for the NIFTY 200 universe.
    Fetches live from NSE to ensure up-to-date index constituents.
    Falls back to approved_universe.json if the network request fails.
    Returns list of (yahoo_ticker, clean_name) tuples.
    """
    universe = []
    
    # Primary: Fetch live NIFTY 200 from NSE
    try:
        print("🌐 Fetching latest NIFTY 200 list from NSE...")
        url = "https://archives.nseindia.com/content/indices/ind_nifty200list.csv"
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept": "text/csv,application/csv,text/plain,*/*",
            "Accept-Language": "en-US,en;q=0.9",
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        df = pd.read_csv(StringIO(response.text))
        for symbol in df['Symbol'].dropna().tolist():
            ticker = symbol.strip() + ".NS"
            name = symbol.strip()
            universe.append((ticker, name))
        
        if len(universe) >= 150:
            return _dedupe_and_filter_universe(universe)
        log(f"⚠️ NSE returned only {len(universe)} symbols (<150) — treating as a "
            f"failed fetch", "")
    except Exception as e:
        log(f"⚠️ Could not fetch live NIFTY 200 list: {e}")

    # Fallback: approved_universe.json — a SNAPSHOT, not the live index.
    #
    # The docstring above advertises NIFTY 200. This file holds 79 symbols and
    # was last written 2026-05-13, so a silent NSE failure shrinks the scan
    # universe by ~60% and the only trace was an ℹ️ log line among hundreds. A
    # day scanning 79 names instead of 200 is a materially different strategy
    # and should look like an incident, not a footnote.
    log("=" * 70, "")
    log("⚠️  DEGRADED UNIVERSE: live NSE fetch failed; using the local snapshot", "")
    log("    approved_universe.json is a fixed list, last updated by hand.", "")
    log("    Entries taken today are from a smaller, staler universe.", "")
    log("=" * 70, "")
    if not os.path.exists(UNIVERSE_FILE):
        log(f"❌ {UNIVERSE_FILE} not found — cannot scan universe", "")
        return []
        
    try:
        raw = safe_load_json(UNIVERSE_FILE, [], create_if_missing=False)
        if isinstance(raw, dict):
            raw = raw.get("tickers", raw.get("symbols", []))
        for entry in raw:
            if entry.endswith(".NS") or entry.endswith(".BO"):
                ticker = entry
            else:
                ticker = entry + ".NS"
            name = ticker.replace(".NS", "").replace(".BO", "")
            universe.append((ticker, name))
        return _dedupe_and_filter_universe(universe)
    except Exception as e:
        log(f"❌ Could not parse approved_universe.json: {e}", "")
        return []


# ─────────────────────────────────────────────────────────────────────────────
# 5. Market Data Helpers  (cache-first → yfinance fallback)
# ─────────────────────────────────────────────────────────────────────────────
# How old the newest bar may be before a ticker is treated as stale. Four
# calendar days spans a Friday close read on the following Tuesday (weekend plus
# one holiday) without letting a genuinely dead feed through.
MAX_BAR_AGE_DAYS = int(os.getenv("POOL_B_MAX_BAR_AGE_DAYS", "4"))


def _bar_age_days(df):
    """Calendar days between the newest bar and today, or None if undeterminable."""
    try:
        return (date.today() - df.index[-1].date()).days
    except Exception:
        return None


def _bar_identity(df):
    """ISO date of the newest bar, so a counter can tell bars apart from runs."""
    try:
        return df.index[-1].date().isoformat()
    except Exception:
        return None


def _fix_columns(df):
    """Drop the 'Ticker' level from a yfinance v0.2+ multi-level column df."""
    if isinstance(df.columns, pd.MultiIndex):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except KeyError:
            df.columns = df.columns.droplevel(-1)
    return df


def get_stock_df(ticker, min_bars=220):
    """
    Fetch up to 18 months of daily OHLCV data for a ticker using yfinance.
    LIVE EXECUTION ONLY: Bypasses any local historical CSV cache to ensure
    we are only reading the most recent daily candle.
    """
    try:
        df = yf.download(ticker, period="18mo", auto_adjust=True, progress=False)
        df = _fix_columns(df)
        if df is None or df.empty:
            log_data_warning(ticker, "yfinance returned empty dataframe; ticker skipped")
            return None
        missing = {"High", "Low", "Close"} - set(df.columns)
        if missing:
            log_data_warning(ticker, f"missing required columns {sorted(missing)}; ticker skipped")
            return None
        df.dropna(inplace=True)
        if df.index.tz is not None:
            df.index = df.index.tz_localize(None)

        # Recency. This validated emptiness, columns and bar count — never
        # whether the data is CURRENT. On an NSE weekday holiday, or any day
        # yfinance lags, the last bar is a previous session and the scanner
        # books it as today: `today_str = datetime.now()` is stamped onto the
        # trade regardless, `days_above_sma` re-increments on a bar it already
        # counted, and a BUY is placed at a stale price. The only freshness
        # logic in the repo lives in the pre-execution validator, which is
        # report-only and runs AFTER Pool B has traded.
        stale_days = _bar_age_days(df)
        if stale_days is not None and stale_days > MAX_BAR_AGE_DAYS:
            log_data_warning(ticker, f"last bar is {stale_days} calendar day(s) old "
                                     f"(> {MAX_BAR_AGE_DAYS}); ticker skipped as stale")
            return None

        if len(df) >= min_bars:
            return df
        log_data_warning(ticker, f"insufficient bars {len(df)}/{min_bars}; ticker skipped")
    except Exception as exc:
        log_data_warning(ticker, f"{type(exc).__name__}: {exc}; ticker skipped")
    return None


# get_nifty_regime() is defined via the regime_manager import block above.


def calc_rsi(series, period=14):
    """Wilder's smoothed RSI using EWM (consistent with paper_trader.py)."""
    delta = series.diff()
    up    = delta.clip(lower=0)
    down  = -delta.clip(upper=0)
    ema_up   = up.ewm(com=period - 1, adjust=False).mean()
    ema_down = down.ewm(com=period - 1, adjust=False).mean()
    rs = ema_up / ema_down.replace(0, float("nan"))
    return 100 - (100 / (1 + rs))


def get_indicators(df):
    """
    Compute the latest Close, SMA-200, RSI-14 and distance-to-SMA
    from a OHLCV DataFrame.
    Returns (close, sma200, rsi, dist_pct) or None if insufficient data.
    """
    if df is None or len(df) < SMA_PERIOD:
        return None
    close  = float(df["Close"].iloc[-1])
    sma200 = float(df["Close"].rolling(SMA_PERIOD).mean().iloc[-1])
    rsi    = float(calc_rsi(df["Close"]).iloc[-1])
    dist   = (close - sma200) / sma200 * 100
    return close, sma200, rsi, round(dist, 2)


def get_atr14(df):
    """Compute ATR-14 from an OHLCV DataFrame. Returns float or None."""
    if df is None or len(df) < ATR_PERIOD + 1:
        return None
    high = df["High"]
    low = df["Low"]
    prev_close = df["Close"].shift(1)
    tr = pd.concat([high - low, (high - prev_close).abs(),
                    (low - prev_close).abs()], axis=1).max(axis=1)
    atr = tr.rolling(ATR_PERIOD).mean()
    val = atr.iloc[-1]
    return float(val) if pd.notna(val) else None


def _swing_low_guard_status(df, pos=None, target_tranche=None):
    """Return shadow swing-low guard state. Pure calculation; no state writes."""
    if not _SWING_LOW_GUARD_OK or POOL_B_SWING_LOW_CONFIG is None:
        return evaluate_swing_low_guard(df, pos, target_tranche, None)
    return evaluate_swing_low_guard(df, pos, target_tranche, POOL_B_SWING_LOW_CONFIG)


def _swing_low_guard_candidate_note(candidate):
    guard = candidate.get("swing_low_guard") or {}
    state = guard.get("structure_state", "UNKNOWN")
    stop = guard.get("structural_stop")
    below = guard.get("consecutive_closes_below_stop", 0)
    would_block = bool(guard.get("would_block_add"))
    block_text = "would block add" if would_block else "no add block"
    if stop is None:
        return f"structure {state} | {block_text}"
    return f"structure {state} | stop {fmt_inr(stop)} | below closes {below} | {block_text}"


def _record_swing_low_shadow_block(candidate, guard, rank=None):
    tranche = int(candidate.get("target_tranche", 0))
    if tranche not in {2, 3} or not guard.get("would_block_add"):
        return
    entry = {
        "rank": rank,
        "ticker": candidate.get("ticker"),
        "symbol": candidate.get("name"),
        "tranche": tranche,
        "structure_state": guard.get("structure_state"),
        "latest_swing_low": guard.get("latest_swing_low"),
        "structural_stop": guard.get("structural_stop"),
        "consecutive_closes_below_stop": guard.get("consecutive_closes_below_stop", 0),
        "reason": guard.get("reason"),
        "shadow_mode": POOL_B_SWING_LOW_SHADOW_MODE,
        "enforced_block": bool(guard.get("enforced_block")),
    }
    if entry not in SWING_LOW_SHADOW_BLOCKED_ADDS:
        SWING_LOW_SHADOW_BLOCKED_ADDS.append(entry)


def _latest_close_from_df(df):
    if df is None or df.empty:
        return None
    df = _fix_columns(df.copy())
    if "Close" not in df.columns:
        return None
    close = pd.to_numeric(df["Close"], errors="coerce").dropna()
    if close.empty:
        return None
    price = float(close.iloc[-1])
    return price if price > 0 else None


def get_live_price(ticker):
    """
    Fetch the freshest mark-to-market price available.
    Intraday/quote data is preferred for dashboard MTM; daily close is only a
    final fallback so restored states do not display stale previous-day prices.
    """
    try:
        yf_ticker = yf.Ticker(ticker)
        fast_info = getattr(yf_ticker, "fast_info", {}) or {}
        for key in ("last_price", "regular_market_price", "lastPrice", "regularMarketPrice"):
            price = _safe_float(fast_info.get(key), 0.0)
            if price > 0:
                return price
    except Exception:
        pass

    for interval in ("1m", "2m", "5m", "15m"):
        try:
            df = yf.Ticker(ticker).history(period="1d", interval=interval, auto_adjust=True)
            price = _latest_close_from_df(df)
            if price:
                return price
        except Exception:
            pass

    for interval in ("5m", "15m", "1d"):
        try:
            df = yf.download(ticker, period="5d", interval=interval, auto_adjust=True, progress=False)
            price = _latest_close_from_df(df)
            if price:
                return price
        except Exception:
            pass
    return None


# ─────────────────────────────────────────────────────────────────────────────
# 6. Tranche Entry Condition Logic
# ─────────────────────────────────────────────────────────────────────────────
def _safe_float(value, default=0.0):
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def _position_price_snapshot(ticker, pos):
    """
    Return latest price/indicator data for one open Pool B position.
    Falls back to the last stored current_price before using avg_entry.
    """
    avg_entry = _safe_float(pos.get("avg_entry"), 0.0)
    stored_price = _safe_float(pos.get("current_price"), 0.0)

    current_price = None
    sma200 = None
    rsi = None
    dist = None

    df = get_stock_df(ticker)
    if df is not None and not df.empty:
        indicators = get_indicators(df)
        if indicators:
            daily_close, sma200, rsi, _ = indicators
            current_price = daily_close
        else:
            try:
                current_price = float(df["Close"].iloc[-1])
            except Exception:
                current_price = None

    live_price = get_live_price(ticker)
    if live_price and live_price > 0:
        current_price = live_price
    if current_price is None or current_price <= 0:
        current_price = stored_price if stored_price > 0 else avg_entry

    if sma200 is None or sma200 <= 0:
        sma200 = _safe_float(pos.get("sma200"), avg_entry)
    if rsi is None:
        rsi = _safe_float(pos.get("rsi"), 50.0)
    dist = ((current_price - sma200) / sma200 * 100) if sma200 > 0 else 0.0

    return {
        "current_price": float(current_price),
        "sma200": float(sma200),
        "rsi": float(rsi),
        "dist_to_sma200_pct": float(dist),
    }


def sync_open_position_prices(portfolio):
    """
    Mark open Pool B positions to latest available market prices.
    Updates dip_buyer_trades.json-compatible fields in memory.
    """
    mtm_value = 0.0
    synced = 0
    sync_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for ticker, pos in portfolio.get("positions", {}).items():
        shares = int(pos.get("total_shares", 0) or 0)
        if shares <= 0:
            continue

        snapshot = _position_price_snapshot(ticker, pos)
        current_price = snapshot["current_price"]
        avg_entry = _safe_float(pos.get("avg_entry"), current_price)
        invested = _safe_float(pos.get("total_cost"), avg_entry * shares)
        market_value = current_price * shares
        unrealized_pnl = market_value - invested
        unrealized_pnl_pct = (unrealized_pnl / invested * 100) if invested > 0 else 0.0

        pos["current_price"] = round(current_price, 2)
        pos["market_value"] = round(market_value, 2)
        pos["unrealized_pnl"] = round(unrealized_pnl, 2)
        pos["unrealized_pnl_pct"] = round(unrealized_pnl_pct, 2)
        pos["sma200"] = round(snapshot["sma200"], 2)
        pos["rsi"] = round(snapshot["rsi"], 2)
        pos["dist_to_sma200_pct"] = round(snapshot["dist_to_sma200_pct"], 2)
        pos["last_price_sync"] = sync_time

        mtm_value += market_value
        synced += 1

    portfolio["current_equity"] = round(portfolio.get("cash", 0.0) + mtm_value, 2)
    portfolio["last_price_sync"] = sync_time
    return synced, mtm_value


def check_tranche_conditions(close, sma200, rsi):
    """
    Evaluate which tranches (if any) have their entry conditions met.
    Returns a set of integers, e.g. {1}, {1, 2}, {1, 2, 3}, or empty.

    T1: price ≤ SMA × 0.95                          (RSI bypass)
    T2: price ≤ SMA × 0.90  AND  RSI < 40
    T3: price ≤ SMA × 0.85  AND  RSI < 35

    This deliberately does NOT chain (T2 doesn't require T1 to be active)
    so re-running after a missed day still catches the right level.
    """
    triggered = set()
    if close <= sma200 * SMA_T1:                    # −5%
        triggered.add(1)
    if close <= sma200 * SMA_T2 and rsi < RSI_T2:  # −10% + RSI < 40
        triggered.add(2)
    if close <= sma200 * SMA_T3 and rsi < RSI_T3:  # −15% + RSI < 35
        triggered.add(3)
    return triggered


# ─────────────────────────────────────────────────────────────────────────────
# 7. Position sizing helpers  (Emergency Vault Architecture)
# ─────────────────────────────────────────────────────────────────────────────
def _slot_t1_cash():
    """
    Capital for a T1 (new entry) tranche.
    Uses T1_FRAC (50%) of SLOT_BUDGET to leave the other half for T2 avg-down.
    """
    return SLOT_BUDGET * T1_FRAC  # = ₹28,125


def _slot_t2_cash(portfolio, ticker):
    """
    Capital for a T2 (average-down) tranche: the *remaining* unspent portion of
    the slot's original SLOT_BUDGET.

    This said "It NEVER touches the Emergency Vault", and that is not what the
    system does. `_validate_buy` deliberately allows a T2 to draw vault support
    once the slot is exhausted, subject to MIN_TRADE_VALUE — see
    `test_vault_logic.TestEmergencyVault.test_t2_vault_support_requires_existing_position_and_min_trade_value`,
    which asserts exactly that. The docstring was stale, not the code.

    Calculation:
        Leftover = SLOT_BUDGET − what T1 already spent on this ticker
    If the leftover is <= 0 (T1 used more than budget), returns 0 → skip.
    """
    pos = portfolio["positions"].get(ticker, {}) or {}
    # Reconstruct T1 spend from trade_history, but only for the CURRENTLY OPEN
    # cycle. Without the date bound this summed every T1 buy the ticker ever
    # made, including closed-out cycles: a name sold and re-bought would carry
    # its old spend forward, leftover would go negative, and its T2 would be
    # permanently dead. No ticker has re-entered yet, so this changes nothing
    # today — it is a latent bug being closed, not a live one.
    #
    # Note what this does NOT explain: BPCL and BLUESTARCO have ~Rs1,200 of
    # leftover because their T1 genuinely consumed ~Rs55k of the Rs56,250 slot
    # when T1_FRAC was different. That arithmetic is correct; their T2 is
    # unfundable because the slot really is spent, not because of this filter.
    entry_date = str(pos.get("entry_date", "") or "")
    t1_spent = 0.0
    for trade in portfolio.get("trade_history", []):
        if not (trade.get("ticker") == ticker
                and trade.get("tranche") == 1
                and trade.get("action") == "BUY"):
            continue
        # Only EXCLUDE when we positively know the buy predates this cycle. A
        # missing date must count as current, not as ancient: a first pass used
        # `date >= entry_date`, so a record with no date compared "" >= "2026-.."
        # = False and was dropped, wiping the T1 spend and handing T2 a full
        # empty slot. That is the same infer-from-a-date-string bug flagged in
        # `_has_sell_after` — caught here by test_vault_logic, which is why the
        # suite went into CI before any of these fixes.
        trade_date = str(trade.get("date", "") or "")
        if entry_date and trade_date and trade_date < entry_date:
            continue
        t1_spent += trade.get("cost_incl_comm", 0.0)
    leftover = SLOT_BUDGET - t1_spent
    return max(leftover, 0.0)


def _vault_t3_cash(portfolio):
    """
    Capital for a T3 (emergency crash rescue) tranche.
    Rule: Drawn EXCLUSIVELY from the Emergency Vault (₹50,000 reserve).
    Returns the lesser of the full vault balance or a single rescue tranche
    capped at ₹25,000 (half the vault) so the vault can cover at least 2 crashes.
    Returns 0 if the vault is exhausted.
    """
    vault_bal = _vault_balance_available(portfolio)
    if vault_bal <= 0:
        return 0.0
    # Deploy up to ₹25,000 per T3 rescue (max 2 deployments from the ₹50k vault)
    single_rescue = min(vault_bal, 25_000.0)
    return single_rescue


def _apply_commission(cash_amount):
    """Add 0.1% commission to a cash outlay (cost-inclusive)."""
    return cash_amount * (1 + COMMISSION)


def _estimate_tranche_fill(close, std_cash, vault_cash):
    """Return the executable share count and final rupee values for a tranche."""
    alloc_cash = std_cash + vault_cash
    margin_price = close * 1.02
    shares = int(alloc_cash / margin_price) if margin_price > 0 else 0
    trade_value = shares * close
    actual_cost = _apply_commission(trade_value)
    if vault_cash > 0:
        std_cost = min(actual_cost, _apply_commission(std_cash))
        vault_used = max(actual_cost - std_cost, 0.0)
    else:
        vault_used = 0.0
    min_value = max(MIN_TRADE_VALUE, close)  # one share is enough only when price exceeds the floor
    return shares, trade_value, actual_cost, vault_used, min_value


def _vault_balance_available(portfolio):
    """Return a non-negative vault balance; malformed state fails closed."""
    return max(_safe_float(portfolio.get("vault_balance"), 0.0), 0.0)


def _standard_cash_available(portfolio):
    """Cash available to T1/T2 without touching the emergency vault reserve."""
    return max(_safe_float(portfolio.get("cash"), 0.0) - _vault_balance_available(portfolio), 0.0)


def _is_report_only_or_diagnostic_state(portfolio):
    """Block accidental tranche execution from diagnostic/report-only contexts."""
    return bool(portfolio.get("diagnostic_only") or portfolio.get("report_only")) or str(
        portfolio.get("trade_sheet_type", "")
    ).upper() == "DIAGNOSTIC_ONLY"


def _count_open_positions(portfolio):
    """Count stocks with at least one open tranche."""
    return sum(
        1 for pos in portfolio["positions"].values()
        if pos.get("total_shares", 0) > 0
    )


def _candidate_sort_key(candidate):
    """Rank Pool B entries by tranche urgency, depth below SMA, RSI, then symbol."""
    tranche = int(candidate.get("target_tranche", 0))
    dist = float(candidate.get("dist", 0.0))
    depth_below_sma = max(-dist, 0.0)
    rsi = float(candidate.get("rsi", 100.0))
    symbol = str(candidate.get("name", candidate.get("ticker", ""))).upper()
    return (-tranche, -depth_below_sma, rsi, symbol)


def rank_pool_b_candidates(candidates):
    """Return candidates sorted by deterministic Pool B v1 conviction ranking."""
    return sorted(candidates, key=_candidate_sort_key)


def _candidate_reason(candidate):
    tranche = int(candidate.get("target_tranche", 0))
    depth = max(-float(candidate.get("dist", 0.0)), 0.0)
    return (
        f"T{tranche} priority | {depth:.1f}% below SMA200 | "
        f"RSI {float(candidate.get('rsi', 0.0)):.1f}"
    )


def _validate_buy(portfolio, ticker, name, tranche_num, close):
    """
    Centralized pre-trade validation. Called BEFORE logging a BUY RANK.
    Returns (True, "", std_cash, vault_cash) if the trade is viable,
    or (False, reason, 0.0, 0.0) otherwise.
    """
    if _is_report_only_or_diagnostic_state(portfolio):
        return False, "Report-only/diagnostic state cannot access Pool B capital", 0.0, 0.0

    pos = portfolio["positions"].get(ticker)
    is_open = pos and pos.get("total_shares", 0) > 0

    if tranche_num > 1 and not is_open:
        return False, "Ticker not open for T2/T3", 0.0, 0.0
    if tranche_num == 2 and not pos.get("t1"):
        return False, "T1 missing for T2", 0.0, 0.0
    if tranche_num == 3 and not pos.get("t2"):
        return False, "T2 missing for T3", 0.0, 0.0
    if tranche_num > 1 and pos.get(f"t{tranche_num}"):
        return False, f"T{tranche_num} already executed", 0.0, 0.0

    std_cash = 0.0
    vault_cash = 0.0
    margin_price = close * 1.02

    if tranche_num == 1:
        std_cash = _slot_t1_cash()
    elif tranche_num == 2:
        std_cash = _slot_t2_cash(portfolio, ticker)
        if std_cash < margin_price:
            vault_needed = margin_price - std_cash
            vault_bal = _vault_balance_available(portfolio)
            vault_cash = min(vault_needed, vault_bal)
    elif tranche_num == 3:
        vault_cash = _vault_t3_cash(portfolio)
    else:
        return False, "Unknown tranche", 0.0, 0.0

    alloc_cash = std_cash + vault_cash

    if alloc_cash <= 0:
        return False, "Insufficient tranche budget (slot exhausted or vault empty)", 0.0, 0.0

    if std_cash > 0 and _standard_cash_available(portfolio) < _apply_commission(std_cash):
        return False, (
            f"Insufficient standard cash without vault reserve "
            f"(need {fmt_inr(_apply_commission(std_cash))}, "
            f"standard cash {fmt_inr(_standard_cash_available(portfolio))})"
        ), 0.0, 0.0

    if vault_cash > 0 and _vault_balance_available(portfolio) <= 0:
        return False, "Emergency vault unavailable", 0.0, 0.0

    MAX_TICKER_ALLOC = SLOT_BUDGET + 25000.0
    current_cost = pos.get("total_cost", 0.0) if pos else 0.0
    if current_cost + alloc_cash > MAX_TICKER_ALLOC:
        excess = (current_cost + alloc_cash) - MAX_TICKER_ALLOC
        if tranche_num > 1:
            vault_cash = max(0.0, vault_cash - excess)
        alloc_cash = std_cash + vault_cash
        if alloc_cash <= 0:
             return False, "Max ticker allocation cap reached", 0.0, 0.0

    total_cost_with_comm = _apply_commission(alloc_cash)
    if portfolio["cash"] < total_cost_with_comm:
        return False, (
            f"Insufficient cash (need {fmt_inr(total_cost_with_comm)}, "
            f"have {fmt_inr(portfolio['cash'])})"
        ), 0.0, 0.0

    shares, trade_value, _, _, min_value = _estimate_tranche_fill(close, std_cash, vault_cash)
    if shares < 1 or trade_value < min_value:
        if vault_cash > 0:
            return False, (
                f"trade value {fmt_inr(trade_value)} below minimum meaningful value "
                f"{fmt_inr(min_value)}"
            ), 0.0, 0.0
        return False, (
            f"trade value {fmt_inr(trade_value)} below minimum meaningful value "
            f"{fmt_inr(min_value)}"
        ), 0.0, 0.0

    return True, "", std_cash, vault_cash


# ─────────────────────────────────────────────────────────────────────────────
# 8. Buy (add tranche) and Sell (exit) execution helpers
#    ┌─── Capital Routing Rules (Emergency Vault Architecture) ──────────────┐
#    │  T1 → STANDARD_CAPITAL  (SLOT_BUDGET = ₹56,250)  — new entries only  │
#    │  T2 → Leftover SLOT_BUDGET; tiny vault top-up only for open positions │
#    │  T3 → EMERGENCY_VAULT (₹50,000 reserve)           — crash rescue ONLY │
#    └───────────────────────────────────────────────────────────────────────┘
# ─────────────────────────────────────────────────────────────────────────────
def _buy_tranche(portfolio, ticker, name, tranche_num, close, sma200, rsi, today_str, std_cash=0.0, vault_cash=0.0):
    """
    Paper-execute a tranche buy.  Updates portfolio in-place.
    Uses pre-validated std_cash and vault_cash to determine allocations.
    Returns True if order executed, False if capital constraints prevent it.
    """
    dist = (close - sma200) / sma200 * 100

    if _is_report_only_or_diagnostic_state(portfolio):
        log(f"⛔ SKIP {name} T{tranche_num}: report-only/diagnostic state cannot access capital")
        return False

    if tranche_num == 1 and vault_cash > 0:
        log(f"⛔ SKIP {name} T1: emergency vault cannot fund new entries")
        return False

    pos = portfolio["positions"].get(ticker)
    is_open = pos and pos.get("total_shares", 0) > 0
    if tranche_num > 1 and not is_open:
        log(f"⛔ SKIP {name} T{tranche_num}: ticker not open for add tranche")
        return False
    if tranche_num == 2 and not pos.get("t1"):
        log(f"⛔ SKIP {name} T2: T1 missing")
        return False
    if tranche_num == 3 and not pos.get("t2"):
        log(f"⛔ SKIP {name} T3: T2 missing")
        return False
    if tranche_num > 1 and pos.get(f"t{tranche_num}"):
        log(f"⛔ SKIP {name} T{tranche_num}: tranche already executed")
        return False

    if vault_cash > 0 and vault_cash > _vault_balance_available(portfolio):
        log(f"⛔ SKIP {name} T{tranche_num}: requested vault cash exceeds available vault")
        return False

    if std_cash > 0 and _standard_cash_available(portfolio) < _apply_commission(std_cash):
        log(f"⛔ SKIP {name} T{tranche_num}: insufficient standard cash without vault reserve")
        return False

    alloc_cash = std_cash + vault_cash
    if alloc_cash <= 0:
        return False

    # ── Cash availability check ───────────────────────────────────────────────
    total_cost_with_comm = _apply_commission(alloc_cash)
    if portfolio["cash"] < total_cost_with_comm:
        log(f"⚠️  Insufficient cash for {name} T{tranche_num} "
            f"(need {fmt_inr(total_cost_with_comm)}, have {fmt_inr(portfolio['cash'])})")
        return False

    # ── Margin-safe share calculation ─────────────────────────────────────────
    shares, trade_value, actual_cost, vault_used, min_value = _estimate_tranche_fill(close, std_cash, vault_cash)
    if vault_used > _vault_balance_available(portfolio):
        log(f"⛔ SKIP {name} T{tranche_num}: actual vault use exceeds available vault")
        return False
    if shares < 1 or trade_value < min_value:
        log(
            f"⛔ SKIP {name} T{tranche_num}: trade value {fmt_inr(trade_value)} "
            f"below minimum meaningful value {fmt_inr(min_value)}"
        )
        return False

    # ── Deduct from the correct capital pool ──────────────────────────────────
    portfolio["cash"] -= actual_cost
    if vault_cash > 0:
        portfolio["vault_balance"] = portfolio.get("vault_balance", EMERGENCY_VAULT) - vault_used
        portfolio["vault_balance"] = max(portfolio["vault_balance"], 0.0)

    # ── Create or update position record ─────────────────────────────────────
    pos = portfolio["positions"].setdefault(ticker, {
        "name":           name,
        "ticker":         ticker,
        "total_shares":   0,
        "avg_entry":      0.0,
        "total_cost":     0.0,
        "t1":             False,
        "t2":             False,
        "t3":             False,
        "shares_t1":      0,
        "shares_t2":      0,
        "shares_t3":      0,
        "entry_date":     today_str,
        "days_above_sma": 0,
    })

    # Weighted average entry price update
    prev_cost    = pos["total_cost"]
    new_cost     = shares * close
    total_shares = pos["total_shares"] + shares
    pos["avg_entry"]    = (prev_cost + new_cost) / total_shares if total_shares > 0 else close
    pos["total_shares"] = total_shares
    pos["total_cost"]   = prev_cost + new_cost

    # Mark tranche as filled
    pos[f"t{tranche_num}"]        = True
    pos[f"shares_t{tranche_num}"] = pos.get(f"shares_t{tranche_num}", 0) + shares
    
    if vault_used > 0:
        pos["vault_amount_used"] = pos.get("vault_amount_used", 0.0) + vault_used

    # ── Record trade in history ───────────────────────────────────────────────
    capital_source = "STANDARD + VAULT" if vault_used > 0 else "STANDARD"
    if tranche_num == 3 and std_cash == 0:
        capital_source = "VAULT"

    portfolio["trade_history"].append({
        "action":          "BUY",
        "symbol":          name,
        "ticker":          ticker,
        "tranche":         tranche_num,
        "shares":          shares,
        "entry_price":     round(close, 2),
        "avg_entry":       round(pos["avg_entry"], 2),
        "sma200":          round(sma200, 2),
        "rsi":             round(rsi, 2),
        "dist_sma_pct":    round(dist, 2),
        "cost_incl_comm":  round(actual_cost, 2),
        "capital_source":  capital_source,
        "date":            today_str,
        "strategy":        "POOL_B_DIP",
    })

    # ── Log to pool_b_history.json (rich record with trade_id) ───────────────
    if not POOL_B_DRY_RUN:
        _hist_on_buy(
            ticker         = ticker,
            name           = name,
            tranche        = tranche_num,
            shares         = shares,
            entry_price    = round(close, 2),
            capital_deployed = round(actual_cost, 2),
            entry_date     = today_str,
        )

    # ── Console / log output ──────────────────────────────────────────────────
    if vault_cash > 0 and std_cash > 0:
        capital_label = f"STANDARD + VAULT (₹{alloc_cash:,.0f})"
    elif vault_cash > 0:
        capital_label = f"EMERGENCY VAULT (₹{alloc_cash:,.0f})"
    else:
        capital_label = f"STANDARD (₹{alloc_cash:,.0f})"

    if tranche_num == 3:
        # Loud, unmissable emergency vault deployment log for GitHub Actions
        vault_remaining = portfolio.get("vault_balance", 0.0)
        log(f"")
        headline = "DRY RUN: EMERGENCY VAULT WOULD DEPLOY" if POOL_B_DRY_RUN else "EMERGENCY VAULT DEPLOYED"
        log(f"🚨🚨🚨 {headline} for {name} 🚨🚨🚨")
        log(f"   CRASH ALERT: {name} is {dist:+.1f}% below 200-SMA (T3 threshold)")
        log(f"   RSI: {rsi:.1f} | Close: {fmt_inr(close)} | SMA200: {fmt_inr(sma200)}")
        log(f"   Rescue Tranche: {shares} shares × {fmt_inr(close)} = {fmt_inr(actual_cost)}")
        log(f"   Capital Source: {capital_label}")
        log(f"   Vault Remaining After Deploy: {fmt_inr(vault_remaining)}")
        log(f"   New Avg Entry: {fmt_inr(pos['avg_entry'])}")
        log(f"")
    elif tranche_num == 2:
        prefix = "DRY RUN WOULD BUY " if POOL_B_DRY_RUN else "AVERAGE DOWN "
        log(f"📥 {prefix}T2 {name} × {shares} sh @ {fmt_inr(close)} | "
            f"SMA: {fmt_inr(sma200)} ({dist:+.1f}%) | RSI: {rsi:.1f} | "
            f"Cost: {fmt_inr(actual_cost)} | {capital_label}")
    else:  # T1
        prefix = "DRY RUN WOULD BUY " if POOL_B_DRY_RUN else "NEW ENTRY "
        log(f"📥 {prefix}T1 {name} × {shares} sh @ {fmt_inr(close)} | "
            f"SMA: {fmt_inr(sma200)} ({dist:+.1f}%) | RSI: {rsi:.1f} | "
            f"Cost: {fmt_inr(actual_cost)} | {capital_label}")

    # ── Dummy broker + Telegram (optional integrations) ───────────────────────
    if _ROUTER_OK and not POOL_B_DRY_RUN:
        try:
            route_dummy_order(name, "BUY", shares)
        except Exception as e:
            log(f"⚠️  order route failed (BUY {name} × {shares}): {type(e).__name__}: {e}")

    if _NOTIFIER_OK and not POOL_B_DRY_RUN:
        telegram_msg = (
            f"🚨 EMERGENCY VAULT T3: {name} @ {fmt_inr(close)} | "
            f"Dist to SMA: {dist:+.1f}% | RSI: {rsi:.1f} | "
            f"Vault remaining: {fmt_inr(portfolio.get('vault_balance', 0))}"
            if tranche_num == 3
            else (
                f"📉 POOL B BUY T{tranche_num}: {name} @ {fmt_inr(close)} | "
                f"Dist to SMA: {dist:+.1f}% | RSI: {rsi:.1f}"
            )
        )
        try:
            send_telegram_alert(telegram_msg)
        except Exception:
            pass

    return True


def _sell_position(portfolio, ticker, name, close, reason, today_str):
    """
    Paper-execute a full exit for a ticker.  Updates portfolio in-place.
    """
    pos = portfolio["positions"].get(ticker)
    if not pos or pos.get("total_shares", 0) <= 0:
        return

    shares     = pos["total_shares"]
    avg_entry  = pos["avg_entry"]
    proceeds   = shares * close * (1 - COMMISSION)
    pnl        = proceeds - pos["total_cost"]
    pnl_pct    = pnl / pos["total_cost"] * 100 if pos["total_cost"] > 0 else 0.0

    portfolio["cash"] += proceeds
    
    # ── Emergency Vault Recharge Logic ──
    vault_used = pos.get("vault_amount_used", 0.0)
    if vault_used > 0:
        if pnl >= 0:
            portfolio["vault_balance"] = portfolio.get("vault_balance", EMERGENCY_VAULT) + vault_used
            if portfolio["vault_balance"] > EMERGENCY_VAULT:
                portfolio["vault_balance"] = EMERGENCY_VAULT
            log(f"🔄 Vault Recharged: {fmt_inr(vault_used)} (Trade exited profitable/break-even)")
        else:
            log(f"💸 T3 Trade Exited at Loss: {fmt_inr(pnl)} (No vault recharge)")

    portfolio["trade_history"].append({
        "action":      "SELL",
        "symbol":      name,
        "ticker":      ticker,
        "shares":      shares,
        "exit_price":  round(close, 2),
        "avg_entry":   round(avg_entry, 2),
        "pnl":         round(pnl, 2),
        "pnl_pct":     round(pnl_pct, 2),
        "reason":      reason,
        "date":        today_str,
        "strategy":    "POOL_B_DIP",
    })

    # ── Update pool_b_history.json with exit info ─────────────────────────────
    if not POOL_B_DRY_RUN:
        _hist_on_sell(
            ticker      = ticker,
            exit_price  = round(close, 2),
            exit_reason = reason,
            exit_date   = today_str,
        )

    emoji = "💚" if pnl >= 0 else "🔴"
    prefix = "DRY RUN WOULD EXIT" if POOL_B_DRY_RUN else "EXIT"
    log(f"📤 {prefix} {name} × {shares} sh @ {fmt_inr(close)} | "
        f"Avg entry: {fmt_inr(avg_entry)} | P&L: {fmt_inr(pnl)} ({pnl_pct:+.1f}%) | {reason}")

    # Remove position record
    del portfolio["positions"][ticker]

    # Dummy broker + Telegram
    if _ROUTER_OK and not POOL_B_DRY_RUN:
        try:
            route_dummy_order(name, "SELL", shares)
        except Exception as e:
            log(f"⚠️  order route failed (SELL {name} × {shares}): {type(e).__name__}: {e}")
            
    if _NOTIFIER_OK and not POOL_B_DRY_RUN:
        try:
            send_telegram_alert(
                f"{emoji} POOL B SELL: {name} @ {fmt_inr(close)} | "
                f"P&L: {pnl_pct:+.1f}% | Reason: {reason}"
            )
        except Exception:
            pass


def _partial_sell_position(portfolio, ticker, name, sell_shares, close, reason, today_str):
    """
    Paper-execute a partial exit (sell_shares out of total).
    Updates position in-place: reduces total_shares and total_cost proportionally.
    Does NOT delete the position.
    Only called from non-baseline exit modes on real (non-dry-run) path.
    """
    pos = portfolio["positions"].get(ticker)
    if not pos or pos.get("total_shares", 0) <= 0 or sell_shares <= 0:
        return

    total_shares = pos["total_shares"]
    if sell_shares > total_shares:
        sell_shares = total_shares

    avg_entry = pos["avg_entry"]
    # Cost attributable to sold shares (proportional)
    sold_cost = avg_entry * sell_shares
    proceeds  = sell_shares * close * (1 - COMMISSION)
    pnl       = proceeds - sold_cost
    pnl_pct   = pnl / sold_cost * 100 if sold_cost > 0 else 0.0

    # Return proceeds to cash
    portfolio["cash"] += proceeds

    # Update position: reduce shares and total_cost proportionally
    pos["total_shares"] -= sell_shares
    pos["total_cost"]   -= sold_cost

    # Log to trade history
    portfolio["trade_history"].append({
        "action":      "PARTIAL_SELL",
        "symbol":      name,
        "ticker":      ticker,
        "shares":      sell_shares,
        "exit_price":  round(close, 2),
        "avg_entry":   round(avg_entry, 2),
        "pnl":         round(pnl, 2),
        "pnl_pct":     round(pnl_pct, 2),
        "reason":      reason,
        "date":        today_str,
        "strategy":    "POOL_B_DIP",
    })

    prefix = "DRY RUN WOULD PARTIAL SELL" if POOL_B_DRY_RUN else "PARTIAL SELL"
    log(f"📤 {prefix} {name} × {sell_shares}/{total_shares} sh @ {fmt_inr(close)} | "
        f"P&L on sold: {fmt_inr(pnl)} ({pnl_pct:+.1f}%) | Remaining: {pos['total_shares']} sh | {reason}")

    # Dummy broker + Telegram (only on real execution, not dry-run)
    if _ROUTER_OK and not POOL_B_DRY_RUN:
        try:
            route_dummy_order(name, "SELL", sell_shares)
        except Exception as e:
            log(f"⚠️  order route failed (PARTIAL SELL {name} × {sell_shares}): {type(e).__name__}: {e}")

    if _NOTIFIER_OK and not POOL_B_DRY_RUN:
        try:
            emoji = "💚" if pnl >= 0 else "🔴"
            send_telegram_alert(
                f"{emoji} POOL B PARTIAL SELL: {name} × {sell_shares} sh @ {fmt_inr(close)} | "
                f"P&L: {pnl_pct:+.1f}% | Remaining: {pos['total_shares']} sh | {reason}"
            )
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# 9. Exit check for existing positions
# ─────────────────────────────────────────────────────────────────────────────
def evaluate_baseline_exit(portfolio, ticker, pos, name, close, sma200, rsi, dist, df, today_str):
    """
    Current production baseline exit logic (extracted verbatim).
    28% stop-loss, then 2 consecutive closes above SMA200.
    Returns True if position was fully exited.
    """
    avg_entry = pos["avg_entry"]

    # ── Exit 1: Hard stop-loss ────────────────────────────────────────────
    loss_pct = (close - avg_entry) / avg_entry
    if loss_pct <= -STOP_LOSS_PCT:
        log(f"🛑 STOP-LOSS: {name} | Close: {fmt_inr(close)} | "
            f"Avg entry: {fmt_inr(avg_entry)} | Loss: {loss_pct*100:.1f}%")
        _sell_position(portfolio, ticker, name, close,
                       f"STOP_LOSS {loss_pct*100:.1f}%", today_str)
        return True

    # ── Exit 2: 2 consecutive days above own 200-SMA (mean reversion) ────
    #
    # This counted SCANNER RUNS, not BARS. Nothing recorded which bar had
    # already been counted, so a workflow_dispatch after the cron (the workflow
    # allows it, cancel-in-progress: false) or a run on an NSE weekday holiday
    # — where yfinance returns the same previous session — incremented twice on
    # one bar. EXIT_DAYS_ABOVE is 2, so a single duplicate run was enough to
    # exit a position a day early at the wrong price.
    bar_id = _bar_identity(df)
    already = pos.get("last_counted_bar")
    if bar_id and already == bar_id:
        pass                            # this bar is already counted; do nothing
    elif close > sma200:
        pos["days_above_sma"] = pos.get("days_above_sma", 0) + 1
        pos["last_counted_bar"] = bar_id
    else:
        pos["days_above_sma"] = 0       # reset counter on any close below SMA
        pos["last_counted_bar"] = bar_id

    if pos["days_above_sma"] >= EXIT_DAYS_ABOVE:
        log(f"🏁 SMA EXIT: {name} closed above SMA200 for "
            f"{EXIT_DAYS_ABOVE} consecutive days | Close: {fmt_inr(close)} | "
            f"SMA: {fmt_inr(sma200)}")
        _sell_position(portfolio, ticker, name, close, "SMA200_MEAN_REVERSION", today_str)
        return True

    # ── No exit: log today's status ───────────────────────────────────────
    log(f"  📊 HOLD {name}: {fmt_inr(close)} | SMA: {fmt_inr(sma200)} ({dist:+.1f}%) | "
        f"RSI: {rsi:.1f} | Days above SMA: {pos['days_above_sma']} | "
        f"P&L est: {loss_pct*100:+.1f}%")
    return False


def evaluate_recovery_trend_exit(portfolio, ticker, pos, name, close, sma200, rsi, dist, df, today_str):
    """
    Recovery Trend exit mode:
    - Same hard 28% stop-loss as baseline
    - On first close above SMA200, mark recovered_above_sma
    - After recovery: activate ATR trailing stop
    - Exit if close falls below SMA200 again OR hits trailing stop
    Returns True if position was fully exited.
    """
    avg_entry = pos["avg_entry"]
    loss_pct = (close - avg_entry) / avg_entry

    # ── Hard stop-loss (same as baseline) ─────────────────────────────────
    if loss_pct <= -STOP_LOSS_PCT:
        log(f"🛑 STOP-LOSS [recovery_trend]: {name} | Close: {fmt_inr(close)} | "
            f"Avg entry: {fmt_inr(avg_entry)} | Loss: {loss_pct*100:.1f}%")
        _sell_position(portfolio, ticker, name, close,
                       f"STOP_LOSS {loss_pct*100:.1f}%", today_str)
        return True

    # ── Recovery detection ────────────────────────────────────────────────
    recovered = pos.get("recovered_above_sma", False)

    if not recovered:
        if close > sma200:
            log(f"  🔔 RECOVERY DETECTED [recovery_trend]: {name} closed above SMA200 | "
                f"Close: {fmt_inr(close)} | SMA: {fmt_inr(sma200)}")
            if not POOL_B_DRY_RUN:
                pos["recovered_above_sma"] = True
                pos["recovery_date"] = today_str
                pos["highest_close_since_recovery"] = close
                pos["exit_mode"] = "recovery_trend"
            else:
                log(f"    DRY RUN: would set recovered_above_sma=True, recovery_date={today_str}")
            # Do not exit on recovery day — hold and start trailing
            log(f"  📊 HOLD {name} [recovery_trend]: recovery day, trailing starts next bar | "
                f"P&L est: {loss_pct*100:+.1f}%")
            return False
        else:
            # Still below SMA200, not recovered yet
            log(f"  📊 HOLD {name} [recovery_trend]: {fmt_inr(close)} | SMA: {fmt_inr(sma200)} ({dist:+.1f}%) | "
                f"RSI: {rsi:.1f} | Awaiting recovery | P&L est: {loss_pct*100:+.1f}%")
            return False

    # ── Post-recovery: ATR trailing stop active ───────────────────────────
    atr = get_atr14(df)
    if atr is None:
        log(f"  ⚠️ ATR14 unavailable for {name} — defaulting to HOLD [recovery_trend]")
        return False

    # Update highest close since recovery
    prev_high = pos.get("highest_close_since_recovery", close)
    if close > prev_high:
        prev_high = close
        if not POOL_B_DRY_RUN:
            pos["highest_close_since_recovery"] = prev_high

    trailing_stop = prev_high - ATR_MULTIPLIER * atr
    if not POOL_B_DRY_RUN:
        pos["trailing_stop"] = round(trailing_stop, 2)

    log(f"  🎯 TRAIL ACTIVE [recovery_trend]: {name} | Close: {fmt_inr(close)} | "
        f"Peak: {fmt_inr(prev_high)} | ATR14: {atr:.2f} | "
        f"Trail stop: {fmt_inr(trailing_stop)}")

    # Exit condition A: close falls back below SMA200 after recovery
    if close < sma200:
        log(f"🏁 SMA BREAKDOWN [recovery_trend]: {name} fell below SMA200 after recovery | "
            f"Close: {fmt_inr(close)} | SMA: {fmt_inr(sma200)}")
        _sell_position(portfolio, ticker, name, close,
                       "SMA200_BREAKDOWN_AFTER_RECOVERY", today_str)
        return True

    # Exit condition B: close hits/breaks trailing stop
    if close <= trailing_stop:
        log(f"🏁 TRAIL STOP HIT [recovery_trend]: {name} | Close: {fmt_inr(close)} | "
            f"Trail stop: {fmt_inr(trailing_stop)}")
        _sell_position(portfolio, ticker, name, close,
                       f"ATR_TRAILING_STOP {fmt_inr(trailing_stop)}", today_str)
        return True

    log(f"  📊 HOLD {name} [recovery_trend]: trailing | P&L est: {loss_pct*100:+.1f}%")
    return False


def evaluate_hybrid_partial_exit(portfolio, ticker, pos, name, close, sma200, rsi, dist, df, today_str):
    """
    Hybrid Partial exit mode:
    - Same hard 28% stop-loss as baseline
    - On first close above SMA200: sell 50% of shares (if >= 2 total)
    - Remaining shares: ATR trailing stop + SMA breakdown exit
    Returns True if position was fully exited.
    """
    avg_entry = pos["avg_entry"]
    loss_pct = (close - avg_entry) / avg_entry

    # ── Hard stop-loss (same as baseline) ─────────────────────────────────
    if loss_pct <= -STOP_LOSS_PCT:
        log(f"🛑 STOP-LOSS [hybrid_partial]: {name} | Close: {fmt_inr(close)} | "
            f"Avg entry: {fmt_inr(avg_entry)} | Loss: {loss_pct*100:.1f}%")
        _sell_position(portfolio, ticker, name, close,
                       f"STOP_LOSS {loss_pct*100:.1f}%", today_str)
        return True

    # ── Recovery / partial sell detection ─────────────────────────────────
    recovered = pos.get("recovered_above_sma", False)
    partial_done = pos.get("partial_exit_done", False)

    if not recovered:
        if close > sma200:
            log(f"  🔔 RECOVERY DETECTED [hybrid_partial]: {name} closed above SMA200 | "
                f"Close: {fmt_inr(close)} | SMA: {fmt_inr(sma200)}")

            total_shares = pos.get("total_shares", 0)
            sell_qty = total_shares // 2  # floor(50%)

            if sell_qty >= 1 and total_shares >= 2:
                # Execute partial sell
                if not POOL_B_DRY_RUN:
                    _partial_sell_position(portfolio, ticker, name, sell_qty, close,
                                          "HYBRID_PARTIAL_50PCT_RECOVERY", today_str)
                    pos["partial_exit_done"] = True
                    pos["recovered_above_sma"] = True
                    pos["recovery_date"] = today_str
                    pos["highest_close_since_recovery"] = close
                    pos["exit_mode"] = "hybrid_partial"
                else:
                    log(f"    DRY RUN: would partial sell {sell_qty}/{total_shares} sh, "
                        f"set partial_exit_done=True, recovered_above_sma=True")
            else:
                # Not enough shares to split; treat like recovery_trend
                log(f"  ℹ️ {name}: only {total_shares} share(s) — skipping partial, treating as recovery_trend")
                if not POOL_B_DRY_RUN:
                    pos["recovered_above_sma"] = True
                    pos["recovery_date"] = today_str
                    pos["highest_close_since_recovery"] = close
                    pos["exit_mode"] = "hybrid_partial"
                else:
                    log(f"    DRY RUN: would set recovered_above_sma=True, recovery_date={today_str}")

            log(f"  📊 HOLD {name} [hybrid_partial]: recovery day, trailing starts next bar | "
                f"P&L est: {loss_pct*100:+.1f}%")
            return False
        else:
            log(f"  📊 HOLD {name} [hybrid_partial]: {fmt_inr(close)} | SMA: {fmt_inr(sma200)} ({dist:+.1f}%) | "
                f"RSI: {rsi:.1f} | Awaiting recovery | P&L est: {loss_pct*100:+.1f}%")
            return False

    # ── Post-recovery: ATR trailing stop on remaining shares ──────────────
    atr = get_atr14(df)
    if atr is None:
        log(f"  ⚠️ ATR14 unavailable for {name} — defaulting to HOLD [hybrid_partial]")
        return False

    prev_high = pos.get("highest_close_since_recovery", close)
    if close > prev_high:
        prev_high = close
        if not POOL_B_DRY_RUN:
            pos["highest_close_since_recovery"] = prev_high

    trailing_stop = prev_high - ATR_MULTIPLIER * atr
    if not POOL_B_DRY_RUN:
        pos["trailing_stop"] = round(trailing_stop, 2)

    log(f"  🎯 TRAIL ACTIVE [hybrid_partial]: {name} | Close: {fmt_inr(close)} | "
        f"Peak: {fmt_inr(prev_high)} | ATR14: {atr:.2f} | "
        f"Trail stop: {fmt_inr(trailing_stop)} | Partial done: {partial_done}")

    # Exit condition A: close falls back below SMA200 after recovery
    if close < sma200:
        log(f"🏁 SMA BREAKDOWN [hybrid_partial]: {name} fell below SMA200 after recovery")
        _sell_position(portfolio, ticker, name, close,
                       "SMA200_BREAKDOWN_AFTER_RECOVERY", today_str)
        return True

    # Exit condition B: close hits/breaks trailing stop
    if close <= trailing_stop:
        log(f"🏁 TRAIL STOP HIT [hybrid_partial]: {name} | Close: {fmt_inr(close)} | "
            f"Trail stop: {fmt_inr(trailing_stop)}")
        _sell_position(portfolio, ticker, name, close,
                       f"ATR_TRAILING_STOP {fmt_inr(trailing_stop)}", today_str)
        return True

    log(f"  📊 HOLD {name} [hybrid_partial]: trailing | P&L est: {loss_pct*100:+.1f}%")
    return False


def process_exits(portfolio, today_str):
    """
    Iterate over all open Pool B positions and check exit conditions.
    Dispatches to the active exit mode evaluator.
    Returns count of positions exited.
    """
    mode = POOL_B_EXIT_MODE
    log(f"🔧 Exit mode active: {mode}")

    exited = 0
    for ticker in list(portfolio["positions"].keys()):
        pos  = portfolio["positions"][ticker]
        name = pos.get("name", ticker.replace(".NS", ""))

        if pos.get("total_shares", 0) <= 0:
            continue

        df = get_stock_df(ticker)
        if df is None:
            log(f"⚠️  Cannot fetch data for {name} — skipping exit check")
            continue

        result = get_indicators(df)
        if result is None:
            log(f"⚠️  Insufficient data for {name} exit check")
            continue

        close, sma200, rsi, dist = result

        if mode == "recovery_trend":
            did_exit = evaluate_recovery_trend_exit(
                portfolio, ticker, pos, name, close, sma200, rsi, dist, df, today_str)
        elif mode == "hybrid_partial":
            did_exit = evaluate_hybrid_partial_exit(
                portfolio, ticker, pos, name, close, sma200, rsi, dist, df, today_str)
        else:
            did_exit = evaluate_baseline_exit(
                portfolio, ticker, pos, name, close, sma200, rsi, dist, df, today_str)

        if did_exit:
            exited += 1

    return exited


# ─────────────────────────────────────────────────────────────────────────────
# 10. Entry scan — look for new DCA signals across the universe
# ─────────────────────────────────────────────────────────────────────────────
def process_entries(portfolio, universe, today_str):
    """
    Scan all tickers in the universe for tranche entry signals.

    Pass 1: Collect prospective signals — fetch data, compute indicators,
            determine which tranche each ticker qualifies for.
    Pass 2: NLP/LLM risk runs in Shadow Mode only (observational — no veto).
    Pass 3: Rank candidates, apply pre-trade validation, execute approved trades.

    Slot semantics (per SYSTEM_AUDIT.md):
      - New T1 entries require an available unique-ticker slot (< MAX_POSITIONS).
      - T2 / T3 additions to an existing position bypass the slot limit.
      - T2 uses leftover SLOT_BUDGET (after T1 spend); vault is ring-fenced.
      - T3 uses the Emergency Vault exclusively.
    """
    global SWING_LOW_SHADOW_BLOCKED_ADDS
    SWING_LOW_SHADOW_BLOCKED_ADDS = []

    prospective_buys = []
    invalid_or_missing = []

    for ticker, name in universe:
        try:
            valid, reason = _is_valid_universe_symbol(ticker, name)
            if not valid:
                invalid_or_missing.append((ticker, reason))
                continue

            df = get_stock_df(ticker)
            if df is None:
                invalid_or_missing.append((ticker, "missing/insufficient market data"))
                continue

            result = get_indicators(df)
            if result is None:
                invalid_or_missing.append((ticker, "missing indicators"))
                continue

            close, sma200, rsi, dist = result

            if close >= sma200:
                continue

            triggered = check_tranche_conditions(close, sma200, rsi)
            if not triggered:
                continue

            pos = portfolio["positions"].get(ticker)

            needs_t1 = 1 in triggered and not (pos and pos.get("t1"))
            needs_t2 = 2 in triggered and (pos and pos.get("t1") and not pos.get("t2"))
            needs_t3 = 3 in triggered and (pos and pos.get("t2") and not pos.get("t3"))

            if needs_t3:
                target_tranche = 3
            elif needs_t2:
                target_tranche = 2
            elif needs_t1:
                target_tranche = 1
            else:
                target_tranche = None

            if target_tranche:
                swing_low_guard = _swing_low_guard_status(df, pos, target_tranche)
                prospective_buys.append({
                    "ticker": ticker,
                    "name": name,
                    "close": close,
                    "sma200": sma200,
                    "rsi": rsi,
                    "dist": dist,
                    "triggered": triggered,
                    "target_tranche": target_tranche,
                    "swing_low_guard": swing_low_guard,
                })
        except Exception as e:
            print(f"   ⚠️ Skipping {ticker} due to error: {e}")
            continue

    if invalid_or_missing:
        sample = ", ".join(f"{sym} ({reason})" for sym, reason in invalid_or_missing[:8])
        more = f", +{len(invalid_or_missing) - 8} more" if len(invalid_or_missing) > 8 else ""
        log(f"Skipped {len(invalid_or_missing)} invalid/no-data symbol(s): {sample}{more}")

    if not prospective_buys:
        log(f"Candidate ranking: scanned {len(universe)} symbols, eligible candidates=0")
        return 0, 0, 0

    # Shadow Mode: NLP/LLM risk filter is observational only.
    log("Shadow Mode: Gemini Risk Filter disabled; executing without NLP veto.")
    log(
        "Swing-low guard: "
        f"enabled={POOL_B_SWING_LOW_GUARD_ENABLED} "
        f"shadow_mode={POOL_B_SWING_LOW_SHADOW_MODE} "
        f"pivot_n={POOL_B_SWING_LOW_PIVOT_N} "
        f"atr_buffer={POOL_B_SWING_LOW_ATR_BUFFER} "
        f"confirm_closes={POOL_B_SWING_LOW_CONFIRM_CLOSES}"
    )
    ranked_buys = rank_pool_b_candidates(prospective_buys)

    log(f"Candidate ranking: scanned {len(universe)} symbols, eligible candidates={len(ranked_buys)}")
    log("Top ranked Pool B candidates:")
    for idx, candidate in enumerate(ranked_buys[:10], start=1):
        log(
            f"  #{idx:02d} {candidate['name']} "
            f"T{candidate['target_tranche']} | dist {candidate['dist']:+.1f}% | "
            f"RSI {candidate['rsi']:.1f} | "
            f"{_swing_low_guard_candidate_note(candidate)}"
        )

    # ── Execute Approved Trades (pre-validated, slot-aware) ───────────────────
    new_t1 = new_t2 = new_t3 = 0
    skipped_new_candidates = []

    for rank, p in enumerate(ranked_buys, start=1):
        ticker      = p["ticker"]
        name        = p["name"]
        close       = p["close"]
        sma200      = p["sma200"]
        rsi         = p["rsi"]
        tranche     = p["target_tranche"]
        rank_reason = _candidate_reason(p)

        pos    = portfolio["positions"].get(ticker)
        n_open = sum(1 for po in portfolio["positions"].values()
                     if po.get("total_shares", 0) > 0)

        # ── Slot gate: T1 new entries require a free unique-ticker slot ────────
        # T2/T3 for an EXISTING ticker are exempt from the slot limit.
        is_new_ticker = not (pos and pos.get("total_shares", 0) > 0)
        if tranche == 1 and is_new_ticker and n_open >= MAX_POSITIONS:
            skipped_new_candidates.append(name)
            continue

        # ── Pre-trade validation (capital + minimum quantity) ─────────────────
        swing_guard = p.get("swing_low_guard") or {}
        if tranche in {2, 3} and swing_guard.get("would_block_add"):
            _record_swing_low_shadow_block(p, swing_guard, rank=rank)
            log(
                f"  SHADOW SWING-LOW GATE: {name} T{tranche} "
                f"would be blocked | state={swing_guard.get('structure_state')} | "
                f"stop={fmt_inr(swing_guard.get('structural_stop'))} | "
                f"below_closes={swing_guard.get('consecutive_closes_below_stop', 0)}"
            )
            if swing_guard.get("enforced_block"):
                log(
                    f"  BLOCKED BY SWING-LOW GUARD: {name} T{tranche} "
                    "(enforcement flag enabled; shadow mode off)"
                )
                continue

        valid, skip_reason, std_cash, vault_cash = _validate_buy(portfolio, ticker, name, tranche, close)
        if not valid:
            if rank <= 10:
                if skip_reason.startswith("trade value "):
                    log(f"  ⛔ SKIP {name} T{tranche}: {skip_reason}")
                else:
                    log(f"  ⛔ SKIP RANK #{rank} {name} T{tranche}: {skip_reason}")
            continue

        if vault_cash > 0:
            _, _, _, vault_used, _ = _estimate_tranche_fill(close, std_cash, vault_cash)
            log(
                f"  💡 Vault support approved up to {fmt_inr(vault_cash)}; "
                f"actual vault used {fmt_inr(vault_used)}"
            )

        # ── Execute ───────────────────────────────────────────────────────────
        log(f"  ✅ BUY RANK #{rank}: {name} | {rank_reason}")
        if _buy_tranche(portfolio, ticker, name, tranche, close, sma200, rsi, today_str, std_cash, vault_cash):
            if tranche == 1:
                new_t1 += 1
            elif tranche == 2:
                new_t2 += 1
            elif tranche == 3:
                new_t3 += 1

    if skipped_new_candidates:
        log(
            f"  ℹ️  Skipped {len(skipped_new_candidates)} new candidates — "
            f"all {MAX_POSITIONS} slots occupied: "
            + ", ".join(skipped_new_candidates[:5])
            + (f" (+{len(skipped_new_candidates)-5} more)"
               if len(skipped_new_candidates) > 5 else "")
        )

    return new_t1, new_t2, new_t3


# ─────────────────────────────────────────────────────────────────────────────
# 11. Export dip_buyer_status.json  (for the Streamlit dashboard)
# ─────────────────────────────────────────────────────────────────────────────
def export_status(portfolio, is_bear, nifty_close, nifty_sma, nifty_gap, today_str, sync_prices=True):
    """
    Write a fresh dip_buyer_status.json that the dashboard reads.
    Schema matches exactly what dashboard.py Section 3 expects:
      {
        "current_equity": float,
        "last_scan": "YYYY-MM-DD",
        "regime": "BEAR" | "BULL",
        "positions": [...],   ← list of position dicts
        "slots": [...]        ← 8-slot grid (empty slots padded with nulls)
      }
    """
    # ── Compute current equity = cash + mark-to-market positions ─────────────
    if sync_prices:
        synced, _ = sync_open_position_prices(portfolio)
        if synced:
            log(f"Price sync complete: {synced} open position(s) marked to market")

    mtm_value = 0.0
    positions_data = []

    for ticker, pos in portfolio["positions"].items():
        name = pos.get("name", ticker.replace(".NS", ""))
        if pos.get("total_shares", 0) <= 0:
            continue

        # Use the persisted price sync first; fall back to a live lookup only if missing.
        avg_entry = pos.get("avg_entry", 0.0)
        current_price = pos.get("current_price") or get_live_price(ticker) or avg_entry
        shares = pos.get("total_shares", 0)
        market_value = current_price * shares
        invested_value = pos.get("total_cost", avg_entry * shares)
        unrealized_pnl = market_value - invested_value
        unrealized_pnl_pct = (unrealized_pnl / invested_value * 100) if invested_value else 0.0
        mtm_value += market_value

        sma200 = pos.get("sma200") or avg_entry
        rsi = pos.get("rsi", 50.0)
        dist = pos.get("dist_to_sma200_pct")
        if dist is None:
            dist = ((current_price - sma200) / sma200 * 100) if sma200 else 0.0

        sl_price  = avg_entry * (1 - STOP_LOSS_PCT)
        dist_sl   = round((current_price - sl_price) / sl_price * 100, 2)
        next_add_tranche = next_add_tranche_for_position(pos)
        swing_guard_df = get_stock_df(ticker)
        swing_guard = _swing_low_guard_status(swing_guard_df, pos, next_add_tranche)

        positions_data.append({
            "symbol":              name,
            "ticker":              ticker,
            "avg_entry":           round(avg_entry, 2),
            "current_price":       round(current_price, 2),
            "total_shares":        shares,
            "market_value":         round(market_value, 2),
            "unrealized_pnl":       round(unrealized_pnl, 2),
            "unrealized_pnl_pct":   round(unrealized_pnl_pct, 2),
            "dist_to_sma200_pct":  round(dist, 2),
            "rsi":                 round(rsi, 2),
            "dist_sl_pct":         dist_sl,
            "t1":                  pos.get("t1", False),
            "t2":                  pos.get("t2", False),
            "t3":                  pos.get("t3", False),
            "swing_low_guard":     swing_guard,
            "latest_swing_low":    swing_guard.get("latest_swing_low"),
            "latest_swing_low_date": swing_guard.get("latest_swing_low_date"),
            "structural_stop":     swing_guard.get("structural_stop"),
            "atr_buffer_used":     swing_guard.get("atr_buffer"),
            "consecutive_closes_below_stop": swing_guard.get("consecutive_closes_below_stop", 0),
            "structure_state":     swing_guard.get("structure_state"),
            "would_block_add":     bool(swing_guard.get("would_block_add")),
            "tranche_affected":    swing_guard.get("affected_tranche"),
        })

    current_equity = portfolio["cash"] + mtm_value

    # ── Build 8-slot grid for the dashboard table ─────────────────────────────
    dashboard_slots = []
    for slot in range(1, MAX_POSITIONS + 1):
        idx = slot - 1
        if idx < len(positions_data):
            p = positions_data[idx]
            dashboard_slots.append({
                "Slot":              slot,
                "Symbol":            p["symbol"],
                "Entry ₹":          p["avg_entry"],
                "Current ₹":        p["current_price"],
                "Dist to 200-SMA":  p["dist_to_sma200_pct"],
                "RSI":               p["rsi"],
                "Dist to SL (28%)":  p["dist_sl_pct"],
                "Structure":         p.get("structure_state"),
                "Would Block Add":   p.get("would_block_add"),
                "Add Tranche":       p.get("tranche_affected"),
                "T1":                p["t1"],
                "T2":                p["t2"],
                "T3":                p["t3"],
            })
        else:
            dashboard_slots.append({
                "Slot":              slot,
                "Symbol":            "\u2014 empty \u2014",
                "Entry ₹":          None,
                "Current ₹":        None,
                "Dist to 200-SMA":  None,
                "RSI":               None,
                "Dist to SL (28%)":  None,
                "Structure":         None,
                "Would Block Add":   False,
                "Add Tranche":       None,
                "T1":                False,
                "T2":                False,
                "T3":                False,
            })

    # ── Realised P&L stats ────────────────────────────────────────────────────
    # PARTIAL_SELL was excluded here and at the run summary, so a position wound
    # down in parts had its realised P&L dropped from total_pnl, win_rate and
    # pool_b_history entirely. `_partial_sell_position` writes action
    # "PARTIAL_SELL" and never calls `_hist_on_sell`. Dormant while
    # POOL_B_EXIT_MODE defaults to "baseline" — a live accounting hole the moment
    # hybrid_partial is switched on.
    sells = [t for t in portfolio.get("trade_history", [])
             if t.get("action") in ("SELL", "PARTIAL_SELL")]
    total_pnl = sum(t.get("pnl", 0) for t in sells)
    win_rate  = (
        sum(1 for t in sells if t.get("pnl", 0) > 0) / len(sells) * 100
        if sells else 0.0
    )

    # ── Vault health metrics for the dashboard ───────────────────────────────
    vault_balance   = portfolio.get("vault_balance", EMERGENCY_VAULT)
    vault_deployed  = EMERGENCY_VAULT - vault_balance
    vault_pct_used  = round(vault_deployed / EMERGENCY_VAULT * 100, 1) if EMERGENCY_VAULT > 0 else 0.0

    # Standard pool available = total cash minus the vault reserve
    standard_cash   = max(portfolio["cash"] - vault_balance, 0.0)

    payload = {
        "current_equity":    round(current_equity, 2),
        "starting_capital":  POOL_B_CAPITAL,
        "total_return_pct":  round((current_equity - POOL_B_CAPITAL) / POOL_B_CAPITAL * 100, 2),
        "cash":              round(portfolio["cash"], 2),
        "standard_cash":     round(standard_cash, 2),
        # ── Emergency Vault metrics (new) ─────────────────────────────────────
        "vault_total":       EMERGENCY_VAULT,
        "vault_balance":     round(vault_balance, 2),
        "vault_deployed":    round(vault_deployed, 2),
        "vault_pct_used":    vault_pct_used,
        "slot_budget":       SLOT_BUDGET,
        # ── Scan / regime ─────────────────────────────────────────────────────
        "last_scan":         today_str,
        "scan_count":        portfolio.get("scan_count", 0),
        "regime":            "BEAR" if is_bear else "BULL",
        "nifty_close":       round(nifty_close, 2),
        "nifty_sma200":      round(nifty_sma, 2),
        "nifty_gap_pct":     round(nifty_gap, 2),
        "open_positions":    len(positions_data),
        "max_positions":     MAX_POSITIONS,
        "total_pnl":         round(total_pnl, 2),
        "win_rate_pct":      round(win_rate, 2),
        "swing_low_guard": {
            "module_available": _SWING_LOW_GUARD_OK,
            "enabled": POOL_B_SWING_LOW_GUARD_ENABLED,
            "shadow_mode": POOL_B_SWING_LOW_SHADOW_MODE,
            "pivot_n": POOL_B_SWING_LOW_PIVOT_N,
            "atr_buffer": POOL_B_SWING_LOW_ATR_BUFFER,
            "confirm_closes": POOL_B_SWING_LOW_CONFIRM_CLOSES,
            "blocked_add_candidate_count": len(SWING_LOW_SHADOW_BLOCKED_ADDS),
            "blocked_add_candidates": SWING_LOW_SHADOW_BLOCKED_ADDS,
        },
        "positions":         positions_data,       # list — used by dashboard Section 3
        "slots":             dashboard_slots,       # 8-slot grid
    }

    safe_write_json(STATUS_FILE, payload)

    log(f"✅ Status exported → {STATUS_FILE} | "
        f"Equity: {fmt_inr(current_equity)} | Open: {len(positions_data)}/{MAX_POSITIONS}")


# ─────────────────────────────────────────────────────────────────────────────
# 12. Main Scanner Loop
# ─────────────────────────────────────────────────────────────────────────────
def refresh_pool_b_prices():
    """
    Refresh only Pool B mark-to-market prices and dashboard exports.
    No entry or exit logic is executed.
    """
    today_str = datetime.now().strftime("%Y-%m-%d")
    portfolio = load_portfolio()
    synced, _ = sync_open_position_prices(portfolio)
    save_portfolio(portfolio)

    previous_status = safe_load_json(STATUS_FILE, {}, create_if_missing=False)
    regime = str(previous_status.get("regime", "BULL")).upper()
    is_bear = regime == "BEAR"
    nifty_close = _safe_float(previous_status.get("nifty_close"), 0.0)
    nifty_sma = _safe_float(previous_status.get("nifty_sma200"), 0.0)
    nifty_gap = _safe_float(previous_status.get("nifty_gap_pct"), 0.0)

    export_status(portfolio, is_bear, nifty_close, nifty_sma, nifty_gap, today_str, sync_prices=False)

    try:
        from pool_b_history import rebuild_from_scanner_data, run_analytics as _analytics
        rebuild_from_scanner_data()
        _analytics()
    except Exception as e:
        log(f"History analytics failed during price refresh (non-fatal): {e}")

    print(f"Price sync complete: {synced} open Pool B position(s) refreshed.")
    print(f"Current equity: {fmt_inr(portfolio.get('current_equity', 0.0))}")


def _new_entries_allowed(portfolio) -> tuple[bool, str]:
    """Risk gate for OPENING NEW Pool B positions. Exits are never gated here.

    Blocks new entries on any of:
      1. manual kill switch (env ``TRADING_HALTED``),
      2. failed pre-trade state validation (``state_validator``),
      3. drawdown beyond ``MAX_DRAWDOWN_PCT`` from the equity high-water mark (opt-in).

    Safe-by-default: with no env flags set and healthy state it always returns
    ``(True, "")`` so current paper behaviour is unchanged. The gate never raises.
    """
    halted, reason = trading_halted()
    if halted:
        return False, reason
    try:
        if not validate_state_before_trading(SCRIPT_DIR):
            return False, "pre-trade state validation FAILED"
    except Exception as exc:  # a broken gate must not open trades
        return False, f"state validation raised {type(exc).__name__}: {exc}"
    cur_eq = float(portfolio.get("current_equity", POOL_B_CAPITAL) or POOL_B_CAPITAL)
    peak_eq = float(portfolio.get("peak_equity", 0) or 0)
    dd_halt, dd_reason = drawdown_halt(cur_eq, peak_eq)
    if dd_halt:
        return False, dd_reason
    return True, ""


def run_scan():
    """
    Full Pool B scan pipeline. Run this daily at 16:05 IST after the closing candle settles.
    """
    today_str = datetime.now().strftime("%Y-%m-%d")
    now_str   = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Write a run header to the log
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write("\n" + "=" * 70 + "\n")
        f.write(f"POOL B SCANNER — {now_str} IST\n")
        f.write("=" * 70 + "\n")

    print("\n" + "=" * 70)
    print(f"🐻 POOL B SCANNER — {now_str} IST")
    print(f"   Total Capital:     {fmt_inr(POOL_B_CAPITAL)}")
    print(f"   Standard Capital:  {fmt_inr(STANDARD_CAPITAL)}  ({MAX_POSITIONS} slots × {fmt_inr(SLOT_BUDGET)} each)")
    print(f"   Emergency Vault:   {fmt_inr(EMERGENCY_VAULT)}  [T3 rescue reserve — strictly ring-fenced]")
    print(f"   Max positions:     {MAX_POSITIONS}")
    if POOL_B_DRY_RUN:
        print("   Mode:              DRY RUN (no JSON state writes, no dummy broker logs)")
    print(f"   Exit mode:         {POOL_B_EXIT_MODE}")
    print(
        "   Swing-low guard:   "
        f"enabled={POOL_B_SWING_LOW_GUARD_ENABLED}, "
        f"shadow={POOL_B_SWING_LOW_SHADOW_MODE}, "
        f"N={POOL_B_SWING_LOW_PIVOT_N}, "
        f"ATR buffer={POOL_B_SWING_LOW_ATR_BUFFER}, "
        f"confirm={POOL_B_SWING_LOW_CONFIRM_CLOSES}"
    )
    print("=" * 70)

    # ── Step 1: Load portfolio state ─────────────────────────────────────────
    portfolio = load_portfolio()
    if POOL_B_DRY_RUN:
        portfolio = copy.deepcopy(portfolio)
        log("DRY RUN active: scanning with an in-memory portfolio copy only.")
    # Backfill vault_balance if this is an older state file (pre-vault upgrade)
    if "vault_balance" not in portfolio:
        portfolio["vault_balance"] = EMERGENCY_VAULT
        log("ℹ️  vault_balance field missing in state — initialised to ₹50,000 (first run after upgrade)")
    log(f"Portfolio loaded | Cash: {fmt_inr(portfolio['cash'])} | "
        f"Vault: {fmt_inr(portfolio['vault_balance'])} | "
        f"Open positions: {_count_open_positions(portfolio)}")

    # ── Step 2: NIFTY regime check ───────────────────────────────────────────
    print("\n📡 Checking NIFTY 50 regime (Daily Close vs 200-SMA)...")
    is_bear, nifty_close, nifty_sma, nifty_gap = get_nifty_regime()

    if nifty_close > 0:
        regime_label = "🔴 BEAR" if is_bear else "🟢 BULL"
        log(f"NIFTY: ₹{nifty_close:,.0f} | SMA200: ₹{nifty_sma:,.0f} | "
            f"Gap: {nifty_gap:+.2f}% | {regime_label}")
    else:
        log("⚠️  NIFTY data unavailable — regime check skipped, defaulting BULL")

    # ── Step 3: BULL regime — Pool B idles (but still checks open pos exits) ─
    if not is_bear:
        print("\n⏸️  BULL REGIME: Pool B scan suppressed. Only checking exits on open positions...")

        n_exited = 0
        if _count_open_positions(portfolio) > 0:
            n_exited = process_exits(portfolio, today_str)
            if n_exited:
                portfolio["current_equity"] = portfolio["cash"]  # update equity

        portfolio["last_scan"]  = today_str
        portfolio["scan_count"] = portfolio.get("scan_count", 0) + 1
        if POOL_B_DRY_RUN:
            log("DRY RUN: skipped portfolio save and status export.")
        else:
            synced, _ = sync_open_position_prices(portfolio)
            log(f"Price sync complete: {synced} open position(s) marked to market")
            save_portfolio(portfolio)
            export_status(portfolio, is_bear, nifty_close, nifty_sma, nifty_gap, today_str, sync_prices=False)

        print(f"\n✅ BULL regime scan complete | Exits: {n_exited}")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"BULL regime — {n_exited} position(s) exited\n")
        return

    # ── Step 4: BEAR regime — full scan ──────────────────────────────────────
    print("\n🔴 BEAR REGIME: Running full Pool B scan...")

    # ── Step 4a: Exit checks on existing positions ────────────────────────────
    print("\n🔍 Checking exit conditions on open positions...")
    if _count_open_positions(portfolio) > 0:
        n_exited = process_exits(portfolio, today_str)
        log(f"Exit check complete: {n_exited} position(s) closed")
    else:
        log("No open positions — exit check skipped")
        n_exited = 0

    # ── Step 4b: Load universe ────────────────────────────────────────────────
    print("\n📋 Loading approved universe...")
    universe = load_universe()
    if not universe:
        log("❌ Empty universe — cannot scan for entries. Aborting.")
        if POOL_B_DRY_RUN:
            log("DRY RUN: skipped portfolio save and status export.")
        else:
            # Exits were already processed above, so the marks and the save
            # still belong — a total universe failure must not lose them.
            synced, _ = sync_open_position_prices(portfolio)
            log(f"Price sync complete: {synced} open position(s) marked to market")
            save_portfolio(portfolio)
            export_status(portfolio, is_bear, nifty_close, nifty_sma, nifty_gap, today_str, sync_prices=False)
        # ...but the run must not report success. This used to `return`, so the
        # scanner published a normal-looking dip_buyer_status.json with a fresh
        # last_scan date and the CRITICAL Pool B stage saw no exception and
        # recorded PASS. A day on which nothing could be scanned looked
        # identical to a day on which nothing qualified.
        raise RuntimeError(
            "Pool B universe is empty — no entry scan ran. Exits and marks were "
            "saved; entries were not evaluated at all. Check the NSE fetch and "
            "approved_universe.json."
        )
    log(f"Universe: {len(universe)} stocks loaded (NIFTY 200 target)")

    # ── Step 4c: Entry scan ───────────────────────────────────────────────────
    print(f"\n🔎 Scanning {len(universe)} stocks for entry signals...")
    old_cash = portfolio["cash"]
    entries_ok, entries_block_reason = _new_entries_allowed(portfolio)
    if entries_ok:
        new_t1, new_t2, new_t3 = process_entries(portfolio, universe, today_str)
    else:
        log(f"⛔ NEW ENTRIES BLOCKED — {entries_block_reason}. "
            f"Exits were still processed; skipping entry scan.")
        new_t1 = new_t2 = new_t3 = 0
    cash_deployed = old_cash - portfolio["cash"]
    total_new = new_t1 + new_t2 + new_t3

    log(f"Entry scan complete: T1={new_t1}  T2={new_t2}  T3={new_t3} | "
        f"Cash deployed: {fmt_inr(cash_deployed)}")

    # ── Step 5: Update portfolio state ───────────────────────────────────────
    portfolio["last_scan"]  = today_str
    portfolio["scan_count"] = portfolio.get("scan_count", 0) + 1
    if POOL_B_DRY_RUN:
        log("DRY RUN: skipped portfolio save.")
    else:
        synced, _ = sync_open_position_prices(portfolio)
        log(f"Price sync complete: {synced} open position(s) marked to market")
        # Track the equity high-water mark so the optional drawdown kill switch
        # (MAX_DRAWDOWN_PCT) has a reference peak. Additive, non-breaking field.
        cur_eq = float(portfolio.get("current_equity", POOL_B_CAPITAL) or POOL_B_CAPITAL)
        portfolio["peak_equity"] = round(max(float(portfolio.get("peak_equity", 0) or 0), cur_eq), 2)
        save_portfolio(portfolio)
        log(f"Portfolio saved → {TRADES_FILE}")

    # ── Step 6: Export dashboard status ──────────────────────────────────────
    if POOL_B_DRY_RUN:
        print("\n📊 DRY RUN: Dashboard status export skipped.")
    else:
        print("\n📊 Exporting dashboard status...")
        export_status(portfolio, is_bear, nifty_close, nifty_sma, nifty_gap, today_str, sync_prices=False)

    # ── Step 7: Summary ───────────────────────────────────────────────────────
    open_count = _count_open_positions(portfolio)
    sells      = [t for t in portfolio["trade_history"]
                  if t.get("action") in ("SELL", "PARTIAL_SELL")]   # see note above
    total_pnl  = sum(t.get("pnl", 0) for t in sells)

    vault_balance  = portfolio.get("vault_balance", EMERGENCY_VAULT)
    vault_deployed = EMERGENCY_VAULT - vault_balance
    standard_cash  = max(portfolio["cash"] - vault_balance, 0.0)

    print("\n" + "=" * 70)
    print(f"📈 POOL B SUMMARY  [{today_str}]")
    print(f"   Regime:            🔴 BEAR (NIFTY {nifty_gap:+.2f}% below 200-SMA)")
    print(f"   Open positions:    {open_count} / {MAX_POSITIONS}")
    print(f"   Exits today:       {n_exited}")
    print(f"   Entries today:     {total_new}   (T1={new_t1}  T2={new_t2}  T3={new_t3})")
    print(f"   Realised P&L:      {fmt_inr(total_pnl)}")
    print(f"   ── Capital Breakdown ──────────────────────────────────────")
    print(f"   Standard Cash:     {fmt_inr(standard_cash)}  (T1/T2 pool)")
    print(f"   Emergency Vault:   {fmt_inr(vault_balance)} remaining / {fmt_inr(EMERGENCY_VAULT)} total")
    if vault_deployed > 0:
        print(f"   🚨 Vault Deployed: {fmt_inr(vault_deployed)} used on T3 rescue operations")
    else:
        print(f"   ✅ Vault Status:   Fully intact — no T3 deployments today")
    print("=" * 70)

    # Write summary to log
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"Exits={n_exited} | Entries={total_new} "
                f"(T1={new_t1}, T2={new_t2}, T3={new_t3}) | "
                f"Cash={fmt_inr(portfolio['cash'])} | "
                f"Open={open_count}/{MAX_POSITIONS}\n")

    # Telegram summary alert
    if _NOTIFIER_OK and not POOL_B_DRY_RUN and (n_exited > 0 or total_new > 0):
        try:
            send_telegram_alert(
                f"🐻 POOL B SCAN {today_str}\n"
                f"Regime: 🔴 BEAR | NIFTY {nifty_gap:+.2f}%\n"
                f"Exits: {n_exited}  |  New tranches: T1={new_t1} T2={new_t2} T3={new_t3}\n"
                f"Open: {open_count}/{MAX_POSITIONS}  |  Cash: {fmt_inr(portfolio['cash'])}"
            )
        except Exception:
            pass

    # ── Step 8: Pool B History Analytics ─────────────────────────────────────
    # Sync existing trades into pool_b_history.json and generate analytics
    if POOL_B_DRY_RUN:
        print("\n📊 DRY RUN: Pool B analytics rebuild skipped.")
    else:
        print("\n📊 Generating Pool B analytics...")
        try:
            from pool_b_history import rebuild_from_scanner_data, run_analytics as _analytics
            rebuild_from_scanner_data()   # back-fill any trades logged before this module
            _analytics()                  # compute + save pool_b_analytics.json
        except Exception as e:
            log(f"⚠️  History analytics failed (non-fatal): {e}")


# ─────────────────────────────────────────────────────────────────────────────
# 13. Windows Task Scheduler Registration
# ─────────────────────────────────────────────────────────────────────────────
def register_scheduler():
    """
    Register AlgoTrader_PoolB_Scanner in Windows Task Scheduler.
    Runs Mon-Fri at 16:05 (4:05 PM) after NSE close.
    Must be run once with Administrator privileges.
    """
    import subprocess

    python_exe  = sys.executable
    script_path = os.path.abspath(__file__)
    task_name   = "AlgoTrader_PoolB_Scanner"

    # Build the schtasks command
    # /sc WEEKLY + /d MON,TUE,WED,THU,FRI covers all trading days
    cmd = [
        "schtasks", "/create",
        "/tn",  task_name,
        "/tr",  f'"{python_exe}" "{script_path}"',
        "/sc",  "WEEKLY",
        "/d",   "MON,TUE,WED,THU,FRI",
        "/st",  "16:05",
        "/sd",  datetime.now().strftime("%d/%m/%Y"),
        "/f",               # force-overwrite if task already exists
        "/rl",  "HIGHEST",  # run with highest privileges
    ]

    print(f"\n📅 Registering Windows Scheduled Task...")
    print(f"   Task name : {task_name}")
    print(f"   Script    : {script_path}")
    print(f"   Python    : {python_exe}")
    print(f"   Schedule  : Mon-Fri at 16:05 (4:05 PM IST)")

    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode == 0:
        print(f"\n✅ Task '{task_name}' created successfully!")
    else:
        print(f"\n❌ Failed to create task.")
        print(f"   stdout: {result.stdout}")
        print(f"   stderr: {result.stderr}")
        print(f"\n💡 Try running this script as Administrator:")
        print(f'      Right-click PowerShell → "Run as administrator"')
        print(f'      Then: python "{script_path}" --schedule')
        return False

    # Verify the task was registered
    verify = subprocess.run(
        ["schtasks", "/query", "/tn", task_name, "/fo", "LIST"],
        capture_output=True, text=True,
    )
    print(f"\n📋 Task details:\n{verify.stdout}")
    return True


# ─────────────────────────────────────────────────────────────────────────────
# 14. Entry Point
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Pool B Scanner — Bear Market Dip Buyer"
    )
    parser.add_argument(
        "--schedule",
        action="store_true",
        help="Register the Windows Task Scheduler task (run once as Admin)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run the scanner but do NOT save portfolio state (read-only test)",
    )
    parser.add_argument(
        "--sync-prices",
        action="store_true",
        help="Refresh open position prices and dashboard exports only",
    )
    args = parser.parse_args()

    if args.schedule:
        # Register the scheduled task then exit
        register_scheduler()
    elif args.sync_prices:
        refresh_pool_b_prices()
    else:
        if args.dry_run:
            print("⚠️  DRY-RUN MODE: no writes to dip_buyer_trades.json")
            # Monkey-patch save to make it read-only
            save_portfolio = lambda p: None  # noqa: E731

        run_scan()
