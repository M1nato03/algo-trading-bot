import backtrader as bt
import yfinance as yf
import pandas as pd
import numpy as np
import datetime
import warnings

warnings.filterwarnings('ignore')

# Configuration
UNIVERSE = [
    # Original 10
    'HDFCBANK.NS', 'ICICIBANK.NS', 'AXISBANK.NS', 'KOTAKBANK.NS',
    'HINDUNILVR.NS', 'ASIANPAINT.NS', 'NESTLEIND.NS', 'TITAN.NS',
    'BRITANNIA.NS', 'PIDILITIND.NS',
    # New 30
    'RELIANCE.NS', 'TCS.NS', 'INFY.NS', 'WIPRO.NS', 'HCLTECH.NS',
    'TECHM.NS', 'LTIM.NS', 'BAJFINANCE.NS', 'BAJAJFINSV.NS',
    'SBIN.NS', 'INDUSINDBK.NS', 'MARUTI.NS', 'M&M.NS',
    'HEROMOTOCO.NS', 'BAJAJ-AUTO.NS', 'EICHERMOT.NS', 'TATAMOTORS.NS',
    'SUNPHARMA.NS', 'DRREDDY.NS', 'CIPLA.NS', 'DIVISLAB.NS',
    'ULTRACEMCO.NS', 'LT.NS', 'POWERGRID.NS', 'NTPC.NS',
    'ONGC.NS', 'COALINDIA.NS', 'JSWSTEEL.NS', 'TATASTEEL.NS'
]
# Removed KOTAK.NS to prevent duplicate/invalid with KOTAKBANK.NS
# That makes it 39 stocks, totally fine.

START_DATE = '2018-01-01'
END_DATE = '2024-01-01'
OOS_START_DATE = datetime.date(2022, 3, 15)
CAPITAL = 100000.0

