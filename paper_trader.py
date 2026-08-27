"""
paper_trader.py — Quant Sniper Paper Trading Simulator (Dynamic EMA-50 Engine)
══════════════════════════════════════════════════════════════════════════════
BULL Regime (NIFTY > EMA-50): Execute Momentum v5 ML logic
BEAR Regime (NIFTY < EMA-50): Execute Mean Reversion v2 logic

Run via: Windows Task Scheduler daily or periodically
"""

import json
import os
import sys
from datetime import datetime
from live_costs import cost_of as execution_cost
import yfinance as yf
import pandas as pd
import numpy as np
import time
from execution_router import route_dummy_order
from regime_manager import get_regime
from state_validator import validate_state_before_trading
from runtime_utils import configure_utf8, safe_load_json, safe_write_json, trading_halted, drawdown_halt, risk_setting

# NLP Risk Analyst is Shadow Mode only; execution does not call sentiment vetoes.
SENTIMENT_ENGINE_OK = False


def get_position_size_multiplier():
    return 1.0

configure_utf8()

# ─── Constants ──────────────────────────────────────────────
CAPITAL = 500000

# Regime
NIFTY_EMA_PERIOD = 50

# Momentum Parameters (BULL)
HALF_KELLY = 0.3162
MAX_PER_SECTOR = 2
TOP_N = 6

# MR Parameters (BEAR)
MR_UNIVERSE = ['POWERGRID', 'HDFCBANK', 'BRITANNIA', 'MARUTI', 'HINDUNILVR', 'NESTLEIND']
MR_MAX_POSITIONS = 2
MR_RSI_PERIOD = 14
MR_RSI_ENTRY_MAX = 40  # Proxy: RSI < 40 indicates entry
MR_RSI_EXIT = 55
MR_SL_PCT = 0.05
MR_TIME_EXIT_DAYS = 15

TRADES_FILE = "paper_trades.json"
LOG_FILE = "paper_trading_log.txt"
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(SCRIPT_DIR, "data_cache")

MANUAL_EXCLUDE = ['PAYTM', 'ZOMATO', 'NYKAA', 'POLICYBZR', 'FSNCRECA']

# ─── NIFTY 200 Universe (Momentum) ──────────────────────────
try:
    _uni = safe_load_json(os.path.join(SCRIPT_DIR, 'approved_universe.json'), [])
    if isinstance(_uni, dict):
        _uni = _uni.get("tickers", _uni.get("symbols", []))
    NIFTY_200_STOCKS = [s.replace('.NS', '') for s in _uni]
except Exception as e:
    print(f"⚠️ Failed to load approved_universe.json: {e}")
    NIFTY_200_STOCKS = ["RELIANCE", "TCS", "HDFCBANK", "INFY"]

# BUG FIX (M7): Removed local SECTOR_MAP (130 entries) — centralised in sector_map.py.
# The local map had entries inconsistent with other strategy files.
from sector_map import SECTOR_MAP, MAX_PER_SECTOR


# ─── File I/O ───────────────────────────────────────────────
BACKUP_FILE = TRADES_FILE + ".bak"

def _fresh_portfolio():
    """Return a clean starting portfolio dict."""
    return {
        "cash": CAPITAL,
        "positions": {},
        "trade_history": [],
        "last_rebalance": None
    }

def load_portfolio():
    # HOTFIX C4: Guard against corrupted / truncated JSON.
    # Try primary file first, then backup, then clean init.
    for path in (TRADES_FILE, BACKUP_FILE):
        if os.path.exists(path):
            try:
                data = safe_load_json(path, None, create_if_missing=False)
                if not isinstance(data, dict):
                    raise ValueError("portfolio JSON is not an object")
                if path == BACKUP_FILE:
                    print(f"  ⚠️  Primary {TRADES_FILE} corrupt — loaded from backup {BACKUP_FILE}")
                return data
            except (ValueError, KeyError) as e:
                print(f"  ⚠️  Could not parse {path}: {e}")
                continue
    print("  ⚠️  No valid portfolio file found — initialising fresh portfolio")
    return _fresh_portfolio()

def save_portfolio(portfolio):
    # HOTFIX C2: Atomic write — write to .tmp then os.replace() so a crash
    # mid-write never leaves the primary file truncated / empty.
    safe_write_json(TRADES_FILE, portfolio)
    try:
        import shutil
        shutil.copy2(TRADES_FILE, BACKUP_FILE)
    except Exception:
        pass  # backup is best-effort; primary write already succeeded

# ─── Market Data ────────────────────────────────────────────
# Regime is now centralised → see regime_manager.py

def check_anomaly_block(sym):
    """Check anomalies.json for CRITICAL (5 days) or HIGH (3 days) flags."""
    try:
        if os.path.exists("anomalies.json"):
            import json
            with open("anomalies.json", "r") as f:
                history = json.load(f)
            from datetime import datetime, timedelta
            now = datetime.now()
            cutoff_high = (now - timedelta(days=3)).strftime("%Y-%m-%d")
            cutoff_crit = (now - timedelta(days=5)).strftime("%Y-%m-%d")
            
            for h in history:
                if h.get('stock') == sym:
                    sev = h.get('severity')
                    dt = h.get('date', "")
                    if sev == 'CRITICAL' and dt >= cutoff_crit:
                        return "CRITICAL"
                    if sev == 'HIGH' and dt >= cutoff_high:
                        return "HIGH"
    except Exception:
        pass
    return None

def get_current_price(ticker):
    """Fetch latest closing price from yfinance."""
    try:
        df = yf.download(ticker + '.NS', period='5d', auto_adjust=True, progress=False)
        if hasattr(df.columns, "droplevel"):
            try:
                df.columns = df.columns.droplevel("Ticker")
            except KeyError:
                df.columns = df.columns.droplevel(-1)
        return float(df['Close'].iloc[-1])
    except Exception:
        return None

