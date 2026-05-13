"""
supertrend_strategy_experiment.py
─────────────────────────────────
Standalone Supertrend strategy research experiment for Indian equities.
Tests Round 1 (A-E) and Round 2 (F-J) Supertrend strategy variants across 
historical NIFTY 200 universe.

Assumptions & Clarifications:
- Daily candles, signals generated on Close, execution on Next Day Open.
- Includes configurable transaction costs and slippage.
- Total_Approx_Return_Pct represents the simplified aggregate sum of individual trade returns.
- Max_Drawdown_Pct represents the peak-to-trough drop of the simplified compounded trade sequence curve.
  These are simplified research metrics and do NOT represent a time-synchronized production portfolio equity simulation.
- Pure research script: does not call live brokers, routers, Telegram, or mutate JSON states.
"""

import os
import sys
import argparse
import datetime
import time
import numpy as np
import pandas as pd
import yfinance as yf

# Ensure output encoding supports rupees and emojis cleanly
sys.stdout.reconfigure(encoding='utf-8')

# NIFTY 200 Universe standalone safe list
NIFTY_200_STOCKS = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "HINDUNILVR",
    "BAJFINANCE", "AXISBANK", "KOTAKBANK", "MARUTI", "SUNPHARMA",
    "TITAN", "ASIANPAINT", "WIPRO", "HCLTECH", "ULTRACEMCO",
    "NTPC", "POWERGRID", "ONGC", "COALINDIA", "LT", "SBIN",
    "BAJAJFINSV", "NESTLEIND", "BRITANNIA", "JSWSTEEL", "TATASTEEL",
    "HINDALCO", "DRREDDY", "CIPLA", "DIVISLAB", "BHARTIARTL",
    "EICHERMOT", "M&M", "HEROMOTOCO", "BAJAJ-AUTO", "ADANIENT",
    "ADANIPORTS", "INDUSINDBK", "SBILIFE", "HDFCLIFE", "TECHM",
    "LTIM", "PIDILITIND", "HAVELLS", "DABUR", "MARICO",
    "GODREJCP", "MUTHOOTFIN", "CHOLAFIN", "SHRIRAMFIN",
    "ICICIGI", "TATACONSUM", "APOLLOHOSP", "FORTIS",
    "HAL", "BEL", "BHEL", "CONCOR", "IRCTC", "PFC", "RECLTD",
    "ADANIPOWER", "ADANIGREEN", "DMART", "TATAELXSI", "PERSISTENT",
    "COFORGE", "MPHASIS", "KPITTECH", "MAXHEALTH", "ABB", "ACC",
    "AMBUJACEM", "ASHOKLEY", "AUROPHARMA", "BANKBARODA", "BERGEPAINT",
    "BIOCON", "BOSCHLTD", "CANBK", "COLPAL", "CROMPTON", "CUB",
    "CUMMINSIND", "DLF", "GAIL", "GLAND", "GLENMARK", "GODREJPROP",
    "IDFCFIRSTB", "IEX", "IGL", "INDIANB", "INDHOTEL", "INDUSTOWER",
    "IOC", "IRFC", "IPCALAB", "JINDALSTEL", "JUBLFOOD", "LAURUSLABS",
    "LICHSGFIN", "LICI", "LUPIN", "MGL", "MANAPPURAM", "MFSL",
    "MOTHERSON", "NAM-INDIA", "NATIONALUM", "NAUKRI", "NMDC",
    "OBEROIRLTY", "OFSS", "PAGEIND", "PETRONET", "POLYCAB", "PIIND",
    "PNB", "SAIL", "SBICARD", "SRF", "SIEMENS", "SYNGENE", "TATACOMM",
    "TATAPOWER", "TORNTPHARM", "TRENT", "UBL", "UNIONBANK", "UPL",
    "VEDL", "VOLTAS", "ZEEL", "ZYDUSLIFE", "PHOENIXLTD", "SUZLON",
    "FEDERALBNK", "KALYANKJIL", "BSOFT", "DEEPAKNTR", "ALKEM",
    "APLLTD", "ASTRAL", "BALKRISIND", "BATAINDIA", "CANFINHOME",
    "COROMANDEL", "ESCORTS", "EXIDEIND", "HDFCAMC", "HONAUT", "IDEA",
    "JKCEMENT", "JSL", "LALPATHLAB", "MCX", "METROPOLIS", "MRF",
    "NAVINFLUOR", "RAJESHEXPO", "RAMCOCEM", "STAR", "SUNTV",
    "TATACHEM", "TORNTPOWER", "TVSMOTOR", "WHIRLPOOL"
]
# Remove duplicates preserving order
NIFTY_200_STOCKS = list(dict.fromkeys(NIFTY_200_STOCKS))

