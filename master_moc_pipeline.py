import os
import json
import time
from datetime import datetime, timezone, timedelta
from live_costs import cost_of as execution_cost
import pandas as pd
import numpy as np
import yfinance as yf
import joblib

from runtime_utils import configure_utf8, safe_load_json, safe_write_json

configure_utf8()

# Suppress warnings for cleaner output
import warnings
warnings.filterwarnings('ignore')

# ─── PATHS ──────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
UNIVERSE_FILE = os.path.join(SCRIPT_DIR, "approved_universe.json")
MODEL_FILE = os.path.join(SCRIPT_DIR, "rf_champion_v2.joblib")
SCALER_FILE = os.path.join(SCRIPT_DIR, "scaler_v2.joblib")
FEATURES_FILE = os.path.join(SCRIPT_DIR, "model_features.json")
TRADES_FILE = os.path.join(SCRIPT_DIR, "paper_trades.json")
EXTENDED_CACHE_DIR = os.path.join(SCRIPT_DIR, "extended_data_cache")

# ─── CONFIG ──────────────────────────────────────────────────────────
MOC_EXECUTION_LIMIT = 5  # Execute top 5 strongest setups

def print_header(title: str):
    print("\n" + "=" * 60)
    print(f" 🚀 {title} - {datetime.now().strftime('%H:%M:%S IST')}")
    print("=" * 60)

# ==============================================================================
# PHASE 1: THE SOCIAL SHIELD (Runs at 3:00 PM)
# ==============================================================================
def run_phase_1():
    print_header("PHASE 1: THE SOCIAL SHIELD")
    try:
        import social_sentiment
        print("  [1/1] Executing run_social_pipeline()...")
        # Run social scraper, finbert scoring, and update blacklist
        social_sentiment.run_social_pipeline(test_mode=False)
        print("  ✅ Social Shield executed successfully.")
    except ImportError:
        print("  ⚠️ social_sentiment.py not found. Skipping Phase 1.")
    except AttributeError:
        # Fallback if run_social_pipeline doesn't exist but we can run main
        print("  ⚠️ run_social_pipeline not found. Calling main()...")
        social_sentiment.main()
        print("  ✅ Social Shield executed successfully.")

