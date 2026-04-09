"""
bear_dip_buyer.py
─────────────────────────────────────────────────────────────────────
Bear Market Dip Buyer — Staged Entry (DCA) into 35 Elite NSE Stocks

STRATEGY:
  During a BEAR market (NIFTY < 200-SMA), accumulate fundamentally elite
  stocks using a 3-tranche DCA system when prices drop severely below
  the 200-day SMA, confirmed by RSI oversold readings.

UNIVERSE:
  35 "Iron Gate" stocks from approved_universe.json (passed strict
  fundamental filter: Pledge <5%, Debt <0.5, ROCE >15%, PEG <1.5, CFO >0)

ENTRY — 3 Tranches per stock:
  Test A (SMA Distance Only):
    T1: Price ≤ SMA200 × 0.90  (-10%)
    T2: Price ≤ SMA200 × 0.82  (-18%)
    T3: Price ≤ SMA200 × 0.75  (-25%)

  Test B (RSI Cascade Only):
    T1: RSI(14) < 40
    T2: RSI(14) < 35
    T3: RSI(14) < 30

  Test C (Combined — RECOMMENDED):
     T1: Price ≤ SMA200 × 0.90  AND  RSI < 40
     T2: Price ≤ SMA200 × 0.82  AND  RSI < 35 (already T2 by price)
     T3: Price ≤ SMA200 × 0.75  AND  RSI < 30 (already T3 by price)

EXIT (any one of):
  1. Price crosses ABOVE its own 200-SMA  (mean reversion)
  2. 20% stop-loss from average entry price (hard stop)
  3. NIFTY closes ABOVE its 200-SMA  (regime handoff to momentum engine)

POSITION SIZING:
  Max 5 stocks simultaneously. 20% of equity per stock.
  Split into 3 tranches: T1=33%, T2=33%, T3=34% of that 20%.

NEWS VETO (using news_filter.py — cache-first, no live API burn):
  - Sector veto: is_sector_vetoed(sector) → skip all tranches
  - Stock veto: stock name in HIGH-confidence NEGATIVE headline → skip

WALK-FORWARD TEST (fresh ₹5L capital each period):
  Period 1: 2015-01-01 → 2018-12-31
  Period 2: 2019-01-01 → 2021-12-31
  Period 3: 2022-01-01 → 2024-01-01
  Warmup:   2013-12-01 (for SMA-200 calculation)

Built by: Jenil (IITRAM) — Quant Sniper Dynamic v8
Engine  : backtrader + yfinance + matplotlib
"""

import backtrader as bt
import yfinance as yf
import pandas as pd
import numpy as np
import datetime
import json
import os
import sys
import io
try:
    from execution_router import route_dummy_order
    _ROUTER_AVAILABLE = True
except ImportError:
    _ROUTER_AVAILABLE = False
    def route_dummy_order(*a, **kw): pass   # silent no-op fallback

# ─────────────────────────────────────────────────────────────
# 0.  Paths & Constants
# ─────────────────────────────────────────────────────────────
SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR    = os.path.join(SCRIPT_DIR, "data_cache")
UNIVERSE_FILE = os.path.join(SCRIPT_DIR, "approved_universe.json")
RESULTS_FILE  = os.path.join(SCRIPT_DIR, "bear_dip_buyer_v4_summary.txt")
SENTIMENT_FILE = os.path.join(SCRIPT_DIR, "news_sentiment.json")

CAPITAL    = 5_00_000.0   # ₹5,00,000 fresh per period
COMMISSION = 0.0035       # 0.35% round-trip (slippage included)
BENCHMARK  = "^NSEI"
RISK_FREE  = 0.07         # 7% annual risk-free rate for Sharpe

PERIODS = [
    ("2015-01-01", "2018-12-31", "Period 1 (2015–18)"),
    ("2019-01-01", "2021-12-31", "Period 2 (2019–21)"),
    ("2022-01-01", "2024-01-01", "Period 3 (2022–24)"),
]
GLOBAL_WARMUP = "2013-12-01"
GLOBAL_END    = "2024-01-01"

MAX_POSITIONS  = 8        # Max concurrent holdings
ALLOC_PER_STOCK = 0.125   # 12.5% of portfolio equity per stock (8 × 12.5% = 100%)
STOP_LOSS_PCT   = 0.28   # 28% hard stop from average entry price

# Tranche fractions (must sum to 1.0)
T1_FRAC = 0.33
T2_FRAC = 0.33
T3_FRAC = 0.34

# Test A / C — SMA distance thresholds
# AUDIT FIX: Loosened from -15/-25/-35% (near-zero trades outside black swans)
# to -10/-18/-25%. The in_bear() NIFTY filter already blocks bull-market entries,
# making it safe to buy shallower dips during confirmed bear regimes.
SMA_T1 = 0.90   # 10% below SMA200
SMA_T2 = 0.82   # 18% below SMA200
SMA_T3 = 0.75   # 25% below SMA200

# Test B / C — RSI thresholds per tranche
RSI_T1 = 100 # Bypassed
RSI_T2 = 40
RSI_T3 = 35

