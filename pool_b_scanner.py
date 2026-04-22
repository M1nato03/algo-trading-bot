"""
pool_b_scanner.py — Pool B: Bear Market Dip Buyer (Live Scanner)
═══════════════════════════════════════════════════════════════════
Runs daily Mon-Fri at 15:20 (3:20 PM IST) to capture Daily Close.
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
from datetime import datetime, date, timedelta

import yfinance as yf
import pandas as pd

sys.stdout.reconfigure(encoding='utf-8')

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

try:
    from sentiment_engine import should_veto_stock as _sentiment_veto
    _SENTIMENT_OK = True
except ImportError:
    _SENTIMENT_OK = False
    def _sentiment_veto(ticker): return (False, "")   # no-op if engine missing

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

# ── Legacy tranche fractions (kept for backward-compat; vault logic overrides) ─
T1_FRAC = 0.33
T2_FRAC = 0.33
T3_FRAC = 0.34

BENCHMARK = "^NSEI"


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


def load_portfolio():
    """
    Load dip_buyer_trades.json. Falls back to a clean portfolio if the
    file is missing or corrupted — never crashes the scanner.
    """
    backup = TRADES_FILE + ".bak"
    for path in (TRADES_FILE, backup):
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                # Live safety date guard: 
                # If this file was generated more than 14 days ago, it's stale/backfill.
                last_str = data.get("last_scan")
                if last_str:
                    try:
                        last_date = datetime.strptime(last_str, "%Y-%m-%d").date()
                        if (date.today() - last_date).days > 14:
                            log(f"🛑 [SAFETY] {path} is {(date.today() - last_date).days} days old (stale backfill). Wiping and creating fresh.", "")
                            return _fresh_portfolio()
                    except ValueError:
                        pass
                
                if path == backup:
                    log(f"⚠️  Primary trades file corrupt — loaded from backup", "")
                return data
            except (json.JSONDecodeError, ValueError):
                log(f"⚠️  Parse error in {path} — will try next", "")
    log("ℹ️  No trades file found — initialising fresh Pool B portfolio", "")
    return _fresh_portfolio()


def save_portfolio(portfolio):
    """
    Atomically write dip_buyer_trades.json (write to .tmp → os.replace).
    Keeps a rolling .bak so the next load always has a fallback.
    """
    tmp_path = TRADES_FILE + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(portfolio, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, TRADES_FILE)
    try:
        shutil.copy2(TRADES_FILE, TRADES_FILE + ".bak")
    except Exception:
        pass  # backup is best-effort


# ─────────────────────────────────────────────────────────────────────────────
# 4. Universe Loader
# ─────────────────────────────────────────────────────────────────────────────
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
        df = pd.read_csv(url)
        for symbol in df['Symbol'].dropna().tolist():
            ticker = symbol.strip() + ".NS"
            name = symbol.strip()
            universe.append((ticker, name))
        
        if len(universe) >= 150:
            return universe
    except Exception as e:
        log(f"⚠️ Could not fetch live NIFTY 200 list: {e}")
        
    # Fallback: approved_universe.json
    log("ℹ️ Falling back to local approved_universe.json")
    if not os.path.exists(UNIVERSE_FILE):
        log(f"❌ {UNIVERSE_FILE} not found — cannot scan universe", "")
        return []
        
    try:
        with open(UNIVERSE_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        for entry in raw:
            if entry.endswith(".NS") or entry.endswith(".BO"):
                ticker = entry
            else:
                ticker = entry + ".NS"
            name = ticker.replace(".NS", "").replace(".BO", "")
            universe.append((ticker, name))
        return universe
    except Exception as e:
        log(f"❌ Could not parse approved_universe.json: {e}", "")
        return []

# ─────────────────────────────────────────────────────────────────────────────
# 5. Market Data Helpers  (cache-first → yfinance fallback)
# ─────────────────────────────────────────────────────────────────────────────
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
        df.dropna(inplace=True)
        if df.index.tz is not None:
            df.index = df.index.tz_localize(None)
        if len(df) >= min_bars:
            return df
    except Exception:
        pass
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


def get_live_price(ticker):
    """Quick 5-day fetch to get the latest closing price only."""
    try:
        df = yf.download(ticker, period="5d", auto_adjust=True, progress=False)
        df = _fix_columns(df)
        df.dropna(inplace=True)
        if not df.empty:
            return float(df["Close"].iloc[-1])
    except Exception:
        pass
    return None


# ─────────────────────────────────────────────────────────────────────────────
# 6. Tranche Entry Condition Logic
# ─────────────────────────────────────────────────────────────────────────────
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
    Always exactly SLOT_BUDGET (₹56,250) — drawn from STANDARD_CAPITAL pool.
    This is a fixed amount so every slot is treated identically.
    """
    return SLOT_BUDGET  # = STANDARD_CAPITAL / MAX_POSITIONS