# ==============================================================================
# PHASE 2: INTRADAY DATA FETCH (Runs at 3:15 PM)
# ==============================================================================
def get_macro_data():
    """Fetch current intraday macro data"""
    macro_tickers = {
        'india_vix': '^INDIAVIX',
        'usdinr': 'INR=X',
        'brent_crude': 'BZ=F',
        'nifty': '^NSEI'
    }
    
    macro_dict = {}
    print("  [1/4] Fetching Macro Indicators...")
    for name, tkr in macro_tickers.items():
        try:
            df = yf.download(tkr, period='5d', progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.droplevel('Ticker')
            df.dropna(inplace=True)
            
            if name == 'india_vix':
                # Use T-1 for macro indicators
                macro_dict['india_vix'] = df['Close'].iloc[-2] if len(df) >= 2 else df['Close'].iloc[-1]
            elif name == 'usdinr':
                macro_dict['usdinr'] = df['Close'].iloc[-2] if len(df) >= 2 else df['Close'].iloc[-1]
            elif name == 'brent_crude':
                # % change for crude (T-1)
                df['pct_chg'] = df['Close'].pct_change() * 100
                macro_dict['brent_crude_pct_chg'] = df['pct_chg'].iloc[-2] if len(df) >= 2 else 0.0
            elif name == 'nifty':
                # For regime check, we can use latest price
                nifty_close = df['Close'].iloc[-1]
                # Try to get 200 SMA
                df_long = yf.download(tkr, period='1y', progress=False)
                if isinstance(df_long.columns, pd.MultiIndex):
                    df_long.columns = df_long.columns.droplevel('Ticker')
                sma_200 = df_long['Close'].rolling(200).mean().iloc[-1] if len(df_long) >= 200 else nifty_close
                macro_dict['nifty_close'] = nifty_close
                macro_dict['nifty_sma200'] = sma_200
        except Exception as e:
            print(f"    ⚠️ Failed to fetch {name}: {e}")
            macro_dict[name] = 0.0 # fallback
            
    return macro_dict

def calculate_technical_features(ticker: str) -> dict:
    """Fetch 1d yfinance data and calculate technical features."""
    try:
        df = yf.download(ticker, period='1y', progress=False)
        if df.empty:
            return {}
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.droplevel('Ticker')
        df.dropna(inplace=True)
        if len(df) < 250:
            return {}

        current_price = df['Close'].iloc[-1]
        
        # RSI 14
        delta = df['Close'].diff()
        up = delta.clip(lower=0)
        down = -1 * delta.clip(upper=0)
        ema_up = up.ewm(com=13, adjust=False).mean()
        ema_down = down.ewm(com=13, adjust=False).mean()
        rs = ema_up / ema_down
        rsi = 100 - (100 / (1 + rs))
        
        # MACD (12, 26, 9)
        ema12 = df['Close'].ewm(span=12, adjust=False).mean()
        ema26 = df['Close'].ewm(span=26, adjust=False).mean()
        macd = ema12 - ema26
        macd_signal = macd.ewm(span=9, adjust=False).mean()
        macd_hist = macd - macd_signal
        
        # HV_20
        log_ret = np.log(df['Close'] / df['Close'].shift(1))
        hv_20 = log_ret.rolling(window=20).std() * np.sqrt(252) * 100
        
        # Dist SMA 200
        sma_200 = df['Close'].rolling(window=200).mean()
        dist_sma_200 = ((df['Close'] - sma_200) / sma_200) * 100
        
        # volume_ratio_20d
        vol_20d = df['Volume'].rolling(window=20).mean()
        vol_ratio = df['Volume'] / vol_20d
        
        # price_to_52w_high
        high_52w = df['Close'].rolling(window=252).max()
        p2h = df['Close'] / high_52w

        # Get Sector
        try:
            info = yf.Ticker(ticker).info
            sector = info.get('sector', 'Unknown')
        except:
            sector = 'Unknown'

        # Get delivery_pct T-1 and Z-score
        delivery_zscore = np.nan
        clean_ticker = ticker.replace('.NS', '').replace('.BO', '')
        pq_path = os.path.join(EXTENDED_CACHE_DIR, f"{clean_ticker}.parquet")
        if os.path.exists(pq_path):
            try:
                bhav = pd.read_parquet(pq_path)
                if 'delivery_pct' in bhav.columns:
                    # Roll 20-day mean/std for Z-score calculation
                    deliv = bhav['delivery_pct'].dropna()
                    if len(deliv) >= 20:
                        rolling_mean = deliv.rolling(20).mean().iloc[-1]
                        rolling_std = deliv.rolling(20).std().iloc[-1]
                        last_val = deliv.iloc[-1]
                        if rolling_std > 0:
                            delivery_zscore = (last_val - rolling_mean) / rolling_std
                        else:
                            delivery_zscore = 0.0
            except Exception as e:
                pass
                
        return {
            'RSI_14': rsi.iloc[-2],
            'MACD_Hist': macd_hist.iloc[-2],
            'HV_20': hv_20.iloc[-2],
            'Dist_SMA_200': dist_sma_200.iloc[-2],
            'volume_ratio_20d': vol_ratio.iloc[-2],
            'price_to_52w_high': p2h.iloc[-2],
            'sector': sector,
            'current_price': current_price
        }
    except Exception as e:
        print(f"    ⚠️ Failed feature engineering for {ticker}: {e}")
        return {}

def run_phase_2(universe: list):
    print_header("PHASE 2: INTRADAY DATA FETCH (~3:15 PM)")
    
    macro_data = get_macro_data()
    
    print("  [2/4] Processing Tickers & Feature Engineering...")
    feature_store = {}
    prices = {}
    
    for tkr in universe:
        feat = calculate_technical_features(tkr)
        if feat:
            # Combine macro and tech
            feat.update(macro_data)
            feature_store[tkr] = feat
            prices[tkr] = feat['current_price']
            
    print(f"  ✅ Intraday Fetch Complete. Gathered data for {len(feature_store)}/{len(universe)} stocks.")
    return feature_store, prices, macro_data

# ==============================================================================
# PHASE 3: ML INFERENCE (Runs at ~3:20 PM)
# ==============================================================================
def determine_regime_threshold(macro_data: dict) -> float:
    """
    V2 Sniper Thresholds:
    CHOP: 0.64 (Baseline)
    BULL: 0.59
    BEAR/VIX: 0.69
    """
    base_threshold = 0.64
    
    vix = macro_data.get('india_vix', 15)
    nifty = macro_data.get('nifty_close', 0)
    sma200 = macro_data.get('nifty_sma200', 0)
    
    # Fail-safe (highest priority): a VIX of <=0 or a missing benchmark means the
    # macro fetch failed — run_phase_1 falls back to 0.0. Bias to the defensive
    # threshold instead of trusting a VIX of 0 as a "calm" market.
    if not vix or vix <= 0 or sma200 <= 0:
        return 0.69

    # VIX override (Highest priority)
    if vix > 20:
        return 0.69
        
    # Bull Regime
    if nifty > (sma200 * 1.01):
        return 0.59
        
    # Bear Regime
    if nifty < (sma200 * 0.99):
        return 0.69
        
    # Chop Regime (Near SMA)
    return base_threshold

def run_phase_3(feature_store: dict, macro_data: dict):
    print_header("PHASE 3: ML INFERENCE (~3:20 PM)")
    
    if not os.path.exists(MODEL_FILE) or not os.path.exists(SCALER_FILE):
        print("  ❌ Model or Scaler not found. Cannot run inference.")
        return {}
        
    try:
        model = joblib.load(MODEL_FILE)
        scaler = joblib.load(SCALER_FILE)
        model_features = safe_load_json(FEATURES_FILE, {"features": []})['features']
    except Exception as e:
        print(f"  ❌ Error loading model components: {e}")
        return {}
        
    threshold = determine_regime_threshold(macro_data)
    print(f"  🧠 Target Threshold determined: {threshold} (VIX: {macro_data.get('india_vix', 0):.1f})")
    
    predictions = {}
    
    for tkr, feats in feature_store.items():
        # Build vector exactly matching model_features.json
        vector = []
        for col in model_features:
            if col.startswith('sector_'):
                expected_sector = col.replace('sector_', '')
                vector.append(1.0 if feats.get('sector') == expected_sector else 0.0)
            else:
                vector.append(feats.get(col, 0.0))
                
        # Fill NaNs
        vector = [0.0 if np.isnan(v) else v for v in vector]
        
        # Predict
        try:
            scaled_v = scaler.transform([vector])
            proba = model.predict_proba(scaled_v)[0][1]
            predictions[tkr] = proba
        except Exception as e:
            print(f"    ⚠️ Failed prediction for {tkr}: {e}")
            
    # Filter by threshold
    buy_signals = {tkr: prob for tkr, prob in predictions.items() if prob >= threshold}
    print(f"  🎯 Found {len(buy_signals)} passing base inference threshold (>= {threshold})")
    return buy_signals

# ==============================================================================
# PHASE 4: EXECUTION SIMULATION (Logs before 3:30 PM)
# ==============================================================================
def execute_trades(buy_signals: dict, prices: dict):
    print_header("PHASE 4: MOC EXECUTION SIMULATION")

    # NLP Risk Analyst is Shadow Mode only. Do not veto XGBoost buy signals here.
    print("  [1/3] Shadow Mode: skipping legacy sentiment/LLM vetoes.")
    approved_setups = dict(buy_signals)
    print(f"  ✅ Execution candidates: {len(approved_setups)} stocks")
    
    if not approved_setups:
        print("  📭 No trades to execute today.")
        return

    # 2. Position Sizing Limits (Top 5)
    print(f"  [2/3] Sorting by Conviction & Limiting to Top {MOC_EXECUTION_LIMIT}...")
    sorted_setups = sorted(approved_setups.items(), key=lambda x: x[1], reverse=True)
    final_execution_list = sorted_setups[:MOC_EXECUTION_LIMIT]
    
    # 3. Write to paper_trades.json
    print("  [3/3] Simulating MOC Orders...")
    
    trades_data = safe_load_json(
        TRADES_FILE,
        {"cash": 100000.0, "positions": {}, "trade_history": []},
        create_if_missing=True,
    )
        
    today_str = datetime.now().strftime('%Y-%m-%d')
    trades_executed = 0
    
    for tkr, prob in final_execution_list:
        price = prices.get(tkr)
        if not price:
            print(f"    ⚠️ No price for {tkr}, skipping.")
            continue
            
        print(f"    🟢 MOC BUY: {tkr} at {price:.2f} (Confidence: {prob:.4f})")
        
        # Sizing read `cash` but nothing ever decremented it, so this could buy
        # without limit — every trade sized off the same untouched balance.
        cash = float(trades_data.get('cash', 0) or 0)
        position_size = cash * 0.05
        shares = int(position_size / price)
        cost = shares * price
        cost += execution_cost(cost, "buy")
        if shares <= 0 or cost > cash:
            print(f"    ⏭️  {tkr}: insufficient cash (need ₹{cost:,.0f}, "
                  f"have ₹{cash:,.0f})")
            continue
        trades_data['cash'] = cash - cost
        
        trade_record = {
            "action": "BUY",
            "symbol": tkr,
            "shares": shares,
            "entry_price": float(price),
            "pnl": 0.0,
            "strategy": "MOC_SNIPER",
            "confidence": float(prob),
            "date": today_str
        }
        
        trades_data["trade_history"].append(trade_record)
        # This assigned unconditionally, so an existing Pool A holding — the
        # GOLDBEES/EBBETF0430 defensive rotation, say — was overwritten by a
        # MOC_SNIPER record and its share count destroyed. paper_trades.json is
        # shared with paper_trader.py.
        if tkr in trades_data["positions"]:
            print(f"    ⏭️  {tkr}: already held by "
                  f"{trades_data['positions'][tkr].get('strategy', 'another strategy')}"
                  f" — not overwriting")
            trades_data['cash'] = cash          # undo the debit above
            trades_data["trade_history"].pop()
            continue
        trades_data["positions"][tkr] = {
            "shares": shares,
            "entry_price": float(price),
            "strategy": "MOC_SNIPER",
            "entry_date": today_str
        }
        
        trades_executed += 1
        
    trades_data['last_rebalance'] = today_str
    
    safe_write_json(TRADES_FILE, trades_data)
        
    print(f"  ✅ MOC Execution Pipeline Complete! Executed {trades_executed} trades.")

# ==============================================================================
# MAIN ORCHESTRATOR
# ==============================================================================
if __name__ == "__main__":
    print("\n" + "="*80)
    print(" ⚡ QUANT SNIPER - MASTER MOC PIPELINE")
    print("="*80)
    
    # Load Universe
    try:
        universe = safe_load_json(UNIVERSE_FILE, [])
        if isinstance(universe, dict):
            universe = universe.get("tickers", universe.get("symbols", []))
    except Exception as e:
        print(f"❌ Failed to load universe: {e}")
        exit(1)
        
    # Phase 1
    run_phase_1()
    
    # Phase 2
    feature_store, prices, macro_data = run_phase_2(universe)
    
    # Phase 3
    buy_signals = run_phase_3(feature_store, macro_data)
    
    # Phase 4
    if buy_signals:
        execute_trades(buy_signals, prices)
    else:
        print("  📭 No baseline buy signals. Skipping Phase 4.")

    # This printed SUCCESSFULLY unconditionally and exited 0 — including when
    # every ticker returned {} and nothing was scored, which is the "pipeline
    # that succeeds with nothing in it" failure this project has hit before.
    # Zero signals can be legitimate; an empty feature store cannot.
    scored = len(feature_store) if feature_store else 0
    if scored == 0:
        print(f"\n❌ MASTER PIPELINE FAILED: 0 of {len(universe)} tickers produced "
              f"features. Nothing was evaluated.")
        exit(1)

    print(f"\n✅ MASTER PIPELINE RUN COMPLETED — {scored}/{len(universe)} tickers "
          f"scored, {len(buy_signals)} buy signal(s).")
