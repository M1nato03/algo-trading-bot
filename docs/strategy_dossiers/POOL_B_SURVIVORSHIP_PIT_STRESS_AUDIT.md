# Pool B Survivorship and PIT Risk Stress Audit

## Executive Verdict

Updated Pool B recommendation: **WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS**.
PIT evidence verdict: **PARTIAL_EVIDENCE_FOUND**.
Survivorship blocker status: **WATCH_BLOCKER**.

Pool B remains WATCH. This audit does not promote Pool B to ACTIVE.

## PIT Evidence Found Or Not

| file_path | exists | evidence_type | pit_evidence_verdict | note |
| --- | --- | --- | --- | --- |
| approved_universe.json | True | CURRENT_UNIVERSE_FILE | NO_PIT_EVIDENCE_FOUND | Current universe file is not PIT evidence. |
| archive\build_universe_metadata.py | True | HISTORICAL_OR_METADATA_FILE | PARTIAL_EVIDENCE_FOUND | Historical metadata exists, but Pool B membership linkage is not proven. |
| archive\universe_metadata.json | True | HISTORICAL_OR_METADATA_FILE | PARTIAL_EVIDENCE_FOUND | Historical metadata exists, but Pool B membership linkage is not proven. |
| archive\walk_forward_oos_signals.parquet | True | ARCHIVED_SIGNAL_FILE | PARTIAL_EVIDENCE_FOUND | Archived signal file may prove signal history for another chain, but Pool B simulator still uses current approved_universe.json. |
| config\research_universe_candidates.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| docs\ops\PRE_EXECUTION_STALE_SIGNAL_VALIDATOR.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| docs\strategy_dossiers\OLD_POOL_A_PIT_UNIVERSE_SURVIVORSHIP_AUDIT.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| docs\strategy_dossiers\POOL_B_PIT_SURVIVORSHIP_DATA_GUARD_AUDIT.md | True | POOL_B_AUDIT_EVIDENCE | PARTIAL_EVIDENCE_FOUND | Pool B audit evidence exists, but prior verdict remains current-universe-derived. |
| docs\strategy_dossiers\POOL_B_SURVIVORSHIP_PIT_STRESS_AUDIT.md | True | POOL_B_AUDIT_EVIDENCE | PARTIAL_EVIDENCE_FOUND | Pool B audit evidence exists, but prior verdict remains current-universe-derived. |
| docs\universe_reviews\BATCH_1_UNIVERSE_REVIEW_DECISIONS.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| docs\universe_reviews\RESEARCH_UNIVERSE_CANDIDATE_POLICY.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| dynamic_universe.py | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| filtered_universe.json | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| logs\universe_coverage_audit.log | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| logs\universe_promotion_review_sheet.log | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| logs\universe_shortlist_builder.log | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| pending_universe.json | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| regime_signal.json | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\data_integrity\corporate_action_data_guard_snapshot.csv | True | HISTORICAL_OR_METADATA_FILE | PARTIAL_EVIDENCE_FOUND | Historical metadata exists, but Pool B membership linkage is not proven. |
| reports\data_integrity\old_pool_a_pit_universe_summary.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\data_integrity\old_pool_a_pit_universe_survivorship_report.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\data_integrity\old_pool_a_survivorship_symbol_audit.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\data_integrity\old_pool_a_survivorship_symbol_audit.json | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\data_integrity\old_pool_a_survivorship_symbol_audit.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\data_integrity\old_pool_a_traded_symbol_survivorship_audit.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\data_integrity\old_pool_a_universe_source_inventory.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\market_regime\market_breadth_snapshot.csv | True | HISTORICAL_OR_METADATA_FILE | PARTIAL_EVIDENCE_FOUND | Historical metadata exists, but Pool B membership linkage is not proven. |
| reports\pool_a_champion_adapter\old_pool_a_champion_signals.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\pool_b_certification\pool_b_pit_survivorship_data_guard_report.md | True | POOL_B_AUDIT_EVIDENCE | PARTIAL_EVIDENCE_FOUND | Pool B audit evidence exists, but prior verdict remains current-universe-derived. |
| reports\pool_b_certification\pool_b_pit_survivorship_summary.csv | True | POOL_B_AUDIT_EVIDENCE | PARTIAL_EVIDENCE_FOUND | Pool B audit evidence exists, but prior verdict remains current-universe-derived. |
| reports\pool_b_certification\pool_b_survivorship_pit_blocker_update.csv | True | POOL_B_AUDIT_EVIDENCE | PARTIAL_EVIDENCE_FOUND | Pool B audit evidence exists, but prior verdict remains current-universe-derived. |
| reports\pool_b_certification\pool_b_survivorship_pit_stress_report.md | True | POOL_B_AUDIT_EVIDENCE | PARTIAL_EVIDENCE_FOUND | Pool B audit evidence exists, but prior verdict remains current-universe-derived. |
| reports\pool_b_certification\pool_b_survivorship_pit_stress_summary.csv | True | POOL_B_AUDIT_EVIDENCE | PARTIAL_EVIDENCE_FOUND | Pool B audit evidence exists, but prior verdict remains current-universe-derived. |
| reports\pool_b_certification\pool_b_traded_symbol_survivorship_audit.csv | True | POOL_B_AUDIT_EVIDENCE | PARTIAL_EVIDENCE_FOUND | Pool B audit evidence exists, but prior verdict remains current-universe-derived. |
| reports\pool_b_certification\pool_b_universe_source_inventory.csv | True | POOL_B_AUDIT_EVIDENCE | PARTIAL_EVIDENCE_FOUND | Pool B audit evidence exists, but prior verdict remains current-universe-derived. |
| reports\sector_activation\sector_breadth_snapshot.csv | True | HISTORICAL_OR_METADATA_FILE | PARTIAL_EVIDENCE_FOUND | Historical metadata exists, but Pool B membership linkage is not proven. |
| reports\strategy_health\strategy_health_snapshot.csv | True | HISTORICAL_OR_METADATA_FILE | PARTIAL_EVIDENCE_FOUND | Historical metadata exists, but Pool B membership linkage is not proven. |
| reports\universe_audit\excluded_symbols.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\manual_chart_review_batch_1.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\manual_chart_review_batch_1_report.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\manual_review_batch_1.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\manual_review_batch_1_final_decisions.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\manual_review_batch_1_final_decisions_report.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\manual_review_batch_1_report.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\sector_theme_coverage.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\universe_candidates_to_review.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\universe_coverage_report.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\universe_coverage_snapshot.csv | True | HISTORICAL_OR_METADATA_FILE | PARTIAL_EVIDENCE_FOUND | Historical metadata exists, but Pool B membership linkage is not proven. |
| reports\universe_audit\universe_promotion_review_sheet.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\universe_promotion_review_sheet_report.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\universe_theme_shortlist.csv | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\universe_audit\universe_theme_shortlist_report.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| reports\valuation_model\valuation_reverse_dcf_snapshot.csv | True | HISTORICAL_OR_METADATA_FILE | PARTIAL_EVIDENCE_FOUND | Historical metadata exists, but Pool B membership linkage is not proven. |
| research\old_pool_a_pit_universe_survivorship_audit.py | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| research\old_pool_a_survivorship_symbol_forensics.py | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| research\pool_b_pit_survivorship_data_guard_audit.py | True | POOL_B_AUDIT_EVIDENCE | PARTIAL_EVIDENCE_FOUND | Pool B audit evidence exists, but prior verdict remains current-universe-derived. |
| research\pool_b_survivorship_pit_stress_audit.py | True | POOL_B_AUDIT_EVIDENCE | PARTIAL_EVIDENCE_FOUND | Pool B audit evidence exists, but prior verdict remains current-universe-derived. |
| research\pre_execution_stale_signal_validator.py | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| research\universe_coverage_audit.py | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| research\universe_promotion_review_sheet.py | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| research\universe_shortlist_builder.py | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| test_pre_execution_stale_signal_validator.py | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| universe.py | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| UNIVERSE_EXPANSION_REVIEW_DESIGN.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| universe_output.txt | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| UNIVERSE_PROMOTION_REVIEW_TEMPLATE.md | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| universe_sync.py | True | SUPPORTING_NOT_PIT_PROOF | NOT_PIT_EVIDENCE | File name is universe/signal related, but it does not prove PIT Pool B membership. |
| OVERALL | True | SUMMARY | PARTIAL_EVIDENCE_FOUND | No file proves Pool B replay used point-in-time universe membership; current source remains current-universe-derived. |

