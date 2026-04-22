"""
momentum_rotation_v7_n200.py
────────────────────────────
Momentum Portfolio Rotation — NIFTY 200 large-cap universe (~150 liquid stocks)
VERSION 7: Walk-Forward with Expanded NIFTY 200 Universe

  1. UNIVERSE: Expanded from ~44 to ~150 NIFTY 200 large-cap stocks.
  2. Uses data_cache/ CSV files where available, falls back to yfinance.
  3. Same pure v4 strategy logic — no ML, no trailing stop, no reversal.

WARNING (Survivorship Bias): The NIFTY_200_STOCKS universe applied here reflects 
the index composition as of 2024. Testing this retroactively to 2013 means stocks 
that went bankrupt, delisted, or fell out of the index are missing. This structurally 
overstates backtest returns. Note this limitation when analyzing CAGR.

RULES:
  Universe  : ~150 NIFTY 200 large-cap stocks (top by liquidity)
  Rebalance : Monthly (first trading day of each month)
  Signal    : 12-month trailing return (252 bars)
  Holdings  : Top 6 by momentum, INVERSE-VOL weighted
  Sector Cap: Max 2 per sector
  Regime    : NIFTY > SMA200 → invest | NIFTY < SMA200 → all cash
  Commission: 0.1% per trade  |  Capital: ₹5,00,000

Built by: Jenil (IITRAM) — Algo Trading Learning Portfolio
Engine  : backtrader + yfinance + matplotlib
"""

import sys
import backtrader as bt
import yfinance as yf
import pandas as pd
import numpy as np
import datetime
import os
import io
import json
import math

sys.stdout.reconfigure(encoding='utf-8')

# ─────────────────────────────────────────────────────────────
# 1.  INR formatter  (₹1,00,000 lakh style)
# ─────────────────────────────────────────────────────────────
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
        self.buffer = io.StringIO()
        self.console = sys.stdout
    def write(self, text):
        self.console.write(text)
        self.buffer.write(text)
    def flush(self):
        self.console.flush()
    def get_text(self):
        return self.buffer.getvalue()


# ─────────────────────────────────────────────────────────────
# 3.  NIFTY 200 Universe (~150 liquid stocks) + Sector Map
# ─────────────────────────────────────────────────────────────

