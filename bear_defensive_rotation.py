"""
bear_defensive_rotation.py
─────────────────────────────────────────────────────────────────────
Bear Market Defensive Rotation Module

STRATEGY:
  When NIFTY falls into a BEAR regime (Daily Close < 200-SMA),
  rotate 100% of capital equally into defensive assets instead of sitting in cash.
  When NIFTY is in a BULL regime, sell all defensive assets (simulating a
  handoff back to the momentum engine).

UNIVERSE (Bear regime only):
  - GOLDBEES.NS   (Gold ETF)
  - LIQUIDBEES.NS (Liquid/Money Market ETF)
  - JUNIORBEES.NS (NIFTY Next 50 — defensive mid)
  - ICICIB22.NS   (Bharat Bond ETF — debt)

ALLOCATION:
  - Equal weight (25% each) when BEAR.
  - Dynamic weighting if an ETF didn't exist yet (e.g., Bharat Bond launched late).

WALK-FORWARD TEST:
  Period 1: 2015-01-01 → 2018-12-31
  Period 2: 2019-01-01 → 2021-12-31
  Period 3: 2022-01-01 → 2024-01-01

CAPITAL:    ₹5,00,000 per period
COMMISSION: 0.35% round trip
BENCHMARK:  ^NSEI
"""

import backtrader as bt
import yfinance as yf
import pandas as pd
import numpy as np
import datetime
import os
import sys
import io

# ─────────────────────────────────────────────────────────────
# 0.  Paths & Constants
# ─────────────────────────────────────────────────────────────
SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR    = os.path.join(SCRIPT_DIR, "data_cache")
RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_bear_defensive.txt")
SUMMARY_FILE = os.path.join(SCRIPT_DIR, "bear_defensive_summary.txt")

CAPITAL    = 5_00_000.0
COMMISSION = 0.0035
BENCHMARK  = "^NSEI"
RISK_FREE  = 0.07

PERIODS = [
    ("2015-01-01", "2018-12-31", "Period 1 (2015–18)"),
    ("2019-01-01", "2021-12-31", "Period 2 (2019–21)"),
    ("2022-01-01", "2024-01-01", "Period 3 (2022–24)"),
]
GLOBAL_WARMUP = "2013-12-01"
GLOBAL_END    = "2024-01-01"

DEFENSIVE_UNIVERSE = [
    ("GOLDBEES.NS",   "GOLDBEES"),
    ("LIQUIDBEES.NS", "LIQUIDBEES"),
    ("JUNIORBEES.NS", "JUNIORBEES"),
    ("ICICIB22.NS",   "BHARATBOND"),
]

# ─────────────────────────────────────────────────────────────
# 1.  Helpers
# ─────────────────────────────────────────────────────────────
def fmt_inr(number):
    if pd.isna(number) or number is None:
        return "₹0.00"
    neg = number < 0
    number = abs(number)
    s, *d = str(f"{number:.2f}").partition(".")
    r = ",".join(
        [s[x-2:x] for x in range(-3, -len(s), -2)][::-1] + [s[-3:]]
    ) if len(s) > 3 else s
    return f"{'-' if neg else ''}₹{r}{d[0]}{d[1][:2]}"

class TeeWriter:
    def __init__(self):
        self.buffer  = io.StringIO()
        self.console = sys.stdout
    def write(self, text):
        self.console.write(text)
        self.buffer.write(text)
    def flush(self):
        self.console.flush()
    def get_text(self):
        return self.buffer.getvalue()

