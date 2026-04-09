import os
import json
import time
from typing import List
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

def filter_candidates(ticker_list: List[str]) -> List[str]:
    """
    Calls Gemini API to check for extreme risk factors in batches of 10.
    Checks for: Delisting, Fraud, Bankruptcy, Sebi Bans, etc.
    Returns a cleaned list of tickers that passed the LLM risk check.
    FAIL CLOSED: If API fails, returns [] (0 tickers approved).
    """
    if not ticker_list:
        return []

    print(f"\n🧠 [GEMINI AI] Initializing LLM Risk Filter for {len(ticker_list)} prospective tickers...")
    
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("  ❌ [GEMINI ERROR] GEMINI_API_KEY missing. FAIL CLOSED: Halting all execution for safety!")
        return []
        
    genai.configure(api_key=api_key)
    
    # ── BATCHING MECHANISM ──
    BATCH_SIZE = 10
    rejected_tickers = []
    
    try:
        model = genai.GenerativeModel('gemini-2.0-flash')
        
        for i in range(0, len(ticker_list), BATCH_SIZE):
            batch = ticker_list[i : i + BATCH_SIZE]
            print(f"  ⏳ Processing batch {(i//BATCH_SIZE) + 1} ({len(batch)} tickers)")
            
            prompt = f"""
You are a strict financial risk analyst for Indian stock markets.
I will give you a list of stock tickers. You need to check your knowledge base 
for any recent severe regulatory action, SEBI bans, massive fraud allegations, 
or impending bankruptcy news for these specific companies.

Tickers to check: {batch}

Important: Ignore normal market volatility or bad earnings. ONLY flag them for extreme existential risks (fraud, delisting, bans).

Output MUST be a strict JSON list of strings containing ONLY the tickers that should be REJECTED.
If no tickers should be rejected, output an empty JSON list: []
Do not include markdown blocks like ```json or any other text. Only the raw JSON list.
"""
            
            response = model.generate_content(prompt)
            raw_text = response.text.strip()
            
            # Clean up markdown if model still included it
            if raw_text.startswith("```json"):
                raw_text = raw_text[7:]
            if raw_text.startswith("```"):
                raw_text = raw_text[3:]
            if raw_text.endswith("```"):
                raw_text = raw_text[:-3]
                
            batch_rejections = json.loads(raw_text.strip())
            
            if not isinstance(batch_rejections, list):
                print(f"  ❌ [GEMINI ERROR] Invalid JSON format returned: {batch_rejections}. FAIL CLOSED: Halting execution.")
                return []
                
            rejected_tickers.extend(batch_rejections)
            
            # Rate Limit Protection (15 RPM free tier = 1 req / 4s)
            if i + BATCH_SIZE < len(ticker_list):
                time.sleep(5)
                
    except Exception as e:
        print(f"  ❌ [GEMINI CRASH] API Exception encountered: {e}")
        print("  🛑 FAIL CLOSED TRIGGERED: Returning 0 approved tickers to halt execution.")
        return []

    approved = []
    for ticker in ticker_list:
        if ticker in rejected_tickers or ticker.replace(".NS", "") in [rt.replace(".NS", "") for rt in rejected_tickers]:
            print(f"  🚨 [GEMINI VETO] {ticker} dropped from execution queue due to high risk flags.")
            continue
        approved.append(ticker)

    print(f"✅ [GEMINI AI] Scan complete. {len(approved)}/{len(ticker_list)} tickers approved for execution.")
    return approved

if __name__ == "__main__":
    # Test execution
    test_tickers = ["RELIANCE.NS", "PAYTM.NS", "YESBANK.NS", "HDFCBANK.NS", "INFY.NS", "TCS.NS", "ITC.NS", "SBI.NS", "TITAN.NS", "LT.NS", "WIPRO.NS", "BAJFINANCE.NS"]
    print(filter_candidates(test_tickers))
