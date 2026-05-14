"""
breakout_robustness_experiment.py
───────────────────────────────────
Standalone Price Action Breakout robustness research experiment for Indian equities.
Benchmarks horizontal breakout strategies across a 540-parameter grid without relying 
on kitchen-sink/multi-factor scores.

Assumptions & Constraints:
- Daily candles, signals generated on Close, execution on Next Day Open.
- Includes configurable transaction costs and slippage.
- Global 2x ATR Hard Stop applied as a disaster prevention measure across ALL configurations.
- Pure research script: does not call live brokers, routers, Telegram, or mutate JSON states.
"""

import os
import sys
import argparse
import datetime
import itertools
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

def compute_rsi(close: np.ndarray, period: int = 14) -> np.ndarray:
    """Computes standard Wilder's Smoothed RSI efficiently using numpy vectors."""
    n = len(close)
    rsi = np.zeros(n)
    if n < period + 1:
        rsi[:] = np.nan
        return rsi
        
    deltas = np.diff(close)
    seed_deltas = deltas[:period]
    up = np.sum(seed_deltas[seed_deltas > 0]) / period
    down = -np.sum(seed_deltas[seed_deltas < 0]) / period
    
    rsi[:period] = np.nan
    if down == 0:
        rsi[period] = 100.0 if up > 0 else 50.0
    else:
        rs = up / down
        rsi[period] = 100.0 - (100.0 / (1.0 + rs))
        
    for i in range(period + 1, n):
        delta = deltas[i - 1]
        upval = delta if delta > 0 else 0.0
        downval = -delta if delta < 0 else 0.0
            
        up = (up * (period - 1) + upval) / period
        down = (down * (period - 1) + downval) / period
        
        if down == 0:
            rsi[i] = 100.0 if up > 0 else 50.0
        else:
            rs = up / down
            rsi[i] = 100.0 - (100.0 / (1.0 + rs))
            
    return rsi

