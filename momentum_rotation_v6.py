"""
momentum_rotation_v6.py
────────────────────────
Momentum Portfolio Rotation — NIFTY 50 large-cap universe (~44 stocks)
VERSION 6: Walk-Forward Optimisation of Pure v4 Strategy

CHANGES FROM v4 → v6:
  1. WALK-FORWARD: evaluated across 3 independent periods 
     (2015-18, 2019-21, 2022-24) to validate "out-of-sample" robustness.
  2. METRICS: Track top 3 most frequently held stocks per period.

RETAINED PURE FROM v4 (Removed v5 constraints):
  - Inverse-Volatility Weighting (No absolute 30% cap)
  - NO Trailing Stops (Allow winners to breathe)
  - NO Reversal Exclusions (Capture pure momentum)
  - ~44-stock NIFTY large-cap universe
  - Hold Top 6 stocks
  - Sector cap: max 2 stocks per sector
  - NIFTY 200 SMA regime filter
  - Monthly rebalance

Built by: Jenil (IITRAM) — Algo Trading Learning Portfolio
Engine  : backtrader + yfinance + matplotlib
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
# 1.  INR formatter  (₹1,00,000 lakh style)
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


# ─────────────────────────────────────────────────────────────
# 2.  Tee-printer — writes to console + string buffer
# ─────────────────────────────────────────────────────────────
class TeeWriter:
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
# 3.  Sector mapping for sector-cap rule
# ─────────────────────────────────────────────────────────────
from sector_map import SECTOR_MAP, MAX_PER_SECTOR




# ─────────────────────────────────────────────────────────────
# 4.  Strategy — v6: Walk-Forward of v4
# ─────────────────────────────────────────────────────────────
class MomentumRotationV6(bt.Strategy):
    """v4 Pure Logic with Walk-Forward start-gating + top holdings tracking."""
    params = dict(
        start_date      = "2015-01-01",
        momentum_period = 252,
        vol_period      = 20,
        top_n           = 6,
        total_alloc     = 0.95,
        nifty_sma       = 200,
    )

    NIFTY_IDX = 0

    def __init__(self):
        self.start_dt = datetime.datetime.strptime(self.p.start_date, "%Y-%m-%d").date()
        self.nifty_sma200 = bt.indicators.SMA(
            self.datas[self.NIFTY_IDX].close, period=self.p.nifty_sma
        )
        self.order_list = []
        self.last_month = -1
        self.rebal_log  = []
        self.held_counts = {}  # {stock_name: months_held}

    def log(self, txt):
        dt = self.datas[0].datetime.date(0)
        print(f"    [{dt}] {txt}")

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
            count  = sector_count.get(sector, 0)
            if count >= MAX_PER_SECTOR:
                continue
            selected.append((idx, score))
            sector_count[sector] = count + 1
            if len(selected) >= top_n:
                break
        return selected

    def inverse_vol_weights(self, selected_indices):
        """Relative Inverse Volatility (no absolute caps, pure relative)."""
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

        dt      = self.datas[0].datetime.date(0)
        bull    = self.in_bull()
        n_close = self.datas[self.NIFTY_IDX].close[0]
        sma200  = self.nifty_sma200[0]
        regime  = "BULL 🟢" if bull else "BEAR 🔴"

        print(f"\n  {'─'*60}")
        print(f"  REBALANCE | {dt} | NIFTY: {n_close:,.0f} "
              f"| SMA200: {sma200:,.0f} | {regime}")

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

        scores = {}
        for i in range(self.NIFTY_IDX):
            s = self.momentum(i)
            if s is not None:
                scores[i] = s

        if len(scores) < self.p.top_n:
            print("  ⚠️  Insufficient history — skipping")
            return

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        selected = self.apply_sector_cap(ranked, self.p.top_n)
        top_idx = {idx for idx, _ in selected}
        drop    = [i for i in range(self.NIFTY_IDX) if i not in top_idx]

        weights = self.inverse_vol_weights(top_idx)

        # Track held stocks frequency
        for i in top_idx:
            name = self.datas[i]._name
            self.held_counts[name] = self.held_counts.get(name, 0) + 1

        print(f"  {'Rank':<5} {'Stock':<14} {'Sector':<10} {'12M Ret':>8}")
        print(f"  {'─'*45}")
        for rank, (idx, score) in enumerate(ranked, 1):
            sector = self.get_sector(idx)
            tag = " ← HOLD" if idx in top_idx else ""
            name = self.datas[idx]._name
            print(f"  {rank:<5} {name:<14} {sector:<10} {score*100:>+7.1f}% {tag}")

        print(f"\n  Inverse-Vol Weights:")
        for idx in sorted(top_idx, key=lambda x: weights[x], reverse=True):
            vol  = self.volatility(idx)
            vstr = f"{vol*100:.1f}%" if vol else "N/A"
            print(f"    {self.datas[idx]._name:<14} vol={vstr:<8} weight={weights[idx]*100:.1f}%")

        for i in drop:
            if self.getposition(self.datas[i]).size > 0:
                o = self.close(data=self.datas[i])
                if o:
                    self.order_list.append(o)

        total_val = self.broker.getvalue()
        for i in top_idx:
            target_cash  = total_val * weights[i]
            current_size = self.getposition(self.datas[i]).size
            price_now    = self.datas[i].close[0]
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
        dt = self.datas[0].datetime.date(0)
        if dt < self.start_dt:
            return

        month = dt.month
        if month != self.last_month:
            self.last_month = month
            self.rebalance()

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return
        if order.status == order.Completed:
            action = "BUY " if order.isbuy() else "SELL"
            self.log(f"{action} FILLED: {order.data._name} "
                     f"× {int(order.executed.size)} "
                     f"@ {fmt_inr(order.executed.price)}")
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log(f"⚠️  Rejected: {order.data._name}")
        if order in self.order_list:
            self.order_list.remove(order)


# ─────────────────────────────────────────────────────────────
# 5.  Data download
# ─────────────────────────────────────────────────────────────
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


# ─────────────────────────────────────────────────────────────
# 6.  Main (Walk-Forward Runner)
# ─────────────────────────────────────────────────────────────
def main():
    UNIVERSE = [
        ("RELIANCE.NS",   "RELIANCE"),  ("TCS.NS",        "TCS"),
        ("HDFCBANK.NS",   "HDFCBANK"),  ("INFY.NS",       "INFY"),
        ("ICICIBANK.NS",  "ICICIBANK"), ("HINDUNILVR.NS", "HINDUNILVR"),
        ("BAJFINANCE.NS", "BAJFIN"),    ("AXISBANK.NS",   "AXISBANK"),
        ("KOTAKBANK.NS",  "KOTAK"),     ("LTIM.NS",       "LTIM"),
        ("MARUTI.NS",     "MARUTI"),    ("BAJAJFINSV.NS", "BAJAJFINSV"),
        ("ADANIENT.NS",   "ADANIENT"),  ("SUNPHARMA.NS",  "SUNPHARMA"),
        ("WIPRO.NS",      "WIPRO"),
        ("NESTLEIND.NS",  "NESTLEIND"), ("ULTRACEMCO.NS", "ULTRACEMCO"),
        ("ASIANPAINT.NS", "ASIANPAINT"),("TITAN.NS",      "TITAN"),
        ("HCLTECH.NS",    "HCLTECH"),   ("TECHM.NS",      "TECHM"),
        ("POWERGRID.NS",  "POWERGRID"), ("NTPC.NS",       "NTPC"),
        ("ONGC.NS",       "ONGC"),      ("COALINDIA.NS",  "COALINDIA"),
        ("JSWSTEEL.NS",   "JSWSTEEL"),  ("TATASTEEL.NS",  "TATASTEEL"),
        ("HINDALCO.NS",   "HINDALCO"),  ("DRREDDY.NS",    "DRREDDY"),
        ("CIPLA.NS",      "CIPLA"),     ("DIVISLAB.NS",   "DIVISLAB"),
        ("BHARTIARTL.NS", "BHARTIARTL"),("BRITANNIA.NS",  "BRITANNIA"),
        ("EICHERMOT.NS",  "EICHERMOT"), ("M&M.NS",        "M&M"),
        ("HEROMOTOCO.NS", "HEROMOTOCO"),("BAJAJ-AUTO.NS", "BAJAJ-AUTO"),
        ("LT.NS",         "LT"),        ("SBILIFE.NS",    "SBILIFE"),
        ("HDFCLIFE.NS",   "HDFCLIFE"),  ("SBIN.NS",       "SBIN"),
        ("INDUSINDBK.NS", "INDUSINDBK"),("PIDILITIND.NS", "PIDILITIND"),
        ("UPL.NS",        "UPL")
    ]
    TICKERS   = [t for t, _ in UNIVERSE]
    BENCHMARK = "^NSEI"
    CAPITAL   = 5_00_000.0

    PERIODS = [
        ("2015-01-01", "2018-12-31"),
        ("2019-01-01", "2021-12-31"),
        ("2022-01-01", "2024-01-01")
    ]
    
    GLOBAL_WARMUP = "2013-12-01"  
    GLOBAL_END    = "2024-01-01"

    V4_RETURN   = 105.86
    V4_SHARPE   = 0.58
    V4_DRAWDOWN = 25.64

    SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
    RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_v6.txt")

    tee = TeeWriter()
    sys.stdout = tee

    print("=" * 65)
    print("  MOMENTUM ROTATION v6  |  Walk-Forward validation of pure v4")
    print(f"  NO Reversal Skips | NO Trailing Stops | NO Absolute Caps")
    print(f"  Universe  : ~44-Stock NIFTY Large-Cap")
    print(f"  Holdings  : Top 6 by momentum, inverse-vol weighted")
    print(f"  Regime    : NIFTY > 200-SMA → invest | NIFTY < 200-SMA → cash")
    print(f"  Commission: 0.1% per trade (Zerodha)")
    print("=" * 65)

    print(f"\nDownloading data feeds ({len(UNIVERSE)} stocks + NIFTY) …")
    dfs    = {}
    errors = []
    
    for ticker, name in UNIVERSE:
        print(f"  {name:<12} → {ticker}")
        try:
            df = get_data(ticker, GLOBAL_WARMUP, GLOBAL_END)
            if df.empty:
                print(f"    WARNING: No data for {ticker}, skipping")
                errors.append(ticker)
                continue
            dfs[ticker] = df
        except Exception as e:
            print(f"    WARNING: No data for {ticker}, skipping — {e}")
            errors.append(ticker)
            continue

    nifty_df_full = get_data(BENCHMARK, GLOBAL_WARMUP, GLOBAL_END)

    if errors:
        print(f"\n  ⚠️ Failed tickers (will be skipped): {errors}")

    common = nifty_df_full.index
    for ticker in TICKERS:
        if ticker not in errors:
            common = common.intersection(dfs[ticker].index)
    nifty_df_full = nifty_df_full.loc[common]
    for ticker in TICKERS:
        if ticker not in errors:
            dfs[ticker] = dfs[ticker].loc[common]

    
    period_metrics = [] 
    
    for p_idx, (p_start, p_end) in enumerate(PERIODS, 1):
        print(f"\n{'='*75}")
        print(f"  STARTING WALK-FORWARD PERIOD {p_idx}: {p_start} → {p_end}")
        print(f"{'='*75}")
        
        p_start_dt = pd.to_datetime(p_start)
        p_end_dt   = pd.to_datetime(p_end)
        warmup_dt  = p_start_dt - pd.Timedelta(days=380)
        
        nifty_sub = nifty_df_full.loc[warmup_dt:p_end_dt]
        sub_dfs = {}
        for ticker in TICKERS:
            if ticker not in errors:
                sub_dfs[ticker] = dfs[ticker].loc[warmup_dt:p_end_dt]
                
        nifty_p_start = nifty_df_full.loc[p_start_dt:]
        if not nifty_p_start.empty:
            p_nifty_s = nifty_p_start.iloc[0]["Close"]
            p_nifty_e = nifty_df_full.loc[:p_end_dt].iloc[-1]["Close"]
            nifty_ret = ((float(p_nifty_e) / float(p_nifty_s)) - 1) * 100
        else:
            nifty_ret = 0.0

        cerebro = bt.Cerebro(stdstats=False)
        active_count = 0
        for ticker, name in UNIVERSE:
            if ticker not in errors:
                cerebro.adddata(
                    bt.feeds.PandasData(dataname=sub_dfs[ticker]),
                    name=name
                )
                active_count += 1

        cerebro.adddata(
            bt.feeds.PandasData(dataname=nifty_sub),
            name="NIFTY"
        )

        class StratWithIdx(MomentumRotationV6):
            pass
        StratWithIdx.NIFTY_IDX = active_count

        cerebro.addstrategy(StratWithIdx, start_date=p_start)
        
        cerebro.broker.setcash(CAPITAL)
        cerebro.broker.setcommission(commission=0.001)

        cerebro.addanalyzer(bt.analyzers.DrawDown,    _name="dd")
        cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe",
                            riskfreerate=0.07, annualize=True)

        print("\n  ── MONTHLY REBALANCE LOG ────────────────────────────────")
        results     = cerebro.run()
        final_value = cerebro.broker.getvalue()
        strat       = results[0]

        dd_raw     = strat.analyzers.dd.get_analysis()
        sharpe_raw = strat.analyzers.sharpe.get_analysis()

        total_ret   = ((final_value - CAPITAL) / CAPITAL) * 100
        max_dd      = dd_raw.get("max", {}).get("drawdown", 0.0)
        sharpe      = sharpe_raw.get("sharperatio", None)
        
        # Get top 3 most frequently held stocks
        sorted_held = sorted(strat.held_counts.items(), key=lambda x: x[1], reverse=True)
        top_3 = sorted_held[:3]
        top_3_str = ", ".join(f"{name} ({count}m)" for name, count in top_3)
        
        met = {
            "period": f"Period {p_idx} ({p_start[:4]}-{p_end[:4]})",
            "return": total_ret,
            "sharpe": sharpe if sharpe else 0,
            "max_dd": max_dd,
            "bmark": nifty_ret,
            "beats": total_ret > nifty_ret,
            "top3": top_3_str
        }
        period_metrics.append(met)
        
        print(f"\n  ── COMPLETED PERIOD {p_idx} ─────────────────────────────")
        print(f"  Total Return : {total_ret:.2f}% (vs NIFTY {nifty_ret:.2f}%)")
        print(f"  Sharpe Ratio : {met['sharpe']:.2f}")
        print(f"  Max Drawdown : {max_dd:.2f}%")
        print(f"  Top 3 Held   : {top_3_str}")
        
    
    avg_return = sum(m["return"] for m in period_metrics) / len(period_metrics)
    avg_sharpe = sum(m["sharpe"] for m in period_metrics) / len(period_metrics)
    worst_dd   = max(m["max_dd"] for m in period_metrics)
    win_rate   = sum(1 for m in period_metrics if m["beats"])
    
    print(f"\n\n{'='*90}")
    print("  WALK-FORWARD OVERALL COMBINED METRICS (v6 / Pure v4)")
    print(f"{'='*90}")
    
    print(f"  {'Period':<20} | {'Return':>9} | {'Bmark':>9} | {'Sharpe':>7} | {'Max DD':>7} | {'Top 3 Held'}")
    print(f"  {'-'*88}")
    for m in period_metrics:
        b_tag = "✅" if m["beats"] else "❌"
        print(f"  {m['period']:<20} | {m['return']:>8.2f}% | {m['bmark']:>8.2f}% | {m['sharpe']:>7.2f} | {m['max_dd']:>6.2f}% | {m['top3']}")
    
    print(f"  {'-'*88}")
    print(f"  AVERAGE / WORST      | {avg_return:>8.2f}% |         - | {avg_sharpe:>7.2f} | {worst_dd:>6.2f}% |")
    
    targets_met = {
        "sharpe": avg_sharpe > 0.50,
        "nifty": win_rate >= 2
    }
    
    print(f"\n  OVERALL TARGETS:")
    print(f"    Average Sharpe > 0.50     : {'✅ HIT' if targets_met['sharpe'] else '❌ MISSED'} ({avg_sharpe:.2f})")
    print(f"    Beats NIFTY in 2/3 periods: {'✅ HIT' if targets_met['nifty'] else '❌ MISSED'} ({win_rate}/3)")

    p2 = period_metrics[1]
    print(f"\n\n{'='*75}")
    print("  v4 vs v6 COMPARISON")
    print("  (Note: v4 metrics are from 2020-2024 monolothic run.")
    print("         v6 metrics represent Period 2 (2019-2021).)")
    print(f"{'='*75}")
    print(f"  {'Metric':<18} {'v4 (2020-24)':<18} {'v6 Period 2 (2019-21)':<18}")
    print(f"  {'-'*75}")
    print(f"  {'Return':<18} {V4_RETURN:<18.2f} {p2['return']:<18.2f}")
    print(f"  {'Sharpe':<18} {V4_SHARPE:<18.2f} {p2['sharpe']:<18.2f}")
    print(f"  {'Max DD':<18} {V4_DRAWDOWN:<18.2f} {p2['max_dd']:<18.2f}")

    sys.stdout = tee.console
    output_text = tee.get_text()

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        f.write(output_text)

    print(f"\n  ✅ Results saved to: {RESULTS_FILE}")

if __name__ == "__main__":
    main()
