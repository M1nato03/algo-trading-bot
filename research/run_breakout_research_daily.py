import os
import sys
import datetime
import subprocess
import pandas as pd

sys.stdout.reconfigure(encoding='utf-8')

def run_script(script_cmd: str) -> bool:
    print(f"Running: {script_cmd} ...", end=" ", flush=True)
    try:
        cmd = [sys.executable] + script_cmd.split(" ")
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            print("[PASS]")
            return True
        else:
            print("[FAIL]")
            print("--- STDOUT ---")
            print(result.stdout)
            print("--- STDERR ---")
            print(result.stderr)
            return False
    except Exception as e:
        print(f"[ERROR] {e}")
        return False

def generate_daily_runner():
    print("=" * 80)
    print(" 🚀 Breakout Research Daily Runner — Research Only")
    print("=" * 80)
    print("Warning: This script does NOT mutate production state or place orders.")
    print("-" * 80)
    
    scripts = [
        os.path.join("research", "breakout_shadow_tracker.py"),
        os.path.join("research", "breakout_trade_plan_generator.py"),
        os.path.join("research", "fundamental_scorecard.py") + " --max-symbols 200",
        os.path.join("research", "breakout_shadow_position_tracker.py")
    ]
    
    step_results = []
    all_passed = True
    
    for s_cmd in scripts:
        s_path = s_cmd.split(" ")[0]
        if not os.path.exists(s_path):
            print(f"[FAIL] Script not found: {s_path}")
            step_results.append((s_cmd, "FAIL"))
            all_passed = False
            break
            
        success = run_script(s_cmd)
        if success:
            step_results.append((s_cmd, "PASS"))
        else:
            step_results.append((s_cmd, "FAIL"))
            all_passed = False
            break

    if not all_passed:
        print("Pipeline halted due to a failed step.")
        
    # Gather statistics
    out_dir = os.path.join("reports", "breakout_shadow_tracking")
    os.makedirs(out_dir, exist_ok=True)
    
    # 1. Candidates found
    shadow_csv = os.path.join(out_dir, "breakout_shadow_today.csv")
    candidates_found = 0
    df_shadow = pd.DataFrame()
    if os.path.exists(shadow_csv):
        df_shadow = pd.read_csv(shadow_csv)
        candidates_found = len(df_shadow)
        
    # 2. Trade plan actions
    plans_csv = os.path.join(out_dir, "breakout_trade_plans.csv")
    action_counts = {}
    df_plans = pd.DataFrame()
    if os.path.exists(plans_csv):
        df_plans = pd.read_csv(plans_csv)
        if not df_plans.empty and 'action' in df_plans.columns:
            action_counts = df_plans['action'].value_counts().to_dict()
            
    # 3. Fundamental scores for candidates
    fund_csv = os.path.join("reports", "fundamental_scorecard", "fundamental_scorecard_breakout_candidates.csv")
    df_fund = pd.DataFrame()
    if os.path.exists(fund_csv):
        df_fund = pd.read_csv(fund_csv)
        
    # 4. Positions
    pos_csv = os.path.join(out_dir, "breakout_shadow_positions.csv")
    open_positions = 0
    new_opened_today = 0
    today_str = datetime.date.today().isoformat()
    if os.path.exists(pos_csv):
        df_pos = pd.read_csv(pos_csv)
        if not df_pos.empty and 'status' in df_pos.columns:
            open_positions = len(df_pos[df_pos['status'] == 'OPEN'])
            new_opened_today = len(df_pos[(df_pos['status'] == 'OPEN') & (df_pos['entry_date'] == today_str)])
            
    hist_csv = os.path.join(out_dir, "breakout_shadow_position_history.csv")
    closed_today = 0
    if os.path.exists(hist_csv):
        df_hist = pd.read_csv(hist_csv)
        if not df_hist.empty and 'exit_date' in df_hist.columns:
            closed_today = len(df_hist[df_hist['exit_date'] == today_str])

    # Generate Markdown Report
    report_md = f"""# Breakout Daily Run Report
**Generated on:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

> [!WARNING]
> **RESEARCH ONLY:** This runner executes the breakout shadow tracking workflow. It does NOT mutate the live portfolio or dispatch real orders.

## Pipeline Status
"""
    for script, status in step_results:
        report_md += f"- `{script}`: **{status}**\n"
        
    if not all_passed:
        report_md += "\n> [!CAUTION]\n> **Pipeline halted due to failure.** Metrics below may be incomplete.\n"

    report_md += f"""
## Summary Metrics
- **Candidates Found:** {candidates_found}
- **Trade Plan Actions:**
"""
    if action_counts:
        for act, count in action_counts.items():
            report_md += f"  - {act}: {count}\n"
    else:
        report_md += "  - None\n"
        
    report_md += f"""
- **New Shadow Positions Opened:** {new_opened_today}
- **Currently Open Shadow Positions:** {open_positions}
- **Shadow Positions Closed Today:** {closed_today}

## Top Candidates / Plans
"""
    if not df_plans.empty:
        if not df_fund.empty and 'ticker' in df_fund.columns:
            df_merged = df_plans.merge(df_fund[['ticker', 'final_fundamental_score', 'grade', 'recommendation']], on='ticker', how='left')
            cols = ['ticker', 'breakout_status', 'action', 'final_fundamental_score', 'grade', 'recommendation']
            top_plans = df_merged.head(10)[cols]
        else:
            cols = ['ticker', 'breakout_status', 'position_risk_note', 'action', 'entry_trigger']
            top_plans = df_plans.head(10)[cols]
            
        report_md += top_plans.to_markdown(index=False)
        report_md += "\n"
        
        # MCX Example if present
        if 'MCX' in df_plans['ticker'].values:
            mcx_plan = df_plans[df_plans['ticker'] == 'MCX'].iloc[0]
            mcx_fund_str = ""
            if not df_fund.empty and 'MCX' in df_fund['ticker'].values:
                mcx_fund = df_fund[df_fund['ticker'] == 'MCX'].iloc[0]
                mcx_fund_str = f"- **Fundamental Score:** {mcx_fund['final_fundamental_score']:.1f}\n- **Grade:** {mcx_fund['grade']}\n- **Recommendation:** {mcx_fund['recommendation']}"
            else:
                mcx_fund_str = "- **Fundamental Score:** N/A\n- **Grade:** N/A\n- **Recommendation:** N/A"
                
            report_md += f"\n### MCX Status\n- **Technical Status:** {mcx_plan['breakout_status']} ({mcx_plan['action']})\n{mcx_fund_str}\n"
    elif not df_shadow.empty:
        cols = ['ticker', 'distance_to_252d_high_pct', 'volume_ratio', 'stop_distance_pct', 'risk_bucket']
        top_candidates = df_shadow.head(10)[cols]
        report_md += top_candidates.to_markdown(index=False)
        report_md += "\n"
    else:
        report_md += "_No candidates or plans generated today._\n"
        
    report_path = os.path.join(out_dir, "breakout_daily_run_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)
        
    print("\n✅ Daily Research Pipeline Complete")
    print(f"Report saved to {report_path}")

if __name__ == "__main__":
    generate_daily_runner()
