import backtrader as bt
import pandas as pd
import numpy as np
import os
import sys
from collections import Counter
from momentum_rotation_v4 import MomentumRotationV4, get_data, TeeWriter, fmt_inr
from universe import DYNAMIC_UNIVERSE

def main():
    EXCLUDE = ['PAYTM', 'ZOMATO', 'NYKAA', 'POLICYBZR']
    valid_universe = [s for s in DYNAMIC_UNIVERSE if s not in EXCLUDE]
    UNIVERSE = [(s + '.NS', s) for s in valid_universe]
    TICKERS = [t for t, _ in UNIVERSE]
    BENCHMARK = "^NSEI"
    CAPITAL = 5_00_000.0

    PERIODS = [
        {"name": "Period 1 (2015-2018)", "start": "2015-01-01", "end": "2018-12-31", "warmup": "2014-01-01"},
        {"name": "Period 2 (2019-2021)", "start": "2019-01-01", "end": "2021-12-31", "warmup": "2018-01-01"},
        {"name": "Period 3 (2022-2024)", "start": "2022-01-01", "end": "2024-01-01", "warmup": "2021-01-01"},
    ]

    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    RESULTS_FILE = os.path.join(SCRIPT_DIR, "results_v4_dynamic_walkforward.txt")

    tee = TeeWriter()
    sys.stdout = tee

    print("=================================================================")
    print("  WALK-FORWARD VALIDATION  |  MOMENTUM ROTATION v4 DYNAMIC")
    print(f"  Holdings  : Top 6 (Dynamic Universe, {len(TICKERS)} stocks)")
    print(f"  Filters   : 200-SMA Regime, Sector Cap, Inverse-Vol Weights")
    print(f"  Capital   : {fmt_inr(CAPITAL)} fresh per period")
    print("=================================================================\n")

    summary_results = []
    
    # Pre-download all data to avoid downloading 3 times
    print(f"Downloading master data feeds from 2014 to 2024 for {len(TICKERS)} stocks...")
    master_dfs = {}
    master_errors = []
    for ticker, name in UNIVERSE:
        try:
            df = get_data(ticker, "2014-01-01", "2024-01-01")
            if df.empty:
                master_errors.append(ticker)
                continue
            master_dfs[ticker] = df
        except Exception as e:
            master_errors.append(ticker)
            continue
            
    nifty_master = get_data(BENCHMARK, "2014-01-01", "2024-01-01")
    common_master = nifty_master.index
    
    for ticker in TICKERS:
        if ticker not in master_errors:
            master_dfs[ticker] = master_dfs[ticker].reindex(common_master).ffill().bfill()

    for p in PERIODS:
        print(f"\n{'='*65}")
        print(f"  RUNNING {p['name']} | Date: {p['start']} → {p['end']}")
        print(f"{'='*65}")
        
        # Slice data for the period
        dfs = {}
        active_count = 0
        for ticker, name in UNIVERSE:
            if ticker not in master_errors:
                sliced_df = master_dfs[ticker].loc[p['warmup']:p['end']]
                dfs[ticker] = sliced_df
                active_count += 1
                
        nifty_df = nifty_master.loc[p['warmup']:p['end']]
        
        # Benchmark
        nifty_s = nifty_df.loc[p['start']:]
        if not nifty_s.empty:
            nifty_ret = (nifty_s["Close"].iloc[-1] / nifty_s["Close"].iloc[0] - 1) * 100
        else:
            nifty_ret = 0.0

        cerebro = bt.Cerebro(stdstats=False)
        
        for ticker, name in UNIVERSE:
            if ticker not in master_errors:
                cerebro.adddata(bt.feeds.PandasData(dataname=dfs[ticker]), name=name)

        cerebro.adddata(bt.feeds.PandasData(dataname=nifty_df), name="NIFTY")

        class StratWithIdx(MomentumRotationV4):
            pass
        StratWithIdx.NIFTY_IDX = active_count

        cerebro.addstrategy(StratWithIdx)
        cerebro.broker.setcash(CAPITAL)
        cerebro.broker.setcommission(commission=0.001)
        cerebro.addanalyzer(bt.analyzers.DrawDown, _name="dd")
        cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe", riskfreerate=0.07, annualize=True)

        results = cerebro.run()
        strat = results[0]
        final_value = cerebro.broker.getvalue()
        
        dd_raw = strat.analyzers.dd.get_analysis()
        sharpe_raw = strat.analyzers.sharpe.get_analysis()
        
        total_ret = ((final_value - CAPITAL) / CAPITAL) * 100
        max_dd = dd_raw.get("max", {}).get("drawdown", 0.0)
        sharpe = sharpe_raw.get("sharperatio", None)
        beats = total_ret > nifty_ret
        
        # Get Top 3 most held stocks
        all_held = []
        for r in strat.rebal_log:
            if r['Top'] != 'CASH':
                stocks = [s.strip() for s in r['Top'].split(",")]
                all_held.extend(stocks)
        
        top3 = [stock for stock, count in Counter(all_held).most_common(3)]
        top3_str = ", ".join(top3) if top3 else "None"
        
        sharpe_str = f"{sharpe:.2f}" if sharpe else "0.00"
        print(f"\n  ► {p['name']} RESULTS:")
        print(f"  Return        : {total_ret:.2f}%")
        print(f"  Sharpe Ratio  : {sharpe_str}")
        print(f"  Max Drawdown  : {max_dd:.2f}%")
        print(f"  NIFTY Bench   : {nifty_ret:.2f}%")
        print(f"  Beats NIFTY?  : {'YES ✅' if beats else 'NO ❌'}")
        print(f"  Top 3 Held    : {top3_str}")
        
        summary_results.append({
            "Period": p['name'],
            "Return": total_ret,
            "Sharpe": sharpe if sharpe else 0,
            "Drawdown": max_dd,
            "NIFTY": nifty_ret,
            "Beats": beats,
            "Top3": top3_str
        })
        
    # Print FINAL SUMMARY table
    print(f"\n{'='*75}")
    print("  WALK-FORWARD FINAL SUMMARY")
    print(f"{'='*75}")
    print(f"| {'Period':<20} | {'Return':<9} | {'Sharpe':<8} | {'Drawdown':<10} | {'NIFTY':<8} | {'Beat?':<5} | {'Top 3 Held':<35} |")
    print(f"|{'-'*22}|{'-'*11}|{'-'*10}|{'-'*12}|{'-'*10}|{'-'*7}|{'-'*37}|")
    
    avg_sharpe = 0
    beat_count = 0
    for res in summary_results:
        sharpe_str = f"{res['Sharpe']:.2f}"
        print(f"| {res['Period']:<20} | {res['Return']:>8.2f}% | {sharpe_str:>8} | {res['Drawdown']:>9.2f}% | {res['NIFTY']:>7.2f}% | {'Yes' if res['Beats'] else 'No':<5} | {res['Top3']:<35} |")
        avg_sharpe += res['Sharpe']
        if res['Beats']: beat_count += 1
        
    avg_sharpe /= len(PERIODS)
    
    print(f"\n  Average Sharpe across 3 periods: {avg_sharpe:.2f}")
    print(f"  Beats NIFTY in: {beat_count} out of 3 periods")
    
    sys.stdout = tee.console
    output_text = tee.get_text()

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        f.write(output_text)

    print(f"\n  ✅ Results saved to: {RESULTS_FILE}")

if __name__ == "__main__":
    main()