# ─────────────────────────────────────────────────────────────
# 0b.  Pool B Status File (for Streamlit Dashboard)
# ─────────────────────────────────────────────────────────────
DIP_BUYER_STATUS_FILE = os.path.join(SCRIPT_DIR, "dip_buyer_status.json")
DIP_BUYER_TRADES_FILE = os.path.join(SCRIPT_DIR, "dip_buyer_trades.json")

def export_dip_buyer_status():
    """
    Reads the live Pool B portfolio from dip_buyer_trades.json,
    fetches current price / 200-SMA / RSI-14 via yfinance for each
    open position, and writes dip_buyer_status.json for the dashboard.

    Called automatically at the end of every live scan run.
    Safe to run when no positions are open — produces 8 empty slots.
    """
    # ── Load open positions from trade journal ────────────────
    if os.path.exists(DIP_BUYER_TRADES_FILE):
        try:
            with open(DIP_BUYER_TRADES_FILE, "r", encoding="utf-8") as f:
                trade_journal = json.load(f)
            # Expected schema: {"positions": {"RELIANCE.NS": {"avg_entry": ..., "total_shares": ...}, ...},
            #                   "current_equity": ..., "last_scan": "YYYY-MM-DD"}
            open_pos = trade_journal.get("positions", {})
            current_equity = trade_journal.get("current_equity", CAPITAL)
            last_scan      = trade_journal.get("last_scan", "N/A")
        except Exception:
            open_pos, current_equity, last_scan = {}, CAPITAL, "N/A"
    else:
        open_pos, current_equity, last_scan = {}, CAPITAL, "N/A"

    # ── Fetch live market data for each open position ─────────
    positions_data = []
    for ticker, pos in open_pos.items():
        try:
            raw = yf.download(ticker, period="250d", progress=False, auto_adjust=True)
            if isinstance(raw.columns, pd.MultiIndex):
                try:
                    raw.columns = raw.columns.droplevel("Ticker")
                except KeyError:
                    raw.columns = raw.columns.droplevel(-1)
            raw.dropna(inplace=True)
            if len(raw) < 15:
                continue

            close_series  = raw["Close"]
            current_price = float(close_series.iloc[-1])
            sma200        = float(close_series.rolling(200).mean().iloc[-1]) if len(raw) >= 200 else float(close_series.mean())

            # RSI-14 (Wilder)
            delta      = close_series.diff()
            gain       = delta.clip(lower=0).ewm(com=13, adjust=False).mean()
            loss       = (-delta.clip(upper=0)).ewm(com=13, adjust=False).mean()
            rs         = gain / loss.replace(0, float('nan'))
            rsi        = float((100 - 100 / (1 + rs)).iloc[-1])

            avg_entry  = float(pos.get("avg_entry", current_price))
            dist_sma   = round((current_price - sma200) / sma200 * 100, 2)
            sl_price   = avg_entry * (1 - STOP_LOSS_PCT)
            dist_sl    = round((current_price - sl_price) / max(sl_price, 0.01) * 100, 2)

            positions_data.append({
                "symbol":           ticker.replace(".NS", "").replace(".BO", ""),
                "avg_entry":        round(avg_entry, 2),
                "current_price":    round(current_price, 2),
                "dist_to_sma200_pct": dist_sma,
                "rsi":              round(rsi, 2),
                "dist_sl_pct":      dist_sl,
                "total_shares":     pos.get("total_shares", 0),
            })
        except Exception as e:
            print(f"  ⚠️  Could not fetch live data for {ticker}: {e}")
            continue

    # ── Build 8-slot payload ──────────────────────────────────
    dashboard_slots = []
    for slot in range(1, MAX_POSITIONS + 1):
        idx = slot - 1
        if idx < len(positions_data):
            p = positions_data[idx]
            dashboard_slots.append({
                "Slot":             slot,
                "Symbol":           p["symbol"],
                "Entry \u20b9":         p["avg_entry"],
                "Current \u20b9":       p["current_price"],
                "Dist to 200-SMA":  p["dist_to_sma200_pct"],
                "RSI":              p["rsi"],
                "Dist to SL (28%)": p["dist_sl_pct"],
            })
        else:
            dashboard_slots.append({
                "Slot":             slot,
                "Symbol":           "\u2014 empty \u2014",
                "Entry \u20b9":         None,
                "Current \u20b9":       None,
                "Dist to 200-SMA":  None,
                "RSI":              None,
                "Dist to SL (28%)": None,
            })

    # ── Write dashboard JSON ──────────────────────────────────
    payload = {
        "current_equity": round(current_equity, 2),
        "last_scan":       last_scan,
        "positions":       positions_data,  # raw list for dashboard's loader
        "slots":           dashboard_slots,  # pre-formatted 8-slot grid
    }
    with open(DIP_BUYER_STATUS_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"\n\u2705 Dashboard status exported \u2192 {DIP_BUYER_STATUS_FILE}")
    print(f"   Open slots: {len(positions_data)}/{MAX_POSITIONS} | "
          f"Equity: \u20b9{current_equity:,.0f}")

    # ── Route open positions to dummy broker log ──────────────
    # Logs a BUY record for every position currently active in Pool B
    # so dummy_broker_logs.json has a full mirror of the open book.
    if _ROUTER_AVAILABLE and positions_data:
        for p in positions_data:
            route_dummy_order(
                symbol   = p["symbol"],
                action   = "BUY",
                quantity = int(p.get("total_shares", 0)),
            )
        print(f"  \U0001f9fe [DUMMY BROKER] Logged {len(positions_data)} Pool B position(s)")


