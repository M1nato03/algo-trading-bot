"""
combined_portfolio.py — 70/30 Combined Portfolio Backtest
═════════════════════════════════════════════════════════════
Dual-Cerebro approach: run momentum (v6) and mean reversion (final v2)
as separate backtests, merge daily equity curves with pandas,
compute combined portfolio metrics.

Allocation: 70% (₹3,50,000) Momentum v6 + 30% (₹1,50,000) MR v2
Period    : 2019-01-01 → 2024-01-01 (with 1-year warmup)
# Note    : This simulation uses a Dual-Cerebro architecture to model a completely
#           PARTITIONED allocation with NO cross-funding between the two strategies.
#           Drawdown corresponds to the performance of the exact sum total of the 
#           two concurrent non-rebalancing equity curves.
# 
# Built by: Jenil (IITRAM) — Algo Trading Portfolio
"""

import backtrader as bt
import yfinance as yf
import pandas as pd
import numpy as np
import datetime
import os
import sys
import warnings

warnings.filterwarnings('ignore')

# ─── Constants ──────────────────────────────────────────────
TOTAL_CAPITAL = 5_00_000.0
MOM_ALLOC     = 0.70       # 70% to momentum
MR_ALLOC      = 0.30       # 30% to mean reversion
MOM_CAPITAL   = TOTAL_CAPITAL * MOM_ALLOC  # ₹3,50,000
MR_CAPITAL    = TOTAL_CAPITAL * MR_ALLOC   # ₹1,50,000
COMMISSION    = 0.001
RISK_FREE     = 0.07

# Period: 2019-01 to 2024-01 (covers P2+P3 from walk-forward)
P_START   = "2019-01-01"
P_END     = "2024-01-01"
WARMUP    = "2017-12-01"   # ~13 months before start for SMA-200 warmup
BENCHMARK = "^NSEI"

SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_combined_70_30.txt")


# ─── INR formatter ──────────────────────────────────────────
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


# ═════════════════════════════════════════════════════════════
#  STRATEGY 1: Momentum Rotation v6 (44-stock, inverse-vol)
# ═════════════════════════════════════════════════════════════

# BUG FIX (M7): Removed local SECTOR_MAP — centralised in sector_map.py.
from sector_map import SECTOR_MAP, MAX_PER_SECTOR

# Momentum universe (same 44 stocks as v6)
MOM_UNIVERSE = [
    ("RELIANCE.NS", "RELIANCE"), ("TCS.NS", "TCS"),
    ("HDFCBANK.NS", "HDFCBANK"), ("INFY.NS", "INFY"),
    ("ICICIBANK.NS", "ICICIBANK"), ("HINDUNILVR.NS", "HINDUNILVR"),
    ("BAJFINANCE.NS", "BAJFIN"), ("AXISBANK.NS", "AXISBANK"),
    ("KOTAKBANK.NS", "KOTAK"), ("LTIM.NS", "LTIM"),
    ("MARUTI.NS", "MARUTI"), ("BAJAJFINSV.NS", "BAJAJFINSV"),
    ("ADANIENT.NS", "ADANIENT"), ("SUNPHARMA.NS", "SUNPHARMA"),
    ("WIPRO.NS", "WIPRO"),
    ("NESTLEIND.NS", "NESTLEIND"), ("ULTRACEMCO.NS", "ULTRACEMCO"),
    ("ASIANPAINT.NS", "ASIANPAINT"), ("TITAN.NS", "TITAN"),
    ("HCLTECH.NS", "HCLTECH"), ("TECHM.NS", "TECHM"),
    ("POWERGRID.NS", "POWERGRID"), ("NTPC.NS", "NTPC"),
    ("ONGC.NS", "ONGC"), ("COALINDIA.NS", "COALINDIA"),
    ("JSWSTEEL.NS", "JSWSTEEL"), ("TATASTEEL.NS", "TATASTEEL"),
    ("HINDALCO.NS", "HINDALCO"), ("DRREDDY.NS", "DRREDDY"),
    ("CIPLA.NS", "CIPLA"), ("DIVISLAB.NS", "DIVISLAB"),
    ("BHARTIARTL.NS", "BHARTIARTL"), ("BRITANNIA.NS", "BRITANNIA"),
    ("EICHERMOT.NS", "EICHERMOT"), ("M&M.NS", "M&M"),
    ("HEROMOTOCO.NS", "HEROMOTOCO"), ("BAJAJ-AUTO.NS", "BAJAJ-AUTO"),
    ("LT.NS", "LT"), ("SBILIFE.NS", "SBILIFE"),
    ("HDFCLIFE.NS", "HDFCLIFE"), ("SBIN.NS", "SBIN"),
    ("INDUSINDBK.NS", "INDUSINDBK"), ("PIDILITIND.NS", "PIDILITIND"),
    ("UPL.NS", "UPL"),
]

