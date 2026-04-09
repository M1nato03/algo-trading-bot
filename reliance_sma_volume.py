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
# 2.  Strategy: SMA Crossover + Volume Confirmation + Stop Loss
# ─────────────────────────────────────────────────────────────
class SmaVolumeStrategy(bt.Strategy):
    """
    Upgraded RELIANCE.NS SMA Crossover with Volume Confirmation:

    BUY  → SMA20 crosses ABOVE SMA50  (Golden Cross)
           AND Volume on that day > 1.5 × 20-day Average Volume
           (Institutional conviction behind the move)

    SELL → SMA20 crosses BELOW SMA50  (Death Cross)
        OR Close drops 3% below the exact entry price (Stop Loss)
    """
    params = (
        ('sma_fast',      20),
        ('sma_slow',      50),
        ('vol_ma_period', 20),      # Rolling window for average volume
        ('vol_multiplier', 1.5),    # Volume must be 1.5x above its average
        ('stop_loss_pct', 0.03),    # 3% hard stop-loss per trade
    )

    def __init__(self):
        self.sma20     = bt.indicators.SMA(self.data.close,  period=self.params.sma_fast)
        self.sma50     = bt.indicators.SMA(self.data.close,  period=self.params.sma_slow)
        self.vol_ma    = bt.indicators.SMA(self.data.volume, period=self.params.vol_ma_period)
        self.crossover = bt.indicators.CrossOver(self.sma20, self.sma50)

        self.order      = None
        self.buyprice   = None
        self.buycomm    = None
        self.entry_date = None

        # Trade log: list of dicts populated on each closed trade
        self.trade_log  = []

    def log(self, txt, dt=None):
        dt = dt or self.datas[0].datetime.date(0)
        print(f"  [{dt.isoformat()}] {txt}")

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status == order.Completed:
            if order.isbuy():
                self.buyprice   = order.executed.price
                self.buycomm    = order.executed.value * 0.001  # 0.1 % Zerodha fee
                self.entry_date = self.datas[0].datetime.date(0)
                self.log(
                    f"BUY  ✅ | Entry {fmt_inr(self.buyprice)} | "
                    f"Qty: {int(order.executed.size)} | Fee: {fmt_inr(self.buycomm)}"
                )
            else:
                sell_price  = order.executed.price
                sell_comm   = order.executed.value * 0.001
                pnl         = (sell_price - self.buyprice) * order.executed.size - (self.buycomm + sell_comm)
                exit_date   = self.datas[0].datetime.date(0)
                pnl_sign    = "🟢" if pnl >= 0 else "🔴"

                self.log(
                    f"SELL {pnl_sign} | Exit {fmt_inr(sell_price)} | "
                    f"Fee: {fmt_inr(sell_comm)} | P&L: {fmt_inr(pnl)}"
                )

                # Record every closed trade in a structured dict for the summary table
                self.trade_log.append({
                    "Entry Date" : self.entry_date,
                    "Exit Date"  : exit_date,
                    "Entry ₹"    : round(self.buyprice, 2),
                    "Exit ₹"     : round(sell_price, 2),
                    "P&L ₹"      : round(pnl, 2),
                })

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log("⚠️  Order Canceled / Margin breach / Rejected")

        self.order = None

    def next(self):
        if self.order:
            return

        # ── No position: look for a buy signal ──────────────
        if not self.position:

            # Golden Cross with HIGH VOLUME confirmation
            is_golden_cross   = self.crossover[0] > 0
            is_volume_surging = self.data.volume[0] >= (self.vol_ma[0] * self.params.vol_multiplier)

            if is_golden_cross and is_volume_surging:
                vol_ratio = self.data.volume[0] / self.vol_ma[0]
                self.log(
                    f"GOLDEN CROSS + VOLUME SURGE ({vol_ratio:.2f}x avg) → BUY SIGNAL"
                )
                self.order = self.buy()

            elif is_golden_cross and not is_volume_surging:
                # Log weak crossovers that we deliberately skip
                vol_ratio = self.data.volume[0] / self.vol_ma[0]
                self.log(
                    f"GOLDEN CROSS but low volume ({vol_ratio:.2f}x avg) → SKIPPING"
                )

        # ── In position: check exit conditions ──────────────
        else:
            close = self.data.close[0]

            # EXIT 1: 3% Hard Stop Loss wins over trend signal
            if close <= self.buyprice * (1.0 - self.params.stop_loss_pct):
                self.log(
                    f"🛑 STOP LOSS at {close:.2f} (entry was {self.buyprice:.2f}) → SELL"
                )
                self.order = self.close()

            # EXIT 2: Death Cross
            elif self.crossover[0] < 0:
                self.log("❌ DEATH CROSS (SMA20 < SMA50) → SELL")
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
# 4.  Main
# ─────────────────────────────────────────────────────────────
def main():
    TICKER      = "RELIANCE.NS"
    BENCHMARK   = "^NSEI"
    START       = "2020-01-01"
    END         = "2024-01-01"
    INITIAL_CAP = 1_00_000.0   # ₹1,00,000

    print("=" * 60)
    print("  RELIANCE.NS — SMA CROSSOVER + VOLUME FILTER STRATEGY")
    print(f"  Period: {START} → {END}")
    print("=" * 60)

    # ── 1. Download data ──────────────────────────────────────
    df       = get_data(TICKER, START, END)
    nifty_df = get_data(BENCHMARK, START, END)

    # 70 / 30 split (train on 70 %, test purely on 30 %)
    split    = int(len(df) * 0.70)
    train_df = df.iloc[:split]
    test_df  = df.iloc[split:]

    print(f"\n  Total trading days  : {len(df)}")
    print(f"  In-Sample  (Train)  : {train_df.index[0].date()} → {train_df.index[-1].date()}")
    print(f"  Out-of-Sample(Test) : {test_df.index[0].date()} → {test_df.index[-1].date()}")

    # ── 2. Build Cerebro engine ───────────────────────────────
    cerebro = bt.Cerebro(stdstats=False)
    cerebro.addstrategy(SmaVolumeStrategy)
    cerebro.adddata(bt.feeds.PandasData(dataname=test_df))
    cerebro.broker.setcash(INITIAL_CAP)
    cerebro.broker.setcommission(commission=0.001)      # 0.1 % Zerodha
    cerebro.addsizer(bt.sizers.PercentSizer, percents=95)

    cerebro.addanalyzer(bt.analyzers.DrawDown,    _name="dd")
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe",
                        riskfreerate=0.07, annualize=True)
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trades")

    # ── 3. Run ────────────────────────────────────────────────
    print(f"\n  Starting Capital    : {fmt_inr(INITIAL_CAP)}")
    print("\n  ── TRADE LOG ──────────────────────────────────────")
    results     = cerebro.run()
    final_value = cerebro.broker.getvalue()
    strat       = results[0]

    # ── 4. Extract analyser data ──────────────────────────────
    dd_raw     = strat.analyzers.dd.get_analysis()
    sharpe_raw = strat.analyzers.sharpe.get_analysis()
    trades_raw = strat.analyzers.trades.get_analysis()

    total_ret  = ((final_value - INITIAL_CAP) / INITIAL_CAP) * 100
    max_dd     = dd_raw.get("max", {}).get("drawdown", 0.0)
    sharpe     = sharpe_raw.get("sharperatio", None)
    closed     = trades_raw.get("total", {}).get("closed", 0)
    won        = trades_raw.get("won", {}).get("total", 0)
    win_rate   = (won / closed * 100) if closed > 0 else 0.0

    # NIFTY benchmark for the exact out-of-sample window
    nifty_test  = nifty_df.loc[test_df.index[0] : test_df.index[-1]]
    nifty_ret   = ((nifty_test["Close"].iloc[-1] - nifty_test["Close"].iloc[0])
                   / nifty_test["Close"].iloc[0]) * 100 if not nifty_test.empty else 0.0

    # ── 5. Trade-by-trade table ───────────────────────────────
    print(f"\n  ── TRADE-BY-TRADE SUMMARY ({len(strat.trade_log)} trades) ─────────────")
    if strat.trade_log:
        header = f"  {'#':<4} {'Entry Date':<13} {'Exit Date':<13} {'Entry ₹':>12} {'Exit ₹':>12} {'P&L ₹':>14}"
        print(header)
        print("  " + "─" * 68)
        for i, t in enumerate(strat.trade_log, 1):
            pnl_str = fmt_inr(t["P&L ₹"])
            print(f"  {i:<4} {str(t['Entry Date']):<13} {str(t['Exit Date']):<13} "
                  f"{fmt_inr(t['Entry ₹']):>12} {fmt_inr(t['Exit ₹']):>12} {pnl_str:>14}")
    else:
        print("  No closed trades in the out-of-sample period.")

    # ── 6. Performance summary ────────────────────────────────
    print(f"\n{'='*60}")
    print("  PERFORMANCE SUMMARY (Out-of-Sample 30%)")
    print(f"{'='*60}")
    print(f"  Final Portfolio Value : {fmt_inr(final_value)}")
    print(f"  Total Return %        : {total_ret:.2f}%")
    print(f"  Sharpe Ratio          : {f'{sharpe:.2f}' if sharpe else 'N/A'}")
    print(f"  Max Drawdown %        : {max_dd:.2f}%")
    print(f"  Win Rate              : {win_rate:.2f}%  ({won}/{closed} trades)")
    print(f"  {'─'*50}")
    print(f"  Benchmark (NIFTY 50 Hold): {nifty_ret:.2f}%")
    print(f"{'='*60}")

    # ── 7. Plot ───────────────────────────────────────────────
    print("\n  Close the chart window to exit the script.")
    cerebro.plot(style="candlestick", barup="green", bardown="red")


if __name__ == "__main__":
    main()
