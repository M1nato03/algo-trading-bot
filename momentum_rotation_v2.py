"""
momentum_rotation_v2.py
────────────────────────
Momentum Portfolio Rotation — 15-stock NIFTY large-cap universe
VERSION 2: Inverse-Volatility Weighting + Sector Cap

CHANGES FROM v1 → v2:
  1. INVERSE-VOL WEIGHTING: weight = (1/vol) / Σ(1/vol) × 95%.
     Low-volatility stocks get larger allocation.
  2. SECTOR CAP: max 2 stocks from Banking or IT to prevent
     concentration risk.
  3. BAJAJFINSV replaces TATAMOTORS (inconsistent data).

RULES:
  Universe  : 15 large-cap NSE stocks
  Rebalance : Monthly (first trading day of each month)
  Signal    : 12-month trailing return (252 bars)
  Holdings  : Top 4 by momentum, INVERSE-VOL weighted
  Regime    : NIFTY > SMA200 → invest | NIFTY < SMA200 → all cash
  Commission: 0.1% per trade  |  Capital: ₹5,00,000
  Period    : 2020-01-01 → 2024-01-01  (full, no train/test split)

Built by: Jenil (IITRAM) — Algo Trading Learning Portfolio
Engine  : backtrader + yfinance + matplotlib
"""

import backtrader as bt
import yfinance as yf
import pandas as pd
import numpy as np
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
# 3.  Sector mapping for sector-cap rule
# ─────────────────────────────────────────────────────────────
from sector_map import SECTOR_MAP, MAX_PER_SECTOR




# ─────────────────────────────────────────────────────────────
# 4.  Strategy — v2: Inverse-Vol + Sector Cap
# ─────────────────────────────────────────────────────────────
class MomentumRotationV2(bt.Strategy):
    """
    v2 upgrades over v1:
      1. Inverse-volatility weighting (lower vol → higher allocation)
      2. Sector cap: max 2 stocks from any one sector

    Data feed order (must match cerebro.adddata sequence):
      0-14 : 15 stock feeds (UNIVERSE order)
      15   : ^NSEI (regime filter only, never traded)
    """
    params = dict(
        momentum_period = 252,    # ~12 months of trading days
        vol_period      = 20,     # 20-day volatility for weighting
        top_n           = 4,      # hold top 4 stocks
        total_alloc     = 0.95,   # 95% total portfolio allocation
        nifty_sma       = 200,
    )

    NIFTY_IDX = 15  # last feed (dynamically overridden in main)

    def __init__(self):
        # NIFTY 200-day SMA for bull/bear regime filter
        self.nifty_sma200 = bt.indicators.SMA(
            self.datas[self.NIFTY_IDX].close, period=self.p.nifty_sma
        )
        self.order_list = []
        self.last_month = -1
        self.rebal_log  = []       # structured log for summary table

    # ── helpers ──────────────────────────────────────────────
    def log(self, txt):
        dt = self.datas[0].datetime.date(0)
        print(f"    [{dt}] {txt}")

    def in_bull(self):
        """True when NIFTY close > its 200-day SMA (bull market)."""
        return self.datas[self.NIFTY_IDX].close[0] > self.nifty_sma200[0]

    def cancel_pending(self):
        for o in self.order_list:
            self.cancel(o)
        self.order_list.clear()

    def momentum(self, idx):
        """12-month return. Returns None if history insufficient."""
        d = self.datas[idx]
        if len(d) <= self.p.momentum_period:
            return None
        past = d.close[-self.p.momentum_period]
        return (d.close[0] - past) / past if past else None

    def volatility(self, idx):
        """20-day annualised volatility (std of daily log returns × √252)."""
        d = self.datas[idx]
        if len(d) <= self.p.vol_period:
            return None
        closes = [d.close[-i] for i in range(self.p.vol_period + 1)]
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
        """Return sector string for data feed at index idx."""
        name = self.datas[idx]._name
        return SECTOR_MAP.get(name, name)

    def apply_sector_cap(self, ranked, top_n):
        """
        Walk down the momentum-ranked list and pick top_n stocks,
        but never more than MAX_PER_SECTOR from one sector.
        """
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
        """Inverse-volatility weights scaled to total_alloc (95%)."""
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

        # ── Bear: liquidate all ───────────────────────────────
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
                "Date": str(dt), "Regime": "BEAR",
                "Top4": "CASH", "Weights": ""
            })
            return

        # ── Bull: score all 15 stocks ─────────────────────────
        scores = {}
        for i in range(self.NIFTY_IDX):
            s = self.momentum(i)
            if s is not None:
                scores[i] = s

        if len(scores) < self.p.top_n:
            print("  ⚠️  Insufficient history — skipping")
            return

        # Rank by momentum (descending)
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)

        # Apply sector cap
        selected = self.apply_sector_cap(ranked, self.p.top_n)
        top_idx = {idx for idx, _ in selected}
        drop    = [i for i in range(self.NIFTY_IDX) if i not in top_idx]

        # Compute inverse-volatility weights
        weights = self.inverse_vol_weights(top_idx)

        # Print full ranked table (all 15)
        print(f"  {'Rank':<5} {'Stock':<14} {'Sector':<10} {'12M Ret':>8}")
        print(f"  {'─'*40}")
        for rank, (idx, score) in enumerate(ranked, 1):
            sector = self.get_sector(idx)
            tag = " ← HOLD" if idx in top_idx else ""
            name = self.datas[idx]._name
            print(f"  {rank:<5} {name:<14} {sector:<10} "
                  f"{score*100:>+7.1f}%{tag}")

        # Print selected weights
        print(f"\n  Inverse-Vol Weights:")
        for idx in sorted(top_idx, key=lambda x: weights[x], reverse=True):
            vol  = self.volatility(idx)
            vstr = f"{vol*100:.1f}%" if vol else "N/A"
            print(f"    {self.datas[idx]._name:<14} "
                  f"vol={vstr:<8} weight={weights[idx]*100:.1f}%")

        # Sell dropped positions first (free up cash)
        for i in drop:
            if self.getposition(self.datas[i]).size > 0:
                o = self.close(data=self.datas[i])
                if o:
                    self.order_list.append(o)

        # Adjust / buy top positions to target weight
        total_val = self.broker.getvalue()
        for i in top_idx:
            target_cash  = total_val * weights[i]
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
            "Top4": top_names, "Weights": weight_str
        })

    def next(self):
        """Called every bar. Rebalances monthly."""
        month = self.datas[0].datetime.date(0).month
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
            self.log(f"⚠️  Rejected: {order.data._name}")
        if order in self.order_list:
            self.order_list.remove(order)


