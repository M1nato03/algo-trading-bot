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
            text=True,
            encoding='utf-8'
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

def fmt_report_value(value, decimals=3, suffix=""):
    try:
        if pd.isna(value):
            return "N/A"
        return f"{float(value):.{decimals}f}{suffix}"
    except (TypeError, ValueError):
        return str(value) if value not in (None, "") else "N/A"

def interpret_volatility_state(row):
    explicit = row.get("volatility_interpretation", "")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()

    state = str(row.get("volatility_state", "UNKNOWN")).upper()
    ratio = row.get("vol20_vol60_ratio", None)
    acceleration = row.get("vol_acceleration", None)
    atr_pct = row.get("atr_percentile_252d", None)
    clustering = str(row.get("clustering_score", "UNKNOWN")).upper()

    if state == "CALM_PULLBACK":
        return "Short-term volatility is contained; pullback risk appears orderly."
    if state == "NORMAL_WEAKNESS":
        return (
            "Weakness is present, but short-term volatility is below the 60D baseline "
            f"({fmt_report_value(ratio)}x) with {clustering.lower()} clustering."
        )
    if state == "VOLATILE_SELL_OFF":
        return "Volatility is elevated; treat breakouts as lower-quality until pressure cools."
    if state == "UNSTABLE_CRASH":
        return "Crash-like volatility diagnostics; research signals should be treated defensively."
    if state == "VOLATILITY_COOLDOWN":
        return (
            "Volatility is cooling after stress; monitor for cleaner continuation only after confirmation."
        )
    if state == "INSUFFICIENT_DATA":
        return "Not enough volatility history to classify the regime safely."

    return (
        "No specific interpretation available "
        f"(acceleration {fmt_report_value(acceleration)}, ATR percentile {fmt_report_value(atr_pct, 1, '%')})."
    )

