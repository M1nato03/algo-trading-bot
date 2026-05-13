"""
fundamental_scorecard.py
───────────────────────────────────
Standalone Fundamental Scorecard MVP for current candidate review.

Important:
This script uses current snapshot fundamentals from yfinance.
It must NOT be used as historical backtest input due to severe lookahead bias.
It is strictly for current candidate review and watchlist quality filtering.
"""

import os
import sys
import argparse
import datetime
import numpy as np
import pandas as pd
import yfinance as yf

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
NIFTY_200_STOCKS = list(dict.fromkeys(NIFTY_200_STOCKS))

# Fields for scorecard
VALUATION_FIELDS = ['trailingPE', 'forwardPE', 'priceToBook', 'enterpriseToRevenue', 'marketCap']
PROFITABILITY_FIELDS = ['profitMargins', 'grossMargins', 'operatingMargins', 'ebitdaMargins']
GROWTH_FIELDS = ['revenueGrowth', 'earningsGrowth']
DEBT_CASH_FIELDS = ['totalCash', 'totalDebt']
OTHER_FIELDS = ['sector', 'industry', 'beta', 'dividendYield']

ALL_FIELDS = VALUATION_FIELDS + PROFITABILITY_FIELDS + GROWTH_FIELDS + DEBT_CASH_FIELDS + OTHER_FIELDS

def safe_float(val):
    try:
        if val is None or pd.isna(val) or str(val).lower() == 'nan':
            return np.nan
        return float(val)
    except:
        return np.nan

def fetch_fundamentals(symbols):
    records = []
    skipped = []
    
    for idx, sym in enumerate(symbols, 1):
        if idx % 10 == 0:
            print(f"[{idx}/{len(symbols)}] Fetching {sym}...", end=" ", flush=True)
            
        ticker_str = f"{sym}.NS"
        try:
            info = yf.Ticker(ticker_str).info
            if not info or 'symbol' not in info:
                skipped.append({'ticker': sym, 'reason': 'Empty info dict'})
                if idx % 10 == 0: print("FAIL")
                continue
                
            row = {'ticker': sym, 'company_name': info.get('longName', 'Unknown')}
            available = 0
            
            for f in ALL_FIELDS:
                val = info.get(f)
                if f in ['sector', 'industry']:
                    row[f] = str(val) if val else 'Unknown'
                    if val: available += 1
                else:
                    v = safe_float(val)
                    row[f] = v
                    if not np.isnan(v):
                        available += 1
                        
            # Derived field
            cash = row.get('totalCash', np.nan)
            debt = row.get('totalDebt', np.nan)
            if not np.isnan(cash) and cash > 0 and not np.isnan(debt):
                row['debt_to_cash_ratio'] = debt / cash
            else:
                row['debt_to_cash_ratio'] = np.nan
                
            row['field_available_count'] = available
            row['field_missing_count'] = len(ALL_FIELDS) - available
            
            if row['field_missing_count'] <= 3:
                row['data_quality_bucket'] = 'GOOD'
            elif row['field_missing_count'] <= 7:
                row['data_quality_bucket'] = 'PARTIAL'
            else:
                row['data_quality_bucket'] = 'POOR'
                
            records.append(row)
            if idx % 10 == 0: print("OK")
            
        except Exception as e:
            if idx % 10 == 0: print(f"ERROR: {e}")
            skipped.append({'ticker': sym, 'reason': str(e)})
            
    return pd.DataFrame(records), pd.DataFrame(skipped)

def calc_percentile_score(series, higher_is_better=True):
    # Convert series to percentile 0-100 score
    s = pd.to_numeric(series, errors='coerce')
    if s.dropna().empty:
        return pd.Series(np.nan, index=series.index)
    
    # Clip extreme outliers for better distribution
    lower, upper = s.quantile(0.05), s.quantile(0.95)
    s_clipped = s.clip(lower, upper)
    
    rank = s_clipped.rank(pct=True) * 100
    if not higher_is_better:
        rank = 100 - rank
        
    return rank

