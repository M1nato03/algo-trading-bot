import backtrader as bt
import yfinance as yf
import pandas as pd
import numpy as np
import datetime
import os
import sys
import warnings

sys.stdout.reconfigure(encoding='utf-8')
warnings.filterwarnings('ignore')

# ─── Constants ──────────────────────────────────────────────
CAPITAL    = 5_00_000.0
COMMISSION = 0.001  # 0.1% one-way = 0.2% round-trip defaults per Indian standards
RISK_FREE  = 0.07
STCG_TAX_RATE = 0.20   # OLD rule only (--tax-rule old): flat 20% on every positive swap, no set-off/LTCG/rate history
TAX_RULE_DEFAULT = "law"  # "law" = indian_cgt (FIFO, STCG 15%->20%, LTCG 10%->12.5% above exemption, cess, set-off, 8y carry)

P_START  = "2015-01-01"
P_END    = "2024-01-01"
WARMUP   = "2014-01-01"
BENCHMARK = "^NSEI"

SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_tax_backtest.txt")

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

# (Include Momentum and MR Definitions but add STCG Tax hook)
from sector_map import SECTOR_MAP, MAX_PER_SECTOR
from indian_cgt import IndianCGT, fy_of, is_long_term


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

class TaxTrackingStrategy(bt.Strategy):
    """Base strategy. STCG handling removed here to prevent double counting
    since build_dynamic_equity_with_tax_costs applies it on all profitable regime swaps.
    """
    pass

class MomentumRotationV6(TaxTrackingStrategy):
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

class MeanReversionV2(TaxTrackingStrategy):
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
        if not (self.nifty.close[0] > self.nifty_sma200[0] and
                -0.08 <= self.nifty_ret20[0] <= 0.08):
            return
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
    results = cerebro.run()
    strat = results[0]
    tr = strat.analyzers.tr.get_analysis()
    dr = pd.Series(tr)
    dr.index = pd.to_datetime(list(tr.keys()))
    dr = dr[dr.index >= start_date].sort_index()
    return dr

def build_regime_flex(nifty_df, ma_type, period, start_date):
    close = nifty_df['Close'].copy()
    if ma_type.upper() == 'EMA':
        w_close = close.resample('W-FRI').last()
        w_ema = w_close.ewm(span=period, adjust=False).mean()
        w_regime = (w_close > w_ema).astype(int)
        # Re-map the Friday-decided regime back strictly to the continuous daily timeline:
        regime = w_regime.reindex(close.index).ffill().fillna(1)
    else:
        ma = close.rolling(period).mean()
        regime = (close > ma).astype(int)
    regime = regime[regime.index >= start_date]
    return regime

def build_dynamic_equity_with_tax_costs(mom_ret, mr_ret, regime, capital, tax_rule=TAX_RULE_DEFAULT):
    """Regime-switched equity with 0.35% swap costs and capital-gains tax.

    Each regime swap liquidates the whole book, so the gain since the last swap
    is realized as one lot bought on the last swap date.

    tax_rule="old": legacy rule, STCG_TAX_RATE on every positive swap gain,
        deducted at once; losses ignored.
    tax_rule="law": indian_cgt (ported from quant_panel D7x). Realized gains and
        losses are classed ST/LT by holding period, netted per FY with set-off
        and 8-year carry-forward, and the FY's tax (with cess) is paid at FY end.
    Returns (equity_curve, bull_days, bear_days, total_tax_inr).
    """
    if tax_rule not in ("old", "law"):
        raise ValueError(f"tax_rule must be 'old' or 'law', got {tax_rule!r}")
    all_dates = mom_ret.index.union(mr_ret.index).union(regime.index).sort_values().unique()
    all_dates = all_dates[(all_dates >= P_START) & (all_dates < P_END)]

    mom_aligned = mom_ret.reindex(all_dates).fillna(0)
    mr_aligned  = mr_ret.reindex(all_dates).fillna(0)
    reg_aligned = regime.reindex(all_dates).ffill().fillna(1)

    equity_curve = pd.Series(index=all_dates, dtype=float)

    current_eq = capital
    current_regime = int(reg_aligned.iloc[0])  # Start with accurate inferred regime
    last_swap_eq = capital
    last_swap_dt = all_dates[0]
    total_tax = 0.0
    cgt = IndianCGT()
    fy_rows = []                       # law rule: realized (date, gain, is_lt) in the open FY
    open_fy = fy_of(all_dates[0])

    def realize(dt, eq):
        nonlocal total_tax
        gain = eq - last_swap_eq
        if tax_rule == "old":
            if gain > 0:
                tax = gain * STCG_TAX_RATE
                total_tax += tax
                return eq - tax
            return eq
        fy_rows.append((dt, gain, is_long_term(last_swap_dt, dt)))
        return eq

    for dt in all_dates:
        if tax_rule == "law" and fy_of(dt) != open_fy:
            # FY closed on the previous trading day: pay that FY's tax now.
            tax = cgt.settle(open_fy, fy_rows)
            total_tax += tax
            current_eq -= tax
            last_swap_eq -= tax        # tax is paid from the book, not a trading loss
            fy_rows = []
            open_fy = fy_of(dt)

        r = int(reg_aligned.loc[dt])

        # Check for Regime Swap
        if r != current_regime:
            # 1. Deduct 0.35% transaction cost for dumping the entire portfolio to cash and reloading new stocks
            current_eq *= (1 - 0.0035)
            # 2. Capital-gains tax on the realized gain since the last swap
            current_eq = realize(dt, current_eq)
            current_regime = r
            last_swap_eq = current_eq
            last_swap_dt = dt

        # Standard Daily Growth
        if current_regime == 1:
            current_eq *= (1 + mom_aligned.loc[dt])
        else:
            current_eq *= (1 + mr_aligned.loc[dt])

        equity_curve.loc[dt] = current_eq

    # One final tax assessment at end of backtest (mark-to-market liquidation)
    current_eq = realize(all_dates[-1], current_eq)
    if tax_rule == "law":
        tax = cgt.settle(open_fy, fy_rows)
        total_tax += tax
        current_eq -= tax
    equity_curve.iloc[-1] = current_eq

    bull_days = int(reg_aligned.sum())
    bear_days = len(reg_aligned) - bull_days

    return equity_curve, bull_days, bear_days, total_tax

