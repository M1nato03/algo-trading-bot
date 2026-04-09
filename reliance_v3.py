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
class RelV3(bt.Strategy):
    """
    RELIANCE.NS  –  SMA Crossover  +  Volume (1.1x)  +  RSI Band

    BUY  →  SMA20 crosses above SMA50
            AND Volume >= 1.1 × 20-day avg volume  (soft confirmation)
            AND 45 <= RSI(14) <= 65               (momentum sweet-spot)

    SELL →  SMA20 crosses below SMA50  (Death Cross)
         OR Close falls 3% below entry  (Hard Stop Loss)
    """
    params = dict(
        sma_fast      = 20,
        sma_slow      = 50,
        rsi_period    = 14,
        rsi_low       = 45,   # RSI must be AT LEAST this (not oversold/emerging)
        rsi_high      = 65,   # RSI must be BELOW this (not already overbought)
        vol_period    = 20,   # rolling window for average volume
        vol_mult      = 1.1,  # volume must be 1.1x above its rolling average
        stop_loss_pct = 0.03, # 3% hard stop per trade
    )

    def __init__(self):
        self.sma20     = bt.indicators.SMA(self.data.close,  period=self.p.sma_fast)
        self.sma50     = bt.indicators.SMA(self.data.close,  period=self.p.sma_slow)
        self.rsi       = bt.indicators.RSI(self.data.close,  period=self.p.rsi_period)
        self.vol_ma    = bt.indicators.SMA(self.data.volume, period=self.p.vol_period)
        self.xover     = bt.indicators.CrossOver(self.sma20, self.sma50)

        self.order      = None
        self.buyprice   = None
        self.buycomm    = None
        self.entry_date = None
        self.trade_log  = []          # structured log for summary table
        self.skipped    = 0           # count weak signals that were skipped

    def log(self, txt):
        dt = self.datas[0].datetime.date(0)
        print(f"  [{dt}] {txt}")

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status == order.Completed:
            if order.isbuy():
                self.buyprice   = order.executed.price
                self.buycomm    = order.executed.value * 0.001
                self.entry_date = self.datas[0].datetime.date(0)
                self.log(f"BUY  ✅ | {fmt_inr(self.buyprice)} × {int(order.executed.size)} sh "
                         f"| RSI: {self.rsi[0]:.1f} | Fee: {fmt_inr(self.buycomm)}")

            else:
                sell_price = order.executed.price
                sell_comm  = order.executed.value * 0.001
                pnl        = (sell_price - self.buyprice) * order.executed.size \
                             - (self.buycomm + sell_comm)
                exit_date  = self.datas[0].datetime.date(0)

                days_held  = (exit_date - self.entry_date).days
                icon       = "🟢" if pnl >= 0 else "🔴"
                self.log(f"SELL {icon} | {fmt_inr(sell_price)} | "
                         f"Days held: {days_held} | P&L: {fmt_inr(pnl)}")

                self.trade_log.append({
                    "Entry Date" : str(self.entry_date),
                    "Exit Date"  : str(exit_date),
                    "Days Held"  : days_held,
                    "Entry ₹"   : self.buyprice,
                    "Exit ₹"    : sell_price,
                    "P&L ₹"     : round(pnl, 2),
                })

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log("⚠️  Order Canceled / Rejected")

        self.order = None

    def next(self):
        if self.order:
            return

        # ── No position → look for entry ─────────────────────
        if not self.position:
            if self.xover[0] > 0:                              # Golden Cross today
                vol_ratio  = self.data.volume[0] / self.vol_ma[0]
                rsi_now    = self.rsi[0]
                vol_ok     = vol_ratio >= self.p.vol_mult
                rsi_ok     = self.p.rsi_low <= rsi_now <= self.p.rsi_high

                if vol_ok and rsi_ok:
                    self.log(f"GOLDEN CROSS ✅ | Vol {vol_ratio:.2f}x avg | "
                             f"RSI {rsi_now:.1f} → BUY")
                    self.order = self.buy()
                else:
                    # Log why the signal was skipped (useful for debugging)
                    reason = []
                    if not vol_ok:
                        reason.append(f"vol {vol_ratio:.2f}x < {self.p.vol_mult}x")
                    if not rsi_ok:
                        reason.append(f"RSI {rsi_now:.1f} outside [{self.p.rsi_low}-{self.p.rsi_high}]")
                    self.log(f"GOLDEN CROSS ⚠️  SKIPPED → {', '.join(reason)}")
                    self.skipped += 1

        # ── In position → check exits ─────────────────────────
        else:
            close = self.data.close[0]

            # EXIT 1: Stop Loss (3%)
            if close <= self.buyprice * (1.0 - self.p.stop_loss_pct):
                self.log(f"🛑 STOP LOSS | {close:.2f} ≤ {self.buyprice * 0.97:.2f} → SELL")
                self.order = self.close()

            # EXIT 2: Death Cross
            elif self.xover[0] < 0:
                self.log("💀 DEATH CROSS | SMA20 < SMA50 → SELL")
                self.order = self.close()