# A cached bar older than this is refetched. get_momentum_rankings scores
# Close[-1] / Close[-252], so a stale cache ranks the universe on a 12-month
# move that ended months ago and then buys at a live price.
MAX_CACHE_AGE_DAYS = int(os.getenv("POOL_A_MAX_CACHE_AGE_DAYS", "5"))


def get_stock_data(ticker, period='1y'):
    cache_file = os.path.join(CACHE_DIR, f"{ticker}.csv")
    if os.path.exists(cache_file):
        try:
            df = pd.read_csv(cache_file, index_col=0, parse_dates=True)
            needed = {"Open", "High", "Low", "Close"}
            if needed.issubset(set(df.columns)):
                df = df[list(needed)]
                df.dropna(inplace=True)
                if df.index.tz is not None:
                    df.index = df.index.tz_localize(None)
                # Recency. This returned any cache with >50 rows and NEVER
                # checked its date. All 458 files in data_cache/ are stamped
                # 2026-03-20, so the next quarterly rebalance (2026-10-05) would
                # have ranked momentum on data ending five months earlier and
                # filled at live prices — stale signal, fresh fill.
                # pool_b_scanner bypasses this cache outright for exactly this
                # reason; Pool A never got the same treatment.
                if len(df) > 50:
                    try:
                        age = (datetime.now().date() - df.index[-1].date()).days
                    except Exception:
                        age = None
                    if age is None or age <= MAX_CACHE_AGE_DAYS:
                        return df
                    print(f"  ⚠️  {ticker}: cached data is {age} days old "
                          f"(> {MAX_CACHE_AGE_DAYS}); refetching")
        except Exception:
            pass
    try:
        df = yf.download(ticker + '.NS', period=period, auto_adjust=True, progress=False)
        if hasattr(df.columns, "droplevel"):
            try:
                df.columns = df.columns.droplevel("Ticker")
            except KeyError:
                df.columns = df.columns.droplevel(-1)
        df.dropna(inplace=True)
        if df.index.tz is not None:
            df.index = df.index.tz_localize(None)
        return df
    except Exception:
        return None

def calc_rsi(series, period=14):
    delta = series.diff()
    up = delta.clip(lower=0)
    down = -delta.clip(upper=0)
    ema_up = up.ewm(com=period-1, adjust=False).mean()
    ema_down = down.ewm(com=period-1, adjust=False).mean()
    rs = ema_up / ema_down
    return 100 - (100 / (1 + rs))

def notify_trade_close(sym, pos, exit_price, exit_reason):
    try:
        from notifier import send_telegram_alert
        buy_price = pos['entry_price']
        pnl_pct = ((exit_price - buy_price) / buy_price) * 100
        
        drivers_text = ""
        if 'rationale' in pos and pos['rationale'] != 'N/A':
            drivers = pos['rationale'].replace('Driven by: ', '')
            drivers_text = f" | Drivers: {drivers}"
            
        msg = f"🔴 POOL A EXECUTION: SELL {sym} @ ₹{exit_price:.2f} | P&L: {pnl_pct:+.2f}%{drivers_text}"
        send_telegram_alert(msg)
    except Exception as e:
        print(f"  ⚠️ Could not send Telegram alert for {sym}: {e}")

# ─── Momentum Logic (BULL) ──────────────────────────────────
def get_momentum_rankings():
    scores = {}
    filtered_uni = [s for s in NIFTY_200_STOCKS if s not in MANUAL_EXCLUDE]
    print(f"  Scanning {len(filtered_uni)} stocks...")
    for i, sym in enumerate(filtered_uni):
        if (i + 1) % 50 == 0:
            print(f"    ...processed {i+1}/{len(filtered_uni)}")
        df = get_stock_data(sym)
        if df is None or len(df) < 200:
            continue
        try:
            ret = (float(df['Close'].iloc[-1]) / float(df['Close'].iloc[-252]) - 1) * 100
            vol = float(df['Close'].pct_change().std()) * 100
            sector = SECTOR_MAP.get(sym, "OTHER")
            if vol > 0:
                scores[sym] = {'return': ret, 'vol': vol, 'sector': sector}
        except Exception:
            pass
    print(f"  Scored {len(scores)} stocks with valid data")
    ranked = sorted(scores.items(), key=lambda x: x[1]['return'], reverse=True)
    return ranked

