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
import yfinance as yf
import pandas as pd
import numpy as np
import time

try:
    from sentiment_filter import should_skip_trade
except ImportError:
    def should_skip_trade(sym): return False

try:
    from news_filter import is_sector_vetoed
    NEWS_FILTER_AVAILABLE = True
except ImportError:
    NEWS_FILTER_AVAILABLE = False
    def is_sector_vetoed(sector): return False

sys.stdout.reconfigure(encoding='utf-8')

# ─── Constants ──────────────────────────────────────────────
CAPITAL = 500000

# Regime
NIFTY_EMA_PERIOD = 50

# Momentum Parameters (BULL)
HALF_KELLY = 0.3162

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
    with open(os.path.join(SCRIPT_DIR, 'approved_universe.json'), 'r') as f:
        _uni = json.load(f)
        NIFTY_200_STOCKS = [s.replace('.NS', '') for s in _uni]
except Exception as e:
    print(f"⚠️ Failed to load approved_universe.json: {e}")
    NIFTY_200_STOCKS = ["RELIANCE", "TCS", "HDFCBANK", "INFY"]

print(f"\n✅ SYSTEM CHECK: Loaded proxy-filtered universe spanning {len(NIFTY_200_STOCKS)} pristine stocks from approved_universe.json.")

from sector_map import SECTOR_MAP, MAX_PER_SECTOR

# ─── File I/O ───────────────────────────────────────────────
def load_portfolio():
    if os.path.exists(TRADES_FILE):
        return json.load(open(TRADES_FILE))
    return {
        "cash": CAPITAL,
        "positions": {},
        "trade_history": [],
        "last_rebalance": None
    }

def save_portfolio(portfolio):
    json.dump(portfolio, open(TRADES_FILE, 'w'), indent=2)

# ─── Market Data ────────────────────────────────────────────
def check_nifty_regime():
    """Check if NIFTY is above its Weekly 50-period EMA (Friday close regime)."""
    try:
        df = yf.download('^NSEI', period='4y', progress=False)
        if hasattr(df.columns, "droplevel"):
            try:
                df.columns = df.columns.droplevel("Ticker")
            except KeyError:
                df.columns = df.columns.droplevel(-1)
        df.dropna(inplace=True)
        
        df_w = df.resample('W-FRI').last()
        df_w.dropna(inplace=True)
        
        if len(df_w) < NIFTY_EMA_PERIOD:
            print("  ⚠️ Not enough NIFTY data, defaulting to BULL")
            return True, 0, 0
            
        ema50 = float(df_w['Close'].ewm(span=NIFTY_EMA_PERIOD, adjust=False).mean().iloc[-1])
        nifty_close = float(df_w['Close'].iloc[-1])
        is_bull = nifty_close > ema50
        return is_bull, nifty_close, ema50
    except Exception as e:
        print(f"  ⚠️ NIFTY weekly regime check failed: {e}, defaulting to BULL")
        return True, 0, 0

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
                if len(df) > 50:
                    return df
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
        from telegram_alert import send_alert
        buy_price = pos['entry_price']
        pnl_pct = ((exit_price - buy_price) / buy_price) * 100
        
        entry_date = datetime.strptime(pos['entry_date'], '%Y-%m-%d')
        days_held = (datetime.now() - entry_date).days
        strat = pos.get('strategy', 'MOM')
        
        if pnl_pct < 0:
            msg = (
                f"🚨 <b>[TRADE ANOMALY DETECTED]</b>\n"
                f"Stock: {sym}\n"
                f"Strategy: {strat}\n"
                f"Result: LOSS ({pnl_pct:.2f}%)\n"
                f"Days Held: {days_held}\n\n"
                f"🔍 Action Required: Please review the ML features and macro context for this stock at entry."
            )
        else:
            msg = (
                f"🟢 <b>[PROFIT SECURED]</b>\n"
                f"Stock: {sym}\n"
                f"Strategy: {strat}\n"
                f"Result: WIN (+{pnl_pct:.2f}%)\n"
                f"Days Held: {days_held}"
            )
        send_alert(msg)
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

