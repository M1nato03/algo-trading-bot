import os
import sys
import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime
import time

sys.stdout.reconfigure(encoding='utf-8')

# ─── Configuration ──────────────────────────────────────────
# Using the standard NIFTY 200 baseline string arrays
NIFTY_200_STOCKS = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "HINDUNILVR",
    "BAJFINANCE", "AXISBANK", "KOTAKBANK", "MARUTI", "SUNPHARMA",
    "TITAN", "ASIANPAINT", "WIPRO", "HCLTECH", "ULTRACEMCO",
    "NTPC", "POWERGRID", "ONGC", "COALINDIA", "LT", "SBIN",
    "BAJAJFINSV", "NESTLEIND", "BRITANNIA", "JSWSTEEL", "TATASTEEL",
    "HINDALCO", "DRREDDY", "CIPLA", "DIVISLAB", "BHARTIARTL",
    "EICHERMOT", "M&M", "HEROMOTOCO", "BAJAJ-AUTO", "ADANIENT",
    "ADANIPORTS", "INDUSINDBK", "SBILIFE", "HDFCLIFE", "TECHM",
    "TATAMOTORS", "LTIM", "PIDILITIND", "HAVELLS", "DABUR", "MARICO",
    "GODREJCP", "MUTHOOTFIN", "CHOLAFIN", "SHRIRAMFIN",
    "ICICIGI", "TATACONSUM", "APOLLOHOSP", "FORTIS",
    "HAL", "BEL", "BHEL", "CONCOR", "IRCTC", "PFC", "REC",
    "ADANIPOWER", "ADANIGREEN", "DMART", "TATAELXSI", "PERSISTENT", "COFORGE",
    "MPHASIS", "KPITTECH", "MAXHEALTH", "ABB", "ACC", "AMBUJACEM", "ASHOKLEY", "AUROPHARMA",
    "BANKBARODA", "BERGEPAINT", "BIOCON", "BOSCHLTD",
    "CANBK", "COLPAL", "CROMPTON", "CUB", "CUMMINSIND",
    "DLF", "GAIL", "GLAND", "GLENMARK", "GMRINFRA",
    "GODREJPROP", "IDFCFIRSTB", "IEX", "IGL",
    "INDIANB", "INDHOTEL", "INDUSTOWER", "IOC",
    "IRFC", "IPCALAB", "JINDALSTEL",
    "JUBLFOOD", "LAURUSLABS", "LICHSGFIN", "LICI",
    "LUPIN", "MGL", "MANAPPURAM", "MFSL",
    "MOTHERSON", "NAM-INDIA", "NATIONALUM",
    "NAUKRI", "NMDC", "OBEROIRLTY", "OFSS",
    "PAGEIND", "PETRONET", "POLYCAB", "PIIND",
    "PNB", "SAIL", "SBICARD", "SRF",
    "SIEMENS", "SYNGENE", "TATACOMM", "TATAPOWER",
    "TORNTPHARM", "TRENT", "UBL", "UNIONBANK",
    "UPL", "VEDL", "VOLTAS", "ZEEL",
    "ZYDUSLIFE", "PHOENIXLTD", "SUZLON",
    "FEDERALBNK", "KALYANKJIL", "BSOFT",
    "DEEPAKNTR", "ALKEM", "APLLTD", "ASTRAL", "BALKRISIND",
    "BATAINDIA", "CANFINHOME", "COROMANDEL", "ESCORTS",
    "EXIDEIND", "HDFCAMC", "HONAUT", "IDEA",
    "JKCEMENT", "JSL", "LALPATHLAB", "MCX",
    "METROPOLIS", "MRF", "NAVINFLUOR",
    "RAJESHEXPO", "RAMCOCEM", "STAR", "SUNTV",
    "TATACHEM", "TORNTPOWER", "TVSMOTOR",
    "WHIRLPOOL",
]
NIFTY_200 = list(set(NIFTY_200_STOCKS))

