import os
import logging
import argparse
import pandas as pd
import yfinance as yf
from datetime import datetime

# Configure logging
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/manual_chart_review_builder.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("ChartReviewBuilder")

INPUT_FILE = "reports/universe_audit/manual_review_batch_1.csv"
OUTPUT_DIR = "reports/universe_audit"
os.makedirs(OUTPUT_DIR, exist_ok=True)

def get_technical_data(yf_ticker):
    try:
        ytick = yf.Ticker(yf_ticker)
        # Fetch 1 year of data for SMAs and 52w high
        hist = ytick.history(period="1y")
        if hist.empty:
            return None
            
        current_price = round(float(hist['Close'].iloc[-1]), 2)
        sma50 = round(float(hist['Close'].rolling(window=50).mean().iloc[-1]), 2)
        sma200 = round(float(hist['Close'].rolling(window=200).mean().iloc[-1]), 2)
        
        # RSI 14
        delta = hist['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        rsi14 = round(float(100 - (100 / (1 + rs.iloc[-1]))), 2)
        
        high_52w = round(float(hist['High'].max()), 2)
        dd_52w = round(((high_52w - current_price) / high_52w) * 100, 2)
        dist_sma200 = round(((current_price - sma200) / sma200) * 100, 2)
        
        return {
            "current_price": current_price,
            "sma50": sma50,
            "sma200": sma200,
            "above_sma50": "YES" if current_price > sma50 else "NO",
            "above_sma200": "YES" if current_price > sma200 else "NO",
            "distance_from_sma200_pct": dist_sma200,
            "rsi14": rsi14,
            "high_52w": high_52w,
            "drawdown_from_52w_high_pct": dd_52w,
            "near_52w_high": "YES" if dd_52w < 10 else "NO"
        }
    except Exception as e:
        logger.error(f"Error fetching data for {yf_ticker}: {e}")
        return None

def generate_report(chart_df):
    path = os.path.join(OUTPUT_DIR, "manual_chart_review_batch_1_report.md")
    
    above_200 = chart_df[chart_df['above_sma200'] == 'YES']['symbol'].tolist()
    below_200 = chart_df[chart_df['above_sma200'] == 'NO']['symbol'].tolist()
    near_high = chart_df[chart_df['near_52w_high'] == 'YES']['symbol'].tolist()
    
    # Heuristic for Pool B (Dip) - below SMA50 but above SMA200 or high drawdown from high
    dip_cand = chart_df[(chart_df['above_sma50'] == 'NO') & (chart_df['drawdown_from_52w_high_pct'] > 15)]['symbol'].tolist()
    
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Manual Chart Review - Batch 1 Technical Summary\n\n")
        f.write(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("> [!WARNING]\n")
        f.write("> This is a technical snapshot for manual chart inspection. It does not auto-mutate production files.\n\n")
        
        f.write("## 1. Technical Health Overview\n")
        f.write(f"- **Above SMA200 (Long Term Bullish)**: {', '.join(above_200) if above_200 else 'None'}\n")
        f.write(f"- **Below SMA200 (Long Term Bearish/Recovery)**: {', '.join(below_200) if below_200 else 'None'}\n")
        f.write(f"- **Near 52-Week High (Breakout Candidates)**: {', '.join(near_high) if near_high else 'None'}\n\n")
        
        f.write("## 2. Potential Strategy Suitability\n")
        f.write(f"- **Breakout Candidates (Pool A)**: Symbols near high with RSI < 70 ({', '.join(near_high) if near_high else 'None'})\n")
        f.write(f"- **Mean Reversion Candidates (Pool B)**: Symbols with >15% drawdown from high ({', '.join(dip_cand) if dip_cand else 'None'})\n\n")
        
        f.write("## 3. Full Technical Table\n")
        cols = ['symbol', 'current_price', 'sma200', 'above_sma200', 'rsi14', 'drawdown_from_52w_high_pct', 'near_52w_high']
        f.write(chart_df[cols].to_markdown(index=False) + "\n\n")
        
        f.write("## 4. Human Inspection Queue\n")
        f.write("The following symbols need manual visual inspection for trend quality and volume spikes:\n")
        for s in chart_df['symbol'].tolist():
            f.write(f"- [ ] {s}\n")
            
        f.write("\n## 5. Next Steps\n")
        f.write("1. Open TradingView/Kite Charts for each symbol.\n")
        f.write("2. Fill the `chart_structure` and `final_chart_review_status` in `manual_chart_review_batch_1.csv`.\n")
        f.write("3. Only promote symbols with `STABLE` or `UPTREND` chart structure.\n")

def main():
    logger.info("Starting Manual Chart Review Builder...")
    
    if not os.path.exists(INPUT_FILE):
        logger.error(f"Input file not found: {INPUT_FILE}")
        return
        
    df = pd.read_csv(INPUT_FILE)
    results = []
    
    for idx, row in df.iterrows():
        symbol = row['symbol']
        yf_ticker = row['yf_symbol']
        logger.info(f"Fetching technicals for {symbol}...")
        
        tech = get_technical_data(yf_ticker)
        row_dict = row.to_dict()
        
        if tech:
            row_dict.update(tech)
        else:
            row_dict.update({
                "current_price": 0, "sma50": 0, "sma200": 0,
                "above_sma50": "ERR", "above_sma200": "ERR",
                "distance_from_sma200_pct": 0, "rsi14": 0,
                "high_52w": 0, "drawdown_from_52w_high_pct": 0,
                "near_52w_high": "ERR"
            })
            
        # Add Human Fields
        row_dict['volume_trend_note'] = ""
        row_dict['chart_structure'] = "PENDING"
        row_dict['breakout_suitability'] = "PENDING"
        row_dict['pool_b_suitability'] = "PENDING"
        row_dict['final_chart_review_status'] = "PENDING"
        row_dict['reviewer_notes'] = ""
        
        results.append(row_dict)
        
    chart_df = pd.DataFrame(results)
    
    # Save CSV
    chart_df.to_csv(os.path.join(OUTPUT_DIR, "manual_chart_review_batch_1.csv"), index=False)
    
    # Generate Report
    generate_report(chart_df)
    
    logger.info("Manual chart review sheet and report generated.")

if __name__ == "__main__":
    main()
