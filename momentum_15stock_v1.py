"""
┌──────────────────────────────────────────────────────────────────────────┐
│  MOMENTUM PORTFOLIO ROTATION — VERSION 1 (Core Algorithm)              │
│  momentum_15stock_v1.py                                                │
│  Date    : 2026-03-18                                                  │
│  Author  : Jenil (IITRAM, Ahmedabad) — Fintech Startup Core Engine    │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                        │
│  BACKTEST RESULTS (2020-01-01 → 2024-01-01):                           │
│    Total Return    : 118.63%                                           │
│    Sharpe Ratio    : 0.38                                              │
│    Max Drawdown    : 38.17%                                            │
│    NIFTY 50 B&H    : 78.38%  → Strategy BEATS benchmark by ~40%       │
│    Starting Capital: ₹5,00,000 → Final: ₹10,93,132                    │
│                                                                        │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                        │
│  UNIVERSE (15 NIFTY large-cap stocks):                                 │
│    RELIANCE.NS    TCS.NS         HDFCBANK.NS     INFY.NS              │
│    ICICIBANK.NS   HINDUNILVR.NS  BAJFINANCE.NS   AXISBANK.NS          │
│    KOTAKBANK.NS   LTIM.NS        MARUTI.NS       TATAMOTORS.NS        │
│    ADANIENT.NS    SUNPHARMA.NS   WIPRO.NS                             │
│                                                                        │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                        │
│  KEY RULES:                                                            │
│    1. Monthly rebalance on the 1st trading day of each month           │
│    2. Rank all 15 stocks by trailing 12-month momentum (252 bars)      │
│    3. Hold the TOP 4 stocks, equal weight (23.75% each = 95%)          │
│    4. NIFTY 200-day SMA regime filter:                                 │
│         NIFTY > SMA200 → BULL → invest in top 4                       │
│         NIFTY < SMA200 → BEAR → move 100% to cash                     │
│    5. Sell losers first, then buy winners (capital efficiency)          │
│    6. Commission: 0.1% per trade (Zerodha equity delivery)             │
│                                                                        │
│  TECH STACK:                                                           │
│    backtrader (backtesting) + yfinance (data) + matplotlib (charts)    │
│                                                                        │
│  VERSION HISTORY:                                                      │
│    v1 — 2026-03-18 — Initial release, 15-stock universe, NIFTY gate   │
│                                                                        │
│  FUTURE IMPROVEMENTS (for v2):                                         │
│    1. Volatility-adjusted momentum (risk-parity weighting)             │
│    2. 1-month reversal exclusion (skip recent spikes)                  │
│    3. Sector-capping: max 2 stocks per sector                          │
│                                                                        │
└──────────────────────────────────────────────────────────────────────────┘
"""

import backtrader as bt
import yfinance as yf
import pandas as pd
import os
import sys
import io

# ─────────────────────────────────────────────────────────────
# 1.  INR formatter  (₹1,00,000 lakh style)
# ─────────────────────────────────────────────────────────────
def fmt_inr(number):
    """Format a number in Indian rupee style with ₹ prefix."""
    if pd.isna(number) or number is None:
        return "₹0.00"
    neg = number < 0
    number = abs(number)
    s, *d = str(f"{number:.2f}").partition(".")
    # Indian grouping: 1,23,45,678.00
    r = ",".join(
        [s[x-2:x] for x in range(-3, -len(s), -2)][::-1] + [s[-3:]]
    ) if len(s) > 3 else s
    return f"{'-' if neg else ''}₹{r}{d[0]}{d[1][:2]}"


