# Old Pool A Survivorship/PIT Stress Audit

Audit/report only. No live trading, broker/execution calls, production JSON mutation, `paper_trades.json`, `master_regime.json`, Pool A/Pool B execution edits, or `approved_universe.json` edits were performed.

## Executive Verdict
- Updated Old Pool A benchmark recommendation: **PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS**
- PIT evidence verdict: **PARTIAL_EVIDENCE_FOUND**
- Survivorship blocker status: **WATCH_BLOCKER**
- Research-only / not promotable: **True**

Old Pool A remains useful as a provisional benchmark, but stress resilience does not clear PIT/survivorship blockers.

## Universe Source
`archive/build_master_dataset.py -> archive/nifty50_master_history.parquet -> archive/walk_forward_oos_signals.parquet -> archive/walk_forward_portfolio_sim.py`.

The parent master history is static-approved-universe filtered, so this stress audit quantifies fragility; it does not cleanse the data.

## PIT Evidence Found Or Not
| file_path | exists | evidence_type | pit_evidence_verdict | note |
| --- | --- | --- | --- | --- |
| approved_universe.json | True | CURRENT_UNIVERSE_FILE | NO_PIT_EVIDENCE_FOUND | Current universe file is not PIT evidence. |
| archive\build_universe_metadata.py | True | STATIC_OR_METADATA_HISTORY | PARTIAL_EVIDENCE_FOUND | Useful metadata/history, not date-by-date constituent membership proof. |
| archive\filtered_nifty_news.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| archive\nifty50_master_history.parquet | True | STATIC_OR_METADATA_HISTORY | PARTIAL_EVIDENCE_FOUND | Useful metadata/history, not date-by-date constituent membership proof. |
| archive\raw_nifty500_cache.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| archive\universe_metadata.json | True | STATIC_OR_METADATA_HISTORY | PARTIAL_EVIDENCE_FOUND | Useful metadata/history, not date-by-date constituent membership proof. |
| archive\walk_forward_oos_signals.parquet | True | ARCHIVED_DATED_SIGNAL_FILE | PARTIAL_EVIDENCE_FOUND | Dated signal rows exist, but parent master history is static approved-universe filtered. |
| config\research_universe_candidates.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| data_cache\ABCAPITAL.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| data_cache\CAPLIPOINT.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| data_cache\KPITTECH.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| docs\strategy_dossiers\OLD_POOL_A_PIT_UNIVERSE_SURVIVORSHIP_AUDIT.md | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| docs\strategy_dossiers\OLD_WALK_FORWARD_EDGE_AUDIT.md | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| docs\strategy_dossiers\POOL_A_CHAMPION_PRESERVATION_PLAN.md | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| docs\strategy_dossiers\POOL_B_CURRENT_UNIVERSE_GOVERNANCE_SCOPE.md | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| docs\strategy_dossiers\POOL_B_PIT_SURVIVORSHIP_DATA_GUARD_AUDIT.md | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| docs\strategy_dossiers\POOL_B_SURVIVORSHIP_PIT_STRESS_AUDIT.md | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| docs\universe_reviews\BATCH_1_UNIVERSE_REVIEW_DECISIONS.md | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| docs\universe_reviews\RESEARCH_UNIVERSE_CANDIDATE_POLICY.md | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| download_nifty500_cache.py | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| dynamic_universe.py | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| extended_data_cache\ABCAPITAL.parquet | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| extended_data_cache\KPITTECH.parquet | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| filtered_universe.json | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| logs\universe_coverage_audit.log | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| logs\universe_promotion_review_sheet.log | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| logs\universe_shortlist_builder.log | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| pending_universe.json | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\breakout_robustness_experiments\skipped_symbols.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\breakout_shadow_tracking\skipped_symbols.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\data_integrity\dividend_corporate_action_symbol_audit.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\data_integrity\old_pool_a_missing_delisted_symbol_audit.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\data_integrity\old_pool_a_pit_evidence_scorecard.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| reports\data_integrity\old_pool_a_pit_universe_summary.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\data_integrity\old_pool_a_pit_universe_survivorship_report.md | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\data_integrity\old_pool_a_survivorship_symbol_audit.csv | True | FORENSIC_AUDIT | PARTIAL_EVIDENCE_FOUND | Forensic audit exists and classifies PIT as unsafe, not cleared. |
| reports\data_integrity\old_pool_a_survivorship_symbol_audit.json | True | FORENSIC_AUDIT | PARTIAL_EVIDENCE_FOUND | Forensic audit exists and classifies PIT as unsafe, not cleared. |
| reports\data_integrity\old_pool_a_survivorship_symbol_audit.md | True | FORENSIC_AUDIT | PARTIAL_EVIDENCE_FOUND | Forensic audit exists and classifies PIT as unsafe, not cleared. |
| reports\data_integrity\old_pool_a_traded_symbol_corporate_action_audit.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\data_integrity\old_pool_a_traded_symbol_survivorship_audit.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\data_integrity\old_pool_a_universe_source_inventory.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\data_integrity\symbol_manual_review_queue.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\full_system_replay\nifty_benchmark_cache.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| reports\fundamental_scorecard\skipped_symbols.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\market_regime\skipped_symbols.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\multifactor_momentum_experiments\skipped_symbols.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_corporate_action_flagged_symbols.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_corporate_action_symbol_audit.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_current_universe_governance_report.md | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_current_universe_scope_summary.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_failed_symbol_mapping_review.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_next_pit_reconstruction_plan.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| reports\pool_b_certification\pool_b_pit_evidence_feasibility.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| reports\pool_b_certification\pool_b_pit_survivorship_data_guard_report.md | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_pit_survivorship_summary.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_random_symbol_removal_stress.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_survivorship_pit_blocker_update.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_survivorship_pit_stress_report.md | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_survivorship_pit_stress_summary.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_survivorship_warning_labels.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_symbol_contribution_audit.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_traded_symbol_survivorship_audit.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\pool_b_certification\pool_b_universe_source_inventory.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\price_action_experiments\skipped_symbols.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\sector_rotation\skipped_symbols.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\supertrend_experiments\skipped_symbols.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\universe_audit\excluded_symbols.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\universe_audit\manual_chart_review_batch_1.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| reports\universe_audit\manual_chart_review_batch_1_report.md | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| reports\universe_audit\manual_review_batch_1.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| reports\universe_audit\manual_review_batch_1_final_decisions.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| reports\universe_audit\manual_review_batch_1_final_decisions_report.md | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| reports\universe_audit\manual_review_batch_1_report.md | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| reports\universe_audit\sector_theme_coverage.csv | True | MISSING | NO_PIT_EVIDENCE_FOUND |  |
| reports\universe_audit\universe_candidates_to_review.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\universe_audit\universe_coverage_report.md | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\universe_audit\universe_coverage_snapshot.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\universe_audit\universe_promotion_review_sheet.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\universe_audit\universe_promotion_review_sheet_report.md | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |
| reports\universe_audit\universe_theme_shortlist.csv | True | SUPPORTING_FILE | PARTIAL_EVIDENCE_FOUND | Supporting file found, but not proof of complete historical membership. |

