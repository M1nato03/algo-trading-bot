import os
import json
import logging
import argparse
import traceback
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import yfinance as yf

# Configure logging
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/corporate_action_data_guard.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("CorporateActionGuard")

# Constants
OUTPUT_DIR = "reports/data_integrity"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Guard States
DATA_OK = "DATA_OK"
DATA_WARNING = "DATA_WARNING"
CORPORATE_ACTION_RECENT = "CORPORATE_ACTION_RECENT"
ADJUSTMENT_UNVERIFIED = "ADJUSTMENT_UNVERIFIED"
BAD_OHLC = "BAD_OHLC"
MANUAL_REVIEW_REQUIRED = "MANUAL_REVIEW_REQUIRED"
BLOCK_NEW_ENTRIES = "BLOCK_NEW_ENTRIES"

# Recommended Actions
ALLOW = "ALLOW"
WATCH = "WATCH"
BLOCK_NEW_ENTRIES_ACT = "BLOCK_NEW_ENTRIES"
MANUAL_REVIEW = "MANUAL_REVIEW"
DATA_INSUFFICIENT = "DATA_INSUFFICIENT"


def load_universe(max_symbols=None):
    """Load the broadest safe universe available."""
    try:
        scorecard_path = "reports/fundamental_scorecard/fundamental_scorecard_v2.csv"
        if os.path.exists(scorecard_path):
            df = pd.read_csv(scorecard_path)
            if "ticker" in df.columns:
                universe = df[["ticker", "company_name", "sector", "industry"]].to_dict('records')
                logger.info(f"Loaded {len(universe)} symbols from fundamental_scorecard_v2.csv")
                if max_symbols:
                    return universe[:max_symbols]
                return universe
    except Exception as e:
        logger.warning(f"Failed to load fundamental scorecard: {e}")

    try:
        if os.path.exists("approved_universe.json"):
            with open("approved_universe.json", "r", encoding="utf-8") as f:
                symbols = json.load(f)
                universe = [{"ticker": s, "company_name": "Unknown", "sector": "Unknown", "industry": "Unknown"} for s in symbols]
                logger.info(f"Loaded {len(universe)} symbols from approved_universe.json")
                if max_symbols:
                    return universe[:max_symbols]
                return universe
    except Exception as e:
        logger.warning(f"Failed to load approved_universe.json: {e}")

    # Fallback to hardcoded list for testing if all else fails
    fallback = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS"]
    logger.info("Falling back to hardcoded test universe.")
    universe = [{"ticker": s, "company_name": "Unknown", "sector": "Unknown", "industry": "Unknown"} for s in fallback]
    if max_symbols:
        return universe[:max_symbols]
    return universe

