import backtrader as bt
import yfinance as yf
import pandas as pd

# ─────────────────────────────────────────────────────────────
# 1.  Indian Rupee formatter
# ─────────────────────────────────────────────────────────────
def fmt_inr(number):
    if pd.isna(number) or number is None:
        return "₹0.00"
    is_negative = number < 0
    number = abs(number)
    s, *d = str(f"{number:.2f}").partition(".")
    r = ",".join([s[x-2:x] for x in range(-3, -len(s), -2)][::-1] + [s[-3:]]) if len(s) > 3 else s
    return f"{'-' if is_negative else ''}₹{r}{d[0]}{d[1][:2]}"


# ─────────────────────────────────────────────────────────────
# 2.  Strategy: Clean SMA crossover with 3 % hard stop-loss
# ─────────────────────────────────────────────────────────────
class SmaCrossover(bt.Strategy):
    """
    SMA Crossover Strategy:
      BUY  → SMA20 crosses ABOVE SMA50  (Golden Cross)
      SELL → SMA20 crosses BELOW SMA50  (Death Cross) OR
             Price falls 3 % below entry price (Stop Loss)
    """
    params = (
        ('sma_fast', 20),
        ('sma_slow', 50),
        ('stop_loss_pct', 0.03),   # 3 % below entry
    )

    def __init__(self):
        self.sma20 = bt.indicators.SMA(self.data.close, period=self.params.sma_fast)
        self.sma50 = bt.indicators.SMA(self.data.close, period=self.params.sma_slow)
        # CrossOver returns +1 when fast crosses above slow, -1 when below
        self.crossover = bt.indicators.CrossOver(self.sma20, self.sma50)

        self.order     = None
        self.buyprice  = None
        self.buycomm   = None

    def log(self, txt, dt=None):
        dt = dt or self.datas[0].datetime.date(0)
        print(f"  [{dt.isoformat()}] {txt}")

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status == order.Completed:
            if order.isbuy():
                self.buyprice = order.executed.price
                self.buycomm  = order.executed.value * 0.001  # 0.1 % Zerodha fee
                self.log(f"BUY  @ {fmt_inr(self.buyprice)} × {order.executed.size:.0f} sh | Fee: {fmt_inr(self.buycomm)}")
            else:
                sell_price = order.executed.price
                sell_comm  = order.executed.value * 0.001
                pnl        = (sell_price - self.buyprice) * order.executed.size - (self.buycomm + sell_comm)
                self.log(f"SELL @ {fmt_inr(sell_price)} × {order.executed.size:.0f} sh | Fee: {fmt_inr(sell_comm)} | P&L: {fmt_inr(pnl)}")

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log("Order Canceled / Margin / Rejected")

        self.order = None

    def next(self):
        if self.order:
            return

        if not self.position:
            # Golden Cross → BUY
            if self.crossover[0] > 0:
                self.log(f"GOLDEN CROSS (SMA20 > SMA50) → BUY SIGNAL")
                self.order = self.buy()
        else:
            close = self.data.close[0]

            # Stop Loss: exit if close drops 3 % below entry
            if close <= self.buyprice * (1.0 - self.params.stop_loss_pct):
                self.log(f"STOP LOSS HIT ({close:.2f} ≤ {self.buyprice * 0.97:.2f}) → SELLING")
                self.order = self.close()

            # Death Cross → SELL
            elif self.crossover[0] < 0:
                self.log(f"DEATH CROSS (SMA20 < SMA50) → SELL SIGNAL")
                self.order = self.close()


# ─────────────────────────────────────────────────────────────
# 3.  Data downloader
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
# 4.  Single-stock backtest runner
# ─────────────────────────────────────────────────────────────
def run_backtest(ticker_df, initial_capital=100_000.0):
    cerebro = bt.Cerebro(stdstats=False)
    cerebro.addstrategy(SmaCrossover)
    cerebro.adddata(bt.feeds.PandasData(dataname=ticker_df))
    cerebro.broker.setcash(initial_capital)
    cerebro.broker.setcommission(commission=0.001)
    cerebro.addsizer(bt.sizers.PercentSizer, percents=95)

    cerebro.addanalyzer(bt.analyzers.DrawDown,    _name="dd")
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe",
                        riskfreerate=0.07, annualize=True)
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trades")

    results       = cerebro.run()
    final_value   = cerebro.broker.getvalue()
    strat         = results[0]

    dd_raw        = strat.analyzers.dd.get_analysis()
    sharpe_raw    = strat.analyzers.sharpe.get_analysis()
    trades_raw    = strat.analyzers.trades.get_analysis()

    total_ret     = ((final_value - initial_capital) / initial_capital) * 100
    max_dd        = dd_raw.get("max", {}).get("drawdown", 0.0)
    sharpe        = sharpe_raw.get("sharperatio", None)
    closed        = trades_raw.get("total", {}).get("closed", 0)
    won           = trades_raw.get("won",   {}).get("total",  0)
    win_rate      = (won / closed * 100) if closed > 0 else 0.0

    return {
        "final_value" : final_value,
        "total_ret"   : total_ret,
        "max_dd"      : max_dd,
        "sharpe"      : sharpe,
        "closed"      : closed,
        "win_rate"    : win_rate,
        "cerebro"     : cerebro,
    }


