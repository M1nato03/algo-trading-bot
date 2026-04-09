import os
import sys
import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime

import json
try:
    with open('approved_universe.json', 'r') as f:
        UNIVERSE: list[str] = json.load(f)
except:
    UNIVERSE = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS"]

BENCHMARK = "^NSEI"
TOP_N = 10  # Target Top 10 stocks on strict concentration

MOM_PERIOD = 252        # 12-month momentum definition
NIFTY_SMA_PERIOD = 200  # 200-day SMA regime filter
START_CAPITAL = 5_00_000.0

# FRICTION MODELLING:
# Round-trip explicitly factored into transaction execution.
# STCG modelled at standard flat 20% on any closed profit.
ROUND_TRIP_COST = 0.0035
STCG_RATE = 0.20

WARMUP_DATE = "2013-01-01"
END_DATE = "2024-01-01"

def get_data(ticker, start, end):
    df = yf.download(ticker, start=start, end=end, progress=False)
    if hasattr(df.columns, "droplevel"):
        try: df.columns = df.columns.droplevel("Ticker")
        except: df.columns = df.columns.droplevel(-1)
    df.dropna(inplace=True)
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    return df

def download_multi():
    print(f"Downloading {len(UNIVERSE)} stocks + {BENCHMARK}...")
    dfs = {}
    valid_tickers = []
    for sym in UNIVERSE:
        t = sym
        df = get_data(t, WARMUP_DATE, END_DATE)
        if not df.empty and len(df) > 500:
            dfs[sym] = df['Close']
            valid_tickers.append(sym)
    
    nifty_df = get_data(BENCHMARK, WARMUP_DATE, END_DATE)
    nifty_close = nifty_df['Close']
    
    # Align dates
    common_dates = nifty_close.index
    for sym in valid_tickers:
        common_dates = common_dates.intersection(dfs[sym].index)
        
    prices = pd.DataFrame(index=common_dates)
    for sym in valid_tickers:
        prices[sym] = dfs[sym].loc[common_dates]
        
    nifty_aligned = nifty_close.loc[common_dates]
    return prices, nifty_aligned