# MR universe (6 range-bound stocks)
MR_UNIVERSE = ['POWERGRID.NS', 'HDFCBANK.NS', 'BRITANNIA.NS',
               'MARUTI.NS', 'HINDUNILVR.NS', 'NESTLEIND.NS']


class MomentumRotationV6(bt.Strategy):
    """V6 Momentum — pure v4 logic with walk-forward start gating."""
    params = dict(
        start_date="2019-01-01",
        momentum_period=252,
        vol_period=20,
        top_n=6,
        total_alloc=0.95,
        nifty_sma=200,
    )
    NIFTY_IDX = 0

    def __init__(self):
        self.start_dt = datetime.datetime.strptime(self.p.start_date, "%Y-%m-%d").date()
        self.nifty_sma200 = bt.indicators.SMA(
            self.datas[self.NIFTY_IDX].close, period=self.p.nifty_sma
        )
        self.order_list = []
        self.last_month = -1

    def in_bull(self):
        return self.datas[self.NIFTY_IDX].close[0] > self.nifty_sma200[0]

    def cancel_pending(self):
        for o in self.order_list:
            self.cancel(o)
        self.order_list.clear()

    def momentum(self, idx):
        d = self.datas[idx]
        if len(d) <= self.p.momentum_period:
            return None
        past = d.close[-self.p.momentum_period]
        return (d.close[0] - past) / past if past else None

    def volatility(self, idx):
        d = self.datas[idx]
        if len(d) <= self.p.vol_period:
            return None
        closes = [d.close[-i] for i in range(self.p.vol_period + 1)]
        closes.reverse()
        returns = []
        for i in range(1, len(closes)):
            if closes[i-1] > 0:
                returns.append(np.log(closes[i] / closes[i-1]))
        if len(returns) < 2:
            return None
        daily_vol = np.std(returns, ddof=1)
        annual_vol = daily_vol * np.sqrt(252)
        return annual_vol if annual_vol > 0 else None

    def get_sector(self, idx):
        name = self.datas[idx]._name
        return SECTOR_MAP.get(name, name)

    def apply_sector_cap(self, ranked, top_n):
        selected = []
        sector_count = {}
        for idx, score in ranked:
            sector = self.get_sector(idx)
            count = sector_count.get(sector, 0)
            if count >= MAX_PER_SECTOR:
                continue
            selected.append((idx, score))
            sector_count[sector] = count + 1
            if len(selected) >= top_n:
                break
        return selected

    def inverse_vol_weights(self, selected_indices):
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
        self.cancel_pending()
        bull = self.in_bull()

        if not bull:
            # BEAR: sell everything
            for i in range(self.NIFTY_IDX):
                pos = self.getposition(self.datas[i])
                if pos.size > 0:
                    o = self.close(data=self.datas[i])
                    if o:
                        self.order_list.append(o)
            return

        # Score all stocks
        scores = {}
        for i in range(self.NIFTY_IDX):
            s = self.momentum(i)
            if s is not None:
                scores[i] = s

        if len(scores) < self.p.top_n:
            return

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        selected = self.apply_sector_cap(ranked, self.p.top_n)
        top_idx = {idx for idx, _ in selected}
        weights = self.inverse_vol_weights(top_idx)

        # Sell non-top
        for i in range(self.NIFTY_IDX):
            if i not in top_idx and self.getposition(self.datas[i]).size > 0:
                o = self.close(data=self.datas[i])
                if o:
                    self.order_list.append(o)

        # Buy / adjust top
        total_val = self.broker.getvalue()
        for i in top_idx:
            target_cash = total_val * weights[i]
            current_size = self.getposition(self.datas[i]).size
            price_now = self.datas[i].close[0]
            target_size = int(target_cash / price_now)
            delta = target_size - current_size
            if delta > 0:
                o = self.buy(data=self.datas[i], size=delta)
                if o:
                    self.order_list.append(o)
            elif delta < 0:
                o = self.sell(data=self.datas[i], size=abs(delta))
                if o:
                    self.order_list.append(o)

    def next(self):
        dt = self.datas[0].datetime.date(0)
        if dt < self.start_dt:
            return
        month = dt.month
        if month != self.last_month:
            self.last_month = month
            self.rebalance()