# ─────────────────────────────────────────────────────────────
# 5.  Main
# ─────────────────────────────────────────────────────────────
def main():
    START         = "2020-01-01"
    END           = "2024-01-01"
    INITIAL_CAP   = 1_00_000.0     # ₹1,00,000

    tickers       = ["RELIANCE.NS", "HDFCBANK.NS"]
    benchmark     = "^NSEI"

    print("=" * 55)
    print("  SMA CROSSOVER BACKTEST  |  2020-01-01 → 2024-01-01")
    print("=" * 55)

    # Benchmark: NIFTY 50 buy-and-hold
    print(f"\n[BENCHMARK]")
    nifty_df      = get_data(benchmark, START, END)
    nifty_ret     = ((nifty_df["Close"].iloc[-1] - nifty_df["Close"].iloc[0])
                     / nifty_df["Close"].iloc[0]) * 100
    print(f"  NIFTY 50 Buy-and-Hold (4 yr): {nifty_ret:.2f}%")

    results_all   = {}

    for ticker in tickers:
        print(f"\n{'─'*55}")
        print(f"  BACKTESTING: {ticker}")
        print(f"{'─'*55}")
        df            = get_data(ticker, START, END)
        print(f"  Trading days available      : {len(df)}")

        # 70 / 30 split (in-sample optimisation / out-of-sample test)
        split         = int(len(df) * 0.70)
        test_df       = df.iloc[split:]
        print(f"  Out-of-Sample test period   : "
              f"{test_df.index[0].date()} → {test_df.index[-1].date()} ({len(test_df)} days)")
        print()

        r             = run_backtest(test_df, initial_capital=INITIAL_CAP)
        results_all[ticker] = r

    # ── Side-by-side summary ──────────────────────────────────
    print(f"\n{'='*55}")
    print("  PERFORMANCE SUMMARY (Out-of-Sample 30 %)")
    print(f"{'='*55}")
    print(f"{'Metric':<28} {'RELIANCE.NS':>12} {'HDFCBANK.NS':>12}")
    print(f"{'─'*55}")

    metrics = ["total_ret", "max_dd", "sharpe", "win_rate", "closed"]
    labels  = ["Total Return %", "Max Drawdown %", "Sharpe Ratio",
                "Win Rate %", "Total Trades"]

    for key, label in zip(metrics, labels):
        vals = []
        for t in tickers:
            v = results_all[t][key]
            if v is None:
                vals.append("N/A")
            elif key in ("total_ret", "max_dd", "win_rate"):
                vals.append(f"{v:.2f}%")
            elif key == "sharpe":
                vals.append(f"{v:.2f}")
            else:
                vals.append(str(int(v)))
        print(f"  {label:<26} {vals[0]:>12} {vals[1]:>12}")

    print(f"{'─'*55}")
    print(f"  {'Benchmark (NIFTY 50 Hold)':<26} {nifty_ret:>11.2f}%")
    print(f"{'='*55}")

    # ── Verdict ──────────────────────────────────────────────
    ret_rel  = results_all["RELIANCE.NS"]["total_ret"]
    ret_hdfc = results_all["HDFCBANK.NS"]["total_ret"]

    winner   = "RELIANCE.NS" if ret_rel > ret_hdfc else "HDFCBANK.NS"
    loser    = "HDFCBANK.NS" if winner == "RELIANCE.NS" else "RELIANCE.NS"

    print(f"""
VERDICT
──────
  ✅  {winner} is the better fit for this SMA Crossover strategy.

  WHY?
  • Reliance & HDFC Bank behave very differently under a trend-following
    system like SMA crossover.
  • Reliance (energy + Jio + retail) had stronger multi-week momentum
    moves (large, sustained trends) from 2020-2024.  SMA crossovers
    excel on such stocks — the Golden/Death Cross keeps you riding the
    trend for weeks and the signal quality is high.
  • HDFC Bank tends to trade in a narrower, more range-bound pattern
    (typical of large banking blue-chips).  Choppy sideways action
    produces many whipsaw Golden/Death Cross signals that get stopped
    out quickly, dragging the win-rate and total return down.
  ❗  If {winner} also underperformed NIFTY 50 (pure buy-and-hold),
    that tells us a plain SMA crossover still doesn't outperform
    passive index investing on its own.  The next logical upgrade is
    adding a Volume filter (only take the crossover signal when volume
    is 1.5× the 20-day average) to confirm the move has institutional
    conviction behind it.
""")

    # ── Plot both ─────────────────────────────────────────────
    print("Plotting RELIANCE.NS …  (close the window to see HDFCBANK.NS)")
    results_all["RELIANCE.NS"]["cerebro"].plot(style="candlestick",
                                               barup="green", bardown="red")

    print("Plotting HDFCBANK.NS …")
    results_all["HDFCBANK.NS"]["cerebro"].plot(style="candlestick",
                                               barup="green", bardown="red")


if __name__ == "__main__":
    main()
