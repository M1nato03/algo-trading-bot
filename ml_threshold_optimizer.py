import os
import sys
import numpy as np
import pandas as pd
import yfinance as yf
import joblib

os.chdir(r"E:\Python\python_youtube\project")

try:
    import json
    with open('approved_universe.json', 'r') as f:
        UNIVERSE = json.load(f)
except:
    UNIVERSE = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS"]

BENCHMARK = "^NSEI"
TOP_N = 10
MOM_PERIOD = 252
NIFTY_SMA_PERIOD = 200
START_CAPITAL = 5_00_000.0
ROUND_TRIP_COST = 0.0035
STCG_RATE = 0.20
WARMUP_DATE = "2013-01-01"
END_DATE = "2024-01-01"

print(f"Loading Models...")
scaler = joblib.load('scaler.pkl')
rf_model = joblib.load('rf_sniper_model.pkl')

def get_data(ticker):
    df = yf.download(ticker, start=WARMUP_DATE, end=END_DATE, progress=False)
    if hasattr(df.columns, "droplevel"):
        try: df.columns = df.columns.droplevel("Ticker")
        except: df.columns = df.columns.droplevel(-1)
    df.dropna(inplace=True)
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    return df

print("Downloading Data...")
dfs = {}
valid_tickers = []
for sym in UNIVERSE:
    df = get_data(sym)
    if not df.empty and len(df) > 500:
        dfs[sym] = df['Close']
        valid_tickers.append(sym)

nifty_df = get_data(BENCHMARK)
nifty_close = nifty_df['Close']

common_dates = nifty_close.index
for sym in valid_tickers:
    common_dates = common_dates.intersection(dfs[sym].index)

prices = pd.DataFrame(index=common_dates)
for sym in valid_tickers:
    prices[sym] = dfs[sym].loc[common_dates]

nifty_aligned = nifty_close.loc[common_dates]

# Precompute ML Probabilities for ALL stocks across ALL dates
print("Precomputng ML Features & Probabilities...")
prob_df = pd.DataFrame(index=common_dates, columns=valid_tickers)

for sym in valid_tickers:
    p = prices[sym]
    
    delta = p.diff()
    up = delta.clip(lower=0)
    down = -1 * delta.clip(upper=0)
    rs = up.ewm(com=13, adjust=False).mean() / down.ewm(com=13, adjust=False).mean()
    rsi_14 = 100 - (100 / (1 + rs))
    
    ema12 = p.ewm(span=12, adjust=False).mean()
    ema26 = p.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    macd_signal = macd.ewm(span=9, adjust=False).mean()
    macd_hist = macd - macd_signal
    
    log_ret = np.log(p / p.shift(1))
    hv_20 = log_ret.rolling(window=20).std() * np.sqrt(252) * 100
    
    sma_200 = p.rolling(window=200).mean()
    dist_sma_200 = ((p - sma_200) / sma_200) * 100
    
    # Bundle features
    feats = pd.DataFrame({
        'rsi': rsi_14, 'macd': macd, 'sig': macd_signal,
        'hist': macd_hist, 'hv': hv_20, 'dist': dist_sma_200
    })
    
    # Get valid mask where all features exist
    valid_mask = feats.notna().all(axis=1)
    if valid_mask.sum() > 0:
        X = feats[valid_mask].values
        X_scaled = scaler.transform(X)
        probs = rf_model.predict_proba(X_scaled)[:, 1]
        prob_df.loc[valid_mask, sym] = probs
    
prob_df.fillna(0.0, inplace=True)

# Regime & Momentum arrays
nifty_sma = nifty_aligned.rolling(NIFTY_SMA_PERIOD).mean()
regime_bull = (nifty_aligned > nifty_sma).astype(int)
mom_252 = prices.pct_change(periods=MOM_PERIOD)

