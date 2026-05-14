import os
import sys
import datetime
import pandas as pd

sys.stdout.reconfigure(encoding='utf-8')

def add_check(results, name, status, severity, details):
    results.append({
        "check_name": name,
        "status": status,
        "severity": severity,
        "details": details
    })

def run_data_quality_agent():
    print("=" * 80)
    print(" 🕵️ Data Quality Agent (Research Only)")
    print("=" * 80)
    
    out_dir = os.path.join("reports", "data_quality")
    os.makedirs(out_dir, exist_ok=True)
    
    today_str = datetime.date.today().isoformat()
    today_date = datetime.date.today()
    results = []
    data_cache = {}
    
    # Files definitions
    expected_files = {
        "shadow_today": {"path": os.path.join("reports", "breakout_shadow_tracking", "breakout_shadow_today.csv"), "core": True},
        "trade_plans": {"path": os.path.join("reports", "breakout_shadow_tracking", "breakout_trade_plans.csv"), "core": True},
        "fund_scorecard_v2": {"path": os.path.join("reports", "fundamental_scorecard", "fundamental_scorecard_v2.csv"), "core": True},
        "fund_candidates_v2": {"path": os.path.join("reports", "fundamental_scorecard", "fundamental_scorecard_v2_breakout_candidates.csv"), "core": True},
        "sector_summary": {"path": os.path.join("reports", "fundamental_scorecard", "sector_metric_summary.csv"), "core": False},
        "shadow_pos": {"path": os.path.join("reports", "breakout_shadow_tracking", "breakout_shadow_positions.csv"), "core": True},
        "shadow_hist": {"path": os.path.join("reports", "breakout_shadow_tracking", "breakout_shadow_position_history.csv"), "core": False},
        "journal": {"path": os.path.join("reports", "breakout_reviews", "breakout_candidate_journal.csv"), "core": False},
        "journal_summary": {"path": os.path.join("reports", "breakout_reviews", "breakout_review_summary.csv"), "core": False},
        "volatility_diagnostics": {"path": os.path.join("reports", "market_regime", "volatility_diagnostics.csv"), "core": True},
        "daily_run_report": {"path": os.path.join("reports", "breakout_shadow_tracking", "breakout_daily_run_report.md"), "core": True},
        "valuation_snapshot": {"path": os.path.join("reports", "valuation_model", "valuation_reverse_dcf_snapshot.csv"), "core": True},
        "valuation_report": {"path": os.path.join("reports", "valuation_model", "valuation_reverse_dcf_report.md"), "core": True},
        "guard_snapshot": {"path": os.path.join("reports", "data_integrity", "corporate_action_data_guard_snapshot.csv"), "core": True},
        "guard_report": {"path": os.path.join("reports", "data_integrity", "corporate_action_data_guard_report.md"), "core": True},
        "guard_review_queue": {"path": os.path.join("reports", "data_integrity", "symbol_manual_review_queue.csv"), "core": False}
    }

    skipped_files = [
        os.path.join("reports", "breakout_shadow_tracking", "skipped_symbols.csv"),
        os.path.join("reports", "fundamental_scorecard", "skipped_symbols.csv"),
        os.path.join("reports", "breakout_robustness_ex", "skipped_symbols.csv"), # Used in robustness script
        os.path.join("reports", "valuation_model", "skipped_symbols.csv")
    ]
    
    req_cols = {
        "shadow_today": ['ticker', 'close', 'high_252d', 'volume_ratio', 'sma50', 'sma200', 'atr14', 'day_high', 'day_low', 'day_open', 'prev_close', 'failed_intraday_breakout'],
        "trade_plans": ['ticker', 'breakout_status', 'action', 'entry_trigger', 'position_risk_note'],
        "fund_candidates_v2": ['ticker', 'sector', 'industry', 'universe_relative_score', 'sector_relative_score', 'final_blended_score', 'grade', 'recommendation'],
        "journal": ['date', 'ticker', 'breakout_status', 'technical_action', 'fundamental_score', 'fundamental_grade', 'fundamental_recommendation', 'decision_outcome', 'next_condition', 'risk_notes', 'review_note'],
        "volatility_diagnostics": ['volatility_state', 'realized_vol20', 'realized_vol60', 'vol20_vol60_ratio', 'vol_acceleration', 'atr_percentile_252d', 'clustering_score'],
        "valuation_snapshot": ['ticker', 'valuation_classification', 'valuation_risk_score', 'implied_growth_base', 'cashflow_source', 'marketCap'],
        "guard_snapshot": ['ticker', 'guard_state', 'recommended_action', 'manual_review_required', 'issue_type', 'latest_close', 'one_day_return_pct', 'corporate_action_detected']
    }
    
    # A. File Existence & Freshness
    for key, info in expected_files.items():
        path = info["path"]
        core = info["core"]
        if not os.path.exists(path):
            sev = "HIGH" if core else "LOW"
            status = "FAIL" if core else "WARN"
            add_check(results, f"File_Exists_{key}", status, sev, f"Missing: {path}")
        else:
            mtime = datetime.date.fromtimestamp(os.path.getmtime(path))
            fresh = mtime == today_date
            if fresh:
                add_check(results, f"File_Exists_{key}", "PASS", "LOW", f"Exists and fresh: {path}")
            else:
                sev = "HIGH" if core else "MEDIUM"
                add_check(results, f"File_Fresh_{key}", "WARN", sev, f"Stale file: {path} (last modified {mtime})")
            
            # Load CSVs to cache if applicable
            if path.endswith(".csv"):
                try:
                    df = pd.read_csv(path)
                    data_cache[key] = df
                except Exception as e:
                    add_check(results, f"File_Read_{key}", "FAIL", "HIGH", f"Error reading {path}: {e}")

    # B. Required columns
    for key, cols in req_cols.items():
        if key in data_cache:
            df = data_cache[key]
            missing = [c for c in cols if c not in df.columns]
            if missing:
                add_check(results, f"ReqCols_{key}", "FAIL", "HIGH", f"Missing columns: {missing}")
            else:
                add_check(results, f"ReqCols_{key}", "PASS", "LOW", "All required columns present.")
                
    # C. Consistency Checks
    if "trade_plans" in data_cache and "shadow_today" in data_cache:
        plans_tickers = set(data_cache["trade_plans"]['ticker'])
        shadow_tickers = set(data_cache["shadow_today"]['ticker'])
        missing_in_shadow = plans_tickers - shadow_tickers
        if missing_in_shadow:
            add_check(results, "Consist_Plans_in_Shadow", "FAIL", "HIGH", f"Tickers in plans but not shadow: {missing_in_shadow}")
        else:
            add_check(results, "Consist_Plans_in_Shadow", "PASS", "LOW", "All trade plan tickers exist in shadow_today.")
            
    if "trade_plans" in data_cache and "fund_candidates_v2" in data_cache:
        plans_tickers = set(data_cache["trade_plans"]['ticker'])
        fund_tickers = set(data_cache["fund_candidates_v2"]['ticker'])
        missing_fund = plans_tickers - fund_tickers
        if missing_fund:
            add_check(results, "Consist_Fund_Candidates", "WARN", "MEDIUM", f"Missing fundamental data for: {missing_fund}")
        else:
            add_check(results, "Consist_Fund_Candidates", "PASS", "LOW", "All trade plan tickers have fundamental data.")
            
    if "journal" in data_cache and "trade_plans" in data_cache:
        df_j = data_cache["journal"]
        if 'date' in df_j.columns and 'ticker' in df_j.columns:
            today_journal = df_j[df_j['date'] == today_str]
            j_tickers = set(today_journal['ticker'])
            p_tickers = set(data_cache["trade_plans"]['ticker'])
            missing_plans = j_tickers - p_tickers
            if missing_plans:
                add_check(results, "Consist_Journal_Plans", "FAIL", "HIGH", f"Journaled today but not in plans: {missing_plans}")
            else:
                add_check(results, "Consist_Journal_Plans", "PASS", "LOW", "Journal tickers match trade plans.")
                
    if "shadow_pos" in data_cache:
        df_pos = data_cache["shadow_pos"]
        if not df_pos.empty and 'status' in df_pos.columns and 'ticker' in df_pos.columns:
            open_pos = df_pos[df_pos['status'] == 'OPEN']
            dupes = open_pos[open_pos.duplicated('ticker')]['ticker'].tolist()
            if dupes:
                add_check(results, "Consist_No_Dupes_Pos", "FAIL", "HIGH", f"Duplicate open positions for: {dupes}")
            else:
                add_check(results, "Consist_No_Dupes_Pos", "PASS", "LOW", "No duplicate open positions.")
                
            closed_in_open_file = df_pos[df_pos['status'] == 'CLOSED']
            if not closed_in_open_file.empty:
                add_check(results, "Consist_No_Closed_In_Open", "FAIL", "HIGH", "Found CLOSED positions in active positions file.")
            else:
                add_check(results, "Consist_No_Closed_In_Open", "PASS", "LOW", "No closed positions in active positions file.")
                
            # Stop distance fields
            if 'hard_stop_2atr' in df_pos.columns and 'trail_stop_3atr' in df_pos.columns:
                missing_stops = open_pos[open_pos['hard_stop_2atr'].isna() | open_pos['trail_stop_3atr'].isna()]
                if not missing_stops.empty:
                    add_check(results, "Consist_Pos_Stops", "FAIL", "HIGH", f"Missing stop values in open positions.")
                else:
                    add_check(results, "Consist_Pos_Stops", "PASS", "LOW", "Stop fields populated.")

    if "shadow_hist" in data_cache:
        df_hist = data_cache["shadow_hist"]
        if not df_hist.empty and 'exit_date' in df_hist.columns and 'exit_reason' in df_hist.columns:
            missing_exits = df_hist[df_hist['exit_date'].isna() | df_hist['exit_reason'].isna()]
            if not missing_exits.empty:
                add_check(results, "Consist_Hist_Exits", "FAIL", "HIGH", "Missing exit date or reason in history.")
            else:
                add_check(results, "Consist_Hist_Exits", "PASS", "LOW", "History exit fields populated.")

    # D. Data Sanity Checks
    def check_bound(df, col, op_str, val, check_name):
        if df is not None and not df.empty and col in df.columns:
            if op_str == ">":
                errs = df[df[col] <= val]
            elif op_str == ">=":
                errs = df[df[col] < val]
            if not errs.empty:
                add_check(results, check_name, "FAIL", "HIGH", f"{len(errs)} rows violate {col} {op_str} {val}")
            else:
                add_check(results, check_name, "PASS", "LOW", f"All {col} {op_str} {val}")

    def check_numeric_min(df, col, minimum, check_name, allow_missing=False):
        if df is None or df.empty or col not in df.columns:
            return
        raw = df[col]
        numeric = pd.to_numeric(raw, errors="coerce")
        invalid_numeric = raw.notna() & numeric.isna()
        missing = raw.isna()
        below_min = numeric < minimum
        if invalid_numeric.any():
            add_check(results, check_name, "FAIL", "HIGH", f"{int(invalid_numeric.sum())} rows have non-numeric {col}")
        elif missing.any() and not allow_missing:
            add_check(results, check_name, "FAIL", "HIGH", f"{int(missing.sum())} rows have missing {col}")
        elif below_min.any():
            add_check(results, check_name, "FAIL", "HIGH", f"{int(below_min.sum())} rows violate {col} >= {minimum}")
        else:
            detail = f"All available {col} >= {minimum}" if allow_missing else f"All {col} >= {minimum}"
            add_check(results, check_name, "PASS", "LOW", detail)

    def check_numeric_between(df, col, minimum, maximum, check_name, allow_missing=False):
        if df is None or df.empty or col not in df.columns:
            return
        raw = df[col]
        numeric = pd.to_numeric(raw, errors="coerce")
        invalid_numeric = raw.notna() & numeric.isna()
        missing = raw.isna()
        out_of_range = (numeric < minimum) | (numeric > maximum)
        if invalid_numeric.any():
            add_check(results, check_name, "FAIL", "HIGH", f"{int(invalid_numeric.sum())} rows have non-numeric {col}")
        elif missing.any() and not allow_missing:
            add_check(results, check_name, "FAIL", "HIGH", f"{int(missing.sum())} rows have missing {col}")
        elif out_of_range.any():
            add_check(results, check_name, "FAIL", "HIGH", f"{int(out_of_range.sum())} rows violate {minimum} <= {col} <= {maximum}")
        else:
            detail = f"All available {col} within {minimum}-{maximum}" if allow_missing else f"All {col} within {minimum}-{maximum}"
            add_check(results, check_name, "PASS", "LOW", detail)

    if "shadow_today" in data_cache:
        df = data_cache["shadow_today"]
        check_bound(df, "close", ">", 0, "Sanity_Close_GT_0")
        check_bound(df, "atr14", ">", 0, "Sanity_ATR14_GT_0")
        check_bound(df, "volume_ratio", ">=", 0, "Sanity_VolRatio_GTE_0")
        check_bound(df, "sma50", ">", 0, "Sanity_SMA50_GT_0")
        check_bound(df, "sma200", ">", 0, "Sanity_SMA200_GT_0")
        
    if "fund_candidates_v2" in data_cache:
        df = data_cache["fund_candidates_v2"]
        if 'final_blended_score' in df.columns:
            errs = df[(df['final_blended_score'] < 0) | (df['final_blended_score'] > 100)]
            if not errs.empty:
                add_check(results, "Sanity_FundScore_Bounds", "FAIL", "HIGH", f"{len(errs)} rows have invalid fundamental score")
            else:
                add_check(results, "Sanity_FundScore_Bounds", "PASS", "LOW", "Fundamental scores in 0-100 range.")
                
    if "trade_plans" in data_cache:
        df = data_cache["trade_plans"]
        if 'action' in df.columns:
            valid_actions = {'WATCH', 'READY_IF_TRIGGERED', 'AVOID_HIGH_RISK', 'NO_ACTION'}
            invalid = set(df['action']) - valid_actions
            if invalid:
                add_check(results, "Sanity_Valid_Action", "FAIL", "HIGH", f"Invalid actions found: {invalid}")
            else:
                add_check(results, "Sanity_Valid_Action", "PASS", "LOW", "All actions valid.")
                
        if 'breakout_status' in df.columns:
            valid_status = {'CLEAN_BREAKOUT', 'NEAR_BREAKOUT', 'FAILED_INTRADAY_BREAKOUT', 'WATCH_ONLY'}
            invalid = set(df['breakout_status']) - valid_status
            if invalid:
                add_check(results, "Sanity_Valid_Status", "FAIL", "HIGH", f"Invalid statuses found: {invalid}")
            else:
                add_check(results, "Sanity_Valid_Status", "PASS", "LOW", "All statuses valid.")

    if "volatility_diagnostics" in data_cache:
        df = data_cache["volatility_diagnostics"]
        valid_vol_states = {
            'CALM_PULLBACK',
            'NORMAL_WEAKNESS',
            'VOLATILE_SELL_OFF',
            'UNSTABLE_CRASH',
            'VOLATILITY_COOLDOWN',
            'INSUFFICIENT_DATA'
        }
        if 'volatility_state' in df.columns:
            states = set(df['volatility_state'].dropna().astype(str))
            invalid = states - valid_vol_states
            if invalid:
                add_check(results, "Sanity_Volatility_State", "FAIL", "HIGH", f"Invalid volatility states found: {invalid}")
            else:
                add_check(results, "Sanity_Volatility_State", "PASS", "LOW", "All volatility states valid.")

        check_numeric_min(df, "realized_vol20", 0, "Sanity_RealizedVol20_GTE_0")
        check_numeric_min(df, "realized_vol60", 0, "Sanity_RealizedVol60_GTE_0")
        check_numeric_min(df, "vol20_vol60_ratio", 0, "Sanity_VolRatio20_60_GTE_0")
        check_numeric_min(df, "vol_acceleration", 0, "Sanity_VolAcceleration_GTE_0")
        check_numeric_between(
            df,
            "atr_percentile_252d",
            0,
            100,
            "Sanity_ATRPercentile252D_Bounds",
            allow_missing=True,
        )

    if "valuation_snapshot" in data_cache:
        df = data_cache["valuation_snapshot"]
        valid_val_states = {
            'UNDERVALUED_OR_REASONABLE',
            'FAIRLY_PRICED',
            'GROWTH_EXPECTATION_HIGH',
            'GROWTH_EXPECTATION_EXTREME',
            'DATA_INSUFFICIENT',
            'NOT_APPLICABLE_FINANCIALS'
        }
        if 'valuation_classification' in df.columns:
            states = set(df['valuation_classification'].dropna().astype(str))
            invalid = states - valid_val_states
            if invalid:
                add_check(results, "Sanity_Valuation_Class", "FAIL", "HIGH", f"Invalid valuation classifications found: {invalid}")
            else:
                add_check(results, "Sanity_Valuation_Class", "PASS", "LOW", "All valuation classifications valid.")

        check_numeric_between(df, "valuation_risk_score", 0, 100, "Sanity_Valuation_Risk_Score_Bounds", allow_missing=True)
        check_numeric_between(df, "implied_growth_base", -50, 100, "Sanity_Valuation_Implied_Growth_Bounds", allow_missing=True)

    if "guard_snapshot" in data_cache:
        df = data_cache["guard_snapshot"]
        valid_guard_states = {
            'DATA_OK',
            'DATA_WARNING',
            'CORPORATE_ACTION_RECENT',
            'ADJUSTMENT_UNVERIFIED',
            'BAD_OHLC',
            'MANUAL_REVIEW_REQUIRED',
            'BLOCK_NEW_ENTRIES'
        }
        if 'guard_state' in df.columns:
            states = set(df['guard_state'].dropna().astype(str))
            invalid = states - valid_guard_states
            if invalid:
                add_check(results, "Sanity_Guard_State", "FAIL", "HIGH", f"Invalid guard states found: {invalid}")
            else:
                add_check(results, "Sanity_Guard_State", "PASS", "LOW", "All guard states valid.")

        valid_rec_actions = {
            'ALLOW',
            'WATCH',
            'BLOCK_NEW_ENTRIES',
            'MANUAL_REVIEW',
            'DATA_INSUFFICIENT'
        }
        if 'recommended_action' in df.columns:
            actions = set(df['recommended_action'].dropna().astype(str))
            invalid = actions - valid_rec_actions
            if invalid:
                add_check(results, "Sanity_Guard_RecAction", "FAIL", "HIGH", f"Invalid recommended actions found: {invalid}")
            else:
                add_check(results, "Sanity_Guard_RecAction", "PASS", "LOW", "All recommended actions valid.")
                
        check_numeric_min(df, "latest_close", 0.0001, "Sanity_Guard_Latest_Close_GT_0", allow_missing=True)
        
        if 'recommended_action' in df.columns and 'guard_state' in df.columns:
            blocks = df[df['recommended_action'] == 'BLOCK_NEW_ENTRIES']
            if not blocks.empty:
                add_check(results, "Guard_Blocks_Detected", "WARN", "HIGH", f"{len(blocks)} symbols blocked for new entries.")
            else:
                add_check(results, "Guard_Blocks_Detected", "PASS", "LOW", "No symbols blocked.")
                
            bad_ohlc = df[df['guard_state'] == 'BAD_OHLC']
            if not bad_ohlc.empty:
                add_check(results, "Guard_Bad_OHLC", "FAIL", "HIGH", f"{len(bad_ohlc)} symbols have BAD_OHLC state.")
            else:
                add_check(results, "Guard_Bad_OHLC", "PASS", "LOW", "No BAD_OHLC symbols.")
                
            adj_unv = df[df['guard_state'] == 'ADJUSTMENT_UNVERIFIED']
            if not adj_unv.empty:
                add_check(results, "Guard_Adj_Unverified", "WARN", "MEDIUM", f"{len(adj_unv)} symbols have ADJUSTMENT_UNVERIFIED state.")
            else:
                add_check(results, "Guard_Adj_Unverified", "PASS", "LOW", "No ADJUSTMENT_UNVERIFIED symbols.")

    # E. Skipped Symbol Monitoring
    skip_records = []
    for sf in skipped_files:
        if os.path.exists(sf):
            try:
                df_skip = pd.read_csv(sf)
                if not df_skip.empty and 'ticker' in df_skip.columns and 'reason' in df_skip.columns:
                    for _, row in df_skip.iterrows():
                        skip_records.append({
                            'ticker': row['ticker'],
                            'source': sf.split(os.sep)[1] if len(sf.split(os.sep)) > 1 else sf,
                            'reason': row['reason']
                        })
            except Exception:
                pass
                
    df_skipped = pd.DataFrame(skip_records)
    repeated_skips = []
    if not df_skipped.empty:
        counts = df_skipped['ticker'].value_counts()
        repeated = counts[counts > 1].index.tolist()
        df_skipped['repeated'] = df_skipped['ticker'].apply(lambda x: 'Yes' if x in repeated else 'No')
        repeated_skips = df_skipped[df_skipped['repeated'] == 'Yes'].to_dict('records')
    
    # Save outputs
    df_results = pd.DataFrame(results)
    checks_csv = os.path.join(out_dir, "data_quality_checks.csv")
    df_results.to_csv(checks_csv, index=False)
    
    pass_cnt = len(df_results[df_results['status'] == 'PASS'])
    warn_cnt = len(df_results[df_results['status'] == 'WARN'])
    fail_cnt = len(df_results[df_results['status'] == 'FAIL'])
    
    summary_data = [{
        'date': today_str,
        'total_checks': len(results),
        'pass_count': pass_cnt,
        'warn_count': warn_cnt,
        'fail_count': fail_cnt
    }]
    summary_csv = os.path.join(out_dir, "data_quality_summary.csv")
    pd.DataFrame(summary_data).to_csv(summary_csv, index=False)
    
    # Generate MD Report
    md = f"# Data Quality Report\n**Generated on:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
    md += "> [!WARNING]\n> **RESEARCH ONLY:** This agent monitors data integrity for the shadow research pipeline.\n\n"
    
    md += "## Executive Summary\n"
    md += f"- **PASS:** {pass_cnt}\n"
    md += f"- **WARN:** {warn_cnt}\n"
    md += f"- **FAIL:** {fail_cnt}\n\n"
    
    md += "## Issues Detected\n"
    issues = df_results[df_results['status'] != 'PASS']
    if issues.empty:
        md += "_No issues detected. Data is pristine._\n\n"
    else:
        for sev in ["HIGH", "MEDIUM", "LOW"]:
            sev_issues = issues[issues['severity'] == sev]
            if not sev_issues.empty:
                md += f"### {sev} Severity\n"
                for _, r in sev_issues.iterrows():
                    md += f"- **{r['check_name']}** ({r['status']}): {r['details']}\n"
                md += "\n"
                
    md += "## Skipped Symbol Summary\n"
    if df_skipped.empty:
        md += "_No symbols skipped across data sources._\n\n"
    else:
        md += f"- Total unique symbols skipped: {df_skipped['ticker'].nunique()}\n"
        md += f"- Symbols skipped across multiple sources: {len(repeated)}\n\n"
        if len(repeated) > 0:
            md += "### Repeatedly Skipped Symbols\n"
            rep_table = df_skipped[df_skipped['repeated'] == 'Yes'].sort_values('ticker')
            md += rep_table[['ticker', 'source', 'reason']].to_markdown(index=False)
            md += "\n\n"
            
    md += "## Recommended Fixes\n"
    if fail_cnt > 0:
        md += "- **Resolve FAILs immediately:** Check file generation scripts to ensure complete and correct data artifacts before allowing AI Review Agents to consume them.\n"
    if warn_cnt > 0:
        md += "- **Monitor WARNs:** Missing historical or supplementary files may not block the daily pipeline but can degrade research.\n"
    if fail_cnt == 0 and warn_cnt == 0:
        md += "- _None. Pipeline operates optimally._\n"
        
    report_md = os.path.join(out_dir, "data_quality_report.md")
    with open(report_md, "w", encoding="utf-8") as f:
        f.write(md)
        
    print(f"\n✅ Data Quality Checks Complete")
    print(f"Total: {len(results)} | PASS: {pass_cnt} | WARN: {warn_cnt} | FAIL: {fail_cnt}")
    print(f"Reports saved to {out_dir}/")

if __name__ == "__main__":
    run_data_quality_agent()
