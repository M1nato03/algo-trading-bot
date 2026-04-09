"""
dynamic_combined_portfolio.py — Regime-Switched Portfolio
═════════════════════════════════════════════════════════════
Dynamic allocation based on NIFTY 50 regime:
  BULL (NIFTY > MA): 100% Momentum v6, 0% MR
  BEAR (NIFTY < MA): 0% Momentum, 100% MR v2

Period    : 2019-01-01 → 2024-01-01
Benchmark : NIFTY 50 Buy-and-Hold
"""

import backtrader as bt
import yfinance as yf
import pandas as pd
import numpy as np
import datetime
import os
import warnings

warnings.filterwarnings('ignore')

# ─── Constants ──────────────────────────────────────────────
CAPITAL    = 5_00_000.0
COMMISSION = 0.001
RISK_FREE  = 0.07

P_START  = "2015-01-01"
P_END    = "2024-01-01"
WARMUP   = "2014-01-01"
BENCHMARK = "^NSEI"

SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_dynamic_combined.txt")
SWEEP_RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_regime_sweep.txt")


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
#  STRATEGY 1: Momentum Rotation v6
# ═════════════════════════════════════════════════════════════

# BUG FIX (M7): Removed local SECTOR_MAP — centralised in sector_map.py.
from sector_map import SECTOR_MAP, MAX_PER_SECTOR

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

MR_UNIVERSE = ['POWERGRID.NS', 'HDFCBANK.NS', 'BRITANNIA.NS',
               'MARUTI.NS', 'HINDUNILVR.NS', 'NESTLEIND.NS']


class MomentumRotationV6(bt.Strategy):
    params = dict(
        start_date="2019-01-01",
        momentum_period=252, vol_period=20, top_n=6,
        total_alloc=0.95, nifty_sma=200,
    )
    NIFTY_IDX = 0

    def __init__(self):
        self.start_dt = datetime.datetime.strptime(self.p.start_date, "%Y-%m-%d").date()
        self.nifty_sma200 = bt.indicators.SMA(
            self.datas[self.NIFTY_IDX].close, period=self.p.nifty_sma)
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
        rets = []
        for i in range(1, len(closes)):
            if closes[i-1] > 0:
                rets.append(np.log(closes[i] / closes[i-1]))
        if len(rets) < 2:
            return None
        dv = np.std(rets, ddof=1)
        return dv * np.sqrt(252) if dv > 0 else None

    def get_sector(self, idx):
        return SECTOR_MAP.get(self.datas[idx]._name, self.datas[idx]._name)

    def apply_sector_cap(self, ranked, top_n):
        selected, sc = [], {}
        for idx, score in ranked:
            sector = self.get_sector(idx)
            if sc.get(sector, 0) >= MAX_PER_SECTOR:
                continue
            selected.append((idx, score))
            sc[sector] = sc.get(sector, 0) + 1
            if len(selected) >= top_n:
                break
        return selected

    def inverse_vol_weights(self, indices):
        iv = {}
        for idx in indices:
            v = self.volatility(idx)
            iv[idx] = 1.0 / v if v and v > 0 else 1.0
        t = sum(iv.values())
        if t <= 0:
            eq = self.p.total_alloc / len(indices)
            return {i: eq for i in indices}
        return {i: (iv[i] / t) * self.p.total_alloc for i in indices}

    def rebalance(self):
        self.cancel_pending()
        if not self.in_bull():
            for i in range(self.NIFTY_IDX):
                if self.getposition(self.datas[i]).size > 0:
                    o = self.close(data=self.datas[i])
                    if o: self.order_list.append(o)
            return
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
        for i in range(self.NIFTY_IDX):
            if i not in top_idx and self.getposition(self.datas[i]).size > 0:
                o = self.close(data=self.datas[i])
                if o: self.order_list.append(o)
        total_val = self.broker.getvalue()
        for i in top_idx:
            tc = total_val * weights[i]
            cs = self.getposition(self.datas[i]).size
            ts = int(tc / self.datas[i].close[0])
            delta = ts - cs
            if delta > 0:
                o = self.buy(data=self.datas[i], size=delta)
                if o: self.order_list.append(o)
            elif delta < 0:
                o = self.sell(data=self.datas[i], size=abs(delta))
                if o: self.order_list.append(o)

    def next(self):
        dt = self.datas[0].datetime.date(0)
        if dt < self.start_dt:
            return
        if dt.month != self.last_month:
            self.last_month = dt.month
            self.rebalance()