# Comprehensive NIFTY 200 stock list — covers NIFTY 50 + Next 50 + Midcap 100
NIFTY_200_STOCKS = [
    # ── NIFTY 50 Core ──
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "HINDUNILVR",
    "BAJFINANCE", "AXISBANK", "KOTAKBANK", "MARUTI", "SUNPHARMA",
    "TITAN", "ASIANPAINT", "WIPRO", "HCLTECH", "ULTRACEMCO",
    "NTPC", "POWERGRID", "ONGC", "COALINDIA", "LT", "SBIN",
    "BAJAJFINSV", "NESTLEIND", "BRITANNIA", "JSWSTEEL", "TATASTEEL",
    "HINDALCO", "DRREDDY", "CIPLA", "DIVISLAB", "BHARTIARTL",
    "EICHERMOT", "M&M", "HEROMOTOCO", "BAJAJ-AUTO", "ADANIENT",
    "ADANIPORTS", "INDUSINDBK", "SBILIFE", "HDFCLIFE", "TECHM",

    # ── NIFTY Next 50 ──
    "LTIM", "PIDILITIND", "HAVELLS", "DABUR", "MARICO",
    "GODREJCP", "MUTHOOTFIN", "CHOLAFIN", "SHRIRAMFIN",
    "ICICIGI", "TATACONSUM", "APOLLOHOSP", "FORTIS",
    "HAL", "BEL", "BHEL", "CONCOR", "IRCTC", "PFC", "RECLTD",
    "ADANIPOWER", "ADANIGREEN",
    "DMART", "TATAELXSI", "PERSISTENT", "COFORGE",
    "MPHASIS", "KPITTECH", "MAXHEALTH",

    # ── NIFTY Midcap 100 / NIFTY 200 ──
    "ABB", "ACC", "AMBUJACEM", "ASHOKLEY", "AUROPHARMA",
    "BANKBARODA", "BERGEPAINT", "BIOCON", "BOSCHLTD",
    "CANBK", "COLPAL", "CROMPTON", "CUB", "CUMMINSIND",
    "DLF", "GAIL", "GLAND", "GLENMARK",
    "GODREJPROP", "IDFCFIRSTB", "IEX", "IGL",
    "INDIANB", "INDHOTEL", "INDUSTOWER", "IOC",
    "IRFC", "IPCALAB", "JINDALSTEL",
    "JUBLFOOD", "LAURUSLABS", "LICHSGFIN", "LICI",
    "LUPIN", "MGL", "MANAPPURAM", "MFSL",
    "MOTHERSON", "MUTHOOTFIN", "NAM-INDIA", "NATIONALUM",
    "NAUKRI", "NMDC", "OBEROIRLTY", "OFSS",
    "PAGEIND", "PETRONET", "POLYCAB", "PIIND",
    "PNB", "SAIL", "SBICARD", "SRF",
    "SIEMENS", "SYNGENE", "TATACOMM", "TATAPOWER",
    "TORNTPHARM", "TRENT", "UBL", "UNIONBANK",
    "UPL", "VEDL", "VOLTAS", "ZEEL",
    "ZYDUSLIFE", "PHOENIXLTD", "SUZLON",
    "FEDERALBNK", "KALYANKJIL", "BSOFT",

    # ── Additional Large/Mid caps often in NIFTY 200 ──
    "DEEPAKNTR", "ALKEM", "APLLTD", "ASTRAL", "BALKRISIND",
    "BATAINDIA", "CANFINHOME", "COROMANDEL", "ESCORTS",
    "EXIDEIND", "HDFCAMC", "HONAUT", "IDEA",
    "JKCEMENT", "JSL", "LALPATHLAB", "MCX",
    "METROPOLIS", "MRF", "MUTHOOTFIN", "NAVINFLUOR",
    "RAJESHEXPO", "RAMCOCEM", "STAR", "SUNTV",
    "TATACHEM", "TORNTPOWER", "TVSMOTOR",
    "WHIRLPOOL",
]

# Deduplicate
NIFTY_200_STOCKS = list(dict.fromkeys(NIFTY_200_STOCKS))

# Sector mapping — comprehensive for all stocks
from sector_map import SECTOR_MAP, MAX_PER_SECTOR


# ─────────────────────────────────────────────────────────────
# Quality Guardrail — load fundamentals.json once at startup
# ─────────────────────────────────────────────────────────────
_FUNDAMENTALS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fundamentals.json")
_QUALITY_THRESHOLDS = {
    "ROE":           (">" , 15.0),   # ROE > 15%
    "DebtEquity":    ("<" ,  0.5),   # D/E < 0.5
    "OCF_NetProfit": (">",   0.70),  # OCF/NP > 0.70
    "EPS_5yr_CAGR":  (">",   0.0),   # 5Y EPS CAGR > 0%
}