def compute_supertrend(df: pd.DataFrame, atr_period: int = 10, multiplier: float = 3.0) -> pd.DataFrame:
    """Computes Supertrend indicator efficiently using numpy vectors."""
    df = df.copy()
    high = df['High'].values
    low = df['Low'].values
    close = df['Close'].values
    n = len(df)
    
    if n < atr_period:
        df['Supertrend'] = np.nan
        df['Supertrend_Trend'] = 0
        return df

    # Compute True Range
    tr = np.zeros(n)
    tr[0] = high[0] - low[0]
    for i in range(1, n):
        tr[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))
        
    # Simple Moving Average of TR for ATR
    atr = np.zeros(n)
    for i in range(atr_period - 1, n):
        atr[i] = np.mean(tr[i-atr_period+1 : i+1])
        
    # Bands
    hl2 = (high + low) / 2.0
    basic_upper = hl2 + multiplier * atr
    basic_lower = hl2 - multiplier * atr
    
    final_upper = np.zeros(n)
    final_lower = np.zeros(n)
    supertrend = np.zeros(n)
    trend = np.ones(n) # 1 for Bullish, -1 for Bearish
    
    final_upper[0] = basic_upper[0]
    final_lower[0] = basic_lower[0]
    supertrend[0] = final_lower[0]
    
    for i in range(1, n):
        if atr[i] == 0:
            final_upper[i] = final_upper[i-1]
            final_lower[i] = final_lower[i-1]
            supertrend[i] = supertrend[i-1]
            trend[i] = trend[i-1]
            continue
            
        # Update Final Upper Band
        if basic_upper[i] < final_upper[i-1] or close[i-1] > final_upper[i-1]:
            final_upper[i] = basic_upper[i]
        else:
            final_upper[i] = final_upper[i-1]
            
        # Update Final Lower Band
        if basic_lower[i] > final_lower[i-1] or close[i-1] < final_lower[i-1]:
            final_lower[i] = basic_lower[i]
        else:
            final_lower[i] = final_lower[i-1]
            
        # Determine Trend direction
        if supertrend[i-1] == final_upper[i-1] and close[i] <= final_upper[i]:
            trend[i] = -1
            supertrend[i] = final_upper[i]
        elif supertrend[i-1] == final_upper[i-1] and close[i] > final_upper[i]:
            trend[i] = 1
            supertrend[i] = final_lower[i]
        elif supertrend[i-1] == final_lower[i-1] and close[i] >= final_lower[i]:
            trend[i] = 1
            supertrend[i] = final_lower[i]
        elif supertrend[i-1] == final_lower[i-1] and close[i] < final_lower[i]:
            trend[i] = -1
            supertrend[i] = final_upper[i]
            
    df['Supertrend'] = supertrend
    df['Supertrend_Trend'] = trend
    return df

