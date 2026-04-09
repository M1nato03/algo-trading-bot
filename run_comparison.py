import yfinance as yf
import pandas as pd
import datetime
import backtrader as bt
import warnings
warnings.filterwarnings('ignore')

UNIVERSE_V1 = [
    'HDFCBANK.NS', 'ICICIBANK.NS', 'AXISBANK.NS', 'KOTAKBANK.NS',
    'HINDUNILVR.NS', 'ASIANPAINT.NS', 'NESTLEIND.NS', 'TITAN.NS',
    'BRITANNIA.NS', 'PIDILITIND.NS'
]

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
    )

    def __init__(self):
        self.nifty = self.datas[0]
        self.stocks = self.datas[1:]
        
        self.nifty_sma200 = bt.ind.SMA(self.nifty.close, period=self.p.nifty_sma)
        self.nifty_ret20 = (self.nifty.close - self.nifty.close(-self.p.nifty_ret_period)) / self.nifty.close(-self.p.nifty_ret_period)
        
        self.inds = {}
        for d in self.stocks:
            self.inds[d] = {}
            self.inds[d]['rsi'] = bt.ind.RSI_Safe(d.close, period=self.p.rsi_period)
            self.inds[d]['sma50'] = bt.ind.SMA(d.close, period=self.p.sma_long)
            self.inds[d]['rsi_cross_up'] = bt.ind.CrossUp(self.inds[d]['rsi'], self.p.rsi_entry)
            
        self.active_trade = None

    def next(self):
        # Allow running immediately (cerebro start/end filters data)
        if self.active_trade:
            self.active_trade['bars_held'] += 1
            d = self.active_trade['data']
            pos = self.getposition(d)
            
            if not pos:
                self.active_trade = None
            else:
                exit_triggered = False
                if self.inds[d]['rsi'][0] > self.p.rsi_exit:
                    exit_triggered = True
                elif d.close[0] <= self.active_trade['entry_price'] * (1 - self.p.stop_loss_pct):
                    exit_triggered = True
                elif self.active_trade['bars_held'] >= self.p.time_exit_days:
                    exit_triggered = True
                
                if exit_triggered:
                    self.close(data=d)

        # NIFTY conditions for Entry
        nifty_bull_regime = self.nifty.close[0] > self.nifty_sma200[0]
        nifty_sideways = (-0.05 <= self.nifty_ret20[0] <= 0.05)
        
        if self.active_trade is None and nifty_bull_regime and nifty_sideways:
            buy_candidates = []
            for d in self.stocks:
                if d.close[0] > self.inds[d]['sma50'][0] and self.inds[d]['rsi_cross_up'][0] == 1.0:
                    buy_candidates.append({
                        'data': d,
                        'rsi': self.inds[d]['rsi'][0]
                    })
            if buy_candidates:
                buy_candidates.sort(key=lambda x: x['rsi'])
                d = buy_candidates[0]['data']
                target_value = self.broker.getvalue() * 0.95
                size = int(target_value / d.close[0])
                if size > 0:
                    self.buy(data=d, size=size)
                    self.active_trade = {
                        'data': d, 'bars_held': 0, 'entry_price': d.close[0]
                    }

    def notify_order(self, order):
        if order.status in [order.Completed]:
            if order.isbuy() and self.active_trade:
                self.active_trade['entry_price'] = order.executed.price
            elif order.issell():
                self.active_trade = None


def get_mr_return(start_str, end_str):
    print(f"Running MR v1 for {start_str} to {end_str}...")
    fetch_start = (pd.to_datetime(start_str) - pd.Timedelta(days=365)).strftime('%Y-%m-%d')
    data = yf.download(UNIVERSE_V1 + ['^NSEI'], start=fetch_start, end=end_str, progress=False)

    try:
        if isinstance(data.columns, pd.MultiIndex):
            nifty_df = data.xs('^NSEI', level=1, axis=1)
        else:
            nifty_df = data['^NSEI']
    except:
        nifty_df = data['^NSEI']
    nifty_df.dropna(inplace=True)

    cerebro = bt.Cerebro()
    cerebro.broker.setcash(100000)
    
    nifty_data = bt.feeds.PandasData(dataname=nifty_df, name='NIFTY', fromdate=pd.to_datetime(start_str))
    cerebro.adddata(nifty_data)

    for stock in UNIVERSE_V1:
        try:
            if isinstance(data.columns, pd.MultiIndex):
                df = data.xs(stock, level=1, axis=1).dropna()
            else:
                df = data[stock].dropna()
            if len(df) >= 200:
                d = bt.feeds.PandasData(dataname=df, name=stock, fromdate=pd.to_datetime(start_str))
                cerebro.adddata(d)
        except Exception as e:
            pass

    cerebro.addstrategy(MeanReversionV1)
    results = cerebro.run()
    final_value = cerebro.broker.getvalue()
    
    # Calculate NIFTY Return EXACTLY over the trading period
    nifty_oos = nifty_df.loc[start_str:end_str]
    nifty_ret = (nifty_oos['Close'].iloc[-1] / nifty_oos['Close'].iloc[0]) - 1 if len(nifty_oos) > 0 else 0
    strat_ret = (final_value / 100000) - 1
    
    return strat_ret, nifty_ret

ret_A, nifty_A = get_mr_return('2015-01-01', '2019-01-01')
ret_B, nifty_B = get_mr_return('2022-01-01', '2023-01-01')

print(f"\nPERIOD A (2015-2018):")
print(f"Mean Reversion v1 Return: {ret_A*100:.2f}%")
print(f"NIFTY Return: {nifty_A*100:.2f}%")

print(f"\nPERIOD B (2022-2022):")
print(f"Mean Reversion v1 Return: {ret_B*100:.2f}%")
print(f"NIFTY Return: {nifty_B*100:.2f}%")
