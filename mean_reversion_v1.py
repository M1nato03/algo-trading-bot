import backtrader as bt
import yfinance as yf
import pandas as pd
import numpy as np
import datetime
import warnings

warnings.filterwarnings('ignore')

# Configuration
UNIVERSE = [
    'HDFCBANK.NS', 'ICICIBANK.NS', 'AXISBANK.NS', 'KOTAKBANK.NS',
    'HINDUNILVR.NS', 'ASIANPAINT.NS', 'NESTLEIND.NS', 'TITAN.NS',
    'BRITANNIA.NS', 'PIDILITIND.NS'
]
START_DATE = '2018-01-01'
END_DATE = '2024-01-01'
OOS_START_DATE = datetime.date(2022, 3, 15) # 70% of 6 years = ~4.2 years (March 2022)
CAPITAL = 100000.0

class PandasData(bt.feeds.PandasData):
    pass

class MeanReversionV1(bt.Strategy):
    params = (
        ('rsi_period', 14),
        ('rsi_entry', 35),
        ('rsi_exit', 55),
        ('sma_long', 50),
        ('nifty_sma', 200),
        ('nifty_ret_period', 20),
        ('stop_loss_pct', 0.05),
        ('time_exit_days', 15),
        ('trade_size_pct', 0.95),
    )

    def __init__(self):
        self.nifty = self.datas[0]
        self.stocks = self.datas[1:]
        
        # NIFTY Indicators
        self.nifty_sma200 = bt.ind.SMA(self.nifty.close, period=self.p.nifty_sma)
        # NIFTY 20-day return
        self.nifty_ret20 = (self.nifty.close - self.nifty.close(-self.p.nifty_ret_period)) / self.nifty.close(-self.p.nifty_ret_period)
        
        # Stock Indicators
        self.inds = {}
        for d in self.stocks:
            self.inds[d] = {}
            self.inds[d]['rsi'] = bt.ind.RSI_SMA(d.close, period=self.p.rsi_period) # Standard RSI uses Wilder's or SMA. Let's use standard default RSI: bt.ind.RSI
            self.inds[d]['sma50'] = bt.ind.SMA(d.close, period=self.p.sma_long)
            # Cross up condition
            self.inds[d]['rsi_cross_up'] = bt.ind.CrossUp(self.inds[d]['rsi'], self.p.rsi_entry)
            
        self.order = None
        self.active_trade = None # Dict storing trade info: {'data': data, 'entry_price': price, 'bars_held': int, 'rsi_at_entry': rsi}
        
        # Tracking metrics
        self.trades_log = []
        self.exit_reasons = {'Take Profit (RSI>55)': 0, 'Stop Loss (5%)': 0, 'Time Exit (15 days)': 0}
        self.stock_pnl = {d._name: 0.0 for d in self.stocks}

    def next(self):
        # Only trade in out-of-sample period
        if self.datetime.date(0) < OOS_START_DATE:
            return

        # Advance bars held for active trade
        if self.active_trade is not None:
            self.active_trade['bars_held'] += 1
            d = self.active_trade['data']
            pos = self.getposition(d)
            
            if not pos:
                self.active_trade = None
            else:
                # Check Exits
                exit_triggered = False
                exit_reason = ""
                
                # 1. RSI > 55
                if self.inds[d]['rsi'][0] > self.p.rsi_exit:
                    exit_triggered = True
                    exit_reason = "Take Profit (RSI>55)"
                # 2. Stop Loss 5%
                elif d.close[0] <= self.active_trade['entry_price'] * (1 - self.p.stop_loss_pct):
                    exit_triggered = True
                    exit_reason = "Stop Loss (5%)"
                # 3. Time Exit
                elif self.active_trade['bars_held'] >= self.p.time_exit_days:
                    exit_triggered = True
                    exit_reason = "Time Exit (15 days)"
                
                if exit_triggered:
                    self.close(data=d)
                    self.active_trade['exit_reason_pending'] = exit_reason # To pair with notification
                    
            # Since we are trading 1 stock at a time, if we are holding or exiting, don't enter new trades today
            return

        # No active trade. Check NIFTY conditions for Entry
        nifty_bull_regime = self.nifty.close[0] > self.nifty_sma200[0]
        nifty_sideways = (-0.05 <= self.nifty_ret20[0] <= 0.05)
        
        if nifty_bull_regime and nifty_sideways:
            # Find all stocks with Buy Signals
            buy_candidates = []
            for d in self.stocks:
                # Stock > 50 SMA
                if d.close[0] > self.inds[d]['sma50'][0]:
                    # RSI crossed UP through 35
                    if self.inds[d]['rsi_cross_up'][0] == 1.0:
                        buy_candidates.append({
                            'data': d,
                            'rsi': self.inds[d]['rsi'][0]
                        })
            
            if buy_candidates:
                # Pick the one with the lowest RSI (strongest signal)
                buy_candidates.sort(key=lambda x: x['rsi'])
                best_candidate = buy_candidates[0]
                
                d = best_candidate['data']
                
                # Position Sizing
                target_value = self.broker.getvalue() * self.p.trade_size_pct
                size = int(target_value / d.close[0])
                
                if size > 0:
                    self.buy(data=d, size=size)
                    self.active_trade = {
                        'data': d,
                        'bars_held': 0,
                        'rsi_at_entry': best_candidate['rsi'],
                        # entry_price will be set in notify_order
                        'entry_price': d.close[0],
                        'entry_date': self.datetime.date(0)
                    }

    def notify_order(self, order):
        if order.status in [order.Completed]:
            if order.isbuy():
                # Update actual entry price
                if self.active_trade:
                    self.active_trade['entry_price'] = order.executed.price
            elif order.issell():
                # Exit completed
                if self.active_trade:
                    exit_reason = self.active_trade.get('exit_reason_pending', 'Unknown')
                    pnl_pct = (order.executed.price / self.active_trade['entry_price']) - 1
                    
                    self.trades_log.append({
                        'Stock': self.active_trade['data']._name,
                        'Entry Date': self.active_trade['entry_date'],
                        'Entry Price': self.active_trade['entry_price'],
                        'Entry RSI': self.active_trade['rsi_at_entry'],
                        'Exit Date': self.datetime.date(0),
                        'Exit Price': order.executed.price,
                        'Exit Reason': exit_reason,
                        'Days Held': self.active_trade['bars_held'],
                        'PnL %': pnl_pct * 100
                    })
                    
                    self.exit_reasons[exit_reason] += 1
                    # PnL in currency
                    trade_pnl_val = order.executed.pnl
                    self.stock_pnl[self.active_trade['data']._name] += trade_pnl_val
                    
                    self.active_trade = None