## Symbol Concentration Findings

| symbol | trade_count | buy_trade_count | exit_trade_count | skip_or_diagnostic_count | position_count | total_pnl | contribution_to_total_return_pct | avg_return_pct | win_rate_pct | best_trade_pct | worst_trade_pct | current_universe_member | survivorship_risk_label |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BSE.NS | 21 | 3 | 1 | 17 | 1 | 290333.32 | 58.0667 | 363.0512 | 100.0 | 363.0512 | 363.0512 | True | SURVIVORSHIP_RISK_HIGH |
| ADANIENT.NS | 107 | 3 | 2 | 102 | 2 | 44483.22 | 8.8966 | 46.5432 | 100.0 | 70.8643 | 22.2221 | True | SURVIVORSHIP_RISK_HIGH |
| APARINDS.NS | 58 | 3 | 1 | 54 | 1 | 43043.24 | 8.6086 | 57.1836 | 100.0 | 57.1836 | 57.1836 | True | SURVIVORSHIP_RISK_HIGH |
| ETERNAL.NS | 164 | 3 | 2 | 159 | 2 | 41834.24 | 8.3668 | 65.8006 | 100.0 | 111.8607 | 19.7406 | True | SURVIVORSHIP_RISK_HIGH |
| PREMIERENE.NS | 2 | 2 | 0 | 0 | 1 | 28638.73 | 5.7277 | 51.9003 | 100.0 | 51.9003 | 51.9003 | True | SURVIVORSHIP_RISK_HIGH |
| NATIONALUM.NS | 87 | 3 | 2 | 82 | 2 | 18800.25 | 3.7601 | 25.2955 | 100.0 | 33.3102 | 17.2807 | True | SURVIVORSHIP_RISK_HIGH |
| FORCEMOT.NS | 67 | 3 | 1 | 63 | 1 | 15708.08 | 3.1416 | 19.8013 | 100.0 | 19.8013 | 19.8013 | True | SURVIVORSHIP_RISK_HIGH |
| DIXON.NS | 105 | 3 | 1 | 101 | 2 | 15455.18 | 3.091 | 28.6209 | 100.0 | 46.0423 | 11.1995 | True | SURVIVORSHIP_RISK_HIGH |
| ADANIPORTS.NS | 120 | 2 | 1 | 117 | 1 | 13419.34 | 2.6839 | 24.1795 | 100.0 | 24.1795 | 24.1795 | True | SURVIVORSHIP_RISK_HIGH |
| PIIND.NS | 197 | 2 | 1 | 194 | 1 | 11640.49 | 2.3281 | 21.3589 | 100.0 | 21.3589 | 21.3589 | True | SURVIVORSHIP_RISK_HIGH |
| MCX.NS | 26 | 2 | 1 | 23 | 1 | 11475.28 | 2.2951 | 20.6893 | 100.0 | 20.6893 | 20.6893 | True | SURVIVORSHIP_RISK_HIGH |
| HINDALCO.NS | 121 | 2 | 1 | 118 | 1 | 10992.63 | 2.1985 | 19.8691 | 100.0 | 19.8691 | 19.8691 | True | SURVIVORSHIP_RISK_HIGH |
| JIOFIN.NS | 110 | 2 | 1 | 107 | 1 | 10977.0 | 2.1954 | 19.7783 | 100.0 | 19.7783 | 19.7783 | True | SURVIVORSHIP_RISK_HIGH |
| SUZLON.NS | 120 | 3 | 1 | 116 | 1 | 10909.37 | 2.1819 | 13.6354 | 100.0 | 13.6354 | 13.6354 | True | SURVIVORSHIP_RISK_HIGH |
| TATACONSUM.NS | 66 | 3 | 1 | 62 | 1 | 10129.07 | 2.0258 | 12.8196 | 100.0 | 12.8196 | 12.8196 | True | SURVIVORSHIP_RISK_HIGH |
| JSWSTEEL.NS | 57 | 2 | 1 | 54 | 1 | 9834.05 | 1.9668 | 17.7819 | 100.0 | 17.7819 | 17.7819 | True | SURVIVORSHIP_RISK_HIGH |
| LODHA.NS | 135 | 3 | 2 | 130 | 3 | 9742.74 | 1.9485 | 11.9176 | 100.0 | 21.2281 | 4.0945 | True | SURVIVORSHIP_RISK_HIGH |
| GODFRYPHLP.NS | 57 | 2 | 0 | 55 | 1 | 9146.78 | 1.8294 | 16.6999 | 100.0 | 16.6999 | 16.6999 | True | SURVIVORSHIP_RISK_HIGH |
| RELIANCE.NS | 59 | 2 | 1 | 56 | 1 | 9058.2 | 1.8116 | 16.3355 | 100.0 | 16.3355 | 16.3355 | True | SURVIVORSHIP_RISK_HIGH |
| APOLLOHOSP.NS | 37 | 2 | 1 | 34 | 1 | 8514.06 | 1.7028 | 16.2005 | 100.0 | 16.2005 | 16.2005 | True | SURVIVORSHIP_RISK_HIGH |