## Symbol Concentration Findings
| symbol | trade_count | total_contribution | contribution_method | contribution_to_initial_capital_pct | avg_return_pct | win_rate_pct | best_trade_pct | worst_trade_pct | survivor_current_universe_status | delisted_symbol_change_evidence_status | delisted_symbol_change_issue_type | risk_label |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| COALINDIA | 22 | 300066.07 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 30.0066 | 2.1883 | 59.09 | 10.1825 | -7.6726 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| ADANIPORTS | 31 | 247376.55 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 24.7377 | 2.5205 | 58.06 | 12.5562 | -5.5707 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| SUZLON | 40 | 212763.67 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 21.2764 | 1.2168 | 50.0 | 15.0029 | -12.0622 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| RELIANCE | 36 | 172009.83 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 17.201 | 1.3931 | 52.78 | 17.063 | -8.7465 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| LT | 34 | 150425.12 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 15.0425 | 1.1834 | 58.82 | 7.2675 | -5.6454 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| GRASIM | 9 | 129532.41 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 12.9532 | 4.9616 | 88.89 | 14.8587 | -5.7846 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| POWERGRID | 18 | 127793.79 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 12.7794 | 1.6475 | 55.56 | 8.8001 | -4.544 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| TECHM | 29 | 122180.43 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 12.218 | 2.0688 | 58.62 | 9.0775 | -7.4678 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| TCS | 38 | 117166.18 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 11.7166 | 1.03 | 55.26 | 6.9423 | -5.0197 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| KOTAKBANK | 22 | 114702.27 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 11.4702 | 1.2319 | 59.09 | 5.5969 | -3.7519 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| MARUTI | 20 | 98968.76 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 9.8969 | 1.6724 | 55.0 | 17.9372 | -4.6587 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| BAJFINANCE | 18 | 90972.19 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 9.0972 | 0.5724 | 44.44 | 9.9253 | -6.1487 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| PIIND | 6 | 89160.02 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 8.916 | 3.7603 | 66.67 | 8.1796 | -5.7625 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| MCX | 9 | 88032.97 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 8.8033 | 1.6183 | 44.44 | 11.972 | -6.7431 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| TRENT | 9 | 81404.5 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 8.1405 | 2.1132 | 66.67 | 8.1004 | -4.4752 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| BSE | 15 | 77999.92 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 7.8 | 1.4298 | 53.33 | 12.9571 | -10.6957 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| TATASTEEL | 21 | 75249.67 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 7.525 | 1.797 | 52.38 | 14.4604 | -8.4527 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| NATIONALUM | 18 | 72678.91 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 7.2679 | 0.3979 | 44.44 | 13.0232 | -10.0373 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| LUPIN | 8 | 71287.1 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 7.1287 | 2.2109 | 62.5 | 6.7724 | -3.9745 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| HDFCBANK | 36 | 68258.23 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 6.8258 | 1.2384 | 61.11 | 4.9368 | -3.5847 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| ADANIENT | 24 | 67534.78 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 6.7535 | 3.0843 | 58.33 | 14.3188 | -7.4645 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| APOLLOHOSP | 7 | 65307.16 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 6.5307 | 1.5937 | 57.14 | 10.6557 | -4.7562 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| AIIL | 1 | 64546.64 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 6.4547 | 9.8145 | 100.0 | 9.8145 | 9.8145 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| INFY | 25 | 62471.52 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 6.2472 | 1.6834 | 60.0 | 7.7655 | -4.514 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| SUNPHARMA | 8 | 60216.2 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 6.0216 | 2.4838 | 87.5 | 4.596 | -3.2046 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| ETERNAL | 21 | 57595.5 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 5.7595 | 0.0894 | 47.62 | 15.2361 | -15.1084 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| MAZDOCK | 12 | 51017.83 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 5.1018 | 3.4667 | 58.33 | 22.3145 | -12.2415 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| HINDALCO | 8 | 49486.45 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 4.9486 | 0.4461 | 37.5 | 12.145 | -8.1811 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| WIPRO | 27 | 49089.12 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 4.9089 | 0.2218 | 48.15 | 7.8334 | -6.3575 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |
| SBIN | 11 | 44707.91 | EXACT_NET_PNL_FROM_TRADE_LEDGER | 4.4708 | 1.0138 | 54.55 | 14.479 | -11.8701 | CURRENT_APPROVED_UNIVERSE_MEMBER | NEEDS_CONFIRMATION | STATIC_CURRENT_UNIVERSE_MEMBERSHIP | SURVIVORSHIP_NEEDS_CONFIRMATION |