def execute_momentum(portfolio, ml_threshold=0.60):
    print("\n📈 EXECUTING MOMENTUM LOGIC (BULL REGIME)")

    # BUG FIX (HR-4): 63-day throttle lives here now — NOT in run_rebalance().
    # This way BEAR → Gold/Debt defensive rotation always fires immediately,
    # even if we haven't reached the 63-day Momentum rebalance window yet.
    last_reb = portfolio.get('last_rebalance')
    if last_reb is not None:
        try:
            today_str = datetime.now().strftime('%Y-%m-%d')
            b_days = np.busday_count(last_reb, today_str)
            if b_days < 63:
                print(f"⏳ [MOMENTUM THROTTLE] Skipping re-rank. Only {b_days}/63 trading days since {last_reb}. Holding current positions.")
                return portfolio
        except Exception as e:
            print(f"⚠️ Timer check failed: {e}. Executing rebalance safely.")

    # 1. Rebuild the target portfolio and cross-match
    ranked = get_momentum_rankings()
    
    # Sector cap
    sector_capped = []
    sc = {}
    for sym, data in ranked:
        sec = data['sector']
        if sc.get(sec, 0) >= MAX_PER_SECTOR: continue
        sector_capped.append((sym, data))
        sc[sec] = sc.get(sec, 0) + 1
        if len(sector_capped) >= 15: break

    # Sentiment & Anomaly checking
    import joblib
    try:
        scaler = joblib.load(os.path.join(SCRIPT_DIR, 'scaler_v2.joblib'))
        rf_model = joblib.load(os.path.join(SCRIPT_DIR, 'rf_champion_v2.joblib'))
    except Exception as e:
        print(f"  ⚠️ ML Models not found: {e}. Veto logic skipped.")
        rf_model = None

    # ── Load dynamic feature list (backward-compatible) ──────────────
    # model_features.json is written by ml_model_train.py when a new model is promoted.
    # If it doesn't exist, fall back to the old hardcoded 6-feature list.
    _model_features_path = os.path.join(SCRIPT_DIR, "model_features.json")
    LEGACY_FEATURES = ['RSI_14', 'MACD', 'MACD_Signal', 'MACD_Hist', 'HV_20', 'Dist_SMA_200']
    try:
        with open(_model_features_path, encoding='utf-8') as _mf:
            _required_features = json.load(_mf).get("features", LEGACY_FEATURES)
        print(f"  🧠 Model expects {len(_required_features)} features (from model_features.json)")
    except Exception:
        _required_features = LEGACY_FEATURES
        print(f"  🧠 Using legacy 6-feature list (model_features.json not found)")

    # ── Pre-fetch macro data once (shared across all stocks) ─────────
    # Only fetch if the model requires macro features
    _macro_needed = set(_required_features) & {'india_vix', 'sp500_pct_chg', 'usdinr', 'brent_crude_pct_chg'}
    _macro_cache = {}
    if _macro_needed:
        _macro_tickers = {
            'india_vix': '^INDIAVIX', 'sp500_pct_chg': '^GSPC',
            'usdinr': 'INR=X', 'brent_crude_pct_chg': 'BZ=F'
        }
        for _mname in _macro_needed:
            try:
                _mraw = yf.download(_macro_tickers[_mname], period='5d', progress=False)
                if isinstance(_mraw.columns, pd.MultiIndex):
                    _mraw.columns = _mraw.columns.droplevel("Ticker")
                _mraw.dropna(inplace=True)
                if _mname in ('sp500_pct_chg', 'brent_crude_pct_chg'):
                    # Use T-1: yesterday's % change
                    _pct = _mraw['Close'].pct_change() * 100
                    _macro_cache[_mname] = float(_pct.iloc[-2]) if len(_pct) >= 2 else 0.0
                elif _mname == 'india_vix':
                    # Use T-1: yesterday's VIX close
                    _macro_cache[_mname] = float(_mraw['Close'].iloc[-2]) if len(_mraw) >= 2 else 15.0
                elif _mname == 'usdinr':
                    # Use T-1: yesterday's USD/INR close
                    _macro_cache[_mname] = float(_mraw['Close'].iloc[-2]) if len(_mraw) >= 2 else 83.0
            except Exception as _me:
                print(f"    ⚠️ Macro fetch failed for {_mname}: {_me}")
                _macro_cache[_mname] = 0.0  # Safe fallback
        print(f"  🌍 Macro features loaded: {_macro_cache}")

    approved = []
    for sym, data in sector_capped:
        # Sentiment/LLM vetoes are disabled in Shadow Mode.
        blocked = check_anomaly_block(sym)
        if blocked:
            print(f"    ❌ {sym} blocked by recent {blocked} severity anomaly")
            continue
                
        # ML AI VETO — Dynamic Feature Computation
        passes_ml = True
        if rf_model is not None:
            df_ml = get_stock_data(sym, period='1y')
            if df_ml is not None and not df_ml.empty and len(df_ml) > 200:
                try:
                    # ── Compute all stock-specific indicators ──────────
                    delta = df_ml['Close'].diff()
                    up = delta.clip(lower=0)
                    down = -1 * delta.clip(upper=0)
                    rs = up.ewm(com=13, adjust=False).mean() / down.ewm(com=13, adjust=False).mean()
                    rsi_14 = 100 - (100 / (1 + rs))
                    
                    ema12 = df_ml['Close'].ewm(span=12, adjust=False).mean()
                    ema26 = df_ml['Close'].ewm(span=26, adjust=False).mean()
                    macd = ema12 - ema26
                    macd_signal = macd.ewm(span=9, adjust=False).mean()
                    macd_hist = macd - macd_signal
                    
                    log_ret = np.log(df_ml['Close'] / df_ml['Close'].shift(1))
                    hv_20 = log_ret.rolling(window=20).std() * np.sqrt(252) * 100
                    
                    sma_200 = df_ml['Close'].rolling(window=200).mean()
                    dist_sma_200 = ((df_ml['Close'] - sma_200) / sma_200) * 100

                    # Volume ratio: today vs 20-day average (T-1 = use second-to-last)
                    vol_ratio_20d = df_ml['Volume'] / df_ml['Volume'].rolling(window=20, min_periods=1).mean()

                    # Price to 52-week high (T-1)
                    price_to_52w = df_ml['Close'] / df_ml['Close'].rolling(window=252, min_periods=1).max()

                    # ── Build feature vector using T-1 values (second-to-last row) ──
                    # T-1 lag: use iloc[-2] for features (yesterday's values predict today)
                    _feat_map = {
                        'RSI_14':              float(rsi_14.iloc[-2]),
                        'MACD':                float(macd.iloc[-2]),
                        'MACD_Signal':         float(macd_signal.iloc[-2]),
                        'MACD_Hist':           float(macd_hist.iloc[-2]),
                        'HV_20':               float(hv_20.iloc[-2]),
                        'Dist_SMA_200':        float(dist_sma_200.iloc[-2]),
                        'volume_ratio_20d':    float(vol_ratio_20d.iloc[-2]),
                        'price_to_52w_high':   float(price_to_52w.iloc[-2]),
                        'delivery_pct':        np.nan,  # Bhavcopy-only — not available live
                    }
                    # Add macro features from pre-fetched cache
                    _feat_map.update(_macro_cache)

                    # Fetch Sector via yfinance to match training data
                    try:
                        info = yf.Ticker(sym).info
                        sector = info.get('sector', 'Unknown')
                    except Exception:
                        sector = 'Unknown'
                        
                    for feature_name in _required_features:
                        if feature_name.startswith('sector_'):
                            _feat_map[feature_name] = 1.0 if feature_name == f"sector_{sector}" else 0.0

                    # Assemble the feature vector in the exact order the model expects
                    feat_values = []
                    for fname in _required_features:
                        val = _feat_map.get(fname, np.nan)
                        feat_values.append(val)

                    features = np.array([feat_values])

                    if np.isnan(features).any():
                        # Identify which features are NaN
                        nan_feats = [_required_features[i] for i, v in enumerate(feat_values) if np.isnan(v)]
                        print(f"    ❌ {sym} vetoed: NaN ML Features ({', '.join(nan_feats)})")
                        passes_ml = False
                    else:
                        feats_scaled = scaler.transform(features)
                        prob_buy = rf_model.predict_proba(feats_scaled)[0, 1]

                        # ── Log prediction for accuracy tracking ──────────
                        try:
                            from model_accuracy_tracker import log_prediction
                            log_prediction(
                                symbol=sym,
                                predicted="BUY" if prob_buy >= ml_threshold else "HOLD",
                                rf_probability=round(float(prob_buy), 4),
                                features_dict={k: round(v, 4) if not np.isnan(v) else None for k, v in zip(_required_features, feat_values)},
                                entry_price=float(df_ml['Close'].iloc[-1])
                            )
                        except Exception:
                            pass  # non-critical — don't block trading

                        # ── Show rolling accuracy alongside confidence ────
                        try:
                            _mh = json.load(open(os.path.join(SCRIPT_DIR, "model_health.json")))
                            _acc = _mh.get("accuracy_5d_30pred", "N/A")
                            print(f"    📊 RF Confidence: {prob_buy*100:.1f}% | 30-pred Accuracy: {_acc}%")
                        except Exception:
                            print(f"    📊 RF Confidence: {prob_buy*100:.1f}%")

                        if prob_buy < ml_threshold:
                            print(f"    ❌ {sym} AI Veto: {prob_buy*100:.1f}% confidence < {ml_threshold*100:.1f}%")
                            passes_ml = False
                        else:
                            top_idx = np.argsort(rf_model.feature_importances_)[-3:][::-1]
                            data['rationale'] = f"Driven by: {', '.join([_required_features[i] for i in top_idx])}"
                except Exception as e:
                    print(f"    ⚠️ ML computation failed for {sym}: {e}")
                    passes_ml = False
            else:
                passes_ml = False
                    
        if passes_ml:
            approved.append((sym, data))
            print(f"    ✅ {sym} approved")
            
        if len(approved) == TOP_N: break
        
    if not approved:
        print("  ⚠️ No stocks approved — staying in cash")
        return portfolio

    # BUG FIX (HR-3): Sizing was based only on portfolio['cash'] — after any
    # prior sells the unrealised holdings were excluded, shrinking allocations
    # systematically. Correct: compute Total Equity = Cash + mark-to-market
    # value of every currently-open position, then apply Half-Kelly on that.
    holdings_value = 0.0
    for open_sym, open_pos in portfolio['positions'].items():
        live_price = get_current_price(open_sym)
        if live_price:
            holdings_value += live_price * open_pos['shares']
        else:
            holdings_value += open_pos['entry_price'] * open_pos['shares']  # fallback
    total_equity = portfolio['cash'] + holdings_value
    print(f"  💼 Total Equity for sizing: ₹{total_equity:,.0f}  (Cash ₹{portfolio['cash']:,.0f} + Holdings ₹{holdings_value:,.0f})")

    # ── Fear & Greed position size adjustment ────────────────────────────────
    fg_multiplier = get_position_size_multiplier()
    if fg_multiplier < 1.0:
        print(f"  📐 Fear & Greed multiplier: {fg_multiplier:.2f}× (reducing allocations)")

    # Inverse-vol sizing
    total_inv_vol = sum(1/d['vol'] for _, d in approved if d['vol'] > 0)
    # HOTFIX C3: Guard against division by zero if all approved stocks
    # have vol == 0 or were filtered out.  Log and abort the buy phase
    # gracefully so sells already executed are not left dangling.
    if total_inv_vol <= 0:
        print("  ⚠️  [HOTFIX C3] total_inv_vol is zero — cannot compute weights. Skipping buy phase.")
        return portfolio
    target_positions = {}
    for sym, data in approved:
        weight = (1/data['vol']) / total_inv_vol
        allocation = total_equity * HALF_KELLY * weight * fg_multiplier  # ← Equity × Kelly × weight × F&G adj
        price = get_current_price(sym)
        if price:
            shares = int(allocation / price)
            if shares >= 1:
                target_positions[sym] = {
                    'shares': shares,
                    'entry_price': price,
                    'allocation': round(weight * 100, 1),
                    'sector': data['sector'],
                    'strategy': 'MOM',
                    'rationale': data.get('rationale', 'N/A'),
                    'entry_date': datetime.now().strftime('%Y-%m-%d')
                }

    # Execute sells
    to_sell = set(portfolio['positions'].keys()) - set(target_positions.keys())
    for sym in to_sell:
        pos = portfolio['positions'][sym]
        price = get_current_price(sym)
        if price:
            proceeds = price * pos['shares']
            fee = execution_cost(proceeds, "sell")
            pnl = (price - pos['entry_price']) * pos['shares'] - fee
            portfolio['cash'] += proceeds - fee
            portfolio['trade_history'].append({
                'action': 'SELL', 'symbol': sym, 'shares': pos['shares'],
                'entry_price': pos['entry_price'], 'exit_price': price,
                'pnl': round(pnl, 2), 'reason': 'MOM_REBALANCE',
                'rationale': pos.get('rationale', 'N/A'),
                'date': datetime.now().strftime('%Y-%m-%d')
            })
            print(f"  📤 SELL {sym}: {pos['shares']} shares @ ₹{price:.2f} | P&L: ₹{pnl:.2f}")
            route_dummy_order(sym, "SELL", pos['shares'])   # ← Dummy broker log
            notify_trade_close(sym, pos, price, 'MOM_REBALANCE')
            del portfolio['positions'][sym]
        else:
            # BUG FIX (C5): Previously the position silently leaked — it stayed
            # in the portfolio forever with cash never credited. Now we log a
            # warning and leave it for the next rebalance to retry.
            print(f"  ⚠️  SELL SKIPPED {sym}: could not fetch price. Position retained for next run.")

    # Execute buys
    to_buy = set(target_positions.keys()) - set(portfolio['positions'].keys())
    for sym in to_buy:
        if sym in MANUAL_EXCLUDE: continue
        pos = target_positions[sym]
        notional = pos['shares'] * pos['entry_price']
        # Pool A charged NOTHING to trade while Pool B charged 10bps and the
        # daily sheet 40bps, so the two pools' equity curves were never
        # comparable — with each other or with any backtest. Rates now come from
        # broker_fee_config_assumptions.csv via live_costs, which no live module
        # read before today.
        fee = execution_cost(notional, "buy")
        cost = notional + fee
        portfolio['cash'] -= cost
        portfolio['positions'][sym] = pos
        portfolio['trade_history'].append({
            'action': 'BUY', 'symbol': sym, 'shares': pos['shares'],
            'entry_price': pos['entry_price'], 'pnl': 0, 'strategy': 'MOM',
            'rationale': pos.get('rationale', 'N/A'),
            'date': datetime.now().strftime('%Y-%m-%d'),
            'ml_threshold_used': ml_threshold
        })
        print(f"  📥 BUY  {sym}: {pos['shares']} shares @ ₹{pos['entry_price']:.2f} | {pos['sector']} | Alloc: {pos['allocation']}%")
        route_dummy_order(sym, "BUY", pos['shares'])   # ← Dummy broker log
        try:
            from notifier import send_telegram_alert
            drivers = pos.get('rationale', 'N/A').replace('Driven by: ', '')
            send_telegram_alert(f"🟢 POOL A EXECUTION: BUY {sym} @ ₹{pos['entry_price']:.2f} | Drivers: {drivers}")
        except Exception: pass

    return portfolio

