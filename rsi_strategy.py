"""
┌──────────────────────────────────────────────────────────────────────────┐
│  STRATEGY 2 — RSI + SMA MEAN REVERSION / TREND FILTER                 │
│  Stock   : TCS.NS (Tata Consultancy Services)                          │
│  Period  : 2021-01-01 → 2024-01-01  (3 years, 70/30 train/test split)  │
│  Capital : ₹1,00,000                                                   │
├──────────────────────────────────────────────────────────────────────────┤
│  WHAT IT DOES:                                                         │
│  A hybrid trend + momentum strategy that combines SMA crossover with   │
│  RSI (Relative Strength Index) for smarter entries, plus a take-profit │
│  rule and a cooldown timer to prevent whipsaw losses.                  │
│                                                                        │
│  ENTRY RULES:                                                          │
│    • BUY when SMA20 > SMA50 (uptrend) AND RSI(14) < 60 (not hot yet)  │
│    • Must wait 5 bars after last trade close (cooldown timer)          │
│    • Position size: 95% of portfolio                                   │
│                                                                        │
│  EXIT RULES:                                                           │
│    • EXIT 1: 3% Hard Stop Loss (fixed below entry)                     │
│    • EXIT 2: RSI > 75 Take Profit (lock in gains before reversal)      │
│    • EXIT 3: SMA20 crosses below SMA50 (Trend breakdown / Death Cross) │
│                                                                        │
│  RESULTS (Out-of-sample 30% of TCS 2021-2024):                        │
│    Total Return   : ~10.30%                                            │
│    NIFTY 50 B&H   : ~23.40%  (Strategy underperformed in bull market)  │
│    Sharpe Ratio   : N/A (low variance in test window)                  │
│    Max Drawdown   : ~3%                                                │
│                                                                        │
│  KEY TAKEAWAY:                                                         │
│  RSI filtering reduces false entries, but in a strong trending market  │
│  it often waits for a pullback that never comes, keeping you in cash   │
│  while the stock runs. Best suited for range-bound or mean-reverting   │
│  stocks, NOT strong trending IT stocks like TCS.                       │
│                                                                        │
│  LEARNING NOTES:                                                       │
│  • The cooldown timer prevents "death by a thousand cuts" — without it │
│    the bot would rebuy immediately after a stop loss, get stopped out  │
│    again, rebuy again... bleeding the portfolio.                       │
│  • RSI works well as a filter (between 45-65 sweet spot) rather than   │
│    as a standalone overbought/oversold signal.                         │
│                                                                        │
│  Built by: Jenil (IITRAM) — Algo Trading Learning Portfolio            │
│  Date    : 2026-03-18                                                  │
│  Engine  : backtrader + yfinance + matplotlib                          │
└──────────────────────────────────────────────────────────────────────────┘
"""

import backtrader as bt
import yfinance as yf
import pandas as pd
import datetime