## Top-Winner Removal Stress
| removed_symbols | removed_symbol_count | approx_remaining_return_pct | return_degradation_pct_points | approx_cagr_pct | approx_max_drawdown_pct | beats_benchmark_return | beats_benchmark_cagr | meaningful_under_approximation | method | scenario | base_return_pct | benchmark_return_pct | benchmark_cagr_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| COALINDIA | 1 | 221.4 | 30.01 | 13.34 | -25.78 | True | True | True | APPROX_NO_REDEPLOYMENT_REMOVE_SYMBOL_NET_PNL_ON_EXIT_DATE | REMOVE_TOP_1 | 251.4 | 193.39 | 12.24 |
| COALINDIA,ADANIPORTS,SUZLON | 3 | 175.38 | 76.02 | 11.48 | -25.63 | False | False | True | APPROX_NO_REDEPLOYMENT_REMOVE_SYMBOL_NET_PNL_ON_EXIT_DATE | REMOVE_TOP_3 | 251.4 | 193.39 | 12.24 |
| COALINDIA,ADANIPORTS,SUZLON,RELIANCE,LT | 5 | 143.14 | 108.26 | 10.0 | -25.22 | False | False | True | APPROX_NO_REDEPLOYMENT_REMOVE_SYMBOL_NET_PNL_ON_EXIT_DATE | REMOVE_TOP_5 | 251.4 | 193.39 | 12.24 |
| COALINDIA,ADANIPORTS,SUZLON,RELIANCE,LT,GRASIM,POWERGRID,TECHM,TCS,KOTAKBANK | 10 | 82.0 | 169.4 | 6.63 | -34.14 | False | False | True | APPROX_NO_REDEPLOYMENT_REMOVE_SYMBOL_NET_PNL_ON_EXIT_DATE | REMOVE_TOP_10 | 251.4 | 193.39 | 12.24 |
| COALINDIA,ADANIPORTS,SUZLON,RELIANCE,LT,GRASIM,POWERGRID,TECHM,TCS,KOTAKBANK,MARUTI,BAJFINANCE,PIIND,MCX | 14 | 45.29 | 206.12 | 4.09 | -34.78 | False | False | True | APPROX_NO_REDEPLOYMENT_REMOVE_SYMBOL_NET_PNL_ON_EXIT_DATE | REMOVE_TOP_20_PCT | 251.4 | 193.39 | 12.24 |