# ─── Bear Regime: Gold / Debt Rotation ──────────────────────
# 70% GOLDBEES.NS + 30% EBBETF0430.NS
# Exits automatically when BULL regime is detected on next run.
# ─────────────────────────────────────────────────────────────
GOLD_DEBT_ALLOC = {
    "GOLDBEES":   0.70,   # 70% — Gold ETF (safe haven)
    "EBBETF0430": 0.30,   # 30% — Bharat Bond 2030 (debt)
}
GOLD_DEBT_TICKERS = {
    "GOLDBEES":   "GOLDBEES.NS",
    "EBBETF0430": "EBBETF0430.NS",
}

def get_etf_price(ns_ticker):
    """Fetch latest closing price for a full .NS ETF ticker."""
    try:
        df = yf.download(ns_ticker, period='5d', auto_adjust=True, progress=False)
        if hasattr(df.columns, "droplevel"):
            try:
                df.columns = df.columns.droplevel("Ticker")
            except KeyError:
                df.columns = df.columns.droplevel(-1)
        df.dropna(inplace=True)
        if df.empty:
            return None
        return float(df['Close'].iloc[-1])
    except Exception as e:
        print(f"  ⚠️  Could not fetch price for {ns_ticker}: {e}")
        return None


def check_etf_entry(sym, ns_ticker):
    """
    Smart entry filter for safe-haven ETFs before deploying bear-regime capital.

    GOLDBEES (Gold ETF):
      — Skip if RSI-14 > 75  → Gold is overbought; chasing a peak is risky.
      — Skip if Price < SMA-20 → Gold itself is in a short-term downtrend.
      Both conditions must fail to block entry (either one alone = skip).

    EBBETF0430 (Bharat Bond 2030 — Debt ETF):
      Bond price and interest rates move INVERSELY:
        Rising rates → bond prices fall → ETF in downtrend → bad time to buy debt.
      Proxy: Price < SMA-20  signals a rising-rate environment.
      Confirmed by: RSI-14 < 40  (selling pressure on the bond ETF).
      Both conditions needed together to block (more conservative gate).

    Returns:
      (approved: bool, reason: str)
    If data is insufficient or fetch fails → approve by default (fail-open)
    so a network hiccup never silently holds cash during a crash.
    """
    try:
        df = yf.download(ns_ticker, period='3mo', auto_adjust=True, progress=False)
        if hasattr(df.columns, "droplevel"):
            try:
                df.columns = df.columns.droplevel("Ticker")
            except KeyError:
                df.columns = df.columns.droplevel(-1)
        df.dropna(inplace=True)

        if len(df) < 20:
            return True, "Insufficient history — approved by default"

        # ── Common indicators ─────────────────────────────────────
        price  = float(df['Close'].iloc[-1])
        sma20  = float(df['Close'].rolling(20).mean().iloc[-1])
        rsi    = float(calc_rsi(df['Close'], period=14).iloc[-1])

        # ── GOLDBEES filter ───────────────────────────────────────
        if sym == 'GOLDBEES':
            if rsi > 75:
                return False, (
                    f"RSI {rsi:.1f} > 75 — Gold overbought. "
                    f"Holding this 70% tranche in cash."
                )
            if price < sma20:
                return False, (
                    f"Price ₹{price:.2f} < SMA-20 ₹{sma20:.2f} — "
                    f"Gold in short-term downtrend. Holding cash."
                )
            return True, f"RSI {rsi:.1f} | Price ₹{price:.2f} > SMA-20 ₹{sma20:.2f} — Gold entry OK ✅"

        # ── EBBETF0430 filter (interest rate proxy) ───────────────
        if sym == 'EBBETF0430':
            # Rising rates = bond prices fall = ETF below SMA-20 AND RSI < 40
            if price < sma20 and rsi < 40:
                return False, (
                    f"Price ₹{price:.2f} < SMA-20 ₹{sma20:.2f} AND RSI {rsi:.1f} < 40 — "
                    f"Rising-rate environment detected. Skipping debt ETF, holding cash."
                )
            return True, (
                f"Price ₹{price:.2f} vs SMA-20 ₹{sma20:.2f} | RSI {rsi:.1f} — "
                f"Debt ETF entry OK ✅"
            )

        # Unknown symbol — approve by default
        return True, "No specific filter configured — approved by default"

    except Exception as e:
        # Fail-open: a fetch error should not silently block capital deployment
        return True, f"Filter check failed ({e}) — approved by default"

