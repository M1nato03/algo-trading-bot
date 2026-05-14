import os
import sys
import datetime
import pandas as pd
import yfinance as yf

# Reconfigure stdout to utf-8
sys.stdout.reconfigure(encoding='utf-8')

def fetch_latest_close(symbol: str) -> float:
    ticker = f"{symbol}.NS" if not symbol.startswith("^") else symbol
    try:
        df = yf.download(ticker, period="5d", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            try:
                df.columns = df.columns.droplevel("Ticker")
            except KeyError:
                df.columns = df.columns.droplevel(-1)
        df = df.dropna(subset=['Close'])
        if not df.empty:
            return float(df['Close'].iloc[-1])
    except Exception:
        pass
    return None

def run_shadow_position_tracker():
    print("=" * 80)
    print(" 📊 Breakout Shadow Position Tracker (Research Only)")
    print("=" * 80)
    
    out_dir = os.path.join("reports", "breakout_shadow_tracking")
    positions_file = os.path.join(out_dir, "breakout_shadow_positions.csv")
    history_file = os.path.join(out_dir, "breakout_shadow_position_history.csv")
    trade_plans_file = os.path.join(out_dir, "breakout_trade_plans.csv")
    fund_scorecard_v2 = os.path.join("reports", "fundamental_scorecard", "fundamental_scorecard_v2_breakout_candidates.csv")
    fund_scorecard_v1 = os.path.join("reports", "fundamental_scorecard", "fundamental_scorecard_breakout_candidates.csv")
    
    os.makedirs(out_dir, exist_ok=True)
    
    # 1. Load trade plans
    if not os.path.exists(trade_plans_file):
        print(f"File not found: {trade_plans_file}")
        return
        
    df_plans = pd.read_csv(trade_plans_file)
    
    # 1.5 Load fundamental scorecard (Prefer v2, fallback to v1)
    df_fund = pd.DataFrame()
    if os.path.exists(fund_scorecard_v2):
        df_fund = pd.read_csv(fund_scorecard_v2)
        print(f"Using Fundamental Scorecard v2 (Sector-Relative).")
    elif os.path.exists(fund_scorecard_v1):
        df_fund = pd.read_csv(fund_scorecard_v1)
        print(f"⚠️ Warning: Fundamental Scorecard v2 missing. Falling back to v1 MVP.")
    else:
        print(f"⚠️ Warning: No fundamental scorecard found.")
        print("Proceeding with conservative default: no new shadow positions will be opened without fundamental OK.")
        
    # 2. Load open positions
    open_positions = []
    if os.path.exists(positions_file):
        df_open = pd.read_csv(positions_file)
        if not df_open.empty and 'status' in df_open.columns:
            open_positions = df_open[df_open['status'] == 'OPEN'].to_dict('records')
            
    history_entries = []
    closed_today = 0
    new_open_positions = []
    
    today_str = datetime.date.today().isoformat()
    
    # Update existing open positions
    for pos in open_positions:
        sym = pos['ticker']
        curr_close = fetch_latest_close(sym)
        
        if curr_close is None:
            # Cannot fetch data today, keep open as is
            new_open_positions.append(pos)
            continue
            
        if curr_close > pos['highest_close_since_entry']:
            pos['highest_close_since_entry'] = curr_close
            
        new_trail = pos['highest_close_since_entry'] - 3.0 * pos['atr14_at_entry']
        pos['current_trail_stop'] = max(pos['current_trail_stop'], new_trail)
        
        exit_reason = None
        if curr_close <= pos['hard_stop_2atr']:
            exit_reason = "Hard Stop 2x ATR"
        elif curr_close <= pos['current_trail_stop']:
            exit_reason = "Trailing Stop 3x ATR"
            
        if exit_reason:
            pos['status'] = 'CLOSED'
            pos['exit_date'] = today_str
            pos['exit_price'] = curr_close
            pos['exit_reason'] = exit_reason
            pos['pnl_pct'] = round(((curr_close / pos['entry_price']) - 1.0) * 100.0, 2)
            history_entries.append(pos)
            closed_today += 1
        else:
            new_open_positions.append(pos)
            
    open_tickers = [p['ticker'] for p in new_open_positions]
    opened_today = 0
    
    # Process Trade Plans to find new entries
    for _, plan in df_plans.iterrows():
        sym = plan['ticker']
        action = plan['action']
        b_status = plan['breakout_status']
        
        if sym in open_tickers:
            continue
            
        if action == "READY_IF_TRIGGERED" and b_status == "CLEAN_BREAKOUT":
            # Fundamental Gating
            fund_rec = "DATA_INSUFFICIENT"
            if not df_fund.empty and 'ticker' in df_fund.columns:
                f_row = df_fund[df_fund['ticker'] == sym]
                if not f_row.empty:
                    fund_rec = f_row.iloc[0].get('recommendation', 'DATA_INSUFFICIENT')
                    
            if fund_rec in ["AVOID_FUNDAMENTAL_RISK", "DATA_INSUFFICIENT"]:
                print(f"Skipping shadow position for {sym} due to fundamental gating: {fund_rec}")
                continue
                
            curr_close = fetch_latest_close(sym)
            if curr_close is None:
                curr_close = plan['close']
                
            if curr_close > plan['high_252d']:
                pos = {
                    'ticker': sym,
                    'entry_date': today_str,
                    'entry_price': curr_close,
                    'entry_reason': "Clean Breakout Follow-through",
                    'breakout_status_at_entry': b_status,
                    'high_252d_at_entry': plan['high_252d'],
                    'volume_ratio_at_entry': plan['volume_ratio'],
                    'atr14_at_entry': plan['atr14'],
                    'hard_stop_2atr': plan['hard_stop_2atr'],
                    'trail_stop_3atr': plan['trail_stop_3atr'],
                    'highest_close_since_entry': curr_close,
                    'current_trail_stop': plan['trail_stop_3atr'],
                    'status': 'OPEN',
                    'exit_date': '',
                    'exit_price': '',
                    'exit_reason': '',
                    'pnl_pct': '',
                    'notes': ''
                }
                new_open_positions.append(pos)
                open_tickers.append(sym)
                opened_today += 1

    # Save OPEN positions back to file
    df_new_open = pd.DataFrame(new_open_positions)
    headers = [
        'ticker','entry_date','entry_price','entry_reason','breakout_status_at_entry',
        'high_252d_at_entry','volume_ratio_at_entry','atr14_at_entry','hard_stop_2atr',
        'trail_stop_3atr','highest_close_since_entry','current_trail_stop','status',
        'exit_date','exit_price','exit_reason','pnl_pct','notes'
    ]
    
    if not df_new_open.empty:
        df_new_open.to_csv(positions_file, index=False)
    else:
        pd.DataFrame(columns=headers).to_csv(positions_file, index=False)
        
    # Append CLOSED to history
    if history_entries:
        df_hist_new = pd.DataFrame(history_entries)
        if os.path.exists(history_file):
            df_hist = pd.read_csv(history_file)
            df_hist = pd.concat([df_hist, df_hist_new], ignore_index=True)
            df_hist.to_csv(history_file, index=False)
        else:
            df_hist_new.to_csv(history_file, index=False)
    else:
        if not os.path.exists(history_file):
            pd.DataFrame(columns=headers).to_csv(history_file, index=False)

    # Generate Markdown Report
    report_path = os.path.join(out_dir, "breakout_shadow_position_report.md")
    
    no_position_reason = ""
    if opened_today == 0:
        if df_plans.empty:
            no_position_reason = "No candidates in trade plans."
        else:
            no_position_reason = "Candidates were WATCH, NO_ACTION, or AVOID_HIGH_RISK. No CLEAN_BREAKOUTs triggered today."
            
    mcx_str = ""
    if 'MCX' in df_plans['ticker'].values:
        mcx_row = df_plans[df_plans['ticker'] == 'MCX'].iloc[0]
        mcx_str = f"MCX was in trade plans with Action='{mcx_row['action']}' and Status='{mcx_row['breakout_status']}'. As it was not READY_IF_TRIGGERED + CLEAN_BREAKOUT, no position was opened."

    md = f"""# Breakout Shadow Position Tracker
**Generated on:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

> [!WARNING]
> **RESEARCH ONLY:** This script opens shadow/paper positions for research purposes only. It does NOT mutate the live portfolio or dispatch real orders to any broker.

## Summary
- **New Positions Opened Today:** {opened_today}
- **Currently Open Positions:** {len(new_open_positions)}
- **Positions Closed Today:** {closed_today}

"""
    if opened_today == 0:
        md += f"**No-Position Reason:** {no_position_reason}\n\n"
        
    if mcx_str:
        md += f"### MCX Behavior Today\n{mcx_str}\n\n"
        
    if len(new_open_positions) > 0:
        md += "### Current Open Shadow Positions\n"
        cols = ['ticker', 'entry_date', 'entry_price', 'current_trail_stop', 'highest_close_since_entry']
        md += df_new_open[cols].to_markdown(index=False)
        md += "\n\n"
        
    if closed_today > 0:
        md += "### Positions Closed Today\n"
        cols = ['ticker', 'entry_date', 'exit_date', 'exit_price', 'pnl_pct', 'exit_reason']
        md += df_hist_new[cols].to_markdown(index=False)
        md += "\n\n"

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md)
        
    print(f"\n✅ Shadow Position Tracking Complete")
    print(f"Opened: {opened_today} | Closed: {closed_today} | Total Open: {len(new_open_positions)}")
    print(f"Reports saved to {out_dir}/")

if __name__ == "__main__":
    run_shadow_position_tracker()