def simulate(prices, nifty, freq_days, name="Simulation"):
    print(f"\n--- Running: {name} ({freq_days} days) ---")
    
    # Filter regime
    nifty_sma = nifty.rolling(NIFTY_SMA_PERIOD).mean()
    regime_bull = (nifty > nifty_sma).astype(int)
    
    # Precompute Momentum Map
    # To avoid lookahead, momentum today is derived strictly from historical shift
    mom_252 = prices.pct_change(periods=MOM_PERIOD)
    
    dates = prices.index
    # Start evaluating after WARMUP
    start_eval_idx = MOM_PERIOD + 1
    
    cash: float = START_CAPITAL
    portfolio: dict[str, dict[str, float]] = {} # sym -> {shares: N, entry_price: P}
    
    equity_curve: list[float] = []
    trade_count: int = 0
    days_since_rebalance = freq_days
    
    # Track capital highs for max DD
    max_equity = START_CAPITAL
    max_dd = 0.0

    for i in range(start_eval_idx, len(dates)):
        dt = dates[i]
        bull = regime_bull.iloc[i]
        days_since_rebalance += 1
        
        # Mark to market
        current_eq = cash
        for sym, pos in portfolio.items():
            current_eq += pos['shares'] * prices[sym].iloc[i]
            
        equity_curve.append(current_eq)
        max_equity = max(max_equity, current_eq)
        if max_equity > 0:
            dd = (max_equity - current_eq) / max_equity * 100
            max_dd = max(max_dd, dd)
        
        if not bull:
            # Liquidate ALL
            if portfolio:
                for sym, pos in list(portfolio.items()):
                    exit_p = prices[sym].iloc[i]
                    val = pos['shares'] * exit_p
                    cost = val * (ROUND_TRIP_COST / 2) # half for exit
                    cash += (val - cost)
                    
                    capital_gain = (exit_p - pos['entry_price']) * pos['shares'] - cost
                    if capital_gain > 0:
                        tax = capital_gain * STCG_RATE
                        cash -= tax
                        
                    trade_count += 1
                portfolio.clear()
            continue # Hard wait in cash
            
        if days_since_rebalance >= freq_days:
            # Rebalance
            days_since_rebalance = 0
            
            # Rank stocks by momentum explicitly as of yesterday close to execute today open/close
            row_mom = mom_252.iloc[i-1].dropna()
            
            if len(row_mom) < 5:
                continue
                
            top_stocks = row_mom.sort_values(ascending=False).head(TOP_N).index.tolist()
            
            # 1. Sell stocks not in top_stocks
            for sym in list(portfolio.keys()):
                if sym not in top_stocks:
                    pos = portfolio[sym]
                    exit_p = prices[sym].iloc[i]
                    val = pos['shares'] * exit_p
                    cost = val * (ROUND_TRIP_COST / 2)
                    cash += (val - cost)
                    
                    gain = (exit_p - pos['entry_price']) * pos['shares'] - cost
                    if gain > 0:
                        cash -= (gain * STCG_RATE)
                    
                    del portfolio[sym]
                    trade_count += 1
            
            # 2. Target equal weight for ALL top stocks
            # Estimate total portfolio value to distribute
            est_value = cash
            for sym, pos in portfolio.items():
                est_value += pos['shares'] * prices[sym].iloc[i]
                
            target_per_stock = est_value / TOP_N
            
            # 3. Adjust/Buy
            for sym in top_stocks:
                current_val = 0
                if sym in portfolio:
                    current_val = portfolio[sym]['shares'] * prices[sym].iloc[i]
                
                delta_val = target_per_stock - current_val
                
                if delta_val > 0: # Buy 
                    buy_price = prices[sym].iloc[i]
                    cost_factor = 1.0 + (ROUND_TRIP_COST/2)
                    shares_to_buy = int(delta_val / (buy_price * cost_factor))
                    if shares_to_buy > 0:
                        buy_cost = shares_to_buy * buy_price * cost_factor
                        if cash >= buy_cost:
                            cash -= buy_cost
                            if sym in portfolio:
                                # Weighted average cost
                                old_s = portfolio[sym]['shares']
                                old_p = portfolio[sym]['entry_price']
                                new_s = old_s + shares_to_buy
                                new_p = ((old_s * old_p) + (shares_to_buy * buy_price)) / new_s
                                portfolio[sym] = {'shares': new_s, 'entry_price': new_p}
                            else:
                                portfolio[sym] = {'shares': shares_to_buy, 'entry_price': buy_price}
                            trade_count += 1
                            
                elif delta_val < 0: # Reduce position (Sell partial)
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
                        if gain > 0:
                            cash -= (gain * STCG_RATE)
                            
                        pos['shares'] -= shares_to_sell
                        if pos['shares'] <= 0:
                            del portfolio[sym]
                        trade_count += 1
                        
    final_eq = cash
    for sym, pos in portfolio.items():
        final_eq += pos['shares'] * prices[sym].iloc[-1]
    
    total_ret = ((final_eq / START_CAPITAL) - 1) * 100
    
    # Calculate Sharpe Ratio
    eq_series = pd.Series(equity_curve)
    daily_returns = eq_series.pct_change().dropna()
    avg_daily_ret = daily_returns.mean()
    std_daily_ret = daily_returns.std()
    
    if std_daily_ret > 0:
        annualized_ret = (1 + avg_daily_ret) ** 252 - 1
        sharpe = (annualized_ret - 0.07) / (std_daily_ret * np.sqrt(252))
    else:
        sharpe = 0.0
    
    print(f"  > Final Capital: ₹{final_eq:,.2f}")
    print(f"  > Total Return : {total_ret:+.2f}% over ~10 Years")
    print(f"  > Max Drawdown : {max_dd:.2f}%")
    print(f"  > Post-Tax Sharpe: {sharpe:.2f}")
    print(f"  > Trade Count  : {trade_count}")
    return {"return": total_ret, "dd": max_dd, "trades": trade_count, "final": final_eq, "sharpe": sharpe}

if __name__ == "__main__":
    import time
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    t1 = time.time()
    prices, nifty = download_multi()
    print(f"\nData Cached. Processing {len(prices.columns)} valid stocks covering {len(prices)} trading days.")
    
    res_3M = simulate(prices, nifty, freq_days=63, name="QUARTERLY REBALANCE (63 Days)")
    
    out = []
    out.append("\n" + "="*60)
    out.append(" 🏆 QUALITY+VALUE STRICT FRICTION RESULTS (TOP 10) 🏆")
    out.append("="*60)
    out.append(f"{'Metric':<20} | {'Quarterly (63d)':<15}")
    out.append("-" * 60)
    out.append(f"{'Total Return':<20} | {res_3M['return']:>14.2f}%")
    out.append(f"{'Post-Tax Sharpe':<20} | {res_3M['sharpe']:>14.2f} ")
    out.append(f"{'Terminal Capital':<20} | {res_3M['final']:>14,.0f} ")
    out.append(f"{'Max Drawdown':<20} | {res_3M['dd']:>14.2f}%")
    out.append(f"{'Scalped Trades':<20} | {res_3M['trades']:>14} ")
    out.append("="*60)
    out.append(f"Execution completed in {time.time()-t1:.1f}s")
    
    with open("raw_knitter_results.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(out))
        
    print("\n".join(out))
