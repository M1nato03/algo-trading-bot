import os
import json
import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings("ignore", category=FutureWarning)

# Configurations
UNIVERSE_FILE = "approved_universe.json"
SCORECARD_V2_FILE = os.path.join("reports", "fundamental_scorecard", "fundamental_scorecard_v2.csv")
OUT_DIR = os.path.join("reports", "sector_activation")

os.makedirs(OUT_DIR, exist_ok=True)

BREADTH_SNAPSHOT_CSV = os.path.join(OUT_DIR, "sector_breadth_snapshot.csv")
ACTIVATION_SUMMARY_CSV = os.path.join(OUT_DIR, "sector_activation_summary.csv")
REPORT_MD = os.path.join(OUT_DIR, "sector_breadth_report.md")
SKIPPED_CSV = os.path.join(OUT_DIR, "skipped_symbols.csv")

def safe_divide(a, b):
    return a / b if b != 0 else 0

def compute_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

def compute_atr(df, period=14):
    high_low = df['High'] - df['Low']
    high_close = np.abs(df['High'] - df['Close'].shift())
    low_close = np.abs(df['Low'] - df['Close'].shift())
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = np.max(ranges, axis=1)
    return true_range.rolling(period).mean()

def load_universe():
    # 1. Try Scorecard V2 (Typically ~168 symbols)
    if os.path.exists(SCORECARD_V2_FILE):
        try:
            df = pd.read_csv(SCORECARD_V2_FILE)
            if 'ticker' in df.columns:
                tickers = df['ticker'].dropna().unique().tolist()
                universe = []
                for t in tickers:
                    if not str(t).endswith(".NS") and not str(t).endswith(".BO"):
                        universe.append(f"{t}.NS")
                    else:
                        universe.append(str(t))
                if len(universe) > 10:
                    print(f"Loaded {len(universe)} symbols from {SCORECARD_V2_FILE}")
                    return sorted(universe)
        except Exception as e:
            print(f"Warning: Could not load universe from scorecard: {e}")

    # 2. Fallback to approved_universe.json
    if os.path.exists(UNIVERSE_FILE):
        try:
            with open(UNIVERSE_FILE, "r") as f:
                data = json.load(f)
                symbols = []
                if isinstance(data, dict) and "symbols" in data:
                    symbols = data["symbols"]
                elif isinstance(data, list):
                    symbols = data
                
                if symbols:
                    universe = []
                    for t in symbols:
                        if not str(t).endswith(".NS") and not str(t).endswith(".BO"):
                            universe.append(f"{t}.NS")
                        else:
                            universe.append(str(t))
                    print(f"Loaded {len(universe)} symbols from {UNIVERSE_FILE}")
                    return sorted(universe)
        except Exception as e:
            print(f"Error loading universe from {UNIVERSE_FILE}: {e}")
            
    # 3. Last resort fallback
    return ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS"]

def load_fundamental_metadata():
    metadata = {}
    if os.path.exists(SCORECARD_V2_FILE):
        try:
            df = pd.read_csv(SCORECARD_V2_FILE)
            for _, row in df.iterrows():
                ticker = row.get("ticker", "")
                if not ticker: continue
                # Add .NS if missing
                if not ticker.endswith(".NS") and not ticker.endswith(".BO"):
                    ticker += ".NS"
                
                grade = row.get("grade", "U")
                is_ok = grade in ["A", "B", "C"]
                is_avoid = grade in ["F"]
                
                metadata[ticker] = {
                    "sector": row.get("sector", "Unknown"),
                    "industry": row.get("industry", "Unknown"),
                    "fundamentally_ok": is_ok,
                    "avoid_risk": is_avoid
                }
        except Exception as e:
            print(f"Error loading fundamental scorecard: {e}")
    return metadata