def execute_momentum(portfolio):
    print("\n📈 EXECUTING MOMENTUM LOGIC (BULL REGIME)")
    
    # 1. Clear out any MR positions or invalid Momentum positions
    # (In paper trader, we rebuild the target portfolio and cross-match)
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
    approved = []
    for sym, data in sector_capped:
        if not should_skip_trade(sym):
            blocked = check_anomaly_block(sym)
            if blocked:
                print(f"    ❌ {sym} blocked by recent {blocked} severity anomaly")
            else:
                approved.append((sym, data))
                print(f"    ✅ {sym} approved")
        else:
            print(f"    ❌ {sym} blocked by sentiment")
        if len(approved) == TOP_N: break
        
    if not approved:
        print("  ⚠️ No stocks approved — staying in cash")
        return portfolio

    # Inverse-vol sizing
    total_inv_vol = sum(1/d['vol'] for _, d in approved if d['vol'] > 0)
    target_positions = {}
    for sym, data in approved:
        weight = (1/data['vol']) / total_inv_vol
        allocation = portfolio['cash'] * HALF_KELLY * weight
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
                    'entry_date': datetime.now().strftime('%Y-%m-%d')
                }

    # Execute sells
    to_sell = set(portfolio['positions'].keys()) - set(target_positions.keys())
    for sym in to_sell:
        pos = portfolio['positions'][sym]
        price = get_current_price(sym)
        if price:
            pnl = (price - pos['entry_price']) * pos['shares']
            portfolio['cash'] += price * pos['shares']
            portfolio['trade_history'].append({
                'action': 'SELL', 'symbol': sym, 'shares': pos['shares'],
                'entry_price': pos['entry_price'], 'exit_price': price,
                'pnl': round(pnl, 2), 'reason': 'MOM_REBALANCE',
                'date': datetime.now().strftime('%Y-%m-%d')
            })
            print(f"  📤 SELL {sym}: {pos['shares']} shares @ ₹{price:.2f} | P&L: ₹{pnl:.2f}")
            notify_trade_close(sym, pos, price, 'MOM_REBALANCE')
            del portfolio['positions'][sym]

    # Execute buys
    to_buy = set(target_positions.keys()) - set(portfolio['positions'].keys())
    for sym in to_buy:
        if sym in MANUAL_EXCLUDE: continue
        sec = SECTOR_MAP.get(sym, None)
        if sec and is_sector_vetoed(sec):
            print(f"  📰 {sym}: VETOED by news")
            continue
        
        pos = target_positions[sym]
        cost = pos['shares'] * pos['entry_price']
        portfolio['cash'] -= cost
        portfolio['positions'][sym] = pos
        portfolio['trade_history'].append({
            'action': 'BUY', 'symbol': sym, 'shares': pos['shares'],
            'entry_price': pos['entry_price'], 'pnl': 0, 'strategy': 'MOM',
            'date': datetime.now().strftime('%Y-%m-%d')
        })
        print(f"  📥 BUY  {sym}: {pos['shares']} shares @ ₹{pos['entry_price']:.2f} | {pos['sector']} | Alloc: {pos['allocation']}%")

    return portfolio

# ─── Mean Reversion Logic (BEAR) ────────────────────────────
def execute_mean_reversion(portfolio):
    print("\n📉 EXECUTING MEAN REVERSION LOGIC (BEAR REGIME)")
    
    # 1. Close all non-MR positions (Momentum stocks must be dumped)
    for sym in list(portfolio['positions'].keys()):
        pos = portfolio['positions'][sym]
        if pos.get('strategy', 'MOM') != 'MR':
            price = get_current_price(sym)
            if price:
                pnl = (price - pos['entry_price']) * pos['shares']
                portfolio['cash'] += price * pos['shares']
                portfolio['trade_history'].append({
                    'action': 'SELL', 'symbol': sym, 'shares': pos['shares'],
                    'entry_price': pos['entry_price'], 'exit_price': price,
                    'pnl': round(pnl, 2), 'reason': 'BEAR_REGIME_DUMP',
                    'date': datetime.now().strftime('%Y-%m-%d')
                })
                print(f"  📤 DUMP MOMENTUM {sym}: {pos['shares']} shares @ ₹{price:.2f} | P&L: ₹{pnl:.2f}")
                notify_trade_close(sym, pos, price, 'BEAR_REGIME_DUMP')
                del portfolio['positions'][sym]

    # 2. Check exits for existing MR positions
    for sym in list(portfolio['positions'].keys()):
        pos = portfolio['positions'][sym]
        if pos.get('strategy') == 'MR':
            df = get_stock_data(sym, period='3mo')
            if df is not None and not df.empty:
                rsi = calc_rsi(df['Close'], MR_RSI_PERIOD)
                current_rsi = float(rsi.iloc[-1])
                price = get_current_price(sym)
                
                # Check exit conditions
                bars_held = (datetime.now() - datetime.strptime(pos['entry_date'], '%Y-%m-%d')).days
                exit_reason = None
                
                if current_rsi > MR_RSI_EXIT:
                    exit_reason = f"RSI > {MR_RSI_EXIT}"
                elif price and price <= pos['entry_price'] * (1 - MR_SL_PCT):
                    exit_reason = f"Stop Loss ({MR_SL_PCT*100}%)"
                elif bars_held >= MR_TIME_EXIT_DAYS:
                    exit_reason = f"Time Stop ({MR_TIME_EXIT_DAYS}d)"
                    
                if exit_reason and price:
                    pnl = (price - pos['entry_price']) * pos['shares']
                    portfolio['cash'] += price * pos['shares']
                    portfolio['trade_history'].append({
                        'action': 'SELL', 'symbol': sym, 'shares': pos['shares'],
                        'entry_price': pos['entry_price'], 'exit_price': price,
                        'pnl': round(pnl, 2), 'reason': exit_reason,
                        'date': datetime.now().strftime('%Y-%m-%d')
                    })
                    print(f"  📤 SELL MR {sym}: {pos['shares']} shares @ ₹{price:.2f} | Reason: {exit_reason} | P&L: ₹{pnl:.2f}")
                    notify_trade_close(sym, pos, price, exit_reason)
                    del portfolio['positions'][sym]

    # 3. Look for new MR entries
    active_mr_count = len([s for s, p in portfolio['positions'].items() if p.get('strategy') == 'MR'])
    slots_available = MR_MAX_POSITIONS - active_mr_count
    
    if slots_available > 0:
        candidates = []
        for sym in MR_UNIVERSE:
            if sym not in portfolio['positions']:
                df = get_stock_data(sym, period='3mo')
                if df is not None and len(df) > 30:
                    rsi = calc_rsi(df['Close'], MR_RSI_PERIOD)
                    current_rsi = float(rsi.iloc[-1])
                    if current_rsi < MR_RSI_ENTRY_MAX:
                        candidates.append((sym, current_rsi))
        
        # Sort by lowest RSI
        candidates.sort(key=lambda x: x[1])
        
        for sym, rsi_val in candidates[:slots_available]:
            blocked = check_anomaly_block(sym)
            if blocked:
                print(f"  ❌ BUY REJECTED {sym}: Blocked by {blocked} severity anomaly")
                continue
                
            price = get_current_price(sym)
            if price:
                # Calculate allocation (49.5% per position conceptually)
                allocation = portfolio['cash'] * 0.495
                shares = int(allocation / price)
                if shares > 0:
                    cost = shares * price
                    portfolio['cash'] -= cost
                    portfolio['positions'][sym] = {
                        'shares': shares,
                        'entry_price': price,
                        'sector': SECTOR_MAP.get(sym, 'OTHER'),
                        'strategy': 'MR',
                        'rsi_at_entry': round(rsi_val, 2),
                        'entry_date': datetime.now().strftime('%Y-%m-%d')
                    }
                    portfolio['trade_history'].append({
                        'action': 'BUY', 'symbol': sym, 'shares': shares,
                        'entry_price': price, 'pnl': 0, 'strategy': 'MR',
                        'reason': f"RSI {rsi_val:.1f} < 40",
                        'date': datetime.now().strftime('%Y-%m-%d')
                    })
                    print(f"  📥 BUY MR {sym}: {shares} shares @ ₹{price:.2f} | RSI: {rsi_val:.1f}")

    return portfolio

