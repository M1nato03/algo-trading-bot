"""
fundamental_data_audit.py
───────────────────────────────────
Research-only script to audit the availability and reliability of fundamental 
data points via yfinance for the current NIFTY 200 universe.

Important:
Fundamentals from yfinance are current snapshot data, NOT point-in-time historical.
They must NOT be used in historical backtests to avoid lookahead bias.
They are suitable only for current candidate review and watchlist quality filtering.
"""

import os
import sys
import argparse
import datetime
import pandas as pd
import yfinance as yf

sys.stdout.reconfigure(encoding='utf-8')

# Reuse the NIFTY 200 safe universe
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
NIFTY_200_STOCKS = list(dict.fromkeys(NIFTY_200_STOCKS))

FIELDS_TO_AUDIT = [
    # Valuation
    'trailingPE', 'forwardPE', 'priceToBook', 'enterpriseToRevenue', 'enterpriseToEbitda', 'marketCap',
    # Profitability
    'returnOnEquity', 'returnOnAssets', 'profitMargins', 'operatingMargins', 'grossMargins', 'ebitdaMargins',
    # Growth
    'revenueGrowth', 'earningsGrowth',
    # Debt / survivability
    'debtToEquity', 'totalDebt', 'totalCash', 'currentRatio', 'quickRatio',
    # Dividend / shareholder
    'dividendYield', 'payoutRatio',
    # Other
    'beta', 'sector', 'industry', 'fullTimeEmployees'
]

def run_audit(max_symbols: int):
    print("=" * 80)
    print(" 🔎 Fundamental Data Availability Audit (Research Only)")
    print("=" * 80)
    
    symbols_to_test = NIFTY_200_STOCKS[:max_symbols]
    print(f"Scanning {len(symbols_to_test)} symbols via yfinance...")
    
    records = []
    skipped = []
    
    total_fields = len(FIELDS_TO_AUDIT)
    
    for idx, sym in enumerate(symbols_to_test, 1):
        print(f"[{idx}/{len(symbols_to_test)}] Fetching {sym}...", end=" ", flush=True)
        ticker_str = f"{sym}.NS"
        try:
            info = yf.Ticker(ticker_str).info
            if not info or 'symbol' not in info:
                # Basic check if data came back empty
                print("FAIL (No info)")
                skipped.append({'ticker': sym, 'reason': 'Empty info dict'})
                continue
            
            row = {'ticker': sym, 'company_name': info.get('longName', 'Unknown')}
            available = 0
            
            for f in FIELDS_TO_AUDIT:
                val = info.get(f)
                row[f] = val
                # Check if it's genuinely missing or just 0
                if val is not None and val != "None" and val != "":
                    available += 1
                    
            row['field_available_count'] = available
            row['field_missing_count'] = total_fields - available
            
            # Bucket
            missing = row['field_missing_count']
            if missing <= 5:
                row['data_quality_bucket'] = 'GOOD'
            elif missing <= 12:
                row['data_quality_bucket'] = 'PARTIAL'
            else:
                row['data_quality_bucket'] = 'POOR'
                
            records.append(row)
            print(f"OK ({available}/{total_fields})")
            
        except Exception as e:
            print(f"ERROR: {e}")
            skipped.append({'ticker': sym, 'reason': str(e)})

    df = pd.DataFrame(records)
    
    out_dir = os.path.join("reports", "fundamental_scorecard")
    os.makedirs(out_dir, exist_ok=True)
    
    # 1. Main availability dump
    if not df.empty:
        df.to_csv(os.path.join(out_dir, "fundamental_data_availability.csv"), index=False)
    
    # 2. Skipped symbols
    df_skipped = pd.DataFrame(skipped)
    if not df_skipped.empty:
        df_skipped.to_csv(os.path.join(out_dir, "skipped_symbols.csv"), index=False)
    else:
        pd.DataFrame(columns=['ticker', 'reason']).to_csv(os.path.join(out_dir, "skipped_symbols.csv"), index=False)
        
    if df.empty:
        print("No successful data fetches. Exiting early.")
        return

    # 3. Summary statistics per field
    summary_data = []
    num_scanned = len(df)
    
    for f in FIELDS_TO_AUDIT:
        # Count non-nulls
        valid_count = df[f].notna().sum()
        pct = (valid_count / num_scanned) * 100.0
        summary_data.append({
            'field': f,
            'available_count': valid_count,
            'missing_count': num_scanned - valid_count,
            'coverage_pct': round(pct, 2)
        })
        
    df_summary = pd.DataFrame(summary_data)
    # Sort by coverage descending
    df_summary = df_summary.sort_values(by='coverage_pct', ascending=False)
    df_summary.to_csv(os.path.join(out_dir, "fundamental_data_audit_summary.csv"), index=False)
    
    best_fields = df_summary[df_summary['coverage_pct'] >= 90]['field'].tolist()
    sparse_fields = df_summary[df_summary['coverage_pct'] < 50]['field'].tolist()
    
    # 4. Generate Markdown Report
    report_path = os.path.join(out_dir, "fundamental_data_audit_report.md")
    
    md = f"""# Fundamental Data Availability Audit
**Generated on:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

> [!WARNING]
> **SNAPSHOT DATA ONLY:** The fundamentals fetched from yfinance represent the **current snapshot** only. They are NOT point-in-time historical data. They must NEVER be used in historical backtesting engines as this will introduce severe lookahead bias.
> 
> Use these fields **only** for current candidate review or live watchlist quality filtering.

## 1. Scan Overview
- **Symbols Attempted:** {len(symbols_to_test)}
- **Symbols Successfully Scanned:** {num_scanned}
- **Symbols Skipped:** {len(skipped)}

## 2. Field Coverage Summary
The following table shows the percentage of symbols that have a non-null value for each fundamental field:

"""
    md += df_summary.to_markdown(index=False)
    md += "\n\n"
    
    md += f"""## 3. Data Quality Insights

### Best Available Fields (>= 90% Coverage)
{', '.join(best_fields) if best_fields else 'None'}

### Too Sparse to Use Reliably (< 50% Coverage)
{', '.join(sparse_fields) if sparse_fields else 'None'}

## 4. Recommendations
1. **MVP Scorecard Inclusion:** Fields listed in the "Best Available" category can be safely used to construct a basic quality or valuation scorecard.
2. **Delayed Features:** Avoid using the highly sparse fields, as they will cause too many missing-data drops or require excessive imputation.
3. **yfinance Suitability:** For an MVP, `yfinance` provides sufficient coverage for basic valuation (`marketCap`, `trailingPE`, `priceToBook`) and categorical tagging (`sector`, `industry`), but deeper operational metrics may be inconsistent depending on the specific Indian stock.
"""

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md)

    print(f"\n✅ Audit Complete")
    print(f"Scanned: {num_scanned} | Skipped: {len(skipped)}")
    print(f"Reports saved to {out_dir}/")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fundamental Data Availability Audit")
    parser.add_argument("--max-symbols", type=int, default=50, help="Max symbols from NIFTY 200 universe")
    args = parser.parse_args()
    run_audit(args.max_symbols)