def fetch_data(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    """Downloads daily market data using yfinance with robust multi-level drop logic."""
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
    except Exception:
        return pd.DataFrame()

def run_backtest(args):
    print("=" * 80)
    print(" 🚀 Breakout Robustness Standalone Research Experiment")
    print("=" * 80)
    
    end_dt = datetime.date.today()
    period_str = args.period.lower()
    years = 5
    if period_str.endswith('y'):
        years = int(period_str[:-1])
    # Extra padding to prime 252-day rolling highs cleanly
    start_dt = end_dt - datetime.timedelta(days=years * 365 + 380)
    
    start_date_str = start_dt.isoformat()
    end_date_str = end_dt.isoformat()
    
    symbols_to_test = NIFTY_200_STOCKS[:args.max_symbols]
    print(f"Scanning {len(symbols_to_test)} symbols over period {args.period} ({start_date_str} to {end_date_str})")
    print(f"Transaction Cost: {args.cost_bps} bps | Slippage: {args.slippage_bps} bps")
    print("Grid search across 540 configurations...")
    
    # ── Fetch Benchmark Nifty Data for Trend Filter
    print("Fetching Benchmark NIFTY 50 data (^NSEI)...")
    nifty_df = fetch_data("^NSEI", start_date_str, end_date_str)
    if not nifty_df.empty:
        nifty_df['SMA200'] = nifty_df['Close'].rolling(200).mean()
    else:
        print("⚠️ Warning: Failed to fetch Nifty data. 'Nifty > Nifty SMA200' filter will act neutral.")
        
    all_trades = []
    symbol_buy_hold_returns = []
    skipped_symbols = []
    
    cost_factor = 1.0 + (args.cost_bps / 10000.0)
    slippage_factor_buy = 1.0 + (args.slippage_bps / 10000.0)
    slippage_factor_sell = 1.0 - (args.slippage_bps / 10000.0)
    sell_cost_factor = 1.0 - (args.cost_bps / 10000.0)
    
    # Grid definitions
    lookbacks = [20, 60, 120, 252]
    volume_mults = [1.3, 1.5, 2.0]
    trend_filters = ['SMA200', 'SMA50_AND_SMA200', 'NIFTY_SMA200']
    rsi_filters = ['None', '50_TO_75', 'REJECT_GT_80']
    exit_variants = ['A', 'B', 'C', 'D', 'E']
    
    # Generate all combinations
    grid = list(itertools.product(lookbacks, volume_mults, trend_filters, rsi_filters, exit_variants))
    total_configs = len(grid)
    
    # Pre-allocate trades storage per config to avoid massive dataframe concatenation overhead later
    trades_by_config = {i: [] for i in range(total_configs)}
    
    # ── Main Symbol Scanning Loop
    for sym_idx, sym in enumerate(symbols_to_test, 1):
        if sym_idx % 10 == 0:
            print(f"Processing symbol {sym_idx}/{len(symbols_to_test)} ({sym})")
            
        df = fetch_data(sym, start_date_str, end_date_str)
        if df.empty:
            skipped_symbols.append({'Symbol': sym, 'Reason': 'Download Failed / Empty Data'})
            continue
        if len(df) < 260:
            skipped_symbols.append({'Symbol': sym, 'Reason': f'Insufficient Historical Bars ({len(df)} < 260)'})
            continue
            
        # Compute Moving Averages & Rolling Volume
        df['SMA20'] = df['Close'].rolling(20).mean()
        df['SMA50'] = df['Close'].rolling(50).mean()
        df['SMA200'] = df['Close'].rolling(200).mean()
        df['Vol_Avg20'] = df['Volume'].rolling(20).mean()
        
        # Compute RSI14
        df['RSI14'] = compute_rsi(df['Close'].values, period=14)
        
        # Compute ATR14 (Rolling True Range Smoothed)
        high = df['High'].values
        low = df['Low'].values
        close = df['Close'].values
        tr = np.zeros(len(df))
        tr[0] = high[0] - low[0]
        for i in range(1, len(df)):
            tr[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))
        df['ATR14'] = pd.Series(tr, index=df.index).rolling(14).mean()
        
        # Rolling Price Action Channels
        df['High_20'] = df['High'].shift(1).rolling(20).max()
        df['High_60'] = df['High'].shift(1).rolling(60).max()
        df['High_120'] = df['High'].shift(1).rolling(120).max()
        df['High_252'] = df['High'].shift(1).rolling(252).max()
        
        # Align with Nifty for Regime filter
        if not nifty_df.empty:
            df['Nifty_Close'] = nifty_df['Close'].reindex(df.index).ffill()
            df['Nifty_SMA200'] = nifty_df['SMA200'].reindex(df.index).ffill()
        else:
            df['Nifty_Close'] = 1.0
            df['Nifty_SMA200'] = 0.5
            
        # Drop rows where long-term indicators are not fully primed
        df = df.dropna(subset=['High_252', 'SMA50', 'SMA200', 'Vol_Avg20', 'ATR14', 'RSI14']).copy()
        if len(df) < 50:
            skipped_symbols.append({'Symbol': sym, 'Reason': 'Insufficient Primed Indicator Rows (< 50)'})
            continue
            
        # Calculate individual buy & hold return over the fully primed evaluation window
        bh_ret = ((df['Close'].iloc[-1] / df['Close'].iloc[0]) - 1.0) * 100.0
        symbol_buy_hold_returns.append(bh_ret)
        
        # Extract direct numpy vectors
        dates = df.index
        opens = df['Open'].values
        highs = df['High'].values
        lows = df['Low'].values
        closes = df['Close'].values
        volumes = df['Volume'].values
        
        sma50s = df['SMA50'].values
        sma200s = df['SMA200'].values
        vol_avg20s = df['Vol_Avg20'].values
        atr14s = df['ATR14'].values
        rsi14s = df['RSI14'].values
        
        h20s = df['High_20'].values
        h60s = df['High_60'].values
        h120s = df['High_120'].values
        h252s = df['High_252'].values
        
        nifty_closes = df['Nifty_Close'].values
        nifty_smas = df['Nifty_SMA200'].values
        
        # Precompute condition vectors to speed up the 540 iterations
        # Breakouts
        prev_closes = np.roll(closes, 1)
        prev_closes[0] = closes[0]
        
        bo_20 = (closes > h20s) & (prev_closes <= h20s)
        bo_60 = (closes > h60s) & (prev_closes <= h60s)
        bo_120 = (closes > h120s) & (prev_closes <= h120s)
        # For 252 allow 0.98 approximation if exact is too rare
        bo_252 = (closes >= 0.98 * h252s)
        
        bo_dict = {20: bo_20, 60: bo_60, 120: bo_120, 252: bo_252}
        
        # Volume
        vol_13 = volumes > (1.3 * vol_avg20s)
        vol_15 = volumes > (1.5 * vol_avg20s)
        vol_20 = volumes > (2.0 * vol_avg20s)
        vol_dict = {1.3: vol_13, 1.5: vol_15, 2.0: vol_20}
        
        # Trend
        tr_sma200 = closes > sma200s
        tr_sma50_200 = (closes > sma50s) & (sma50s > sma200s)
        tr_nifty = (closes > sma200s) & (nifty_closes > nifty_smas)
        trend_dict = {'SMA200': tr_sma200, 'SMA50_AND_SMA200': tr_sma50_200, 'NIFTY_SMA200': tr_nifty}
        
        # RSI
        rsi_none = np.ones(len(closes), dtype=bool)
        rsi_50_75 = (rsi14s >= 50) & (rsi14s <= 75)
        rsi_rej_80 = (rsi14s <= 80)
        rsi_dict = {'None': rsi_none, '50_TO_75': rsi_50_75, 'REJECT_GT_80': rsi_rej_80}
        
        num_bars = len(df)
        
        for config_idx, config in enumerate(grid):
            lb, vmult, tfilt, rfilt, ex_var = config
            
            # Entry condition vector for this config
            entry_signals = bo_dict[lb] & vol_dict[vmult] & trend_dict[tfilt] & rsi_dict[rfilt]
            
            in_position = False
            entry_idx = -1
            entry_price = 0.0
            entry_atr = 0.0
            highest_close = 0.0
            bars_held = 0
            achieved_progress = False
            
            for i in range(1, num_bars - 1):
                next_open = opens[i+1]
                if pd.isna(next_open) or next_open <= 0:
                    next_open = closes[i+1]
                    
                if not in_position:
                    if entry_signals[i]:
                        in_position = True
                        entry_idx = i + 1
                        entry_price = next_open * slippage_factor_buy * cost_factor
                        entry_atr = atr14s[i]
                        highest_close = closes[entry_idx]
                        bars_held = 0
                        achieved_progress = False
                else:
                    bars_held += 1
                    if closes[i] > highest_close:
                        highest_close = closes[i]
                        
                    if closes[i] > (entry_price + 1.0 * entry_atr):
                        achieved_progress = True
                        
                    # Global Disaster Stop (Applied to ALL)
                    global_hard_stop = entry_price - 2.0 * entry_atr
                    
                    # Trailing Stop calculation
                    trail_stop = highest_close - 3.0 * atr14s[i]
                    
                    exit_pos = False
                    reason = ""
                    
                    # 1. Global Safety Check First
                    if closes[i] <= global_hard_stop:
                        exit_pos = True
                        reason = "Global_Hard_Stop"
                    else:
                        # 2. Variant Specific Rules
                        if ex_var == 'A':
                            if closes[i] < sma50s[i]:
                                exit_pos = True
                                reason = "Trend_SMA50"
                        elif ex_var == 'B':
                            if closes[i] <= trail_stop:
                                exit_pos = True
                                reason = "Trailing_Stop"
                        elif ex_var == 'C':
                            if closes[i] < sma50s[i]:
                                exit_pos = True
                                reason = "Trend_SMA50"
                            elif closes[i] <= trail_stop:
                                exit_pos = True
                                reason = "Trailing_Stop"
                        elif ex_var == 'D':
                            # Hard stop + trailing stop
                            # Global hard stop already covers the hard stop requirement
                            if closes[i] <= trail_stop:
                                exit_pos = True
                                reason = "Trailing_Stop"
                        elif ex_var == 'E':
                            if (bars_held >= 30) and not achieved_progress:
                                exit_pos = True
                                reason = "Time_Stop"
                                
                    if exit_pos:
                        exit_proceeds = next_open * slippage_factor_sell * sell_cost_factor
                        pnl_pct = ((exit_proceeds / entry_price) - 1.0) * 100.0
                        holding_days = int((dates[i+1] - dates[entry_idx]).days)
                        entry_year = dates[entry_idx].year
                        
                        trades_by_config[config_idx].append({
                            'Config_ID': config_idx,
                            'Symbol': sym,
                            'Entry_Date': dates[entry_idx].strftime("%Y-%m-%d"),
                            'Exit_Date': dates[i+1].strftime("%Y-%m-%d"),
                            'Entry_Year': entry_year,
                            'PnL_Pct': round(pnl_pct, 2),
                            'Holding_Days': holding_days,
                            'Trading_Bars_Held': bars_held,
                            'Exit_Reason': reason
                        })
                        in_position = False
                        
            # Force close outstanding positions at end of historical sequence
            if in_position:
                exit_proceeds = closes[-1] * slippage_factor_sell * sell_cost_factor
                pnl_pct = ((exit_proceeds / entry_price) - 1.0) * 100.0
                holding_days = int((dates[-1] - dates[entry_idx]).days)
                entry_year = dates[entry_idx].year
                
                trades_by_config[config_idx].append({
                    'Config_ID': config_idx,
                    'Symbol': sym,
                    'Entry_Date': dates[entry_idx].strftime("%Y-%m-%d"),
                    'Exit_Date': dates[-1].strftime("%Y-%m-%d"),
                    'Entry_Year': entry_year,
                    'PnL_Pct': round(pnl_pct, 2),
                    'Holding_Days': holding_days,
                    'Trading_Bars_Held': bars_held,
                    'Exit_Reason': 'Force_Close'
                })

    avg_buy_hold = np.mean(symbol_buy_hold_returns) if symbol_buy_hold_returns else 0.0
    total_scanned_symbols = len(symbols_to_test)
    
    # Save output artifacts transparently
    out_dir = os.path.join("reports", "breakout_robustness_experiments")
    os.makedirs(out_dir, exist_ok=True)
    
    skipped_df = pd.DataFrame(skipped_symbols)
    skipped_path = os.path.join(out_dir, "skipped_symbols.csv")
    if not skipped_df.empty:
        skipped_df.to_csv(skipped_path, index=False)
    else:
        pd.DataFrame(columns=['Symbol','Reason']).to_csv(skipped_path, index=False)
        
    # ── Compile Summary Metrics per Configuration
    print("Compiling aggregate metrics...")
    summary_rows = []
    yearly_rows = []
    all_trades_flat = []
    
    for config_idx, config in enumerate(grid):
        lb, vmult, tfilt, rfilt, ex_var = config
        
        cfg_trades = trades_by_config[config_idx]
        all_trades_flat.extend(cfg_trades)
        
        n_trades = len(cfg_trades)
        if n_trades > 0:
            df_trades = pd.DataFrame(cfg_trades)
            symbols_traded = df_trades['Symbol'].nunique()
            
            wins = df_trades[df_trades['PnL_Pct'] > 0]
            losses = df_trades[df_trades['PnL_Pct'] <= 0]
            
            win_rate = (len(wins) / n_trades) * 100.0
            avg_ret = df_trades['PnL_Pct'].mean()
            med_ret = df_trades['PnL_Pct'].median()
            tot_approx_ret = df_trades['PnL_Pct'].sum()
            
            gross_prof = wins['PnL_Pct'].sum()
            gross_loss = abs(losses['PnL_Pct'].sum())
            profit_factor = (gross_prof / gross_loss) if gross_loss > 0 else float('inf')
            
            avg_hold = df_trades['Holding_Days'].mean()
            
            # Whipsaw estimates: exited within 10 trading bars
            whipsaw_count = len(df_trades[df_trades['Trading_Bars_Held'] <= 10])
            whipsaw_pct = (whipsaw_count / n_trades) * 100.0
            
            # Sequential Max Drawdown Proxy
            eq_series = (1.0 + df_trades['PnL_Pct'] / 100.0).cumprod()
            peak_series = eq_series.cummax()
            drawdowns = ((eq_series - peak_series) / peak_series) * 100.0
            max_dd = abs(drawdowns.min()) if not drawdowns.empty else 0.0
            
            dd_adj_ret = (avg_ret / max_dd) if max_dd > 0 else avg_ret
            
            # Yearly tracking
            yearly_pnl = df_trades.groupby('Entry_Year')['PnL_Pct'].sum()
            for yr, ypnl in yearly_pnl.items():
                yearly_rows.append({
                    'Config_ID': config_idx,
                    'Lookback': lb,
                    'Vol_Mult': vmult,
                    'Trend_Filter': tfilt,
                    'RSI_Filter': rfilt,
                    'Exit_Variant': ex_var,
                    'Entry_Year': yr,
                    'Sum_PnL_Pct': round(ypnl, 2)
                })
        else:
            symbols_traded = 0
            win_rate = avg_ret = med_ret = tot_approx_ret = max_dd = avg_hold = 0.0
            profit_factor = dd_adj_ret = whipsaw_pct = 0.0
            
        summary_rows.append({
            'Config_ID': config_idx,
            'Lookback': lb,
            'Vol_Mult': vmult,
            'Trend_Filter': tfilt,
            'RSI_Filter': rfilt,
            'Exit_Variant': ex_var,
            'Trades': n_trades,
            'Symbols_Traded': symbols_traded,
            'Win_Rate_Pct': round(win_rate, 2),
            'Avg_Return_Pct': round(avg_ret, 2),
            'Median_Return_Pct': round(med_ret, 2),
            'Total_Approx_Return_Pct': round(tot_approx_ret, 2),
            'Profit_Factor': round(profit_factor, 2) if profit_factor != float('inf') else 999.99,
            'Max_Drawdown_Pct': round(max_dd, 2),
            'DD_Adjusted_Return': round(dd_adj_ret, 4),
            'Whipsaw_Rate_Pct': round(whipsaw_pct, 2),
            'Avg_Holding_Days': round(avg_hold, 1)
        })
        
    summary_df = pd.DataFrame(summary_rows)
    trades_df = pd.DataFrame(all_trades_flat)
    yearly_df = pd.DataFrame(yearly_rows)
    
    summary_path = os.path.join(out_dir, "breakout_robustness_summary.csv")
    trades_path = os.path.join(out_dir, "breakout_robustness_trades.csv")
    yearly_path = os.path.join(out_dir, "breakout_robustness_by_year.csv")
    report_path = os.path.join(out_dir, "breakout_robustness_report.md")
    
    summary_df.to_csv(summary_path, index=False)
    if not trades_df.empty:
        trades_df.to_csv(trades_path, index=False)
    else:
        pd.DataFrame(columns=['Config_ID','Symbol','Entry_Date','Exit_Date','Entry_Year','PnL_Pct','Holding_Days','Trading_Bars_Held','Exit_Reason']).to_csv(trades_path, index=False)
        
    if not yearly_df.empty:
        yearly_df.to_csv(yearly_path, index=False)
    else:
        pd.DataFrame(columns=['Config_ID','Lookback','Vol_Mult','Trend_Filter','RSI_Filter','Exit_Variant','Entry_Year','Sum_PnL_Pct']).to_csv(yearly_path, index=False)

    # ── Rank & Report
    # Ranking Logic: filter to configs with at least 1 trade
    valid_configs = summary_df[summary_df['Trades'] >= 10].copy()
    if valid_configs.empty:
        valid_configs = summary_df.copy()

    # Rank strategies: Profit Factor descending, Median Return descending, Whipsaw ascending, DD-Adjusted Return descending
    valid_configs['Rank_PF'] = valid_configs['Profit_Factor'].rank(ascending=False)
    valid_configs['Rank_MedRet'] = valid_configs['Median_Return_Pct'].rank(ascending=False)
    valid_configs['Rank_Whipsaw'] = valid_configs['Whipsaw_Rate_Pct'].rank(ascending=True)
    valid_configs['Rank_DDA'] = valid_configs['DD_Adjusted_Return'].rank(ascending=False)
    
    # Composite Score (lower is better)
    valid_configs['Composite_Rank'] = valid_configs['Rank_PF'] + valid_configs['Rank_MedRet'] + valid_configs['Rank_Whipsaw'] + valid_configs['Rank_DDA']
    
    ranked_df = valid_configs.sort_values(by='Composite_Rank')
    
    top_10 = ranked_df.head(10)
    worst_10 = ranked_df.tail(10)
    
    best_config = top_10.iloc[0] if not top_10.empty else None
    
    report_md = f"""# Price Action Breakout Robustness Experiment
**Generated on:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**Universe Scanned:** {len(symbols_to_test)} symbols from NIFTY 200
**Backtest Period:** {period_str.upper()} historical evaluation window
**Friction Applied:** Costs = {args.cost_bps} bps | Slippage = {args.slippage_bps} bps

## 1. Context & Rationale
Previous research showed that standalone Supertrend configurations were whipsaw-prone, and multi-factor kitchen-sink models suffered from severe edge dilution (delayed entries reducing profit potential). The cleanest predictive edge observed so far lies in horizontal price action breakouts confirmed by volume. This experiment grid-searches 540 configurations of pure horizontal breakouts to determine robust baseline parameters.

## 2. Parameter Grid Tested (540 Configurations)
- **Lookback (High):** 20D, 60D, 120D, 252D
- **Volume Mult (vs 20D Avg):** 1.3x, 1.5x, 2.0x
- **Trend Filter:** SMA200, SMA50_AND_SMA200, NIFTY_SMA200
- **RSI Filter:** None, 50_TO_75, REJECT_GT_80
- **Exit Variant:** A (SMA50), B (Trail 3x ATR), C (SMA50 or Trail), D (Hard 2x + Trail 3x), E (Time Stop 30d)

*Note: A Global Disaster Hard Stop (Entry - 2x ATR) was strictly applied across all configurations for absolute capital protection.*

## 3. Best Configuration (Composite Rank)
"""
    if best_config is not None:
        report_md += f"""
- **Config ID:** {best_config['Config_ID']}
- **Lookback:** {best_config['Lookback']}
- **Volume Multiplier:** {best_config['Vol_Mult']}
- **Trend Filter:** {best_config['Trend_Filter']}
- **RSI Filter:** {best_config['RSI_Filter']}
- **Exit Variant:** {best_config['Exit_Variant']}

**Performance Metrics:**
- **Profit Factor:** {best_config['Profit_Factor']:.2f}
- **Win Rate:** {best_config['Win_Rate_Pct']:.2f}%
- **Median Return:** {best_config['Median_Return_Pct']:.2f}%
- **Whipsaw Rate:** {best_config['Whipsaw_Rate_Pct']:.2f}%
- **DD-Adjusted Return:** {best_config['DD_Adjusted_Return']:.4f}
- **Trades:** {best_config['Trades']}
"""
    
    report_md += "\n## 4. Top 10 Configurations\n"
    cols_to_show = ['Config_ID', 'Lookback', 'Vol_Mult', 'Trend_Filter', 'RSI_Filter', 'Exit_Variant', 'Profit_Factor', 'Median_Return_Pct', 'Whipsaw_Rate_Pct', 'DD_Adjusted_Return', 'Trades']
    report_md += top_10[cols_to_show].to_markdown(index=False)
    
    report_md += "\n\n## 5. Worst 10 Configurations\n"
    report_md += worst_10[cols_to_show].to_markdown(index=False)
    
    report_md += "\n\n## 6. Year-Wise Stability (Approximate)\n"
    report_md += "*Note: Approx yearly trade return grouped by entry year, not synchronized portfolio equity curve.*\n\n"
    
    if best_config is not None:
        best_yearly = yearly_df[yearly_df['Config_ID'] == best_config['Config_ID']]
        report_md += best_yearly[['Entry_Year', 'Sum_PnL_Pct']].to_markdown(index=False)
        report_md += "\n\n> [!TIP]\n> **TODO:** Run full time-synchronized portfolio equity curve only for top 10 configurations after grid ranking.\n"
        
    # Recommendation logic
    is_eligible = best_config is not None and best_config['Profit_Factor'] > 1.3
    verdict = "Eligible for paper shadow tracking" if is_eligible else "Discard / Needs Refinement"
    
    skipped_md_table = skipped_df.to_markdown(index=False) if not skipped_df.empty else "No tickers skipped. Data depth clean."
    
    report_md += f"""
## 7. Recommendation
Based on the grid ranking, is the breakout configuration better than previous standalone/multifactor results?
**Verdict:** {verdict}

## 8. Skipped Symbols (Data Errors / Low History)
{skipped_md_table}
"""

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)
        
    print(f"\n📊 Generated breakout artifacts under `{out_dir}/`:")
    print(f"  ├── breakout_robustness_summary.csv")
    print(f"  ├── breakout_robustness_trades.csv")
    print(f"  ├── breakout_robustness_by_year.csv")
    print(f"  ├── skipped_symbols.csv")
    print(f"  └── breakout_robustness_report.md")

    # ── Retrofit: Standardized Backtest Metrics (P0) ──
    print("\nComputing standardized metrics for top configurations...")
    if not trades_df.empty and best_config is not None:
        try:
            # Ensure we can import from research package regardless of execution directory
            current_dir = os.path.dirname(os.path.abspath(__file__))
            project_dir = os.path.dirname(current_dir)
            if project_dir not in sys.path:
                sys.path.append(project_dir)
                
            from research.standardized_backtest_metrics import summarize_backtest_metrics


            
            std_report_md = f"# Breakout Robustness Standardized Metrics\n"
            std_report_md += f"**Generated on:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            
            champion_config_id = best_config['Config_ID']
            initial_capital = 1000000
            
            top_10_config_ids = top_10['Config_ID'].tolist()
            if 466 not in top_10_config_ids and not trades_df[trades_df['Config_ID'] == 466].empty:
                top_10_config_ids.append(466)
                
            std_metrics_rows = []
            
            for cid in top_10_config_ids:
                cfg_trades = trades_df[trades_df['Config_ID'] == cid].copy()
                if cfg_trades.empty:
                    continue
                    
                cfg_trades.rename(columns={
                    'PnL_Pct': 'return_pct',
                    'Holding_Days': 'holding_days',
                    'Exit_Reason': 'exit_reason',
                    'Symbol': 'ticker'
                }, inplace=True)
                
                # Assume 5% allocation per trade for turnover approx
                cfg_trades['trade_value'] = initial_capital * 0.05
                
                summary = summarize_backtest_metrics(cfg_trades, initial_capital=initial_capital)
                
                b = summary.get('basic', {})
                w = summary.get('whipsaw', {})
                t = summary.get('turnover', {})
                
                cs_scenarios = summary.get('cost_sensitivity', {}).get('scenarios', [])
                def get_cs_pf(cost, slip):
                    for s in cs_scenarios:
                        if s['cost_bps'] == cost and s['slippage_bps'] == slip:
                            return s['net_profit_factor']
                    return 0.0
                def get_cs_decay(cost, slip):
                    for s in cs_scenarios:
                        if s['cost_bps'] == cost and s['slippage_bps'] == slip:
                            return s['return_decay_vs_zero_cost']
                    return 0.0
                    
                std_metrics_rows.append({
                    'Config_ID': cid,
                    'Trade_Count': b.get('trade_count', 0),
                    'Unique_Symbols': b.get('unique_symbols', 0),
                    'Win_Rate_Pct': round(b.get('win_rate_pct', 0), 2),
                    'Avg_Return_Pct': round(b.get('avg_return_pct', 0), 2),
                    'Median_Return_Pct': round(b.get('median_return_pct', 0), 2),
                    'Profit_Factor': round(b.get('profit_factor', 0), 2),
                    'Avg_Holding_Days': round(b.get('avg_holding_days', 0), 1),
                    'Median_Holding_Days': round(b.get('median_holding_days', 0), 1),
                    'Trades_Per_Symbol': round(b.get('trades_per_symbol', 0), 2),
                    'Est_Turnover_Ratio': round(t.get('estimated_turnover_ratio', 0) or 0, 2),
                    'Whipsaw_Rate_Pct': round(w.get('whipsaw_rate_pct', 0), 2),
                    'Avg_Return_Whipsaw': round(w.get('avg_return_whipsaw_trades', 0), 2),
                    'Avg_Return_NonWhipsaw': round(w.get('avg_return_non_whipsaw_trades', 0), 2),
                    'PF_0_0': round(get_cs_pf(0, 0), 2),
                    'PF_10_10': round(get_cs_pf(10, 10), 2),
                    'PF_20_10': round(get_cs_pf(20, 10), 2),
                    'PF_50_25': round(get_cs_pf(50, 25), 2),
                    'Return_Decay_20_10': round(get_cs_decay(20, 10), 2)
                })
                
                # Output specific info for Champion or Config 466
                if cid == champion_config_id or cid == 466:
                    is_champion = " (Champion)" if cid == champion_config_id else ""
                    is_466 = " (Config 466)" if cid == 466 else ""
                    std_report_md += f"## Config {cid}{is_champion}{is_466}\n"
                    
                    std_report_md += "### Standardized Analysis Questions\n"
                    
                    pf_20_10 = get_cs_pf(20, 10)
                    pf_base = get_cs_pf(0, 0)
                    still_good = "Yes" if pf_20_10 > 1.2 else "No"
                    std_report_md += f"**1. Does it still look good after cost stress?** {still_good} (PF goes from {pf_base:.2f} to {pf_20_10:.2f})\n\n"
                    
                    turnover = t.get('estimated_turnover_ratio') or 0
                    turn_eval = "Heavy" if turnover > 50 else "Reasonably Selective"
                    std_report_md += f"**2. Is it turnover-heavy or reasonably selective?** {turn_eval} (Est. Ratio: {turnover:.2f})\n\n"
                    
                    hold_win = b.get('avg_holding_days_winners', 0)
                    hold_loss = b.get('avg_holding_days_losers', 0)
                    conc = "Long holds" if hold_win > 20 else "Frequent short trades"
                    std_report_md += f"**3. Are profits concentrated in long holds or frequent short trades?** {conc} (Avg Win Hold: {hold_win:.1f}d vs Loss Hold: {hold_loss:.1f}d)\n\n"
                    
                    whipsaw_rate = w.get('whipsaw_rate_pct', 0)
                    ws_eval = "Acceptable" if whipsaw_rate < 30 else "High"
                    std_report_md += f"**4. Does whipsaw risk remain acceptable?** {ws_eval} (Rate: {whipsaw_rate:.2f}%)\n\n"
                    
                    recom = "Yes, maintains edge" if pf_20_10 > 1.2 and whipsaw_rate < 40 else "No, edge degrades under friction"
                    std_report_md += f"**5. Does the standardized metric view change the recommendation?** {recom}\n\n"
                    
                    if cid == champion_config_id or (cid == 466 and champion_config_id != 466):
                        prefix = "top_config" if cid == champion_config_id else f"config_{cid}"
                        cs_df = pd.DataFrame(cs_scenarios)
                        cs_df.to_csv(os.path.join(out_dir, f"breakout_robustness_{prefix}_cost_sensitivity.csv"), index=False)
                        
                        er_dict = summary.get('exit_reasons', {}).get('exit_reason_breakdown', {})
                        er_list = [{'Exit_Reason': k, **v} for k, v in er_dict.items()]
                        er_df = pd.DataFrame(er_list)
                        er_df.to_csv(os.path.join(out_dir, f"breakout_robustness_{prefix}_exit_breakdown.csv"), index=False)

            if std_metrics_rows:
                std_metrics_df = pd.DataFrame(std_metrics_rows)
                std_metrics_df.to_csv(os.path.join(out_dir, "breakout_robustness_standardized_metrics.csv"), index=False)
                
                std_report_md += "## Top Configurations Metrics Summary\n"
                std_report_md += std_metrics_df.to_markdown(index=False)
                
                with open(os.path.join(out_dir, "breakout_robustness_standardized_metrics.md"), "w", encoding="utf-8") as f:
                    f.write(std_report_md)
                    
                print("  ├── breakout_robustness_standardized_metrics.md")
                print("  ├── breakout_robustness_standardized_metrics.csv")
                print("  ├── breakout_robustness_top_config_cost_sensitivity.csv")
                print("  └── breakout_robustness_top_config_exit_breakdown.csv")
                
        except ImportError as e:
            print(f"Failed to load standardized metrics helper: {e}")
        except Exception as e:
            print(f"Failed to generate standardized metrics: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Breakout Robustness Research Grid")
    parser.add_argument("--max-symbols", type=int, default=50, help="Max symbols from NIFTY 200 universe")
    parser.add_argument("--period", type=str, default="5y", help="Historical evaluation timeframe")
    parser.add_argument("--cost-bps", type=float, default=0.0, help="Execution transaction fee bps")
    parser.add_argument("--slippage-bps", type=float, default=0.0, help="Order fill slippage bps")
    args = parser.parse_args()
    run_backtest(args)
