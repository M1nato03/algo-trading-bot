import os
import sys
import datetime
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

def fetch_data(symbol: str, period: str = "2y") -> pd.DataFrame:
    """Downloads daily market data using yfinance with robust multi-level drop logic."""
    ticker = f"{symbol}.NS" if not symbol.startswith("^") else symbol
    try:
        df = yf.download(ticker, period=period, progress=False)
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

def run_shadow_tracker():
    print("=" * 80)
    print(" 🔎 Breakout Champion Shadow Tracker (Research Only)")
    print("=" * 80)
    print("Evaluating Config ID 466 (252D Breakout, 1.5x Vol, SMA50/200, ATR Exits)")
    print("Warning: This script does NOT mutate production state or place orders.")
    print("-" * 80)
    
    out_dir = os.path.join("reports", "breakout_shadow_tracking")
    os.makedirs(out_dir, exist_ok=True)
    
    candidates = []
    skipped_symbols = []
    
    today_date_str = datetime.date.today().isoformat()
    
    total_symbols = len(NIFTY_200_STOCKS)
    for sym_idx, sym in enumerate(NIFTY_200_STOCKS, 1):
        if sym_idx % 20 == 0:
            print(f"Scanning symbol {sym_idx}/{total_symbols}...")
            
        df = fetch_data(sym, period="2y")
        if df.empty:
            skipped_symbols.append({'Symbol': sym, 'Reason': 'Download Failed / Empty Data'})
            continue
        if len(df) < 260:
            skipped_symbols.append({'Symbol': sym, 'Reason': f'Insufficient Historical Bars ({len(df)} < 260)'})
            continue
            
        # Compute Indicators
        df['SMA50'] = df['Close'].rolling(50).mean()
        df['SMA200'] = df['Close'].rolling(200).mean()
        df['Vol_Avg20'] = df['Volume'].rolling(20).mean()
        
        # Compute ATR14
        high = df['High'].values
        low = df['Low'].values
        close = df['Close'].values
        tr = np.zeros(len(df))
        tr[0] = high[0] - low[0]
        for i in range(1, len(df)):
            tr[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))
        df['ATR14'] = pd.Series(tr, index=df.index).rolling(14).mean()
        
        # 252D High (shifted by 1 to not include current bar in lookback)
        df['High_252'] = df['High'].shift(1).rolling(252).max()
        
        last_row = df.iloc[-1]
        
        if pd.isna(last_row['High_252']) or pd.isna(last_row['SMA200']) or pd.isna(last_row['ATR14']):
            skipped_symbols.append({'Symbol': sym, 'Reason': 'NaN in computed indicators (data gap)'})
            continue
            
        day_open = float(last_row['Open'])
        day_high = float(last_row['High'])
        day_low = float(last_row['Low'])
        current_close = float(last_row['Close'])
        prev_close = float(df['Close'].iloc[-2])
        high_252d = float(last_row['High_252'])
        current_vol = float(last_row['Volume'])
        avg_vol_20d = float(last_row['Vol_Avg20'])
        sma50 = float(last_row['SMA50'])
        sma200 = float(last_row['SMA200'])
        atr14 = float(last_row['ATR14'])
        closed_above_252d_high = current_close > high_252d
        intraday_broke_252d_high = day_high >= high_252d
        failed_intraday_breakout = intraday_broke_252d_high and current_close <= high_252d
        
        # Candidate conditions
        # 1. Breakout level: close >= 0.98 * 252D high
        cond_breakout = current_close >= (0.98 * high_252d)
        
        # 2. Volume filter: volume > 1.5 * 20D average volume
        cond_vol = current_vol > (1.5 * avg_vol_20d)
        
        # 3. Trend filter: close > SMA50 AND SMA50 > SMA200
        cond_trend = (current_close > sma50) and (sma50 > sma200)
        
        if cond_breakout and cond_vol and cond_trend:
            vol_ratio = current_vol / avg_vol_20d if avg_vol_20d > 0 else 0
            dist_252d_pct = ((current_close / high_252d) - 1.0) * 100.0
            
            hard_stop = current_close - (2.0 * atr14)
            trail_stop = current_close - (3.0 * atr14)
            stop_dist_pct = ((current_close - hard_stop) / current_close) * 100.0
            
            if stop_dist_pct < 5.0:
                risk_bucket = "low"
            elif stop_dist_pct < 8.0:
                risk_bucket = "medium"
            else:
                risk_bucket = "high"
                
            reason = f"Breakout 252D ({dist_252d_pct:+.2f}%) on {vol_ratio:.1f}x Vol"
            
            candidates.append({
                'date': today_date_str,
                'ticker': sym,
                'day_open': round(day_open, 2),
                'day_high': round(day_high, 2),
                'day_low': round(day_low, 2),
                'day_close': round(current_close, 2),
                'prev_close': round(prev_close, 2),
                'close': round(current_close, 2),
                'high_252d': round(high_252d, 2),
                'closed_above_252d_high': closed_above_252d_high,
                'intraday_broke_252d_high': intraday_broke_252d_high,
                'failed_intraday_breakout': failed_intraday_breakout,
                'distance_to_252d_high_pct': round(dist_252d_pct, 2),
                'volume': int(current_vol),
                'avg_volume_20d': int(avg_vol_20d),
                'volume_ratio': round(vol_ratio, 2),
                'sma50': round(sma50, 2),
                'sma200': round(sma200, 2),
                'atr14': round(atr14, 2),
                'hard_stop_2atr': round(hard_stop, 2),
                'trail_stop_3atr': round(trail_stop, 2),
                'stop_distance_pct': round(stop_dist_pct, 2),
                'risk_bucket': risk_bucket,
                'reason': reason
            })
            
    # Compile results
    df_candidates = pd.DataFrame(candidates)
    if not df_candidates.empty:
        # Rank candidates:
        # 1. volume_ratio descending
        # 2. distance_to_252d_high_pct absolute closest to 0 (we sort by abs value ascending? Wait, "closest to 0 or positive breakout")
        # To match exact request: "1. volume_ratio descending, 2. distance_to_252d_high_pct closest to 0 or positive breakout, 3. stop_distance_pct lower is better, 4. ticker tie-breaker"
        # We can sort by volume_ratio desc, then stop_distance_pct asc
        # "closest to 0 or positive" -> Since it's a breakout, dist >= -2.0%. Sort by volume ratio primarily.
        df_candidates['dist_abs'] = df_candidates['distance_to_252d_high_pct'].abs()
        df_candidates = df_candidates.sort_values(
            by=['volume_ratio', 'dist_abs', 'stop_distance_pct', 'ticker'],
            ascending=[False, True, True, True]
        ).drop(columns=['dist_abs'])
        
        # Add rank
        df_candidates.insert(0, 'candidate_rank', range(1, len(df_candidates) + 1))
        
    df_skipped = pd.DataFrame(skipped_symbols)
    
    # Save today's CSV
    today_csv = os.path.join(out_dir, "breakout_shadow_today.csv")
    if not df_candidates.empty:
        df_candidates.to_csv(today_csv, index=False)
    else:
        pd.DataFrame(columns=[
            'candidate_rank','date','ticker','day_open','day_high','day_low','day_close',
            'prev_close','close','high_252d','closed_above_252d_high',
            'intraday_broke_252d_high','failed_intraday_breakout','distance_to_252d_high_pct',
            'volume','avg_volume_20d','volume_ratio','sma50','sma200','atr14',
            'hard_stop_2atr','trail_stop_3atr','stop_distance_pct','risk_bucket','reason'
        ]).to_csv(today_csv, index=False)
        
    # Append to history CSV
    history_csv = os.path.join(out_dir, "breakout_shadow_history.csv")
    if not df_candidates.empty:
        if os.path.exists(history_csv):
            df_history = pd.read_csv(history_csv)
            # Remove any existing rows for today to avoid duplicates if run multiple times
            df_history = df_history[df_history['date'] != today_date_str]
            df_history = pd.concat([df_history, df_candidates], ignore_index=True)
            df_history.to_csv(history_csv, index=False)
        else:
            df_candidates.to_csv(history_csv, index=False)
            
    # Save skipped symbols
    skipped_csv = os.path.join(out_dir, "skipped_symbols.csv")
    if not df_skipped.empty:
        df_skipped.to_csv(skipped_csv, index=False)
    else:
        pd.DataFrame(columns=['Symbol','Reason']).to_csv(skipped_csv, index=False)
        
    # Generate Markdown Report
    top_candidates = df_candidates.head(10) if not df_candidates.empty else pd.DataFrame()
    
    report_md = f"""# Breakout Shadow Tracker Report
**Generated on:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**Target Configuration:** Config ID 466 (252-day high break, 1.5x Vol, SMA50/200, ATR Exits)

> [!WARNING]  
> **SHADOW TRACKING ONLY:** This script operates exclusively in research mode. It evaluates structural conditions and identifies hypothetical entry signals. It does **NOT** mutate the production portfolio, update JSON state, or route execution orders.

## Scan Summary
- **Symbols Scanned:** {total_symbols}
- **Skipped Symbols (Data Errors):** {len(skipped_symbols)}
- **Candidates Found Today:** {len(df_candidates)}

## Top 10 Breakout Candidates Today
"""
    if not top_candidates.empty:
        cols_to_show = [
            'candidate_rank', 'ticker', 'day_high', 'close', 'high_252d',
            'failed_intraday_breakout', 'distance_to_252d_high_pct',
            'volume_ratio', 'stop_distance_pct', 'risk_bucket'
        ]
        report_md += top_candidates[cols_to_show].to_markdown(index=False)
    else:
        report_md += "_No candidates met the strict criteria today._\n"
        
    report_md += """

## Configuration 466 Recap
- **Breakout Level:** Close >= 98% of 252-day rolling high
- **Volume Filter:** Breakout day volume > 1.5x of the 20-day moving average
- **Trend Filter:** Close > SMA50 AND SMA50 > SMA200
- **Risk Parameters:** 
  - Capital Protection (Hard Stop): Entry - 2x ATR
  - Dynamic Exit (Trailing Stop): Entry - 3x ATR (activated when trend climbs)
  
## Limitations
- Signal generation relies on EOD (End of Day) data approximation via yfinance. The report includes the daily high/low/open/close context, but it is not a live intraday feed.
- The 1.5x volume trigger requires full daily volume; running this mid-day may yield false negatives.
"""

    report_path = os.path.join(out_dir, "breakout_shadow_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)
        
    print("\n✅ Shadow Scan Complete")
    print(f"Found {len(df_candidates)} candidates.")
    print(f"Reports saved to {out_dir}/")

if __name__ == "__main__":
    run_shadow_tracker()