def _slot_t2_cash(portfolio, ticker):
    """
    Capital for a T2 (average-down) tranche.
    Rule: T2 can only use the *remaining* unspent portion of the slot's
    original SLOT_BUDGET.  It NEVER touches the Emergency Vault.

    Calculation:
        Leftover = SLOT_BUDGET − what T1 already spent on this ticker
    If the leftover is <= 0 (T1 used more than budget), returns 0 → skip.
    """
    pos = portfolio["positions"].get(ticker, {})
    # T1 cost = shares_t1 × avg_entry at time of T1 buy (approx via total_cost)
    # We reconstruct T1 spend by inspecting trade_history for this ticker.
    t1_spent = 0.0
    for trade in portfolio.get("trade_history", []):
        if trade.get("ticker") == ticker and trade.get("tranche") == 1 and trade.get("action") == "BUY":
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
    vault_bal = portfolio.get("vault_balance", 0.0)
    if vault_bal <= 0:
        return 0.0
    # Deploy up to ₹25,000 per T3 rescue (max 2 deployments from the ₹50k vault)
    single_rescue = min(vault_bal, 25_000.0)
    return single_rescue


def _apply_commission(cash_amount):
    """Add 0.1% commission to a cash outlay (cost-inclusive)."""
    return cash_amount * (1 + COMMISSION)


def _count_open_positions(portfolio):
    """Count stocks with at least one open tranche."""
    return sum(
        1 for pos in portfolio["positions"].values()
        if pos.get("total_shares", 0) > 0
    )