def generate_daily_runner():
    print("=" * 80)
    print(" 🚀 Breakout Research Daily Runner — Research Only")
    print("=" * 80)
    print("=" * 80)
    print(" 🚀 Breakout Research Daily Runner — Research Only")
    print("=" * 80)
    print("Warning: This script does NOT mutate production state or place orders.")
    print("-" * 80)

    scripts = [
        os.path.join("research", "corporate_action_data_guard.py") + " --max-symbols 200",
        os.path.join("research", "breakout_shadow_tracker.py"),
        os.path.join("research", "breakout_trade_plan_generator.py"),
        os.path.join("research", "fundamental_scorecard_v2.py") + " --max-symbols 200",
        os.path.join("research", "valuation_reverse_dcf_mvp.py") + " --max-symbols 200",
        os.path.join("research", "breakout_shadow_position_tracker.py"),
        os.path.join("research", "breakout_review_agent.py"),
        os.path.join("research", "market_regime_critic_agent.py"),
        os.path.join("research", "data_quality_agent.py")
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
    fund_csv = os.path.join("reports", "fundamental_scorecard", "fundamental_scorecard_v2_breakout_candidates.csv")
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

    # 5. Review Summary
    rev_csv = os.path.join("reports", "breakout_reviews", "breakout_review_summary.csv")
    df_rev = pd.DataFrame()
    if os.path.exists(rev_csv):
        df_rev = pd.read_csv(rev_csv)

    # Market Regime Critic Summary
    regime_critic_csv = os.path.join("reports", "market_regime", "market_regime_critic_summary.csv")
    df_regime_critic = pd.DataFrame()
    if os.path.exists(regime_critic_csv):
        df_regime_critic = pd.read_csv(regime_critic_csv)

    # 6. Data Quality Summary
    dq_summary_csv = os.path.join("reports", "data_quality", "data_quality_summary.csv")
    dq_checks_csv = os.path.join("reports", "data_quality", "data_quality_checks.csv")
    df_dq_summary = pd.DataFrame()
    high_sev_issues = []
    if os.path.exists(dq_summary_csv):
        df_dq_summary = pd.read_csv(dq_summary_csv)
    if os.path.exists(dq_checks_csv):
        df_dq_checks = pd.read_csv(dq_checks_csv)
        if not df_dq_checks.empty and 'severity' in df_dq_checks.columns:
            high_sev_df = df_dq_checks[(df_dq_checks['severity'] == 'HIGH') & (df_dq_checks['status'] != 'PASS')]
            high_sev_issues = high_sev_df['check_name'].tolist()

    # 7. Skipped Symbols count (from DQ agent inputs)
    skipped_count = 0
    skipped_file = os.path.join("reports", "breakout_shadow_tracking", "skipped_symbols.csv")
    if os.path.exists(skipped_file):
        try:
            df_skipped = pd.read_csv(skipped_file)
            skipped_count = len(df_skipped)
        except:
            pass

    # 8. Valuation / Reverse DCF MVP
    val_csv = os.path.join("reports", "valuation_model", "valuation_reverse_dcf_snapshot.csv")
    val_counts = {}
    cf_counts = {}
    df_val = pd.DataFrame()
    if os.path.exists(val_csv):
        try:
            df_val = pd.read_csv(val_csv)
            if not df_val.empty and 'valuation_classification' in df_val.columns:
                val_counts = df_val['valuation_classification'].value_counts().to_dict()
            if not df_val.empty and 'cashflow_source' in df_val.columns:
                cf_counts = df_val['cashflow_source'].value_counts().to_dict()
        except:
            pass

    # 9. Corporate Action / Data Guard
    guard_csv = os.path.join("reports", "data_integrity", "corporate_action_data_guard_snapshot.csv")
    guard_counts = {}
    blocks_count = 0
    df_guard = pd.DataFrame()
    if os.path.exists(guard_csv):
        try:
            df_guard = pd.read_csv(guard_csv)
            if not df_guard.empty and 'guard_state' in df_guard.columns:
                guard_counts = df_guard['guard_state'].value_counts().to_dict()
                blocks_count = len(df_guard[df_guard['recommended_action'] == 'BLOCK_NEW_ENTRIES'])
        except:
            pass
            
    review_queue_csv = os.path.join("reports", "data_integrity", "symbol_manual_review_queue.csv")
    manual_review_symbols = []
    if os.path.exists(review_queue_csv):
        try:
            df_review = pd.read_csv(review_queue_csv)
            if not df_review.empty and 'ticker' in df_review.columns:
                manual_review_symbols = df_review['ticker'].tolist()
        except:
            pass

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
            df_merged = df_plans.merge(df_fund[['ticker', 'final_blended_score', 'grade', 'recommendation']], on='ticker', how='left')
            cols = ['ticker', 'breakout_status', 'action', 'final_blended_score', 'grade', 'recommendation']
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
                mcx_fund_str = f"- **Fundamental Score:** {mcx_fund['final_blended_score']:.1f}\n- **Grade:** {mcx_fund['grade']}\n- **Recommendation:** {mcx_fund['recommendation']}"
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

    if not df_rev.empty:
        r_row = df_rev.iloc[-1]
        report_md += f"\n## Review Agent Summary\n"
        report_md += f"- **Total Candidates Reviewed:** {r_row.get('total_candidates', 0)}\n"
        report_md += f"- **Technical Watch:** {r_row.get('watch_count', 0)}\n"
        report_md += f"- **Technically Ready & Fundamentally OK:** {r_row.get('fundamentally_ok_count', 0)}\n"
        report_md += f"- **Technically Ready but Fundamentally Blocked:** {r_row.get('fundamental_block_count', 0)}\n"
        report_md += f"- **High Risk / Data Insufficient:** {r_row.get('data_insufficient_count', 0)}\n"

    if not df_regime_critic.empty:
        rc_row = df_regime_critic.iloc[-1]
        report_md += f"\n## Market Regime Critic Summary\n"
        report_md += f"- **Stored Regime:** `{rc_row.get('stored_regime', 'UNKNOWN')}`\n"
        report_md += f"- **Critic Regime:** `{rc_row.get('critic_regime', 'UNKNOWN')}`\n"
        report_md += f"- **Agreement Status:** {rc_row.get('agreement', 'UNKNOWN')}\n"
        report_md += f"- **Confidence:** {rc_row.get('confidence', 'UNKNOWN')}\n"
        report_md += f"- **NIFTY Distance from SMA200:** {rc_row.get('nifty_dist_sma200', 0):.2f}%\n"
        report_md += f"- **Breadth > SMA50:** {rc_row.get('breadth_above_sma50', 0):.1f}%\n"
        report_md += f"- **Breadth > SMA200:** {rc_row.get('breadth_above_sma200', 0):.1f}%\n"
        report_md += f"- **Volatility State:** `{rc_row.get('volatility_state', 'UNKNOWN')}`\n"
        report_md += f"- **20D / 60D Realized Vol Ratio:** {fmt_report_value(rc_row.get('vol20_vol60_ratio'))}\n"
        report_md += f"- **Volatility Acceleration:** {fmt_report_value(rc_row.get('vol_acceleration'))}\n"
        report_md += f"- **ATR Percentile 252D:** {fmt_report_value(rc_row.get('atr_percentile_252d'), 1, '%')}\n"
        report_md += f"- **Volatility Clustering Score:** {rc_row.get('clustering_score', 'UNKNOWN')}\n"
        report_md += f"- **Volatility Interpretation:** {interpret_volatility_state(rc_row)}\n"

    if not df_val.empty:
        report_md += f"\n## Valuation / Reverse DCF Summary\n"
        report_md += "> [!NOTE]\n"
        report_md += "> Valuation is context-only, not a hard gate. It indicates implied expectations.\n\n"
        
        report_md += "### Valuation Classifications\n"
        if val_counts:
            for k, v in val_counts.items():
                report_md += f"- **{k}**: {v}\n"
        
        report_md += "\n### Cashflow Sources\n"
        if cf_counts:
            for k, v in cf_counts.items():
                report_md += f"- **{k}**: {v}\n"
        
        extreme = val_counts.get("GROWTH_EXPECTATION_EXTREME", 0)
        reasonable = val_counts.get("UNDERVALUED_OR_REASONABLE", 0)
        report_md += f"\n- EXTREME growth expectation names: {extreme}\n"
        report_md += f"- UNDERVALUED_OR_REASONABLE names: {reasonable}\n"

    if not df_guard.empty:
        report_md += f"\n## Corporate Action & Data Integrity Guard\n"
        if guard_counts:
            for k, v in guard_counts.items():
                report_md += f"- **{k}**: {v}\n"
        
        report_md += f"\n- **BLOCK_NEW_ENTRIES Count**: {blocks_count}\n"
        
        if manual_review_symbols:
            report_md += f"- **Manual Review Queue**: {', '.join(manual_review_symbols)}\n"
        else:
            report_md += f"- **Manual Review Queue**: None\n"
            
        if blocks_count > 0:
            report_md += "\n> [!CAUTION]\n"
            report_md += "> **Do not trust affected symbols for new Pool B/breakout entries until reviewed.**\n"

    if not df_dq_summary.empty:

        if high_sev_issues:
            report_md += f"- **High Severity Issues:** {', '.join(high_sev_issues)}\n"
        else:
            report_md += f"- **High Severity Issues:** None\n"

        report_md += f"- **Skipped Symbols Count:** {skipped_count}\n"

    report_path = os.path.join(out_dir, "breakout_daily_run_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)

    print("\n✅ Daily Research Pipeline Complete")
    print(f"Report saved to {report_path}")

if __name__ == "__main__":
    generate_daily_runner()
