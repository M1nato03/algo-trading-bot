import yfinance as yf

# Let's test a Large-Cap, a Mid-Cap, and a Small-Cap
test_tickers = ["RELIANCE.NS", "BSE.NS", "ZENTEC.NS"]

for ticker in test_tickers:
    print(f"\n--- Testing {ticker} ---")
    try:
        stock = yf.Ticker(ticker)
        info = stock.info

        sector = info.get('sector', 'MISSING')
        market_cap = info.get('marketCap', 'MISSING')

        print(f"Sector: {sector}")
        print(f"Market Cap: {market_cap}")

    except Exception as e:
        print(f"Failed to fetch data: {e}")