# ─────────────────────────────────────────────────────────────────────────────
# 8. Buy (add tranche) and Sell (exit) execution helpers
#    ┌─── Capital Routing Rules (Emergency Vault Architecture) ──────────────┐
#    │  T1 → STANDARD_CAPITAL  (SLOT_BUDGET = ₹56,250)  — new entries only  │
#    │  T2 → Leftover SLOT_BUDGET after T1 spend         — NO vault touch    │
#    │  T3 → EMERGENCY_VAULT (₹50,000 reserve)           — crash rescue ONLY │
#    └───────────────────────────────────────────────────────────────────────┘
# ─────────────────────────────────────────────────────────────────────────────
def _buy_tranche(portfolio, ticker, name, tranche_num, close, sma200, rsi, today_str):
    """
    Paper-execute a tranche buy.  Updates portfolio in-place.
    Capital routing:
      T1 → draws from STANDARD_CAPITAL pool (SLOT_BUDGET per entry)
      T2 → draws only from leftover SLOT_BUDGET for this ticker (no vault)
      T3 → draws exclusively from EMERGENCY_VAULT (₹50,000 reserve)
    Returns True if order executed, False if capital constraints prevent it.
    """
    dist = (close - sma200) / sma200 * 100

    # ── Determine alloc_cash and capital source based on tranche ─────────────
    if tranche_num == 1:
        # T1: Standard new entry — full SLOT_BUDGET from STANDARD_CAPITAL
        alloc_cash    = _slot_t1_cash()
        capital_label = f"STANDARD (Slot ₹{SLOT_BUDGET:,.0f})"

    elif tranche_num == 2:
        # T2: Average-down — only spends leftover from THIS slot's budget
        # The vault must NOT be touched. If leftover is 0, abort.
        alloc_cash = _slot_t2_cash(portfolio, ticker)
        if alloc_cash <= 0:
            log(f"⛔ T2 BLOCKED for {name}: Slot budget fully spent by T1. "
                f"Vault is protected — no further standard capital available.")
            return False
        capital_label = f"SLOT LEFTOVER (₹{alloc_cash:,.0f} remaining from ₹{SLOT_BUDGET:,.0f} budget)"

    elif tranche_num == 3:
        # T3: Emergency crash — VAULT DEPLOYMENT ONLY
        alloc_cash = _vault_t3_cash(portfolio)
        if alloc_cash <= 0:
            log(f"🔒 T3 BLOCKED for {name}: Emergency Vault is EXHAUSTED "
                f"(₹0 remaining). Capital protected — no T3 rescue possible.")
            return False
        capital_label = f"EMERGENCY VAULT (₹{alloc_cash:,.0f} from ₹{portfolio.get('vault_balance', 0):,.0f} balance)"

    else:
        log(f"❌ Unknown tranche number {tranche_num} for {name} — skipping.")
        return False

    # ── Cash availability check ───────────────────────────────────────────────
    total_cost_with_comm = _apply_commission(alloc_cash)
    if portfolio["cash"] < total_cost_with_comm:
        log(f"⚠️  Insufficient cash for {name} T{tranche_num} "
            f"(need {fmt_inr(total_cost_with_comm)}, have {fmt_inr(portfolio['cash'])})")
        return False

    # ── Margin-safe share calculation ─────────────────────────────────────────
    # Size off close × 1.02 to absorb a small gap-up at next open
    margin_price = close * 1.02
    shares = int(alloc_cash / margin_price)
    if shares < 1:
        log(f"⚠️  {name} T{tranche_num}: Alloc {fmt_inr(alloc_cash)} too small "
            f"for even 1 share @ {fmt_inr(close)}")
        return False

    actual_cost = shares * close * (1 + COMMISSION)

    # ── Deduct from the correct capital pool ──────────────────────────────────
    portfolio["cash"] -= actual_cost
    if tranche_num == 3:
        # Separately decrement the vault balance so it can be tracked/audited
        portfolio["vault_balance"] = portfolio.get("vault_balance", EMERGENCY_VAULT) - actual_cost
        # Safety floor: vault_balance should never go negative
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
    
    if tranche_num == 3:
        pos["vault_amount_used"] = pos.get("vault_amount_used", 0.0) + actual_cost

    # ── Record trade in history ───────────────────────────────────────────────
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
        "capital_source":  "VAULT" if tranche_num == 3 else "STANDARD",
        "date":            today_str,
        "strategy":        "POOL_B_DIP",
    })

    # ── Log to pool_b_history.json (rich record with trade_id) ───────────────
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
    if tranche_num == 3:
        # Loud, unmissable emergency vault deployment log for GitHub Actions
        vault_remaining = portfolio.get("vault_balance", 0.0)
        log(f"")
        log(f"🚨🚨🚨 EMERGENCY VAULT DEPLOYED for {name} 🚨🚨🚨")
        log(f"   CRASH ALERT: {name} is {dist:+.1f}% below 200-SMA (T3 threshold)")
        log(f"   RSI: {rsi:.1f} | Close: {fmt_inr(close)} | SMA200: {fmt_inr(sma200)}")
        log(f"   Rescue Tranche: {shares} shares × {fmt_inr(close)} = {fmt_inr(actual_cost)}")
        log(f"   Capital Source: {capital_label}")
        log(f"   Vault Remaining After Deploy: {fmt_inr(vault_remaining)}")
        log(f"   New Avg Entry: {fmt_inr(pos['avg_entry'])}")
        log(f"")
    elif tranche_num == 2:
        log(f"📥 AVERAGE DOWN T2 {name} × {shares} sh @ {fmt_inr(close)} | "
            f"SMA: {fmt_inr(sma200)} ({dist:+.1f}%) | RSI: {rsi:.1f} | "
            f"Cost: {fmt_inr(actual_cost)} | {capital_label}")
    else:  # T1
        log(f"📥 NEW ENTRY T1 {name} × {shares} sh @ {fmt_inr(close)} | "
            f"SMA: {fmt_inr(sma200)} ({dist:+.1f}%) | RSI: {rsi:.1f} | "
            f"Cost: {fmt_inr(actual_cost)} | {capital_label}")

    # ── Dummy broker + Telegram (optional integrations) ───────────────────────
    if _ROUTER_OK:
        try:
            route_dummy_order(name, "BUY", shares)
        except Exception:
            pass

    if _NOTIFIER_OK:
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
    _hist_on_sell(
        ticker      = ticker,
        exit_price  = round(close, 2),
        exit_reason = reason,
        exit_date   = today_str,
    )

    emoji = "💚" if pnl >= 0 else "🔴"
    log(f"📤 EXIT {name} × {shares} sh @ {fmt_inr(close)} | "
        f"Avg entry: {fmt_inr(avg_entry)} | P&L: {fmt_inr(pnl)} ({pnl_pct:+.1f}%) | {reason}")

    # Remove position record
    del portfolio["positions"][ticker]

    # Dummy broker + Telegram
    if _ROUTER_OK:
        try:
            route_dummy_order(name, "SELL", shares)
        except Exception:
            pass
            
    if _NOTIFIER_OK:
        try:
            send_telegram_alert(
                f"{emoji} POOL B SELL: {name} @ {fmt_inr(close)} | "
                f"P&L: {pnl_pct:+.1f}% | Reason: {reason}"
            )
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# 9. Exit check for existing positions
# ─────────────────────────────────────────────────────────────────────────────
def process_exits(portfolio, today_str):
    """
    Iterate over all open Pool B positions and check exit conditions:
      1. 28% stop-loss from weighted avg entry price
      2. Stock closes above its own 200-SMA for 2 consecutive days
    Updates portfolio in-place. Returns count of positions exited.
    """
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
        avg_entry = pos["avg_entry"]

        # ── Exit 1: Hard stop-loss ────────────────────────────────────────────
        loss_pct = (close - avg_entry) / avg_entry
        if loss_pct <= -STOP_LOSS_PCT:
            log(f"🛑 STOP-LOSS: {name} | Close: {fmt_inr(close)} | "
                f"Avg entry: {fmt_inr(avg_entry)} | Loss: {loss_pct*100:.1f}%")
            _sell_position(portfolio, ticker, name, close,
                           f"STOP_LOSS {loss_pct*100:.1f}%", today_str)
            exited += 1
            continue

        # ── Exit 2: 2 consecutive days above own 200-SMA (mean reversion) ────
        if close > sma200:
            pos["days_above_sma"] = pos.get("days_above_sma", 0) + 1
        else:
            pos["days_above_sma"] = 0   # reset counter on any close below SMA

        if pos["days_above_sma"] >= EXIT_DAYS_ABOVE:
            log(f"🏁 SMA EXIT: {name} closed above SMA200 for "
                f"{EXIT_DAYS_ABOVE} consecutive days | Close: {fmt_inr(close)} | "
                f"SMA: {fmt_inr(sma200)}")
            _sell_position(portfolio, ticker, name, close, "SMA200_MEAN_REVERSION", today_str)
            exited += 1
            continue

        # ── No exit: just log today's status ─────────────────────────────────
        log(f"  📊 HOLD {name}: {fmt_inr(close)} | SMA: {fmt_inr(sma200)} ({dist:+.1f}%) | "
            f"RSI: {rsi:.1f} | Days above SMA: {pos['days_above_sma']} | "
            f"P&L est: {loss_pct*100:+.1f}%")

    return exited


