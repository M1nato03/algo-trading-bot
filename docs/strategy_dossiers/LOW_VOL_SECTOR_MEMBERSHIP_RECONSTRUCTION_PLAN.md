# Low-Vol Sector Membership Reconstruction Plan

## Executive Verdict

Reconstruction decision: **PARTIAL_REBUILD_POSSIBLE**.
Local dated PIT sector data exists: **False**.
Detected source counts: dated PIT sector=0, partial dated universe/outputs=25, static current sector map=2.

Low-Vol should remain `WATCH_WITH_PIT_SECTOR_WARNINGS`. Do not rebuild selections or rerun v0.8 with changed Low-Vol baskets until true dated sector membership data is acquired and approved.

## Discovered Data Sources

| file_path | file_type | exists | rows | min_date | max_date | detected_columns | candidate_classification | evidence_quality | useful_for_low_vol | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| approved_universe.json | json | True | 78 |  |  | 0 | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| archive\build_universe_metadata.py | py | True |  |  |  |  | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| archive\filtered_nifty_news.csv | csv | True | 223 | 2026-04-28 | 2026-04-28 | Date,Ticker,Headline | PARTIAL_DATED_UNIVERSE_ONLY | MEDIUM | True | Dated universe/symbol evidence, but no sector classification history. |
| archive\nifty50_master_history.parquet | parquet | True | READ_ERROR |  |  |  | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| archive\raw_nifty500_cache.csv | csv | True | 660419 | 2020-01-01 | 2026-04-30 | Date,Ticker,Open,High,Low,Close,Volume | PARTIAL_DATED_UNIVERSE_ONLY | MEDIUM | True | Dated universe/symbol evidence, but no sector classification history. |
| archive\universe_metadata.json | json | True | 6 |  |  | 360ONE.NS,AADHARHFC.NS,AARTIIND.NS,ABCAPITAL.NS,ABDL.NS,ABFRL.NS,ABREL.NS,ACC.NS,ACMESOLAR.NS,ADANIENSOL.NS,ADANIENT.NS,ADANIGREEN.NS | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| config\research_universe_candidates.csv | csv | True | 8 |  |  | symbol,yf_symbol,company_name,decision_bucket,eligibility_stage,intended_use,strategy_context,source_batch,approved_for_production,approved_for_live,notes | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| docs\strategy_dossiers\LOW_VOL_PIT_SECTOR_MEMBERSHIP_AUDIT.md | md | True |  |  |  |  | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| docs\strategy_dossiers\LOW_VOL_SECTOR_MEMBERSHIP_RECONSTRUCTION_PLAN.md | md | True |  |  |  |  | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| docs\strategy_dossiers\LOW_VOL_SECTOR_ROTATION_CERTIFICATION_AUDIT.md | md | True |  |  |  |  | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| docs\strategy_dossiers\OLD_POOL_A_PIT_UNIVERSE_SURVIVORSHIP_AUDIT.md | md | True |  |  |  |  | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| docs\strategy_dossiers\POOL_B_CURRENT_UNIVERSE_GOVERNANCE_SCOPE.md | md | True |  |  |  |  | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| docs\universe_reviews\BATCH_1_UNIVERSE_REVIEW_DECISIONS.md | md | True |  |  |  |  | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| docs\universe_reviews\RESEARCH_UNIVERSE_CANDIDATE_POLICY.md | md | True |  |  |  |  | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| download_nifty500_cache.py | py | True |  |  |  |  | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| dynamic_universe.py | py | True |  |  |  |  | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| extended_data_cache\sector_strength.parquet | parquet | True | READ_ERROR |  |  |  | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| filtered_universe.json | json | True | 16 |  |  | 0 | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| logs\universe_coverage_audit.log | log | True |  |  |  |  | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| logs\universe_promotion_review_sheet.log | log | True |  |  |  |  | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| logs\universe_shortlist_builder.log | log | True |  |  |  |  | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| pending_universe.json | json | True | 1 |  |  | 0 | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| POOL_B_SECTOR_ACTIVATION_DESIGN.md | md | True |  |  |  |  | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\data_integrity\old_pool_a_pit_universe_summary.csv | csv | True | 1 | 2017-01-02 | 2017-01-02 | oos_rows,oos_min_date,oos_max_date,oos_unique_tickers,oos_has_fold_columns,oos_has_train_test_columns,universe_source_verdict,universe_source_evidence,approved_universe_symbols,old_pool_a_traded_symbols,traded_symbols_missing_from_current_approved,oos_symbols_missing_from_current_approved | PARTIAL_DATED_UNIVERSE_ONLY | MEDIUM | True | Dated universe/symbol evidence, but no sector classification history. |
| reports\data_integrity\old_pool_a_pit_universe_survivorship_report.md | md | True |  |  |  |  | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| reports\data_integrity\old_pool_a_universe_source_inventory.csv | csv | True | 12 |  |  | source_file,exists,size_bytes,source_type,contains_approved_universe_ref,contains_oos_signal_ref,contains_master_history_ref,contains_legacy_retention_note,read_status | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| reports\full_system_replay\nifty_benchmark_cache.csv | csv | True | 4584 | 2007-09-17 | 2026-05-27 | Date,Close | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\fundamental_scorecard\fundamental_scorecard_v2.csv | csv | True | 168 |  |  | ticker,company_name,trailingPE,forwardPE,priceToBook,enterpriseToRevenue,marketCap,profitMargins,grossMargins,operatingMargins,ebitdaMargins,revenueGrowth | STATIC_CURRENT_SECTOR_MAP | MEDIUM | True | Static/current sector metadata. Useful as a fallback map, not PIT membership proof. |
| reports\fundamental_scorecard\sector_metric_summary.csv | csv | True | 11 |  |  | sector,peer_count,median_PE,pe_90th_pct,median_profit_marg,median_rev_growth,median_debt_cash | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\hmm_regime\hmm_2023_misclassification_audit.csv | csv | True | 6 | 2023-01-02 | 2023-07-03 | model_variant,period,start_date,end_date,nifty_return_pct,old_pool_a_return_pct,hmm_overlay_return_pct,dominant_hmm_state,bull_classification_rate_pct,missed_bull_days,days | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\pool_b_certification\pool_b_current_universe_governance_report.md | md | True |  |  |  |  | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| reports\pool_b_certification\pool_b_current_universe_scope_summary.csv | csv | True | 1 | 2026-05-29 | 2026-05-29 | subject,canonical_variant,latest_date,return_pct,max_drawdown_pct,freshness_gate,freshness_status,corporate_action_materiality,failed_mappings_status,universe_scope,pit_evidence,survivorship_blocker | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| reports\pool_b_certification\pool_b_freshness_static_classification.csv | csv | True | 10 | 2026-05-29 | 2026-05-29 | file_path,exists,row_count,max_date,modified_time,current_pool_b_freshness_gate,current_stale_file_count,static_classification,stale_warning_decision,reason | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\pool_b_certification\pool_b_universe_source_inventory.csv | csv | True | 12 |  |  | source_key,file_path,exists,mentions_approved_universe,mentions_raw_cache,mentions_pit_or_point_in_time,role | SYMBOL_METADATA_ONLY | LOW | True | Universe/metadata support file; not enough for dated sector membership. |
| reports\sector_activation\sector_activation_summary.csv | csv | True | 11 |  |  | sector,stock_count,pct_above_SMA50,pct_above_SMA200,pct_SMA50_above_SMA200,pct_RSI_below_35,median_RSI14,median_20D_return,median_60D_return,median_distance_from_SMA200_pct,median_drawdown_from_52W_high_pct,fundamentally_ok_count | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_activation\sector_breadth_report.md | md | True |  |  |  |  | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_activation\sector_breadth_snapshot.csv | csv | True | 168 |  |  | ticker,sector,industry,close,SMA50,SMA200,RSI14,ret_20D,ret_60D,distance_from_SMA50_pct,distance_from_SMA200_pct,High52W | SYMBOL_METADATA_ONLY | LOW | True | Symbol metadata has sector/industry labels but no dated membership. |
| reports\sector_rotation\sector_rotation_backtest.csv | csv | True | 65 | 2021-01-01 | 2026-04-30 | date,BASELINE_SECTOR_ROTATION,NIFTY_BUY_HOLD,LOW_VOL_SECTOR_FILTER,DEFENSIVE_BREADTH_FILTER,PERSISTENT_RS_FILTER,BROAD_MARKET_DEFENSIVE_MODE | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_rotation\sector_rotation_curve_report.md | md | True |  |  |  |  | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_rotation\sector_rotation_curve_summary.csv | csv | True | 6 | 2021-01-01 | 2021-01-01 | variant,rows,start_date,end_date,total_return_pct,cagr_pct,max_drawdown_pct,return_2022_pct,curve_valid | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_rotation\sector_rotation_equity_curve.csv | csv | True | 65 | 2021-01-01 | 2026-04-30 | date,BASELINE_SECTOR_ROTATION,NIFTY_BUY_HOLD,LOW_VOL_SECTOR_FILTER,DEFENSIVE_BREADTH_FILTER,PERSISTENT_RS_FILTER,BROAD_MARKET_DEFENSIVE_MODE | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_rotation\sector_rotation_failure_diagnostics.csv | csv | True | 108 | 2021-12-31 | 2022-11-30 | score_date,sector,symbol,relative_strength_score,sector_return_20d,sector_return_60d,sector_return_120d,pct_above_sma50,pct_above_sma200,median_volatility_20d,trade_return_pct,is_profitable | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_rotation\sector_rotation_failure_report.md | md | True |  |  |  |  | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_rotation\sector_rotation_monthly_returns.csv | csv | True | 65 | 2021-01-01 | 2026-04-30 | date,BASELINE_SECTOR_ROTATION,NIFTY_BUY_HOLD,LOW_VOL_SECTOR_FILTER,DEFENSIVE_BREADTH_FILTER,PERSISTENT_RS_FILTER,BROAD_MARKET_DEFENSIVE_MODE | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_rotation\sector_rotation_report.md | md | True |  |  |  |  | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_rotation\sector_rotation_scores.csv | csv | True | 737 | 2020-10-30 | 2026-04-30 | score_date,sector,sector_return_20d,sector_return_60d,sector_return_120d,pct_above_sma50,pct_above_sma200,median_dist_sma50,median_dist_sma200,median_rsi14,median_volatility_20d,drawdown_from_sector_52w_high | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_rotation\sector_rotation_trades.csv | csv | True | 2679 | 2021-01-01 | 2026-04-01 | entry_date,exit_date,yf_symbol,ticker,sector,entry_close,exit_close,gross_return_pct,net_return_pct,score_date,stock_selection_score,grade | PARTIAL_DATED_UNIVERSE_ONLY | MEDIUM | True | Dated Low-Vol selected symbols/sectors exist as outputs, but they do not prove source sector membership was PIT. |
| reports\sector_rotation\sector_rotation_variant_sweep.csv | csv | True | 5 | 2021-01-01 | 2021-01-01 | variant,rows,start_date,end_date,total_return_pct,cagr_pct,max_drawdown_pct,return_2022_pct,curve_valid,excess_return_vs_nifty_pct | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_rotation\sector_rotation_yearly_returns.csv | csv | True | 6 |  |  | year,BASELINE_SECTOR_ROTATION,NIFTY_BUY_HOLD,LOW_VOL_SECTOR_FILTER,DEFENSIVE_BREADTH_FILTER,PERSISTENT_RS_FILTER,BROAD_MARKET_DEFENSIVE_MODE | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |
| reports\sector_rotation\skipped_symbols.csv | csv | True | 4 |  |  | symbol,reason | UNKNOWN | LOW | False | Possibly related by filename, but table structure does not prove PIT sector membership. |