## Top-Winner Removal Stress

| removed_symbols | removed_symbol_count | approx_remaining_return_pct | approx_max_drawdown_pct | method | scenario | base_return_pct | return_degradation_pct_points |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BSE.NS | 1 | 69.37 | -35.56 | APPROX_NO_REDEPLOYMENT | REMOVE_TOP_1 | 127.44 | 58.07 |
| BSE.NS,ADANIENT.NS,APARINDS.NS | 3 | 51.86 | -36.94 | APPROX_NO_REDEPLOYMENT | REMOVE_TOP_3 | 127.44 | 75.58 |
| BSE.NS,ADANIENT.NS,APARINDS.NS,ETERNAL.NS,PREMIERENE.NS | 5 | 37.77 | -39.72 | APPROX_NO_REDEPLOYMENT | REMOVE_TOP_5 | 127.44 | 89.67 |
| BSE.NS,ADANIENT.NS,APARINDS.NS,ETERNAL.NS,PREMIERENE.NS,NATIONALUM.NS,FORCEMOT.NS,DIXON.NS,ADANIPORTS.NS,PIIND.NS | 10 | 22.76 | -42.43 | APPROX_NO_REDEPLOYMENT | REMOVE_TOP_10 | 127.44 | 104.68 |

## Random Removal Stress