class MeanReversionV2(bt.Strategy):
    params = (
        ('rsi_period', 14),
        ('rsi_entry', 40),
        ('rsi_exit', 52),
        ('sma_long', 50),
        ('nifty_sma', 200),
        ('nifty_ret_period', 20),
        ('stop_loss_pct', 0.05),
        ('time_exit_days', 10),
        ('max_positions', 3),
        ('trade_size_pct', 0.33),
    )

    def __init__(self):
        self.nifty = self.datas[0]
        self.stocks = self.datas[1:]
        
        # NIFTY Indicators
        self.nifty_sma200 = bt.ind.SMA(self.nifty.close, period=self.p.nifty_sma)
        self.nifty_ret20 = (self.nifty.close - self.nifty.close(-self.p.nifty_ret_period)) / self.nifty.close(-self.p.nifty_ret_period)
        
        # Stock Indicators
        self.inds = {}
        for d in self.stocks:
            self.inds[d] = {}
            self.inds[d]['rsi'] = bt.ind.RSI_Safe(d.close, period=self.p.rsi_period)
            self.inds[d]['sma50'] = bt.ind.SMA(d.close, period=self.p.sma_long)
            self.inds[d]['rsi_cross_up'] = bt.ind.CrossUp(self.inds[d]['rsi'], self.p.rsi_entry)
            
        self.active_trades = {} # data._name -> trade_info dict
        
        # Tracking metrics
        self.trades_log = []
        self.exit_reasons = {f'Take Profit (RSI>{self.p.rsi_exit})': 0, 'Stop Loss (5%)': 0, 'Time Exit (15 days)': 0}
        self.stock_pnl = {d._name: 0.0 for d in self.stocks}

    def next(self):
        if self.datetime.date(0) < OOS_START_DATE:
            return

        # Advance bars held and handle exits
        stocks_to_close = []
        for d_name, trade in self.active_trades.items():
            trade['bars_held'] += 1
            d = trade['data']
            pos = self.getposition(d)
            
            if not pos:
                stocks_to_close.append(d_name)
            else:
                exit_triggered = False
                exit_reason = ""
                
                # 1. RSI > 60
                if self.inds[d]['rsi'][0] > self.p.rsi_exit:
                    exit_triggered = True
                    exit_reason = f"Take Profit (RSI>{self.p.rsi_exit})"
                # 2. Stop Loss 5%
                elif d.close[0] <= trade['entry_price'] * (1 - self.p.stop_loss_pct):
                    exit_triggered = True
                    exit_reason = "Stop Loss (5%)"
                # 3. Time Exit
                elif trade['bars_held'] >= self.p.time_exit_days:
                    exit_triggered = True
                    exit_reason = "Time Exit (15 days)"
                
                if exit_triggered:
                    self.close(data=d)
                    trade['exit_reason_pending'] = exit_reason
                    stocks_to_close.append(d_name)

        # Remove closed trades from active dict (they will actually close tomorrow)
        # We just remove them from tracking so we know we have free slots
        for s in stocks_to_close:
            if s in self.active_trades and self.active_trades[s].get('exit_reason_pending') is None:
                # the position was externally closed or 0
                del self.active_trades[s]

        # NIFTY conditions for Entry
        nifty_bull_regime = self.nifty.close[0] > self.nifty_sma200[0]
        nifty_sideways = (-0.08 <= self.nifty_ret20[0] <= 0.08)
        
        # Determine available slots
        # Count only positions that are NOT pending exit
        active_holding_count = len([t for t in self.active_trades.values() if t.get('exit_reason_pending') is None])
        slots_available = self.p.max_positions - active_holding_count
        
        if slots_available > 0 and nifty_bull_regime and nifty_sideways:
            buy_candidates = []
            for d in self.stocks:
                if d._name in self.active_trades:
                    continue # Already holding
                if d.close[0] > self.inds[d]['sma50'][0]:
                    if self.inds[d]['rsi_cross_up'][0] == 1.0:
                        buy_candidates.append({
                            'data': d,
                            'rsi': self.inds[d]['rsi'][0]
                        })
            
            if buy_candidates:
                # Lowest RSI first
                buy_candidates.sort(key=lambda x: x['rsi'])
                
                for candidate in buy_candidates[:slots_available]:
                    d = candidate['data']
                    target_value = self.broker.getvalue() * self.p.trade_size_pct
                    size = int(target_value / d.close[0])
                    
                    if size > 0:
                        self.buy(data=d, size=size)
                        self.active_trades[d._name] = {
                            'data': d,
                            'bars_held': 0,
                            'rsi_at_entry': candidate['rsi'],
                            'entry_price': d.close[0],
                            'entry_date': self.datetime.date(0)
                        }

    def notify_order(self, order):
        if order.status in [order.Completed]:
            d_name = order.data._name
            if order.isbuy():
                if d_name in self.active_trades:
                    self.active_trades[d_name]['entry_price'] = order.executed.price
            elif order.issell():
                if d_name in self.active_trades:
                    trade = self.active_trades[d_name]
                    exit_reason = trade.get('exit_reason_pending', 'Unknown')
                    if trade['entry_price'] > 0:
                        pnl_pct = (order.executed.price / trade['entry_price']) - 1
                    else:
                        pnl_pct = 0
                    
                    self.trades_log.append({
                        'Stock': d_name,
                        'Entry Date': trade['entry_date'],
                        'Entry Price': trade['entry_price'],
                        'Entry RSI': trade['rsi_at_entry'],
                        'Exit Date': self.datetime.date(0),
                        'Exit Price': order.executed.price,
                        'Exit Reason': exit_reason,
                        'Days Held': trade['bars_held'],
                        'PnL %': pnl_pct * 100
                    })
                    
                    if exit_reason in self.exit_reasons:
                        self.exit_reasons[exit_reason] += 1
                    self.stock_pnl[d_name] += order.executed.pnl
                    del self.active_trades[d_name]

