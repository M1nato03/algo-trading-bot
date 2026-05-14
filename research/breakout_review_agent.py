import os
import sys
import datetime
import pandas as pd

sys.stdout.reconfigure(encoding='utf-8')

def classify_decision(action, fund_rec):
    if action == "READY_IF_TRIGGERED":
        if fund_rec in ["AVOID_FUNDAMENTAL_RISK", "DATA_INSUFFICIENT"]:
            return "TECHNICAL_READY_BUT_FUNDAMENTAL_BLOCK"
        else:
            return "TECHNICAL_READY_AND_FUNDAMENTALLY_OK"
    elif action == "WATCH":
        return "TECHNICAL_WATCH"
    elif action == "AVOID_HIGH_RISK":
        return "HIGH_RISK_AVOID"
    else:
        return "DATA_INSUFFICIENT"

def generate_review_note(ticker, status, action, fund_score, fund_grade, fund_rec, decision, entry_trigger, risk_note, val_class="", val_score="", val_growth="", val_source="", guard_state="", guard_action=""):
    note = f"Technical: {status} -> {action}. "
    
    if pd.isna(fund_score) or fund_score == "":
        note += "Fundamental: N/A. "
    else:
        note += f"Fundamental: Grade {fund_grade} ({fund_score:.1f}) -> {fund_rec}. "
        
    if val_class:
        if val_class == "UNDERVALUED_OR_REASONABLE":
            v_note = f"Valuation support ({val_growth}% implied growth via {val_source})."
        elif val_class == "FAIRLY_PRICED":
            v_note = f"Valuation acceptable ({val_growth}% implied growth via {val_source})."
        elif val_class == "GROWTH_EXPECTATION_HIGH":
            v_note = f"Valuation caution ({val_growth}% implied growth via {val_source})."
        elif val_class == "GROWTH_EXPECTATION_EXTREME":
            v_note = f"High expectation risk ({val_growth}% implied growth via {val_source})."
        elif val_class == "DATA_INSUFFICIENT":
            v_note = "Valuation unknown (data insufficient)."
        elif val_class == "NOT_APPLICABLE_FINANCIALS":
            v_note = "Use sector-specific valuation later."
        else:
            v_note = f"Valuation: {val_class}."
            
        note += f"Valuation [{val_score}]: {v_note} "
        
    if guard_state:
        if guard_state == "DATA_OK":
            g_note = "clean"
        elif guard_state == "CORPORATE_ACTION_RECENT":
            g_note = "watch adjustment / verify chart"
        elif guard_state == "BLOCK_NEW_ENTRIES":
            g_note = "warning only for now"
        elif guard_state == "ADJUSTMENT_UNVERIFIED":
            g_note = "manual review required"
        else:
            g_note = guard_state
        note += f"Guard: {g_note}. "
        
    if decision == "TECHNICAL_READY_BUT_FUNDAMENTAL_BLOCK":
        note += "Blocked from shadow position due to fundamental risk."
    elif decision == "TECHNICAL_READY_AND_FUNDAMENTALLY_OK":
        note += "Fundamentally cleared for shadow position upon technical trigger."
    elif decision == "TECHNICAL_WATCH":
        note += f"Watching for setup development. Next condition: {entry_trigger}."
    elif decision == "HIGH_RISK_AVOID":
        note += f"Avoiding setup. Risk note: {risk_note}."
        
    return note

def get_next_condition(decision, entry_trigger):
    if decision == "HIGH_RISK_AVOID":
        return "N/A"
    return entry_trigger if pd.notna(entry_trigger) else "Wait for clean breakout"