| scenario | seed | iterations | symbols_removed_each_run | base_return_pct | median_remaining_return_pct | worst_remaining_return_pct | best_remaining_return_pct | median_max_drawdown_pct | worst_max_drawdown_pct | method |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RANDOM_REMOVE_5_PCT_SYMBOLS | 42 | 500 | 4 | 127.44 | 124.75 | 60.76 | 131.02 | -15.05 | -36.33 | APPROX_NO_REDEPLOYMENT |
| RANDOM_REMOVE_10_PCT_SYMBOLS | 42 | 500 | 8 | 127.44 | 120.08 | 49.66 | 131.09 | -15.05 | -38.9 | APPROX_NO_REDEPLOYMENT |
| RANDOM_REMOVE_20_PCT_SYMBOLS | 42 | 500 | 15 | 127.44 | 111.05 | 32.52 | 128.47 | -16.77 | -41.24 | APPROX_NO_REDEPLOYMENT |
| RANDOM_REMOVE_30_PCT_SYMBOLS | 42 | 500 | 23 | 127.44 | 101.35 | 25.72 | 124.64 | -17.09 | -42.48 | APPROX_NO_REDEPLOYMENT |

## Haircut Stress

| haircut_pct | base_return_pct | haircut_remaining_return_pct | defensive_benchmark_return_pct | defensive_benchmark_source | beats_defensive_after_haircut | method |
| --- | --- | --- | --- | --- | --- | --- |
| 10 | 127.44 | 114.69 | 144.47 | reports\full_system_replay\full_system_v0_8_summary.csv | False | RETURN_ONLY_HAIRCUT |
| 20 | 127.44 | 101.95 | 144.47 | reports\full_system_replay\full_system_v0_8_summary.csv | False | RETURN_ONLY_HAIRCUT |
| 30 | 127.44 | 89.2 | 144.47 | reports\full_system_replay\full_system_v0_8_summary.csv | False | RETURN_ONLY_HAIRCUT |
| 40 | 127.44 | 76.46 | 144.47 | reports\full_system_replay\full_system_v0_8_summary.csv | False | RETURN_ONLY_HAIRCUT |
| 50 | 127.44 | 63.72 | 144.47 | reports\full_system_replay\full_system_v0_8_summary.csv | False | RETURN_ONLY_HAIRCUT |