def _load_fundamentals() -> dict:
    """Load fundamentals.json. Keys are yfinance tickers (e.g. 'RELIANCE.NS')."""
    if not os.path.exists(_FUNDAMENTALS_FILE):
        print(f"  [QUALITY] WARNING: {_FUNDAMENTALS_FILE} not found — quality filter disabled")
        return {}
    try:
        with open(_FUNDAMENTALS_FILE, "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"  [QUALITY] WARNING: Could not load fundamentals.json: {e}")
        return {}

FUNDAMENTALS: dict = _load_fundamentals()


def passes_quality(stock_name: str) -> bool:
    """
    Check if a stock passes all 4 quality filters.
    stock_name is the backtrader data name (e.g. 'RELIANCE').
    We map it to 'RELIANCE.NS' for the fundamentals lookup.

    Policy:
      - fetch_status != 'OK'  → FAIL
      - metric is None (missing) → PASS (don't penalise missing data)
      - metric present but fails threshold → FAIL
    """
    if not FUNDAMENTALS:
        return True   # No fundamentals loaded → allow everything through

    # Build lookup key: try TICKER.NS first, then raw name
    key_ns  = stock_name + ".NS"
    key_raw = stock_name

    metrics = FUNDAMENTALS.get(key_ns) or FUNDAMENTALS.get(key_raw)
    if metrics is None:
        # Stock not in fundamentals.json → allow through (don't exclude on missing data)
        return True

    # Hard fail if fetch itself failed
    if metrics.get("fetch_status") != "OK":
        return False

    # Check each threshold — only fail if the value IS present and fails
    for field, (op, thresh) in _QUALITY_THRESHOLDS.items():
        val = metrics.get(field)
        if val is None or (isinstance(val, float) and math.isnan(val)):
            continue   # Missing → pass conservatively
        if op == ">" and val <= thresh:
            return False
        if op == "<" and val >= thresh:
            return False

    return True




# ─────────────────────────────────────────────────────────────
# 4.  Strategy — Pure v4 Logic (identical to v6)
# ─────────────────────────────────────────────────────────────
class MomentumRotationV7(bt.Strategy):
    """v4 Pure Logic with Walk-Forward + NIFTY 200 universe."""
    params = dict(
        start_date      = "2015-01-01",
        momentum_period = 252,
        vol_period      = 20,
        top_n           = 6,
        total_alloc     = 0.95,
        nifty_sma       = 200,
    )

    NIFTY_IDX = 0

    def __init__(self):
        self.start_dt = datetime.datetime.strptime(self.p.start_date, "%Y-%m-%d").date()
        self.nifty_sma200 = bt.indicators.SMA(
            self.datas[self.NIFTY_IDX].close, period=self.p.nifty_sma
        )
        self.order_list = []
        self.last_month = -1
        self.rebal_log  = []
        self.held_counts = {}

    def log(self, txt):
        dt = self.datas[0].datetime.date(0)
        print(f"    [{dt}] {txt}")

    def in_bull(self):
        return self.datas[self.NIFTY_IDX].close[0] > self.nifty_sma200[0]

    def cancel_pending(self):
        for o in self.order_list:
            self.cancel(o)
        self.order_list.clear()

    def momentum(self, idx):
        d = self.datas[idx]
        if len(d) <= self.p.momentum_period:
            return None
        past = d.close[-self.p.momentum_period]
        if pd.isna(past) or past == 0:
            return None
        return (d.close[0] - past) / past

    def volatility(self, idx):
        d = self.datas[idx]
        if len(d) <= self.p.vol_period:
            return None
        closes = [d.close[-i] for i in range(self.p.vol_period + 1)]
        if any(pd.isna(c) for c in closes) or 0 in closes:
            return None
        closes.reverse()
        returns = []
        for i in range(1, len(closes)):
            if closes[i-1] > 0:
                returns.append(np.log(closes[i] / closes[i-1]))
        if len(returns) < 2:
            return None
        daily_vol = np.std(returns, ddof=1)
        annual_vol = daily_vol * np.sqrt(252)
        return annual_vol if annual_vol > 0 else None

    def get_sector(self, idx):
        name = self.datas[idx]._name
        return SECTOR_MAP.get(name, name)

    def apply_sector_cap(self, ranked, top_n):
        selected = []
        sector_count = {}
        for idx, score in ranked:
            sector = self.get_sector(idx)
            count  = sector_count.get(sector, 0)
            if count >= MAX_PER_SECTOR:
                continue
            selected.append((idx, score))
            sector_count[sector] = count + 1
            if len(selected) >= top_n:
                break
        return selected

    def inverse_vol_weights(self, selected_indices):
        inv_vols = {}
        for idx in selected_indices:
            v = self.volatility(idx)
            if v is not None and v > 0:
                inv_vols[idx] = 1.0 / v
            else:
                inv_vols[idx] = 1.0
        total_inv = sum(inv_vols.values())
        if total_inv <= 0:
            eq = self.p.total_alloc / len(selected_indices)
            return {idx: eq for idx in selected_indices}
        weights = {}
        for idx in selected_indices:
            weights[idx] = (inv_vols[idx] / total_inv) * self.p.total_alloc
        return weights

    def rebalance(self):
        self.cancel_pending()
        dt      = self.datas[0].datetime.date(0)
        bull    = self.in_bull()
        n_close = self.datas[self.NIFTY_IDX].close[0]
        sma200  = self.nifty_sma200[0]
        regime  = "BULL 🟢" if bull else "BEAR 🔴"

        print(f"\n  {'─'*60}")
        print(f"  REBALANCE | {dt} | NIFTY: {n_close:,.0f} "
              f"| SMA200: {sma200:,.0f} | {regime}")

        if not bull:
            print("  ⚠️  BEAR REGIME → All positions to CASH")
            for i in range(self.NIFTY_IDX):
                pos = self.getposition(self.datas[i])
                if pos.size > 0:
                    o = self.close(data=self.datas[i])
                    if o:
                        self.order_list.append(o)
            self.rebal_log.append({
                "Date": str(dt), "Regime": "BEAR",
                "Top": "CASH", "Weights": ""
            })
            return

        # Score all stocks by 12-month momentum
        # ── Quality guardrail: exclude stocks failing fundamental filters ──
        quality_vetoed = 0
        scores = {}
        for i in range(self.NIFTY_IDX):
            name = self.datas[i]._name
            if not passes_quality(name):
                quality_vetoed += 1
                continue     # Skip this stock — failed quality screen
            s = self.momentum(i)
            if s is not None:
                scores[i] = s

        if quality_vetoed > 0:
            print(f"  🔬 Quality filter vetoed {quality_vetoed} stocks this rebalance")

        if len(scores) < self.p.top_n:
            print("  ⚠️  Insufficient history — skipping")
            return

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        selected = self.apply_sector_cap(ranked, self.p.top_n)
        top_idx = {idx for idx, _ in selected}
        drop    = [i for i in range(self.NIFTY_IDX) if i not in top_idx]

        weights = self.inverse_vol_weights(top_idx)

        # Track held stocks frequency
        for i in top_idx:
            name = self.datas[i]._name
            self.held_counts[name] = self.held_counts.get(name, 0) + 1

        # Print top 15 only (universe is huge now)
        print(f"  {'Rank':<5} {'Stock':<14} {'Sector':<12} {'12M Ret':>8}")
        print(f"  {'─'*45}")
        for rank, (idx, score) in enumerate(ranked[:15], 1):
            sector = self.get_sector(idx)
            tag = " ← HOLD" if idx in top_idx else ""
            name = self.datas[idx]._name
            print(f"  {rank:<5} {name:<14} {sector:<12} {score*100:>+7.1f}%{tag}")
        if len(ranked) > 15:
            print(f"  ... ({len(ranked) - 15} more stocks ranked)")

        # Print selected weights
        print(f"\n  Inverse-Vol Weights:")
        for idx in sorted(top_idx, key=lambda x: weights[x], reverse=True):
            vol  = self.volatility(idx)
            vstr = f"{vol*100:.1f}%" if vol else "N/A"
            print(f"    {self.datas[idx]._name:<14} vol={vstr:<8} weight={weights[idx]*100:.1f}%")

        # Sell dropped first
        for i in drop:
            if self.getposition(self.datas[i]).size > 0:
                o = self.close(data=self.datas[i])
                if o:
                    self.order_list.append(o)

        # Buy/adjust top positions
        total_val = self.broker.getvalue()
        for i in top_idx:
            target_cash  = total_val * weights[i]
            current_size = self.getposition(self.datas[i]).size
            price_now    = self.datas[i].close[0]
            if pd.isna(price_now) or price_now <= 0:
                continue
            target_size  = int(target_cash / price_now)
            delta        = target_size - current_size

            if delta > 0:
                o = self.buy(data=self.datas[i], size=delta)
                if o:
                    self.order_list.append(o)
            elif delta < 0:
                o = self.sell(data=self.datas[i], size=abs(delta))
                if o:
                    self.order_list.append(o)

        top_names = ", ".join(
            self.datas[i]._name for i in
            sorted(top_idx, key=lambda x: scores[x], reverse=True)
        )
        weight_str = ", ".join(
            f"{self.datas[i]._name}={weights[i]*100:.0f}%" for i in
            sorted(top_idx, key=lambda x: weights[x], reverse=True)
        )
        print(f"\n  ↳ Portfolio: {top_names}")
        self.rebal_log.append({
            "Date": str(dt), "Regime": "BULL",
            "Top": top_names, "Weights": weight_str
        })

    def next(self):
        dt = self.datas[0].datetime.date(0)
        if dt < self.start_dt:
            return
        month = dt.month
        if month != self.last_month:
            self.last_month = month
            self.rebalance()

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return
        if order.status == order.Completed:
            action = "BUY " if order.isbuy() else "SELL"
            self.log(f"{action} FILLED: {order.data._name} "
                     f"× {int(order.executed.size)} "
                     f"@ {fmt_inr(order.executed.price)}")
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            pass  # Suppress noise for large universe
        if order in self.order_list:
            self.order_list.remove(order)


# ─────────────────────────────────────────────────────────────
# 5.  Data download with cache support
# ─────────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR  = os.path.join(SCRIPT_DIR, "data_cache")

def get_data(ticker, start, end):
    """Try data_cache first, fall back to yfinance download."""
    # Try cache (cache files are named by base ticker, e.g. RELIANCE.csv)
    base = ticker.replace(".NS", "")
    cache_file = os.path.join(CACHE_DIR, f"{base}.csv")

    if os.path.exists(cache_file):
        try:
            df = pd.read_csv(cache_file, index_col=0, parse_dates=True)
            # Ensure standard OHLCV columns exist
            needed = {"Open", "High", "Low", "Close", "Volume"}
            if needed.issubset(set(df.columns)):
                df = df[list(needed)]
                df.dropna(inplace=True)
                if df.index.tz is not None:
                    df.index = df.index.tz_localize(None)
                # Filter to requested date range
                df = df.loc[start:end]
                if len(df) > 50:
                    return df
        except Exception:
            pass  # Fall through to yfinance

    # Download from yfinance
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
# 6.  Main (Walk-Forward Runner)
# ─────────────────────────────────────────────────────────────
def main():
    # Build universe tuples
    UNIVERSE = [(s + ".NS", s) for s in NIFTY_200_STOCKS]
    TICKERS  = [t for t, _ in UNIVERSE]
    BENCHMARK = "^NSEI"
    CAPITAL   = 5_00_000.0

    print("\n" + "="*80)
    print("  MOMENTUM ROTATION v7 (NIFTY 200)")
    print("  [VALIDITY CUTOFF]: Results reliable through 2023; 2024+ subject to N200 drift")
    print("  [EXECUTION]: Orders executed on Next Open (Open[1])")
    print("  [HAIRCUT]: Applying a 2% annualized survivorship bias penalty to net returns.")
    print("="*80)

    # Walk-forward periods (same as v6)
    PERIODS = [
        ("2015-01-01", "2018-12-31"),
        ("2019-01-01", "2021-12-31"),
        ("2022-01-01", "2024-01-01")
    ]

    GLOBAL_WARMUP = "2013-12-01"
    GLOBAL_END    = "2024-01-01"

    # v6 comparison (44-stock results)
    V6_RESULTS = [
        {"period": "P1", "return": 2.07, "sharpe": -5.77, "max_dd": 3.97},
        {"period": "P2", "return": 70.15, "sharpe": 0.31, "max_dd": 16.83},
        {"period": "P3", "return": 15.35, "sharpe": -0.21, "max_dd": 23.04},
    ]

    RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_v7_quality.txt")

    # Log how many stocks are quality-approved in this run
    total_universe = len(UNIVERSE)
    quality_approved = sum(1 for _, name in UNIVERSE if passes_quality(name))
    quality_rejected = total_universe - quality_approved
    print(f"\n  [QUALITY FILTER] {quality_approved}/{total_universe} stocks pass quality screen ({quality_rejected} rejected)")

    tee = TeeWriter()
    sys.stdout = tee

    print("=" * 75)
    print("  MOMENTUM ROTATION v7 + QUALITY FILTER  |  NIFTY 200 Universe")
    print(f"  Quality guardrail: ROE>15% | D/E<0.5 | OCF/NP>0.70 | EPS5Y>0%")
    print(f"  Universe  : ~{len(UNIVERSE)}-Stock NIFTY 200 → {quality_approved} pass quality screen")
    print(f"  Holdings  : Top 6 by momentum, inverse-vol weighted")
    print(f"  Regime    : NIFTY > 200-SMA → invest | NIFTY < 200-SMA → cash")
    print(f"  Commission: 0.1% per trade")
    print("=" * 75)

    # ── Download all data feeds ──────────────────────────────
    print(f"\nDownloading data feeds ({len(UNIVERSE)} stocks + NIFTY) …")
    dfs    = {}
    errors = []

    for ticker, name in UNIVERSE:
        try:
            df = get_data(ticker, GLOBAL_WARMUP, GLOBAL_END)
            if df.empty or len(df) < 100:
                errors.append(ticker)
                continue
            dfs[ticker] = df
        except Exception:
            errors.append(ticker)
            continue

    print(f"  ✅ Loaded: {len(dfs)} stocks")
    print(f"  ❌ Failed/Skipped: {len(errors)} stocks")

    nifty_df_full = get_data(BENCHMARK, GLOBAL_WARMUP, GLOBAL_END)

    # ── Align all feeds on common NIFTY dates ────────────────
    # Use reindex instead of intersection to keep maximum data
    # Stocks that don't exist in early periods will have NaN rows
    common = nifty_df_full.index
    for ticker in list(dfs.keys()):
        dfs[ticker] = dfs[ticker].reindex(common)

    # ── Run Walk-Forward ─────────────────────────────────────
    period_metrics = []

    for p_idx, (p_start, p_end) in enumerate(PERIODS, 1):
        print(f"\n{'='*75}")
        print(f"  STARTING WALK-FORWARD PERIOD {p_idx}: {p_start} → {p_end}")
        print(f"{'='*75}")

        p_start_dt = pd.to_datetime(p_start)
        p_end_dt   = pd.to_datetime(p_end)
        warmup_dt  = p_start_dt - pd.Timedelta(days=380)

        nifty_sub = nifty_df_full.loc[warmup_dt:p_end_dt]
        sub_dfs = {}
        for ticker in dfs:
            sub = dfs[ticker].loc[warmup_dt:p_end_dt].dropna()
            if len(sub) > 100:  # Need enough data
                sub_dfs[ticker] = sub

        print(f"  Active stocks this period: {len(sub_dfs)}")

        # NIFTY benchmark return for this period
        nifty_p_start = nifty_df_full.loc[p_start_dt:]
        if not nifty_p_start.empty:
            p_nifty_s = nifty_p_start.iloc[0]["Close"]
            p_nifty_e = nifty_df_full.loc[:p_end_dt].iloc[-1]["Close"]
            nifty_ret = ((float(p_nifty_e) / float(p_nifty_s)) - 1) * 100
        else:
            nifty_ret = 0.0

        # Build Cerebro
        cerebro = bt.Cerebro(stdstats=False)
        active_count = 0
        active_names = []

        for ticker, name in UNIVERSE:
            if ticker in sub_dfs:
                cerebro.adddata(
                    bt.feeds.PandasData(dataname=sub_dfs[ticker]),
                    name=name
                )
                active_count += 1
                active_names.append(name)

        cerebro.adddata(
            bt.feeds.PandasData(dataname=nifty_sub),
            name="NIFTY"
        )

        class StratWithIdx(MomentumRotationV7):
            pass
        StratWithIdx.NIFTY_IDX = active_count

        cerebro.addstrategy(StratWithIdx, start_date=p_start)
        cerebro.broker.setcash(CAPITAL)
        cerebro.broker.setcommission(commission=0.001)

        cerebro.addanalyzer(bt.analyzers.DrawDown,    _name="dd")
        cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe",
                            riskfreerate=0.07, annualize=True)

        print(f"\n  ── MONTHLY REBALANCE LOG ────────────────────────────────")
        results     = cerebro.run()
        final_value = cerebro.broker.getvalue()
        strat       = results[0]

        dd_raw     = strat.analyzers.dd.get_analysis()
        sharpe_raw = strat.analyzers.sharpe.get_analysis()

        # Raw Return
        raw_ret = ((final_value - CAPITAL) / CAPITAL) * 100
        
        # Apply 2% Annualized Survivorship Haircut
        duration_years = (pd.to_datetime(p_end) - pd.to_datetime(p_start)).days / 365.25
        haircut = 2.0 * duration_years
        total_ret = raw_ret - haircut

        max_dd      = dd_raw.get("max", {}).get("drawdown", 0.0)
        sharpe      = sharpe_raw.get("sharperatio", None)

        sorted_held = sorted(strat.held_counts.items(), key=lambda x: x[1], reverse=True)
        top_3 = sorted_held[:3]
        top_3_str = ", ".join(f"{name} ({count}m)" for name, count in top_3)

        met = {
            "period": f"Period {p_idx} ({p_start[:4]}-{p_end[:4]})",
            "return": total_ret,
            "sharpe": sharpe if sharpe else 0,
            "max_dd": max_dd,
            "bmark": nifty_ret,
            "beats": total_ret > nifty_ret,
            "top3": top_3_str,
            "active": len(sub_dfs)
        }
        period_metrics.append(met)

        print(f"\n  ── COMPLETED PERIOD {p_idx} ─────────────────────────────")
        print(f"  Total Return : {total_ret:.2f}% (vs NIFTY {nifty_ret:.2f}%)")
        print(f"  Sharpe Ratio : {met['sharpe']:.2f}")
        print(f"  Max Drawdown : {max_dd:.2f}%")
        print(f"  Active Stocks: {len(sub_dfs)}")
        print(f"  Top 3 Held   : {top_3_str}")

    # ── Final Summary ────────────────────────────────────────
    avg_return = sum(m["return"] for m in period_metrics) / len(period_metrics)
    avg_sharpe = sum(m["sharpe"] for m in period_metrics) / len(period_metrics)
    worst_dd   = max(m["max_dd"] for m in period_metrics)
    win_rate   = sum(1 for m in period_metrics if m["beats"])

    print(f"{'='*95}")

    print(f"  {'Period':<20} | {'Stocks':>6} | {'Return':>9} | {'Bmark':>9} | {'Sharpe':>7} | {'Max DD':>7} | {'Top 3 Held'}")
    print(f"  {'-'*93}")
    for m in period_metrics:
        b_tag = "✅" if m["beats"] else "❌"
        print(f"  {m['period']:<20} | {m['active']:>6} | {m['return']:>8.2f}% | {m['bmark']:>8.2f}% | {m['sharpe']:>7.2f} | {m['max_dd']:>6.2f}% | {m['top3']}")

    print(f"  {'-'*93}")
    print(f"  {'AVERAGE / WORST':<20} |      - | {avg_return:>8.2f}% |         - | {avg_sharpe:>7.2f} | {worst_dd:>6.2f}% |")

    # ── v7 Original baselines for direct comparison ──────────
    V7_ORIGINAL = [
        {"period": "P1", "return": -12.59, "sharpe": -1.94},
        {"period": "P2", "return":  60.92, "sharpe":  0.21},
        {"period": "P3", "return":  80.54, "sharpe":  0.40},
    ]

    # ── HEAD-TO-HEAD: v7 Original vs v7 + Quality Guardrail ──
    print(f"\n\n{'='*110}")
    print("  COMPARISON: v7 Original (no quality filter) vs v7 + Quality Guardrail")
    print(f"  Baseline: Avg Sharpe -0.44 | Avg Return 42.96%")
    print(f"{'='*110}")
    print(f"  {'Period':<25} | {'v7 Orig Sharpe':>14} | {'v7+Q Sharpe':>12} | {'Δ Sharpe':>9} | {'v7 Orig Ret':>12} | {'v7+Q Ret':>10} | {'Δ Return':>9}")
    print(f"  {'-'*108}")

    for i, m in enumerate(period_metrics):
        v7o_s  = V7_ORIGINAL[i]["sharpe"]
        v7q_s  = m["sharpe"]
        d_s    = v7q_s - v7o_s
        v7o_r  = V7_ORIGINAL[i]["return"]
        v7q_r  = m["return"]
        d_r    = v7q_r - v7o_r
        s_tag  = "✅" if v7q_s > v7o_s else "❌"
        r_tag  = "✅" if v7q_r > v7o_r else "❌"
        print(f"  {m['period']:<25} | {v7o_s:>14.2f} | {v7q_s:>12.2f} | {d_s:>+8.2f} {s_tag}| {v7o_r:>11.2f}% | {v7q_r:>9.2f}% | {d_r:>+8.2f}% {r_tag}")

    v7o_avg_s  = sum(v["sharpe"] for v in V7_ORIGINAL) / len(V7_ORIGINAL)
    v7o_avg_r  = sum(v["return"] for v in V7_ORIGINAL) / len(V7_ORIGINAL)
    d_s_avg    = avg_sharpe - v7o_avg_s
    d_r_avg    = avg_return - v7o_avg_r
    print(f"  {'-'*108}")
    print(f"  {'AVERAGE':<25} | {v7o_avg_s:>14.2f} | {avg_sharpe:>12.2f} | {d_s_avg:>+8.2f}  | {v7o_avg_r:>11.2f}% | {avg_return:>9.2f}% | {d_r_avg:>+8.2f}%")

    # ── Quality filter impact summary ─────────────────────────
    print(f"\n\n  [QUALITY FILTER IMPACT SUMMARY]")
    print(f"  Stocks in universe : {total_universe}")
    print(f"  Quality approved   : {quality_approved} ({quality_approved/total_universe*100:.0f}% pass all 4 screens)")
    print(f"  Quality rejected   : {quality_rejected}")
    print(f"  Avg Sharpe change  : {d_s_avg:+.2f}  (baseline: -0.44)")
    print(f"  Avg Return change  : {d_r_avg:+.2f}% (baseline: 42.96%)")
    verdict = "IMPROVED ✅" if d_s_avg > 0 else "DEGRADED ❌"
    print(f"  Verdict            : Quality filter {verdict}")

    # ── Save ─────────────────────────────────────────────────
    sys.stdout = tee.console
    output_text = tee.get_text()

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        f.write(output_text)

    print(f"\n  ✅ Results saved to: {RESULTS_FILE}")
    print(f"  Active universe sizes: {[m['active'] for m in period_metrics]}")
    print("  Backtest complete.")

if __name__ == "__main__":
    main()
