import backtrader as bt
import yfinance as yf
import pandas as pd
import numpy as np
import datetime
import warnings

warnings.filterwarnings('ignore')

# 1. PARAMETERS & UNIVERSE
UNIVERSE = [
    'JSWSTEEL.NS', 'POWERGRID.NS', 'INFY.NS', 'HCLTECH.NS', 'CIPLA.NS',
    'TATASTEEL.NS', 'ASIANPAINT.NS', 'BAJAJ-AUTO.NS', 'BAJFINANCE.NS', 
    'WIPRO.NS'
]

START_DATE = '2022-01-01'  # 1-year warmup to feed the 200-SMA before OOS starts
END_DATE = '2024-12-31'
OOS_START_DATE = datetime.date(2023, 1, 1)
INITIAL_CAPITAL = 500000.0

class Phase3Validation(bt.Strategy):
    params = (
        ('rsi_period', 14),
        ('rsi_entry', 40),
        ('rsi_exit', 55),
        ('nifty_sma', 200),
        ('nifty_ret_period', 20),
        ('stop_loss_pct', 0.05),
        ('time_exit_days', 15),
        ('max_positions', 3),
    )

    def log(self, txt, dt=None):
        if self.datetime.date(0) >= OOS_START_DATE:
            dt = dt or self.datetime.date(0)
            print(f'{dt.isoformat()} | {txt}')

    def __init__(self):
        self.nifty = self.datas[0]
        self.stocks = self.datas[1:]
        
        self.nifty_sma200 = bt.ind.SMA(self.nifty.close, period=self.p.nifty_sma)
        # Shift 20 days back
        self.nifty_ret20 = (self.nifty.close - self.nifty.close(-self.p.nifty_ret_period)) / self.nifty.close(-self.p.nifty_ret_period)
        
        self.inds = {}
        for d in self.stocks:
            self.inds[d] = {}
            # Using RSI_Safe to avoid DivisionByZero in flat markets
            self.inds[d]['rsi'] = bt.ind.RSI_Safe(d.close, period=self.p.rsi_period)
            self.inds[d]['rsi_cross_up'] = bt.ind.CrossUp(self.inds[d]['rsi'], self.p.rsi_entry)
            
        self.active_trades = {}
        self.exit_reasons = {'Take Profit (RSI>55)': 0, 'Stop Loss (5%)': 0, 'Time Exit (15 days)': 0}
        self.stock_pnl = {d._name: 0.0 for d in self.stocks}
        self.trade_logs = []

    def next(self):
        # We only trade and log in the Validation period (2020-2022)
        if self.datetime.date(0) < OOS_START_DATE:
            return

        # 1. Manage Active Positions (Exits)
        for d in list(self.active_trades.keys()):
            trade_info = self.active_trades[d]
            trade_info['bars_held'] += 1
            
            pos = self.getposition(d)
            if not pos:
                del self.active_trades[d]
                continue
                
            exit_triggered = False
            reason = ""
            
            if self.inds[d]['rsi'][0] > self.p.rsi_exit:
                exit_triggered = True
                reason = 'Take Profit (RSI>55)'
            elif d.close[0] <= trade_info['entry_price'] * (1 - self.p.stop_loss_pct):
                exit_triggered = True
                reason = 'Stop Loss (5%)'
            elif trade_info['bars_held'] >= self.p.time_exit_days:
                exit_triggered = True
                reason = 'Time Exit (15 days)'
                
            if exit_triggered:
                self.close(data=d)
                self.exit_reasons[reason] += 1
                trade_info['exit_reason'] = reason
                trade_info['exit_date'] = self.datetime.date(0)
                trade_info['exit_price'] = d.close[0]

        # 2. Check NIFTY Regime
        nifty_bull = self.nifty.close[0] > self.nifty_sma200[0]
        nifty_sideways = (-0.08 <= self.nifty_ret20[0] <= 0.08)
        
        if not (nifty_bull and nifty_sideways):
            return

        # 3. Entry Logic
        open_slots = self.p.max_positions - len(self.active_trades)
        if open_slots <= 0:
            return
            
        buy_candidates = []
        for d in self.stocks:
            if d not in self.active_trades and self.getposition(d).size == 0:
                if self.inds[d]['rsi_cross_up'][0] == 1.0:
                    buy_candidates.append({
                        'data': d,
                        'rsi': self.inds[d]['rsi'][0]
                    })
                    
        if buy_candidates:
            # Sort by lowest RSI preferred
            buy_candidates.sort(key=lambda x: x['rsi'])
            # Take up to 'open_slots' candidates
            for candidate in buy_candidates[:open_slots]:
                d = candidate['data']
                # 33% sizing per position (3 max)
                target_value = self.broker.getvalue() * 0.33
                size = int(target_value / d.close[0])
                if size > 0:
                    self.buy(data=d, size=size)
                    self.active_trades[d] = {
                        'entry_date': self.datetime.date(0),
                        'entry_price': d.close[0],
                        'entry_rsi': candidate['rsi'],
                        'bars_held': 0,
                        'size': size
                    }

    def notify_order(self, order):
        if self.datetime.date(0) < OOS_START_DATE:
            return
            
        if order.status in [order.Completed]:
            d = order.data
            if order.isbuy():
                # Update with actual execution price
                if d in self.active_trades:
                    self.active_trades[d]['entry_price'] = order.executed.price
            elif order.issell():
                # Calculate PnL and log trade
                if d in self.active_trades:
                    trade_info = self.active_trades[d]
                    pnl = order.executed.pnl
                    # subtract commission from PNL since pnl doesn't include comm
                    net_pnl = pnl - order.executed.comm
                    self.stock_pnl[d._name] += net_pnl
                    
                    pnl_pct = (order.executed.price / trade_info['entry_price']) - 1
                    
                    self.trade_logs.append({
                        'Entry Date': trade_info['entry_date'],
                        'Stock': d._name,
                        'EnPrice': trade_info['entry_price'],
                        'EnRSI': trade_info['entry_rsi'],
                        'ExPrice': order.executed.price,
                        'PnL%': pnl_pct * 100,
                        'Days': trade_info['bars_held'],
                        'Reason': trade_info.get('exit_reason', 'Closed')
                    })
                    del self.active_trades[d]