## Random Symbol Removal Stress
| scenario | seed | iterations | symbols_removed_each_run | base_return_pct | median_remaining_return_pct | worst_remaining_return_pct | best_remaining_return_pct | median_degradation_pct_points | worst_degradation_pct_points | method |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RANDOM_REMOVE_5_PCT_SYMBOLS | 42 | 500 | 3 | 251.4 | 241.3 | 192.32 | 273.73 | 10.1 | 59.08 | APPROX_NO_REDEPLOYMENT_REMOVE_SYMBOL_NET_PNL_ON_EXIT_DATE |
| RANDOM_REMOVE_10_PCT_SYMBOLS | 42 | 500 | 7 | 251.4 | 225.8 | 166.97 | 267.8 | 25.6 | 84.44 | APPROX_NO_REDEPLOYMENT_REMOVE_SYMBOL_NET_PNL_ON_EXIT_DATE |
| RANDOM_REMOVE_20_PCT_SYMBOLS | 42 | 500 | 14 | 251.4 | 198.13 | 121.45 | 282.12 | 53.28 | 129.95 | APPROX_NO_REDEPLOYMENT_REMOVE_SYMBOL_NET_PNL_ON_EXIT_DATE |
| RANDOM_REMOVE_30_PCT_SYMBOLS | 42 | 500 | 21 | 251.4 | 178.24 | 99.06 | 253.18 | 73.16 | 152.34 | APPROX_NO_REDEPLOYMENT_REMOVE_SYMBOL_NET_PNL_ON_EXIT_DATE |