def calculate_scores(df):
    if df.empty:
        return df
        
    df_scores = df.copy()
    
    # 1. Profitability (Higher is better)
    p_scores = pd.DataFrame(index=df.index)
    for f in PROFITABILITY_FIELDS:
        p_scores[f] = calc_percentile_score(df[f], higher_is_better=True)
    df_scores['score_profitability'] = p_scores.mean(axis=1, skipna=True)
    
    # 2. Growth (Higher is better)
    g_scores = pd.DataFrame(index=df.index)
    for f in GROWTH_FIELDS:
        g_scores[f] = calc_percentile_score(df[f], higher_is_better=True)
    df_scores['score_growth'] = g_scores.mean(axis=1, skipna=True)
    
    # 3. Valuation (Lower is better, handle negatives)
    v_scores = pd.DataFrame(index=df.index)
    for f in ['trailingPE', 'forwardPE', 'priceToBook', 'enterpriseToRevenue']:
        # If PE is negative, it's bad, so we treat it specially later. 
        # For percentile, only rank positive values.
        pos_mask = df[f] > 0
        s_pos = df.loc[pos_mask, f]
        v_scores.loc[pos_mask, f] = calc_percentile_score(s_pos, higher_is_better=False)
        v_scores.loc[~pos_mask, f] = 0 # Penalty score for negative/missing
        
    df_scores['score_valuation'] = v_scores.mean(axis=1, skipna=True)
    
    # 4. Balance Sheet
    # Lower debt to cash is better. Higher cash relative to debt.
    b_scores = pd.DataFrame(index=df.index)
    b_scores['d2c'] = calc_percentile_score(df['debt_to_cash_ratio'], higher_is_better=False)
    
    # Fill missing D2C with neutral 50 if they have no debt and no cash data, 
    # but if they just have no debt, D2C is 0 -> Good.
    mask_no_debt = (df['totalDebt'] == 0) | df['totalDebt'].isna()
    b_scores.loc[mask_no_debt, 'd2c'] = 80 # Safe assumption for no debt
    
    df_scores['score_balancesheet'] = b_scores.mean(axis=1, skipna=True)
    
    # Fill NaNs with 50 (neutral) for component scores before combining
    df_scores['score_profitability'] = df_scores['score_profitability'].fillna(50)
    df_scores['score_growth'] = df_scores['score_growth'].fillna(50)
    df_scores['score_valuation'] = df_scores['score_valuation'].fillna(50)
    df_scores['score_balancesheet'] = df_scores['score_balancesheet'].fillna(50)
    
    # Combine
    df_scores['base_score'] = (
        0.30 * df_scores['score_profitability'] +
        0.25 * df_scores['score_growth'] +
        0.25 * df_scores['score_valuation'] +
        0.20 * df_scores['score_balancesheet']
    )
    
    # 5. Risk Penalties
    df_scores['penalty'] = 0
    df_scores['key_risks'] = ""
    df_scores['key_strengths'] = ""
    
    pe_90th = df['trailingPE'].quantile(0.90) if not df['trailingPE'].dropna().empty else 100
    
    for idx, row in df_scores.iterrows():
        penalties = []
        strengths = []
        p_val = 0
        
        # Negative growth
        if row.get('earningsGrowth', 0) < 0:
            p_val += 10
            penalties.append("Neg Earnings Growth")
        elif row.get('earningsGrowth', 0) > 0.2:
            strengths.append("High Earnings Growth")
            
        if row.get('revenueGrowth', 0) < 0:
            p_val += 5
            penalties.append("Neg Rev Growth")
            
        # PE Issues
        tpe = row.get('trailingPE')
        if pd.isna(tpe) or tpe < 0:
            p_val += 10
            penalties.append("Neg/Missing PE")
        elif tpe > pe_90th:
            p_val += 10
            penalties.append(f"High PE (> {pe_90th:.1f})")
        elif tpe > 0 and tpe < 25:
            strengths.append("Reasonable Valuation")
            
        # Beta
        beta = row.get('beta')
        if pd.notna(beta) and beta > 1.5:
            p_val += 5
            penalties.append("High Beta (> 1.5)")
            
        # Debt
        d2c = row.get('debt_to_cash_ratio')
        if pd.notna(d2c) and d2c > 5.0:
            p_val += 15
            penalties.append("High Debt/Cash")
        elif pd.notna(d2c) and d2c < 1.0:
            strengths.append("Strong Cash Position")
            
        # Missing fields
        if row.get('field_missing_count', 0) > 5:
            p_val += 10
            penalties.append("Sparse Data")
            
        # Profitability Strengths
        if row.get('profitMargins', 0) > 0.15:
            strengths.append("High Profit Margin")
            
        df_scores.at[idx, 'penalty'] = p_val
        df_scores.at[idx, 'key_risks'] = "; ".join(penalties) if penalties else "None"
        df_scores.at[idx, 'key_strengths'] = "; ".join(strengths) if strengths else "None"
        
    df_scores['final_fundamental_score'] = (df_scores['base_score'] - df_scores['penalty']).clip(0, 100)
    
    # 6. Grades
    def assign_grade(row):
        if row['data_quality_bucket'] == 'POOR':
            return 'DATA_POOR'
        score = row['final_fundamental_score']
        if score >= 75: return 'A'
        if score >= 60: return 'B'
        if score >= 45: return 'C'
        return 'D'
        
    df_scores['grade'] = df_scores.apply(assign_grade, axis=1)
    
    return df_scores