# ═════════════════════════════════════════════════════════════
#  STRATEGY 2: Mean Reversion Final v2 (RSI cross-up 40)
# ═════════════════════════════════════════════════════════════

class MeanReversionV2(bt.Strategy):
    """MR v2 — RSI(14) cross-up 40, exit RSI>55 / 5% SL / 15-day time."""
    params = (
        ('rsi_period', 14),
        ('rsi_entry', 40),
        ('rsi_exit', 55),
        ('nifty_sma', 200),
        ('nifty_ret_period', 20),
        ('stop_loss_pct', 0.05),
        ('time_exit_days', 15),
        ('max_positions', 2),
        ('start_date', '2019-01-01'),
    )

    def __init__(self):
        self.start_dt = datetime.datetime.strptime(self.p.start_date, "%Y-%m-%d").date()
        self.nifty = self.datas[0]
        self.stocks = self.datas[1:]

        self.nifty_sma200 = bt.ind.SMA(self.nifty.close, period=self.p.nifty_sma)
        self.nifty_ret20 = (self.nifty.close - self.nifty.close(-self.p.nifty_ret_period)) / \
                           self.nifty.close(-self.p.nifty_ret_period)

        self.inds = {}
        for d in self.stocks:
            self.inds[d] = {}
            self.inds[d]['rsi'] = bt.ind.RSI_Safe(d.close, period=self.p.rsi_period)
            self.inds[d]['rsi_cross_up'] = bt.ind.CrossUp(self.inds[d]['rsi'], self.p.rsi_entry)

        self.active_trades = {}

    def next(self):
        if self.datetime.date(0) < self.start_dt:
            return

        # 1. Manage exits
        for d in list(self.active_trades.keys()):
            trade_info = self.active_trades[d]
            trade_info['bars_held'] += 1
            pos = self.getposition(d)
            if not pos or pos.size == 0:
                del self.active_trades[d]
                continue

            reason = None
            if self.inds[d]['rsi'][0] > self.p.rsi_exit:
                reason = 'RSI>55'
            elif d.close[0] <= trade_info['entry_price'] * (1 - self.p.stop_loss_pct):
                reason = 'Stop Loss'
            elif trade_info['bars_held'] >= self.p.time_exit_days:
                reason = 'Time Exit'
            if reason:
                self.close(data=d)
                del self.active_trades[d]

        # 2. Regime check
        nifty_bull = self.nifty.close[0] > self.nifty_sma200[0]
        nifty_sideways = (-0.08 <= self.nifty_ret20[0] <= 0.08)
        if not (nifty_bull and nifty_sideways):
            return

        # 3. Entry
        open_slots = self.p.max_positions - len(self.active_trades)
        if open_slots <= 0:
            return

        candidates = []
        for d in self.stocks:
            if d not in self.active_trades and self.getposition(d).size == 0:
                if self.inds[d]['rsi_cross_up'][0] == 1.0:
                    candidates.append({'data': d, 'rsi': self.inds[d]['rsi'][0]})

        if candidates:
            candidates.sort(key=lambda x: x['rsi'])
            for c in candidates[:open_slots]:
                d = c['data']
                target_value = self.broker.getvalue() * 0.495
                size = int(target_value / d.close[0])
                if size > 0:
                    self.buy(data=d, size=size)
                    self.active_trades[d] = {
                        'entry_date': self.datetime.date(0),
                        'entry_price': d.close[0],
                        'bars_held': 0,
                    }

    def notify_order(self, order):
        if order.status == order.Completed and order.isbuy():
            d = order.data
            if d in self.active_trades:
                self.active_trades[d]['entry_price'] = order.executed.price


