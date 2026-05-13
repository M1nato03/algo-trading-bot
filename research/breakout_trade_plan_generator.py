import os
import sys
import datetime
import pandas as pd

sys.stdout.reconfigure(encoding='utf-8')

def generate_trade_plans():
    print("=" * 80)
    print(" 📋 Breakout Trade Plan Generator (Research Only)")
    print("=" * 80)
    print("Warning: This script does NOT mutate production state or place orders.")
    print("-" * 80)
    
    in_csv = os.path.join("reports", "breakout_shadow_tracking", "breakout_shadow_today.csv")
    out_dir = os.path.join("reports", "breakout_shadow_tracking")
    
    if not os.path.exists(in_csv):
        print(f"File not found: {in_csv}")
        print("Please run `python research/breakout_shadow_tracker.py` first.")
        return
        
    df_shadow = pd.read_csv(in_csv)
    if df_shadow.empty:
        print("No candidates found in today's shadow tracker output.")
        # Create empty reports to satisfy validation
        pd.DataFrame().to_csv(os.path.join(out_dir, "breakout_trade_plans.csv"), index=False)
        with open(os.path.join(out_dir, "breakout_trade_plan_report.md"), "w") as f:
            f.write("# Breakout Trade Plan Report\nNo candidates to process today.\n")
        return

    required_columns = {'ticker', 'close', 'day_high', 'high_252d', 'volume_ratio'}
    missing_columns = sorted(required_columns - set(df_shadow.columns))
    if missing_columns:
        raise ValueError(
            "breakout_shadow_today.csv is missing required OHLC context columns "
            f"{missing_columns}. Re-run research/breakout_shadow_tracker.py first."
        )
        
    plans = []
    
    for _, row in df_shadow.iterrows():
        sym = row['ticker']
        print(f"Processing trade plan for {sym}...")

        curr_close = float(row['close'])
        day_open = float(row['day_open']) if 'day_open' in row and pd.notna(row['day_open']) else None
        day_high = float(row['day_high'])
        day_low = float(row['day_low']) if 'day_low' in row and pd.notna(row['day_low']) else None
        day_close = float(row['day_close']) if 'day_close' in row and pd.notna(row['day_close']) else curr_close
        prev_close = float(row['prev_close']) if 'prev_close' in row and pd.notna(row['prev_close']) else None
        high_252d = float(row['high_252d'])
        stop_dist_pct = float(row['stop_distance_pct'])
        vol_ratio = float(row['volume_ratio'])
        hard_stop = float(row['hard_stop_2atr'])
        atr14 = float(row['atr14'])
        
        # Position Risk Note
        if stop_dist_pct < 5.0:
            risk_note = "LOW"
        elif stop_dist_pct <= 8.0:
            risk_note = "MEDIUM"
        else:
            risk_note = "HIGH"
            
        # Breakout Status
        if curr_close > high_252d:
            b_status = "CLEAN_BREAKOUT"
        elif day_high >= high_252d and curr_close <= high_252d:
            b_status = "FAILED_INTRADAY_BREAKOUT"
        elif curr_close >= 0.98 * high_252d and curr_close <= high_252d:
            b_status = "NEAR_BREAKOUT"
        else:
            b_status = "WATCH_ONLY"
            
        # Entry Trigger
        if b_status == "CLEAN_BREAKOUT":
            trigger = "Next-day continuation above current close or hold above breakout level"
        elif b_status == "NEAR_BREAKOUT":
            trigger = "Close above 252D high"
        elif b_status == "FAILED_INTRADAY_BREAKOUT":
            trigger = "Reclaim and close above 252D high"
        else:
            trigger = "No entry trigger yet"
            
        # Invalidation Level
        inv_val = max(hard_stop, curr_close - 2.0 * atr14)
        invalidation = f"{inv_val:.2f}"
        if b_status in ["CLEAN_BREAKOUT", "FAILED_INTRADAY_BREAKOUT"]:
            invalidation += f" (also watch breakout level {high_252d:.2f} failure)"
            
        # Action Logic
        if b_status == "FAILED_INTRADAY_BREAKOUT":
            action = "WATCH"
        elif b_status == "NEAR_BREAKOUT":
            action = "WATCH"
        elif b_status == "CLEAN_BREAKOUT" and risk_note != "HIGH" and vol_ratio >= 1.5:
            action = "READY_IF_TRIGGERED"
        elif b_status == "WATCH_ONLY" and vol_ratio >= 1.5 and curr_close >= 0.98 * high_252d:
            action = "WATCH"
        elif risk_note == "HIGH":
            action = "AVOID_HIGH_RISK"
        else:
            action = "NO_ACTION"
            
        plans.append({
            'date': row['date'],
            'ticker': sym,
            'day_open': round(day_open, 2) if day_open is not None else '',
            'day_high': round(day_high, 2),
            'day_low': round(day_low, 2) if day_low is not None else '',
            'day_close': round(day_close, 2),
            'prev_close': round(prev_close, 2) if prev_close is not None else '',
            'close': curr_close,
            'high_252d': high_252d,
            'closed_above_252d_high': bool(curr_close > high_252d),
            'intraday_broke_252d_high': bool(day_high >= high_252d),
            'failed_intraday_breakout': bool(day_high >= high_252d and curr_close <= high_252d),
            'distance_to_252d_high_pct': row['distance_to_252d_high_pct'],
            'volume_ratio': vol_ratio,
            'sma50': row['sma50'],
            'sma200': row['sma200'],
            'atr14': atr14,
            'hard_stop_2atr': hard_stop,
            'trail_stop_3atr': row['trail_stop_3atr'],
            'stop_distance_pct': stop_dist_pct,
            'position_risk_note': risk_note,
            'breakout_status': b_status,
            'entry_trigger': trigger,
            'invalidation_level': invalidation,
            'action': action
        })
        
    df_plans = pd.DataFrame(plans)
    
    csv_path = os.path.join(out_dir, "breakout_trade_plans.csv")
    df_plans.to_csv(csv_path, index=False)
    
    # Generate Markdown
    action_counts = df_plans['action'].value_counts().to_dict()
    mcx_note = ""
    
    if 'MCX' in df_plans['ticker'].values:
        mcx_row = df_plans[df_plans['ticker'] == 'MCX'].iloc[0]
        mcx_note = f"""
### Special Note on MCX
MCX was processed and classified as **{mcx_row['breakout_status']}**. 
- Day High: {mcx_row['day_high']}
- 252D High: {mcx_row['high_252d']}
- Current Close: {mcx_row['close']}
- Assigned Action: **{mcx_row['action']}**
- Entry Trigger: {mcx_row['entry_trigger']}
"""

    report_md = f"""# Breakout Trade Plan Report
**Generated on:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

> [!WARNING]
> **SHADOW / RESEARCH ONLY:** This document represents hypothetical trade plans based on structural edge. It does NOT place real orders, alert Telegram, or modify production JSON states.

## Summary
- **Total Candidates Processed:** {len(df_plans)}
- **Action Breakdown:**
"""
    for act, count in action_counts.items():
        report_md += f"  - {act}: {count}\n"
        
    report_md += mcx_note
    
    report_md += "\n## Top Trade Plans\n"
    cols_to_show = ['ticker', 'breakout_status', 'position_risk_note', 'action', 'entry_trigger']
    report_md += df_plans[cols_to_show].to_markdown(index=False)
    
    report_path = os.path.join(out_dir, "breakout_trade_plan_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)
        
    print("\n✅ Trade Plan Generation Complete")
    print(f"Processed {len(df_plans)} candidates.")
    print(f"Reports saved to {out_dir}/")

if __name__ == "__main__":
    generate_trade_plans()