# ─────────────────────────────────────────────────────────────
# 3.  Data download helper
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
    START     = "2020-01-01"
    END       = "2024-01-01"
    CAPITAL   = 1_00_000.0     # ₹1,00,000

    print("=" * 62)
    print("  RELIANCE.NS  |  SMA + Volume (1.1x) + RSI Band [45–65]")
    print(f"  Period: {START} → {END}  (FULL DATA, NO SPLIT)")
    print("=" * 62)

    df       = get_data(TICKER,    START, END)
    nifty_df = get_data(BENCHMARK, START, END)

    # Full dataset — no train/test split as requested
    print(f"\n  Total trading days available : {len(df)}")
    print(f"  Date range                   : {df.index[0].date()} → {df.index[-1].date()}")
    print("\n  ── LIVE TRADE LOG ────────────────────────────────────")

    # ── Cerebro setup ─────────────────────────────────────────
    cerebro = bt.Cerebro(stdstats=False)
    cerebro.addstrategy(RelV3)
    cerebro.adddata(bt.feeds.PandasData(dataname=df))
    cerebro.broker.setcash(CAPITAL)
    cerebro.broker.setcommission(commission=0.001)
    cerebro.addsizer(bt.sizers.PercentSizer, percents=95)

    cerebro.addanalyzer(bt.analyzers.DrawDown,     _name="dd")
    cerebro.addanalyzer(bt.analyzers.SharpeRatio,  _name="sharpe",
                        riskfreerate=0.07, annualize=True)
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trades")

    print(f"\n  Starting Capital : {fmt_inr(CAPITAL)}")
    results     = cerebro.run()
    final_value = cerebro.broker.getvalue()
    strat       = results[0]

    # ── Extract analyser results ──────────────────────────────
    dd_raw     = strat.analyzers.dd.get_analysis()
    sharpe_raw = strat.analyzers.sharpe.get_analysis()
    trades_raw = strat.analyzers.trades.get_analysis()

    total_ret  = ((final_value - CAPITAL) / CAPITAL) * 100
    max_dd     = dd_raw.get("max", {}).get("drawdown", 0.0)
    sharpe     = sharpe_raw.get("sharperatio", None)
    closed     = trades_raw.get("total", {}).get("closed", 0)
    won        = trades_raw.get("won",   {}).get("total",  0)
    win_rate   = (won / closed * 100) if closed > 0 else 0.0

    # NIFTY buy-and-hold over same full period
    nifty_ret  = ((nifty_df["Close"].iloc[-1] - nifty_df["Close"].iloc[0])
                  / nifty_df["Close"].iloc[0]) * 100

    # ── Trade-by-trade table ──────────────────────────────────
    tlog = strat.trade_log
    print(f"\n\n  ── TRADE SUMMARY ({len(tlog)} closed trades, "
          f"{strat.skipped} signals skipped) ─────────────────")

    if tlog:
        header = (f"  {'#':<4} {'Entry Date':<13} {'Exit Date':<13} "
                  f"{'Days':>5} {'Entry ₹':>12} {'Exit ₹':>12} {'P&L ₹':>14}")
        print(header)
        print("  " + "─" * 73)
        for i, t in enumerate(tlog, 1):
            result_icon = "🟢" if t["P&L ₹"] >= 0 else "🔴"
            print(f"  {i:<4} {t['Entry Date']:<13} {t['Exit Date']:<13} "
                  f"{t['Days Held']:>5} {fmt_inr(t['Entry ₹']):>12} "
                  f"{fmt_inr(t['Exit ₹']):>12} {result_icon} {fmt_inr(t['P&L ₹']):>13}")
    else:
        print("  ⚠️  No closed trades found — filters may still be too strict!")
        print("  Try lowering rsi_low to 40 or vol_mult to 1.0\n")

    # ── Performance summary ───────────────────────────────────
    print(f"\n{'='*62}")
    print("  PERFORMANCE SUMMARY (Full Period)")
    print(f"{'='*62}")
    print(f"  Final Portfolio Value  : {fmt_inr(final_value)}")
    print(f"  Total Return %         : {total_ret:.2f}%")
    print(f"  Sharpe Ratio           : {f'{sharpe:.2f}' if sharpe else 'N/A'}")
    print(f"  Max Drawdown %         : {max_dd:.2f}%")
    print(f"  Win Rate               : {win_rate:.2f}%  ({won}/{closed} trades)")
    print(f"  Signals Skipped        : {strat.skipped}  (vol or RSI filter blocked)")
    print(f"  {'─'*54}")
    print(f"  Benchmark (NIFTY 50 Hold): {nifty_ret:.2f}%")
    print(f"{'='*62}")

    # ── Plot ──────────────────────────────────────────────────
    print("\n  Close the chart window to exit.")
    cerebro.plot(style="candlestick", barup="green", bardown="red")


if __name__ == "__main__":
    main()