# ═════════════════════════════════════════════════════════════
#  DATA LOADING
# ═════════════════════════════════════════════════════════════

def get_data(ticker, start, end):
    """Download single ticker, handle yfinance v0.2+ multi-level columns."""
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


# ═════════════════════════════════════════════════════════════
#  RUNNERS
# ═════════════════════════════════════════════════════════════

def run_momentum(dfs, nifty_df, capital):
    """Run momentum v6 as a separate Cerebro. Returns daily equity Series."""
    print(f"\n  ── Running Momentum v6 ({fmt_inr(capital)}) ──")

    cerebro = bt.Cerebro(stdstats=False)

    # Load stock feeds FIRST (indices 0..N-1), NIFTY LAST (NIFTY_IDX = N)
    # Actually v6 expects NIFTY_IDX = len(stocks), so stocks first
    loaded = 0
    for ticker, name in MOM_UNIVERSE:
        if ticker in dfs and len(dfs[ticker]) > 100:
            cerebro.adddata(bt.feeds.PandasData(dataname=dfs[ticker]), name=name)
            loaded += 1

    # NIFTY last — its index = loaded (= NIFTY_IDX)
    cerebro.adddata(bt.feeds.PandasData(dataname=nifty_df), name='NIFTY')
    nifty_idx = loaded

    cerebro.addstrategy(MomentumRotationV6,
                        start_date=P_START)
    # Override NIFTY_IDX on the class for this run
    MomentumRotationV6.NIFTY_IDX = nifty_idx

    cerebro.broker.setcash(capital)
    cerebro.broker.setcommission(commission=COMMISSION)
    cerebro.addanalyzer(bt.analyzers.TimeReturn, _name='time_return',
                        timeframe=bt.TimeFrame.Days)
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe',
                        riskfreerate=RISK_FREE, annualize=True)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='dd')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')

    results = cerebro.run()
    strat = results[0]
    final_val = cerebro.broker.getvalue()

    # Extract daily returns → equity curve
    daily_returns = strat.analyzers.time_return.get_analysis()
    dr_series = pd.Series(daily_returns)
    dr_series.index = pd.to_datetime([d for d in dr_series.index])
    # Filter to only the active period
    dr_series = dr_series[dr_series.index >= P_START]

    # Convert daily returns to equity curve
    equity = (1 + dr_series).cumprod() * capital

    # Extract analytics
    sharpe = strat.analyzers.sharpe.get_analysis().get('sharperatio', 0) or 0
    max_dd = strat.analyzers.dd.get_analysis().get('max', {}).get('drawdown', 0)
    total_ret = ((final_val - capital) / capital) * 100

    t_info = strat.analyzers.trades.get_analysis()
    total_t = t_info.get('total', {}).get('closed', 0)
    won = t_info.get('won', {}).get('total', 0)

    print(f"  ✅ Momentum: {loaded} stocks loaded")
    print(f"     Return: {total_ret:+.2f}% | Sharpe: {sharpe:.2f} | Max DD: {max_dd:.2f}%")
    print(f"     Trades: {total_t} | Final: {fmt_inr(final_val)}")

    return {
        'equity': equity,
        'final_val': final_val,
        'return': total_ret,
        'sharpe': sharpe,
        'max_dd': max_dd,
        'trades': total_t,
        'won': won,
    }


