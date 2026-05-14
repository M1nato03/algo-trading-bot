import os
import logging
import argparse
import pandas as pd
from datetime import datetime

# Configure logging
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/universe_shortlist_builder.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("ShortlistBuilder")

INPUT_FILE = "reports/universe_audit/universe_candidates_to_review.csv"
OUTPUT_DIR = "reports/universe_audit"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Priority Themes
PRIORITY_THEMES = [
    'defence', 'railways', 'EMS', 'renewable_energy', 'power_infra', 
    'EV_supply_chain', 'capital_goods', 'PSU', 'semiconductors', 
    'data_centres', 'industrial_expansion'
]

def calculate_priority_score(row):
    score = 0
    reasons = []
    
    # 1. Liquidity (Max 25)
    val = row.get('avg_traded_value_20d', 0)
    if val >= 100: 
        score += 25
        reasons.append("High Liquidity")
    elif val >= 50: score += 20
    elif val >= 20: score += 15
    elif val >= 15: score += 10
    else: score += 5
    
    # 2. History (Max 15)
    hist = row.get('data_history_years', 0)
    if hist >= 2.8: 
        score += 15
        reasons.append("Deep History")
    elif hist >= 1.8: score += 10
    else: score += 5
    
    # 3. Data Guard (Max 15)
    guard = row.get('corporate_action_guard_state', '')
    if guard == 'DATA_OK': 
        score += 15
    elif guard in ['CORPORATE_ACTION_RECENT', 'WATCH']: 
        score += 10
        reasons.append("Recent Corp Action")
    else: score += 5
    
    # 4. Fundamentals (Max 15)
    grade = row.get('fundamental_grade', '')
    if grade == 'A': 
        score += 15
        reasons.append("Top Fundamentals")
    elif grade == 'B': score += 12
    elif grade == 'C': score += 8
    elif grade == 'D': score += 4
    else: score += 2
    
    # 5. Valuation Risk (Max 15)
    val_class = row.get('valuation_classification', '')
    if val_class == 'UNDERVALUED_OR_REASONABLE': 
        score += 15
        reasons.append("Reasonable Valuation")
    elif val_class == 'FAIRLY_PRICED': score += 10
    elif val_class == 'GROWTH_EXPECTATION_EXTREME': score += 5
    else: score += 5
    
    # 6. Theme Priority (Max 15)
    theme = row.get('theme', 'None')
    if theme in PRIORITY_THEMES:
        score += 15
        reasons.append(f"Priority Theme: {theme}")
    elif theme != 'None':
        score += 5
        
    return score, "; ".join(reasons)

def generate_report(shortlist_df, total_candidates, excluded_df):
    path = os.path.join(OUTPUT_DIR, "universe_theme_shortlist_report.md")
    
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Universe Manual Review Shortlist Report\n\n")
        f.write(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("> [!WARNING]\n")
        f.write("> This is a research-only diagnostic tool. It does not auto-mutate production JSON files or live universe eligibility.\n\n")
        
        f.write("## 1. Purpose\n")
        f.write("To filter the broad candidate list into a high-signal shortlist for manual review, prioritizing strategic themes and fundamental quality.\n\n")
        
        f.write("## 2. Summary Statistics\n")
        f.write(f"- Total Candidates Scanned: {total_candidates}\n")
        f.write(f"- Shortlist Count: {len(shortlist_df)}\n")
        f.write(f"- Candidates Excluded/Deferred: {len(excluded_df)}\n\n")
        
        f.write("## 3. Top Candidates by Theme\n")
        theme_counts = shortlist_df.groupby('theme').size().reset_index(name='count').sort_values('count', ascending=False)
        f.write(theme_counts.to_markdown(index=False) + "\n\n")
        
        f.write("## 4. Top 30 Overall Candidates\n")
        top_30 = shortlist_df.sort_values('manual_priority_score', ascending=False).head(30)
        cols = ['symbol', 'theme', 'manual_priority_score', 'suggested_tier', 'avg_traded_value_20d', 'fundamental_grade', 'shortlist_reason']
        f.write(top_30[cols].to_markdown(index=False) + "\n\n")
        
        f.write("## 5. Sample Excluded/Deferred Candidates\n")
        if not excluded_df.empty:
            f.write(excluded_df[['symbol', 'theme', 'suggested_tier', 'eligibility_status']].head(10).to_markdown(index=False) + "\n\n")
        else:
            f.write("None.\n\n")
            
        f.write("## 6. Important Notes\n")
        f.write("- This list is intended for human-in-the-loop review.\n")
        f.write("- Inclusion in this shortlist does not mean the asset is ready for Pool A/B trading.\n")
        f.write("- Review the `universe_theme_shortlist.csv` for the full ranked list.\n")

def main():
    parser = argparse.ArgumentParser(description="Universe Shortlist Builder")
    args = parser.parse_args()
    
    logger.info("Starting Universe Shortlist Builder...")
    
    if not os.path.exists(INPUT_FILE):
        logger.error(f"Input file not found: {INPUT_FILE}. Run universe_coverage_audit.py first.")
        return
        
    df = pd.read_csv(INPUT_FILE)
    total_candidates = len(df)
    
    results = []
    for idx, row in df.iterrows():
        score, reason = calculate_priority_score(row)
        row_dict = row.to_dict()
        row_dict['manual_priority_score'] = score
        row_dict['shortlist_reason'] = reason
        results.append(row_dict)
        
    full_ranked_df = pd.DataFrame(results)
    
    # Filter for Shortlist (Top 40)
    # We prioritize PROMOTION_CANDIDATE first, then high score
    shortlist_df = full_ranked_df.sort_values(['manual_priority_score'], ascending=False).head(40)
    
    # Excluded are those not in top 40
    excluded_df = full_ranked_df.drop(shortlist_df.index)
    
    # Save CSV
    shortlist_df.to_csv(os.path.join(OUTPUT_DIR, "universe_theme_shortlist.csv"), index=False)
    
    # Generate Markdown Report
    generate_report(shortlist_df, total_candidates, excluded_df)
    
    logger.info(f"Shortlist built with {len(shortlist_df)} candidates.")
    logger.info("Reports generated in reports/universe_audit/")

if __name__ == "__main__":
    main()