def run_backtest():
    print("Downloading data...")
    # Add NIFTY first
    data = yf.download(UNIVERSE + ['^NSEI'], start=START_DATE, end=END_DATE, progress=False)
    
    if isinstance(data.columns, pd.MultiIndex):
        # We need to reshape slightly
        pass

    cerebro = bt.Cerebro()
    cerebro.broker.setcash(CAPITAL)
    cerebro.broker.setcommission(commission=0.001) # 0.1%

    # Add NIFTY Data Feed (index 0)
    try:
        if isinstance(data.columns, pd.MultiIndex):
            nifty_df = data.xs('^NSEI', level=1, axis=1)
        else:
            nifty_df = data['^NSEI']
    except:
        nifty_df = data['^NSEI'] # generic fallback
        
    nifty_data = bt.feeds.PandasData(dataname=nifty_df.dropna(), name='NIFTY')
    cerebro.adddata(nifty_data)

    # Add Stock Data Feeds
    for stock in UNIVERSE:
        if isinstance(data.columns, pd.MultiIndex):
            df = data.xs(stock, level=1, axis=1).dropna()
        else:
            df = data[stock].dropna()
        d = bt.feeds.PandasData(dataname=df, name=stock)
        cerebro.adddata(d)

    cerebro.addstrategy(MeanReversionV1)
    
    # Add Analyzers
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe', riskfreerate=0.0)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    cerebro.addanalyzer(bt.analyzers.TimeReturn, _name='returns')

    print(f"Starting balance: \u20b9{CAPITAL:,.2f}")
    
    # Run
    results = cerebro.run()
    strat = results[0]
    
    final_value = cerebro.broker.getvalue()
    print(f"Final balance: \u20b9{final_value:,.2f}")

    # Out of Sample NIFTY Benchmark
    nifty_oos = nifty_df.loc[OOS_START_DATE:]
    if len(nifty_oos) > 0:
        nifty_ret = (nifty_oos['Close'].iloc[-1] / nifty_oos['Close'].iloc[0]) - 1
    else:
        nifty_ret = 0.0

    # Extract metrics
    strat_ret = (final_value / CAPITAL) - 1
    
    analysis = strat.analyzers
    trades = analysis.trades.get_analysis()
    sharpe = analysis.sharpe.get_analysis().get('sharperatio', 0.0)
    dd = analysis.drawdown.get_analysis().max.drawdown

    total_closed = trades.total.closed if 'total' in trades and 'closed' in trades.total else 0
    won = trades.won.total if 'won' in trades else 0
    lost = trades.lost.total if 'lost' in trades else 0
    win_rate = (won / total_closed * 100) if total_closed > 0 else 0

    logs = strat.trades_log
    
    output = []
    output.append("=== MEAN REVERSION v1 BACKTEST RESULTS (OOS ONLY) ===")
    output.append(f"OOS Period: {OOS_START_DATE} to {END_DATE}")
    output.append(f"Universe: 10 Large Cap Stocks")
    output.append(f"Total Return: {strat_ret*100:.2f}% (Bench NIFTY: {nifty_ret*100:.2f}%)")
    output.append(f"Sharpe Ratio: {sharpe if sharpe is not None else 0:.3f}")
    output.append(f"Max Drawdown: {dd:.2f}%")
    output.append(f"Win Rate: {win_rate:.2f}% ({won}W / {lost}L)")
    output.append(f"Total Trades: {total_closed}")
    output.append(f"Final Capital: \u20b9{final_value:,.2f}")
    output.append("-" * 60)
    
    output.append("EXIT REASONS BREAKDOWN:")
    for reason, count in strat.exit_reasons.items():
        output.append(f"- {reason}: {count}")
    
    output.append("-" * 60)
    output.append("PER STOCK PNL CONTRIBUTION (\u20b9):")
    # Sort by profit
    sorted_pnl = sorted(strat.stock_pnl.items(), key=lambda x: x[1], reverse=True)
    for stock, pnl in sorted_pnl:
        if pnl != 0:
            output.append(f"- {stock:15} : \u20b9{pnl:,.2f}")
    
    output.append("-" * 60)
    output.append("TRADE LOG (OUT-OF-SAMPLE):")
    output.append(f"{'Entry Date':12} | {'Stock':15} | {'EnPrice':8} | {'EnRSI':5} | {'ExPrice':8} | {'PnL%':6} | {'Days':4} | {'Reason'}")
    output.append("-" * 90)
    for t in logs:
        output.append(f"{str(t['Entry Date']):12} | {t['Stock']:15} | {t['Entry Price']:8.2f} | {t['Entry RSI']:5.1f} | {t['Exit Price']:8.2f} | {t['PnL %']:6.2f} | {t['Days Held']:4} | {t['Exit Reason']}")

    final_text = "\n".join(output)
    print(final_text)
    
    with open('results_mr_v1.txt', 'w', encoding='utf-8') as f:
        f.write(final_text)

if __name__ == '__main__':
    run_backtest()