# ─────────────────────────────────────────────────────────────
# 2.  Tee-printer — writes to both console and a string buffer
# ─────────────────────────────────────────────────────────────
class TeeWriter:
    """Duplicates sys.stdout so everything goes to console + buffer."""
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
# 3.  Strategy: Monthly Momentum Rotation + NIFTY Regime Gate
# ─────────────────────────────────────────────────────────────
class MomentumRotation15(bt.Strategy):
    """
    Core momentum rotation algorithm — Version 1.

    Data feed order (must match cerebro.adddata sequence):
      0-14 : 15 stock feeds (UNIVERSE order)
      15   : ^NSEI (regime filter only, never traded)
    """
    params = dict(
        momentum_period = 252,    # ~12 months of trading days
        top_n           = 4,      # hold top 4 stocks
        weight          = 0.2375, # 23.75 % each × 4 = 95 %
        nifty_sma       = 200,    # NIFTY SMA period for regime filter
    )

    NIFTY_IDX = 15  # last feed (dynamically overridden in main)

    def __init__(self):
        # NIFTY 200-day SMA for bull/bear regime filter
        self.nifty_sma200 = bt.indicators.SMA(
            self.datas[self.NIFTY_IDX].close, period=self.p.nifty_sma
        )
        self.order_list = []       # track pending orders
        self.last_month = -1       # detect month boundary
        self.rebal_log  = []       # structured log for summary table

    # ── helpers ──────────────────────────────────────────────
    def log(self, txt):
        """Print timestamped log messages to the terminal."""
        dt = self.datas[0].datetime.date(0)
        print(f"    [{dt}] {txt}")

    def in_bull(self):
        """True when NIFTY close > its 200-day SMA (bull market)."""
        return self.datas[self.NIFTY_IDX].close[0] > self.nifty_sma200[0]

    def cancel_pending(self):
        """Cancel any orders still sitting in the broker queue."""
        for o in self.order_list:
            self.cancel(o)
        self.order_list.clear()

    def momentum(self, idx):
        """
        12-month trailing return.
        Returns None if not enough history yet (warmup period).
        """
        d = self.datas[idx]
        if len(d) <= self.p.momentum_period:
            return None
        past = d.close[-self.p.momentum_period]
        return (d.close[0] - past) / past if past else None

    def rebalance(self):
        """Monthly rebalance: sell losers first, then buy winners."""
        self.cancel_pending()

        dt      = self.datas[0].datetime.date(0)
        bull    = self.in_bull()
        n_close = self.datas[self.NIFTY_IDX].close[0]
        sma200  = self.nifty_sma200[0]
        regime  = "BULL 🟢" if bull else "BEAR 🔴"

        print(f"\n  {'─'*60}")
        print(f"  REBALANCE | {dt} | NIFTY: {n_close:,.0f} "
              f"| SMA200: {sma200:,.0f} | {regime}")

        # ── Bear regime: liquidate all positions → 100% cash ──
        if not bull:
            print("  ⚠️  BEAR REGIME → All positions to CASH")
            for i in range(self.NIFTY_IDX):
                pos = self.getposition(self.datas[i])
                if pos.size > 0:
                    o = self.close(data=self.datas[i])
                    if o:
                        self.order_list.append(o)
                    print(f"     SELL {self.datas[i]._name}")
            self.rebal_log.append({
                "Date": str(dt), "Regime": "BEAR", "Top4": "CASH"
            })
            return

        # ── Bull regime: score all 15 stocks by momentum ──────
        scores = {}
        for i in range(self.NIFTY_IDX):
            s = self.momentum(i)
            if s is not None:
                scores[i] = s

        if len(scores) < self.p.top_n:
            print("  ⚠️  Insufficient history — skipping")
            return

        # Rank descending by 12-month return
        ranked  = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        top_idx = {idx for idx, _ in ranked[:self.p.top_n]}
        drop    = [i for i in range(self.NIFTY_IDX) if i not in top_idx]

        # Print full ranked table
        print(f"  {'Rank':<5} {'Stock':<14} {'12M Return':>10}")
        print(f"  {'─'*32}")
        for rank, (idx, score) in enumerate(ranked, 1):
            tag = " ← HOLD" if idx in top_idx else ""
            print(f"  {rank:<5} {self.datas[idx]._name:<14} {score*100:>+9.1f}%{tag}")

        # Sell dropped positions first (free up cash before buying)
        for i in drop:
            if self.getposition(self.datas[i]).size > 0:
                o = self.close(data=self.datas[i])
                if o:
                    self.order_list.append(o)

        # Adjust / buy top 4 positions to target weight
        total_val = self.broker.getvalue()
        for i in top_idx:
            target_cash  = total_val * self.p.weight
            current_size = self.getposition(self.datas[i]).size
            price_now    = self.datas[i].close[0]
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

        top_names = ", ".join(self.datas[i]._name for i in
                              sorted(top_idx, key=lambda x: scores[x], reverse=True))
        print(f"\n  ↳ Portfolio: {top_names}")
        self.rebal_log.append({
            "Date": str(dt), "Regime": "BULL", "Top4": top_names
        })

    # ── main bar-by-bar loop ─────────────────────────────────
    def next(self):
        """Called every bar. Triggers rebalance on 1st bar of each month."""
        month = self.datas[0].datetime.date(0).month
        if month != self.last_month:
            self.last_month = month
            self.rebalance()

    def notify_order(self, order):
        """Backtrader callback: fires when order status changes."""
        if order.status in [order.Submitted, order.Accepted]:
            return
        if order.status == order.Completed:
            action = "BUY " if order.isbuy() else "SELL"
            self.log(f"{action} FILLED: {order.data._name} "
                     f"× {int(order.executed.size)} "
                     f"@ {fmt_inr(order.executed.price)}")
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log(f"⚠️  Rejected: {order.data._name}")
        if order in self.order_list:
            self.order_list.remove(order)