BENCHMARK = "^NSEI"
TOP_N = 10
MOM_PERIOD = 252
NIFTY_SMA_PERIOD = 200
ROUND_TRIP_COST = 0.0035
STCG_RATE = 0.20

PERIODS = [
    {"name": "2015-2018", "start": "2015-01-01", "end": "2018-12-31", "warmup": "2014-01-01"},
    {"name": "2019-2021", "start": "2019-01-01", "end": "2021-12-31", "warmup": "2018-01-01"},
    {"name": "2022-2024", "start": "2022-01-01", "end": "2024-12-31", "warmup": "2021-01-01"}
]

def get_data(ticker, start, end):
    df = yf.download(ticker, start=start, end=end, progress=False)
    if hasattr(df.columns, "droplevel"):
        try: df.columns = df.columns.droplevel("Ticker")
        except: df.columns = df.columns.droplevel(-1)
    df.dropna(subset=['Close'], inplace=True)
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    return df

def simulate_walkforward(combined_prices, combined_volume, nifty_aligned, nifty_pct_aligned, valid_universe, start_date, end_date, freq_days, start_capital):
    # Slice exactly to the active evaluation period
    eval_dt = pd.to_datetime(start_date)
    prices = combined_prices[combined_prices.index >= eval_dt]
    nifty = nifty_aligned[nifty_aligned.index >= eval_dt]
    
    # But wait, Momentum calculation needs the PRIOR 252 days from combined_prices!
    mom_252 = combined_prices.pct_change(periods=MOM_PERIOD)
    mom_252 = mom_252[mom_252.index >= eval_dt]

    nifty_sma = nifty_aligned.rolling(NIFTY_SMA_PERIOD).mean()
    nifty_sma = nifty_sma[nifty_sma.index >= eval_dt]
    regime_bull = (nifty > nifty_sma).astype(int)
    
    dates = prices.index
    cash = start_capital
    portfolio = {}
    equity_curve = []
    trade_count = 0
    days_since_rebalance = freq_days
    max_equity = start_capital
    max_dd = 0.0

    if len(dates) == 0:
        return {"return": 0, "dd": 0, "trades": 0, "final": start_capital, "sharpe": 0, "daily_returns": pd.Series(dtype=float)}

    for i in range(len(dates)):
        dt = dates[i]
        bull = regime_bull.iloc[i]
        days_since_rebalance += 1
        
        current_eq = cash
        for sym, pos in portfolio.items():
            current_eq += pos['shares'] * prices[sym].iloc[i]
            
        equity_curve.append(current_eq)
        max_equity = max(max_equity, current_eq)
        if max_equity > 0:
            dd = (max_equity - current_eq) / max_equity * 100
            if dd > max_dd: max_dd = float(dd)
            
        if not bull:
            if portfolio:
                for sym, pos in list(portfolio.items()):
                    exit_p = prices[sym].iloc[i]
                    val = pos['shares'] * exit_p
                    cost = val * (ROUND_TRIP_COST / 2)
                    cash += (val - cost)
                    gain = (exit_p - pos['entry_price']) * pos['shares'] - cost
                    if gain > 0: cash -= (gain * STCG_RATE)
                    trade_count += 1
                portfolio.clear()
            continue
            
        if days_since_rebalance >= freq_days:
            days_since_rebalance = 0
            row_mom = mom_252.iloc[i-1].dropna() if i > 0 else mom_252.iloc[i].dropna()
            
            # Subselect only active universe elements
            active_row = row_mom[row_mom.index.intersection(valid_universe)]
            if len(active_row) < 5:
                continue
                
            top_stocks = active_row.sort_values(ascending=False).head(TOP_N).index.tolist()
            
            for sym in list(portfolio.keys()):
                if sym not in top_stocks:
                    pos = portfolio[sym]
                    exit_p = prices[sym].iloc[i]
                    val = pos['shares'] * exit_p
                    cost = val * (ROUND_TRIP_COST / 2)
                    cash += (val - cost)
                    gain = (exit_p - pos['entry_price']) * pos['shares'] - cost
                    if gain > 0: cash -= (gain * STCG_RATE)
                    del portfolio[sym]
                    trade_count += 1
            
            est_value = cash
            for sym, pos in portfolio.items():
                est_value += pos['shares'] * prices[sym].iloc[i]
                
            target_per_stock = est_value / TOP_N
            
            for sym in top_stocks:
                current_val = portfolio[sym]['shares'] * prices[sym].iloc[i] if sym in portfolio else 0
                delta_val = target_per_stock - current_val
                
                if delta_val > 0:
                    buy_price = prices[sym].iloc[i]
                    cost_factor = 1.0 + (ROUND_TRIP_COST/2)
                    shares_to_buy = int(delta_val / (buy_price * cost_factor))
                    if shares_to_buy > 0:
                        buy_cost = shares_to_buy * buy_price * cost_factor
                        if cash >= buy_cost:
                            cash -= buy_cost
                            if sym in portfolio:
                                old_s = portfolio[sym]['shares']
                                old_p = portfolio[sym]['entry_price']
                                new_s = old_s + shares_to_buy
                                new_p = ((old_s * old_p) + (shares_to_buy * buy_price)) / new_s
                                portfolio[sym] = {'shares': new_s, 'entry_price': new_p}
                            else:
                                portfolio[sym] = {'shares': shares_to_buy, 'entry_price': buy_price}
                            trade_count += 1
                            
                elif delta_val < 0:
                    sell_val = abs(delta_val)
                    sell_price = prices[sym].iloc[i]
                    shares_to_sell = int(sell_val / sell_price)
                    if sym in portfolio and shares_to_sell > 0:
                        pos = portfolio[sym]
                        shares_to_sell = min(shares_to_sell, pos['shares'])
                        val = shares_to_sell * sell_price
                        cost = val * (ROUND_TRIP_COST/2)
                        cash += (val - cost)
                        gain = (sell_price - pos['entry_price']) * shares_to_sell - cost
                        if gain > 0: cash -= (gain * STCG_RATE)
                        pos['shares'] -= shares_to_sell
                        if pos['shares'] <= 0: del portfolio[sym]
                        trade_count += 1

    final_eq = cash
    for sym, pos in portfolio.items():
        if sym in prices.columns:
            final_eq += pos['shares'] * prices[sym].iloc[-1]
            
    total_ret = ((final_eq / start_capital) - 1) * 100
    eq_series = pd.Series(equity_curve)
    daily_returns = eq_series.pct_change().dropna()
    avg_daily_ret = daily_returns.mean()
    std_daily_ret = daily_returns.std()
    
    sharpe = 0.0
    if std_daily_ret > 0:
        annualized_ret = (1 + avg_daily_ret) ** 252 - 1
        sharpe = (annualized_ret - 0.07) / (std_daily_ret * np.sqrt(252))
        
    return {"return": total_ret, "dd": max_dd, "trades": trade_count, "final": final_eq, "sharpe": sharpe, "daily_returns": daily_returns}

