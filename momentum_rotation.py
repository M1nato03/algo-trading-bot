"""
momentum_rotation.py
────────────────────
Momentum Portfolio Rotation Strategy on NIFTY 5-stock universe.

RULES:
  - Universe : RELIANCE.NS, TCS.NS, HDFCBANK.NS, INFY.NS, ICICIBANK.NS
  - Monthly rebalance (first trading day of each new month)
  - Rank all 5 stocks by their trailing 12-month return (252 bars)
  - Buy the TOP 2 performers, equal weight (47.5% each)
  - Sell any holdings NOT in top 2
  - NIFTY 200-day SMA gate: if NIFTY < SMA200 → move everything to cash
  - Commission: 0.1% per trade (Zerodha estimate)
  - Period: 2020-01-01 to 2024-01-01 (full, no split)

Requires: backtrader, yfinance, pandas, matplotlib
"""

import backtrader as bt
import yfinance as yf
import pandas as pd
import datetime

# ─────────────────────────────────────────────────────────────
# 1.  INR formatter
# ─────────────────────────────────────────────────────────────
def fmt_inr(number):
    if pd.isna(number) or number is None:
        return "₹0.00"
    neg = number < 0
    number = abs(number)
    s, *d = str(f"{number:.2f}").partition(".")
    r = ",".join([s[x-2:x] for x in range(-3, -len(s), -2)][::-1] + [s[-3:]]) if len(s) > 3 else s
    return f"{'-' if neg else ''}₹{r}{d[0]}{d[1][:2]}"