# ─────────────────────────────────────────────────────────────────────────────
# 10. Entry scan — look for new DCA signals across the universe
# ─────────────────────────────────────────────────────────────────────────────
def process_entries(portfolio, universe, today_str):
    """
    Scan all tickers in the universe for tranche entry signals.
    Pass 1: Collect prospective signals.
    Pass 2: Filter via Gemini LLM risk node.
    Pass 3: Execute approved trades.
    """
    prospective_buys = []

    for ticker, name in universe:
        df = get_stock_df(ticker)
        if df is None:
            continue

        result = get_indicators(df)
        if result is None:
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

        if needs_t1 or needs_t2 or needs_t3:
            prospective_buys.append({
                "ticker": ticker,
                "name": name,
                "close": close,
                "sma200": sma200,
                "rsi": rsi,
                "triggered": triggered
            })

    if not prospective_buys:
        return 0, 0, 0

    # ── Hook: Gemini LLM Risk Filter ──────────────────────────────────────────
    try:
        from gemini_risk_filter import filter_candidates
        candidates = [p["ticker"] for p in prospective_buys]
        approved_tickers = filter_candidates(candidates)
        prospective_buys = [p for p in prospective_buys if p["ticker"] in approved_tickers]
    except Exception as e:
        log(f"⚠️  Gemini Risk Filter failed: {e}. Executing without filter.")

    # ── Execute Approved Trades (Emergency Vault Capital Routing) ────────────
    new_t1 = new_t2 = new_t3 = 0
    for p in prospective_buys:
        ticker   = p["ticker"]
        name     = p["name"]
        close    = p["close"]
        sma200   = p["sma200"]
        rsi      = p["rsi"]
        triggered = p["triggered"]

        pos    = portfolio["positions"].get(ticker)
        n_open = sum(1 for po in portfolio["positions"].values() if po.get("total_shares", 0) > 0)

        # ── Tranche 1: New Entry — requires a free slot + STANDARD_CAPITAL ────
        # Gate: stock must NOT already have a T1, AND there must be a free slot
        if 1 in triggered and not (pos and pos.get("t1")):
            # ── Sentiment Engine veto (ONLY for T1 new entries, not T2/T3 avg-downs) ──
            vetoed, veto_reason = _sentiment_veto(name)
            if vetoed:
                log(f"  🚫 T1 SENTIMENT VETO for {name}: {veto_reason}")
            elif n_open < MAX_POSITIONS:
                # Verify the standard pool has enough cash for a full SLOT_BUDGET
                required = _apply_commission(_slot_t1_cash())
                if portfolio["cash"] - portfolio.get("vault_balance", 0.0) >= required:
                    if _buy_tranche(portfolio, ticker, name, 1, close, sma200, rsi, today_str):
                        new_t1 += 1
                        pos    = portfolio["positions"].get(ticker)
                        n_open = sum(
                            1 for po in portfolio["positions"].values()
                            if po.get("total_shares", 0) > 0
                        )
                else:
                    log(f"  ⛔ T1 BLOCKED for {name}: No standard capital remaining. "
                        f"Vault is ring-fenced and cannot be used for new entries.")
            else:
                log(f"  ⛔ T1 BLOCKED for {name}: All {MAX_POSITIONS} slots occupied.")

        # ── Tranche 2: Average Down — only uses leftover slot budget (no vault) ─
        # Gate: T1 must already be filled; T2 not yet filled; leftover budget > 0
        if 2 in triggered and pos and pos.get("t1") and not pos.get("t2"):
            leftover = _slot_t2_cash(portfolio, ticker)
            if leftover > 0:
                if _buy_tranche(portfolio, ticker, name, 2, close, sma200, rsi, today_str):
                    new_t2 += 1
                    pos = portfolio["positions"].get(ticker)
            else:
                log(f"  ⛔ T2 BLOCKED for {name}: Slot budget fully consumed by T1. "
                    f"Vault is protected — T2 skipped.")

        # ── Tranche 3: Emergency Rescue — VAULT CAPITAL ONLY ──────────────────
        # Gate: T2 must already be filled; T3 not yet filled; vault must have balance
        # This is deliberately the most guarded gate in the system.
        if 3 in triggered and pos and pos.get("t2") and not pos.get("t3"):
            vault_available = portfolio.get("vault_balance", 0.0)
            if vault_available > 0:
                log(f"  🔓 VAULT UNLOCK authorised for {name} "
                    f"(T3 threshold hit | Vault: {fmt_inr(vault_available)} available)")
                if _buy_tranche(portfolio, ticker, name, 3, close, sma200, rsi, today_str):
                    new_t3 += 1
            else:
                log(f"  🔒 T3 BLOCKED for {name}: Emergency Vault is EXHAUSTED. "
                    f"No rescue capital available — position held as-is.")

    return new_t1, new_t2, new_t3