def main():
    t1 = time.time()
    print("⏳ Beginning Point-in-Time 3-Period Quality Proxy Walk-Forward")
    
    out = []
    out.append("="*60)
    out.append("🛡️ POINT-IN-TIME QUALITY PROXY WALKFORWARD (TOP 10)")
    out.append("="*60)

    total_wf_returns = pd.Series(dtype=float)
    capital = 500000.0
    total_trades = 0
    
    for p in PERIODS:
        print(f"\n[{p['name']}] Downloading data from {p['warmup']} to {p['end']}...")
        nifty_df = get_data(BENCHMARK, p['warmup'], p['end'])
        nifty_close = nifty_df['Close']
        nifty_pct = nifty_close.pct_change()
        
        dfs = {}
        for sym in NIFTY_200:
            df = get_data(sym + ".NS", p['warmup'], p['end'])
            if not df.empty and len(df) > 200:
                dfs[sym] = df
                
        common_dates = nifty_close.index
        
        combined_prices = pd.DataFrame(index=common_dates)
        combined_volume = pd.DataFrame(index=common_dates)
        for sym, df in dfs.items():
            combined_prices[sym] = df['Close'].reindex(common_dates)
            if 'Volume' in df.columns:
                combined_volume[sym] = df['Volume'].reindex(common_dates).fillna(0)
            else:
                combined_volume[sym] = 0
            
        nifty_aligned = nifty_close.loc[common_dates]
        nifty_pct_aligned = nifty_pct.loc[common_dates]
        
        # ─── Filter Logic ──────────────────────────────────────
        eval_start_dt = pd.to_datetime(p['start'])
        proxy_dates = common_dates[common_dates < eval_start_dt]
        
        if len(proxy_dates) < 200:
            print(f"Skipping {p['name']} natively due to insufficient pre-period proxy data.")
            continue
            
        proxy_prices = combined_prices.loc[proxy_dates]
        proxy_volume = combined_volume.loc[proxy_dates]
        proxy_nifty_pct = nifty_pct_aligned.loc[proxy_dates]
        
        valid_universe = []
        for sym in combined_prices.columns:
            # 1. Volume Consistency
            vol_s = proxy_volume[sym]
            traded_days = (vol_s > 0).sum()
            if traded_days / len(proxy_dates) < 0.80:
                continue
                
            # 2. Beta vs NIFTY
            stk_pct = proxy_prices[sym].pct_change()
            
            # Use pandas cov/var to avoid np matrix indexing errors
            cov_val = stk_pct.cov(proxy_nifty_pct)
            var_val = proxy_nifty_pct.var()
            
            if var_val > 0:
                beta = cov_val / var_val
            else:
                beta = 999

            if beta > 1.5:
                continue
                
            # 3. Trend Stability
            sma_200 = proxy_prices[sym].rolling(200).mean()
            stable_days = (proxy_prices[sym] > sma_200).sum()
            
            # The first 199 days of proxy_prices won't have SMA. So calculate stable_days / actual_valid_sma_days
            valid_sma_days = sma_200.notna().sum()
            if valid_sma_days > 0 and (stable_days / valid_sma_days) < 0.60:
                continue
                
            valid_universe.append(sym)
            
        print(f"[{p['name']}] Proxy filtered to {len(valid_universe)} stocks (starting cap: ₹{capital:,.0f}).")
        
        res = simulate_walkforward(combined_prices, combined_volume, nifty_aligned, nifty_pct_aligned, valid_universe, p['start'], p['end'], freq_days=63, start_capital=capital)
        total_wf_returns = pd.concat([total_wf_returns, res['daily_returns']])
        capital = res['final']
        total_trades += res['trades']
        
        out.append(f"Period: {p['name']} | End Cap: ₹{res['final']:>10,.0f} | Ret: {res['return']:>7.2f}% | MaxDD: {res['dd']:>5.2f}% | Sharpe: {res['sharpe']:>5.2f} | Univ: {len(valid_universe)}")
        
    overall_avg_daily = total_wf_returns.mean()
    overall_std_daily = total_wf_returns.std()
    if overall_std_daily > 0:
        overall_annual = (1 + overall_avg_daily) ** 252 - 1
        overall_sharpe = (overall_annual - 0.07) / (overall_std_daily * np.sqrt(252))
    else:
        overall_sharpe = 0.0
        
    overall_ret = ((capital / 500000.0) - 1) * 100
    
    out.append("-" * 60)
    out.append(f"10-YEAR DYNAMIC WALK-FORWARD (COMPOUNDED)")
    out.append("-" * 60)
    out.append(f"Final Capital    | ₹{capital:,.0f}")
    out.append(f"Total Return     | {overall_ret:.2f}%")
    out.append(f"Net Sharpe Ratio | {overall_sharpe:.2f}")
    out.append(f"Total Trades     | {total_trades}")
    out.append("="*60)
    out.append(f"Execution Output Time: {time.time()-t1:.1f}s")
    
    with open("results_walkforward_proxy.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("\n".join(out))

if __name__ == "__main__":
    main()