## Return Haircut Stress
| haircut_pct | base_return_pct | haircut_remaining_return_pct | base_cagr_pct | haircut_remaining_cagr_pct | base_max_drawdown_pct | benchmark_return_pct | benchmark_cagr_pct | benchmark_max_drawdown_pct | beats_nifty_return_after_haircut | beats_nifty_cagr_after_haircut | drawdown_advantage_survives | break_even_haircut_pct_vs_nifty_return | method |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | 251.4 | 226.26 | 14.43 | 13.52 | -25.62 | 193.39 | 12.24 | -38.44 | True | True | True | 23.08 | RETURN_ONLY_HAIRCUT |
| 20 | 251.4 | 201.12 | 14.43 | 12.55 | -25.62 | 193.39 | 12.24 | -38.44 | True | True | True | 23.08 | RETURN_ONLY_HAIRCUT |
| 30 | 251.4 | 175.98 | 14.43 | 11.5 | -25.62 | 193.39 | 12.24 | -38.44 | False | False | True | 23.08 | RETURN_ONLY_HAIRCUT |
| 40 | 251.4 | 150.84 | 14.43 | 10.37 | -25.62 | 193.39 | 12.24 | -38.44 | False | False | True | 23.08 | RETURN_ONLY_HAIRCUT |
| 50 | 251.4 | 125.7 | 14.43 | 9.12 | -25.62 | 193.39 | 12.24 | -38.44 | False | False | True | 23.08 | RETURN_ONLY_HAIRCUT |

## Updated Blocker Status
| blocker | status | evidence | promotion_impact |
| --- | --- | --- | --- |
| survivorship_current_universe_risk | WATCH_BLOCKER | remove_top10_return=82.00; random30_worst_return=99.06 | Stress resilience can support provisional benchmark use, not production promotion. |
| PIT_universe_evidence | WATCH_BLOCKER | pit_evidence=PARTIAL_EVIDENCE_FOUND; forensic verdict remains POINT_IN_TIME_UNSAFE. | Missing PIT evidence cannot become CLEARED. |
| symbol_change_delisted_representation | BLOCKING | No traded non-current/delisted representation or complete symbol lineage map was found. | Blocks production-grade promotion. |
| adjusted_ohlcv_corporate_action_assumption | WATCH_BLOCKER | Forensic audit found adjusted OHLCV/corporate-action proxy, not full cashflow/action replay. | Keep as research/provisional benchmark only. |
| close_fill_execution_realism | WATCH_BLOCKER | Old simulator uses same-day close entries/time exits and stop/target daily-bar touches. | Needs 3:20 PM/next-open execution realism report. |
| benchmark_comparison_validity | REDUCED_TO_WARN | NIFTY benchmark cache exists for comparison, but benchmark comparison does not cure universe bias. | Benchmark remains useful for provisional comparison. |

## Impact on Central Data-Integrity Checklist
- Previous Old Pool A central checklist status: `FAIL / RESEARCH_ONLY_NOT_PROMOTABLE`.
- New stress recommendation: `PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS`.
- Blocker change: concentration fragility is quantified, but PIT/current-universe/symbol-lineage blockers remain.
- Old Pool A remains `RESEARCH_ONLY_NOT_PROMOTABLE`: `True`.
- Exact remaining evidence needed: dated historical universe membership, delisted/renamed/merged symbol map, corporate-action/dividend proof, and close/near-close execution realism.

## Exact Next Task
Build or source date-by-date historical universe membership and symbol-change mapping evidence for Old Pool A, then rerun this stress audit and the central data-integrity checklist.

## No-Production-Mutation Disclaimer
No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no `paper_trades.json`, no `master_regime.json`, and no `approved_universe.json` was modified.