def run_scorecard(max_symbols: int):
    print("=" * 80)
    print(" 📊 Fundamental Scorecard MVP (Research Only)")
    print("=" * 80)
    print("Warning: This uses current snapshot fundamentals only and must NOT be used as historical backtest input.")
    print("-" * 80)
    
    symbols_to_test = NIFTY_200_STOCKS[:max_symbols]
    print(f"Scanning {len(symbols_to_test)} symbols...")
    
    df_raw, df_skipped = fetch_fundamentals(symbols_to_test)
    
    out_dir = os.path.join("reports", "fundamental_scorecard")
    os.makedirs(out_dir, exist_ok=True)
    
    if not df_skipped.empty:
        df_skipped.to_csv(os.path.join(out_dir, "skipped_symbols.csv"), index=False)
        
    if df_raw.empty:
        print("No valid data fetched. Exiting.")
        return
        
    print("Calculating scores...")
    df_scores = calculate_scores(df_raw)
    
    # Save main scorecard
    df_scores.to_csv(os.path.join(out_dir, "fundamental_scorecard.csv"), index=False)
    
    # Process breakout candidates if file exists
    breakout_csv = os.path.join("reports", "breakout_shadow_tracking", "breakout_trade_plans.csv")
    df_breakout_scores = pd.DataFrame()
    mcx_note = ""
    
    if os.path.exists(breakout_csv):
        print("Evaluating breakout candidates...")
        df_bo = pd.read_csv(breakout_csv)
        if not df_bo.empty and 'ticker' in df_bo.columns:
            bo_tickers = df_bo['ticker'].unique()
            # Find the intersection
            df_bo_scores = df_scores[df_scores['ticker'].isin(bo_tickers)].copy()
            
            # Merge some breakout fields
            df_bo_scores = df_bo_scores.merge(df_bo[['ticker', 'breakout_status', 'action']], on='ticker', how='left')
            df_bo_scores.rename(columns={'action': 'breakout_action'}, inplace=True)
            
            # Add recommendation
            def rec_logic(row):
                if row['grade'] == 'DATA_POOR':
                    return 'DATA_INSUFFICIENT'
                if row['grade'] in ['A', 'B']:
                    return 'FUNDAMENTALLY_OK'
                if row['grade'] == 'C':
                    return 'WATCH_WITH_CAUTION'
                return 'AVOID_FUNDAMENTAL_RISK'
                
            if not df_bo_scores.empty:
                df_bo_scores['recommendation'] = df_bo_scores.apply(rec_logic, axis=1)
                
                out_cols = ['ticker', 'breakout_status', 'breakout_action', 'final_fundamental_score', 
                            'grade', 'key_strengths', 'key_risks', 'recommendation']
                df_breakout_out = df_bo_scores[out_cols]
                df_breakout_out.to_csv(os.path.join(out_dir, "fundamental_scorecard_breakout_candidates.csv"), index=False)
                df_breakout_scores = df_breakout_out
                
                # MCX Note
                if 'MCX' in df_breakout_out['ticker'].values:
                    mcx_row = df_breakout_out[df_breakout_out['ticker'] == 'MCX'].iloc[0]
                    mcx_note = f"""### MCX Candidate Review
- **Final Fundamental Score:** {mcx_row['final_fundamental_score']:.1f}
- **Grade:** {mcx_row['grade']}
- **Key Strengths:** {mcx_row['key_strengths']}
- **Key Risks:** {mcx_row['key_risks']}
- **Recommendation:** **{mcx_row['recommendation']}**

*Conclusion:* Based on the {mcx_row['grade']} grade, fundamentals {'support' if mcx_row['grade'] in ['A','B'] else 'do not strongly support'} keeping it on the active watchlist.
"""

    # Generate Markdown Report
    print("Generating report...")
    df_sorted = df_scores.sort_values('final_fundamental_score', ascending=False)
    
    top_20 = df_sorted.head(20)[['ticker', 'company_name', 'sector', 'final_fundamental_score', 'grade', 'key_risks']]
    bottom_20 = df_sorted.tail(20)[['ticker', 'company_name', 'sector', 'final_fundamental_score', 'grade', 'key_risks']]
    
    sector_dist = ""
    if 'sector' in df_scores.columns:
        s_dist = df_scores['sector'].value_counts().to_frame('count').reset_index()
        sector_dist = s_dist.to_markdown(index=False)
        
    bo_section = ""
    if not df_breakout_scores.empty:
        bo_section = "### Current Breakout Candidates\n"
        bo_section += df_breakout_scores.to_markdown(index=False) + "\n\n"
        bo_section += mcx_note
    else:
        bo_section = "_No breakout candidates found or cross-referenced today._\n"
        
    md = f"""# Fundamental Scorecard Report
**Generated on:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

> [!WARNING]
> **SNAPSHOT DATA ONLY:** This scorecard uses **current snapshot fundamentals** from yfinance. It must **NOT** be used as historical backtest input due to lookahead bias.
> It is designed exclusively for evaluating current candidates or managing watchlists.

## 1. Methodology
The MVP scorecard evaluates stocks on a 0-100 scale using four pillars:
- **Profitability (30%)**: Profit, Operating, Gross, and EBITDA margins.
- **Growth (25%)**: Revenue and Earnings growth.
- **Valuation (25%)**: Forward/Trailing P/E, P/B, EV/Rev. Lower valid multiples score higher.
- **Balance Sheet (20%)**: Cash to Debt ratios.

**Risk Penalties** are applied for negative growth, missing/negative P/E, excessive debt, or high beta. 
Final grades are assigned: A (>=75), B (60-74), C (45-59), D (<45), or DATA_POOR.

## 2. Universe Coverage
- **Symbols Scanned:** {len(symbols_to_test)}
- **Symbols Scored:** {len(df_scores)}
- **Skipped Symbols:** {len(df_skipped)}

## 3. Breakout Candidate Review
{bo_section}

## 4. Top 20 Fundamental Scores
{top_20.to_markdown(index=False)}

## 5. Bottom 20 Fundamental Scores
{bottom_20.to_markdown(index=False)}

## 6. Sector Distribution
{sector_dist}

## 7. Limitations & Recommendations
**Limitations:**
- Heavily reliant on yfinance data completeness. Missing data results in neutralized pillar scores and potential risk penalties.
- Cross-sector evaluation means inherently low-margin sectors (like Retail) may score lower than high-margin sectors (like Software) on profitability unless adjusted natively.

**Recommendation:**
**The scorecard is ready for current-candidate filtering MVP.** Breakout candidates triggering a "READY_IF_TRIGGERED" signal can now be cross-referenced here. If the recommendation is `AVOID_FUNDAMENTAL_RISK`, the shadow trade can be vetoed to improve overall system quality.
"""
    report_path = os.path.join(out_dir, "fundamental_scorecard_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md)
        
    print("\n✅ Fundamental Scorecard MVP Complete")
    print(f"Scored {len(df_scores)} symbols.")
    print(f"Reports saved to {out_dir}/")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fundamental Scorecard MVP")
    parser.add_argument("--max-symbols", type=int, default=50, help="Max symbols to score")
    args = parser.parse_args()
    run_scorecard(args.max_symbols)