def run_backtest():
    print("Downloading data for 39 stocks...")
    data = yf.download(UNIVERSE + ['^NSEI'], start=START_DATE, end=END_DATE, progress=False)

    cerebro = bt.Cerebro()
    cerebro.broker.setcash(CAPITAL)
    cerebro.broker.setcommission(commission=0.001)

    try:
        if isinstance(data.columns, pd.MultiIndex):
            nifty_df = data.xs('^NSEI', level=1, axis=1)
        else:
            nifty_df = data['^NSEI']
    except:
        nifty_df = data['^NSEI']
        
    nifty_df.dropna(inplace=True)
    if len(nifty_df) < 200:
        print("NIFTY data too small. Aborting.")
        return

    # Diagnostic Prints
    print("Calculating diagnostics...")
    try:
        n_sma200 = nifty_df['Close'].rolling(200).mean()
        n_ret20 = nifty_df['Close'].pct_change(20)
        # OOS period mask
        oos_mask = pd.Series([d >= OOS_START_DATE for d in nifty_df.index.date], index=nifty_df.index)
        sideways_mask = (nifty_df['Close'] > n_sma200) & (n_ret20 >= -0.08) & (n_ret20 <= 0.08)
        
        total_days = int(oos_mask.sum())
        total_sideways = int((sideways_mask & oos_mask).sum())
        print(f"Total days classified as sideways (in OOS): {total_sideways} out of {total_days} total days")
        
        total_rsi_signals = 0
        for stock in UNIVERSE:
            try:
                if isinstance(data.columns, pd.MultiIndex):
                    df = data.xs(stock, level=1, axis=1).dropna()
                else:
                    df = data[stock].dropna()
                
                delta = df['Close'].diff()
                gain = delta.where(delta > 0, 0).ewm(alpha=1/14, adjust=False).mean()
                loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/14, adjust=False).mean()
                rs = gain / loss
                rsi = 100 - (100 / (1 + rs))
                
                s_mask = (df.index >= pd.Timestamp(OOS_START_DATE))
                # Count < 40
                total_rsi_signals += ((rsi < 40) & s_mask).sum()
            except:
                pass
        print(f"Total RSI < 40 signals found in universe (in OOS): {total_rsi_signals}")
    except Exception as e:
        print("Diagnostic error:", e)

    nifty_data = bt.feeds.PandasData(dataname=nifty_df, name='NIFTY')
    cerebro.adddata(nifty_data)

    for stock in UNIVERSE:
        try:
            if isinstance(data.columns, pd.MultiIndex):
                df = data.xs(stock, level=1, axis=1).dropna()
            else:
                df = data[stock].dropna()
                
            if len(df) >= 200:
                d = bt.feeds.PandasData(dataname=df, name=stock)
                cerebro.adddata(d)
            else:
                print(f"Skipping {stock} due to insufficient data ({len(df)} rows)")
        except Exception as e:
            print(f"Error accessing {stock}: {e}")

    cerebro.addstrategy(MeanReversionV2)
    
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe', riskfreerate=0.0)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    cerebro.addanalyzer(bt.analyzers.TimeReturn, _name='returns')

    print(f"Starting balance: \u20b9{CAPITAL:,.2f}")
    
    results = cerebro.run()
    strat = results[0]
    
    final_value = cerebro.broker.getvalue()
    print(f"Final balance: \u20b9{final_value:,.2f}")

    nifty_oos = nifty_df.loc[OOS_START_DATE:]
    if len(nifty_oos) > 0:
        nifty_ret = (nifty_oos['Close'].iloc[-1] / nifty_oos['Close'].iloc[0]) - 1
    else:
        nifty_ret = 0.0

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
    output.append("=== MEAN REVERSION v2 BACKTEST RESULTS (OOS ONLY) ===")
    output.append(f"OOS Period: {OOS_START_DATE} to {END_DATE}")
    output.append(f"Universe: {len(UNIVERSE)} Large Cap Stocks")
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
    
    with open('results_mr_v2.txt', 'w', encoding='utf-8') as f:
        f.write(final_text)

if __name__ == '__main__':
    run_backtest()