def run_mean_reversion(dfs, nifty_df, capital):
    """Run MR v2 as a separate Cerebro. Returns daily equity Series."""
    print(f"\n  ── Running Mean Reversion v2 ({fmt_inr(capital)}) ──")

    cerebro = bt.Cerebro(stdstats=False)

    # NIFTY first (index 0), then stocks
    cerebro.adddata(bt.feeds.PandasData(dataname=nifty_df), name='NIFTY')

    loaded = 0
    for ticker in MR_UNIVERSE:
        if ticker in dfs and len(dfs[ticker]) > 100:
            name = ticker.replace('.NS', '')
            cerebro.adddata(bt.feeds.PandasData(dataname=dfs[ticker]), name=name)
            loaded += 1

    cerebro.addstrategy(MeanReversionV2, start_date=P_START)
    cerebro.broker.setcash(capital)
    cerebro.broker.setcommission(commission=COMMISSION)
    cerebro.addanalyzer(bt.analyzers.TimeReturn, _name='time_return',
                        timeframe=bt.TimeFrame.Days)
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe',
                        riskfreerate=RISK_FREE, annualize=True)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='dd')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')

    results = cerebro.run()
    strat = results[0]
    final_val = cerebro.broker.getvalue()

    # Extract daily returns → equity curve
    daily_returns = strat.analyzers.time_return.get_analysis()
    dr_series = pd.Series(daily_returns)
    dr_series.index = pd.to_datetime([d for d in dr_series.index])
    dr_series = dr_series[dr_series.index >= P_START]

    equity = (1 + dr_series).cumprod() * capital

    sharpe = strat.analyzers.sharpe.get_analysis().get('sharperatio', 0) or 0
    max_dd = strat.analyzers.dd.get_analysis().get('max', {}).get('drawdown', 0)
    total_ret = ((final_val - capital) / capital) * 100

    t_info = strat.analyzers.trades.get_analysis()
    total_t = t_info.get('total', {}).get('closed', 0)
    won = t_info.get('won', {}).get('total', 0)

    print(f"  ✅ MR: {loaded} stocks loaded")
    print(f"     Return: {total_ret:+.2f}% | Sharpe: {sharpe:.2f} | Max DD: {max_dd:.2f}%")
    print(f"     Trades: {total_t} | Final: {fmt_inr(final_val)}")

    return {
        'equity': equity,
        'final_val': final_val,
        'return': total_ret,
        'sharpe': sharpe,
        'max_dd': max_dd,
        'trades': total_t,
        'won': won,
    }


# ═════════════════════════════════════════════════════════════
#  MERGE & ANALYTICS
# ═════════════════════════════════════════════════════════════

def compute_combined_metrics(mom_equity, mr_equity):
    """Merge two equity curves and compute portfolio-level metrics."""

    # Align on common dates
    combined = pd.DataFrame({
        'momentum': mom_equity,
        'mr': mr_equity,
    }).sort_index()

    # Forward-fill gaps (weekends etc)
    combined = combined.ffill().dropna()

    # Combined equity = sum of both legs
    combined['total'] = combined['momentum'] + combined['mr']

    # Daily returns of combined equity
    combined['daily_ret'] = combined['total'].pct_change().dropna()

    total_start = combined['total'].iloc[0]
    total_end = combined['total'].iloc[-1]
    total_ret = ((total_end - total_start) / total_start) * 100

    # Max Drawdown
    running_max = combined['total'].cummax()
    drawdown = (combined['total'] - running_max) / running_max * 100
    max_dd = abs(drawdown.min())

    # Annualised Sharpe Ratio (7% risk-free)
    daily_rf = (1 + RISK_FREE) ** (1/252) - 1
    excess_returns = combined['daily_ret'].dropna() - daily_rf
    if len(excess_returns) > 1 and excess_returns.std() > 0:
        sharpe = (excess_returns.mean() / excess_returns.std()) * np.sqrt(252)
    else:
        sharpe = 0.0

    return {
        'total_ret': total_ret,
        'max_dd': max_dd,
        'sharpe': sharpe,
        'final_val': total_end,
        'start_val': total_start,
        'equity': combined,
    }