# ═════════════════════════════════════════════════════════════
#  STRATEGY 2: Mean Reversion Final v2
# ═════════════════════════════════════════════════════════════

class MeanReversionV2(bt.Strategy):
    params = (
        ('rsi_period', 14), ('rsi_entry', 40), ('rsi_exit', 55),
        ('nifty_sma', 200), ('nifty_ret_period', 20),
        ('stop_loss_pct', 0.05), ('time_exit_days', 15),
        ('max_positions', 2), ('start_date', '2019-01-01'),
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
            self.inds[d] = {
                'rsi': bt.ind.RSI_Safe(d.close, period=self.p.rsi_period),
                'rsi_cross_up': None,
            }
            self.inds[d]['rsi_cross_up'] = bt.ind.CrossUp(self.inds[d]['rsi'], self.p.rsi_entry)
        self.active_trades = {}

    def next(self):
        if self.datetime.date(0) < self.start_dt:
            return
        # Exits
        for d in list(self.active_trades.keys()):
            ti = self.active_trades[d]
            ti['bars_held'] += 1
            pos = self.getposition(d)
            if not pos or pos.size == 0:
                del self.active_trades[d]
                continue
            reason = None
            if self.inds[d]['rsi'][0] > self.p.rsi_exit:
                reason = 'RSI>55'
            elif d.close[0] <= ti['entry_price'] * (1 - self.p.stop_loss_pct):
                reason = 'SL'
            elif ti['bars_held'] >= self.p.time_exit_days:
                reason = 'Time'
            if reason:
                self.close(data=d)
                del self.active_trades[d]
        # Regime
        if not (self.nifty.close[0] > self.nifty_sma200[0] and
                -0.08 <= self.nifty_ret20[0] <= 0.08):
            return
        # Entry
        slots = self.p.max_positions - len(self.active_trades)
        if slots <= 0:
            return
        cands = []
        for d in self.stocks:
            if d not in self.active_trades and self.getposition(d).size == 0:
                if self.inds[d]['rsi_cross_up'][0] == 1.0:
                    cands.append({'data': d, 'rsi': self.inds[d]['rsi'][0]})
        if cands:
            cands.sort(key=lambda x: x['rsi'])
            for c in cands[:slots]:
                d = c['data']
                sz = int(self.broker.getvalue() * 0.495 / d.close[0])
                if sz > 0:
                    self.buy(data=d, size=sz)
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
#  DATA & ENGINE
# ═════════════════════════════════════════════════════════════

def get_data(ticker, start, end):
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


def run_cerebro(strategy_cls, data_feeds, capital, start_date):
    cerebro = bt.Cerebro(stdstats=False)
    for name, df in data_feeds:
        cerebro.adddata(bt.feeds.PandasData(dataname=df), name=name)
    cerebro.addstrategy(strategy_cls, start_date=start_date)
    cerebro.broker.setcash(capital)
    cerebro.broker.setcommission(commission=COMMISSION)
    cerebro.addanalyzer(bt.analyzers.TimeReturn, _name='tr', timeframe=bt.TimeFrame.Days)
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe', riskfreerate=RISK_FREE, annualize=True)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='dd')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    results = cerebro.run()
    strat = results[0]
    final_val = cerebro.broker.getvalue()

    tr = strat.analyzers.tr.get_analysis()
    dr = pd.Series(tr)
    dr.index = pd.to_datetime(list(tr.keys()))
    dr = dr[dr.index >= start_date].sort_index()

    sharpe = strat.analyzers.sharpe.get_analysis().get('sharperatio', 0) or 0
    max_dd = strat.analyzers.dd.get_analysis().get('max', {}).get('drawdown', 0)
    t_info = strat.analyzers.trades.get_analysis()
    total_t = t_info.get('total', {}).get('closed', 0)
    won = t_info.get('won', {}).get('total', 0)
    lost = t_info.get('lost', {}).get('total', 0)
    wr = (won / total_t * 100) if total_t > 0 else 0

    return {
        'daily_ret': dr,
        'equity': (1 + dr).cumprod() * capital,
        'final_val': final_val,
        'return': ((final_val - capital) / capital) * 100,
        'sharpe': sharpe,
        'max_dd': max_dd,
        'trades': total_t,
        'won': won,
        'lost': lost,
        'win_rate': wr,
    }


# ═════════════════════════════════════════════════════════════
#  DYNAMIC REGIME BUILDER
# ═════════════════════════════════════════════════════════════

def build_regime_flex(nifty_df, ma_type, period, start_date):
    close = nifty_df['Close'].copy()
    if ma_type.upper() == 'EMA':
        ma = close.ewm(span=period, adjust=False).mean()
    else:
        ma = close.rolling(period).mean()
    regime = (close > ma).astype(int)
    regime = regime[regime.index >= start_date]
    return regime


def build_dynamic_equity(mom_ret, mr_ret, regime, capital):
    all_dates = mom_ret.index.union(mr_ret.index).union(regime.index).sort_values().unique()
    all_dates = all_dates[all_dates >= P_START]

    mom_aligned = mom_ret.reindex(all_dates).fillna(0)
    mr_aligned  = mr_ret.reindex(all_dates).fillna(0)
    reg_aligned = regime.reindex(all_dates).ffill().fillna(1)

    dynamic_ret = pd.Series(index=all_dates, dtype=float)
    for dt in all_dates:
        if reg_aligned.loc[dt] == 1:
            dynamic_ret.loc[dt] = mom_aligned.loc[dt]
        else:
            dynamic_ret.loc[dt] = mr_aligned.loc[dt]

    equity = (1 + dynamic_ret).cumprod() * capital
    bull_days = int(reg_aligned.sum())
    bear_days = len(reg_aligned) - bull_days

    return dynamic_ret, equity, bull_days, bear_days


def compute_metrics(daily_ret, capital):
    equity = (1 + daily_ret).cumprod() * capital
    total_ret = ((equity.iloc[-1] - capital) / capital) * 100
    # BUG FIX (H3): Standardise sign convention to match combined_portfolio.py.
    # Was: (running_max - equity) / running_max * 100  → positive values, .max()
    # Now: (equity - running_max) / running_max * 100  → negative values, abs(.min())
    # Both produce the same final number; this just aligns the code style.
    running_max = equity.cummax()
    drawdown = (equity - running_max) / running_max * 100
    max_dd = float(abs(drawdown.min())) if len(drawdown) > 0 else 0.0

    daily_rf = (1 + RISK_FREE) ** (1/252) - 1
    excess = daily_ret.dropna() - daily_rf
    if len(excess) > 1 and excess.std() > 0:
        sharpe = (excess.mean() / excess.std()) * np.sqrt(252)
    else:
        sharpe = 0.0

    return total_ret, max_dd, sharpe, equity.iloc[-1]


# ═════════════════════════════════════════════════════════════
#  MAIN LOOP
# ═════════════════════════════════════════════════════════════

def main():
    print("=" * 75)
    print("  REGIME FILTER PARAMETER SWEEP — Dynamic Combined Portfolio")
    print("=" * 75)
    print(f"  Period     : {P_START} → {P_END}")
    print(f"  Capital    : {fmt_inr(CAPITAL)}")
    print(f"  Filter     : EMA-50 (locked) vs SMA-200 (baseline)")
    print(f"  Stress Test: 10-year validation (2015-2024)")
    print("=" * 75)

    print(f"\n  Downloading data (warmup from {WARMUP})...")
    all_tickers = set()
    for t, _ in MOM_UNIVERSE:
        all_tickers.add(t)
    for t in MR_UNIVERSE:
        all_tickers.add(t)
    all_tickers.add(BENCHMARK)

    dfs = {}
    for ticker in sorted(all_tickers):
        try:
            df = get_data(ticker, WARMUP, P_END)
            if not df.empty:
                dfs[ticker] = df
        except Exception:
            pass

    nifty_df = dfs.get(BENCHMARK, pd.DataFrame())
    if nifty_df.empty:
        print("  ❌ NIFTY data failed!")
        return
    print(f"  ✅ Downloaded {len(dfs)} tickers")

    print(f"\n  ── Running Momentum v6 ({fmt_inr(CAPITAL)}) ──")
    mom_feeds = []
    loaded_mom = 0
    for ticker, name in MOM_UNIVERSE:
        if ticker in dfs and len(dfs[ticker]) > 100:
            mom_feeds.append((name, dfs[ticker]))
            loaded_mom += 1
    mom_feeds.append(('NIFTY', nifty_df))
    MomentumRotationV6.NIFTY_IDX = loaded_mom
    mom_result = run_cerebro(MomentumRotationV6, mom_feeds, CAPITAL, P_START)
    print(f"  ✅ Momentum done!")

    print(f"\n  ── Running Mean Reversion v2 ({fmt_inr(CAPITAL)}) ──")
    mr_feeds = [('NIFTY', nifty_df)]
    loaded_mr = 0
    for ticker in MR_UNIVERSE:
        if ticker in dfs and len(dfs[ticker]) > 100:
            mr_feeds.append((ticker.replace('.NS', ''), dfs[ticker]))
            loaded_mr += 1
    mr_result = run_cerebro(MeanReversionV2, mr_feeds, CAPITAL, P_START)
    print(f"  ✅ MR done!")

    nifty_period = nifty_df.loc[P_START:P_END]
    ns = float(nifty_period.iloc[0]['Close'])
    ne = float(nifty_period.iloc[-1]['Close'])
    nifty_bh = ((ne / ns) - 1) * 100

    # ── EMA-50 only (locked in after sweep) + baselines for comparison ──
    SWEEP_CONFIGS = [
        ("SMA-200 (old)",  "SMA", 200),
        ("EMA-50 (locked)", "EMA",  50),
    ]

    # Compute 70/30 static baseline dynamically instead of hardcoding
    comb_daily_ret = (mom_result['daily_ret'] * 0.70) + (mr_result['daily_ret'] * 0.30)
    static_ret, static_dd, static_sharpe, _ = compute_metrics(comb_daily_ret, CAPITAL)

    sweep_results = []
    print(f"\n  ── Running Regime Sweep ──")
    for label, ma_type, period in SWEEP_CONFIGS:
        regime = build_regime_flex(nifty_df, ma_type, period, P_START)
        dyn_ret, _, bd, brd = build_dynamic_equity(mom_result['daily_ret'], mr_result['daily_ret'], regime, CAPITAL)
        tot_ret, max_dd, sharpe, final_val = compute_metrics(dyn_ret, CAPITAL)

        sweep_results.append({
            'label': label,
            'return': tot_ret,
            'max_dd': max_dd,
            'sharpe': sharpe,
            'final_val': final_val,
            'bull_days': bd,
            'bear_days': brd,
            'beats': tot_ret > nifty_bh,
        })
        print(f"  [{label:<18}] Return: {tot_ret:>+7.2f}% | DD: {max_dd:>6.2f}% | Sharpe: {sharpe:>5.2f}")

    best_sharpe = max(sweep_results, key=lambda x: x['sharpe'])
    best_dd = min(sweep_results, key=lambda x: x['max_dd'])
    best_ret = max(sweep_results, key=lambda x: x['return'])

    lines = []
    lines.append("=" * 85)
    lines.append("  REGIME FILTER PARAMETER SWEEP RESULTS")
    lines.append("=" * 85)
    lines.append(f"  Period: {P_START} → {P_END} | Capital: {fmt_inr(CAPITAL)}")
    lines.append(f"  NIFTY B&H: {nifty_bh:+.2f}%")
    lines.append("")
    lines.append(f"  {'Filter':<20} | {'Return':>9} | {'Max DD':>8} | {'Sharpe':>8} | {'Bull':>6} | {'Bear':>6} | Beat?")
    lines.append(f"  {'-'*80}")
    lines.append(f"  {'Momentum-Only':<20} | {mom_result['return']:>+8.2f}% | {mom_result['max_dd']:>7.2f}% | {mom_result['sharpe']:>8.2f} | {'976':>6} | {'0':>6} | {'✅' if mom_result['return'] > nifty_bh else '❌'}")
    lines.append(f"  {'Static 70/30':<20} | {static_ret:>+8.2f}% | {static_dd:>7.2f}% | {static_sharpe:>8.2f} | {'─':>6} | {'─':>6} | {'✅' if static_ret > nifty_bh else '❌'}")
    lines.append(f"  {'-'*80}")
    for r in sweep_results:
        lines.append(f"  {r['label']:<20} | {r['return']:>+8.2f}% | {r['max_dd']:>7.2f}% | {r['sharpe']:>8.2f} | {r['bull_days']:>6} | {r['bear_days']:>6} | {'✅' if r['beats'] else '❌'}")
    lines.append("")
    lines.append(f"  🏆 Best Sharpe  : {best_sharpe['label']} ({best_sharpe['sharpe']:.2f})")
    lines.append(f"  🛡️ Lowest DD    : {best_dd['label']} ({best_dd['max_dd']:.2f}%)")
    lines.append(f"  📈 Best Return  : {best_ret['label']} ({best_ret['return']:+.2f}%)")
    lines.append("=" * 85)

    print("\n" + "\n".join(lines))

    with open(SWEEP_RESULTS_FILE, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

if __name__ == '__main__':
    main()