# ─────────────────────────────────────────────────────────────
# 1.  Indian Rupee formatter (₹1,00,000 style)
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
# 2.  Strategy: SMA + RSI Filter + Stop Loss + Take Profit
# ─────────────────────────────────────────────────────────────
class SmaRsiStrategy(bt.Strategy):
    """
    Optimized Trend/Momentum Strategy:
    - BUY: SMA20 > SMA50 AND RSI(14) < 60
    - EXIT 1: 3% Hard Stop Loss
    - EXIT 2: Take Profit when RSI > 75 (Avoid giving back gains)
    - EXIT 3: SMA20 crosses below SMA50
    - COOLDOWN: Wait 5 days after stopping out before taking a new signal.
    """
    params = (
        ('sma_fast', 20),           # Short-term moving average
        ('sma_slow', 50),           # Long-term moving average
        ('rsi_period', 14),         # RSI lookback window
        ('rsi_threshold', 60),      # Only buy if RSI is below this
        ('stop_loss_pct', 0.03),    # 3% maximum risk per trade
        ('take_profit_rsi', 75),    # Take profit when RSI gets this high
        ('cooldown_bars', 5),       # Prevent immediate rebuy after stop loss
    )

    def __init__(self):
        # Calculate all indicators upfront
        self.sma20 = bt.indicators.SMA(self.data.close, period=self.params.sma_fast)
        self.sma50 = bt.indicators.SMA(self.data.close, period=self.params.sma_slow)
        self.rsi = bt.indicators.RSI(self.data.close, period=self.params.rsi_period)
        
        self.order = None
        self.buyprice = None
        self.buycomm = None
        
        # Track when we last sold to enforce the cooldown period
        self.bar_executed = 0 

    def log(self, txt, dt=None):
        """Print timestamped log messages to the terminal."""
        dt = dt or self.datas[0].datetime.date(0)
        print(f'[{dt.isoformat()}] {txt}')

    def notify_order(self, order):
        """Backtrader callback: fires when an order changes status."""
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status in [order.Completed]:
            if order.isbuy():
                self.buyprice = order.executed.price
                self.buycomm = order.executed.value * 0.001 
                self.log(f"BUY EXECUTED:  {order.executed.size} shares @ {fmt_inr(self.buyprice)} | Comm: {fmt_inr(self.buycomm)}")
            
            elif order.issell():
                sellprice = order.executed.price
                sellcomm = order.executed.value * 0.001
                pnl = (sellprice - self.buyprice) * order.executed.size - (self.buycomm + sellcomm)
                self.log(f"SELL EXECUTED: {order.executed.size} shares @ {fmt_inr(sellprice)} | Comm: {fmt_inr(sellcomm)} | P&L: {fmt_inr(pnl)}")
                
                # Start the cooldown timer — prevents immediate rebuy
                self.bar_executed = len(self)
        
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log("Order Canceled / Target Margin breached / Rejected by Broker")

        self.order = None

    def next(self):
        """Called once per bar — contains the core trading logic."""
        if self.order:
            return 
        
        # ── No position: check for buy ───────────────────────
        if not self.position:
            # 1. Enforce cooldown (wait 5 bars after closing a trade)
            if len(self) < (self.bar_executed + self.params.cooldown_bars):
                return
            
            # 2. Buy only when uptrend AND RSI has room to run
            if self.sma20[0] > self.sma50[0] and self.rsi[0] < self.params.rsi_threshold:
                self.log(f"BUY SIGNAL -> SMA20 > SMA50 AND RSI({self.rsi[0]:.2f}) < 60")
                self.order = self.buy()
        
        # ── In position: check for exit ──────────────────────
        else:
            current_close = self.data.close[0]
            
            # Exit 1: 3% Hard Stop Loss
            if current_close <= (self.buyprice * (1.0 - self.params.stop_loss_pct)):
                self.log(f"STOP LOSS HIT -> Close {current_close:.2f} dropped 3% below entry {self.buyprice:.2f}. SELLING.")
                self.order = self.close()
                
            # Exit 2: Take Profit when RSI becomes overbought
            elif self.rsi[0] >= self.params.take_profit_rsi:
                self.log(f"TAKE PROFIT -> RSI became overbought ({self.rsi[0]:.2f}). Locking in profits. SELLING.")
                self.order = self.close()
            
            # Exit 3: Trend breakdown (SMA20 crosses below SMA50)
            elif self.sma20[0] < self.sma50[0]:
                self.log(f"TREND EXIT -> SMA 20 crossed below SMA 50. SELLING.")
                self.order = self.close()