def check_symbol_data(ticker_info):
    raw_ticker = ticker_info["ticker"]
    
    # Auto-append .NS for Indian stocks if no suffix exists
    if not raw_ticker.endswith(".NS") and not raw_ticker.endswith(".BO"):
        ticker = f"{raw_ticker}.NS"
    else:
        ticker = raw_ticker

    result = {
        "ticker": ticker,
        "company_name": ticker_info.get("company_name", "Unknown"),
        "sector": ticker_info.get("sector", "Unknown"),
        "industry": ticker_info.get("industry", "Unknown"),
        "guard_state": DATA_OK,
        "issue_type": "None",
        "latest_close": 0.0,
        "prev_close": 0.0,
        "one_day_return_pct": 0.0,
        "open_gap_pct": 0.0,
        "intraday_range_pct": 0.0,
        "volume": 0,
        "recent_zero_volume_days": 0,
        "corporate_action_detected": False,
        "action_type": "None",
        "action_date": "None",
        "adjusted_data_verified": False,
        "strategy_impact": "None",
        "recommended_action": ALLOW,
        "manual_review_required": False,
        "notes": ""
    }

    try:
        # Download 2 years of daily data
        ytick = yf.Ticker(ticker)
        df = ytick.history(period="2y")
        
        if df.empty or len(df) < 50:
            result["guard_state"] = DATA_WARNING
            result["issue_type"] = "Insufficient History"
            result["recommended_action"] = DATA_INSUFFICIENT
            result["notes"] = f"Only {len(df)} days of history."
            return result

        # Flatten multi-index if necessary
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [col[0] for col in df.columns]

        # Basic Checks
        missing_ohlc = df[['Open', 'High', 'Low', 'Close']].isnull().any().any()
        invalid_close = (df['Close'] <= 0).any()
        invalid_vol = (df['Volume'] < 0).any()
        invalid_hi_lo = (df['High'] < df['Low']).any()
        close_out_of_bounds = ((df['Close'] > df['High']) | (df['Close'] < df['Low'])).any()
        
        if missing_ohlc or invalid_close or invalid_vol or invalid_hi_lo or close_out_of_bounds:
            result["guard_state"] = BAD_OHLC
            result["issue_type"] = "Invalid OHLC"
            result["recommended_action"] = BLOCK_NEW_ENTRIES_ACT
            result["strategy_impact"] = "Backtest contamination risk, Pool B entry risk"
            result["manual_review_required"] = True
            result["notes"] = "Data contains missing fields, negative close/vol, or high < low."
            return result

        # Recent data metrics
        latest = df.iloc[-1]
        prev = df.iloc[-2] if len(df) > 1 else latest
        
        result["latest_close"] = round(float(latest['Close']), 2)
        result["prev_close"] = round(float(prev['Close']), 2)
        result["volume"] = int(latest['Volume'])
        
        recent_zero_vol = (df['Volume'].iloc[-10:] == 0).sum()
        result["recent_zero_volume_days"] = int(recent_zero_vol)

        # Gaps & Moves
        if prev['Close'] > 0:
            one_day_ret = ((latest['Close'] - prev['Close']) / prev['Close']) * 100
            open_gap = ((latest['Open'] - prev['Close']) / prev['Close']) * 100
        else:
            one_day_ret = 0.0
            open_gap = 0.0
            
        intra_range = ((latest['High'] - latest['Low']) / latest['Low']) * 100 if latest['Low'] > 0 else 0.0

        result["one_day_return_pct"] = round(float(one_day_ret), 2)
        result["open_gap_pct"] = round(float(open_gap), 2)
        result["intraday_range_pct"] = round(float(intra_range), 2)

        # SMA200 check
        df['SMA200'] = df['Close'].rolling(window=200).mean()
        if not pd.isna(df['SMA200'].iloc[-1]) and df['SMA200'].iloc[-1] > 0:
            dist_sma200 = ((latest['Close'] - df['SMA200'].iloc[-1]) / df['SMA200'].iloc[-1]) * 100
        else:
            dist_sma200 = 0.0

        # Corporate actions detection
        splits = ytick.splits if hasattr(ytick, 'splits') else pd.Series()
        dividends = ytick.dividends if hasattr(ytick, 'dividends') else pd.Series()
        
        recent_action = False
        action_type = "None"
        action_date = "None"
        
        cutoff_date = pd.Timestamp.now().tz_localize(None) - pd.Timedelta(days=180)
        
        if not splits.empty:
            recent_splits = splits[splits.index.tz_localize(None) >= cutoff_date]
            if not recent_splits.empty:
                recent_action = True
                action_type = f"Split {recent_splits.iloc[-1]}"
                action_date = recent_splits.index[-1].strftime("%Y-%m-%d")

        if not recent_action and not dividends.empty:
            recent_divs = dividends[dividends.index.tz_localize(None) >= cutoff_date]
            if not recent_divs.empty:
                # check if special/large dividend (>5% yield)
                last_div = recent_divs.iloc[-1]
                div_yield = (last_div / result["latest_close"]) * 100 if result["latest_close"] > 0 else 0
                if div_yield > 5.0:
                    recent_action = True
                    action_type = f"Large Dividend ({round(div_yield, 1)}%)"
                    action_date = recent_divs.index[-1].strftime("%Y-%m-%d")

        if recent_action:
            result["corporate_action_detected"] = True
            result["action_type"] = action_type
            result["action_date"] = action_date
            result["guard_state"] = CORPORATE_ACTION_RECENT

        # Logic / State classification
        abs_ret = abs(one_day_ret)
        abs_gap = abs(open_gap)

        if abs_ret > 35.0 or abs_gap > 25.0:
            result["guard_state"] = BLOCK_NEW_ENTRIES
            result["issue_type"] = "Extreme Gap/Move"
            result["recommended_action"] = BLOCK_NEW_ENTRIES_ACT
            result["strategy_impact"] = "Pool B fake dip risk, Dashboard MTM risk"
            result["manual_review_required"] = True
            result["notes"] = "Unexplained massive price movement."
            if recent_action:
                result["guard_state"] = ADJUSTMENT_UNVERIFIED
                result["notes"] += " Coincides with corporate action, unverified adj."
        
        elif recent_action and abs_ret > 15.0:
            result["guard_state"] = ADJUSTMENT_UNVERIFIED
            result["issue_type"] = "Unverified Adjustment"
            result["recommended_action"] = MANUAL_REVIEW
            result["strategy_impact"] = "Backtest contamination risk"
            result["manual_review_required"] = True
            result["notes"] = "Recent corporate action with large price gap."
            
        elif dist_sma200 < -60.0 or dist_sma200 > 150.0:
            result["guard_state"] = ADJUSTMENT_UNVERIFIED if recent_action else DATA_WARNING
            result["issue_type"] = "Extreme SMA200 Deviation"
            result["recommended_action"] = MANUAL_REVIEW if recent_action else WATCH
            result["notes"] = "Stock is extremely far from 200-SMA, could be unadjusted history."

        elif result["recent_zero_volume_days"] > 2:
            result["guard_state"] = DATA_WARNING
            result["issue_type"] = "Illiquid / Zero Vol"
            result["recommended_action"] = WATCH
            result["notes"] = "Multiple recent days with exactly zero volume."
            
        elif result["guard_state"] == CORPORATE_ACTION_RECENT:
            result["issue_type"] = "Recent Corp Action"
            result["recommended_action"] = WATCH
            result["notes"] = "Action detected, but no extreme gaps currently observed."

        return result

    except Exception as e:
        logger.error(f"Error checking symbol {ticker}: {e}")
        result["guard_state"] = DATA_WARNING
        result["issue_type"] = "Processing Error"
        result["recommended_action"] = MANUAL_REVIEW
        result["notes"] = f"Error: {str(e)}"
        return result