def main():
    print(f"Starting Sector Breadth Diagnostics at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    universe = load_universe()
    fundamental_metadata = load_fundamental_metadata()
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=400) # Need enough data for SMA200 and 52W High
    
    print(f"Fetching data for {len(universe)} symbols...")
    stock_metrics = []
    skipped = []
    
    for symbol in universe:
        try:
            df = yf.download(symbol, start=start_date.strftime('%Y-%m-%d'), end=end_date.strftime('%Y-%m-%d'), progress=False)
            
            # Handle multi-level columns in recent yfinance versions
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.droplevel('Ticker')
                
            if df.empty or len(df) < 200:
                skipped.append({"symbol": symbol, "reason": "Insufficient data (<200 days)"})
                continue
                
            df.dropna(inplace=True)
            if len(df) < 200:
                skipped.append({"symbol": symbol, "reason": "Insufficient data after dropna"})
                continue
                
            # Calculate Technicals
            df['SMA50'] = df['Close'].rolling(50).mean()
            df['SMA200'] = df['Close'].rolling(200).mean()
            df['RSI14'] = compute_rsi(df['Close'], 14)
            df['ATR14'] = compute_atr(df, 14)
            df['High52W'] = df['High'].rolling(252).max()
            
            latest = df.iloc[-1]
            prev_20 = df.iloc[-21] if len(df) > 20 else df.iloc[0]
            prev_60 = df.iloc[-61] if len(df) > 60 else df.iloc[0]
            
            close = latest['Close']
            sma50 = latest['SMA50']
            sma200 = latest['SMA200']
            
            dist_sma50 = ((close - sma50) / sma50) * 100 if sma50 > 0 else 0
            dist_sma200 = ((close - sma200) / sma200) * 100 if sma200 > 0 else 0
            
            ret_20d = ((close - prev_20['Close']) / prev_20['Close']) * 100
            ret_60d = ((close - prev_60['Close']) / prev_60['Close']) * 100
            
            high_52w = latest['High52W']
            drawdown_52w = ((close - high_52w) / high_52w) * 100 if high_52w > 0 else 0
            
            atr_pct = (latest['ATR14'] / close) * 100 if close > 0 else 0
            
            # Get Metadata
            meta = fundamental_metadata.get(symbol, {})
            sector = meta.get("sector", None)
            industry = meta.get("industry", None)
            fund_ok = meta.get("fundamentally_ok", False)
            fund_avoid = meta.get("avoid_risk", False)
            
            # Fallback to yfinance if not in fundamental scorecard
            if not sector:
                try:
                    info = yf.Ticker(symbol).info
                    sector = info.get("sector", "Unknown")
                    industry = info.get("industry", "Unknown")
                except:
                    sector = "Unknown"
                    industry = "Unknown"
            
            stock_metrics.append({
                "ticker": symbol,
                "sector": sector,
                "industry": industry,
                "close": close,
                "SMA50": sma50,
                "SMA200": sma200,
                "RSI14": latest['RSI14'],
                "ret_20D": ret_20d,
                "ret_60D": ret_60d,
                "distance_from_SMA50_pct": dist_sma50,
                "distance_from_SMA200_pct": dist_sma200,
                "High52W": high_52w,
                "drawdown_from_52W_high_pct": drawdown_52w,
                "ATR14_pct_of_close": atr_pct,
                "fundamentally_ok": fund_ok,
                "avoid_fundamental_risk": fund_avoid
            })
            
        except Exception as e:
            skipped.append({"symbol": symbol, "reason": str(e)})

    # ---------------------------------------------------------
    # Aggregate Sector Metrics
    # ---------------------------------------------------------
    if not stock_metrics:
        print("No stock metrics computed. Exiting.")
        return
        
    stocks_df = pd.DataFrame(stock_metrics)
    stocks_df.to_csv(BREADTH_SNAPSHOT_CSV, index=False)
    
    if skipped:
        pd.DataFrame(skipped).to_csv(SKIPPED_CSV, index=False)
        
    sectors = stocks_df['sector'].unique()
    sector_summary = []
    
    for sec in sectors:
        sdf = stocks_df[stocks_df['sector'] == sec]
        count = len(sdf)
        
        above_50 = (sdf['close'] > sdf['SMA50']).sum()
        above_200 = (sdf['close'] > sdf['SMA200']).sum()
        sma50_above_200 = (sdf['SMA50'] > sdf['SMA200']).sum()
        rsi_below_35 = (sdf['RSI14'] < 35).sum()
        
        pct_above_50 = (above_50 / count) * 100
        pct_above_200 = (above_200 / count) * 100
        pct_sma50_above_200 = (sma50_above_200 / count) * 100
        pct_rsi_below_35 = (rsi_below_35 / count) * 100
        
        med_rsi = sdf['RSI14'].median()
        med_ret20 = sdf['ret_20D'].median()
        med_ret60 = sdf['ret_60D'].median()
        med_dist200 = sdf['distance_from_SMA200_pct'].median()
        med_dd52w = sdf['drawdown_from_52W_high_pct'].median()
        
        ok_count = sdf['fundamentally_ok'].sum()
        avoid_count = sdf['avoid_fundamental_risk'].sum()
        
        # Determine Activation State
        state = "SECTOR_NORMAL"
        
        if count < 5:
            state = "INSUFFICIENT_DATA"
        elif pct_above_200 < 30 and med_ret20 < -10 and med_dd52w < -25:
            state = "SECTOR_CRASH_BLOCKED"
        elif pct_above_200 < 40 and med_rsi < 40 and med_dist200 < -8 and ok_count >= 2:
            state = "SECTOR_DIP_ACTIVE"
        elif pct_above_50 > 50 and pct_above_200 < 50 and med_ret20 > 0:
            state = "SECTOR_RECOVERY"
        elif (40 <= pct_above_200 <= 55) or (40 <= med_rsi <= 45):
            state = "SECTOR_WATCH"
            
        sector_summary.append({
            "sector": sec,
            "stock_count": count,
            "pct_above_SMA50": round(pct_above_50, 2),
            "pct_above_SMA200": round(pct_above_200, 2),
            "pct_SMA50_above_SMA200": round(pct_sma50_above_200, 2),
            "pct_RSI_below_35": round(pct_rsi_below_35, 2),
            "median_RSI14": round(med_rsi, 2),
            "median_20D_return": round(med_ret20, 2),
            "median_60D_return": round(med_ret60, 2),
            "median_distance_from_SMA200_pct": round(med_dist200, 2),
            "median_drawdown_from_52W_high_pct": round(med_dd52w, 2),
            "fundamentally_ok_count": ok_count,
            "avoid_fundamental_risk_count": avoid_count,
            "activation_state": state
        })
        
    summary_df = pd.DataFrame(sector_summary)
    # Sort by activation state importance
    state_order = {"SECTOR_CRASH_BLOCKED": 1, "SECTOR_DIP_ACTIVE": 2, "SECTOR_RECOVERY": 3, "SECTOR_WATCH": 4, "SECTOR_NORMAL": 5, "INSUFFICIENT_DATA": 6}
    summary_df['state_rank'] = summary_df['activation_state'].map(state_order)
    summary_df = summary_df.sort_values(['state_rank', 'median_distance_from_SMA200_pct']).drop(columns=['state_rank'])
    summary_df.to_csv(ACTIVATION_SUMMARY_CSV, index=False)
    
    # ---------------------------------------------------------
    # Generate Markdown Report
    # ---------------------------------------------------------
    dip_active = summary_df[summary_df['activation_state'] == 'SECTOR_DIP_ACTIVE']
    crash_blocked = summary_df[summary_df['activation_state'] == 'SECTOR_CRASH_BLOCKED']
    recovery = summary_df[summary_df['activation_state'] == 'SECTOR_RECOVERY']
    
    md = [
        f"# Sector Breadth & Activation Diagnostics",
        f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"",
        f"## 1. Purpose",
        f"This report calculates breadth and technical metrics at the sector level to evaluate future Pool B activation logic. It determines whether a specific sector is deeply oversold but safe enough for accumulation.",
        f"",
        f"## 2. Methodology",
        f"- Scanned **{len(stocks_df)}** stocks from the approved universe.",
        f"- Skipped **{len(skipped)}** stocks due to insufficient data.",
        f"- Applied heuristic rules for sector state classification based on moving averages, RSI, drawdown, and fundamental gates.",
        f"",
        f"## 3. Sectors in DIP_ACTIVE",
        f"Sectors that are deeply oversold but have fundamentally OK candidates."
    ]
    
    if not dip_active.empty:
        md.append(dip_active[['sector', 'stock_count', 'median_distance_from_SMA200_pct', 'median_RSI14', 'fundamentally_ok_count']].to_markdown(index=False))
    else:
        md.append("*None.*")
        
    md.extend([
        f"",
        f"## 4. Sectors in CRASH_BLOCKED",
        f"Sectors experiencing severe breakdown and accelerating drawdowns. Pool B entries would be blocked here."
    ])
    
    if not crash_blocked.empty:
        md.append(crash_blocked[['sector', 'stock_count', 'pct_above_SMA200', 'median_drawdown_from_52W_high_pct']].to_markdown(index=False))
    else:
        md.append("*None.*")
        
    md.extend([
        f"",
        f"## 5. Sectors in RECOVERY",
        f"Sectors starting to reclaim their 50-day SMA after a prolonged dip."
    ])
    
    if not recovery.empty:
        md.append(recovery[['sector', 'pct_above_SMA50', 'pct_above_SMA200', 'median_20D_return']].to_markdown(index=False))
    else:
        md.append("*None.*")

    md.extend([
        f"",
        f"## 6. Full Sector State Table",
        summary_df[['sector', 'activation_state', 'stock_count', 'pct_above_SMA200', 'median_RSI14', 'median_distance_from_SMA200_pct']].to_markdown(index=False),
        f"",
        f"## 7. Implications for Pool B",
        f"If Pool B sector activation were live today, the **SECTOR_DIP_ACTIVE** sectors would unlock Tranche 1 (T1) shadow positions for their `FUNDAMENTALLY_OK` constituents.",
        f"",
        f"## 8. Limitations & Disclaimer",
        f"- **Research Only:** This is a diagnostic tool. Do NOT use these states for live trading without verified backtesting.",
        f"- **Heuristic Rules:** The current classification rules are first-pass estimates and will require optimization."
    ])
    
    with open(REPORT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
        
    print(f"Diagnostics complete. Report saved to {REPORT_MD}")

if __name__ == "__main__":
    main()