def execute_gold_debt_rotation(portfolio):
    """
    BEAR regime handler: rotates all equity into
    70% GOLDBEES.NS + 30% EBBETF0430.NS.

    Steps:
    1. Liquidate any non-ETF equity positions.
    2. Liquidate existing ETF lots (clean slate re-buy for correct sizing).
    3. Buy GOLDBEES + EBBETF0430 at target weights from available cash.
    """
    print("\n🛡️  BEAR REGIME — DEPLOYING GOLD/DEBT ROTATION")
    print("    Allocation: 70% GOLDBEES.NS + 30% EBBETF0430.NS")

    etf_symbols  = set(GOLD_DEBT_ALLOC.keys())
    today_str    = datetime.now().strftime('%Y-%m-%d')

    # Step 1: Dump all non-ETF positions (momentum, MR, etc.)
    for sym in list(portfolio['positions'].keys()):
        if sym in etf_symbols:
            continue
        pos   = portfolio['positions'][sym]
        price = get_current_price(sym)
        if price:
            proceeds = price * pos['shares']
            fee = execution_cost(proceeds, "sell")
            pnl = (price - pos['entry_price']) * pos['shares'] - fee
            portfolio['cash'] += proceeds - fee
            portfolio['trade_history'].append({
                'action':      'SELL',
                'symbol':      sym,
                'shares':      pos['shares'],
                'entry_price': pos['entry_price'],
                'exit_price':  price,
                'pnl':         round(pnl, 2),
                'reason':      'BEAR_REGIME_DUMP → Gold/Debt rotation',
                'rationale':   pos.get('rationale', 'N/A'),
                'date':        today_str,
            })
            print(f"  📤 DUMP {sym}: {pos['shares']} sh @ ₹{price:.2f} | P&L: ₹{pnl:.2f}")
            route_dummy_order(sym, "SELL", pos['shares'])   # ← Dummy broker log
            notify_trade_close(sym, pos, price, 'BEAR_REGIME_DUMP')
            del portfolio['positions'][sym]

    # Step 2 & 3: Rebalance ETFs (Top-up) to avoid daily clean-slate whipsawing
    total_equity = portfolio['cash']
    for sym, pos in portfolio['positions'].items():
        ticker_sym = GOLD_DEBT_TICKERS[sym] if sym in etf_symbols else sym
        price = get_etf_price(ticker_sym) if sym in etf_symbols else get_current_price(sym)
        total_equity += pos['shares'] * (price or pos['entry_price'])

    for sym, weight in GOLD_DEBT_ALLOC.items():
        ticker = GOLD_DEBT_TICKERS[sym]
        target_value = total_equity * weight
        
        pos = portfolio['positions'].get(sym)
        price = get_etf_price(ticker)
        if not price:
            print(f"  ⚠️  {ticker} price unavailable — skipping")
            continue
            
        current_shares = pos['shares'] if pos else 0
        current_value = current_shares * price
        
        # Smart entry filter
        approved, reason = check_etf_entry(sym, ticker)
        label = "GOLDBEES (Gold)" if sym == "GOLDBEES" else "EBBETF0430 (Debt)"
        
        # Only buy if we are short on allocation and entry is approved
        # We enforce a ₹1,000 threshold to prevent annoying micro-trades every day
        if target_value > current_value and approved:
            buy_value = min(target_value - current_value, portfolio['cash'])
            
            if buy_value > 1000:
                # Size against what is left AFTER the fee, not before it.
                # buy_value is already capped at cash so shares * price fits, but
                # execution_cost is then added ON TOP, so the order costs more than
                # the balance and cash goes negative. Across the 1,387-day replay
                # that happened on 22 days, worst -Rs 769.34. A real broker rejects
                # the order; paper trading books it silently.
                fee_rate = (execution_cost(buy_value, "buy") / buy_value) if buy_value else 0.0
                shares = int((buy_value / (1 + fee_rate)) / price)
                if shares > 0:
                    print(f"  🔍 {label} filter: {reason}")
                    cost = shares * price + execution_cost(shares * price, "buy")
                    portfolio['cash'] -= cost
                    
                    if pos:
                        old_cost = pos['shares'] * pos['entry_price']
                        new_shares = pos['shares'] + shares
                        pos['entry_price'] = (old_cost + cost) / new_shares
                        pos['shares'] = new_shares
                    else:
                        portfolio['positions'][sym] = {
                            'shares':      shares,
                            'entry_price': price,
                            'sector':      'GOLD_DEBT',
                            'strategy':    'BEAR_ETF',
                            'allocation':  round(weight * 100, 1),
                            'entry_date':  today_str,
                        }
                        
                    portfolio['trade_history'].append({
                        'action':      'BUY',
                        'symbol':      sym,
                        'shares':      shares,
                        'entry_price': price,
                        'pnl':         0,
                        'strategy':    'BEAR_ETF',
                        'reason':      f"BEAR rotation {int(weight*100)}% (Top-up)",
                        'date':        today_str,
                    })
                    print(f"  📥 BUY  {sym} ({ticker}): {shares} sh @ ₹{price:.2f} | Cost: ₹{cost:,.2f}")
                    route_dummy_order(sym, "BUY", shares)
                    try:
                        from notifier import send_telegram_alert
                        send_telegram_alert(f"🟡 POOL A DEFENSE: BUY {sym} @ ₹{price:.2f} | Weight: {weight*100:.0f}%")
                    except Exception: pass
        
        elif not approved and not pos:
            print(f"  🚫 {label} SKIPPED — {reason}")
            print(f"     ↳ Holding cash for this tranche")

    print(f"  💰 Remaining cash after ETF buys: ₹{portfolio['cash']:,.2f}")
    return portfolio


