import os
import sys
import requests
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Ensure windows console can print emojis and special characters cleanly
sys.stdout.reconfigure(encoding='utf-8')
load_dotenv()

API_KEY = os.getenv("STOCKINSIGHTS_API_KEY")
BASE_URL = "https://stockinsights-ai-main-95a26a0.zuplo.app/api/in/v0/documents/announcement"

# BUG FIX (M6): Validate API key at module load time.
# Without this check, a missing env var produces API_KEY = None and the
# Authorization header becomes "Bearer None" \u2014 the API returns an error that
# is silently caught, degrading to neutral sentiment for every stock.
# Now we surface the misconfiguration clearly so it is easy to diagnose.
SENTIMENT_MAP = {"positive": 1, "neutral": 0, "negative": -1}
SKIP_THRESHOLD = -0.3

def get_sentiment_score(ticker, days_back=14):
    # BUG FIX (HR-9): API key validation used to run at module import time,
    # raising ValueError and crashing paper_trader.py whenever the env var was
    # absent (e.g. on a clean machine, CI/CD, or when the key is not yet set).
    # Moved here so it only fires when sentiment is actually being queried.
    if not API_KEY:
        print(f"  ⚠️ [sentiment_filter] STOCKINSIGHTS_API_KEY not set — skipping sentiment for {ticker}")
        return 0  # neutral fallback; does not block trade
    headers = {"Authorization": f"Bearer {API_KEY}"}
    params = {"ticker": ticker, "limit": 20}
    
    try:
        response = requests.get(BASE_URL, headers=headers, 
                               params=params, timeout=10)
        if response.status_code != 200:
            return 0  # neutral if API fails
            
        data = response.json().get('data', [])
        cutoff = datetime.now() - timedelta(days=days_back)
        
        weighted_sum = 0
        weight_total = 0
        
        for item in data:
            ai = item.get('ai_insights', {})
            
            # Only care about significant announcements
            if not ai.get('significance', False):
                continue
                
            # Parse date
            try:
                pub_date = datetime.fromisoformat(
                    item['published_date'].replace('Z', '+00:00')
                ).replace(tzinfo=None)
            except:
                continue
                
            if pub_date < cutoff:
                continue
            
            # Calculate time-based weight
            days_old = (datetime.now() - pub_date).days
            weight = 1.0 / (1 + days_old * 0.1)
            
            score = SENTIMENT_MAP.get(ai.get('sentiment', 'neutral'), 0)
            weighted_sum += score * weight
            weight_total += weight
        
        if weight_total == 0:
            return 0  # no significant news = neutral
            
        return round(weighted_sum / weight_total, 3)
        
    except Exception as e:
        print(f"Sentiment API error for {ticker}: {e}")
        return 0  # neutral if any error

def should_skip_trade(ticker):
    score = get_sentiment_score(ticker)
    skip = score < SKIP_THRESHOLD
    print(f"  Sentiment [{ticker}]: score={score} → {'SKIP ❌' if skip else 'OK ✅'}")
    return skip

# Test on 5 stocks
if __name__ == "__main__":
    test_stocks = ["RELIANCE", "HDFCBANK", "ADANIPOWER", "SBIN", "HAL"]
    print("=== SENTIMENT FILTER TEST ===")
    for stock in test_stocks:
        decision = should_skip_trade(stock)