## Updated Blocker Status

| blocker | status | evidence | promotion_impact |
| --- | --- | --- | --- |
| survivorship_current_universe_risk | WATCH_BLOCKER | base_return=127.44; remove_top10_return=22.76; random30_worst_return=25.72 | Does not clear ACTIVE promotion; stress resilience can only reduce confidence risk to WATCH-level. |
| PIT_universe_evidence | WATCH_BLOCKER | pit_evidence=PARTIAL_EVIDENCE_FOUND; Pool B prior verdict remains CURRENT_UNIVERSE_DERIVED. | Still blocks ACTIVE promotion. |
| close_based_replay_assumption | WATCH_BLOCKER | This stress audit uses canonical close-based replay outputs and does not model intraday stop/fill uncertainty. | Still blocks ACTIVE promotion. |
| B_RECOVERY_TREND_research_grade_status | WATCH_BLOCKER | B_RECOVERY_TREND is canonical research replay; A_BASELINE remains production-faithful default. | Keep Pool B WATCH and excluded from ACTIVE routing. |
| promotion_eligibility | BLOCKED_FOR_PROMOTION | Pool B remains research-grade and A_BASELINE remains production-faithful default. | Keep Pool B WATCH / shadow_or_tiny_paper_only. |

## Impact on Data Integrity Promotion Checklist

- Previous Pool B status: `FAIL` / `DATA_INTEGRITY_FAIL | RESEARCH_ONLY_NOT_PROMOTABLE`
- New Pool B stress status: `WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS`
- Blocker change: Stress resilience reduced concentration anxiety to WATCH-level, but PIT/current-universe/default-variant blockers remain promotion blocking.
- Pool B remains `RESEARCH_ONLY_NOT_PROMOTABLE`: `True`
- Exact remaining evidence needed for promotion:
  - freshness clean for live-like Pool B monitoring
  - dated point-in-time Pool B universe membership
  - survivorship evidence beyond current approved-universe survivors
  - corporate-action evidence beyond adjusted-price/manual-review proxy
  - close/near-close execution realism or next-open/slippage sensitivity
  - formal resolution of B_RECOVERY_TREND versus A_BASELINE production default

## Method Limitations

- Removal stress is `APPROX_NO_REDEPLOYMENT`: it subtracts removed-symbol PnL after each position exit/end date and does not simulate replacement trades or changed cash deployment.
- Stress resilience does not prove point-in-time universe membership.
- Current-universe-derived membership remains the key promotion blocker.

## Exact Next Task

Build a Pool B point-in-time universe reconstruction plan: locate dated universe snapshots or create an explicit current-universe-only scope with downgrade-safe governance labels.

## No-Production-Mutation Disclaimer

No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no `paper_trades.json`, `master_regime.json`, live Pool A/Pool B execution logic, or `approved_universe.json` was modified.