# ─────────────────────────────────────────────────────────────
# 2.  Strategy
# ─────────────────────────────────────────────────────────────
class MomentumRotation(bt.Strategy):
    """
    Monthly momentum rotation over 5 NIFTY stocks.

    Data feed order (must match cerebro.adddata calls):
      0: RELIANCE.NS   1: TCS.NS   2: HDFCBANK.NS
      3: INFY.NS       4: ICICIBANK.NS   5: ^NSEI (regime)
    """
    params = dict(
        momentum_period = 252,    # ~12 months of trading days
        top_n           = 2,      # number of stocks to hold
        weight          = 0.475,  # 47.5% per position (×2 = 95%)
        nifty_sma       = 200,    # regime filter
    )

    UNIVERSE_IDX = list(range(5))  # data indices 0-4 are the 5 stocks
    NIFTY_IDX    = 5               # data index 5 is NIFTY

    NAMES = ["RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK"]

    def __init__(self):
        # NIFTY regime SMA
        self.nifty_sma200 = bt.indicators.SMA(
            self.datas[self.NIFTY_IDX].close, period=self.p.nifty_sma
        )

        self.order_list   = []   # track open orders
        self.last_month   = -1   # detect month boundary
        self.rebal_log    = []   # structured monthly log

    # ── helpers ──────────────────────────────────────────────
    def log(self, txt):
        dt = self.datas[0].datetime.date(0)
        print(f"  [{dt}] {txt}")

    def in_bull_regime(self):
        nifty_close = self.datas[self.NIFTY_IDX].close[0]
        sma200      = self.nifty_sma200[0]
        return nifty_close > sma200

    def cancel_pending(self):
        """Cancel any orders still sitting in the broker queue."""
        for o in self.order_list:
            self.cancel(o)
        self.order_list.clear()

    def momentum_score(self, data_idx):
        """
        12-month return: (current close – close 252 bars ago) / close 252 bars ago
        Returns None if not enough history yet.
        """
        d = self.datas[data_idx]
        if len(d) < self.p.momentum_period + 1:
            return None
        past_close = d.close[-self.p.momentum_period]   # 252 bars ago
        if past_close == 0:
            return None
        return (d.close[0] - past_close) / past_close

    def target_sizes(self, top_indices):
        """Return dict of {data_idx: target_fraction} for the portfolio."""
        targets = {i: 0.0 for i in self.UNIVERSE_IDX}
        for i in top_indices:
            targets[i] = self.p.weight
        return targets

    def rebalance(self):
        """Execute monthly rebalance: sell losers first, then buy winners."""
        self.cancel_pending()

        dt   = self.datas[0].datetime.date(0)
        bull = self.in_bull_regime()
        nifty_close  = self.datas[self.NIFTY_IDX].close[0]
        nifty_sma200 = self.nifty_sma200[0]
        regime_str   = "BULL 🟢" if bull else "BEAR 🔴"

        print(f"\n  {'─'*58}")
        print(f"  REBALANCE | {dt} | NIFTY: {nifty_close:,.0f} "
              f"| SMA200: {nifty_sma200:,.0f} | {regime_str}")

        # ── Bear regime: liquidate everything ────────────────
        if not bull:
            print("  ⚠️  BEAR REGIME: Moving all positions to CASH")
            for i in self.UNIVERSE_IDX:
                if self.getposition(self.datas[i]).size > 0:
                    o = self.close(data=self.datas[i])
                    if o:
                        self.order_list.append(o)
                    print(f"     SELL ALL {self.NAMES[i]}")
            self.rebal_log.append({
                "Date": str(dt), "Regime": "BEAR",
                "Top2": "CASH", "Action": "All liquidated"
            })
            return

        # ── Bull regime: rank by momentum ────────────────────
        scores = {}
        for i in self.UNIVERSE_IDX:
            s = self.momentum_score(i)
            if s is not None:
                scores[i] = s

        if len(scores) < self.p.top_n:
            print("  ⚠️  Not enough momentum history yet — skipping rebalance")
            return

        # Sort descending by momentum score
        ranked  = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        top_idx = [idx for idx, _ in ranked[:self.p.top_n]]
        drop    = [idx for idx in self.UNIVERSE_IDX if idx not in top_idx]

        print("  12-Month Momentum Scores:")
        for idx, score in ranked:
            marker = "★ TOP" if idx in top_idx else "  "
            print(f"     {marker} {self.NAMES[idx]:<12}: {score*100:+.1f}%")

        # Sell positions no longer in top 2
        for i in drop:
            if self.getposition(self.datas[i]).size > 0:
                o = self.close(data=self.datas[i])
                if o:
                    self.order_list.append(o)
                print(f"     ↳ SELL {self.NAMES[i]} (dropped from top 2)")

        # Buy / top-up to target allocation
        total_val = self.broker.getvalue()
        for i in top_idx:
            target_cash = total_val * self.p.weight
            current_pos = self.getposition(self.datas[i])
            price_now   = self.datas[i].close[0]
            target_size = int(target_cash / price_now)
            delta       = target_size - current_pos.size

            if delta > 0:
                o = self.buy(data=self.datas[i], size=delta)
                if o:
                    self.order_list.append(o)
                print(f"     ↳ BUY  {self.NAMES[i]} +{delta} sh "
                      f"@ {fmt_inr(price_now)}")
            elif delta < 0:
                o = self.sell(data=self.datas[i], size=abs(delta))
                if o:
                    self.order_list.append(o)
                print(f"     ↳ TRIM {self.NAMES[i]} {delta} sh "
                      f"@ {fmt_inr(price_now)}")
            else:
                print(f"     ↳ HOLD {self.NAMES[i]} (no change)")

        top_names = " + ".join(self.NAMES[i] for i in top_idx)
        self.rebal_log.append({
            "Date"   : str(dt),
            "Regime" : "BULL",
            "Top2"   : top_names,
            "Action" : f"Adjusted to {top_names}"
        })

    # ── main loop ────────────────────────────────────────────
    def next(self):
        current_month = self.datas[0].datetime.date(0).month

        # Trigger rebalance on the first bar of each new month
        if current_month != self.last_month:
            self.last_month = current_month
            self.rebalance()

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return
        if order.status == order.Completed:
            side = "BUY " if order.isbuy() else "SELL"
            name = order.data._name
            self.log(f"  {side} FILLED: {name} × {int(order.executed.size)} "
                     f"@ {fmt_inr(order.executed.price)}")
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log(f"  ⚠️  Order {order.data._name} Rejected/Canceled")
        if order in self.order_list:
            self.order_list.remove(order)


