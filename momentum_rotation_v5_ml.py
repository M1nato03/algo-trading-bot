"""
momentum_rotation_v5_ml.py
────────────────────────
Momentum Portfolio Rotation — NIFTY 50 large-cap universe (~44 stocks)
VERSION 5 ML: Expanded Universe + Top 6 Holdings + ML Predictive Sniper

CHANGES FROM v2 → v4 (Based on v2):
  1. UNIVERSE: Expanded from 15 to ~44 NIFTY large caps.
  2. HOLDINGS: Increased to holding the Top 6 stocks (was 4).

RETAINED FROM v2:
  - Inverse-volatility weighting across the 6 holdings.
  - Sector cap: max 2 stocks per sector.
  - NIFTY 200 SMA regime filter.
  - Monthly rebalance.

RULES:
  Universe  : ~44 large-cap NSE stocks
  Rebalance : Monthly (first trading day of each month)
  Signal    : 12-month trailing return (252 bars)
  Holdings  : Top 6 by momentum, INVERSE-VOL weighted
  Regime    : NIFTY > SMA200 → invest | NIFTY < SMA200 → all cash
  Commission: 0.1% per trade  |  Capital: ₹5,00,000
  Period    : 2020-01-01 → 2024-01-01  (full, no train/test split)

Built by: Jenil (IITRAM) — Algo Trading Learning Portfolio
Engine  : backtrader + yfinance + matplotlib
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')
import backtrader as bt
import yfinance as yf
import pandas as pd
import numpy as np
import os
import io
import joblib
# BUG FIX (M7): Removed local SECTOR_MAP — was duplicated with inconsistent entries.
from sector_map import SECTOR_MAP, MAX_PER_SECTOR

# ─────────────────────────────────────────────────────────────
# 1.  INR formatter  (₹1,00,000 lakh style)
# ─────────────────────────────────────────────────────────────
def fmt_inr(number):
    """Format a number in Indian rupee style with ₹ prefix."""
    if pd.isna(number) or number is None:
        return "₹0.00"
    neg = number < 0
    number = abs(number)
    s, *d = str(f"{number:.2f}").partition(".")
    r = ",".join(
        [s[x-2:x] for x in range(-3, -len(s), -2)][::-1] + [s[-3:]]
    ) if len(s) > 3 else s
    return f"{'-' if neg else ''}₹{r}{d[0]}{d[1][:2]}"


# ─────────────────────────────────────────────────────────────
# 2.  Tee-printer — writes to both console and a string buffer
# ─────────────────────────────────────────────────────────────
class TeeWriter:
    """Duplicates sys.stdout so everything goes to console + buffer."""
    def __init__(self):
        self.buffer = io.StringIO()
        self.console = sys.stdout

    def write(self, text):
        self.console.write(text)
        self.buffer.write(text)

    def flush(self):
        self.console.flush()

    def get_text(self):
        return self.buffer.getvalue()



# ─────────────────────────────────────────────────────────────
# 4.  Strategy — v5: AI-Driven ML Probability Sniper
# ─────────────────────────────────────────────────────────────
class MomentumRotationV5_ML(bt.Strategy):
    """
    v5 upgrades:
      1. Machine Learning Probability Veto (Target: >60% confidence).
      2. If vetoed, capital explicitly sits in CASH defending drawdown.
    """
    params = dict(
        momentum_period = 252,    # ~12 months of trading days
        vol_period      = 20,     # 20-day volatility for weighting
        top_n           = 6,      # hold top 6 stocks
        total_alloc     = 0.32,   # 32% Half Kelly allocation
        nifty_sma       = 200,
        ml_threshold    = 0.60,   # Locked 60% Confidence Sniper Veto
    )

    NIFTY_IDX = 0  # To be overridden dynamically in main

    def __init__(self):
        # NIFTY 200-day SMA for bull/bear regime filter
        self.nifty_sma200 = bt.indicators.SMA(
            self.datas[self.NIFTY_IDX].close, period=self.p.nifty_sma
        )
        self.order_list = []
        self.last_month = -1
        self.rebal_log  = []       # structured log for summary table
        self.avg_entry  = {}       # track avg entry price per stock
        self.entry_date = {}       # track entry date per stock
        self.trade_log  = []       # log for kelly criterion
        
        # HOTFIX C1: Explicit None init so a load failure never causes
        # AttributeError later — the rebalance() guard below checks these.
        self.scaler = None
        self.rf_model = None

        # Load ML Models
        try:
            self.scaler = joblib.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scaler.pkl'))
            self.rf_model = joblib.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rf_sniper_model.pkl'))
        except Exception as e:
            print(f"  ❌ ML Sniper Model Load Failed: {e}")

    # ── helpers ──────────────────────────────────────────────
    def log(self, txt):
        dt = self.datas[0].datetime.date(0)
        print(f"    [{dt}] {txt}")

    def in_bull(self):
        """True when NIFTY close > its 200-day SMA (bull market)."""
        return self.datas[self.NIFTY_IDX].close[0] > self.nifty_sma200[0]

    def cancel_pending(self):
        for o in self.order_list:
            self.cancel(o)
        self.order_list.clear()

    def momentum(self, idx):
        """12-month return. Returns None if history insufficient."""
        d = self.datas[idx]
        if len(d) <= self.p.momentum_period:
            return None
        past = d.close[-self.p.momentum_period]
        if pd.isna(past) or pd.isna(d.close[0]) or past == 0:
            return None
        return (d.close[0] - past) / past

    def volatility(self, idx):
        """20-day annualised volatility (std of daily log returns × √252)."""
        d = self.datas[idx]
        if len(d) <= self.p.vol_period:
            return None
        closes = [d.close[-i] for i in range(self.p.vol_period + 1)]
        if any(pd.isna(c) for c in closes) or 0 in closes:
            return None
        closes.reverse()
        returns = []
        for i in range(1, len(closes)):
            returns.append(np.log(closes[i] / closes[i-1]))
        if len(returns) < 2:
            return None
        daily_vol = np.std(returns, ddof=1)
        annual_vol = daily_vol * np.sqrt(252)
        return annual_vol if annual_vol > 0 else None

    def get_sector(self, idx):
        """Return sector string for data feed at index idx."""
        name = self.datas[idx]._name
        return SECTOR_MAP.get(name, name)

    def apply_sector_cap(self, ranked, top_n):
        """
        Walk down the momentum-ranked list and pick top_n stocks,
        but never more than MAX_PER_SECTOR from one sector.
        """
        selected = []
        sector_count = {}
        for idx, score in ranked:
            sector = self.get_sector(idx)
            count  = sector_count.get(sector, 0)
            if count >= MAX_PER_SECTOR:
                continue
            selected.append((idx, score))
            sector_count[sector] = count + 1
            if len(selected) >= top_n:
                break
        return selected

    def inverse_vol_weights(self, selected_indices):
        """Inverse-volatility weights scaled to total_alloc (95%)."""
        inv_vols = {}
        for idx in selected_indices:
            v = self.volatility(idx)
            if v is not None and v > 0:
                inv_vols[idx] = 1.0 / v
            else:
                inv_vols[idx] = 1.0

        total_inv = sum(inv_vols.values())
        if total_inv <= 0:
            eq = self.p.total_alloc / len(selected_indices)
            return {idx: eq for idx in selected_indices}

        weights = {}
        for idx in selected_indices:
            weights[idx] = (inv_vols[idx] / total_inv) * self.p.total_alloc
        return weights

    def rebalance(self):
        """Monthly rebalance: sell losers first, then buy winners."""
        self.cancel_pending()

        dt      = self.datas[0].datetime.date(0)
        bull    = self.in_bull()
        n_close = self.datas[self.NIFTY_IDX].close[0]
        sma200  = self.nifty_sma200[0]
        regime  = "BULL 🟢" if bull else "BEAR 🔴"

        print(f"\n  {'─'*60}")
        print(f"  REBALANCE | {dt} | NIFTY: {n_close:,.0f} "
              f"| SMA200: {sma200:,.0f} | {regime}")

        # ── Bear: liquidate all ───────────────────────────────
        if not bull:
            print("  ⚠️  BEAR REGIME → All positions to CASH")
            for i in range(self.NIFTY_IDX):
                pos = self.getposition(self.datas[i])
                if pos.size > 0:
                    o = self.close(data=self.datas[i])
                    if o:
                        self.order_list.append(o)
                    print(f"     SELL {self.datas[i]._name}")
            self.rebal_log.append({
                "Date": str(dt), "Regime": "BEAR",
                "Top": "CASH", "Weights": ""
            })
            return

        # ── Bull: score all stocks ─────────────────────────
        scores = {}
        for i in range(self.NIFTY_IDX):
            pos = self.getposition(self.datas[i])
            ticker = self.datas[i]._name
            
            # --- Time Stop Logic ---
            # BUG FIX (H1): must call self.close() explicitly — `continue` alone
            # only skips scoring; it never issues a sell order, so the position leaks.
            if pos.size > 0:
                entry_date = self.entry_date.get(ticker)
                if entry_date is not None:
                    days_held = (dt - entry_date).days
                    avg_price = self.avg_entry.get(ticker, self.datas[i].close[0])
                    current_price = self.datas[i].close[0]
                    
                    if days_held > 60 and current_price < avg_price:
                        print(f"  [TIME STOP] {ticker} held {days_held} days with negative return. Forcing exit.")
                        o = self.close(data=self.datas[i])  # FIX: force the sell order
                        if o:
                            self.order_list.append(o)
                        continue  # Skip scoring — stock will not be re-selected

            s = self.momentum(i)
            if s is not None:
                scores[i] = s

        if len(scores) < self.p.top_n:
            print("  ⚠️  Insufficient history — skipping")
            return

        # Rank by momentum (descending)
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)

        # Apply sector cap
        selected = self.apply_sector_cap(ranked, self.p.top_n)
        
        top_candidates = [(idx, self.datas[idx]._name) for idx, _ in selected]
        
        # BUG FIX (C1, C2): Removed time.sleep(1) and live should_skip_trade() API call.
        # These do NOT belong in a historical backtest:
        #   - time.sleep wastes ~222 seconds per backtest run with zero benefit.
        #   - should_skip_trade() makes live HTTP requests, making backtests
        #     non-deterministic and burning API quota.
        # Sentiment filtering is only applied in paper_trader.py (live execution).
        filtered_candidates = top_candidates  # all momentum-ranked candidates pass

        top_idx = {idx for idx, _ in filtered_candidates}
        drop    = [i for i in range(self.NIFTY_IDX) if i not in top_idx]

        # Compute inverse-volatility weights
        weights = self.inverse_vol_weights(top_idx)

        # Print full ranked table
        print(f"  {'Rank':<5} {'Stock':<14} {'Sector':<10} {'12M Ret':>8}")
        print(f"  {'─'*40}")
        for rank, (idx, score) in enumerate(ranked, 1):
            sector = self.get_sector(idx)
            tag = " ← HOLD" if idx in top_idx else ""
            name = self.datas[idx]._name
            print(f"  {rank:<5} {name:<14} {sector:<10} "
                  f"{score*100:>+7.1f}%{tag}")

        # --- TIER 4 ML SNIPER VETO ---
        print("\n  🔍 ML Sniper Probability Veto:")
        approved_idx = set()

        # HOTFIX C1: If models failed to load, skip the entire ML veto.
        # All momentum-ranked stocks pass through — pure momentum selection.
        if self.scaler is None or self.rf_model is None:
            print("    ⚠️  [HOTFIX C1] ML models not loaded — all candidates auto-approved (pure momentum)")
            approved_idx = set(top_idx)
        else:
          for idx in top_idx:
            ticker = self.datas[idx]._name
            try:
                # Need at least 200 days for 200 SMA
                closes_arr = self.datas[idx].close.get(size=250)
                if len(closes_arr) < 200:
                    print(f"    [SKIP] {ticker:<14} insufficient bars")
                    weights[idx] = 0.0
                    drop.append(idx)
                    continue

                df = pd.DataFrame({'Close': closes_arr})
                
                # ML Feature Math (Exact 1:1 match with Tier 3 train set)
                delta = df['Close'].diff()
                up = delta.clip(lower=0)
                down = -1 * delta.clip(upper=0)
                rs = up.ewm(com=13, adjust=False).mean() / down.ewm(com=13, adjust=False).mean()
                rsi_14 = 100 - (100 / (1 + rs))
                
                ema12 = df['Close'].ewm(span=12, adjust=False).mean()
                ema26 = df['Close'].ewm(span=26, adjust=False).mean()
                macd = ema12 - ema26
                macd_signal = macd.ewm(span=9, adjust=False).mean()
                macd_hist = macd - macd_signal
                
                log_ret = np.log(df['Close'] / df['Close'].shift(1))
                hv_20 = log_ret.rolling(window=20).std() * np.sqrt(252) * 100
                
                sma_200 = df['Close'].rolling(window=200).mean()
                dist_sma_200 = ((df['Close'] - sma_200) / sma_200) * 100
                
                features = np.array([[
                    rsi_14.iloc[-1], macd.iloc[-1], macd_signal.iloc[-1], 
                    macd_hist.iloc[-1], hv_20.iloc[-1], dist_sma_200.iloc[-1]
                ]])
                
                if np.isnan(features).any():
                    print(f"    [SKIP] {ticker:<14} NaN ML features")
                    weights[idx] = 0.0
                    drop.append(idx)
                    continue
                    
                feats_scaled = self.scaler.transform(features)
                prob_buy = self.rf_model.predict_proba(feats_scaled)[0, 1]
                
                if prob_buy >= self.p.ml_threshold:
                    print(f"    [✅ APPROVED] {ticker:<11} Prob: {prob_buy*100:.1f}% >= {self.p.ml_threshold*100:.0f}%")
                    approved_idx.add(idx)
                else:
                    print(f"    [❌ VETOED]   {ticker:<11} Prob: {prob_buy*100:.1f}% < {self.p.ml_threshold*100:.0f}% (slot -> CASH)")
                    weights[idx] = 0.0    # Veto deployed capital
                    drop.append(idx)      # Ensure liquidated 
            except Exception as e:
                print(f"    [ERROR] {ticker} ML calc failed: {e}")
                weights[idx] = 0.0
                drop.append(idx)

        top_idx = approved_idx

        # Print selected weights
        print(f"\n  Inverse-Vol Weights:")
        for idx in sorted(top_idx, key=lambda x: weights[x], reverse=True):
            vol  = self.volatility(idx)
            vstr = f"{vol*100:.1f}%" if vol else "N/A"
            print(f"    {self.datas[idx]._name:<14} "
                  f"vol={vstr:<8} weight={weights[idx]*100:.1f}%")

        # Sell dropped positions first (free up cash)
        for i in drop:
            if self.getposition(self.datas[i]).size > 0:
                o = self.close(data=self.datas[i])
                if o:
                    self.order_list.append(o)

        # Adjust / buy top positions to target weight
        total_val = self.broker.getvalue()
        for i in top_idx:
            target_cash  = total_val * weights[i]
            current_size = self.getposition(self.datas[i]).size
            price_now    = self.datas[i].close[0]
            
            # Protect against NaNs before casting to int
            if pd.isna(price_now) or price_now <= 0:
                continue
                
            target_size  = int(target_cash / price_now)
            delta        = target_size - current_size

            if delta > 0:
                o = self.buy(data=self.datas[i], size=delta)
                if o:
                    self.order_list.append(o)
            elif delta < 0:
                o = self.sell(data=self.datas[i], size=abs(delta))
                if o:
                    self.order_list.append(o)

        top_names = ", ".join(
            self.datas[i]._name for i in
            sorted(top_idx, key=lambda x: scores[x], reverse=True)
        )
        weight_str = ", ".join(
            f"{self.datas[i]._name}={weights[i]*100:.0f}%" for i in
            sorted(top_idx, key=lambda x: weights[x], reverse=True)
        )
        print(f"\n  ↳ Portfolio: {top_names}")
        self.rebal_log.append({
            "Date": str(dt), "Regime": "BULL",
            "Top": top_names, "Weights": weight_str
        })

    def next(self):
        """Called every bar. Rebalances monthly."""
        month = self.datas[0].datetime.date(0).month
        if month != self.last_month:
            self.last_month = month
            self.rebalance()

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return
        if order.status == order.Completed:
            action = "BUY " if order.isbuy() else "SELL"
            price = order.executed.price
            size = order.executed.size
            self.log(f"{action} FILLED: {order.data._name} "
                     f"× {int(size)} "
                     f"@ {fmt_inr(price)}")
            
            ticker = order.data._name
            if order.isbuy():
                # Calculate average entry price
                current_size = self.getposition(order.data).size - size
                avg_price = self.avg_entry.get(ticker, 0.0)
                if current_size <= 0:
                    self.avg_entry[ticker] = price
                    self.entry_date[ticker] = self.datas[0].datetime.date(0)
                else:
                    self.avg_entry[ticker] = ((avg_price * current_size) + (price * size)) / (current_size + size)
            else: # SELLING closes or reduces a position
                entry = self.avg_entry.get(ticker, price)
                ret_pct = (price / entry - 1.0) * 100.0 if entry > 0 else 0.0
                
                entry_d = self.entry_date.get(ticker, self.datas[0].datetime.date(0))
                exit_d = self.datas[0].datetime.date(0)
                duration = (exit_d - entry_d).days

                self.log(f"  ↳ ROUND-TRIP: {ticker} | Entry: {fmt_inr(entry)} | Exit: {fmt_inr(price)} | Ret: {ret_pct:.2f}% | Days: {duration}")
                self.trade_log.append({
                    "Ticker": ticker,
                    "Entry Price": entry,
                    "Exit Price": price,
                    "Return %": ret_pct,
                    "Days Held": duration,
                    "Entry Date": str(entry_d),
                    "Exit Date": str(exit_d)
                })

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log(f"⚠️  Rejected: {order.data._name}")
        if order in self.order_list:
            self.order_list.remove(order)


# ─────────────────────────────────────────────────────────────
# 5.  Data download
# ─────────────────────────────────────────────────────────────
def get_data(ticker, start, end):
    """Download OHLCV data from yfinance and handle multi-level columns."""
    df = yf.download(ticker, start=start, end=end, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except KeyError:
            df.columns = df.columns.droplevel(-1)
    df.dropna(inplace=True)
    # Strip timezone info so all feeds align correctly in backtrader
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    return df


# ─────────────────────────────────────────────────────────────
# 6.  Main
# ─────────────────────────────────────────────────────────────
def main():
    EXCLUDE = ['PAYTM', 'ZOMATO', 'NYKAA', 'POLICYBZR']
    # BUG FIX (C3): Import under an alias to avoid name shadowing.
    from universe import DYNAMIC_UNIVERSE as _DU
    DYNAMIC_UNIVERSE = [s for s in _DU if s not in EXCLUDE]
    UNIVERSE = [(s + '.NS', s) for s in DYNAMIC_UNIVERSE]
    TICKERS   = [t for t, _ in UNIVERSE]
    NAMES     = [n for _, n in UNIVERSE]
    BENCHMARK = "^NSEI"
    WARMUP    = "2019-01-01"
    START     = "2024-10-01"
    END       = "2024-12-31"
    CAPITAL   = 5_00_000.0

    # v4 Fixed comparison
    V4_FIXED_RETURN   = 105.86
    V4_FIXED_SHARPE   = 0.58
    V4_FIXED_DRAWDOWN = 25.64
    V4_DYN_BUGGY_RET  = 43.57
    V4_DYN_BUGGY_SR   = 0.33
    V4_DYN_BUGGY_DD   = 15.58

    # Output file path
    SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
    RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_v4_sentiment_test.txt")

    # Redirect stdout to capture everything for saving
    tee = TeeWriter()
    sys.stdout = tee

    print("=" * 65)
    print("  MOMENTUM ROTATION v5_ML | AI Predictive Sniper Filter")
    print(f"  Period    : {START} → {END}  (Full, no train/test split)")
    print(f"  Holdings  : Top 6 (Ranked by Momentum, Vetoed by Random Forest)")
    print(f"  Filters   : ML Probability >= 60% | Sector Max 2")
    print(f"  Commission: 0.2% per trade | Time Stop: 60-day")
    print("=" * 65)

    # ── Download all data feeds ──────────────────────────────
    print(f"\nDownloading data feeds ({len(UNIVERSE)} stocks + NIFTY) …")
    dfs    = {}
    errors = []
    for ticker, name in UNIVERSE:
        print(f"  {name:<12} → {ticker}")
        try:
            df = get_data(ticker, WARMUP, END)
            if df.empty:
                print(f"    WARNING: No data for {ticker}, skipping")
                errors.append(ticker)
                continue
            dfs[ticker] = df
        except Exception as e:
            print(f"    WARNING: No data for {ticker}, skipping — {e}")
            errors.append(ticker)
            continue

    nifty_df = get_data(BENCHMARK, WARMUP, END)

    if errors:
        print(f"\n  ⚠️ Failed tickers (will be skipped): {errors}")

    # ── Align all feeds on common trading dates ──────────────
    common = nifty_df.index
    for ticker in TICKERS:
        if ticker not in errors:
            # Reindex uses the NIFTY common dates over the full period.
            # Post-IPO listings will simply be filled with NaNs up until they list.
            dfs[ticker] = dfs[ticker].reindex(common)

    # ── Benchmark: NIFTY 50 buy-and-hold ─────────────────────
    nifty_s   = nifty_df.loc[START:]
    nifty_ret = (nifty_s["Close"].iloc[-1] / nifty_s["Close"].iloc[0] - 1) * 100
    print(f"\n  NIFTY 50 B&H (benchmark) : {nifty_ret:.2f}%")
    print(f"  Starting Capital          : {fmt_inr(CAPITAL)}")

    # ── Build Cerebro engine ─────────────────────────────────
    cerebro = bt.Cerebro(stdstats=False)

    active_count = 0
    for ticker, name in UNIVERSE:
        if ticker not in errors:
            cerebro.adddata(
                bt.feeds.PandasData(dataname=dfs[ticker]),
                name=name
            )
            active_count += 1

    cerebro.adddata(
        bt.feeds.PandasData(dataname=nifty_df),
        name="NIFTY"
    )

    # Dynamically set NIFTY_IDX
    class StratWithIdx(MomentumRotationV5_ML):
        pass
    StratWithIdx.NIFTY_IDX = active_count

    cerebro.addstrategy(StratWithIdx)
    cerebro.broker.setcash(CAPITAL)
    cerebro.broker.setcommission(commission=0.001)

    cerebro.addanalyzer(bt.analyzers.DrawDown,    _name="dd")
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe",
                        riskfreerate=0.07, annualize=True)

    # ── Run backtest ─────────────────────────────────────────
    print("\n  ── MONTHLY REBALANCE LOG ────────────────────────────────")
    results     = cerebro.run()
    final_value = cerebro.broker.getvalue()
    strat       = results[0]

    # Extract analyzer results
    dd_raw     = strat.analyzers.dd.get_analysis()
    sharpe_raw = strat.analyzers.sharpe.get_analysis()

    raw_ret     = ((final_value - CAPITAL) / CAPITAL) * 100
    
    # Apply 2% Annualized Survivorship Haircut
    duration_years = (pd.to_datetime(END) - pd.to_datetime(START)).days / 365.25
    haircut = 2.0 * duration_years
    total_ret = raw_ret - haircut

    max_dd      = dd_raw.get("max", {}).get("drawdown", 0.0)
    sharpe      = sharpe_raw.get("sharperatio", None)
    beats_nifty = total_ret > nifty_ret

    # ── Rebalance history table ──────────────────────────────
    print(f"\n\n  ── REBALANCE HISTORY ({len(strat.rebal_log)} months) "
          f"──────────────────────────")
    print(f"  {'Date':<13} {'Regime':<8} {'Portfolio':<50} Weights")
    print("  " + "─" * 100)
    for r in strat.rebal_log:
        print(f"  {r['Date']:<13} {r['Regime']:<8} {r['Top']:<50} "
              f"{r.get('Weights', '')}")

    # ── Performance summary with v4 Fixed comparison ───────────────

    print(f"{'='*65}")
    print("  PERFORMANCE SUMMARY — v5 ML")
    print("  [VALIDITY CUTOFF]: Results reliable through 2023; 2024+ subject to N200 drift")
    print(f"{'='*65}")
    print(f"  Final Portfolio Value  : {fmt_inr(final_value)}")
    print(f"  Total Return % (Net)   : {total_ret:.2f}% (applied {haircut:.2f}% bias haircut)")
    print(f"  Sharpe Ratio           : {f'{sharpe:.2f}' if sharpe else 'N/A'}")
    print(f"  Max Drawdown %         : {max_dd:.2f}%")
    print(f"  Total Rebalances       : {len(strat.rebal_log)}")
    print(f"  Active Universe Size   : {active_count} stocks")
    print(f"  {'─'*57}")
    print(f"  Benchmark (NIFTY B&H)  : {nifty_ret:.2f}%  "
          f"{'✅ BEATEN' if beats_nifty else '❌ UNDERPERFORMS'}")

    # ── Kelly Criterion ──────────────────────────────
    trades = strat.trade_log
    import json
    json_path = os.path.join(SCRIPT_DIR, "kelly_analysis.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(trades, f, indent=4)
        
    wins = [t["Return %"] for t in trades if t["Return %"] > 0]
    losses = [abs(t["Return %"]) for t in trades if t["Return %"] <= 0]
    
    total_trades = len(trades)
    if total_trades > 0:
        win_rate = len(wins) / total_trades
        avg_win = sum(wins) / len(wins) if wins else 0.0
        avg_loss = sum(losses) / len(losses) if losses else 0.0
        
        # Kelly % = W - [(1 - W) / R] where R = avg_win / avg_loss
        if avg_loss > 0 and avg_win > 0:
            win_loss_ratio = avg_win / avg_loss
            full_kelly = win_rate - ((1 - win_rate) / win_loss_ratio)
            half_kelly = full_kelly / 2
        elif avg_loss == 0.0 and avg_win > 0:
            # If there are no losses, Kelly is technically 100%, but we cap at 1.0 (100%)
            full_kelly = 1.0
            half_kelly = 0.5
        else:
            full_kelly = 0.0
            half_kelly = 0.0
    else:
        win_rate = avg_win = avg_loss = full_kelly = half_kelly = 0.0

    print(f"\n{'='*65}")
    print("  KELLY CRITERION STATS")
    print(f"{'='*65}")
    print(f"  Total Trades : {total_trades}")
    print(f"  Win Rate     : {win_rate*100:.2f}%")
    print(f"  Avg Win      : {avg_win:.2f}%")
    print(f"  Avg Loss     : {avg_loss:.2f}%")
    print(f"  Full Kelly % : {full_kelly*100:.2f}%")
    print(f"  Half Kelly % : {half_kelly*100:.2f}%")

    # ── Save all output to results_v5_ml.txt ───────────────
    sys.stdout = tee.console
    output_text = tee.get_text()

    RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_v5_ml.txt")
    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        f.write(output_text)

    # ── Export Portfolio Summary JSON ───────────────
    active_pos_count = sum(1 for data in cerebro.datas if strat.getposition(data).size > 0)
    summary_data = {
        "live_equity": final_value,
        "total_return_pct": total_ret,
        "win_rate": win_rate * 100,
        "active_positions": active_pos_count
    }
    summary_path = os.path.join(SCRIPT_DIR, "portfolio_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=4)

    print(f"\n  ✅ Results saved to: {RESULTS_FILE}")
    print(f"  ✅ Summary saved to: {summary_path}")
    print("  Backtest complete.")

if __name__ == "__main__":
    main()