def run_backtest():
    print(f"Downloading data for {len(UNIVERSE)} stocks...")
    data = yf.download(UNIVERSE + ['^NSEI'], start=START_DATE, end=END_DATE, progress=False)

    try:
        if isinstance(data.columns, pd.MultiIndex):
            nifty_df = data.xs('^NSEI', level=1, axis=1)
        else:
            nifty_df = data['^NSEI']
    except Exception:
        nifty_df = data['^NSEI']
        
    nifty_df.dropna(inplace=True)

    cerebro = bt.Cerebro()
    cerebro.broker.setcash(INITIAL_CAPITAL)
    cerebro.broker.setcommission(commission=0.001) # 0.1% commission
    
    nifty_data = bt.feeds.PandasData(dataname=nifty_df, name='NIFTY', fromdate=pd.to_datetime(START_DATE))
    cerebro.adddata(nifty_data)

    valid_stocks = 0
    for stock in UNIVERSE:
        try:
            if isinstance(data.columns, pd.MultiIndex):
                df = data.xs(stock, level=1, axis=1).dropna()
            else:
                df = data[stock].dropna()
                
            if len(df) >= 200:
                d = bt.feeds.PandasData(dataname=df, name=stock, fromdate=pd.to_datetime(START_DATE))
                cerebro.adddata(d)
                valid_stocks += 1
        except Exception as e:
            print(f"Error loading {stock}: {e}")

    print(f"Loaded {valid_stocks} out of {len(UNIVERSE)} stocks successfully.")

    cerebro.addstrategy(Phase3Validation)
    
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe', riskfreerate=0.05, annualize=True)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')

    print("\nRunning Validation Phase 3...")
    results = cerebro.run()
    strat = results[0]

    final_portfolio_value = cerebro.broker.getvalue()
    total_return = (final_portfolio_value / INITIAL_CAPITAL) - 1.0

    # OOS Benchmark (NIFTY) validation split
    nifty_oos = nifty_df.loc[OOS_START_DATE.isoformat():END_DATE]
    if len(nifty_oos) > 0:
        nifty_oos_ret = (nifty_oos['Close'].iloc[-1] / nifty_oos['Close'].iloc[0]) - 1.0
    else:
        nifty_oos_ret = 0.0

    sharpe = strat.analyzers.sharpe.get_analysis().get('sharperatio', 0.0)
    max_dd = strat.analyzers.drawdown.get_analysis().get('max', {}).get('drawdown', 0.0)
    trades_info = strat.analyzers.trades.get_analysis()
    
    total_trades = trades_info.get('total', {}).get('closed', 0)
    won_trades = trades_info.get('won', {}).get('total', 0)
    lost_trades = trades_info.get('lost', {}).get('total', 0)
    win_rate = (won_trades / total_trades) * 100 if total_trades > 0 else 0.0
    
    avg_hold = sum([t['Days'] for t in strat.trade_logs]) / max(total_trades, 1)

    # Save Results to File
    with open('clean_rebuild/holdout_results.txt', 'w', encoding='utf-8') as f:
        f.write("=== FINAL HOLDOUT RESULTS (2023-2024) ===\n")
        f.write("UNIVERSE: 10 Statistically Mean-Reverting Stocks\n")
        f.write(f"Parameters: RSI(14) cross 40 | SL: 5% | Time: 15 | Sizing: 33% | Capital: ₹5L\n")
        f.write("-" * 60 + "\n")
        
        f.write(f"Total Return: {total_return*100:.2f}% (Bench NIFTY: {nifty_oos_ret*100:.2f}%)\n")
        f.write(f"Sharpe Ratio: {sharpe if sharpe is not None else 0.0:.3f}\n")
        f.write(f"Max Drawdown: {max_dd:.2f}%\n")
        f.write(f"Win Rate: {win_rate:.2f}% ({won_trades}W / {lost_trades}L)\n")
        f.write(f"Total Trades: {total_trades}\n")
        f.write(f"Avg Holding : {avg_hold:.1f} days\n")
        f.write(f"Final Capital: ₹{final_portfolio_value:,.2f}\n")
        f.write("-" * 60 + "\n")
        
        f.write("EXIT REASONS BREAKDOWN:\n")
        for reason, count in strat.exit_reasons.items():
            f.write(f"- {reason}: {count}\n")
        f.write("-" * 60 + "\n")
        
        f.write("PER STOCK PNL CONTRIBUTION (₹):\n")
        for stock, pnl in strat.stock_pnl.items():
            if pnl != 0:
                f.write(f"- {stock:15} : ₹{pnl:,.2f}\n")
        f.write("-" * 60 + "\n")
        
        f.write("TRADE LOG (2023-2024 HOLDOUT):\n")
        f.write(f"{'Entry Date':12} | {'Stock':15} | {'EnPrice':8} | {'EnRSI':5} | {'ExPrice':8} | {'PnL%':6} | {'Days':4} | {'Reason'}\n")
        f.write("-" * 90 + "\n")
        for t in strat.trade_logs:
            f.write(f"{t['Entry Date'].isoformat():12} | {t['Stock']:15} | {t['EnPrice']:8.2f} | {t['EnRSI']:5.1f} | {t['ExPrice']:8.2f} | {t['PnL%']:6.2f} | {t['Days']:4d} | {t['Reason']}\n")
            
        f.write("\n=======================================================\n")
        f.write("HOLDOUT TEST COMPLETE — NO FURTHER PARAMETER CHANGES\n")
        f.write("=======================================================\n")
        
        f.write("\n=== VALIDATION VS HOLDOUT COMPARISON ===\n")
        f.write(f"{'Metric':20} | {'Validation (2020-22)':22} | {'Holdout (2023-24)'}\n")
        f.write("-" * 65 + "\n")
        f.write(f"{'Total Return':20} | {'25.47%':22} | {total_return*100:.2f}%\n")
        f.write(f"{'Sharpe Ratio':20} | {'-0.530':22} | {sharpe if sharpe is not None else 0.0:.3f}\n")
        f.write(f"{'Max Drawdown':20} | {'11.78%':22} | {max_dd:.2f}%\n")
        f.write(f"{'Win Rate':20} | {'65.79%':22} | {win_rate:.2f}%\n")
        f.write(f"{'Total Trades':20} | {'76':22} | {total_trades}\n")
        
    print(f"\nFinal Capital: ₹{final_portfolio_value:,.2f}")
    print(f"Total Return: {total_return*100:.2f}%")
    print("\n=======================================================")
    print("HOLDOUT TEST COMPLETE — NO FURTHER PARAMETER CHANGES")
    print("=======================================================")
    print("Full details saved to clean_rebuild/holdout_results.txt")

if __name__ == '__main__':
    run_backtest()