# ─────────────────────────────────────────────────────────────────────────────
# 11. Export dip_buyer_status.json  (for the Streamlit dashboard)
# ─────────────────────────────────────────────────────────────────────────────
def export_status(portfolio, is_bear, nifty_close, nifty_sma, nifty_gap, today_str):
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
    mtm_value = 0.0
    positions_data = []

    for ticker, pos in portfolio["positions"].items():
        name = pos.get("name", ticker.replace(".NS", ""))
        if pos.get("total_shares", 0) <= 0:
            continue

        # Fetch latest price for mark-to-market
        current_price = get_live_price(ticker) or pos.get("avg_entry", 0.0)
        avg_entry     = pos.get("avg_entry", current_price)
        shares        = pos.get("total_shares", 0)
        mtm_value    += current_price * shares

        # Recompute SMA + RSI from stored data if available
        df = get_stock_df(ticker)
        if df is not None and get_indicators(df):
            _, sma200, rsi, dist = get_indicators(df)
        else:
            sma200 = avg_entry  # fallback
            rsi    = 50.0
            dist   = 0.0

        sl_price  = avg_entry * (1 - STOP_LOSS_PCT)
        dist_sl   = round((current_price - sl_price) / sl_price * 100, 2)

        positions_data.append({
            "symbol":              name,
            "ticker":              ticker,
            "avg_entry":           round(avg_entry, 2),
            "current_price":       round(current_price, 2),
            "total_shares":        shares,
            "dist_to_sma200_pct":  round(dist, 2),
            "rsi":                 round(rsi, 2),
            "dist_sl_pct":         dist_sl,
            "t1":                  pos.get("t1", False),
            "t2":                  pos.get("t2", False),
            "t3":                  pos.get("t3", False),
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
                "T1":                False,
                "T2":                False,
                "T3":                False,
            })

    # ── Realised P&L stats ────────────────────────────────────────────────────
    sells = [t for t in portfolio.get("trade_history", []) if t.get("action") == "SELL"]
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
        "positions":         positions_data,       # list — used by dashboard Section 3
        "slots":             dashboard_slots,       # 8-slot grid
    }

    tmp = STATUS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    os.replace(tmp, STATUS_FILE)

    log(f"✅ Status exported → {STATUS_FILE} | "
        f"Equity: {fmt_inr(current_equity)} | Open: {len(positions_data)}/{MAX_POSITIONS}")


