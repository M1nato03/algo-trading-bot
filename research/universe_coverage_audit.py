import os
import json
import logging
import argparse
from datetime import datetime, timedelta
import pandas as pd
import yfinance as yf

# Configure logging
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/universe_coverage_audit.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("UniverseAudit")

OUTPUT_DIR = "reports/universe_audit"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Tiers
TIER_A = "A"
TIER_B = "B"
TIER_C = "C"
TIER_D = "D"

def get_canonical_symbol(ticker):
    if not ticker:
        return ""
    s = str(ticker).strip().upper()
    s = s.replace(".NS", "").replace(".BO", "")
    return s

def get_yf_ticker(symbol):
    s = get_canonical_symbol(symbol)
    if not s:
        return ""
    return f"{s}.NS"

# Hardcoded thematic candidates
THEMATIC_CANDIDATES = [
    {"symbol": "HAL", "theme": "defence"},
    {"symbol": "GRSE", "theme": "defence"},
    {"symbol": "COCHINSHIP", "theme": "defence"},
    {"symbol": "MTARTECH", "theme": "defence"},
    {"symbol": "BDL", "theme": "defence"},
    {"symbol": "ASTRAZEN", "theme": "defence"},
    
    {"symbol": "IRFC", "theme": "railways"},
    {"symbol": "RVNL", "theme": "railways"},
    {"symbol": "RAILTEL", "theme": "railways"},
    {"symbol": "CONCOR", "theme": "railways"},
    {"symbol": "TITAGARH", "theme": "railways"},
    
    {"symbol": "KAYNES", "theme": "EMS"},
    {"symbol": "SYRMA", "theme": "EMS"},
    {"symbol": "AMBER", "theme": "EMS"},
    {"symbol": "PGEL", "theme": "EMS"},
    {"symbol": "AVALON", "theme": "EMS"},
    
    {"symbol": "SJVN", "theme": "renewable_energy"},
    {"symbol": "CESC", "theme": "renewable_energy"},
    {"symbol": "TORNTPOWER", "theme": "renewable_energy"},
    {"symbol": "JSWENERGY", "theme": "renewable_energy"},
    {"symbol": "GREENPANEL", "theme": "renewable_energy"},
    
    {"symbol": "SIEMENS", "theme": "capital_goods"},
    {"symbol": "ABB", "theme": "capital_goods"},
    {"symbol": "THERMAX", "theme": "capital_goods"},
    {"symbol": "CUMMINSIND", "theme": "capital_goods"},
    {"symbol": "BHEL", "theme": "capital_goods"},
    
    {"symbol": "OLECTRA", "theme": "EV_supply_chain"},
    {"symbol": "SONACOMS", "theme": "EV_supply_chain"},
    {"symbol": "MINDAIND", "theme": "EV_supply_chain"},
    {"symbol": "SUPRAJIT", "theme": "EV_supply_chain"},
    
    {"symbol": "NXTDIGITAL", "theme": "data_centres"},
    {"symbol": "CDSL", "theme": "exchanges_platform_financials"},
    {"symbol": "CAMS", "theme": "exchanges_platform_financials"},
]

def load_sources():
    approved = set()
    try:
        if os.path.exists("approved_universe.json"):
            with open("approved_universe.json", "r") as f:
                app_data = json.load(f)
                symbols = []
                if isinstance(app_data, list):
                    symbols = app_data
                elif isinstance(app_data, dict):
                    symbols = list(app_data.get('symbols', app_data.get('approved', app_data.keys())))
                for s in symbols:
                    approved.add(get_canonical_symbol(s))
    except Exception as e:
        logger.warning(f"Could not load approved universe: {e}")

    research = set()
    fund_df = pd.DataFrame()
    try:
        if os.path.exists("reports/fundamental_scorecard/fundamental_scorecard_v2.csv"):
            fund_df = pd.read_csv("reports/fundamental_scorecard/fundamental_scorecard_v2.csv")
            if 'ticker' in fund_df.columns:
                for s in fund_df['ticker'].tolist():
                    research.add(get_canonical_symbol(s))
    except Exception as e:
        logger.warning(f"Could not load research universe: {e}")
        
    val_df = pd.DataFrame()
    try:
        if os.path.exists("reports/valuation_model/valuation_reverse_dcf_snapshot.csv"):
            val_df = pd.read_csv("reports/valuation_model/valuation_reverse_dcf_snapshot.csv")
    except Exception as e:
        pass
        
    guard_df = pd.DataFrame()
    try:
        if os.path.exists("reports/data_integrity/corporate_action_data_guard_snapshot.csv"):
            guard_df = pd.read_csv("reports/data_integrity/corporate_action_data_guard_snapshot.csv")
    except Exception as e:
        pass

    return approved, research, fund_df, val_df, guard_df