def fmt_inr(number):
    if pd.isna(number) or number is None:
        return "₹0.00"
    neg = number < 0
    number = abs(number)
    s, *d = str(f"{number:.2f}").partition(".")
    r = ",".join(
        [s[x-2:x] for x in range(-3, -len(s), -2)][::-1] + [s[-3:]]
    ) if len(s) > 3 else s
    return f"{'-' if neg else ''}₹{r}{d[0]}{d[1][:2]}"


# ─────────────────────────────────────────────────────────────
# 2.  Tee-printer — writes to console + string buffer
# ─────────────────────────────────────────────────────────────
class TeeWriter:
    def __init__(self):
        self.buffer  = io.StringIO()
        self.console = sys.stdout

    def write(self, text):
        self.console.write(text)
        self.buffer.write(text)

    def flush(self):
        self.console.flush()

    def get_text(self):
        return self.buffer.getvalue()


# ─────────────────────────────────────────────────────────────
# 3.  Universe Loader + Sector Map
# ─────────────────────────────────────────────────────────────
from sector_map import SECTOR_MAP

def load_universe():
    """Load the 35 Iron Gate stocks strictly from approved_universe.json.
    Returns list of (yahoo_ticker, short_name) tuples.
    """
    if not os.path.exists(UNIVERSE_FILE):
        raise FileNotFoundError(f"{UNIVERSE_FILE} missing! Please run fundamental_filter.py")
        
    with open(UNIVERSE_FILE, "r") as f:
        names = json.load(f)

    universe = []
    # NIFTY_200_STOCKS typically passes here, but we enforce the Iron Gate json instead
    for name in names:
        # Fallback dictionary for basic mappings if not strictly mapped in the json
        ticker = f"{name}.NS" if not name.endswith(".NS") else name
        universe.append((ticker, name))
    return universe[:35]  # Fallback strict cap to 35 if JSON is unrefined