def get_data(ticker, start, end):
    """Download or load from cache."""
    base = ticker.replace(".NS", "").replace(".BO", "")
    cache_file = os.path.join(CACHE_DIR, f"{base}.csv")

    if os.path.exists(cache_file):
        try:
            df = pd.read_csv(cache_file, index_col=0, parse_dates=True)
            needed = {"Open", "High", "Low", "Close", "Volume"}
            if needed.issubset(set(df.columns)):
                df = df[list(needed)]
                df.dropna(inplace=True)
                if df.index.tz is not None:
                    df.index = df.index.tz_localize(None)
                df = df.loc[start:end]
                # Defensive ETFs don't need SMA-200 warmup, they just need to exist
                if len(df) > 10:
                    return df
        except Exception:
            pass

    # YFinance fallback
    df = yf.download(ticker, start=start, end=end, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except KeyError:
            df.columns = df.columns.droplevel(-1)
    df.dropna(inplace=True)
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    return df


# ─────────────────────────────────────────────────────────────
# 2.  Strategy
# ─────────────────────────────────────────────────────────────
class BearDefensiveRotation(bt.Strategy):
    """
    Allocates equally to defensive assets when NIFTY < 200-SMA.
    Sells everything to 100% Cash when NIFTY > 200-SMA.
    """
    params = dict(
        start_date  = "2015-01-01",
        nifty_sma_p = 200,
    )

    NIFTY_IDX = 0  # To be set dynamically

    def __init__(self):
        self.start_dt = pd.to_datetime(self.p.start_date).date()
        
        # NIFTY tracking
        nifty_feed = self.datas[self.NIFTY_IDX]
        self.nifty_sma200 = bt.indicators.SMA(
            nifty_feed.close, period=self.p.nifty_sma_p
        )
        
        # Track regime days
        self.days_bull = 0
        self.days_bear = 0
        self.current_regime = None  # True=BULL, False=BEAR

    def next(self):
        dt = self.datas[0].datetime.date(0)
        if dt < self.start_dt:
            return

        nifty_close = self.datas[self.NIFTY_IDX].close[0]
        nifty_sma   = self.nifty_sma200[0]

        if pd.isna(nifty_sma) or nifty_sma <= 0:
            return

        # ── Regime Check ──
        is_bull = (nifty_close > nifty_sma)
        
        if is_bull:
            self.days_bull += 1
        else:
            self.days_bear += 1

        # Detect regime change
        if self.current_regime is None or self.current_regime != is_bull:
            if is_bull:
                self.log(f"🟢 BULL REGIME: NIFTY {nifty_close:,.0f} > SMA {nifty_sma:,.0f} | Selling defense, going 100% CASH")
                self._sell_all()
            else:
                self.log(f"🔴 BEAR REGIME: NIFTY {nifty_close:,.0f} < SMA {nifty_sma:,.0f} | Rotating to defensive assets")
                self._buy_defensive()
                
            self.current_regime = is_bull

    def _sell_all(self):
        """Liquidate all defensive ETF positions."""
        for i in range(self.NIFTY_IDX):
            if self.getposition(self.datas[i]).size > 0:
                self.close(data=self.datas[i])

    def _buy_defensive(self):
        """Allocate equally among available defensive ETFs."""
        # Find how many ETFs have valid prices today
        valid_feeds = []
        for i in range(self.NIFTY_IDX):
            price = self.datas[i].close[0]
            if not pd.isna(price) and price > 0:
                valid_feeds.append(i)
                
        if not valid_feeds:
            return
            
        # Target weight per asset
        target_weight = 1.0 / len(valid_feeds)
        
        # Rebalance
        for i in range(self.NIFTY_IDX):
            if i in valid_feeds:
                self.order_target_percent(data=self.datas[i], target=target_weight)
            else:
                if self.getposition(self.datas[i]).size > 0:
                    self.close(data=self.datas[i])

    def log(self, txt, dt=None):
        dt = dt or self.datas[0].datetime.date(0)
        print(f"    [{dt}] {txt}")

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return
        if order.status == order.Completed:
            pass  # Suppressing order completed noise for cleaner output
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log(f"Order failed: {order.data._name} ({order.getstatusname()})")

    def stop(self):
        self._sell_all()


# ─────────────────────────────────────────────────────────────
# 3.  Walk-Forward Engine
# ─────────────────────────────────────────────────────────────
def run_period(p_start, p_end, p_label, nifty_df_full, all_dfs):
    p_start_dt = pd.to_datetime(p_start)
    p_end_dt   = pd.to_datetime(p_end)
    warmup_dt  = p_start_dt - pd.Timedelta(days=420)

    nifty_sub = nifty_df_full.loc[warmup_dt:p_end_dt]
    
    # NIFTY benchmark calculation
    nifty_slice = nifty_df_full.loc[p_start_dt:]
    if not nifty_slice.empty:
        n_start = float(nifty_slice.iloc[0]["Close"])
        n_end   = float(nifty_df_full.loc[:p_end_dt].iloc[-1]["Close"])
        nifty_ret = (n_end / n_start - 1) * 100
    else:
        nifty_ret = 0.0

    cerebro = bt.Cerebro(stdstats=False)
    
    active_count = 0
    for tk, (ticker, name) in enumerate(DEFENSIVE_UNIVERSE):
        if ticker in all_dfs:
            sub = all_dfs[ticker].loc[warmup_dt:p_end_dt]
            # Backtrader handles NaNs gracefully if we pass dropna=False to pandas, 
            # but we need to ensure time alignment. Let's forward fill missing ETF prices 
            # so the feed doesn't drop days.
            if not sub.empty:
                cerebro.adddata(bt.feeds.PandasData(dataname=sub.dropna()), name=name)
                active_count += 1
                
    neref = cerebro.adddata(bt.feeds.PandasData(dataname=nifty_sub), name="NIFTY")

    class S(BearDefensiveRotation): pass
    S.NIFTY_IDX = active_count

    cerebro.addstrategy(S, start_date=p_start)
    cerebro.broker.setcash(CAPITAL)
    cerebro.broker.setcommission(commission=COMMISSION)
    
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name="dd")
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe", riskfreerate=RISK_FREE, annualize=True)
    
    results = cerebro.run()
    strat   = results[0]
    final   = cerebro.broker.getvalue()

    ret = (final - CAPITAL) / CAPITAL * 100
    dd  = strat.analyzers.dd.get_analysis().get("max", {}).get("drawdown", 0.0)
    sh  = strat.analyzers.sharpe.get_analysis().get("sharperatio") or 0.0

    return {
        "period"    : p_label,
        "nifty_ret" : nifty_ret,
        "strat_ret" : ret,
        "beats"     : ret > nifty_ret,
        "max_dd"    : dd,
        "sharpe"    : sh,
        "days_bull" : strat.days_bull,
        "days_bear" : strat.days_bear,
    }