def evaluate_symbol(symbol, theme, approved_set, research_set, fund_df, val_df, guard_df):
    yf_ticker = get_yf_ticker(symbol)
    res = {
        "symbol": symbol,
        "yf_symbol": yf_ticker,
        "company_name": "Unknown",
        "sector": "Unknown",
        "industry": "Unknown",
        "theme": theme,
        "market_cap": 0,
        "avg_volume_20d": 0,
        "avg_traded_value_20d": 0.0,
        "data_history_years": 0.0,
        "latest_close": 0.0,
        "corporate_action_guard_state": "",
        "fundamental_grade": "",
        "valuation_classification": "",
        "currently_in_approved_universe": "yes" if symbol in approved_set else "no",
        "currently_in_research_universe": "yes" if symbol in research_set else "no",
        "suggested_tier": "",
        "eligibility_status": "",
        "exclusion_reason": "",
        "manual_review_status": "PENDING" if symbol not in approved_set else "APPROVED",
        "notes": ""
    }
    
    # Metadata from existing files
    if not guard_df.empty and 'ticker' in guard_df.columns:
        # Match using yf_symbol for guard
        g_row = guard_df[guard_df['ticker'] == yf_ticker]
        if not g_row.empty:
            res['corporate_action_guard_state'] = g_row.iloc[0].get('guard_state', '')
            res['company_name'] = g_row.iloc[0].get('company_name', 'Unknown')
            res['sector'] = g_row.iloc[0].get('sector', 'Unknown')
            res['industry'] = g_row.iloc[0].get('industry', 'Unknown')
            
    if not fund_df.empty and 'ticker' in fund_df.columns:
        f_row = fund_df[fund_df['ticker'] == yf_ticker]
        if f_row.empty:
            f_row = fund_df[fund_df['ticker'] == symbol]
        if not f_row.empty:
            res['fundamental_grade'] = f_row.iloc[0].get('grade', '')
            
    if not val_df.empty and 'ticker' in val_df.columns:
        v_row = val_df[val_df['ticker'] == yf_ticker]
        if v_row.empty:
            v_row = val_df[val_df['ticker'] == symbol]
        if not v_row.empty:
            res['valuation_classification'] = v_row.iloc[0].get('valuation_classification', '')

    try:
        ytick = yf.Ticker(yf_ticker)
        info = ytick.info
        
        if res['company_name'] == 'Unknown':
            res['company_name'] = info.get('shortName', 'Unknown')
        if res['sector'] == 'Unknown':
            res['sector'] = info.get('sector', 'Unknown')
        if res['industry'] == 'Unknown':
            res['industry'] = info.get('industry', 'Unknown')
            
        mcap = info.get('marketCap', 0)
        res['market_cap'] = float(mcap) / 10000000.0 if mcap else 0 # in Crores
        
        hist = ytick.history(period="3y")
        if hist.empty or len(hist) < 50:
            res['suggested_tier'] = TIER_D
            res['exclusion_reason'] = "tier_d_missing_data"
            res['notes'] = "Insufficient or empty history."
            return res
            
        res['data_history_years'] = round(len(hist) / 252, 2)
        res['latest_close'] = round(float(hist['Close'].iloc[-1]), 2)
        
        recent_20 = hist.tail(20)
        avg_vol = recent_20['Volume'].mean()
        res['avg_volume_20d'] = int(avg_vol)
        avg_val = (recent_20['Close'] * recent_20['Volume']).mean()
        res['avg_traded_value_20d'] = float(avg_val) / 10000000.0 # Crores
        
        # Tier Assignment Logic
        val_cr = res['avg_traded_value_20d']
        hist_yrs = res['data_history_years']
        mcap_cr = res['market_cap']
        guard = res['corporate_action_guard_state']
        
        # Tier D logic (Unsafe)
        if guard in ['BLOCK_NEW_ENTRIES', 'BAD_OHLC']:
            res['suggested_tier'] = TIER_D
            res['exclusion_reason'] = "tier_d_data_guard_block"
        elif val_cr < 5.0:
            res['suggested_tier'] = TIER_D
            res['exclusion_reason'] = "tier_d_low_liquidity"
        elif hist_yrs < 0.5:
            res['suggested_tier'] = TIER_D
            res['exclusion_reason'] = "tier_d_insufficient_history"
        elif res['latest_close'] <= 0:
            res['suggested_tier'] = TIER_D
            res['exclusion_reason'] = "tier_d_missing_data"
            
        # Tier A logic (Core)
        # Using 2.8 yrs as threshold for 3-year calendar period (to account for holidays)
        elif (res['currently_in_approved_universe'] == 'yes' or res['currently_in_research_universe'] == 'yes') and \
             val_cr >= 50.0 and hist_yrs >= 2.8 and guard == 'DATA_OK':
            res['suggested_tier'] = TIER_A
            res['exclusion_reason'] = "tier_a_core_liquid"
            
        # Tier B logic (Eligible)
        # Using 1.8 yrs as threshold for 2-year calendar period
        elif val_cr >= 15.0 and hist_yrs >= 1.8 and \
             guard in ['DATA_OK', 'CORPORATE_ACTION_RECENT', 'WATCH', ''] and \
             res['sector'] != 'Unknown':
            res['suggested_tier'] = TIER_B
            res['exclusion_reason'] = "tier_b_liquid_research_candidate"
            
        # Tier C logic (Watchlist)
        elif hist_yrs >= 0.5:
            res['suggested_tier'] = TIER_C
            if hist_yrs < 2.0:
                res['exclusion_reason'] = "tier_c_short_history"
            elif guard == 'WATCH' or res['sector'] == 'Unknown' or val_cr < 15.0:
                res['exclusion_reason'] = "tier_c_thematic_watchlist"
            else:
                res['exclusion_reason'] = "tier_c_thematic_watchlist"
        else:
            res['suggested_tier'] = TIER_D
            res['exclusion_reason'] = "tier_d_insufficient_history"

        # Eligibility Status Calculation
        is_approved = res['currently_in_approved_universe'] == 'yes'
        tier = res['suggested_tier']
        
        if is_approved:
            res['eligibility_status'] = "APPROVED_CURRENTLY"
        elif tier in [TIER_A, TIER_B]:
            res['eligibility_status'] = "PROMOTION_CANDIDATE"
        elif tier == TIER_C:
            res['eligibility_status'] = "RESEARCH_ONLY"
        else:
            res['eligibility_status'] = "EXCLUDED"
                
    except Exception as e:
        logger.error(f"Error evaluating {symbol}: {e}")
        res['suggested_tier'] = TIER_D
        res['exclusion_reason'] = "tier_d_missing_data"
        res['eligibility_status'] = "EXCLUDED"
        res['notes'] = str(e)
        
    return res

