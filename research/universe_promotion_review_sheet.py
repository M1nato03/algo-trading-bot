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
        logging.FileHandler("logs/universe_promotion_review_sheet.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("ReviewSheetGenerator")

INPUT_FILE = "reports/universe_audit/universe_theme_shortlist.csv"
OUTPUT_DIR = "reports/universe_audit"
os.makedirs(OUTPUT_DIR, exist_ok=True)

def auto_fill_review(row):
    # Liquidity
    liq_val = row.get('avg_traded_value_20d', 0)
    liq_ok = "YES" if liq_val >= 15.0 else "NO"
    
    # Data Guard
    guard = row.get('corporate_action_guard_state', '')
    if guard == 'DATA_OK':
        guard_ok = "YES"
    elif guard in ['CORPORATE_ACTION_RECENT', 'DATA_WARNING', 'WATCH']:
        guard_ok = "WATCH"
    elif guard in ['BLOCK_NEW_ENTRIES', 'BAD_OHLC', 'ADJUSTMENT_UNVERIFIED']:
        guard_ok = "NO"
    else:
        guard_ok = "YES" if guard == "" else "UNKNOWN"

    # Fundamentals
    grade = row.get('fundamental_grade', '')
    if grade in ['A', 'B']:
        fund_ok = "YES"
    elif grade == 'C':
        fund_ok = "WATCH"
    elif grade == 'D':
        fund_ok = "NO"
    else:
        fund_ok = "UNKNOWN"
        
    # Valuation
    val_class = str(row.get('valuation_classification', ''))
    if any(x in val_class for x in ['UNDERVALUED', 'REASONABLE', 'FAIRLY_PRICED']):
        val_ok = "YES"
    elif 'GROWTH_EXPECTATION_HIGH' in val_class:
        val_ok = "WATCH"
    elif 'GROWTH_EXPECTATION_EXTREME' in val_class:
        val_ok = "NO"
    else:
        val_ok = "UNKNOWN"
        
    # Suggested Review Action
    score = row.get('manual_priority_score', 0)
    history = row.get('data_history_years', 0)
    eligibility = row.get('eligibility_status', '')
    
    if guard_ok == "NO" or liq_ok == "NO" or fund_ok == "NO":
        action = "REJECT_OR_HOLD"
    elif score >= 75 and liq_ok == "YES" and guard_ok == "YES" and fund_ok in ["YES", "WATCH"]:
        action = "PRIORITY_REVIEW"
    elif eligibility == "RESEARCH_ONLY" or history < 2.0:
        action = "WATCH_ONLY"
    else:
        action = "NORMAL_REVIEW"
        
    return liq_ok, guard_ok, fund_ok, val_ok, action

def generate_report(review_df, total_count):
    path = os.path.join(OUTPUT_DIR, "universe_promotion_review_sheet_report.md")
    
    action_counts = review_df['suggested_review_action'].value_counts().to_dict()
    
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Universe Promotion Review Sheet Report\n\n")
        f.write(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("> [!WARNING]\n")
        f.write("> This is a research/workflow tool. It does not auto-mutate production JSON files or live universe eligibility.\n\n")
        
        f.write("## 1. Purpose\n")
        f.write("To provide a structured worksheet for manual human-in-the-loop review of universe expansion candidates.\n\n")
        
        f.write("## 2. Summary Statistics\n")
        f.write(f"- Total Shortlist Candidates: {total_count}\n")
        f.write(f"- PRIORITY_REVIEW: {action_counts.get('PRIORITY_REVIEW', 0)}\n")
        f.write(f"- NORMAL_REVIEW: {action_counts.get('NORMAL_REVIEW', 0)}\n")
        f.write(f"- WATCH_ONLY: {action_counts.get('WATCH_ONLY', 0)}\n")
        f.write(f"- REJECT_OR_HOLD: {action_counts.get('REJECT_OR_HOLD', 0)}\n\n")
        
        f.write("## 3. Top PRIORITY_REVIEW Candidates\n")
        priority = review_df[review_df['suggested_review_action'] == 'PRIORITY_REVIEW'].sort_values('manual_priority_score', ascending=False).head(10)
        if not priority.empty:
            f.write(priority[['symbol', 'theme', 'manual_priority_score', 'avg_traded_value_20d', 'fundamental_grade']].to_markdown(index=False) + "\n\n")
        else:
            f.write("None.\n\n")
            
        f.write("## 4. WATCH_ONLY Candidates (Sample)\n")
        watch = review_df[review_df['suggested_review_action'] == 'WATCH_ONLY'].head(5)
        if not watch.empty:
            f.write(watch[['symbol', 'theme', 'suggested_tier', 'eligibility_status']].to_markdown(index=False) + "\n\n")
        else:
            f.write("None.\n\n")
            
        f.write("## 5. REJECT_OR_HOLD Candidates\n")
        reject = review_df[review_df['suggested_review_action'] == 'REJECT_OR_HOLD'].head(10)
        if not reject.empty:
            f.write(reject[['symbol', 'theme', 'liquidity_ok', 'data_guard_ok', 'fundamentals_ok']].to_markdown(index=False) + "\n\n")
        else:
            f.write("None.\n\n")
            
        f.write("## 6. Reminder\n")
        f.write("- This sheet is for manual data entry and decision recording.\n")
        f.write("- Human review is mandatory before any promotion into `approved_universe.json`.\n")
        f.write("- Follow the `UNIVERSE_PROMOTION_REVIEW_TEMPLATE.md` for guidance.\n")

def main():
    logger.info("Starting Universe Promotion Review Sheet Generator...")
    
    if not os.path.exists(INPUT_FILE):
        logger.error(f"Input file not found: {INPUT_FILE}. Run universe_shortlist_builder.py first.")
        return
        
    df = pd.read_csv(INPUT_FILE)
    total_count = len(df)
    
    results = []
    for idx, row in df.iterrows():
        liq_ok, guard_ok, fund_ok, val_ok, action = auto_fill_review(row)
        
        row_dict = row.to_dict()
        row_dict['liquidity_ok'] = liq_ok
        row_dict['data_guard_ok'] = guard_ok
        row_dict['fundamentals_ok'] = fund_ok
        row_dict['valuation_ok'] = val_ok
        row_dict['suggested_review_action'] = action
        
        # Blank placeholders for manual review
        row_dict['sector_reason'] = ""
        row_dict['chart_review'] = "PENDING"
        row_dict['decision'] = "PENDING_REVIEW"
        row_dict['reviewer_notes'] = ""
        row_dict['next_review_date'] = ""
        
        results.append(row_dict)
        
    review_df = pd.DataFrame(results)
    
    # Save CSV
    review_df.to_csv(os.path.join(OUTPUT_DIR, "universe_promotion_review_sheet.csv"), index=False)
    
    # Generate Report
    generate_report(review_df, total_count)
    
    logger.info(f"Review sheet generated with {len(review_df)} entries.")
    logger.info("Reports generated in reports/universe_audit/")

if __name__ == "__main__":
    main()