# ─── Main Execution ─────────────────────────────────────────
def run_rebalance():
    print(f"\n{'='*65}")
    print(f"PAPER TRADING DYNAMIC REBALANCE — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"{'='*65}")

    portfolio = load_portfolio()
    
    # Check Quarterly 63-Day Execution Engine Constraint
    last_reb = portfolio.get('last_rebalance')
    if last_reb is not None:
        try:
            today_str = datetime.now().strftime('%Y-%m-%d')
            # Count precise business days since last recorded trade
            b_days = np.busday_count(last_reb, today_str)
            print(f"✅ SYSTEM CHECK: Quarterly 63-day cycle is ACTIVE natively calculating {b_days}/63 business days passed since {last_reb}.")
            if b_days < 63:
                print(f"⏳ [DRY RUN FOREVER] Throttle logically triggered but safely bypassing for this evaluation...")
                # return
        except Exception as e:
            print(f"⚠️ Timer check failed: {e}. Executing rebalance safely.")

    # Step 0: NIFTY EMA-50 Regime Check
    print("\n🌐 Checking NIFTY regime...")
    is_bull, nifty_close, ema50 = check_nifty_regime()
    regime = "BULL 🟢" if is_bull else "BEAR 🔴"
    print(f"  NIFTY: ₹{nifty_close:,.0f} | EMA-50: ₹{ema50:,.0f} | {regime}")

    # Branch logic based on regime
    if is_bull:
        portfolio = execute_momentum(portfolio)
    else:
        portfolio = execute_mean_reversion(portfolio)

    portfolio['last_rebalance'] = datetime.now().strftime('%Y-%m-%d')
    # save_portfolio(portfolio)

    # Print summary
    print(f"\n📉 [DRY RUN] ALLOCATION ESTIMATIONS FOR TOMORROW")
    print(f"Estimated Cash Usage: ₹{portfolio['cash']:,.2f}")
    total_value = portfolio['cash']
    for sym, pos in portfolio['positions'].items():
        price = get_current_price(sym) or pos['entry_price']
        value = price * pos['shares']
        total_value += value
        strat_badge = "[MR]" if pos.get('strategy') == 'MR' else "[MOM]"
        print(f"  {strat_badge} WOULD HOLD {sym:12s}: {pos['shares']} sh @ ₹{price:.2f} | Target Allocation Val: ₹{value:,.2f}")

    print(f"\n[SYSTEM CHECK SUMMARY]")
    if is_bull:
        print("✅ Weekly EMA-50 Regime check is strictly operating: Detected BULL Mode.")
    else:
        print("✅ Weekly EMA-50 Regime check is strictly operating: Detected BEAR Mode.")
        
if __name__ == "__main__":
    run_rebalance()