## Data Gaps

| data_gap | status | evidence | promotion_impact |
| --- | --- | --- | --- |
| dated_symbol_to_sector_membership | MISSING | dated_pit_sector_sources_found=0 | Required to clear PIT sector blocker. |
| rebalance_date_constituent_list | PARTIAL | partial_dated_low_vol_outputs_found=25 | Low-Vol selected symbols are dated outputs, but source membership is not proven. |
| sector_classification_history | MISSING | No linked sector classification history found for every rebalance date. | Required for promotion-path rebuild. |
| symbol_lifecycle_delisting_information | MISSING | No local lifecycle/delisting map is linked to Low-Vol selected constituents. | Required to reduce survivorship/data-bias risk. |
| corporate_action_consistency | PARTIAL | Prior Low-Vol audit keeps corporate-action/data guard as WATCH_BLOCKER. | Needs symbol-level guard before promotion. |
| sector_index_membership_history | MISSING | No sector index constituent history is linked to Low-Vol sector definitions. | Useful if sector baskets depend on index membership. |
| static_current_sector_map_available | AVAILABLE | static_current_sector_maps_found=2 | Useful for research-only hybrid sensitivity, not enough for promotion. |

## Reconstruction Options

| option_id | option | local_evidence_status | effort | expected_bias_reduction | implementation_risk | enough_for_promotion_path | enough_for_research_only_improvement | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | Local PIT reconstruction from existing dated snapshots | NOT_READY | LOW_TO_ASSESS_HIGH_TO_COMPLETE | HIGH if true dated sector snapshots exist; currently unproven. | HIGH | False | False | dated_pit_sector_sources_found=0 |
| B | Hybrid reconstruction using current sector map + dated universe snapshots | PARTIAL_POSSIBLE | MEDIUM | MEDIUM for universe bias; LOW for sector classification bias. | MEDIUM | False | True | Can produce sensitivity labels, not PIT sector proof. |
| C | Manual sector membership archive | BUILD_REQUIRED | HIGH | HIGH if dates and sources are recorded. | MEDIUM | True | True | Requires human-curated dated membership with audit trail. |
| D | External data vendor / NSE/BSE/index provider | RECOMMENDED_IF_LOCAL_PIT_ABSENT | MEDIUM_TO_HIGH | HIGH | LOW_TO_MEDIUM | True | True | Best route if local dated sector membership is unavailable. |
| E | Keep Low-Vol research-only permanently | ALWAYS_AVAILABLE | LOW | NONE | LOW | False | False | Accepts Low-Vol as research baseline satellite only. |