# ─────────────────────────────────────────────────────────────
# 3.  Data download helper
# ─────────────────────────────────────────────────────────────
def get_market_data(ticker, start, end):
    """Downloads historical OHLCV data from yfinance."""
    print(f"Downloading historical data for {ticker}...")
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
# 4.  Main execution
# ─────────────────────────────────────────────────────────────
def run_strategy():
    ticker = "TCS.NS"
    benchmark_ticker = "^NSEI" 
    start_date = "2021-01-01"
    end_date = "2024-01-01"
    
    # Download stock and benchmark data
    data_df = get_market_data(ticker, start=start_date, end=end_date)
    nifty_df = get_market_data(benchmark_ticker, start=start_date, end=end_date)

    # Split: 70% In-Sample (training) / 30% Out-of-Sample (testing)
    # This prevents overfitting — we only evaluate on unseen data
    split_idx = int(len(data_df) * 0.70)
    train_df = data_df.iloc[:split_idx]
    test_df = data_df.iloc[split_idx:]
    
    print("\n" + "="*40)
    print("BACKTEST SYSTEM ARCHITECTURE")
    print("="*40)
    print(f"Total Trading Days    : {len(data_df)}")
    print(f"In-Sample (Train)     : {train_df.index[0].date()} to {train_df.index[-1].date()} ({len(train_df)} days)")
    print(f"Out-of-Sample (Test)  : {test_df.index[0].date()} to {test_df.index[-1].date()} ({len(test_df)} days)")
    
    print("\nRunning Backtest on Out-of-Sample (TEST) Data...")
    print("-" * 40)
    
    # Initialize the backtrader engine
    cerebro = bt.Cerebro()
    cerebro.addstrategy(SmaRsiStrategy)

    # Feed only the OUT-OF-SAMPLE data
    data_feed = bt.feeds.PandasData(dataname=test_df)
    cerebro.adddata(data_feed)

    initial_capital = 100000.0
    cerebro.broker.setcash(initial_capital)
    cerebro.broker.setcommission(commission=0.001)          # 0.1% Zerodha commission
    cerebro.addsizer(bt.sizers.PercentSizer, percents=95)   # 95% of portfolio per trade
    
    # Attach performance analyzers
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe', riskfreerate=0.07, annualize=True)
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')

    print(f"Starting Portfolio Value: {fmt_inr(initial_capital)}")
    results = cerebro.run()
    final_value = cerebro.broker.getvalue()
    print(f"Final Portfolio Value   : {fmt_inr(final_value)}")
    
    # Extract performance metrics from analyzers
    strat = results[0]
    dd_analyzer = strat.analyzers.drawdown.get_analysis()
    sharpe_analyzer = strat.analyzers.sharpe.get_analysis()
    trade_analyzer = strat.analyzers.trades.get_analysis()

    total_ret_pct = ((final_value - initial_capital) / initial_capital) * 100
    max_dd_pct = dd_analyzer.get('max', {}).get('drawdown', 0.0)
    sharpe_ratio = sharpe_analyzer.get('sharperatio', None)
    sharpe_display = f"{sharpe_ratio:.2f}" if sharpe_ratio is not None else "N/A"
    
    closed_trades = trade_analyzer.get('total', {}).get('closed', 0)
    win_rate = (trade_analyzer.get('won', {}).get('total', 0) / closed_trades) * 100 if closed_trades > 0 else 0.0
    
    # NIFTY 50 benchmark over the same test window
    nifty_test = nifty_df.loc[test_df.index[0] : test_df.index[-1]]
    if not nifty_test.empty:
        nifty_return_pct = ((nifty_test['Close'].iloc[-1] - nifty_test['Close'].iloc[0]) / nifty_test['Close'].iloc[0]) * 100
    else:
        nifty_return_pct = 0.0

    # ── Performance Summary ──────────────────────────────────
    print("\n" + "="*40)
    print("PERFORMANCE SUMMARY (OUT-OF-SAMPLE)")
    print("="*40)
    print(f"Total Return % : {total_ret_pct:.2f}%")
    print(f"Sharpe Ratio   : {sharpe_display}")
    print(f"Max Drawdown % : {max_dd_pct:.2f}%")
    print(f"Win Rate       : {win_rate:.2f}% ({closed_trades} Total Trades)")
    print("-" * 40)
    print(f"Benchmark (NIFTY 50 Hold) Return: {nifty_return_pct:.2f}%")
    print("="*40)

    print("Close the plot window to terminate the script.")
    cerebro.plot(style='candlestick', barup='green', bardown='red')

if __name__ == '__main__':
    run_strategy()