# ─────────────────────────────────────────────────────────────
# 4.  Data download helper
# ─────────────────────────────────────────────────────────────
def get_data(ticker, start, end):
    """Download OHLCV data from yfinance and handle multi-level columns."""
    df = yf.download(ticker, start=start, end=end, progress=False)
    # Handle yfinance v0.2+ multi-level column issue
    if isinstance(df.columns, pd.MultiIndex):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except KeyError:
            df.columns = df.columns.droplevel(-1)
    df.dropna(inplace=True)
    return df


# ─────────────────────────────────────────────────────────────
# 5.  Main execution
# ─────────────────────────────────────────────────────────────
def main():
    # ── 15-stock NIFTY large-cap universe ─────────────────────
    UNIVERSE = [
        ("RELIANCE.NS",   "RELIANCE"),
        ("TCS.NS",        "TCS"),
        ("HDFCBANK.NS",   "HDFCBANK"),
        ("INFY.NS",       "INFY"),
        ("ICICIBANK.NS",  "ICICIBANK"),
        ("HINDUNILVR.NS", "HINDUNILVR"),
        ("BAJFINANCE.NS", "BAJFIN"),
        ("AXISBANK.NS",   "AXISBANK"),
        ("KOTAKBANK.NS",  "KOTAK"),
        ("LTIM.NS",       "LTIM"),
        ("MARUTI.NS",     "MARUTI"),
        ("TATAMOTORS.NS", "TATAMOTORS"),
        ("ADANIENT.NS",   "ADANIENT"),
        ("SUNPHARMA.NS",  "SUNPHARMA"),
        ("WIPRO.NS",      "WIPRO"),
    ]
    TICKERS   = [t for t, _ in UNIVERSE]
    NAMES     = [n for _, n in UNIVERSE]
    BENCHMARK = "^NSEI"
    WARMUP    = "2019-01-01"   # warm-up for SMA200 + 12M momentum
    START     = "2020-01-01"
    END       = "2024-01-01"
    CAPITAL   = 5_00_000.0    # ₹5,00,000

    # Output file path — same directory as this script
    SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
    RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_15stock.txt")

    # Redirect stdout to capture everything for saving to file
    tee = TeeWriter()
    sys.stdout = tee

    print("=" * 65)
    print("  MOMENTUM ROTATION v1  |  15-Stock NIFTY Large-Cap Universe")
    print(f"  Period    : {START} → {END}  (Full, no train/test split)")
    print(f"  Holdings  : Top 4 stocks by 12-month momentum (23.75% each)")
    print(f"  Regime    : NIFTY > 200-SMA → invest | NIFTY < 200-SMA → cash")
    print(f"  Commission: 0.1% per trade (Zerodha)")
    print("=" * 65)

    # ── Download all data feeds ──────────────────────────────
    print(f"\nDownloading 16 data feeds (15 stocks + NIFTY) …")
    dfs    = {}
    errors = []
    for ticker, name in UNIVERSE:
        print(f"  {name:<12} → {ticker}")
        try:
            dfs[ticker] = get_data(ticker, WARMUP, END)
            if dfs[ticker].empty:
                errors.append(ticker)
        except Exception as e:
            errors.append(ticker)
            print(f"    ⚠️ Failed: {e}")

    nifty_df = get_data(BENCHMARK, WARMUP, END)

    if errors:
        print(f"\n  ⚠️ Failed tickers (will be skipped): {errors}")

    # ── Align all feeds on common trading dates ──────────────
    common = nifty_df.index
    for ticker in TICKERS:
        if ticker not in errors:
            common = common.intersection(dfs[ticker].index)
    nifty_df = nifty_df.loc[common]
    for ticker in TICKERS:
        if ticker not in errors:
            dfs[ticker] = dfs[ticker].loc[common]

    # ── Benchmark: NIFTY 50 buy-and-hold ─────────────────────
    nifty_s   = nifty_df.loc[START:]
    nifty_ret = (nifty_s["Close"].iloc[-1] / nifty_s["Close"].iloc[0] - 1) * 100
    print(f"\n  NIFTY 50 B&H (benchmark) : {nifty_ret:.2f}%")
    print(f"  Starting Capital          : {fmt_inr(CAPITAL)}")

    # ── Build Cerebro engine ─────────────────────────────────
    cerebro = bt.Cerebro(stdstats=False)

    active_count = 0
    for ticker, name in UNIVERSE:
        if ticker not in errors:
            cerebro.adddata(
                bt.feeds.PandasData(dataname=dfs[ticker]),
                name=name
            )
            active_count += 1

    # NIFTY goes last — must be at index == active_count
    cerebro.adddata(
        bt.feeds.PandasData(dataname=nifty_df),
        name="NIFTY"
    )

    # Dynamically set NIFTY_IDX to match actual active stock count
    class StratWithIdx(MomentumRotation15):
        pass
    StratWithIdx.NIFTY_IDX = active_count

    cerebro.addstrategy(StratWithIdx)
    cerebro.broker.setcash(CAPITAL)
    cerebro.broker.setcommission(commission=0.001)  # 0.1% per trade

    # Analyzers for performance metrics
    cerebro.addanalyzer(bt.analyzers.DrawDown,    _name="dd")
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe",
                        riskfreerate=0.07, annualize=True)

    # ── Run backtest ─────────────────────────────────────────
    print("\n  ── MONTHLY REBALANCE LOG ────────────────────────────────")
    results     = cerebro.run()
    final_value = cerebro.broker.getvalue()
    strat       = results[0]

    # Extract analyzer results
    dd_raw     = strat.analyzers.dd.get_analysis()
    sharpe_raw = strat.analyzers.sharpe.get_analysis()

    total_ret   = ((final_value - CAPITAL) / CAPITAL) * 100
    max_dd      = dd_raw.get("max", {}).get("drawdown", 0.0)
    sharpe      = sharpe_raw.get("sharperatio", None)
    beats_nifty = total_ret > nifty_ret

    # ── Rebalance history table ──────────────────────────────
    print(f"\n\n  ── REBALANCE HISTORY ({len(strat.rebal_log)} months) "
          f"──────────────────────────")
    print(f"  {'Date':<13} {'Regime':<8} Portfolio")
    print("  " + "─" * 62)
    for r in strat.rebal_log:
        print(f"  {r['Date']:<13} {r['Regime']:<8} {r['Top4']}")

    # ── Performance summary ──────────────────────────────────
    print(f"\n{'='*65}")
    print("  PERFORMANCE SUMMARY — MOMENTUM ROTATION v1")
    print(f"{'='*65}")
    print(f"  Final Portfolio Value  : {fmt_inr(final_value)}")
    print(f"  Total Return %         : {total_ret:.2f}%")
    print(f"  Sharpe Ratio           : {f'{sharpe:.2f}' if sharpe else 'N/A'}")
    print(f"  Max Drawdown %         : {max_dd:.2f}%")
    print(f"  Total Rebalances       : {len(strat.rebal_log)}")
    print(f"  {'─'*57}")
    print(f"  Benchmark (NIFTY B&H)  : {nifty_ret:.2f}%  "
          f"{'✅ BEATEN' if beats_nifty else '❌ UNDERPERFORMS'}")
    print(f"{'='*65}")
    print(f"""
  NEXT IMPROVEMENTS FOR v2
  ────────────────────────
  1. Volatility-adjusted momentum (risk-parity weighting instead of equal weight)
  2. Add a 1-month reversal exclusion (skip stocks that spiked just this month)
  3. Sector-capping: max 2 stocks per sector to avoid concentration risk
""")

    # ── Save all output to results_15stock.txt ───────────────
    sys.stdout = tee.console        # restore normal stdout
    output_text = tee.get_text()

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        f.write(output_text)

    print(f"\n  ✅ Results saved to: {RESULTS_FILE}")
    print("  Close chart to exit.")

    # Plot the equity curve with buy/sell markers
    cerebro.plot(style="candlestick", barup="green", bardown="red")


if __name__ == "__main__":
    main()