# ─── Main Execution ─────────────────────────────────────────
def _pool_a_risk_pass(portfolio):
    """Pool A daily risk pass — all opt-in and safe-by-default:
      - per-position stop-loss on MOMENTUM names via POOL_A_STOP_PCT
        (e.g. "0.20" = sell a position that is >=20% below its entry),
      - equity high-water mark + drawdown kill switch via MAX_DRAWDOWN_PCT,
      - manual kill switch via TRADING_HALTED.

    Stop-losses are applied immediately. Returns (halted, reason): when halted,
    run_rebalance skips NEW deployment (momentum re-rank / gold-debt rotation),
    but names already exited by stops stay exited. With NO env flags set this is a
    no-op returning (False, "") without any extra price fetches. Defensive
    gold/debt ETF holdings are never stopped out.
    """
    halted, reason = trading_halted()
    # env OR the dashboard control file, env wins. Previously these read the env
    # only, so the two sliders in the override drawer wrote runtime_control.json
    # and nothing ever read them back — they silently did nothing.
    stop_pct = risk_setting("pool_a_stop_pct", "POOL_A_STOP_PCT") or 0.0
    dd_limit = risk_setting("max_drawdown_pct", "MAX_DRAWDOWN_PCT") or 0.0
    if not halted and not stop_pct and not dd_limit:
        return False, ""  # nothing active — no behaviour change, no extra fetches

    equity = float(portfolio.get("cash", 0.0))
    unpriced: list[str] = []
    for sym in list(portfolio["positions"].keys()):
        pos = portfolio["positions"][sym]
        entry = float(pos.get("entry_price", 0.0) or 0.0)
        shares = pos.get("shares", 0)

        # This was `get_current_price(sym) or entry`, marking a position at its
        # own entry price whenever the fetch failed. That made the stop-loss
        # below mathematically unable to fire — loss = (entry-entry)/entry = 0,
        # for every position, on every data outage — and fed a fabricated equity
        # to the drawdown killswitch. A price you do not have is not a price
        # equal to what you paid. Live now: paper_trades.json positions carry
        # "current_price": null.
        price = get_current_price(sym)
        if not price:
            unpriced.append(sym)
            equity += entry * shares      # carried at cost, and flagged below
            continue
        equity += price * shares
        is_defensive = pos.get("strategy") == "BEAR_ETF" or sym in GOLD_DEBT_ALLOC
        if stop_pct > 0 and price > 0 and entry > 0 and not is_defensive:
            loss = (price - entry) / entry
            if loss <= -stop_pct:
                proceeds = price * shares
                fee = execution_cost(proceeds, "sell")
                pnl = (price - entry) * shares - fee
                portfolio["cash"] += proceeds - fee
                portfolio["trade_history"].append({
                    "action": "SELL", "symbol": sym, "shares": shares,
                    "entry_price": entry, "exit_price": price, "pnl": round(pnl, 2),
                    "reason": f"STOP_LOSS {loss * 100:.1f}% <= -{stop_pct * 100:.0f}%",
                    "rationale": pos.get("rationale", "N/A"),
                    "date": datetime.now().strftime("%Y-%m-%d"),
                })
                print(f"  🛑 STOP-LOSS {sym}: {shares} sh @ ₹{price:.2f} "
                      f"| {loss * 100:+.1f}% | P&L: ₹{pnl:.2f}")
                route_dummy_order(sym, "SELL", shares)
                del portfolio["positions"][sym]

    # An equity number containing positions carried at cost is not a mark, and
    # the drawdown killswitch must not act on it — in either direction. It would
    # under-report the fall (hiding a breach) and could set a high-water mark
    # that never existed. Say so and skip, rather than halting or clearing on a
    # number we know is wrong.
    if unpriced:
        print(f"  ⚠️  {len(unpriced)} position(s) could not be priced "
              f"({', '.join(unpriced[:5])}{'...' if len(unpriced) > 5 else ''}); "
              f"carried at cost. Stop-loss skipped for them and the drawdown "
              f"check is not run on a partial mark.")
        return halted, reason

    portfolio["peak_equity"] = round(max(float(portfolio.get("peak_equity", 0) or 0), equity), 2)
    if not halted:
        dd_halt, dd_reason = drawdown_halt(equity, portfolio["peak_equity"])
        if dd_halt:
            halted, reason = True, dd_reason
    return halted, reason


