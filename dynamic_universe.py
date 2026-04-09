import datetime
import yfinance as yf
import pandas as pd

NIFTY_100_BASE = [
    'RELIANCE', 'TCS', 'HDFCBANK', 'BHARTIARTL', 'ICICIBANK', 'INFY',
    'SBIN', 'HINDUNILVR', 'ITC', 'LT', 'KOTAKBANK', 'AXISBANK', 'MARUTI',
    'NTPC', 'ONGC', 'POWERGRID', 'ULTRACEMCO', 'BAJFINANCE', 'WIPRO',
    'HCLTECH', 'SUNPHARMA', 'TATAMOTORS', 'TATASTEEL', 'ADANIENT',
    'JSWSTEEL', 'HINDALCO', 'COALINDIA', 'DRREDDY', 'CIPLA', 'DIVISLAB',
    'BAJAJFINSV', 'TITAN', 'ASIANPAINT', 'NESTLEIND', 'BRITANNIA',
    'HEROMOTOCO', 'EICHERMOT', 'GRASIM', 'TECHM', 'LTIM', 'M&M',
    'INDUSINDBK', 'TRENT', 'BEL', 'PIDILITIND', 'HAVELLS', 'DABUR',
    'MARICO', 'GODREJCP', 'MUTHOOTFIN', 'CHOLAFIN', 'SBILIFE',
    'HDFCLIFE', 'ICICIGI', 'SHRIRAMFIN', 'BAJAJ-AUTO',
    'TATACONSUM', 'APOLLOHOSP', 'FORTIS', 'MAXHEALTH', 'LICI',
    'ADANIPORTS', 'ADANIGREEN', 'ADANIPOWER', 'ATGL', 'AWL',
    'HAL', 'BHEL', 'CONCOR', 'IRCTC', 'IRFC', 'PFC', 'REC',
    'ZOMATO', 'PAYTM', 'FSNCRECA', 'POLICYBZR', 'DMART', 'TATAELXSI',
    'PERSISTENT', 'COFORGE', 'MPHASIS', 'KPITTECH'
]
# Cleaned up duplicates from prompt (like ICICIlombard and ICICIGI) and mapped NYKAA to FSNCRECA

MANUAL_EXCLUDE = ['PAYTM', 'ZOMATO', 'NYKAA', 'POLICYBZR']

def build_fast_universe():
    global NIFTY_100_BASE
    exclusion_mapped = [sym if sym != 'NYKAA' else 'FSNCRECA' for sym in MANUAL_EXCLUDE]
    NIFTY_100_BASE = [sym for sym in NIFTY_100_BASE if sym not in exclusion_mapped]
    
    print(f"STEP 1 — Fetching 1-year data for NIFTY 100 curated base...")
    
    # Append .NS for Yahoo Finance
    tickers: list[str] = [str(sym) + '.NS' for sym in NIFTY_100_BASE]
    
    count_failed_liquidity: int = 0
    count_failed_momentum: int = 0
    count_data_errors: int = 0
    
    results: list[dict[str, float | str]] = []
    passing_momentum: list[str] = []

    print(f"Downloading {len(tickers)} stocks via yfinance...")
    # Bulk download is incredibly fast for 1 year data
    data = yf.download(tickers, period='1y', progress=False)

    total_calendar_days = 252 # ~1 year of trading days
    
    for sym in NIFTY_100_BASE:
        sym_ns = str(sym) + '.NS'
        try:
            if isinstance(data.columns, pd.MultiIndex):
                # Check if ticker actually exists in the downloaded multi-index
                if sym_ns not in data.columns.get_level_values(1):
                    count_data_errors += 1
                    continue
                # multi-level columns if multiple tickers
                df = data.xs(sym_ns, level=1, axis=1).dropna(how='all')
            else:
                # single ticker fallback
                df = data.dropna(how='all')
                
            if df.empty or len(df) < 50:
                count_data_errors += 1
                continue
                
            # Filter 1: Liquidity (traded on > 80% of days over the whole year to be safe)
            traded_days = len(df)
            if traded_days < (total_calendar_days * 0.8):
                count_failed_liquidity += 1
                continue
                
            # Filter 2: Average daily value > 5 Crore
            # Ensure 'Close' and 'Volume' are present correctly
            if 'Close' not in df.columns or 'Volume' not in df.columns:
                count_data_errors += 1
                continue
                
            close_col = df['Close']
            vol_col = df['Volume']
            daily_values = close_col * vol_col
            avg_daily_value = daily_values.mean()
            
            if avg_daily_value <= 50000000:
                count_failed_liquidity += 1
                continue
                
            # Filter 3: Momentum (Positive 12-month return)
            oldest_close = close_col.iloc[0]
            newest_close = close_col.iloc[-1]
            
            if oldest_close <= 0:
                count_data_errors += 1
                continue
                
            ret_12m = (newest_close / oldest_close) - 1.0
            
            if ret_12m <= 0:
                count_failed_momentum += 1
                continue
                
            passing_momentum.append(sym)
            
            results.append({
                'Symbol': sym,
                '12M_Return': ret_12m * 100,
                'Avg_Daily_Val_Cr': float(avg_daily_value) / 10000000.0,
                'Current_Price': float(newest_close)
            })
            
        except Exception as e:
            count_data_errors += 1
            pass
            
    print(f"\\n--- DATA VALIDATION SUMMARY ---")
    print(f"Total fetched from NIFTY 100: {len(NIFTY_100_BASE)}")
    print(f"Failed liquidity filter: {count_failed_liquidity}")
    print(f"Failed momentum filter: {count_failed_momentum}")
    print(f"Data errors caught: {count_data_errors}")
    print(f"FINAL UNIVERSE SIZE: {len(passing_momentum)}\n")
    
    if not results:
        print("Zero stocks passed the filters! Check API or filtering logic.")
        return
        
    final_df = pd.DataFrame(results)
    final_df = final_df.sort_values(by='12M_Return', ascending=False).reset_index(drop=True)
    final_df['Rank'] = final_df.index + 1
    
    output_lines = []
    output_lines.append(f"=== FAST NIFTY 100 MOMENTUM UNIVERSE ===")
    output_lines.append(f"Generated on: {datetime.date.today().isoformat()}\n")
    output_lines.append(f"{'Rank':<4} | {'Symbol':15} | {'12M Return':10} | {'Avg Daily Value (Cr)'}")
    output_lines.append("-" * 65)
    
    for idx, row in final_df.iterrows():
        output_lines.append(f"{row['Rank']:<4} | {row['Symbol']:15} | {row['12M_Return']:>9.2f}% | ₹{row['Avg_Daily_Val_Cr']:,.2f}")
        
    output_lines.append("-" * 65)
    output_lines.append(f"Universe last updated: {datetime.date.today().isoformat()}")
    output_lines.append(f"Total stocks in universe: {len(final_df)}")
    
    final_text = "\n".join(output_lines)
    print(final_text)
    
    with open('universe_output.txt', 'w', encoding='utf-8') as f:
        f.write(final_text)
        
    symbols_list = final_df['Symbol'].tolist()
    py_content = f"# Generated on {datetime.date.today().isoformat()}\n\n"
    py_content += "DYNAMIC_UNIVERSE = [\n"
    for sym in symbols_list:
        py_content += f"    '{sym}',\n"
    py_content += "]\n"
    
    with open('universe.py', 'w', encoding='utf-8') as f:
        f.write(py_content)

if __name__ == '__main__':
    build_fast_universe()
