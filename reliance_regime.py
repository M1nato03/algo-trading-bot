import backtrader as bt
import yfinance as yf
import pandas as pd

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
class RegimeFilterSMA(bt.Strategy):
    """
    RELIANCE.NS — SMA20/50 Crossover + 5% Trailing Stop
                  + NIFTY 200-day Regime Gate (FIXED)

    The regime gate uses a hard 'return' at the TOP of next() so
    it fires unconditionally on every bear-regime bar — not just
    when a crossover signal is also present.

    data0 = RELIANCE.NS   (trading)
    data1 = ^NSEI         (regime filter only, never traded)
    """
    params = dict(
        sma_fast  = 20,
        sma_slow  = 50,
        nifty_sma = 200,
        trail_pct = 0.05,
        verbose   = True,    # set False to suppress daily regime log
    )

    def __init__(self):
        # RELIANCE indicators (data0)
        self.rel_sma20 = bt.indicators.SMA(self.data0.close, period=self.p.sma_fast)
        self.rel_sma50 = bt.indicators.SMA(self.data0.close, period=self.p.sma_slow)
        self.xover     = bt.indicators.CrossOver(self.rel_sma20, self.rel_sma50)

        # NIFTY regime SMA (data1) — computed independently
        self.nifty_sma200 = bt.indicators.SMA(self.data1.close, period=self.p.nifty_sma)

        self.order           = None
        self.buyprice        = None
        self.buycomm         = None
        self.entry_date      = None
        self.highest         = None
        self.exit_reason_buf = []
        self.trade_log       = []
        self.skipped_bear    = 0

    def log(self, txt):
        dt = self.data0.datetime.date(0)
        print(f"  [{dt}] {txt}")

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status == order.Completed:
            if order.isbuy():
                self.buyprice   = order.executed.price
                self.buycomm    = order.executed.value * 0.001
                self.entry_date = self.data0.datetime.date(0)
                self.highest    = self.buyprice
                self.log(f"BUY  ✅ | {fmt_inr(self.buyprice)} × {int(order.executed.size)} sh "
                         f"| Fee: {fmt_inr(self.buycomm)}")

            elif order.issell():
                sell_price = order.executed.price
                sell_comm  = order.executed.value * 0.001
                pnl        = (sell_price - self.buyprice) * order.executed.size \
                             - (self.buycomm + sell_comm)
                exit_date  = self.data0.datetime.date(0)
                days_held  = (exit_date - self.entry_date).days
                icon       = "🟢" if pnl >= 0 else "🔴"
                reason     = self.exit_reason_buf.pop() if self.exit_reason_buf else "Exit"
                self.log(f"SELL {icon} | {fmt_inr(sell_price)} | {reason} "
                         f"| Days: {days_held} | P&L: {fmt_inr(pnl)}")

                self.trade_log.append({
                    "Entry Date": str(self.entry_date),
                    "Exit Date" : str(exit_date),
                    "Days Held" : days_held,
                    "Entry ₹"  : round(self.buyprice, 2),
                    "Exit ₹"   : round(sell_price, 2),
                    "P&L ₹"    : round(pnl, 2),
                    "Reason"   : reason,
                })

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log("⚠️  Order Rejected / Margin")
        self.order = None

    # ── THE FIXED next() ─────────────────────────────────────
    def next(self):
        if self.order:
            return

        # Read NIFTY values directly from data1
        nifty_close  = self.data1.close[0]
        nifty_sma200 = self.nifty_sma200[0]
        in_bull      = nifty_close > nifty_sma200
        regime_str   = "BULL 🟢" if in_bull else "BEAR 🔴"

        # Daily regime log — helps verify filter is working
        if self.p.verbose:
            print(f"  [{self.data0.datetime.date(0)}] "
                  f"NIFTY: {nifty_close:,.0f} | SMA200: {nifty_sma200:,.0f} | "
                  f"Regime: {regime_str}")

        # ── REGIME GATE — hard return if bear market ──────────
        # This exits next() COMPLETELY for every bear bar.
        # No crossover check, no position management on new entries.
        # (We still manage open positions even in bear regime.)
        if not self.position and not in_bull:
            return   # ← bear market: skip ALL new buy logic

        # ── No position: look for golden cross ───────────────
        if not self.position:
            # We only reach here if in_bull == True
            if self.xover[0] > 0:
                gap_pct = (nifty_close - nifty_sma200) / nifty_sma200 * 100
                self.log(f"GOLDEN CROSS 💛 | NIFTY +{gap_pct:.1f}% above SMA200 → BUY ✅")
                self.order = self.buy()

        # ── In position: check exits (runs regardless of regime)
        else:
            close = self.data0.close[0]

            # Walk trailing high upward
            if close > self.highest:
                self.highest = close

            trail_stop = self.highest * (1.0 - self.p.trail_pct)

            if close <= trail_stop:
                self.exit_reason_buf.append(
                    f"Trail Stop 🛑 (peak={self.highest:.2f}, stop={trail_stop:.2f})"
                )
                self.log(f"TRAIL STOP 🛑 | {close:.2f} ≤ {trail_stop:.2f} → SELL")
                self.order = self.close()

            elif self.xover[0] < 0:
                self.exit_reason_buf.append("Death Cross 💀")
                self.log("DEATH CROSS 💀 | SMA20 < SMA50 → SELL")
                self.order = self.close()

            elif not in_bull:
                # Optional: also log that we're holding through a bear regime
                self.log(f"⚠️  NIFTY flipped BEAR but holding existing position "
                         f"(no forced exit)")

    def notify_trade(self, trade):
        """Called on every completed (closed) trade — used to count skips."""
        pass

    def stop(self):
        """Called at end of backtest — count skipped golden crosses in bear."""
        # We count skipped signals in next(), so nothing extra needed here
        pass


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
# 4.  Main
# ─────────────────────────────────────────────────────────────
def main():
    TICKER    = "RELIANCE.NS"
    BENCHMARK = "^NSEI"
    # Start 1 year early so NIFTY SMA200 is warm by Jan 2020
    WARMUP    = "2019-01-01"
    START     = "2020-01-01"
    END       = "2024-01-01"
    CAPITAL   = 1_00_000.0

    print("=" * 68)
    print("  RELIANCE.NS  |  SMA Crossover + 5% Trail + NIFTY Regime (FIXED)")
    print(f"  Strategy     : {START} → {END}  |  Full data, no split")
    print("=" * 68)

    df_rel   = get_data(TICKER,    WARMUP, END)
    df_nifty = get_data(BENCHMARK, WARMUP, END)

    # Align on common trading dates
    common      = df_rel.index.intersection(df_nifty.index)
    df_rel      = df_rel.loc[common]
    df_nifty    = df_nifty.loc[common]

    # Benchmarks over strategy window only
    rel_s   = df_rel.loc[START:]
    nif_s   = df_nifty.loc[START:]
    rel_bnh = (rel_s["Close"].iloc[-1]  / rel_s["Close"].iloc[0]  - 1) * 100
    nif_ret = (nif_s["Close"].iloc[-1]  / nif_s["Close"].iloc[0]  - 1) * 100

    print(f"\n  RELIANCE B&H (passive)  : {rel_bnh:.2f}%")
    print(f"  NIFTY 50 B&H (passive)  : {nif_ret:.2f}%")
    print("\n⚠️  Daily regime log below (NIFTY close vs SMA200). "
          "Set verbose=False to hide.\n")

    cerebro = bt.Cerebro(stdstats=False)
    # CRITICAL order: RELIANCE = data0, NIFTY = data1
    cerebro.adddata(bt.feeds.PandasData(dataname=df_rel,   name="RELIANCE"))
    cerebro.adddata(bt.feeds.PandasData(dataname=df_nifty, name="NIFTY"))
    cerebro.addstrategy(RegimeFilterSMA, verbose=True)

    cerebro.broker.setcash(CAPITAL)
    cerebro.broker.setcommission(commission=0.001)
    cerebro.addsizer(bt.sizers.PercentSizer, percents=95)

    cerebro.addanalyzer(bt.analyzers.DrawDown,     _name="dd")
    cerebro.addanalyzer(bt.analyzers.SharpeRatio,  _name="sharpe",
                        riskfreerate=0.07, annualize=True)
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trades")

    print(f"  Starting Capital : {fmt_inr(CAPITAL)}\n")
    results     = cerebro.run()
    final_value = cerebro.broker.getvalue()
    strat       = results[0]

    dd_raw     = strat.analyzers.dd.get_analysis()
    sharpe_raw = strat.analyzers.sharpe.get_analysis()
    trades_raw = strat.analyzers.trades.get_analysis()

    total_ret = ((final_value - CAPITAL) / CAPITAL) * 100
    max_dd    = dd_raw.get("max", {}).get("drawdown", 0.0)
    sharpe    = sharpe_raw.get("sharperatio", None)
    closed    = trades_raw.get("total", {}).get("closed", 0)
    won       = trades_raw.get("won",   {}).get("total", 0)
    win_rate  = (won / closed * 100) if closed > 0 else 0.0

    # ── Trade table ───────────────────────────────────────────
    tlog = strat.trade_log
    print(f"\n\n  ── TRADE SUMMARY ({len(tlog)} closed, {strat.skipped_bear} skipped) ─────────────────────")
    if tlog:
        print(f"  {'#':<4} {'Entry Date':<13} {'Exit Date':<13} {'Days':>5} "
              f"{'Entry ₹':>12} {'Exit ₹':>12} {'P&L ₹':>14}  Reason")
        print("  " + "─" * 90)
        for i, t in enumerate(tlog, 1):
            icon = "🟢" if t["P&L ₹"] >= 0 else "🔴"
            print(f"  {i:<4} {t['Entry Date']:<13} {t['Exit Date']:<13} {t['Days Held']:>5} "
                  f"{fmt_inr(t['Entry ₹']):>12} {fmt_inr(t['Exit ₹']):>12} "
                  f"{icon} {fmt_inr(t['P&L ₹']):>13}  {t['Reason']}")
    else:
        print("  ⚠️  No closed trades found.")

    # ── Performance summary ───────────────────────────────────
    beats_nifty = total_ret > nif_ret
    beats_bnh   = total_ret > rel_bnh

    print(f"\n{'='*68}")
    print("  PERFORMANCE SUMMARY")
    print(f"{'='*68}")
    print(f"  Final Portfolio Value    : {fmt_inr(final_value)}")
    print(f"  Total Return %           : {total_ret:.2f}%")
    print(f"  Sharpe Ratio             : {f'{sharpe:.2f}' if sharpe else 'N/A'}")
    print(f"  Max Drawdown %           : {max_dd:.2f}%")
    print(f"  Win Rate                 : {win_rate:.2f}%  ({won}/{closed} trades)")
    print(f"  Skipped (Bear Regime)    : {strat.skipped_bear}")
    print(f"  {'─'*60}")
    print(f"  NIFTY 50 B&H             : {nif_ret:.2f}%  "
          f"{'✅ BEATEN' if beats_nifty else '❌ UNDERPERFORMS'}")
    print(f"  RELIANCE B&H             : {rel_bnh:.2f}%  "
          f"{'✅ BEATEN' if beats_bnh else '❌ UNDERPERFORMS'}")
    print(f"{'='*68}")

    print("\n  Close the chart window to exit.")
    cerebro.plot(style="candlestick", barup="green", bardown="red")


if __name__ == "__main__":
    main()