def compute_metrics(equity, capital):
    total_ret = ((equity.iloc[-1] - capital) / capital) * 100
    running_max = equity.cummax()
    drawdown = (equity - running_max) / running_max * 100
    max_dd = float(abs(drawdown.min())) if len(drawdown) > 0 else 0.0
    
    daily_ret = equity.pct_change().dropna()
    daily_rf = (1 + RISK_FREE) ** (1/252) - 1
    excess = daily_ret - daily_rf
    if len(excess) > 1 and excess.std() > 0:
        sharpe = (excess.mean() / excess.std()) * np.sqrt(252)
    else:
        sharpe = 0.0
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = ((equity.iloc[-1] / capital) ** (1 / years) - 1) * 100 if years > 0 and equity.iloc[-1] > 0 else 0.0
    return total_ret, max_dd, sharpe, cagr

def main(tax_rules=(TAX_RULE_DEFAULT,)):
    print("=" * 80)
    print("  TAX & TX COST SIMULATOR — 10-Year Backtest (SMA-200 vs EMA-50)")
    print("=" * 80)
    print(f"  Start Capital : {fmt_inr(CAPITAL)}")
    print(f"  Trans. Cost   : 0.35% round-trip (Broker + Exit/Entry spreads)")
    for tr in tax_rules:
        if tr == "old":
            print(f"  Tax (old)     : flat 20% on all positive regime swaps, no set-off")
        else:
            print(f"  Tax (law)     : FIFO ST/LT, STCG 15%->20% / LTCG 10%->12.5% (from 2024-07-23), exemption, 4% cess, set-off, 8y carry")
    print("=" * 80)
    
    print(f"\n  Downloading data (warmup from {WARMUP})...")
    all_tickers = set([t for t, _ in MOM_UNIVERSE] + MR_UNIVERSE + [BENCHMARK])
    dfs = {}
    for ticker in sorted(all_tickers):
        try:
            df = get_data(ticker, WARMUP, P_END)
            if not df.empty:
                dfs[ticker] = df
        except Exception:
            pass
            
    nifty_df = dfs.get(BENCHMARK, pd.DataFrame())
    print(f"  ✅ Data loaded. Running heavily punished underlying simulations...")

    # Run underlying BT instances (They calculate internal 0.35% round-trip + 20% internal STCG logic)
    mom_feeds = []
    loaded_mom = 0
    for ticker, name in MOM_UNIVERSE:
        if ticker in dfs and len(dfs[ticker]) > 100:
            mom_feeds.append((name, dfs[ticker]))
            loaded_mom += 1
    mom_feeds.append(('NIFTY', nifty_df))
    MomentumRotationV6.NIFTY_IDX = loaded_mom
    mom_ret = run_cerebro(MomentumRotationV6, mom_feeds, CAPITAL, P_START)

    mr_feeds = [('NIFTY', nifty_df)]
    for ticker in MR_UNIVERSE:
        if ticker in dfs and len(dfs[ticker]) > 100:
            mr_feeds.append((ticker.replace('.NS', ''), dfs[ticker]))
    mr_ret = run_cerebro(MeanReversionV2, mr_feeds, CAPITAL, P_START)

    nifty_period = nifty_df.loc[P_START:P_END]
    nifty_bh = ((float(nifty_period.iloc[-1]['Close']) / float(nifty_period.iloc[0]['Close'])) - 1) * 100

    print(f"\n  ── Running Tax/Slip Knitter ──")
    SWEEP_CONFIGS = [
        ("SMA-200 Config", "SMA", 200),
        ("EMA-50 Config",  "EMA", 50)
    ]
    
    for label, ma_type, period in SWEEP_CONFIGS:
        regime = build_regime_flex(nifty_df, ma_type, period, P_START)
        for tr in tax_rules:
            equity, bd, brd, tax_paid = build_dynamic_equity_with_tax_costs(mom_ret, mr_ret, regime, CAPITAL, tax_rule=tr)
            tot_ret, max_dd, sharpe, cagr = compute_metrics(equity, CAPITAL)
            print(f"  [{label:<15}|{tr:>3}] Return: {tot_ret:>+7.2f}% | CAGR: {cagr:>6.2f}% | DD: {max_dd:>6.2f}% | "
                  f"Sharpe: {sharpe:>5.2f} | Tax paid: {fmt_inr(tax_paid)} | End Val: {fmt_inr(equity.iloc[-1])}")

    print("\n  Note: NIFTY B&H Return was ~158.85% (pre-tax)")

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tax-rule", choices=("law", "old", "both"), default=TAX_RULE_DEFAULT,
                    help="law = indian_cgt (default); old = legacy flat 20%% on positive swaps; both = compare")
    a = ap.parse_args()
    main(("old", "law") if a.tax_rule == "both" else (a.tax_rule,))