def generate_markdown(results, approved_cnt, research_cnt, thematic_cnt, dup_count, dup_list):
    df = pd.DataFrame(results)
    path = os.path.join(OUTPUT_DIR, "universe_coverage_report.md")
    
    tier_counts = df['suggested_tier'].value_counts().to_dict()
    elig_counts = df['eligibility_status'].value_counts().to_dict()
    excl_counts = df[df['exclusion_reason'] != '']['exclusion_reason'].value_counts().to_dict()
    
    sector_cov = df.groupby('sector').size().reset_index(name='count').sort_values('count', ascending=False)
    theme_cov = df[df['theme'] != 'None'].groupby('theme').size().reset_index(name='count').sort_values('count', ascending=False)
    
    top_promo = df[df['eligibility_status'] == 'PROMOTION_CANDIDATE'].sort_values('avg_traded_value_20d', ascending=False).head(10)
    review_df = df[(df['currently_in_approved_universe'] == 'no') & (df['suggested_tier'].isin([TIER_B, TIER_C]))]
    
    # Sanity Check Data
    total = len(df)
    tier_b_pct = (tier_counts.get(TIER_B, 0) / total) * 100 if total > 0 else 0
    tier_a_count = tier_counts.get(TIER_A, 0)
    
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Universe Expansion & Sector Coverage Audit Report\n\n")
        f.write(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("> [!WARNING]\n")
        f.write("> This is a research-only diagnostic snapshot. It does not auto-mutate production JSON files or live universe eligibility.\n\n")
        
        f.write("## 1. Purpose\n")
        f.write("To audit current universe coverage, evaluate thematic candidates, and assign A/B/C/D tiers to identify valid opportunities safely.\n\n")
        
        f.write("## 2. Universe Sources Compared\n")
        f.write(f"- Approved Universe (Canonical): {approved_cnt}\n")
        f.write(f"- Research Universe (Canonical): {research_cnt}\n")
        f.write(f"- Additional Thematic Candidates (Canonical): {thematic_cnt}\n")
        f.write(f"- Total Unique Audited: {len(results)}\n")
        f.write(f"- Duplicate Symbols Normalized: {dup_count}\n")
        if dup_count > 0:
            f.write(f"- Sample Duplicates: {', '.join(dup_list[:5])}\n")
        f.write("\n")
        
        f.write("## 3. Tier Counts\n")
        for k in sorted(tier_counts.keys()):
            f.write(f"- **Tier {k}**: {tier_counts[k]}\n")
        f.write("\n")
        
        f.write("## 4. Approval vs Eligibility\n")
        f.write(f"- **APPROVED_CURRENTLY**: {elig_counts.get('APPROVED_CURRENTLY', 0)}\n")
        f.write(f"- **PROMOTION_CANDIDATE**: {elig_counts.get('PROMOTION_CANDIDATE', 0)}\n")
        f.write(f"- **RESEARCH_ONLY**: {elig_counts.get('RESEARCH_ONLY', 0)}\n")
        f.write(f"- **EXCLUDED**: {elig_counts.get('EXCLUDED', 0)}\n\n")
        
        f.write("> [!IMPORTANT]\n")
        f.write("> Tier A/B status indicates technical eligibility but DOES NOT automatically modify the production `approved_universe.json`. Manual review and promotion are required.\n\n")
        
        f.write("### Top Promotion Candidates (by Traded Value)\n")
        if not top_promo.empty:
            f.write(top_promo[['symbol', 'yf_symbol', 'sector', 'suggested_tier', 'avg_traded_value_20d']].to_markdown(index=False) + "\n\n")
        else:
            f.write("None identified.\n\n")

        f.write("## 5. Tier Logic Sanity Check\n")
        if tier_b_pct > 50:
            f.write("> [!WARNING]\n")
            f.write(f"> Tier B accounts for {tier_b_pct:.1f}% of the universe. Consider tightening Tier B criteria further.\n\n")
        if tier_a_count == 0:
            f.write("> [!IMPORTANT]\n")
            f.write("> Tier A count is 0. Check if data guard results are missing or if liquidity filters are too strict.\n\n")
        
        f.write("### Tier A Examples\n")
        a_ex = df[df['suggested_tier'] == TIER_A].head(5)
        if not a_ex.empty:
            f.write(a_ex[['symbol', 'yf_symbol', 'market_cap', 'avg_traded_value_20d', 'fundamental_grade']].to_markdown(index=False) + "\n\n")
        else:
            f.write("None found.\n\n")

        f.write("### Tier B Examples\n")
        b_ex = df[df['suggested_tier'] == TIER_B].head(5)
        if not b_ex.empty:
            f.write(b_ex[['symbol', 'sector', 'avg_traded_value_20d', 'data_history_years']].to_markdown(index=False) + "\n\n")
        
        f.write("### Tier C Examples\n")
        c_ex = df[df['suggested_tier'] == TIER_C].head(5)
        if not c_ex.empty:
            f.write(c_ex[['symbol', 'theme', 'exclusion_reason', 'data_history_years']].to_markdown(index=False) + "\n\n")
            
        f.write("### Tier D Examples\n")
        d_ex = df[df['suggested_tier'] == TIER_D].head(5)
        if not d_ex.empty:
            f.write(d_ex[['symbol', 'exclusion_reason', 'notes']].to_markdown(index=False) + "\n\n")

        f.write("## 6. Exclusion Reasons\n")
        if excl_counts:
            for k in sorted(excl_counts.keys()):
                f.write(f"- **{k}**: {excl_counts[k]}\n")
        else:
            f.write("None.\n")
        f.write("\n")
        
        f.write("## 7. Sector Coverage\n")
        f.write(sector_cov.to_markdown(index=False) + "\n\n")
        
        f.write("## 8. Theme Coverage\n")
        if not theme_cov.empty:
            f.write(theme_cov.to_markdown(index=False) + "\n\n")
        else:
            f.write("No themes assigned.\n\n")
            
        f.write("## 9. Newly Suggested Tier B/C Candidates\n")
        if not review_df.empty:
            f.write(review_df[['symbol', 'yf_symbol', 'sector', 'theme', 'suggested_tier', 'avg_traded_value_20d']].head(20).to_markdown(index=False) + "\n\n")
        else:
            f.write("None.\n\n")

def main():
    parser = argparse.ArgumentParser(description="Universe Coverage Audit")
    parser.add_argument("--max-symbols", type=int, default=None)
    args = parser.parse_args()
    
    logger.info("Starting Universe Coverage Audit...")
    
    approved_set, research_set, fund_df, val_df, guard_df = load_sources()
    
    # Merge sources into canonical map
    canonical_map = {} # canonical -> theme
    
    # Add approved
    for s in approved_set:
        canonical_map[s] = "None"
        
    # Add research
    for s in research_set:
        if s not in canonical_map:
            canonical_map[s] = "None"
            
    # Add thematic
    dup_count = 0
    dup_list = []
    thematic_count_orig = len(THEMATIC_CANDIDATES)
    
    processed_thematic = set()
    for item in THEMATIC_CANDIDATES:
        c = get_canonical_symbol(item['symbol'])
        if c in processed_thematic:
            dup_count += 1
            dup_list.append(item['symbol'])
            continue
        processed_thematic.add(c)
        canonical_map[c] = item['theme']
        
    # Final tickers to process
    tickers_list = sorted(list(canonical_map.items()))
    if args.max_symbols:
        tickers_list = tickers_list[:args.max_symbols]
        
    results = []
    for symbol, theme in tickers_list:
        logger.info(f"Evaluating {symbol}...")
        res = evaluate_symbol(symbol, theme, approved_set, research_set, fund_df, val_df, guard_df)
        results.append(res)
        
    df = pd.DataFrame(results)
    
    # Sanity check duplicates in output
    final_dup_count = df['symbol'].duplicated().sum()
    logger.info(f"Final duplicate symbol count: {final_dup_count}")
    
    # 1. universe_coverage_snapshot.csv
    df.to_csv(os.path.join(OUTPUT_DIR, "universe_coverage_snapshot.csv"), index=False)
    
    # 2. excluded_symbols.csv
    excl = df[df['suggested_tier'] == TIER_D]
    excl.to_csv(os.path.join(OUTPUT_DIR, "excluded_symbols.csv"), index=False)
    
    # 3. universe_candidates_to_review.csv
    candidates = df[df['eligibility_status'].isin(['PROMOTION_CANDIDATE', 'RESEARCH_ONLY'])]
    candidates.to_csv(os.path.join(OUTPUT_DIR, "universe_candidates_to_review.csv"), index=False)
    
    # 4. sector_theme_coverage.csv
    cov_data = []
    # By Sector
    for sec in df['sector'].unique():
        if sec == 'Unknown': continue
        sec_df = df[df['sector'] == sec]
        cov_data.append({
            "sector_or_theme": sec,
            "current_approved_count": len(sec_df[sec_df['currently_in_approved_universe'] == 'yes']),
            "research_count": len(sec_df[sec_df['currently_in_research_universe'] == 'yes']),
            "candidate_count": len(sec_df[(sec_df['currently_in_approved_universe'] == 'no') & (sec_df['suggested_tier'].isin([TIER_A, TIER_B]))]),
            "suggested_gap_count": max(0, 5 - len(sec_df[sec_df['suggested_tier'].isin([TIER_A, TIER_B])])),
            "example_missing_symbols": ",".join(sec_df[(sec_df['currently_in_approved_universe'] == 'no')]['symbol'].head(3).tolist())
        })
    # By Theme
    for th in df['theme'].unique():
        if th == 'None': continue
        th_df = df[df['theme'] == th]
        cov_data.append({
            "sector_or_theme": th,
            "current_approved_count": len(th_df[th_df['currently_in_approved_universe'] == 'yes']),
            "research_count": len(th_df[th_df['currently_in_research_universe'] == 'yes']),
            "candidate_count": len(th_df[(th_df['currently_in_approved_universe'] == 'no') & (th_df['suggested_tier'].isin([TIER_A, TIER_B]))]),
            "suggested_gap_count": max(0, 5 - len(th_df[th_df['suggested_tier'].isin([TIER_A, TIER_B])])),
            "example_missing_symbols": ",".join(th_df[(th_df['currently_in_approved_universe'] == 'no')]['symbol'].head(3).tolist())
        })
        
    pd.DataFrame(cov_data).to_csv(os.path.join(OUTPUT_DIR, "sector_theme_coverage.csv"), index=False)
    
    # 5. universe_coverage_report.md
    generate_markdown(results, len(approved_set), len(research_set), len(processed_thematic), final_dup_count, dup_list)
    
    logger.info("Audit complete. Reports generated in reports/universe_audit/")

if __name__ == "__main__":
    main()