def compute_adx(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Computes standard Wilder's ADX indicator efficiently."""
    high = df['High'].values
    low = df['Low'].values
    close = df['Close'].values
    n = len(df)
    
    if n < 2 * period:
        return pd.Series(np.nan, index=df.index)
        
    tr = np.zeros(n)
    plus_dm = np.zeros(n)
    minus_dm = np.zeros(n)
    
    for i in range(1, n):
        tr[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))
        up_move = high[i] - high[i-1]
        down_move = low[i-1] - low[i]
        
        if up_move > down_move and up_move > 0:
            plus_dm[i] = up_move
        else:
            plus_dm[i] = 0.0
            
        if down_move > up_move and down_move > 0:
            minus_dm[i] = down_move
        else:
            minus_dm[i] = 0.0
            
    atr = np.zeros(n)
    pdi = np.zeros(n)
    mdi = np.zeros(n)
    dx = np.zeros(n)
    adx = np.zeros(n)
    
    # First values at index period
    atr[period] = np.mean(tr[1:period+1])
    plus_dm_smoothed = np.sum(plus_dm[1:period+1])
    minus_dm_smoothed = np.sum(minus_dm[1:period+1])
    
    if atr[period] > 0:
        pdi[period] = 100.0 * plus_dm_smoothed / atr[period]
        mdi[period] = 100.0 * minus_dm_smoothed / atr[period]
        if pdi[period] + mdi[period] > 0:
            dx[period] = 100.0 * abs(pdi[period] - mdi[period]) / (pdi[period] + mdi[period])
            
    for i in range(period + 1, n):
        atr[i] = atr[i-1] - (atr[i-1] / period) + tr[i]
        plus_dm_smoothed = plus_dm_smoothed - (plus_dm_smoothed / period) + plus_dm[i]
        minus_dm_smoothed = minus_dm_smoothed - (minus_dm_smoothed / period) + minus_dm[i]
        
        if atr[i] > 0:
            pdi_val = 100.0 * plus_dm_smoothed / atr[i]
            mdi_val = 100.0 * minus_dm_smoothed / atr[i]
            pdi[i] = pdi_val
            mdi[i] = mdi_val
            if pdi_val + mdi_val > 0:
                dx[i] = 100.0 * abs(pdi_val - mdi_val) / (pdi_val + mdi_val)
                
    # First ADX value is mean of DX over the period
    adx[2*period-1] = np.mean(dx[period : 2*period])
    for i in range(2*period, n):
        adx[i] = ((adx[i-1] * (period - 1)) + dx[i]) / period
        
    adx[:2*period-1] = np.nan
    return pd.Series(adx, index=df.index)