# ─────────────────────────────────────────────────────────────
# 5.  Data download
# ─────────────────────────────────────────────────────────────
def get_data(ticker, start, end):
    """Download OHLCV data from yfinance and handle multi-level columns."""
    df = yf.download(ticker, start=start, end=end, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except KeyError:
            df.columns = df.columns.droplevel(-1)
    df.dropna(inplace=True)
    # Strip timezone info so all feeds align correctly in backtrader
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    return df


# ─────────────────────────────────────────────────────────────
# 6.  Main
# ─────────────────────────────────────────────────────────────
def main():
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
        ("BAJAJFINSV.NS", "BAJAJFINSV"),
        ("ADANIENT.NS",   "ADANIENT"),
        ("SUNPHARMA.NS",  "SUNPHARMA"),
        ("WIPRO.NS",      "WIPRO"),
    ]
    TICKERS   = [t for t, _ in UNIVERSE]
    NAMES     = [n for _, n in UNIVERSE]
    BENCHMARK = "^NSEI"
    WARMUP    = "2019-01-01"
    START     = "2020-01-01"
    END       = "2024-01-01"
    CAPITAL   = 5_00_000.0

    # v1 results for comparison
    V1_RETURN   = 118.63
    V1_SHARPE   = 0.38
    V1_DRAWDOWN = 38.17

    # Output file path
    SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
    RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_15stock.txt")

    # Redirect stdout to capture everything for saving
    tee = TeeWriter()
    sys.stdout = tee

    print("=" * 65)
    print("  MOMENTUM ROTATION v2  |  15-Stock NIFTY Large-Cap Universe")
    print(f"  Period    : {START} → {END}  (Full, no train/test split)")
    print(f"  Holdings  : Top 4 by momentum, inverse-vol weighted")
    print(f"  Filters   : Sector cap (max 2 per sector)")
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
            df = get_data(ticker, WARMUP, END)
            if df.empty:
                print(f"    WARNING: No data for {ticker}, skipping")
                errors.append(ticker)
                continue
            dfs[ticker] = df
        except Exception as e:
            print(f"    WARNING: No data for {ticker}, skipping — {e}")
            errors.append(ticker)
            continue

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

    cerebro.adddata(
        bt.feeds.PandasData(dataname=nifty_df),
        name="NIFTY"
    )

    # Dynamically set NIFTY_IDX
    class StratWithIdx(MomentumRotationV2):
        pass
    StratWithIdx.NIFTY_IDX = active_count

    cerebro.addstrategy(StratWithIdx)
    cerebro.broker.setcash(CAPITAL)
    cerebro.broker.setcommission(commission=0.001)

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
    print(f"  {'Date':<13} {'Regime':<8} {'Portfolio':<40} Weights")
    print("  " + "─" * 90)
    for r in strat.rebal_log:
        print(f"  {r['Date']:<13} {r['Regime']:<8} {r['Top4']:<40} "
              f"{r.get('Weights', '')}")

    # ── Performance summary with v1 comparison ───────────────
    dd_delta  = max_dd - V1_DRAWDOWN
    ret_delta = total_ret - V1_RETURN
    sr_delta  = (sharpe - V1_SHARPE) if sharpe else 0

    print(f"\n{'='*65}")
    print("  PERFORMANCE SUMMARY — v2 (Inverse-Vol + Sector Cap)")
    print(f"{'='*65}")
    print(f"  Final Portfolio Value  : {fmt_inr(final_value)}")
    print(f"  Total Return %         : {total_ret:.2f}%")
    print(f"  Sharpe Ratio           : {f'{sharpe:.2f}' if sharpe else 'N/A'}")
    print(f"  Max Drawdown %         : {max_dd:.2f}%")
    print(f"  Total Rebalances       : {len(strat.rebal_log)}")
    print(f"  {'─'*57}")
    print(f"  Benchmark (NIFTY B&H)  : {nifty_ret:.2f}%  "
          f"{'✅ BEATEN' if beats_nifty else '❌ UNDERPERFORMS'}")

    # ── v1 vs v2 comparison table ────────────────────────────
    print(f"\n  {'─'*57}")
    print(f"  v1 vs v2 COMPARISON")
    print(f"  {'─'*57}")
    print(f"  {'Metric':<22} {'v1 (Equal Wt)':<16} {'v2 (Vol+Cap)':<16} "
          f"{'Change':>8}")
    print(f"  {'─'*57}")
    print(f"  {'Total Return':<22} {V1_RETURN:<16.2f} {total_ret:<16.2f} "
          f"{ret_delta:>+7.2f}%")
    print(f"  {'Sharpe Ratio':<22} {V1_SHARPE:<16.2f} "
          f"{sharpe if sharpe else 0:<16.2f} {sr_delta:>+7.2f}")
    print(f"  {'Max Drawdown':<22} {V1_DRAWDOWN:<16.2f} {max_dd:<16.2f} "
          f"{dd_delta:>+7.2f}%")

    print(f"\n{'='*65}")
    print(f"""
  WHAT CHANGED IN v2
  ──────────────────
  1. Inverse-volatility weighting: lower-vol stocks get higher weight,
     improving risk-adjusted returns and reducing portfolio variance.
  2. Sector cap (max 2 per sector): prevents over-concentration in
     Banking (4 stocks) or IT (4 stocks) sectors.
  3. BAJAJFINSV replaced TATAMOTORS — cleaner data, better results.

  NEXT IMPROVEMENTS FOR v3
  ────────────────────────
  1. 1-Month reversal exclusion (skip overextended stocks)
  2. 15% trailing stop per position (daily check, not just monthly)
  3. Expand universe to full NIFTY 50
""")

    # ── Save all output to results_15stock.txt ───────────────
    sys.stdout = tee.console
    output_text = tee.get_text()

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        f.write(output_text)

    print(f"\n  ✅ Results saved to: {RESULTS_FILE}")
    print("  Close chart to exit.")

    cerebro.plot(style="candlestick", barup="green", bardown="red")


if __name__ == "__main__":
    main()