# ─────────────────────────────────────────────────────────────
# 4.  News Veto Helpers (cache-only — no live API calls during backtest)
# ─────────────────────────────────────────────────────────────
def load_news_sentiment_cache():
    """Load the pre-classified news sentiment results from local cache.
    Returns list of result dicts. Falls back to [] if cache missing.
    Never calls Gemini API — this is cache-only to protect API limits.
    """
    if not os.path.exists(SENTIMENT_FILE):
        return []
    try:
        with open(SENTIMENT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("results", [])
    except Exception:
        return []


def build_veto_sets(sentiment_results):
    """Pre-compute:
      - vetoed_sectors: set of sector names vetoed (3+ HIGH NEG headlines)
      - vetoed_stocks:  set of short stock names mentioned in HIGH NEG headlines
    Returns (vetoed_sectors: set, vetoed_stocks: set)
    """
    from collections import defaultdict
    sector_neg_count = defaultdict(int)
    vetoed_stocks    = set()

    for r in sentiment_results:
        if r.get("sentiment") == "NEGATIVE" and r.get("confidence") == "HIGH":
            # Sector-level count
            sector = r.get("sector", "OTHER").upper()
            sector_neg_count[sector] += 1
            # Check if any known stock name appears in the headline text
            headline_upper = r.get("headline", "").upper()
            for name in SECTOR_MAP.keys():
                if name in headline_upper:
                    vetoed_stocks.add(name)

    # Sectors with ≥3 HIGH-confidence NEGATIVE headlines are vetoed
    vetoed_sectors = {s for s, c in sector_neg_count.items() if c >= 3}
    return vetoed_sectors, vetoed_stocks


# ─────────────────────────────────────────────────────────────
# 5.  Data Loader (cache-first, yfinance fallback)
# ─────────────────────────────────────────────────────────────
def get_data(ticker, start, end):
    """Try data_cache/{BASE}.csv first, then yfinance download."""
    # Strip exchange suffix to find cache file
    base = ticker.replace(".NS", "").replace(".BO", "")
    # Handle special BO tickers like 532714
    cache_file = os.path.join(CACHE_DIR, f"{base}.csv")

    if os.path.exists(cache_file):
        try:
            df = pd.read_csv(cache_file, index_col=0, parse_dates=True)
            needed = {"Open", "High", "Low", "Close", "Volume"}
            if needed.issubset(set(df.columns)):
                df = df[list(needed)]
                df.dropna(inplace=True)
                if df.index.tz is not None:
                    df.index = df.index.tz_localize(None)
                df = df.loc[start:end]
                if len(df) > 250:
                    return df
        except Exception:
            pass  # Fall through to yfinance

    # Fallback: download from yfinance
    df = yf.download(ticker, start=start, end=end, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except KeyError:
            df.columns = df.columns.droplevel(-1)
    df.dropna(inplace=True)
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    return df


# ─────────────────────────────────────────────────────────────
# 6.  Bear Dip Buyer Strategy
# ─────────────────────────────────────────────────────────────
class BearDipBuyer(bt.Strategy):
    """
    3-Tranche DCA Dip Buyer for the 35 Iron Gate NSE stocks.

    Designed to activate during BEAR regime (NIFTY < 200-SMA).
    Exits all positions and hands off to momentum engine when
    NIFTY crosses back above its 200-SMA (regime restored).

    params.test_mode:
        'A' — Only 200-SMA distance triggers tranches
        'B' — Only RSI cascade triggers tranches
        'C' — Both conditions required (recommended)
    """
    params = dict(
        start_date   = "2015-01-01",
        test_mode    = "C",            # 'A', 'B', or 'C'
        nifty_sma_p  = 200,
        rsi_period   = 14,
        sma_period   = 200,
        max_pos      = MAX_POSITIONS,
        alloc_pct    = ALLOC_PER_STOCK,
        stop_loss    = STOP_LOSS_PCT,
        # Vetoed sets (injected before run)
        vetoed_sectors = None,
        vetoed_stocks  = None,
    )

    # The NIFTY data feed is always the LAST feed added
    # (set dynamically by the harness)
    NIFTY_IDX = 0

    def __init__(self):
        self.start_dt = datetime.datetime.strptime(
            self.p.start_date, "%Y-%m-%d"
        ).date()

        # NIFTY regime indicator
        nifty_feed = self.datas[self.NIFTY_IDX]
        self.nifty_sma200 = bt.indicators.SMA(
            nifty_feed.close, period=self.p.nifty_sma_p
        )

        # Per-stock indicators
        self.sma200  = {}
        self.rsi     = {}
        for i in range(self.NIFTY_IDX):    # all feeds except NIFTY
            d = self.datas[i]
            self.sma200[i] = bt.indicators.SMA(d.close, period=self.p.sma_period)
            self.rsi[i]    = bt.indicators.RSI(d.close, period=self.p.rsi_period)

        # Per-stock tranche state: which tranches have been bought
        # {data_idx: {'t1': bool, 't2': bool, 't3': bool,
        #             'shares_t1': int, 'shares_t2': int, 'shares_t3': int,
        #             'avg_entry': float, 'days_above_sma': int}}
        self.tranche_state = {i: {
            't1': False, 't2': False, 't3': False,
            'shares_t1': 0, 'shares_t2': 0, 'shares_t3': 0,
            'avg_entry': 0.0,
            'days_above_sma': 0,
        } for i in range(self.NIFTY_IDX)}

        # Trade counters
        self.total_trades   = 0
        self.winning_trades = 0
        self.t1_triggers    = 0
        self.t2_triggers    = 0
        self.t3_triggers    = 0
        self.entry_dates    = {}   # {data_idx: first_entry_date}
        self.hold_days_list = []   # collects holding days for avg calc
        self.news_vetoed    = 0    # count news-based skips
        self.pending_orders = []

    # ── Helpers ───────────────────────────────────────────────
    def log(self, txt, dt=None):
        dt = dt or self.datas[0].datetime.date(0)
        print(f"    [{dt}] {txt}")

    def in_bull(self):
        nifty = self.datas[self.NIFTY_IDX]
        return nifty.close[0] > self.nifty_sma200[0]

    def in_bear(self):
        nifty = self.datas[self.NIFTY_IDX]
        return nifty.close[0] < self.nifty_sma200[0]

    def count_positions(self):
        """Return number of stocks with ANY open position."""
        count = 0
        for i in range(self.NIFTY_IDX):
            pos = self.getposition(self.datas[i])
            if pos.size > 0:
                count += 1
        return count

    def get_stock_name(self, idx):
        return self.datas[idx]._name

    def get_sector(self, idx):
        return SECTOR_MAP.get(self.get_stock_name(idx), "OTHER")

    def is_news_vetoed(self, idx):
        """Check news veto using pre-computed sets (no API calls)."""
        v_sectors = self.p.vetoed_sectors or set()
        v_stocks  = self.p.vetoed_stocks  or set()
        sector = self.get_sector(idx)
        name   = self.get_stock_name(idx)
        if sector in v_sectors:
            return True, f"sector={sector}"
        if name in v_stocks:
            return True, f"stock={name} in negative headline"
        return False, ""

    def _tranche_conditions(self, idx, tranche_num):
        """Return True if entry conditions for the given tranche
        are met according to the current test mode (A/B/C).
        """
        price   = self.datas[idx].close[0]
        sma     = self.sma200[idx][0]
        rsi_val = self.rsi[idx][0]

        if pd.isna(price) or pd.isna(sma) or sma <= 0:
            return False
        if pd.isna(rsi_val):
            return False

        if tranche_num == 1:
            cond_price = price <= sma * SMA_T1
            cond_rsi   = True  # Removed RSI condition for T1
        elif tranche_num == 2:
            cond_price = price <= sma * SMA_T2
            cond_rsi   = rsi_val < RSI_T2
        else:  # 3
            cond_price = price <= sma * SMA_T3
            cond_rsi   = rsi_val < RSI_T3

        mode = self.p.test_mode
        if mode == "A":
            return cond_price
        elif mode == "B":
            return cond_rsi
        else:  # "C"
            return cond_price and cond_rsi

    def _buy_tranche(self, idx, tranche_num):
        """Calculate and place the buy order for the given tranche.
        Allocation = p.alloc_pct × total_equity × tranche_frac.
        """
        equity     = self.broker.getvalue()
        price_now  = self.datas[idx].close[0]
        if price_now <= 0:
            return

        if tranche_num == 1:
            frac = T1_FRAC
        elif tranche_num == 2:
            frac = T2_FRAC
        else:
            frac = T3_FRAC

        alloc_cash = equity * self.p.alloc_pct * frac
        
        # HARD CAPITAL CHECK: Ensure deploying this cash won't push us over 95% total allocation
        if (self.broker.getvalue() - self.broker.getcash() + alloc_cash) > (self.broker.getvalue() * 0.95):
            self.log(f"⚠️ CAP EXCEEDED: Cannot buy T{tranche_num} {self.get_stock_name(idx)} - 95% portfolio limit reached.")
            return

        # AUDIT FIX: 2% margin safety buffer for AMO gap-up protection.
        # We size at Close[0] but execution happens at Open[1]. A 5% overnight
        # gap-up would mean insufficient margin → Zerodha order rejection.
        # Padding price by 2% guarantees margin availability in live trading.
        margin_safe_price = price_now * 1.02
        shares     = int(alloc_cash / margin_safe_price)
        if shares < 1:
            return

        name = self.get_stock_name(idx)
        o = self.buy(data=self.datas[idx], size=shares)
        if o:
            self.pending_orders.append(o)
            st = self.tranche_state[idx]
            if tranche_num == 1:
                st['t1'] = True; st['shares_t1'] = shares
                self.t1_triggers += 1
                if idx not in self.entry_dates:
                    self.entry_dates[idx] = self.datas[0].datetime.date(0)
            elif tranche_num == 2:
                st['t2'] = True; st['shares_t2'] = shares
                self.t2_triggers += 1
            else:
                st['t3'] = True; st['shares_t3'] = shares
                self.t3_triggers += 1
            self.log(f"📥 T{tranche_num} BUY  {name} × {shares} @ {fmt_inr(price_now)}")
            
            try:
                from notifier import send_telegram_alert
                sma_val = self.sma200[idx][0]
                dist = (price_now - sma_val) / sma_val * 100
                send_telegram_alert(f"📉 POOL B ACCUMULATION: BUY {name} @ {fmt_inr(price_now)} | Dist to 200-SMA: {dist:+.0f}%")
            except Exception as e:
                print(f"    [!] Telegram alert failed: {e}")

    def _exit_position(self, idx, reason):
        """Close all tranches for stock idx and record trade result."""
        pos = self.getposition(self.datas[idx])
        if pos.size <= 0:
            return

        name = self.get_stock_name(idx)
        entry_val = pos.price   # backtrader's avg entry price
        exit_price = self.datas[idx].close[0]
        pnl_pct    = (exit_price - entry_val) / entry_val * 100

        o = self.close(data=self.datas[idx])
        if o:
            self.pending_orders.append(o)

        if pnl_pct > 0:
            self.winning_trades += 1
        self.total_trades += 1

        # Record holding days
        if idx in self.entry_dates:
            hold = (self.datas[0].datetime.date(0) - self.entry_dates[idx]).days
            self.hold_days_list.append(hold)
            del self.entry_dates[idx]

        # Reset tranche state
        self.tranche_state[idx] = {
            't1': False, 't2': False, 't3': False,
            'shares_t1': 0, 'shares_t2': 0, 'shares_t3': 0,
            'avg_entry': 0.0,
            'days_above_sma': 0,
        }
        self.log(f"📤 EXIT {name} | {reason} | P&L: {pnl_pct:+.1f}%")
        
        try:
            from notifier import send_telegram_alert
            send_telegram_alert(f"📤 POOL B STOP/EXIT: SELL {name} @ {fmt_inr(exit_price)} | P&L: {pnl_pct:+.1f}% | Reason: {reason}")
        except Exception:
            pass

    # ── Core Logic ────────────────────────────────────────────
    def next(self):
        dt = self.datas[0].datetime.date(0)
        if dt < self.start_dt:
            return

        # ── Independent Pool B Active ──────────────────────────
        for i in range(self.NIFTY_IDX):
            d   = self.datas[i]
            pos = self.getposition(d)
            st  = self.tranche_state[i]

            price   = d.close[0]
            sma_val = self.sma200[i][0]

            if pd.isna(price) or pd.isna(sma_val) or sma_val <= 0:
                continue

            # Track days above 200-SMA
            if price > sma_val:
                st['days_above_sma'] += 1
            else:
                st['days_above_sma'] = 0

            # ── EXIT CHECKS (run even if no position) ─────────
            if pos.size > 0:
                avg_entry = pos.price
                loss_pct  = (price - avg_entry) / avg_entry

                # 1. 20% Stop-Loss
                if loss_pct <= -self.p.stop_loss:
                    self._exit_position(i, f"STOP LOSS {loss_pct*100:.1f}%")
                    continue

                # 2. 2 Consecutive days above own 200-SMA
                if st['days_above_sma'] >= 2:
                    self._exit_position(i, "SMA200 double close-above")
                    continue

            # ── ENTRY CHECKS ──────────────────────────────────
            # Only enter if strategy is in BEAR regime and stock is below its 200-SMA
            if not self.in_bear() or price >= sma_val:
                continue

            # Check position count limit (only for T1 — new position)
            n_open = self.count_positions()

            # ── News Veto (cache-only check) ──────────────────
            vetoed, veto_reason = self.is_news_vetoed(i)
            if vetoed:
                # Only print once per stock per day (suppress noise)
                continue

            # ── Tranche 3 ─────────────────────────────────────
            if not st['t3'] and st['t2'] and self._tranche_conditions(i, 3):
                self._buy_tranche(i, 3)
                continue  # Don't double-trigger

            # ── Tranche 2 ─────────────────────────────────────
            if not st['t2'] and st['t1'] and self._tranche_conditions(i, 2):
                self._buy_tranche(i, 2)
                continue

            # ── Tranche 1 — only if room for a new stock ──────
            if not st['t1'] and n_open < self.p.max_pos:
                if self._tranche_conditions(i, 1):
                    self._buy_tranche(i, 1)

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return
        if order.status == order.Completed:
            action = "BUY " if order.isbuy() else "SELL"
            self.log(
                f"  ✅ {action} FILLED: {order.data._name} "
                f"× {int(order.executed.size)} "
                f"@ {fmt_inr(order.executed.price)}"
            )
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            pass   # Suppress noise
        try:
            self.pending_orders.remove(order)
        except ValueError:
            pass

    def stop(self):
        """Force-close any still-open positions at end of period."""
        for i in range(self.NIFTY_IDX):
            pos = self.getposition(self.datas[i])
            if pos.size > 0:
                self._exit_position(i, "PERIOD END")


# ─────────────────────────────────────────────────────────────
# 7.  Walk-Forward Harness
# ─────────────────────────────────────────────────────────────
def run_single(
    test_mode, p_start, p_end, p_label,
    universe, nifty_df_full, all_dfs,
    vetoed_sectors, vetoed_stocks
):
    """Run one backtest cell: one test mode × one walk-forward period.
    Returns a dict of metrics.
    """
    p_start_dt  = pd.to_datetime(p_start)
    p_end_dt    = pd.to_datetime(p_end)
    warmup_dt   = p_start_dt - pd.Timedelta(days=420)  # ~14 months

    # Slice data to [warmup → period_end]
    nifty_sub = nifty_df_full.loc[warmup_dt:p_end_dt]

    sub_dfs = {}
    for ticker, name in universe:
        if ticker in all_dfs:
            sub = all_dfs[ticker].loc[warmup_dt:p_end_dt].dropna()
            # Need at least 250 bars for SMA(200) + warmup margin
            if len(sub) > 250:
                sub_dfs[ticker] = sub

    # NIFTY benchmark return for this period
    nifty_slice = nifty_df_full.loc[p_start_dt:]
    if not nifty_slice.empty:
        n_start = float(nifty_slice.iloc[0]["Close"])
        n_end   = float(nifty_df_full.loc[:p_end_dt].iloc[-1]["Close"])
        nifty_ret = (n_end / n_start - 1) * 100
    else:
        nifty_ret = 0.0

    # Build Cerebro
    cerebro = bt.Cerebro(stdstats=False)
    active_count = 0
    for ticker, name in universe:
        if ticker in sub_dfs:
            cerebro.adddata(
                bt.feeds.PandasData(dataname=sub_dfs[ticker]),
                name=name
            )
            active_count += 1

    cerebro.adddata(
        bt.feeds.PandasData(dataname=nifty_sub),
        name="NIFTY"
    )

    # Dynamically set NIFTY_IDX for the strategy subclass
    class StratForPeriod(BearDipBuyer):
        pass
    StratForPeriod.NIFTY_IDX = active_count

    cerebro.addstrategy(
        StratForPeriod,
        start_date     = p_start,
        test_mode      = test_mode,
        vetoed_sectors = vetoed_sectors,
        vetoed_stocks  = vetoed_stocks,
    )
    cerebro.broker.setcash(CAPITAL)
    cerebro.broker.setcommission(commission=COMMISSION)
    cerebro.addanalyzer(bt.analyzers.DrawDown,    _name="dd")
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe",
                        riskfreerate=RISK_FREE, annualize=True)
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trades")

    results     = cerebro.run()
    strat       = results[0]
    final_value = cerebro.broker.getvalue()

    dd_raw     = strat.analyzers.dd.get_analysis()
    sharpe_raw = strat.analyzers.sharpe.get_analysis()
    ta_raw     = strat.analyzers.trades.get_analysis()

    total_ret = (final_value - CAPITAL) / CAPITAL * 100
    max_dd    = dd_raw.get("max", {}).get("drawdown", 0.0)
    sharpe    = sharpe_raw.get("sharperatio") or 0.0

    # Trade stats
    total_closed = ta_raw.get("total", {}).get("closed", 0)
    won          = ta_raw.get("won",   {}).get("total",  0)
    win_rate     = (won / total_closed * 100) if total_closed > 0 else 0.0

    avg_hold = (
        sum(strat.hold_days_list) / len(strat.hold_days_list)
        if strat.hold_days_list else 0
    )

    return {
        "mode"       : test_mode,
        "period"     : p_label,
        "final_val"  : final_value,
        "total_ret"  : total_ret,
        "sharpe"     : sharpe,
        "max_dd"     : max_dd,
        "win_rate"   : win_rate,
        "trades"     : total_closed,
        "avg_hold"   : avg_hold,
        "nifty_ret"  : nifty_ret,
        "beats"      : total_ret > nifty_ret,
        "t1_triggers": strat.t1_triggers,
        "t2_triggers": strat.t2_triggers,
        "t3_triggers": strat.t3_triggers,
        "active"     : active_count,
    }


# ─────────────────────────────────────────────────────────────
# 8.  Main
# ─────────────────────────────────────────────────────────────
def main():
    tee = TeeWriter()
    sys.stdout = tee

    print("=" * 80)
    print("  BEAR DIP BUYER — Quant Sniper v8 | Bear Market Module")
    print("  35 Iron Gate Stocks | 3-Tranche DCA | Walk-Forward 2015–2024")
    print(f"  Capital: {fmt_inr(CAPITAL)} per period | Commission: {COMMISSION*100:.2f}%")
    print("=" * 80)

    # ── Load Universe ─────────────────────────────────────────
    universe = load_universe()
    print(f"\n✅ Loaded universe: {len(universe)} stocks from approved_universe.json")

    # ── News Veto (cache-only) ────────────────────────────────
    print("\n📰 Loading news sentiment cache...")
    sentiment_results = load_news_sentiment_cache()
    if sentiment_results:
        vetoed_sectors, vetoed_stocks = build_veto_sets(sentiment_results)
        print(f"  Cached results: {len(sentiment_results)} classified headlines")
        print(f"  Vetoed sectors: {vetoed_sectors or '(none)'}")
        print(f"  Vetoed stocks : {vetoed_stocks  or '(none)'}")
        print("  ⚠️  Note: Backtest uses current news cache.")
        print("            In live trading this is the correct safeguard.")
    else:
        vetoed_sectors, vetoed_stocks = set(), set()
        print("  ℹ️  No sentiment cache found — running without news veto.")
        print("      Run: python news_filter.py --refresh  to populate cache.")

    # ── Download All Data ─────────────────────────────────────
    print(f"\n⬇️  Downloading data ({len(universe)} stocks + NIFTY)…")
    all_dfs = {}
    errors  = []

    for ticker, name in universe:
        try:
            df = get_data(ticker, GLOBAL_WARMUP, GLOBAL_END)
            if df.empty or len(df) < 100:
                errors.append(ticker)
                continue
            all_dfs[ticker] = df
        except Exception as e:
            errors.append(ticker)

    nifty_df_full = yf.download(
        BENCHMARK, start=GLOBAL_WARMUP, end=GLOBAL_END, progress=False
    )
    if isinstance(nifty_df_full.columns, pd.MultiIndex):
        try:
            nifty_df_full.columns = nifty_df_full.columns.droplevel("Ticker")
        except KeyError:
            nifty_df_full.columns = nifty_df_full.columns.droplevel(-1)
    nifty_df_full.dropna(inplace=True)
    if nifty_df_full.index.tz is not None:
        nifty_df_full.index = nifty_df_full.index.tz_localize(None)

    # Align stock feeds to NIFTY trading dates
    common_idx = nifty_df_full.index
    for ticker in list(all_dfs.keys()):
        all_dfs[ticker] = all_dfs[ticker].reindex(common_idx)

    print(f"  ✅ Loaded: {len(all_dfs)} | ❌ Failed: {len(errors)}")
    if errors:
        print(f"  Failed tickers: {errors}")

    # ── Walk-Forward × 3 Test Modes ──────────────────────────
    TEST_MODES = ["A", "B", "C"]
    TEST_LABELS = {
        "A": "Test A — 200-SMA Distance Only",
        "B": "Test B — RSI Cascade Only",
        "C": "Test C — Combined (RECOMMENDED)",
    }

    all_results = []  # List of result dicts

    for test_mode in TEST_MODES:
        print(f"\n\n{'='*80}")
        print(f"  {TEST_LABELS[test_mode]}")
        print(f"{'='*80}")

        for p_start, p_end, p_label in PERIODS:
            print(f"\n  ───── {p_label} | Test {test_mode} ─────")
            metrics = run_single(
                test_mode, p_start, p_end, p_label,
                universe, nifty_df_full, all_dfs,
                vetoed_sectors, vetoed_stocks
            )
            all_results.append(metrics)

            beat_tag = "✅ BEATS NIFTY" if metrics["beats"] else "❌ lags NIFTY"
            print(f"\n  ── {p_label} Results ──────────────────────────────────")
            print(f"  Return     : {metrics['total_ret']:+.2f}%  "
                  f"(NIFTY: {metrics['nifty_ret']:+.2f}%)  {beat_tag}")
            print(f"  Sharpe     : {metrics['sharpe']:.3f}")
            print(f"  Max DD     : {metrics['max_dd']:.2f}%")
            print(f"  Win Rate   : {metrics['win_rate']:.1f}%  "
                  f"({metrics['trades']} trades)")
            print(f"  Avg Hold   : {metrics['avg_hold']:.0f} days")
            print(f"  Tranches   : T1={metrics['t1_triggers']}  "
                  f"T2={metrics['t2_triggers']}  "
                  f"T3={metrics['t3_triggers']}")
            print(f"  Active Stks: {metrics['active']}")

    # ── Comparison Tables ─────────────────────────────────────
    print(f"\n\n{'='*80}")
    print("  WALK-FORWARD SUMMARY — ALL 3 TESTS × ALL 3 PERIODS")
    print(f"{'='*80}")

    # Header
    print(f"\n  {'Mode':<6} | {'Period':<20} | {'Return':>8} | "
          f"{'NIFTY':>8} | {'Beat?':>6} | {'Sharpe':>7} | "
          f"{'Max DD':>7} | {'WinRt':>6} | {'Trades':>6} | "
          f"{'AvgHold':>8} | T1 / T2 / T3")
    print(f"  {'-'*115}")

    for r in all_results:
        beat = "✅" if r["beats"] else "❌"
        print(
            f"  {r['mode']:<6} | {r['period']:<20} | "
            f"{r['total_ret']:>+7.2f}% | "
            f"{r['nifty_ret']:>+7.2f}% | {beat:>6} | "
            f"{r['sharpe']:>7.3f} | "
            f"{r['max_dd']:>6.2f}% | "
            f"{r['win_rate']:>5.1f}% | "
            f"{r['trades']:>6} | "
            f"{r['avg_hold']:>7.0f}d | "
            f"{r['t1_triggers']:>3} / {r['t2_triggers']:>3} / {r['t3_triggers']:>3}"
        )

    # ── Per-Mode Average ──────────────────────────────────────
    print(f"\n\n  {'='*80}")
    print("  AVERAGE METRICS PER TEST MODE")
    print(f"  {'='*80}")
    print(f"\n  {'Mode':<6} | {'Label':<36} | "
          f"{'Avg Ret':>8} | {'Sharpe':>7} | "
          f"{'Worst DD':>8} | {'Win Rt':>7} | {'NIFTY Wins':>10}")
    print(f"  {'-'*90}")

    for mode in TEST_MODES:
        rows = [r for r in all_results if r["mode"] == mode]
        avg_ret   = sum(r["total_ret"] for r in rows) / len(rows)
        avg_sh    = sum(r["sharpe"]    for r in rows) / len(rows)
        worst_dd  = max(r["max_dd"]    for r in rows)
        avg_wr    = sum(r["win_rate"]  for r in rows) / len(rows)
        nifty_w   = sum(1 for r in rows if r["beats"])
        lbl       = TEST_LABELS[mode]
        print(
            f"  {mode:<6} | {lbl:<36} | "
            f"{avg_ret:>+7.2f}% | {avg_sh:>7.3f} | "
            f"{worst_dd:>7.2f}% | {avg_wr:>6.1f}% | "
            f"{nifty_w}/{len(rows)}"
        )

    # ── Tranche Efficiency ────────────────────────────────────
    print(f"\n\n  {'='*80}")
    print("  TRANCHE TRIGGER FREQUENCY (all periods, per test mode)")
    print(f"  {'='*80}")
    print(f"\n  {'Mode':<6} | {'T1 Entries':>10} | "
          f"{'T2 Entries':>10} | {'T3 Entries':>10} | "
          f"Total")
    print(f"  {'-'*55}")

    for mode in TEST_MODES:
        rows = [r for r in all_results if r["mode"] == mode]
        t1 = sum(r["t1_triggers"] for r in rows)
        t2 = sum(r["t2_triggers"] for r in rows)
        t3 = sum(r["t3_triggers"] for r in rows)
        print(f"  {mode:<6} | {t1:>10} | {t2:>10} | {t3:>10} | {t1+t2+t3}")

    # ── Design Recommendation ─────────────────────────────────
    print(f"\n\n  {'='*80}")
    print("  RECOMMENDATION FOR LIVE DEPLOYMENT")
    print(f"  {'='*80}")
    best_rows = [r for r in all_results if r["mode"] == "C"]
    c_avg_ret = sum(r["total_ret"] for r in best_rows) / len(best_rows)
    c_avg_sh  = sum(r["sharpe"]    for r in best_rows) / len(best_rows)
    c_beats   = sum(1 for r in best_rows if r["beats"])
    print(f"\n  Test C (Combined) — 3-Period Average:")
    print(f"    Return  : {c_avg_ret:+.2f}%")
    print(f"    Sharpe  : {c_avg_sh:.3f}")
    print(f"    NIFTY W : {c_beats}/{len(best_rows)} periods")
    print(f"\n  → If Sharpe ≥ 0.30 and beats NIFTY in ≥ 2/3 periods:")
    print(f"    Activate Test C in paper_trader.py as the BEAR module.")
    print(f"  → If results are negative: tighten RSI thresholds or")
    print(f"    widen SMA thresholds (e.g. -10%/-20%/-30%).")
    print(f"\n  ARCHITECTURE HANDOFF:")
    print(f"    BEAR  regime  → BearDipBuyer.py (this engine)")
    print(f"    BULL  regime  → momentum_rotation_v5_ml.py (ML Sniper)")
    print(f"    Trigger       → NIFTY 200-SMA daily crossover")

    # ── Save to File ──────────────────────────────────────────
    sys.stdout = tee.console
    output_text = tee.get_text()

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        f.write(output_text)

    print(f"\n✅  Results saved → {RESULTS_FILE}")
    print("    Backtest complete.")

    # ── Export live Pool B status for Streamlit dashboard ─────
    # Reads dip_buyer_trades.json if it exists; safe no-op if absent.
    print("\n⏳ Exporting Pool B status for dashboard...")
    export_dip_buyer_status()


if __name__ == "__main__":
    main()