def generate_markdown_report(results, df, skipped):
    report_path = os.path.join(OUTPUT_DIR, "corporate_action_data_guard_report.md")
    
    counts_by_state = df['guard_state'].value_counts().to_dict()
    counts_by_action = df['recommended_action'].value_counts().to_dict()
    
    corp_actions = df[df['corporate_action_detected'] == True]
    blocks = df[df['recommended_action'] == BLOCK_NEW_ENTRIES_ACT]
    manuals = df[df['manual_review_required'] == True]
    
    extreme_gaps = df.sort_values(by='one_day_return_pct', key=abs, ascending=False).head(5)

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# Corporate Action & Data Integrity Guard Report\n\n")
        f.write(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("> [!WARNING]\n")
        f.write("> This is a research-only diagnostic snapshot. It does not auto-mutate production JSON files or live broker execution logic.\n\n")
        
        f.write("## 1. Purpose\n")
        f.write("To identify data anomalies, unadjusted corporate actions, and invalid price/volume histories that could artificially trigger false strategy signals (such as Pool B fake crashes or Breakout false highs).\n\n")
        
        f.write("## 2. Universe Scanned\n")
        f.write(f"- Total symbols requested: {len(results) + len(skipped)}\n")
        f.write(f"- Successfully scanned: {len(results)}\n")
        f.write(f"- Skipped / Failed: {len(skipped)}\n\n")
        
        f.write("## 3. Counts by Guard State\n")
        for k, v in counts_by_state.items():
            f.write(f"- **{k}**: {v}\n")
        f.write("\n")
        
        f.write("## 4. Counts by Recommended Action\n")
        for k, v in counts_by_action.items():
            f.write(f"- **{k}**: {v}\n")
        f.write("\n")
        
        f.write("## 5. Recent Corporate Actions Detected\n")
        if not corp_actions.empty:
            f.write(corp_actions[['ticker', 'action_type', 'action_date', 'guard_state']].to_markdown(index=False) + "\n\n")
        else:
            f.write("None detected in the specified timeframe.\n\n")
            
        f.write("## 6. BLOCK_NEW_ENTRIES Symbols\n")
        if not blocks.empty:
            f.write(blocks[['ticker', 'issue_type', 'one_day_return_pct', 'notes']].to_markdown(index=False) + "\n\n")
        else:
            f.write("None.\n\n")
            
        f.write("## 7. MANUAL_REVIEW Symbols\n")
        if not manuals.empty:
            f.write(manuals[['ticker', 'guard_state', 'issue_type']].to_markdown(index=False) + "\n\n")
        else:
            f.write("None.\n\n")
            
        f.write("## 8. Most Extreme Gaps/Moves\n")
        f.write(extreme_gaps[['ticker', 'latest_close', 'prev_close', 'one_day_return_pct', 'open_gap_pct']].to_markdown(index=False) + "\n\n")
        
        f.write("## 9. Implication for Pool B\n")
        f.write("Symbols flagged with `BLOCK_NEW_ENTRIES` or `ADJUSTMENT_UNVERIFIED` should NOT be permitted for T1/T2/T3 entries in the scanner, as their distance below SMA200 is highly likely to be a historical data artifact rather than a genuine market discount.\n\n")
        
        f.write("## 10. Implication for Breakout Strategy\n")
        f.write("Symbols with bad OHLC data or unverified adjustments will have corrupted 52-week highs. These must be manually verified before allowing execution.\n\n")
        
        f.write("## 11. Limitations\n")
        f.write("- Relies exclusively on `yfinance` auto-adjusted history and metadata.\n")
        f.write("- Does not cross-reference direct exchange (NSE/BSE) feeds.\n")
        f.write("- May not catch symbol/name changes if `yfinance` entirely drops the old ticker.\n\n")

def main():
    parser = argparse.ArgumentParser(description="Corporate Action Data Guard")
    parser.add_argument("--max-symbols", type=int, default=None, help="Max symbols to scan")
    args = parser.parse_args()

    logger.info("Starting Corporate Action Data Guard audit...")
    universe = load_universe(args.max_symbols)
    
    results = []
    skipped = []
    
    for item in universe:
        try:
            res = check_symbol_data(item)
            results.append(res)
            logger.info(f"Scanned {item['ticker']}: {res['guard_state']}")
        except Exception as e:
            logger.error(f"Failed completely on {item['ticker']}: {e}")
            skipped.append({"ticker": item['ticker'], "error": str(e)})

    df = pd.DataFrame(results)
    
    # Export Snapshot
    df.to_csv(os.path.join(OUTPUT_DIR, "corporate_action_data_guard_snapshot.csv"), index=False)
    
    # Export Manual Review Queue
    review_states = [BLOCK_NEW_ENTRIES, MANUAL_REVIEW_REQUIRED, ADJUSTMENT_UNVERIFIED, CORPORATE_ACTION_RECENT]
    review_queue = df[(df['guard_state'].isin(review_states)) | (df['manual_review_required'] == True) | (df['recommended_action'] == BLOCK_NEW_ENTRIES_ACT) | (df['recommended_action'] == MANUAL_REVIEW)]
    review_queue.to_csv(os.path.join(OUTPUT_DIR, "symbol_manual_review_queue.csv"), index=False)
    
    # Export Skipped
    if skipped:
        pd.DataFrame(skipped).to_csv(os.path.join(OUTPUT_DIR, "skipped_symbols.csv"), index=False)
    
    # Generate Markdown Report
    generate_markdown_report(results, df, skipped)
    
    logger.info("Audit complete. Reports generated in reports/data_integrity/")

if __name__ == "__main__":
    main()