def run_rebalance():
    # === STATE VALIDATION GATE ===
    print("\n🔍 Pre-trade State Validation...")
    if not validate_state_before_trading("."):
        print("❌ STATE VALIDATION FAILED - Aborting trade execution!")
        print("Review validation_report_*.json for details")
        return False  # Abort trading
    
    print("✅ State validation passed - Proceeding with rebalance\n")

    print(f"\n{'='*65}")
    print(f"PAPER TRADING DYNAMIC REBALANCE — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"{'='*65}")

    portfolio = load_portfolio()
    
    # Pool A daily risk pass: opt-in per-position stop-loss + kill switch.
    # Safe-by-default: no-op unless POOL_A_STOP_PCT / MAX_DRAWDOWN_PCT / TRADING_HALTED is set.
    halted, halt_reason = _pool_a_risk_pass(portfolio)

    # BUG FIX (HR-4): The old 63-day guard lived HERE and called return,
    # which blocked Gold/Debt defensive rotation during a BEAR regime switch.
    # The throttle has been moved into execute_momentum() so only Momentum
    # re-ranking is postponed. Regime detection and BEAR defense always run.

    # Step 0: NIFTY 200-SMA Regime (Single Source of Truth → regime_manager.py)
    r      = get_regime()
    is_bull    = r["is_bull"]
    nifty_close = r["nifty"]
    sma200      = r["sma200"]
    regime = "BULL 🟢" if is_bull else "BEAR 🔴"
    print(f"  NIFTY: ₹{nifty_close:,.0f} | 200-SMA: ₹{sma200:,.0f} | {regime} ({r['gap_pct']:+.2f}%)")

    # VIX override and Hysteresis Threshold Logic
    vix_close = 15.0 # default if fetch fails
    try:
        df_vix = yf.download("^INDIAVIX", period="5d", progress=False)
        if not df_vix.empty:
            vix_val = df_vix['Close'].iloc[-1]
            vix_close = float(vix_val.item() if hasattr(vix_val, 'item') else vix_val)
    except Exception as e:
        print(f"  ⚠️ Could not fetch VIX: {e}")

    if vix_close > 20:
        ml_threshold = 0.69
        thresh_label = f"{ml_threshold} (VIX OVERRIDE > 20)"
    elif nifty_close > (sma200 * 1.01):
        ml_threshold = 0.59
        thresh_label = f"{ml_threshold} (BULL)"
    elif nifty_close < (sma200 * 0.99):
        ml_threshold = 0.69
        thresh_label = f"{ml_threshold} (BEAR)"
    else:
        ml_threshold = 0.64
        thresh_label = f"{ml_threshold} (CHOP)"
        
    print(f"  Dynamic ML Threshold: {thresh_label} | VIX: {vix_close:.1f}")

    # Branch logic based on regime
    if halted:
        print(f"  ⛔ Pool A deployment blocked — {halt_reason}. "
              f"Momentum/rotation skipped (stop-losses already applied above).")
    elif is_bull:
        # ── BULL: first liquidate any defensive ETF holdings ────────────────
        etf_symbols = set(GOLD_DEBT_ALLOC.keys())
        for sym in list(portfolio['positions'].keys()):
            if sym in etf_symbols or portfolio['positions'][sym].get('strategy') == 'BEAR_ETF':
                pos    = portfolio['positions'][sym]
                ticker = GOLD_DEBT_TICKERS.get(sym, sym + '.NS')
                price  = get_etf_price(ticker) or get_current_price(sym)
                if price:
                    proceeds = price * pos['shares']
                    fee = execution_cost(proceeds, "sell")
                    pnl = (price - pos['entry_price']) * pos['shares'] - fee
                    portfolio['cash'] += proceeds - fee
                    portfolio['trade_history'].append({
                        'action':      'SELL',
                        'symbol':      sym,
                        'shares':      pos['shares'],
                        'entry_price': pos['entry_price'],
                        'exit_price':  price,
                        'pnl':         round(pnl, 2),
                        'reason':      'BULL_REGIME → handoff to momentum',
                        'rationale':   pos.get('rationale', 'N/A'),
                        'date':        datetime.now().strftime('%Y-%m-%d'),
                    })
                    print(f"  📤 EXIT ETF {sym}: {pos['shares']} sh @ ₹{price:.2f} | P&L: ₹{pnl:.2f}")
                    route_dummy_order(sym, "SELL", pos['shares'])   # ← Dummy broker log
                    del portfolio['positions'][sym]
        portfolio = execute_momentum(portfolio, ml_threshold=ml_threshold)
    else:
        portfolio = execute_gold_debt_rotation(portfolio)

    portfolio['last_rebalance'] = datetime.now().strftime('%Y-%m-%d')
    save_portfolio(portfolio)

    # Print summary
    print(f"\n📈 PORTFOLIO SUMMARY")
    print(f"Cash: ₹{portfolio['cash']:,.2f}")
    total_value = portfolio['cash']
    for sym, pos in portfolio['positions'].items():
        price = get_current_price(sym) or pos['entry_price']
        value = price * pos['shares']
        pnl = (price - pos['entry_price']) * pos['shares']
        total_value += value
        strat_badge = "[MR]" if pos.get('strategy') == 'MR' else "[MOM]"
        print(f"  {strat_badge} {sym:12s}: {pos['shares']} sh @ ₹{price:.2f} | Value: ₹{value:,.2f} | P&L: ₹{pnl:,.2f}")

    print(f"\nTotal Portfolio Value: ₹{total_value:,.2f}")
    print(f"Return vs Starting Capital: {((total_value/CAPITAL)-1)*100:.2f}%")

    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(f"\n{datetime.now()} — Rebalance complete ({regime})\n")
        f.write(f"Portfolio Value: ₹{total_value:,.2f} | Cash: ₹{portfolio['cash']:,.2f}\n")

if __name__ == "__main__":
    # run_rebalance returns False when state validation fails and it aborts,
    # but nothing turned that into an exit code — so the Windows scheduled
    # task recorded a clean success on a run that traded nothing and knew it.
    sys.exit(0 if run_rebalance() is not False else 1)