def run_review_agent():
    print("=" * 80)
    print(" 📝 Breakout Review / Journal Agent (Research Only)")
    print("=" * 80)
    
    out_dir = os.path.join("reports", "breakout_reviews")
    os.makedirs(out_dir, exist_ok=True)
    
    journal_csv = os.path.join(out_dir, "breakout_candidate_journal.csv")
    summary_csv = os.path.join(out_dir, "breakout_review_summary.csv")
    review_md = os.path.join(out_dir, "breakout_review_today.md")
    
    plans_file = os.path.join("reports", "breakout_shadow_tracking", "breakout_trade_plans.csv")
    fund_file_v2 = os.path.join("reports", "fundamental_scorecard", "fundamental_scorecard_v2_breakout_candidates.csv")
    fund_file_v1 = os.path.join("reports", "fundamental_scorecard", "fundamental_scorecard_breakout_candidates.csv")
    pos_file = os.path.join("reports", "breakout_shadow_tracking", "breakout_shadow_positions.csv")
    
    if not os.path.exists(plans_file):
        print(f"[FAIL] Missing trade plans file: {plans_file}")
        return
        
    df_plans = pd.read_csv(plans_file)
    df_fund = pd.DataFrame()
    if os.path.exists(fund_file_v2):
        df_fund = pd.read_csv(fund_file_v2)
        print("Using Fundamental Scorecard v2.")
    elif os.path.exists(fund_file_v1):
        df_fund = pd.read_csv(fund_file_v1)
        print("⚠️ Warning: Fundamental Scorecard v2 missing. Using v1.")
        
    df_pos = pd.DataFrame()
    open_pos_count = 0
    if os.path.exists(pos_file):
        df_pos = pd.read_csv(pos_file)
        if not df_pos.empty and 'status' in df_pos.columns:
            open_pos_count = len(df_pos[df_pos['status'] == 'OPEN'])

    df_val = pd.DataFrame()
    val_file = os.path.join("reports", "valuation_model", "valuation_reverse_dcf_snapshot.csv")
    if os.path.exists(val_file):
        df_val = pd.read_csv(val_file)

    df_guard = pd.DataFrame()
    guard_file = os.path.join("reports", "data_integrity", "corporate_action_data_guard_snapshot.csv")
    if os.path.exists(guard_file):
        df_guard = pd.read_csv(guard_file)
        # Normalise ticker: strip .NS/.BO so it matches bare symbols in trade plans
        if not df_guard.empty and 'ticker' in df_guard.columns:
            df_guard['_ticker_bare'] = (
                df_guard['ticker'].str.upper()
                .str.replace(r'\.(NS|BO)$', '', regex=True)
                .str.strip()
            )
            
    today_str = datetime.date.today().isoformat()
    journal_records = []
    
    # Merge and Classify
    for _, plan in df_plans.iterrows():
        sym = plan.get('ticker', '')
        b_status = plan.get('breakout_status', '')
        action = plan.get('action', '')
        trigger = plan.get('entry_trigger', '')
        r_note = plan.get('position_risk_note', '')
        
        f_score, f_grade, f_rec = "", "", "DATA_INSUFFICIENT"
        
        if not df_fund.empty and 'ticker' in df_fund.columns:
            f_row = df_fund[df_fund['ticker'] == sym]
            if not f_row.empty:
                # v2 uses 'final_blended_score', v1 uses 'final_fundamental_score'
                f_score = f_row.iloc[0].get('final_blended_score', f_row.iloc[0].get('final_fundamental_score', ""))
                f_grade = f_row.iloc[0].get('grade', "")
                f_rec = f_row.iloc[0].get('recommendation', "DATA_INSUFFICIENT")

        v_class, v_score, v_growth, v_source = "", "", "", ""
        if not df_val.empty and 'ticker' in df_val.columns:
            v_row = df_val[df_val['ticker'] == sym]
            if not v_row.empty:
                v_class = v_row.iloc[0].get('valuation_classification', "")
                v_score = v_row.iloc[0].get('valuation_risk_score', "")
                v_growth = v_row.iloc[0].get('implied_growth_base', "")
                v_source = v_row.iloc[0].get('cashflow_source', "")

        g_state, g_action = "", ""
        if not df_guard.empty and '_ticker_bare' in df_guard.columns:
            # Match bare symbol (MCX) against normalised guard ticker (stripped of .NS/.BO)
            sym_upper = str(sym).upper().strip()
            g_row = df_guard[df_guard['_ticker_bare'] == sym_upper]
            if not g_row.empty:
                g_state = g_row.iloc[0].get('guard_state', "")
                g_action = g_row.iloc[0].get('recommended_action', "")
                
        decision = classify_decision(action, f_rec)
        next_cond = get_next_condition(decision, trigger)
        
        if f_score != "":
            f_score = float(f_score)
            
        review_note = generate_review_note(
            sym, b_status, action, f_score, f_grade, f_rec, decision, trigger, r_note,
            v_class, v_score, v_growth, v_source, g_state, g_action
        )
        
        record = {
            'date': today_str,
            'ticker': sym,
            'breakout_status': b_status,
            'technical_action': action,
            'fundamental_score': f_score,
            'fundamental_grade': f_grade,
            'fundamental_recommendation': f_rec,
            'valuation_classification': v_class,
            'valuation_risk_score': v_score,
            'implied_growth_base': v_growth,
            'cashflow_source': v_source,
            'guard_state': g_state,
            'guard_recommended_action': g_action,
            'decision_outcome': decision,
            'next_condition': next_cond,
            'risk_notes': r_note,
            'review_note': review_note
        }
        journal_records.append(record)
        
    df_journal_new = pd.DataFrame(journal_records)
    
    # Save Journal (Append)
    if not df_journal_new.empty:
        if os.path.exists(journal_csv):
            df_journal_old = pd.read_csv(journal_csv)
            df_journal_combined = pd.concat([df_journal_old, df_journal_new], ignore_index=True)
            df_journal_combined.to_csv(journal_csv, index=False)
        else:
            df_journal_new.to_csv(journal_csv, index=False)
            
    # Calculate Summary Stats
    total_candidates = len(journal_records)
    watch_count = sum(1 for r in journal_records if r['decision_outcome'] == 'TECHNICAL_WATCH')
    fund_ok_count = sum(1 for r in journal_records if r['decision_outcome'] == 'TECHNICAL_READY_AND_FUNDAMENTALLY_OK')
    fund_block_count = sum(1 for r in journal_records if r['decision_outcome'] == 'TECHNICAL_READY_BUT_FUNDAMENTAL_BLOCK')
    data_insuf_count = sum(1 for r in journal_records if r['decision_outcome'] == 'DATA_INSUFFICIENT')
    
    summary_data = [{
        'date': today_str,
        'total_candidates': total_candidates,
        'watch_count': watch_count,
        'fundamentally_ok_count': fund_ok_count,
        'fundamental_block_count': fund_block_count,
        'data_insufficient_count': data_insuf_count,
        'shadow_positions_open_count': open_pos_count
    }]
    pd.DataFrame(summary_data).to_csv(summary_csv, index=False)
    
    # Generate Markdown Report
    md = f"# Breakout Review & Journal\n**Date:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
    md += "> [!WARNING]\n> **RESEARCH ONLY:** This review is strictly for research learning and shadow tracking. It does not place real orders.\n\n"
    
    md += "## Executive Summary\n"
    md += f"- **Total Candidates Reviewed:** {total_candidates}\n"
    md += f"- **Technical Watch Candidates:** {watch_count}\n"
    md += f"- **Technically Ready & Fundamentally OK:** {fund_ok_count}\n"
    md += f"- **Technically Ready but Fundamentally Blocked:** {fund_block_count}\n"
    md += f"- **Shadow Positions Currently Open:** {open_pos_count}\n\n"
    
    md += "## Candidates Reviewed\n\n"
    
    if df_journal_new.empty:
        md += "_No candidates available for review today._\n\n"
    else:
        # Groupings
        ok_df = df_journal_new[df_journal_new['decision_outcome'] == 'TECHNICAL_READY_AND_FUNDAMENTALLY_OK']
        watch_df = df_journal_new[df_journal_new['decision_outcome'] == 'TECHNICAL_WATCH']
        block_df = df_journal_new[df_journal_new['decision_outcome'] == 'TECHNICAL_READY_BUT_FUNDAMENTAL_BLOCK']
        high_risk_df = df_journal_new[df_journal_new['decision_outcome'].isin(['HIGH_RISK_AVOID', 'DATA_INSUFFICIENT'])]
        
        md += "### Approved Candidates (Fundamentally OK & Technically Ready)\n"
        if not ok_df.empty:
            for _, r in ok_df.iterrows():
                md += f"**{r['ticker']}**\n- {r['review_note']}\n\n"
        else:
            md += "_None._\n\n"
            
        md += "### Watchlist Candidates (Developing Setup)\n"
        if not watch_df.empty:
            for _, r in watch_df.iterrows():
                md += f"**{r['ticker']}**\n- {r['review_note']}\n\n"
        else:
            md += "_None._\n\n"
            
        md += "### Technically Ready but Fundamentally Blocked\n"
        if not block_df.empty:
            for _, r in block_df.iterrows():
                md += f"**{r['ticker']}**\n- {r['review_note']}\n\n"
        else:
            md += "_None._\n\n"
            
        md += "### High Risk / Data Insufficient\n"
        if not high_risk_df.empty:
            for _, r in high_risk_df.iterrows():
                md += f"**{r['ticker']}**\n- {r['review_note']}\n\n"
        else:
            md += "_None._\n\n"
            
        md += "## Tomorrow's Watch Conditions\n"
        watch_conds = df_journal_new[df_journal_new['next_condition'] != 'N/A']
        if not watch_conds.empty:
            for _, r in watch_conds.iterrows():
                md += f"- **{r['ticker']}**: {r['next_condition']}\n"
        else:
            md += "_No specific watch conditions._\n"
            
    with open(review_md, "w", encoding="utf-8") as f:
        f.write(md)
        
    print(f"[PASS] Candidates Reviewed: {total_candidates}")
    print(f"       Watch: {watch_count} | OK: {fund_ok_count} | Blocked: {fund_block_count}")
    print(f"Reports saved to {out_dir}/")

if __name__ == "__main__":
    run_review_agent()