## Recommended Rebuild Plan

| priority | task | purpose | status |
| --- | --- | --- | --- |
| P0 | Do not rebuild promotion selections yet | Local evidence is partial: dated Low-Vol outputs exist, but PIT sector source is absent. | blocked_for_promotion |
| P0 | Build hybrid sensitivity design | Use dated selected constituents/current sector map only as research sensitivity, labeled non-PIT. | optional_research_only |
| P0 | Source historical sector membership data | Find vendor/index/NSE/BSE or curated dated sector classifications. | required |
| P1 | Create low_vol_sector_membership_rebuild.py after source approval | Only after true dated sector membership evidence is acquired. | waiting_on_data |

## Recommended Path

Use local files only for research-only sensitivity unless a true `DATED_PIT_SECTOR_SOURCE` is found. For promotion-path work, source historical sector membership from an external data vendor, index provider archive, NSE/BSE data, or a manually curated dated archive with source notes.

## Exact Next Task

Source historical symbol-to-sector membership data for 2020-12-31 through 2026-04-30 and define a sector taxonomy compatibility map before creating `research/low_vol_sector_membership_rebuild.py`.

## No-Production-Mutation Disclaimer

No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no `paper_trades.json`, `master_regime.json`, Pool A/Pool B/Low-Vol live execution logic, or `approved_universe.json` was modified.