# ─────────────────────────────────────────────────────────────────────────────
# 12. Main Scanner Loop
# ─────────────────────────────────────────────────────────────────────────────
def run_scan():
    """
    Full Pool B scan pipeline.  Run this daily at 15:20 (3:20 PM IST) to capture the closing candle.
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
    print("=" * 70)

    # ── Step 1: Load portfolio state ─────────────────────────────────────────
    portfolio = load_portfolio()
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
        save_portfolio(portfolio)
        export_status(portfolio, is_bear, nifty_close, nifty_sma, nifty_gap, today_str)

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
        save_portfolio(portfolio)
        export_status(portfolio, is_bear, nifty_close, nifty_sma, nifty_gap, today_str)
        return
    log(f"Universe: {len(universe)} stocks loaded (NIFTY 200 target)")

    # ── Step 4c: Entry scan ───────────────────────────────────────────────────
    print(f"\n🔎 Scanning {len(universe)} stocks for entry signals...")
    old_cash = portfolio["cash"]
    new_t1, new_t2, new_t3 = process_entries(portfolio, universe, today_str)
    cash_deployed = old_cash - portfolio["cash"]
    total_new = new_t1 + new_t2 + new_t3

    log(f"Entry scan complete: T1={new_t1}  T2={new_t2}  T3={new_t3} | "
        f"Cash deployed: {fmt_inr(cash_deployed)}")

    # ── Step 5: Update portfolio state ───────────────────────────────────────
    portfolio["last_scan"]  = today_str
    portfolio["scan_count"] = portfolio.get("scan_count", 0) + 1
    save_portfolio(portfolio)
    log(f"Portfolio saved → {TRADES_FILE}")

    # ── Step 6: Export dashboard status ──────────────────────────────────────
    print("\n📊 Exporting dashboard status...")
    export_status(portfolio, is_bear, nifty_close, nifty_sma, nifty_gap, today_str)

    # ── Step 7: Summary ───────────────────────────────────────────────────────
    open_count = _count_open_positions(portfolio)
    sells      = [t for t in portfolio["trade_history"] if t.get("action") == "SELL"]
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
    if _NOTIFIER_OK and (n_exited > 0 or total_new > 0):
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
    Runs Mon-Fri at 15:20 (3:20 PM) to capture the daily close actively.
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
        "/st",  "15:20",
        "/sd",  datetime.now().strftime("%d/%m/%Y"),
        "/f",               # force-overwrite if task already exists
        "/rl",  "HIGHEST",  # run with highest privileges
    ]

    print(f"\n📅 Registering Windows Scheduled Task...")
    print(f"   Task name : {task_name}")
    print(f"   Script    : {script_path}")
    print(f"   Python    : {python_exe}")
    print(f"   Schedule  : Mon-Fri at 15:20 (3:20 PM IST)")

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
    args = parser.parse_args()

    if args.schedule:
        # Register the scheduled task then exit
        register_scheduler()
    else:
        if args.dry_run:
            print("⚠️  DRY-RUN MODE: no writes to dip_buyer_trades.json")
            # Monkey-patch save to make it read-only
            save_portfolio = lambda p: None  # noqa: E731

        run_scan()
