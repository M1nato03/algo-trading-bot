import os
from dotenv import load_dotenv

from gemini_risk_filter import filter_candidates
from kite_executor import KiteBroker

def run_test():
    print("="*60)
    print(" TEST: END-TO-END POOL B EXECUTION PIPELINE")
    print("="*60)

    print("\n1. Loading Environment Variables...")
    load_dotenv()
    if os.environ.get("GEMINI_API_KEY"):
        print("  ✅ GEMINI_API_KEY loaded securely from .env")
    else:
        print("  ⚠️ GEMINI_API_KEY NOT FOUND in .env (Mocking will proceed)")

    # Test list
    tickers = ['RELIANCE.NS', 'PAYTM.NS', 'YESBANK.NS']
    print(f"\n2. Passing Tickers to Gemini Filter: {tickers}")
    
    surviving_tickers = filter_candidates(tickers)
    
    print(f"\n3. Routing Surviving Tickers to Kite Executor...")
    if not surviving_tickers:
        print("  ⚠️ All tickers were filtered out by Gemini! No orders to place.")
        return

    # Instantiate broker (lazy auth)
    broker = KiteBroker()
    
    for sym in surviving_tickers:
        print(f"\n--- Initiating Order for {sym} ---")
        # Place dummy buy order
        order_id = broker.place_order(
            symbol=sym, 
            qty=10, 
            transaction_type="BUY", 
            product="CNC",
            price=None # Market order
        )
        print(f"  ✅ Returned Order ID: {order_id}")

    print("\n✅ End-to-End Execution Pipeline Test Complete.")

if __name__ == "__main__":
    run_test()
