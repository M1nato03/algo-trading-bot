"""
mean_reversion_walkforward.py
═════════════════════════════
Walk-Forward Validation of Mean Reversion Strategy across 3 periods.

Base Logic (from mean_reversion_final_v2.py):
  Entry   : RSI(14) crosses UP through 40
  Exit    : RSI > 55 OR 5% Stop-Loss OR 15-day Time Exit
  Regime  : NIFTY > SMA-200 AND 20-day return in [-8%, +8%]
  Sizing  : 50% per position (max 2 simultaneous)
  Capital : ₹5,00,000 per period (fresh)
  Commission: 0.1%

Universe (6 range-bound stocks):
  POWERGRID, HDFCBANK, BRITANNIA, MARUTI, HINDUNILVR, NESTLEIND

Walk-Forward Periods (fresh capital each):
  P1: 2015-01-01 → 2018-12-31
  P2: 2019-01-01 → 2021-12-31
  P3: 2022-01-01 → 2024-01-01

Built by: Jenil (IITRAM) — Algo Trading Portfolio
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
UNIVERSE = ['POWERGRID.NS', 'HDFCBANK.NS', 'BRITANNIA.NS',
            'MARUTI.NS', 'HINDUNILVR.NS', 'NESTLEIND.NS']
BENCHMARK = '^NSEI'
CAPITAL = 5_00_000.0
COMMISSION = 0.001  # 0.1%
RISK_FREE = 0.07    # 7% for Sharpe

PERIODS = [
    ("P1 (2015-18)", "2015-01-01", "2018-12-31"),
    ("P2 (2019-21)", "2019-01-01", "2021-12-31"),
    ("P3 (2022-24)", "2022-01-01", "2024-01-01"),
]

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_mr_walkforward.txt")


# ─── INR formatter (₹1,00,000 lakh style) ──────────────────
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


# ─── Mean Reversion Strategy ───────────────────────────────
class MeanReversionWF(bt.Strategy):
    """RSI mean reversion — identical logic to mean_reversion_final_v2.py."""

    params = (
        ('rsi_period', 14),
        ('rsi_entry', 40),
        ('rsi_exit', 55),
        ('nifty_sma', 200),
        ('nifty_ret_period', 20),
        ('stop_loss_pct', 0.05),
        ('time_exit_days', 15),
        ('max_positions', 2),
        ('start_date', '2015-01-01'),  # Only trade after this date
    )

    def __init__(self):
        self.start_dt = datetime.datetime.strptime(self.p.start_date, "%Y-%m-%d").date()

        # NIFTY is always the FIRST data feed
        self.nifty = self.datas[0]
        self.stocks = self.datas[1:]

        # NIFTY indicators
        self.nifty_sma200 = bt.ind.SMA(self.nifty.close, period=self.p.nifty_sma)
        self.nifty_ret20 = (self.nifty.close - self.nifty.close(-self.p.nifty_ret_period)) / \
                           self.nifty.close(-self.p.nifty_ret_period)

        # Per-stock RSI indicators
        self.inds = {}
        for d in self.stocks:
            self.inds[d] = {}
            self.inds[d]['rsi'] = bt.ind.RSI_Safe(d.close, period=self.p.rsi_period)
            self.inds[d]['rsi_cross_up'] = bt.ind.CrossUp(self.inds[d]['rsi'], self.p.rsi_entry)

        # State tracking
        self.active_trades = {}
        self.exit_reasons = {'RSI>55': 0, 'Stop Loss': 0, 'Time Exit': 0}
        self.trade_logs = []

    def next(self):
        # Only trade after start date (warmup period before that)
        if self.datetime.date(0) < self.start_dt:
            return

        # ── 1. Manage exits (runs daily) ────────────────────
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
                self.exit_reasons[reason] += 1
                self.trade_logs.append({
                    'stock': d._name,
                    'entry_date': trade_info['entry_date'],
                    'entry_price': trade_info['entry_price'],
                    'exit_date': self.datetime.date(0),
                    'exit_price': d.close[0],
                    'bars_held': trade_info['bars_held'],
                    'reason': reason,
                })
                del self.active_trades[d]

        # ── 2. Regime check ─────────────────────────────────
        nifty_bull = self.nifty.close[0] > self.nifty_sma200[0]
        nifty_sideways = (-0.08 <= self.nifty_ret20[0] <= 0.08)

        if not (nifty_bull and nifty_sideways):
            return

        # ── 3. Entry logic ──────────────────────────────────
        open_slots = self.p.max_positions - len(self.active_trades)
        if open_slots <= 0:
            return

        candidates = []
        for d in self.stocks:
            if d not in self.active_trades and self.getposition(d).size == 0:
                if self.inds[d]['rsi_cross_up'][0] == 1.0:
                    candidates.append({
                        'data': d,
                        'rsi': self.inds[d]['rsi'][0]
                    })

        if candidates:
            # Sort by lowest RSI first (most oversold)
            candidates.sort(key=lambda x: x['rsi'])
            for c in candidates[:open_slots]:
                d = c['data']
                # 50% per position (max 2 = 100% allocation)
                target_value = self.broker.getvalue() * 0.495
                size = int(target_value / d.close[0])
                if size > 0:
                    self.buy(data=d, size=size)
                    self.active_trades[d] = {
                        'entry_date': self.datetime.date(0),
                        'entry_price': d.close[0],
                        'entry_rsi': c['rsi'],
                        'bars_held': 0,
                        'size': size,
                    }

    def notify_order(self, order):
        if order.status == order.Completed and order.isbuy():
            d = order.data
            if d in self.active_trades:
                self.active_trades[d]['entry_price'] = order.executed.price


# ─── Runner ─────────────────────────────────────────────────
def run_one_period(label, p_start, p_end):
    """Run mean reversion backtest for a single period. Returns results dict."""
    p_start_dt = pd.to_datetime(p_start)
    p_end_dt = pd.to_datetime(p_end)
    # 1-year warmup for indicators (SMA-200 needs ~10 months)
    warmup_start = (p_start_dt - pd.Timedelta(days=400)).strftime('%Y-%m-%d')

    print(f"\n  ── {label} ({p_start} → {p_end}) ──")
    print(f"  Downloading data (warmup from {warmup_start})...")

    # Download all tickers + NIFTY
    all_tickers = UNIVERSE + [BENCHMARK]
    raw = yf.download(all_tickers, start=warmup_start, end=p_end, progress=False)

    # Handle multi-level columns from yfinance v0.2+
    if isinstance(raw.columns, pd.MultiIndex):
        # Extract individual DataFrames
        stock_dfs = {}
        for ticker in UNIVERSE:
            try:
                df = raw.xs(ticker, level='Ticker', axis=1).dropna()
                if len(df) > 100:
                    stock_dfs[ticker] = df
            except Exception:
                pass

        try:
            nifty_df = raw.xs(BENCHMARK, level='Ticker', axis=1).dropna()
        except Exception:
            nifty_df = pd.DataFrame()
    else:
        # Single ticker fallback
        stock_dfs = {UNIVERSE[0]: raw.dropna()}
        nifty_df = pd.DataFrame()

    if nifty_df.empty or len(nifty_df) < 200:
        print(f"  ❌ NIFTY data insufficient — skipping {label}")
        return None

    print(f"  ✅ Loaded NIFTY + {len(stock_dfs)} stocks")

    # NIFTY benchmark return for this period
    nifty_period = nifty_df.loc[p_start:]
    if not nifty_period.empty:
        ns = float(nifty_period.iloc[0]['Close'])
        ne = float(nifty_df.loc[:p_end].iloc[-1]['Close'])
        nifty_bh = ((ne / ns) - 1) * 100
    else:
        nifty_bh = 0.0

    # Build Cerebro
    cerebro = bt.Cerebro(stdstats=False)

    # NIFTY first (index 0)
    cerebro.adddata(
        bt.feeds.PandasData(dataname=nifty_df),
        name='NIFTY'
    )

    # Stock feeds
    loaded = 0
    for ticker in UNIVERSE:
        if ticker in stock_dfs and len(stock_dfs[ticker]) > 100:
            cerebro.adddata(
                bt.feeds.PandasData(dataname=stock_dfs[ticker]),
                name=ticker.replace('.NS', '')
            )
            loaded += 1

    cerebro.addstrategy(MeanReversionWF, start_date=p_start)
    cerebro.broker.setcash(CAPITAL)
    cerebro.broker.setcommission(commission=COMMISSION)
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe',
                        riskfreerate=RISK_FREE, annualize=True)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='dd')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')

    print(f"  Running backtest ({loaded} stocks)...")
    results = cerebro.run()
    strat = results[0]
    final_val = cerebro.broker.getvalue()

    # Extract metrics
    total_ret = ((final_val - CAPITAL) / CAPITAL) * 100
    sharpe = strat.analyzers.sharpe.get_analysis().get('sharperatio', 0) or 0
    max_dd = strat.analyzers.dd.get_analysis().get('max', {}).get('drawdown', 0)
    t_info = strat.analyzers.trades.get_analysis()
    total_t = t_info.get('total', {}).get('closed', 0)
    won = t_info.get('won', {}).get('total', 0)
    lost = t_info.get('lost', {}).get('total', 0)
    wr = (won / total_t * 100) if total_t > 0 else 0

    # Exit reasons
    exit_r = dict(strat.exit_reasons)

    # Print per-period results
    print(f"\n  {'Metric':<20} | {'Value':>12}")
    print(f"  {'-'*36}")
    print(f"  {'Total Return':<20} | {total_ret:>+11.2f}%")
    print(f"  {'Sharpe Ratio':<20} | {sharpe:>12.2f}")
    print(f"  {'Max Drawdown':<20} | {max_dd:>11.2f}%")
    print(f"  {'Total Trades':<20} | {total_t:>12}")
    print(f"  {'Win Rate':<20} | {wr:>11.1f}%")
    print(f"  {'Won/Lost':<20} | {won:>5}W / {lost:>3}L")
    print(f"  {'Final Value':<20} | {fmt_inr(final_val):>12}")
    print(f"  {'NIFTY B&H':<20} | {nifty_bh:>+11.2f}%")
    print(f"  {'Beats NIFTY':<20} | {'✅ YES' if total_ret > nifty_bh else '❌ NO':>12}")
    print(f"  Exit Reasons: RSI>55: {exit_r.get('RSI>55',0)}, "
          f"Stop Loss: {exit_r.get('Stop Loss',0)}, "
          f"Time Exit: {exit_r.get('Time Exit',0)}")

    return {
        'label': label,
        'return': total_ret,
        'sharpe': sharpe,
        'max_dd': max_dd,
        'trades': total_t,
        'won': won,
        'lost': lost,
        'win_rate': wr,
        'final_val': final_val,
        'nifty_bh': nifty_bh,
        'beats': total_ret > nifty_bh,
        'exit_reasons': exit_r,
    }


# ─── Main ───────────────────────────────────────────────────
def main():
    print("=" * 70)
    print("  MEAN REVERSION WALK-FORWARD VALIDATION (3 Periods)")
    print("=" * 70)
    print(f"  Strategy : RSI(14) cross-up 40 entry → RSI>55 / 5% SL / 15d exit")
    print(f"  Universe : {', '.join(t.replace('.NS','') for t in UNIVERSE)}")
    print(f"  Capital  : {fmt_inr(CAPITAL)} per period (fresh)")
    print(f"  Commission: 0.1% | Risk-Free: 7%")
    print(f"  Regime   : NIFTY > SMA-200 AND 20d return in [-8%, +8%]")
    print(f"  Sizing   : 50% per position, max 2 simultaneous")
    print("=" * 70)

    results = []
    for label, p_start, p_end in PERIODS:
        r = run_one_period(label, p_start, p_end)
        if r:
            results.append(r)

    if not results:
        print("\n  ❌ No periods completed successfully")
        return

    # ── Walk-Forward Summary ────────────────────────────────
    print(f"\n\n{'='*70}")
    print("  WALK-FORWARD SUMMARY: MEAN REVERSION")
    print(f"{'='*70}")
    print(f"  {'Period':<14} | {'Return':>8} | {'Sharpe':>7} | {'Max DD':>7} | {'Trades':>6} | {'Win %':>6} | {'NIFTY':>8} | {'Beat?':>5}")
    print(f"  {'-'*68}")

    for r in results:
        print(f"  {r['label']:<14} | {r['return']:>+7.2f}% | {r['sharpe']:>7.2f} | "
              f"{r['max_dd']:>6.2f}% | {r['trades']:>6} | {r['win_rate']:>5.1f}% | "
              f"{r['nifty_bh']:>+7.2f}% | {'✅' if r['beats'] else '❌':>5}")

    # Averages
    avg_ret = sum(r['return'] for r in results) / len(results)
    avg_sharpe = sum(r['sharpe'] for r in results) / len(results)
    avg_dd = sum(r['max_dd'] for r in results) / len(results)
    total_trades = sum(r['trades'] for r in results)
    avg_wr = sum(r['win_rate'] for r in results) / len(results)
    n_beats = sum(1 for r in results if r['beats'])

    print(f"  {'-'*68}")
    print(f"  {'AVERAGE':<14} | {avg_ret:>+7.2f}% | {avg_sharpe:>7.2f} | "
          f"{avg_dd:>6.2f}% | {total_trades:>6} | {avg_wr:>5.1f}% | "
          f"{'':>8} | {n_beats}/{len(results)}")

    # Exit reason totals
    total_rsi = sum(r['exit_reasons'].get('RSI>55', 0) for r in results)
    total_sl = sum(r['exit_reasons'].get('Stop Loss', 0) for r in results)
    total_te = sum(r['exit_reasons'].get('Time Exit', 0) for r in results)

    print(f"\n  EXIT REASONS (all periods): RSI>55: {total_rsi}, Stop Loss: {total_sl}, Time Exit: {total_te}")
    print(f"  Beats NIFTY: {n_beats}/{len(results)} periods")
    print(f"  Average Sharpe: {avg_sharpe:.2f}")
    print(f"  Average Win Rate: {avg_wr:.1f}%")
    print(f"{'='*70}")

    # ── Save to file ────────────────────────────────────────
    # Re-run the print to capture output
    lines = []
    lines.append("=" * 70)
    lines.append("  MEAN REVERSION WALK-FORWARD VALIDATION (3 Periods)")
    lines.append("=" * 70)
    lines.append(f"  Strategy : RSI(14) cross-up 40 → RSI>55 / 5% SL / 15d exit")
    lines.append(f"  Universe : {', '.join(t.replace('.NS','') for t in UNIVERSE)}")
    lines.append(f"  Capital  : {fmt_inr(CAPITAL)} per period | Commission: 0.1% | RF: 7%")
    lines.append("")
    lines.append(f"  {'Period':<14} | {'Return':>8} | {'Sharpe':>7} | {'Max DD':>7} | {'Trades':>6} | {'Win %':>6} | {'NIFTY':>8} | {'Beat?':>5}")
    lines.append(f"  {'-'*68}")
    for r in results:
        lines.append(f"  {r['label']:<14} | {r['return']:>+7.2f}% | {r['sharpe']:>7.2f} | "
                     f"{r['max_dd']:>6.2f}% | {r['trades']:>6} | {r['win_rate']:>5.1f}% | "
                     f"{r['nifty_bh']:>+7.2f}% | {'✅' if r['beats'] else '❌':>5}")
    lines.append(f"  {'-'*68}")
    lines.append(f"  {'AVERAGE':<14} | {avg_ret:>+7.2f}% | {avg_sharpe:>7.2f} | "
                 f"{avg_dd:>6.2f}% | {total_trades:>6} | {avg_wr:>5.1f}% | "
                 f"{'':>8} | {n_beats}/{len(results)}")
    lines.append("")
    lines.append(f"  Exit Reasons: RSI>55: {total_rsi}, Stop Loss: {total_sl}, Time Exit: {total_te}")
    lines.append(f"  Beats NIFTY: {n_beats}/{len(results)}")
    lines.append("=" * 70)

    with open(RESULTS_FILE, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print(f"\n  ✅ Results saved to: {RESULTS_FILE}")


if __name__ == '__main__':
    main()