def simulate(threshold):
    freq_days = 63
    start_eval_idx = MOM_PERIOD + 1
    cash = START_CAPITAL
    portfolio = {} 
    
    equity_curve = []
    days_since_rebalance = freq_days
    
    max_equity = START_CAPITAL
    max_dd = 0.0
    trade_count = 0

    for i in range(start_eval_idx, len(common_dates)):
        # BUG FIX (HR-7): Old code used regime_bull.iloc[i] — i.e. today's
        # NIFTY close to decide today's trades. That's look-ahead bias; a live
        # system can't know today's closing regime until market close.
        # Fix: use the PREVIOUS day's regime signal (i-1) for causal decisions.
        bull = regime_bull.iloc[i-1]
        days_since_rebalance += 1
        
        current_eq = cash
        for sym, pos in portfolio.items():
            current_eq += pos['shares'] * prices[sym].iloc[i]
            
        equity_curve.append(current_eq)
        max_equity = max(max_equity, current_eq)
        if max_equity > 0:
            dd = (max_equity - current_eq) / max_equity * 100
            max_dd = max(max_dd, dd)
        
        if not bull:
            if portfolio:
                for sym, pos in list(portfolio.items()):
                    exit_p = prices[sym].iloc[i]
                    val = pos['shares'] * exit_p
                    cost = val * (ROUND_TRIP_COST / 2)
                    cash += (val - cost)
                    gain = (exit_p - pos['entry_price']) * pos['shares'] - cost
                    if gain > 0: cash -= (gain * STCG_RATE)
                    trade_count += 1
                portfolio.clear()
            continue
            
        if days_since_rebalance >= freq_days:
            days_since_rebalance = 0
            row_mom = mom_252.iloc[i-1].dropna()
            
            if len(row_mom) < 5: continue
            
            # Extract ML prob thresholding
            row_prob = prob_df.iloc[i-1]
            
            # Rank strictly by momentum
            ranked_all = row_mom.sort_values(ascending=False).index.tolist()
            
            # Veto via ML
            approved = []
            for sym in ranked_all:
                if row_prob.get(sym, 0.0) >= threshold:
                    approved.append(sym)
                if len(approved) == TOP_N:
                    break
                    
            top_stocks = approved
            
            # Sell
            for sym in list(portfolio.keys()):
                if sym not in top_stocks:
                    pos = portfolio[sym]
                    exit_p = prices[sym].iloc[i]
                    val = pos['shares'] * exit_p
                    cost = val * (ROUND_TRIP_COST / 2)
                    cash += (val - cost)
                    gain = (exit_p - pos['entry_price']) * pos['shares'] - cost
                    if gain > 0: cash -= (gain * STCG_RATE)
                    del portfolio[sym]
                    trade_count += 1
            
            # Buy
            est_value = cash
            for sym, pos in portfolio.items():
                est_value += pos['shares'] * prices[sym].iloc[i]
                
            if len(top_stocks) > 0:
                target_per_stock = est_value / TOP_N # Notice we split by TOP_N to retain cash if slots are empty
                
                for sym in top_stocks:
                    current_val = portfolio[sym]['shares'] * prices[sym].iloc[i] if sym in portfolio else 0
                    delta_val = target_per_stock - current_val
                    
                    if delta_val > 0:
                        buy_price = prices[sym].iloc[i]
                        cf = 1.0 + (ROUND_TRIP_COST/2)
                        stb = int(delta_val / (buy_price * cf))
                        if stb > 0:
                            bc = stb * buy_price * cf
                            if cash >= bc:
                                cash -= bc
                                if sym in portfolio:
                                    os, op = portfolio[sym]['shares'], portfolio[sym]['entry_price']
                                    ns, np_ = os+stb, ((os*op)+(stb*buy_price))/(os+stb)
                                    portfolio[sym] = {'shares': ns, 'entry_price': np_}
                                else:
                                    portfolio[sym] = {'shares': stb, 'entry_price': buy_price}
                                trade_count += 1
                                
                    elif delta_val < 0:
                        sell_val = abs(delta_val)
                        sell_price = prices[sym].iloc[i]
                        sts = int(sell_val / sell_price)
                        if sym in portfolio and sts > 0:
                            pos = portfolio[sym]
                            sts = min(sts, pos['shares'])
                            val = sts * sell_price
                            cost = val * (ROUND_TRIP_COST/2)
                            cash += (val - cost)
                            gain = (sell_price - pos['entry_price']) * sts - cost
                            if gain > 0: cash -= (gain * STCG_RATE)
                            pos['shares'] -= sts
                            if pos['shares'] <= 0: del portfolio[sym]
                            trade_count += 1

    final_eq = cash
    for sym, pos in portfolio.items():
        final_eq += pos['shares'] * prices[sym].iloc[-1]
    
    total_ret = ((final_eq / START_CAPITAL) - 1) * 100
    
    eq_series = pd.Series(equity_curve)
    daily_returns = eq_series.pct_change().dropna()
    std_daily_ret = daily_returns.std()
    
    if std_daily_ret > 0:
        annualized_ret = (1 + daily_returns.mean()) ** 252 - 1
        sharpe = (annualized_ret - 0.07) / (std_daily_ret * np.sqrt(252))
    else:
        sharpe = 0.0
        
    return sharpe, max_dd, total_ret, trade_count

print("\nExecuting Optimization Sweep...")
results = []
for t in np.arange(0.50, 0.66, 0.02):
    print(f"Testing Threshold: {t:.2f}")
    sr, dd, ret, tr = simulate(t)
    results.append({"Threshold": round(t, 2), "Sharpe": sr, "MaxDD": dd, "Return": ret, "Trades": tr})

df_res = pd.DataFrame(results)
print("\n" + "="*50)
print(" 🚀 ML PROBABILITY THRESHOLD SWEEP (35 STOCKS)")
print("="*50)
print(df_res.to_string(index=False))

best = df_res.loc[df_res['Sharpe'].idxmax()]
print("\n" + "="*50)
print(f" ✅ OPTIMAL THRESHOLD: {best['Threshold']}")
print(f" Highest Sharpe: {best['Sharpe']:.2f} | Returns: {best['Return']:.2f}%")
print("="*50)

df_res.to_csv(r"C:\Users\JENIL\.gemini\antigravity\brain\a294983a-b7af-43bd-b67c-f427fc6c2434\ml_opt_summary.csv", index=False)
with open(r"C:\Users\JENIL\.gemini\antigravity\brain\a294983a-b7af-43bd-b67c-f427fc6c2434\ml_opt_report.md", "w", encoding="utf-8") as f:
    f.write("## 🚀 ML Probability Threshold Sweep (35 Stocks Filtered)\n\n")
    f.write(df_res.to_markdown(index=False))
    f.write(f"\n\n### ✅ OPTIMAL THRESHOLD: **{best['Threshold']}**\n")
    f.write(f"- Highest Sharpe: **{best['Sharpe']:.2f}**\n")
    f.write(f"- Returns: **{best['Return']:.2f}%**\n")