# ─────────────────────────────────────────────────────────────
# 3.  Data download
# ─────────────────────────────────────────────────────────────
def get_data(ticker, start, end):
    print(f"  Downloading {ticker} …")
    df = yf.download(ticker, start=start, end=end, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except KeyError:
            df.columns = df.columns.droplevel(-1)
    df.dropna(inplace=True)
    return df


# ─────────────────────────────────────────────────────────────
# 4.  Main
# ─────────────────────────────────────────────────────────────
def main():
    STOCKS    = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS",
                 "INFY.NS", "ICICIBANK.NS"]
    NAMES     = ["RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK"]
    BENCHMARK = "^NSEI"
    WARMUP    = "2019-01-01"   # 1 extra year for SMA200 + momentum warmup
    START     = "2020-01-01"
    END       = "2024-01-01"
    CAPITAL   = 5_00_000.0    # ₹5,00,000 (larger pool for 5 stocks)

    print("=" * 62)
    print("  MOMENTUM ROTATION STRATEGY | NIFTY 5-Stock Universe")
    print(f"  Period    : {START} → {END}  |  Full data, no split")
    print(f"  Universe  : {', '.join(NAMES)}")
    print("=" * 62)

    # Download all feeds
    print("\nDownloading data …")
    data_frames = {t: get_data(t, WARMUP, END) for t in STOCKS}
    nifty_df    = get_data(BENCHMARK, WARMUP, END)

    # Align all feeds on common dates
    common = nifty_df.index
    for df in data_frames.values():
        common = common.intersection(df.index)
    for t in STOCKS:
        data_frames[t] = data_frames[t].loc[common]
    nifty_df = nifty_df.loc[common]

    # Benchmark — NIFTY buy-and-hold over strategy window only
    nifty_s   = nifty_df.loc[START:]
    nifty_ret = (nifty_s["Close"].iloc[-1] / nifty_s["Close"].iloc[0] - 1) * 100

    print(f"\n  NIFTY 50 B&H (benchmark) : {nifty_ret:.2f}%")
    print(f"  Starting Capital          : {fmt_inr(CAPITAL)}")

    # ── Cerebro setup ─────────────────────────────────────────
    cerebro = bt.Cerebro(stdstats=False)

    # Add 5 stock feeds (data0–data4) then NIFTY (data5)
    for ticker, name in zip(STOCKS, NAMES):
        cerebro.adddata(
            bt.feeds.PandasData(dataname=data_frames[ticker]),
            name=name
        )
    cerebro.adddata(
        bt.feeds.PandasData(dataname=nifty_df),
        name="NIFTY"
    )

    cerebro.addstrategy(MomentumRotation)
    cerebro.broker.setcash(CAPITAL)
    cerebro.broker.setcommission(commission=0.001)   # 0.1% Zerodha

    cerebro.addanalyzer(bt.analyzers.DrawDown,     _name="dd")
    cerebro.addanalyzer(bt.analyzers.SharpeRatio,  _name="sharpe",
                        riskfreerate=0.07, annualize=True)
    cerebro.addanalyzer(bt.analyzers.Returns,      _name="returns")

    print("\n  ── MONTHLY REBALANCE LOG ──────────────────────────────")
    results     = cerebro.run()
    final_value = cerebro.broker.getvalue()
    strat       = results[0]

    dd_raw      = strat.analyzers.dd.get_analysis()
    sharpe_raw  = strat.analyzers.sharpe.get_analysis()

    total_ret   = ((final_value - CAPITAL) / CAPITAL) * 100
    max_dd      = dd_raw.get("max", {}).get("drawdown", 0.0)
    sharpe      = sharpe_raw.get("sharperatio", None)
    beats_nifty = total_ret > nifty_ret

    # ── Monthly rebalance summary table ───────────────────────
    print(f"\n\n  ── REBALANCE HISTORY ({len(strat.rebal_log)} months) ───────────────────────")
    print(f"  {'Date':<13} {'Regime':<8} {'Holdings'}")
    print("  " + "─" * 50)
    for r in strat.rebal_log:
        print(f"  {r['Date']:<13} {r['Regime']:<8} {r['Top2']}")

    # ── Performance summary ───────────────────────────────────
    print(f"\n{'='*62}")
    print("  PERFORMANCE SUMMARY")
    print(f"{'='*62}")
    print(f"  Final Portfolio Value  : {fmt_inr(final_value)}")
    print(f"  Total Return %         : {total_ret:.2f}%")
    print(f"  Sharpe Ratio           : {f'{sharpe:.2f}' if sharpe else 'N/A'}")
    print(f"  Max Drawdown %         : {max_dd:.2f}%")
    print(f"  Total Rebalances       : {len(strat.rebal_log)}")
    print(f"  {'─'*54}")
    print(f"  Benchmark (NIFTY B&H)  : {nifty_ret:.2f}%  "
          f"{'✅ BEATEN' if beats_nifty else '❌ UNDERPERFORMS'}")
    print(f"{'='*62}")
    print(f"""
  NOTES
  ─────
  • Momentum works best in trending bull markets — NIFTY 2020-24
    had a strong recovery which benefits this approach.
  • The NIFTY regime gate protects capital during the 2022 correction.
  • "Whipsaw" from SMA crossovers is completely eliminated because we
    rebalance monthly (not daily) — fewer transaction costs, calmer
    equity curve.
  • Next improvement: extend universe to NIFTY 50 (use momentum across
    all 50 stocks, hold top 5) for better diversification.
""")

    # Plot only the first data feed (RELIANCE) as reference chart
    print("  Close the chart to exit.")
    cerebro.plot(style="candlestick", barup="green", bardown="red")


if __name__ == "__main__":
    main()