# ═════════════════════════════════════════════════════════════
#  MAIN
# ═════════════════════════════════════════════════════════════

def main():
    print("=" * 70)
    print("  COMBINED PORTFOLIO BACKTEST — 70/30 Momentum + Mean Reversion")
    print("=" * 70)
    print(f"  Period     : {P_START} → {P_END}")
    print(f"  Capital    : {fmt_inr(TOTAL_CAPITAL)} total")
    print(f"  Momentum   : 70% = {fmt_inr(MOM_CAPITAL)} (v6 logic, 44 stocks)")
    print(f"  MR         : 30% = {fmt_inr(MR_CAPITAL)} (RSI cross-up 40, 6 stocks)")
    print(f"  Commission : 0.1% | Risk-Free: 7%")
    print("=" * 70)

    # ── Step 1: Download all data ───────────────────────────
    print(f"\n  Downloading data (warmup from {WARMUP})...")

    # All unique tickers
    all_tickers = set()
    for t, _ in MOM_UNIVERSE:
        all_tickers.add(t)
    for t in MR_UNIVERSE:
        all_tickers.add(t)
    all_tickers.add(BENCHMARK)

    print(f"  Total unique tickers: {len(all_tickers)}")

    dfs = {}
    errors = []
    for ticker in sorted(all_tickers):
        try:
            df = get_data(ticker, WARMUP, P_END)
            if df.empty:
                errors.append(ticker)
                continue
            dfs[ticker] = df
        except Exception as e:
            errors.append(ticker)

    nifty_df = dfs.get(BENCHMARK, pd.DataFrame())
    if nifty_df.empty:
        print("  ❌ NIFTY data download failed!")
        return

    print(f"  ✅ Downloaded {len(dfs)} tickers ({len(errors)} failed)")
    if errors:
        print(f"  ⚠️ Failed: {errors}")

    # ── Step 2: Run both strategies separately ──────────────
    mom_result = run_momentum(dfs, nifty_df, MOM_CAPITAL)
    mr_result = run_mean_reversion(dfs, nifty_df, MR_CAPITAL)

    # ── Step 3: Merge equity curves ─────────────────────────
    print(f"\n  ── Merging equity curves ──")
    combined = compute_combined_metrics(mom_result['equity'], mr_result['equity'])

    # ── Step 4: NIFTY benchmark ─────────────────────────────
    nifty_period = nifty_df.loc[P_START:P_END]
    if not nifty_period.empty:
        ns = float(nifty_period.iloc[0]['Close'])
        ne = float(nifty_period.iloc[-1]['Close'])
        nifty_bh = ((ne / ns) - 1) * 100
    else:
        nifty_bh = 0.0

    # ── Step 5: Print comparison ────────────────────────────
    print(f"\n\n{'='*70}")
    print("  FINAL RESULTS: COMBINED vs MOMENTUM-ONLY")
    print(f"{'='*70}")
    print(f"  {'Metric':<25} | {'Momentum Only':>15} | {'Combined 70/30':>15} | {'Difference':>12}")
    print(f"  {'-'*70}")

    # Momentum-only metrics (what ₹5L would have returned as 100% momentum)
    # We need to re-scale: momentum ran at ₹3.5L, so its % return is what matters
    # For fair comparison, momentum-only = if entire ₹5L was in momentum
    mom_only_final = TOTAL_CAPITAL * (1 + mom_result['return'] / 100)
    mom_only_ret = mom_result['return']

    comb_ret = combined['total_ret']
    comb_dd = combined['max_dd']
    comb_sharpe = combined['sharpe']

    mom_dd = mom_result['max_dd']
    mom_sharpe = mom_result['sharpe']

    dd_diff = comb_dd - mom_dd
    sharpe_diff = comb_sharpe - mom_sharpe

    print(f"  {'Total Return':<25} | {mom_only_ret:>+14.2f}% | {comb_ret:>+14.2f}% | {comb_ret - mom_only_ret:>+11.2f}%")
    print(f"  {'Max Drawdown':<25} | {mom_dd:>14.2f}% | {comb_dd:>14.2f}% | {dd_diff:>+11.2f}%")
    print(f"  {'Sharpe Ratio':<25} | {mom_sharpe:>15.2f} | {comb_sharpe:>15.2f} | {sharpe_diff:>+12.2f}")
    print(f"  {'NIFTY B&H':<25} | {nifty_bh:>+14.2f}% | {nifty_bh:>+14.2f}% | {'':>12}")
    print(f"  {'Beat NIFTY?':<25} | {'✅' if mom_only_ret > nifty_bh else '❌':>15} | {'✅' if comb_ret > nifty_bh else '❌':>15} |")
    print(f"  {'-'*70}")
    print(f"  {'Mom Final Value':<25} | {fmt_inr(mom_result['final_val']):>15} |")
    print(f"  {'MR Final Value':<25} | {fmt_inr(mr_result['final_val']):>15} |")
    print(f"  {'Combined Final':<25} | {'':>15} | {fmt_inr(combined['final_val']):>15} |")

    verdict = "✅ YES" if comb_dd < mom_dd else "❌ NO"
    print(f"\n  💎 Did 30% MR allocation reduce drawdown? → {verdict}")
    if comb_dd < mom_dd:
        print(f"     Drawdown reduced by {abs(dd_diff):.2f}% ({mom_dd:.2f}% → {comb_dd:.2f}%)")
    print(f"  📊 Sharpe impact: {sharpe_diff:+.2f} ({mom_sharpe:.2f} → {comb_sharpe:.2f})")
    print(f"{'='*70}")

    # ── Save to file ────────────────────────────────────────
    lines = []
    lines.append("=" * 70)
    lines.append("  COMBINED PORTFOLIO BACKTEST — 70/30 Momentum + Mean Reversion")
    lines.append("=" * 70)
    lines.append(f"  Period: {P_START} → {P_END} | Capital: {fmt_inr(TOTAL_CAPITAL)}")
    lines.append(f"  Momentum: 70% = {fmt_inr(MOM_CAPITAL)} | MR: 30% = {fmt_inr(MR_CAPITAL)}")
    lines.append("")
    lines.append(f"  {'Metric':<25} | {'Momentum Only':>15} | {'Combined 70/30':>15}")
    lines.append(f"  {'-'*59}")
    lines.append(f"  {'Total Return':<25} | {mom_only_ret:>+14.2f}% | {comb_ret:>+14.2f}%")
    lines.append(f"  {'Max Drawdown':<25} | {mom_dd:>14.2f}% | {comb_dd:>14.2f}%")
    lines.append(f"  {'Sharpe Ratio':<25} | {mom_sharpe:>15.2f} | {comb_sharpe:>15.2f}")
    lines.append(f"  {'NIFTY B&H':<25} | {nifty_bh:>+14.2f}% |")
    lines.append("")
    lines.append(f"  Momentum Final: {fmt_inr(mom_result['final_val'])}")
    lines.append(f"  MR Final: {fmt_inr(mr_result['final_val'])}")
    lines.append(f"  Combined Final: {fmt_inr(combined['final_val'])}")
    lines.append(f"  DD Reduced? {'YES' if comb_dd < mom_dd else 'NO'} ({dd_diff:+.2f}%)")
    lines.append("=" * 70)

    with open(RESULTS_FILE, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print(f"\n  ✅ Saved to: {RESULTS_FILE}")


if __name__ == '__main__':
    main()