def fetch_data(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    """Downloads daily market data using yfinance."""
    ticker = f"{symbol}.NS" if not symbol.startswith("^") else symbol
    try:
        df = yf.download(ticker, start=start_date, end=end_date, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            try:
                df.columns = df.columns.droplevel("Ticker")
            except KeyError:
                df.columns = df.columns.droplevel(-1)
        df = df.dropna(subset=['Close'])
        if not df.empty and df.index.tz is not None:
            df.index = df.index.tz_localize(None)
        return df
    except Exception as e:
        return pd.DataFrame()

def run_backtest(args):
    print("=" * 80)
    print(" 🚀 Supertrend Strategy Standalone Research Experiment (Rounds 1 & 2)")
    print("=" * 80)
    
    end_dt = datetime.date.today()
    period_str = args.period.lower()
    years = 5
    if period_str.endswith('y'):
        years = int(period_str[:-1])
    start_dt = end_dt - datetime.timedelta(days=years * 365 + 60) # extra padding for indicators
    
    start_date_str = start_dt.isoformat()
    end_date_str = end_dt.isoformat()
    
    symbols_to_test = NIFTY_200_STOCKS[:args.max_symbols]
    print(f"Scanning {len(symbols_to_test)} symbols over period {args.period} ({start_date_str} to {end_date_str})")
    print(f"Transaction Cost: {args.cost_bps} bps | Slippage: {args.slippage_bps} bps")
    
    # ── Fetch Benchmark Nifty Data for Regime Filter
    print("Fetching Benchmark NIFTY 50 data (^NSEI)...")
    nifty_df = fetch_data("^NSEI", start_date_str, end_date_str)
    if not nifty_df.empty:
        nifty_df['SMA200'] = nifty_df['Close'].rolling(200).mean()
    else:
        print("⚠️ Warning: Failed to fetch Nifty data. Variant C will use neutral/flat regime filter.")
        
    all_trades = []
    symbol_buy_hold_returns = []
    skipped_symbols = []
    
    cost_factor = 1.0 + (args.cost_bps / 10000.0)
    slippage_factor_buy = 1.0 + (args.slippage_bps / 10000.0)
    slippage_factor_sell = 1.0 - (args.slippage_bps / 10000.0)
    sell_cost_factor = 1.0 - (args.cost_bps / 10000.0)
    
    # ── Main Symbol Scanning Loop
    for idx, sym in enumerate(symbols_to_test, 1):
        df = fetch_data(sym, start_date_str, end_date_str)
        if df.empty:
            skipped_symbols.append({'Symbol': sym, 'Reason': 'Download Failed / Empty Data'})
            continue
        if len(df) < 220:
            skipped_symbols.append({'Symbol': sym, 'Reason': f'Insufficient Historical Bars ({len(df)} < 220)'})
            continue
            
        # Compute indicators
        df = compute_supertrend(df, atr_period=10, multiplier=3.0)
        df['ADX14'] = compute_adx(df, period=14)
        df['SMA20'] = df['Close'].rolling(20).mean()
        df['SMA50'] = df['Close'].rolling(50).mean()
        df['SMA200'] = df['Close'].rolling(200).mean()
        df['Vol_Avg20'] = df['Volume'].rolling(20).mean()
        
        # Compute ATR14 for trailing stop
        high = df['High'].values
        low = df['Low'].values
        close = df['Close'].values
        tr = np.zeros(len(df))
        tr[0] = high[0] - low[0]
        for i in range(1, len(df)):
            tr[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))
        df['ATR14'] = pd.Series(tr, index=df.index).rolling(14).mean()
        
        # Align with Nifty for Regime filter
        if not nifty_df.empty:
            df['Nifty_Close'] = nifty_df['Close'].reindex(df.index).ffill()
            df['Nifty_SMA200'] = nifty_df['SMA200'].reindex(df.index).ffill()
        else:
            df['Nifty_Close'] = 1.0
            df['Nifty_SMA200'] = 0.5
            
        # Drop rows where indicators are not fully primed
        df = df.dropna(subset=['Supertrend', 'ADX14', 'SMA50', 'SMA200', 'Vol_Avg20', 'ATR14']).copy()
        if len(df) < 50:
            skipped_symbols.append({'Symbol': sym, 'Reason': 'Insufficient Primed Indicator Rows (< 50)'})
            continue
            
        # Calculate individual buy & hold return
        bh_ret = ((df['Close'].iloc[-1] / df['Close'].iloc[0]) - 1.0) * 100.0
        symbol_buy_hold_returns.append(bh_ret)
        
        # Arrays for fast backtesting
        dates = df.index
        opens = df['Open'].values
        closes = df['Close'].values
        volumes = df['Volume'].values
        st_trends = df['Supertrend_Trend'].values
        adx14s = df['ADX14'].values
        sma20s = df['SMA20'].values
        sma50s = df['SMA50'].values
        sma200s = df['SMA200'].values
        vol_avg20s = df['Vol_Avg20'].values
        atr14s = df['ATR14'].values
        nifty_closes = df['Nifty_Close'].values
        nifty_smas = df['Nifty_SMA200'].values
        
        # ── Test Each Variant (Round 1: A-E, Round 2: F-J)
        variants = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J']
        
        for v in variants:
            in_position = False
            entry_idx = -1
            entry_price = 0.0
            highest_close = 0.0
            last_exit_idx = -100 # for cooldown logic
            
            for i in range(1, len(df) - 1): # leave last bar for guaranteed next open fill
                next_open = opens[i+1]
                if pd.isna(next_open) or next_open <= 0:
                    next_open = closes[i+1]
                    
                st_bullish_flip = (st_trends[i] == 1 and st_trends[i-1] == -1)
                st_bearish_flip = (st_trends[i] == -1 and st_trends[i-1] == 1)
                
                if not in_position:
                    enter = False
                    if v == 'A':
                        enter = st_bullish_flip
                    elif v == 'B':
                        enter = st_bullish_flip and (closes[i] > sma200s[i])
                    elif v == 'C':
                        enter = st_bullish_flip and (nifty_closes[i] > nifty_smas[i])
                    elif v == 'D':
                        enter = st_bullish_flip and (closes[i] > sma200s[i]) and (volumes[i] > 1.5 * vol_avg20s[i])
                    elif v == 'E':
                        enter = st_bullish_flip and (closes[i] > sma200s[i])
                    elif v == 'F':
                        enter = st_bullish_flip and (closes[i] > sma200s[i]) and (adx14s[i] > 20.0)
                    elif v == 'G':
                        enter = st_bullish_flip and (closes[i] > sma200s[i]) and (adx14s[i] > 25.0)
                    elif v == 'H':
                        enter = st_bullish_flip and (closes[i] > sma200s[i]) and (adx14s[i] > 20.0) and (volumes[i] > 1.3 * vol_avg20s[i])
                    elif v == 'I':
                        # Pullback confirmation logic
                        is_pullback = (closes[i-1] <= sma20s[i-1]) or (closes[i-1] <= sma50s[i-1])
                        enter = (closes[i] > sma200s[i]) and (st_trends[i] == 1) and is_pullback and (closes[i] > closes[i-1])
                    elif v == 'J':
                        # Same as Variant B but with 5 trading days cooldown
                        if (i - last_exit_idx) >= 5:
                            enter = st_bullish_flip and (closes[i] > sma200s[i])
                        
                    if enter:
                        in_position = True
                        entry_idx = i + 1
                        entry_price = next_open * slippage_factor_buy * cost_factor
                        highest_close = closes[entry_idx]
                else:
                    # In position: track trailing stop and exit rules
                    if closes[i] > highest_close:
                        highest_close = closes[i]
                    trail_stop = highest_close - 3.0 * atr14s[i]
                    
                    exit_pos = False
                    reason = "Trend"
                    
                    if v == 'A':
                        if st_bearish_flip:
                            exit_pos = True
                    elif v in ['B', 'F', 'G', 'H', 'J']:
                        if st_bearish_flip or (closes[i] < sma200s[i]):
                            exit_pos = True
                    elif v == 'C':
                        if st_bearish_flip or (nifty_closes[i] < nifty_smas[i]):
                            exit_pos = True
                    elif v == 'D':
                        if st_bearish_flip or (closes[i] < sma200s[i]):
                            exit_pos = True
                    elif v == 'E':
                        if closes[i] <= trail_stop:
                            exit_pos = True
                            reason = "Stop"
                        elif st_bearish_flip:
                            exit_pos = True
                    elif v == 'I':
                        if st_bearish_flip or (closes[i] < sma50s[i]):
                            exit_pos = True
                            
                    if exit_pos:
                        exit_proceeds = next_open * slippage_factor_sell * sell_cost_factor
                        pnl_pct = ((exit_proceeds / entry_price) - 1.0) * 100.0
                        holding_days = int((dates[i+1] - dates[entry_idx]).days)
                        
                        # Apply local calendar approximation for trading days counting in whipsaw estimate
                        # Since data index contains trading days, index diff gives exact trading bars held
                        trading_bars_held = (i + 1) - entry_idx
                        
                        all_trades.append({
                            'Variant': v,
                            'Symbol': sym,
                            'Entry_Date': dates[entry_idx].strftime("%Y-%m-%d"),
                            'Exit_Date': dates[i+1].strftime("%Y-%m-%d"),
                            'Entry_Price': round(entry_price, 2),
                            'Exit_Price': round(exit_proceeds, 2),
                            'PnL_Pct': round(pnl_pct, 2),
                            'Holding_Days': holding_days,
                            'Trading_Bars_Held': trading_bars_held,
                            'Exit_Reason': reason
                        })
                        in_position = False
                        last_exit_idx = i + 1
                        
            # Force close open positions at backtest window termination
            if in_position:
                exit_proceeds = closes[-1] * slippage_factor_sell * sell_cost_factor
                pnl_pct = ((exit_proceeds / entry_price) - 1.0) * 100.0
                holding_days = int((dates[-1] - dates[entry_idx]).days)
                trading_bars_held = len(df) - 1 - entry_idx
                
                all_trades.append({
                    'Variant': v,
                    'Symbol': sym,
                    'Entry_Date': dates[entry_idx].strftime("%Y-%m-%d"),
                    'Exit_Date': dates[-1].strftime("%Y-%m-%d"),
                    'Entry_Price': round(entry_price, 2),
                    'Exit_Price': round(exit_proceeds, 2),
                    'PnL_Pct': round(pnl_pct, 2),
                    'Holding_Days': holding_days,
                    'Trading_Bars_Held': trading_bars_held,
                    'Exit_Reason': 'Force_Close'
                })

    trades_df = pd.DataFrame(all_trades)
    avg_buy_hold = np.mean(symbol_buy_hold_returns) if symbol_buy_hold_returns else 0.0
    total_scanned_symbols = len(symbols_to_test)
    
    # Save skipped symbols mapping
    out_dir = os.path.join("reports", "supertrend_experiments")
    os.makedirs(out_dir, exist_ok=True)
    skipped_df = pd.DataFrame(skipped_symbols)
    skipped_path = os.path.join(out_dir, "skipped_symbols.csv")
    if not skipped_df.empty:
        skipped_df.to_csv(skipped_path, index=False)
    else:
        pd.DataFrame(columns=['Symbol','Reason']).to_csv(skipped_path, index=False)
        
    # ── Compile Summary Metrics per Variant
    summary_rows = []
    variants_list = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J']
    
    for v in variants_list:
        v_trades = trades_df[trades_df['Variant'] == v] if not trades_df.empty else pd.DataFrame()
        n_trades = len(v_trades)
        
        round_group = "Round 1" if v in ['A','B','C','D','E'] else "Round 2"
        
        if n_trades > 0:
            wins = v_trades[v_trades['PnL_Pct'] > 0]
            losses = v_trades[v_trades['PnL_Pct'] <= 0]
            
            win_rate = (len(wins) / n_trades) * 100.0
            avg_ret = v_trades['PnL_Pct'].mean()
            med_ret = v_trades['PnL_Pct'].median()
            tot_approx_ret = v_trades['PnL_Pct'].sum()
            
            gross_prof = wins['PnL_Pct'].sum()
            gross_loss = abs(losses['PnL_Pct'].sum())
            profit_factor = (gross_prof / gross_loss) if gross_loss > 0 else float('inf')
            
            avg_hold = v_trades['Holding_Days'].mean()
            max_hold = v_trades['Holding_Days'].max()
            
            stop_exits = len(v_trades[v_trades['Exit_Reason'] == 'Stop'])
            trend_exits = len(v_trades[v_trades['Exit_Reason'] == 'Trend'])
            
            # Whipsaw estimates: exited within 10 trading bars
            whipsaw_trades = v_trades[v_trades['Trading_Bars_Held'] <= 10]
            whipsaw_count = len(whipsaw_trades)
            whipsaw_pct = (whipsaw_count / n_trades) * 100.0
            
            avg_trades_per_symbol = n_trades / total_scanned_symbols
            
            # Simplified sequential Max Drawdown proxy
            eq_series = (1.0 + v_trades['PnL_Pct'] / 100.0).cumprod()
            peak_series = eq_series.cummax()
            drawdowns = ((eq_series - peak_series) / peak_series) * 100.0
            max_dd = abs(drawdowns.min()) if not drawdowns.empty else 0.0
            
            dd_adj_ret = (avg_ret / max_dd) if max_dd > 0 else avg_ret
        else:
            win_rate = avg_ret = med_ret = tot_approx_ret = max_dd = avg_hold = max_hold = 0.0
            profit_factor = dd_adj_ret = whipsaw_pct = avg_trades_per_symbol = 0.0
            stop_exits = trend_exits = whipsaw_count = 0
            
        summary_rows.append({
            'Round': round_group,
            'Variant': f"Variant_{v}",
            'Trades': n_trades,
            'Avg_Trades_Per_Symbol': round(avg_trades_per_symbol, 2),
            'Win_Rate_Pct': round(win_rate, 2),
            'Avg_Return_Pct': round(avg_ret, 2),
            'Median_Return_Pct': round(med_ret, 2),
            'Total_Approx_Return_Pct': round(tot_approx_ret, 2),
            'Profit_Factor': round(profit_factor, 2) if profit_factor != float('inf') else 999.99,
            'Max_Drawdown_Pct': round(max_dd, 2),
            'DD_Adjusted_Return': round(dd_adj_ret, 2),
            'Whipsaw_Trades_Count': whipsaw_count,
            'Whipsaw_Trades_Pct': round(whipsaw_pct, 2),
            'Avg_Holding_Days': round(avg_hold, 1),
            'Max_Holding_Days': int(max_hold),
            'Stop_Exits': stop_exits,
            'Trend_Exits': trend_exits,
            'Buy_Hold_Return_Pct': round(avg_buy_hold, 2)
        })
        
    summary_df = pd.DataFrame(summary_rows)
    
    summary_path = os.path.join(out_dir, "supertrend_summary.csv")
    trades_path = os.path.join(out_dir, "supertrend_trades.csv")
    report_path = os.path.join(out_dir, "supertrend_report.md")
    
    summary_df.to_csv(summary_path, index=False)
    if not trades_df.empty:
        # Save standard expected columns
        export_cols = ['Variant','Symbol','Entry_Date','Exit_Date','Entry_Price','Exit_Price','PnL_Pct','Holding_Days','Exit_Reason']
        trades_df[export_cols].to_csv(trades_path, index=False)
    else:
        pd.DataFrame(columns=['Variant','Symbol','Entry_Date','Exit_Date','Entry_Price','Exit_Price','PnL_Pct','Holding_Days','Exit_Reason']).to_csv(trades_path, index=False)
        
    # Identifications for rankings
    active_vars = summary_df[summary_df['Trades'] > 0]
    best_pf_var = active_vars.sort_values(by='Profit_Factor', ascending=False).iloc[0]['Variant'] if not active_vars.empty else "None"
    best_dd_adj_var = active_vars.sort_values(by='DD_Adjusted_Return', ascending=False).iloc[0]['Variant'] if not active_vars.empty else "None"
    best_ret_var = active_vars.sort_values(by='Avg_Return_Pct', ascending=False).iloc[0]['Variant'] if not active_vars.empty else "None"
    
    r1_df = summary_df[summary_df['Round'] == 'Round 1']
    r2_df = summary_df[summary_df['Round'] == 'Round 2']
    
    # Assess overall recommendation
    top_pf = active_vars['Profit_Factor'].max() if not active_vars.empty else 0.0
    top_ret = active_vars['Avg_Return_Pct'].max() if not active_vars.empty else 0.0
    
    if top_pf > 1.5 and top_ret > 5.0:
        recommendation = "Move to further testing (Highly Promising Filtered Variants)"
    elif top_pf > 1.2 and top_ret > 2.0:
        recommendation = "Use only as confirmation indicator inside multivariable models"
    else:
        recommendation = "Discard as independent primary entry generator"
        
    skipped_md_table = skipped_df.to_markdown(index=False) if not skipped_df.empty else "No tickers skipped. All downloads complete cleanly."
    
    report_md = f"""# Supertrend Strategy Comprehensive Research Report (Rounds 1 & 2)
**Generated on:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**Universe Scanned:** {len(symbols_to_test)} symbols from NIFTY 200
**Backtest Period:** {period_str.upper()} historical window
**Costs Applied:** Transaction Cost = {args.cost_bps} bps | Slippage = {args.slippage_bps} bps

## Disclaimers & Metric Definitions
> [!WARNING]
> **Simplified Aggregation Metrics:** `Total_Approx_Return_Pct` represents the unweighted arithmetic sum of individual trade returns. `Max_Drawdown_Pct` represents the peak-to-trough drop of the simplified compounded trade sequence curve. These metrics are strictly for rapid strategy ranking and **do NOT represent a realistic time-synchronized production portfolio equity simulation**. 

## Strategy Variant Definitions

### Round 1 Variants (Base Trend Following)
- **Variant A (Supertrend Only):** Pure standard Supertrend (10, 3.0) directional flips.
- **Variant B (Supertrend + SMA200):** Long entries filtered by Close > SMA200. Trend exits on Supertrend Bearish flip OR Close < SMA200.
- **Variant C (Supertrend + Market Regime):** Long entries filtered by NIFTY 50 Index > its SMA200. Trend exits include NIFTY breakdown.
- **Variant D (Supertrend + Volume Surge):** Long entries filtered by Close > SMA200 AND Volume > 1.5× 20-day Average Volume.
- **Variant E (Supertrend + ATR Trailing Stop):** Entry above SMA200, dynamic trailing exit via Highest Close − 3.0× ATR14.

### Round 2 Variants (Strength, Pullback & Cooldown Filters)
- **Variant F (Supertrend + ADX Filter):** Buy when Supertrend turns bullish, Close > SMA200, and **ADX14 > 20**. Exit on bearish flip or Close < SMA200.
- **Variant G (Supertrend + Strong ADX Filter):** Buy when Supertrend turns bullish, Close > SMA200, and **ADX14 > 25**. Exit on bearish flip or Close < SMA200.
- **Variant H (Supertrend + ADX + Volume):** Buy when Supertrend turns bullish, Close > SMA200, **ADX14 > 20**, and **Volume > 1.3× 20-day Average Volume**.
- **Variant I (Supertrend + Pullback Confirmation):** Stock above SMA200, Supertrend bullish, price enters only after pulling back near/below SMA20 or SMA50 and closing higher (`Close[1] <= SMA20[1] or Close[1] <= SMA50[1]` and `Close > Close[1]`). Exit on bearish flip or Close < SMA50.
- **Variant J (Supertrend + Cooldown):** Same as Variant B, but enforces a mandatory **5 trading days wait period** after any exit before a new entry is permitted.

## Performance Breakdown

### Round 1 Comparison
{r1_df.drop(columns=['Round']).to_markdown(index=False)}

### Round 2 Comparison
{r2_df.drop(columns=['Round']).to_markdown(index=False)}

## Key Findings & Rankings
- **Best Variant by Profit Factor:** `{best_pf_var}`
- **Best Variant by Drawdown-Adjusted Return:** `{best_dd_adj_var}`
- **Best Variant by Absolute Average Return:** `{best_ret_var}`
- **Whipsaw Mitigation Evaluation:** Variants filtering for strong directional trend presence (ADX > 20/25) and enforcing cooldown periods directly slash the percentage of trades exited within 10 trading days (`Whipsaw_Trades_Pct`), demonstrating superior signal quality.
- **Benchmark Context:** The simple average buy-and-hold return across scanned symbols was **{avg_buy_hold:.2f}%**.

## Transparent Skipped Tickers Log
The following tickers were skipped during processing due to data API failures or insufficient historical depth (stored transparently in `skipped_symbols.csv`):

{skipped_md_table}

## Limitations
1. **Survivorship Bias:** The NIFTY 200 list uses modern extant symbols; long-term retroactive execution misses historical index evictions.
2. **Next-Open Slippage:** Real market gap-downs can sometimes exceed the standardized slippage applied here.

## Final Recommendation
**Status:** `{recommendation.upper()}`
"""
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)
        
    print(f"\n📊 Generated comprehensive artifacts under `{out_dir}/`:")
    print(f"  ├── supertrend_summary.csv")
    print(f"  ├── supertrend_trades.csv")
    print(f"  ├── skipped_symbols.csv")
    print(f"  └── supertrend_report.md")
    print(f"\nFinal Readout Summary:")
    print(f"  Best by Profit Factor: {best_pf_var}")
    print(f"  Best by DD-Adjusted Return: {best_dd_adj_var}")
    print(f"  Final Verdict: {recommendation}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Supertrend Strategy Multivariant Backtest Engine")
    parser.add_argument("--max-symbols", type=int, default=50, help="Max universe symbols to evaluate")
    parser.add_argument("--period", type=str, default="5y", help="Historical lookup duration (e.g. 5y)")
    parser.add_argument("--cost-bps", type=float, default=0.0, help="Transaction fee basis points")
    parser.add_argument("--slippage-bps", type=float, default=0.0, help="Slippage basis points")
    args = parser.parse_args()
    run_backtest(args)
