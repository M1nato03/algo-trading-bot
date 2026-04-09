import yfinance as yf
import pandas as pd
import backtrader as bt
from momentum_rotation_v4 import MomentumRotationV4, UNIVERSE_V4
import warnings
warnings.filterwarnings('ignore')

def get_mom_return():
    print(f"Running Mom v4 for 2022...")
    start_str, end_str = '2022-01-01', '2023-01-01'
    fetch_start = '2021-01-01'
    data = yf.download(UNIVERSE_V4 + ['^NSEI'], start=fetch_start, end=end_str, progress=False)

    try:
        if isinstance(data.columns, pd.MultiIndex):
            nifty_df = data.xs('^NSEI', level=1, axis=1)
        else:
            nifty_df = data['^NSEI']
    except:
        nifty_df = data['^NSEI']
    nifty_df.dropna(inplace=True)

    cerebro = bt.Cerebro()
    cerebro.broker.setcash(500000)
    
    nifty_data = bt.feeds.PandasData(dataname=nifty_df, name='NIFTY', fromdate=pd.to_datetime(start_str))
    cerebro.adddata(nifty_data)

    for stock in UNIVERSE_V4:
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

    cerebro.addstrategy(MomentumRotationV4)
    cerebro.run()
    final_value = cerebro.broker.getvalue()
    strat_ret = (final_value / 500000) - 1
    
    print(f"Momentum v4 Return 2022: {strat_ret*100:.2f}%")

get_mom_return()