def main():
    tee = TeeWriter()
    sys.stdout = tee

    print("=" * 80)
    print("  BEAR DEFENSIVE ROTATION — ETF Refuge")
    print("=" * 80)

    # Download Data
    print("⬇️  Downloading NIFTY and ETF Data...")
    all_dfs = {}
    for ticker, name in DEFENSIVE_UNIVERSE:
        try:
            df = get_data(ticker, GLOBAL_WARMUP, GLOBAL_END)
            all_dfs[ticker] = df
        except Exception:
            print(f"  ❌ Missing {ticker}")

    nifty_df_full = yf.download(BENCHMARK, start=GLOBAL_WARMUP, end=GLOBAL_END, progress=False)
    if isinstance(nifty_df_full.columns, pd.MultiIndex):
        try:
            nifty_df_full.columns = nifty_df_full.columns.droplevel("Ticker")
        except KeyError:
            nifty_df_full.columns = nifty_df_full.columns.droplevel(-1)
    nifty_df_full.dropna(inplace=True)
    if nifty_df_full.index.tz is not None:
        nifty_df_full.index = nifty_df_full.index.tz_localize(None)

    # Run Walk-Forward
    metrics = []
    summary_lines = []
    
    for p_start, p_end, p_label in PERIODS:
        print(f"\n🚀 Running {p_label}...")
        m = run_period(p_start, p_end, p_label, nifty_df_full, all_dfs)
        metrics.append(m)
        
        # Log to console
        print(f"  Total Return : {m['strat_ret']:+.2f}%  (NIFTY B&H: {m['nifty_ret']:+.2f}%)")
        print(f"  Max Drawdown : {m['max_dd']:.2f}%")
        print(f"  Sharpe Ratio : {m['sharpe']:.3f}")
        print(f"  Regime Split : BULL {m['days_bull']} days vs BEAR {m['days_bear']} days")

    # Final Summary Generation
    summary_text = f"\n\n{'='*80}\n  BEAR DEFENSIVE ROTATION — WALK-FORWARD SUMMARY\n{'='*80}\n"
    summary_text += f"\n  {'Period':<20} | {'Strat Ret':>9} | {'NIFTY B&H':>9} | {'Max DD':>8} | {'Sharpe':>7} | Bull Days / Bear Days"
    summary_text += f"\n  {'-'*95}\n"
    
    avg_ret = 0
    avg_dd = 0
    avg_bull = 0
    avg_bear = 0
    
    for m in metrics:
        avg_ret += m["strat_ret"]
        avg_dd += m["max_dd"]
        avg_bull += m["days_bull"]
        avg_bear += m["days_bear"]
        
        summary_text += (
            f"  {m['period']:<20} | {m['strat_ret']:>8.2f}% | "
            f"{m['nifty_ret']:>8.2f}% | {m['max_dd']:>7.2f}% | "
            f"{m['sharpe']:>7.3f} | {m['days_bull']:>4} / {m['days_bear']:>4}\n"
        )
        
    avg_ret /= 3
    avg_dd /= 3
    avg_bull /= 3
    avg_bear /= 3

    summary_text += f"\n  AVERAGE (3 Periods)  | {avg_ret:>8.2f}% |          | {avg_dd:>7.2f}% |         | {int(avg_bull):>4} / {int(avg_bear):>4}"
    
    print(summary_text)

    # Save to files
    sys.stdout = tee.console
    output_text = tee.get_text()

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        f.write(output_text)

    with open(SUMMARY_FILE, "w", encoding="utf-8") as f:
        f.write(summary_text)

    print(f"\n✅ Results saved to {RESULTS_FILE}")
    print(f"✅ Summary saved to {SUMMARY_FILE}")

if __name__ == "__main__":
    main()
