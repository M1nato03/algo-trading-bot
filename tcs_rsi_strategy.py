import backtrader as bt
import yfinance as yf
import pandas as pd
import datetime

# --- 1. Helper for Indian Rupee Formatting ---
def fmt_inr(number):
    if pd.isna(number) or number is None: 
        return "₹0.00"
    is_negative = number < 0
    number = abs(number)
    s, *d = str(f"{number:.2f}").partition(".")
    r = ",".join([s[x-2:x] for x in range(-3, -len(s), -2)][::-1] + [s[-3:]]) if len(s) > 3 else s
    return f"{'-' if is_negative else ''}₹{r}{d[0]}{d[1][:2]}"


# --- 2. Upgraded SMA + RSI Filter Strategy ---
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
        ('sma_fast', 20),
        ('sma_slow', 50),
        ('rsi_period', 14),
        ('rsi_threshold', 60),
        ('stop_loss_pct', 0.03), # 3% Maximum Risk Per Trade
        ('take_profit_rsi', 75), # Take profit threshold
        ('cooldown_bars', 5),    # Prevent immediate buy after stop loss
    )

    def __init__(self):
        self.sma20 = bt.indicators.SMA(self.data.close, period=self.params.sma_fast)
        self.sma50 = bt.indicators.SMA(self.data.close, period=self.params.sma_slow)
        self.rsi = bt.indicators.RSI(self.data.close, period=self.params.rsi_period)
        
        self.order = None
        self.buyprice = None
        self.buycomm = None
        
        # Track when we execute sales to apply our cooldown
        self.bar_executed = 0 

    def log(self, txt, dt=None):
        dt = dt or self.datas[0].datetime.date(0)
        print(f'[{dt.isoformat()}] {txt}')

    def notify_order(self, order):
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
                
                # Start the cooldown timer exactly when we close the trade
                self.bar_executed = len(self)
        
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log("Order Canceled / Target Margin breached / Rejected by Broker")

        self.order = None

    def next(self):
        if self.order:
            return 
        
        # If we do NOT have an open position
        if not self.position:
            # 1. Enforce Cooldown period (Wait 5 bars after a trade closes before trying again)
            if len(self) < (self.bar_executed + self.params.cooldown_bars):
                return
            
            # 2. Check Buy Condition
            if self.sma20[0] > self.sma50[0] and self.rsi[0] < self.params.rsi_threshold:
                self.log(f"BUY SIGNAL -> SMA20 > SMA50 AND RSI({self.rsi[0]:.2f}) < 60")
                self.order = self.buy()
        
        # If we DO have an open position
        else:
            current_close = self.data.close[0]
            
            # Exit 1: 3% Hard Stop Loss
            if current_close <= (self.buyprice * (1.0 - self.params.stop_loss_pct)):
                self.log(f"STOP LOSS HIT -> Close {current_close:.2f} dropped 3% below entry {self.buyprice:.2f}. SELLING.")
                self.order = self.close()
                
            # Exit 2: TAKE PROFIT
            elif self.rsi[0] >= self.params.take_profit_rsi:
                self.log(f"TAKE PROFIT -> RSI became overbought ({self.rsi[0]:.2f}). Locking in profits. SELLING.")
                self.order = self.close()
            
            # Exit 3: Trend Breakdown 
            elif self.sma20[0] < self.sma50[0]:
                self.log(f"TREND EXIT -> SMA 20 crossed below SMA 50. SELLING.")
                self.order = self.close()

# --- 3. Data Downloader Helper ---
def get_market_data(ticker, start, end):
    print(f"Downloading historical data for {ticker}...")
    df = yf.download(ticker, start=start, end=end, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except KeyError:
            df.columns = df.columns.droplevel(-1)
    df.dropna(inplace=True)
    return df

# --- 4. Main Execution Setup ---
def run_strategy():
    ticker = "TCS.NS"
    benchmark_ticker = "^NSEI" 
    start_date = "2021-01-01"
    end_date = "2024-01-01"
    
    data_df = get_market_data(ticker, start=start_date, end=end_date)
    nifty_df = get_market_data(benchmark_ticker, start=start_date, end=end_date)

    # Note: Because the user requested a strict date range (2021-2024)
    # The first 70% goes to "Train", and we Backtest on the remaining 30% "Test" set.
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
    
    cerebro = bt.Cerebro()
    cerebro.addstrategy(SmaRsiStrategy)

    data_feed = bt.feeds.PandasData(dataname=test_df)
    cerebro.adddata(data_feed)

    initial_capital = 100000.0
    cerebro.broker.setcash(initial_capital)
    cerebro.broker.setcommission(commission=0.001) # 0.1% Zerodha commission
    cerebro.addsizer(bt.sizers.PercentSizer, percents=95)
    
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe', riskfreerate=0.07, annualize=True)
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')

    print(f"Starting Portfolio Value: {fmt_inr(initial_capital)}")
    results = cerebro.run()
    final_value = cerebro.broker.getvalue()
    print(f"Final Portfolio Value   : {fmt_inr(final_value)}")
    
    # Analyze Results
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
    
    # NIFTY 50 Benchmark
    nifty_test = nifty_df.loc[test_df.index[0] : test_df.index[-1]]
    if not nifty_test.empty:
        nifty_return_pct = ((nifty_test['Close'].iloc[-1] - nifty_test['Close'].iloc[0]) / nifty_test['Close'].iloc[0]) * 100
    else:
        nifty_return_pct = 0.0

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
