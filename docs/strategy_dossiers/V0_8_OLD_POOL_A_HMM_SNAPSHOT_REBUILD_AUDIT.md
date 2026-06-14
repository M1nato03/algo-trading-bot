# V0.8 Old Pool A / HMM Snapshot Rebuild Audit

Research-only snapshot compatibility audit. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Old Pool A rebuild decision: `OLD_POOL_A_REQUIRES_ARCHIVE_CANONICAL_DEPENDENCY`
- HMM refresh decision: `HMM_REQUIRES_RETRAIN_WRAPPER`
- Old Pool A snapshot rebuilt: `False`
- HMM snapshot refreshed: `False`
- Component-curve caveat after audit: `True`
- Final component curve source mode: `PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE_AND_PERSISTED_HMM`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Hard warning: `This does not authorize live trading, broker execution, tiny paper, or production routing.`

Old Pool A cannot be honestly marked snapshot-native from the current repo state because its authoritative signal surface is an archive-derived artifact and the safe full-span replay scripts are not parameterized to consume the V0.8 research snapshot directory. HMM cannot be marked snapshot-refreshed because the train-expanding persistence chain has no snapshot data-dir wrapper and the persisted posture remains the current dependency.

## Old Pool A Rebuild Plan
| dependency | path | exists | snapshot_compatible | archive_canonical_dependency | planned_action | blocker | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| snapshot_ohlcv_dir | reports/research_snapshots/v0_8_market_data_refresh/data_cache | True | True | False | AVAILABLE_SNAPSHOT_INPUT |  | Snapshot OHLCV available for traded symbols. |
| authoritative_signal_csv | reports/pit_universe/old_pool_a_archived_oos_signals_export.csv | True | False | True | BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY | ARCHIVE_CANONICAL_DEPENDENCY | Authoritative signals are exported from archive parquet, not rebuilt from snapshot. |
| authoritative_signal_manifest | reports/pit_universe/old_pool_a_archived_oos_signals_export_manifest.csv | True | False | True | BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY | ARCHIVE_CANONICAL_DEPENDENCY | Manifest proves archive export, not snapshot-native signal generation. |
| archive_signal_parquet | archive/walk_forward_oos_signals.parquet | True | False | True | BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY | ARCHIVE_CANONICAL_DEPENDENCY | Canonical archive dependency; must not be overwritten. |
| archive_model_json | archive/xgboost_meta_classifier.json | True | False | True | BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY | ARCHIVE_CANONICAL_DEPENDENCY | Model exists but snapshot-native prediction wrapper is not certified. |
| archive_master_history_parquet | archive/nifty50_master_history.parquet | True | False | True | BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY | ARCHIVE_CANONICAL_DEPENDENCY | Canonical archive dependency; not snapshot data. |
| exact_simulator_code | archive/walk_forward_portfolio_sim.py | True | False | True | BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY | ARCHIVE_CANONICAL_DEPENDENCY | Archive simulator writes canonical outputs if run directly. |
| read_only_trace_wrapper | research/old_pool_a_archived_simulator_trace_wrapper.py | True | False | False | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_SNAPSHOT_NATIVE | Read-only wrapper exists but is not snapshot-data-dir-native. |
| pit_clean_full_span_script | research/old_pool_a_pit_clean_full_span_replay.py | True | False | False | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_SNAPSHOT_NATIVE | Research script hardcodes root data_cache plus archive raw cache, not snapshot data dir. |
| pit_membership | reports/pit_universe/pit_index_membership.csv | True | True | False | AVAILABLE_SNAPSHOT_INPUT |  | PIT membership evidence is report data, but coverage remains incomplete. |
| shadow_baseline_certification | reports/pit_universe/old_pool_a_shadow_baseline_certification_summary.csv | True | False | False | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_SNAPSHOT_NATIVE | Certification supports reference use, not snapshot-native rebuild. |
| full_span_pit_curve | reports/pit_universe/old_pool_a_pit_clean_full_span_equity_curve.csv | True | False | False | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_SNAPSHOT_NATIVE | Existing research curve is not generated from snapshot data dir. |

## HMM Refresh Plan
| dependency | path | exists | snapshot_compatible | planned_action | blocker | notes |
| --- | --- | --- | --- | --- | --- | --- |
| snapshot_nifty | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NIFTY.csv | True | True | AVAILABLE_SNAPSHOT_INPUT |  | Snapshot NIFTY close is available. |
| hmm_train_expanding_script | research/hmm_train_expanding_persistence.py | True | False | REQUIRES_SNAPSHOT_DATA_DIR_WRAPPER | NOT_SNAPSHOT_NATIVE | Script has no data-dir argument and uses existing tuning/base helpers. |
| hmm_tuning_script | research/hmm_bull_confirmation_tuning_experiment.py | True | False | REQUIRES_SNAPSHOT_DATA_DIR_WRAPPER | NOT_SNAPSHOT_NATIVE | Feature builder source exists, but snapshot-native wrapper is not certified here. |
| persisted_daily_posture | reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv | True | False | KEEP_PERSISTED_REFERENCE_ONLY | NOT_SNAPSHOT_NATIVE | Current V0.8 consumes persisted posture; this remains a persisted dependency. |
| persisted_daily_states | reports/hmm_regime/hmm_3_train_expanding_daily_states.csv | True | False | KEEP_PERSISTED_REFERENCE_ONLY | NOT_SNAPSHOT_NATIVE | Persisted state output exists but is not refreshed from snapshot. |
| current_posture_refresh_script | research/hmm_current_posture_refresh.py | True | False | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_SNAPSHOT_NATIVE | Refresh script exists but is not a full train-expanding snapshot rerun wrapper. |
| hmm_validation_report | reports/hmm/hmm_regime_detector_validation_report.csv | True | False | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_SNAPSHOT_NATIVE | Validation labels HMM shadow-only/hard-gate blocked. |

## Old Pool A Actions
| scope | dependency | action_taken | action_status | output_file | output_written | mutation_performed | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OLD_POOL_A | snapshot_ohlcv_dir | AVAILABLE_SNAPSHOT_INPUT | INPUT_AVAILABLE | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_snapshot_curve.csv | False | False | Snapshot OHLCV available for traded symbols. |
| OLD_POOL_A | authoritative_signal_csv | BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_snapshot_curve.csv | False | False | Authoritative signals are exported from archive parquet, not rebuilt from snapshot. |
| OLD_POOL_A | authoritative_signal_manifest | BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_snapshot_curve.csv | False | False | Manifest proves archive export, not snapshot-native signal generation. |
| OLD_POOL_A | archive_signal_parquet | BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_snapshot_curve.csv | False | False | Canonical archive dependency; must not be overwritten. |
| OLD_POOL_A | archive_model_json | BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_snapshot_curve.csv | False | False | Model exists but snapshot-native prediction wrapper is not certified. |
| OLD_POOL_A | archive_master_history_parquet | BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_snapshot_curve.csv | False | False | Canonical archive dependency; not snapshot data. |
| OLD_POOL_A | exact_simulator_code | BLOCKED_ARCHIVE_CANONICAL_DEPENDENCY | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_snapshot_curve.csv | False | False | Archive simulator writes canonical outputs if run directly. |
| OLD_POOL_A | read_only_trace_wrapper | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_snapshot_curve.csv | False | False | Read-only wrapper exists but is not snapshot-data-dir-native. |
| OLD_POOL_A | pit_clean_full_span_script | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_snapshot_curve.csv | False | False | Research script hardcodes root data_cache plus archive raw cache, not snapshot data dir. |
| OLD_POOL_A | pit_membership | AVAILABLE_SNAPSHOT_INPUT | INPUT_AVAILABLE | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_snapshot_curve.csv | False | False | PIT membership evidence is report data, but coverage remains incomplete. |
| OLD_POOL_A | shadow_baseline_certification | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_snapshot_curve.csv | False | False | Certification supports reference use, not snapshot-native rebuild. |
| OLD_POOL_A | full_span_pit_curve | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_snapshot_curve.csv | False | False | Existing research curve is not generated from snapshot data dir. |

## HMM Actions
| scope | dependency | action_taken | action_status | output_file | output_written | mutation_performed | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| HMM | snapshot_nifty | AVAILABLE_SNAPSHOT_INPUT | INPUT_AVAILABLE | reports/full_system_replay_snapshot_components/v0_8_hmm_snapshot_posture.csv | False | False | Snapshot NIFTY close is available. |
| HMM | hmm_train_expanding_script | REQUIRES_SNAPSHOT_DATA_DIR_WRAPPER | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_hmm_snapshot_posture.csv | False | False | Script has no data-dir argument and uses existing tuning/base helpers. |
| HMM | hmm_tuning_script | REQUIRES_SNAPSHOT_DATA_DIR_WRAPPER | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_hmm_snapshot_posture.csv | False | False | Feature builder source exists, but snapshot-native wrapper is not certified here. |
| HMM | persisted_daily_posture | KEEP_PERSISTED_REFERENCE_ONLY | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_hmm_snapshot_posture.csv | False | False | Current V0.8 consumes persisted posture; this remains a persisted dependency. |
| HMM | persisted_daily_states | KEEP_PERSISTED_REFERENCE_ONLY | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_hmm_snapshot_posture.csv | False | False | Persisted state output exists but is not refreshed from snapshot. |
| HMM | current_posture_refresh_script | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_hmm_snapshot_posture.csv | False | False | Refresh script exists but is not a full train-expanding snapshot rerun wrapper. |
| HMM | hmm_validation_report | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_hmm_snapshot_posture.csv | False | False | Validation labels HMM shadow-only/hard-gate blocked. |

## Source Inventory
| scope | dependency | role | path | exists | size_bytes | row_count | date_column | min_date | max_date | columns | snapshot_compatible | archive_canonical_dependency | mutation_risk | blocker | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OLD_POOL_A | snapshot_ohlcv_dir | snapshot data | reports/research_snapshots/v0_8_market_data_refresh/data_cache | True |  | 72 |  |  |  | csv_files | True | False | LOW_READ_ONLY |  | Snapshot OHLCV available for traded symbols. |
| OLD_POOL_A | authoritative_signal_csv | signal surface | reports/pit_universe/old_pool_a_archived_oos_signals_export.csv | True | 13734905 | 152573 | Date | 2017-01-02 | 2026-03-30 | archived_signal_row_id,Date,Ticker,Close,ATR_14,Probability,Fold,Train_Start_Year,Train_End_Year,Test_Year | False | True | ARCHIVE_CANONICAL_READ_ONLY_DO_NOT_RUN_MAIN | ARCHIVE_CANONICAL_DEPENDENCY | Authoritative signals are exported from archive parquet, not rebuilt from snapshot. |
| OLD_POOL_A | authoritative_signal_manifest | signal surface manifest | reports/pit_universe/old_pool_a_archived_oos_signals_export_manifest.csv | True | 640 | 1 |  |  |  | status,row_count,column_count,columns,min_date,max_date,symbol_count,parquet_path,csv_path,engine_used,parquet_sha256,csv_sha256,csv_written,safety_note | False | True | ARCHIVE_CANONICAL_READ_ONLY_DO_NOT_RUN_MAIN | ARCHIVE_CANONICAL_DEPENDENCY | Manifest proves archive export, not snapshot-native signal generation. |
| OLD_POOL_A | archive_signal_parquet | archive canonical signal surface | archive/walk_forward_oos_signals.parquet | True | 3599483 |  |  |  |  |  | False | True | ARCHIVE_CANONICAL_READ_ONLY_DO_NOT_RUN_MAIN | ARCHIVE_CANONICAL_DEPENDENCY | Canonical archive dependency; must not be overwritten. |
| OLD_POOL_A | archive_model_json | trained model | archive/xgboost_meta_classifier.json | True | 3321265 |  |  |  |  |  | False | True | ARCHIVE_CANONICAL_READ_ONLY_DO_NOT_RUN_MAIN | ARCHIVE_CANONICAL_DEPENDENCY | Model exists but snapshot-native prediction wrapper is not certified. |
| OLD_POOL_A | archive_master_history_parquet | archive canonical OHLCV/features | archive/nifty50_master_history.parquet | True | 8503390 |  |  |  |  |  | False | True | ARCHIVE_CANONICAL_READ_ONLY_DO_NOT_RUN_MAIN | ARCHIVE_CANONICAL_DEPENDENCY | Canonical archive dependency; not snapshot data. |
| OLD_POOL_A | exact_simulator_code | simulator loop | archive/walk_forward_portfolio_sim.py | True | 20644 |  |  |  |  |  | False | True | ARCHIVE_CANONICAL_READ_ONLY_DO_NOT_RUN_MAIN | ARCHIVE_CANONICAL_DEPENDENCY | Archive simulator writes canonical outputs if run directly. |
| OLD_POOL_A | read_only_trace_wrapper | safe simulator trace wrapper | research/old_pool_a_archived_simulator_trace_wrapper.py | True | 45254 |  |  |  |  |  | False | False | LOW_READ_ONLY | NOT_SNAPSHOT_NATIVE | Read-only wrapper exists but is not snapshot-data-dir-native. |
| OLD_POOL_A | pit_clean_full_span_script | PIT-clean replay script | research/old_pool_a_pit_clean_full_span_replay.py | True | 57203 |  |  |  |  |  | False | False | LOW_READ_ONLY | NOT_SNAPSHOT_NATIVE | Research script hardcodes root data_cache plus archive raw cache, not snapshot data dir. |
| OLD_POOL_A | pit_membership | PIT membership | reports/pit_universe/pit_index_membership.csv | True | 665380 | 3005 |  |  |  | symbol,company_name_raw,index_name,inclusion_date,exclusion_date,membership_start,membership_end,source_id,source_sheet_or_file,source_confidence,symbol_resolution_status,symbol_resolution_candidates,notes | True | False | LOW_READ_ONLY |  | PIT membership evidence is report data, but coverage remains incomplete. |
| OLD_POOL_A | shadow_baseline_certification | certified baseline | reports/pit_universe/old_pool_a_shadow_baseline_certification_summary.csv | True | 968 | 1 |  |  |  | archive_replay_match_status,archived_return,archived_final_equity,archived_max_dd,archived_trade_count,exact_trade_matches,trace_conclusion,late_drift_status,pit_safe_return,pit_safe_cagr,pit_safe_max_dd,pit_safe_trade_count,pit_safe_rejected_signals,unresolved_symbol_count,known_violation_count,review_required_violation_count | False | False | LOW_READ_ONLY | NOT_SNAPSHOT_NATIVE | Certification supports reference use, not snapshot-native rebuild. |
| OLD_POOL_A | full_span_pit_curve | PIT-clean full span curve | reports/pit_universe/old_pool_a_pit_clean_full_span_equity_curve.csv | True | 980333 | 9216 | Date | 2017-01-02 | 2026-04-30 | variant,Date,Cash,Open_Positions,Open_Market_Value,Total_Equity,Running_Max,Drawdown_Pct | False | False | LOW_READ_ONLY | NOT_SNAPSHOT_NATIVE | Existing research curve is not generated from snapshot data dir. |
| HMM | snapshot_nifty | market series | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NIFTY.csv | True | 414555 | 4595 | Date | 2007-09-17 | 2026-06-12 | Date,Open,High,Low,Close,Adj Close,Volume | True | False | LOW_READ_ONLY |  | Snapshot NIFTY close is available. |
| HMM | hmm_train_expanding_script | train-expanding persistence | research/hmm_train_expanding_persistence.py | True | 22176 |  |  |  |  |  | False | False | LOW_READ_ONLY | NOT_SNAPSHOT_NATIVE | Script has no data-dir argument and uses existing tuning/base helpers. |
| HMM | hmm_tuning_script | feature/tuning logic | research/hmm_bull_confirmation_tuning_experiment.py | True | 43131 |  |  |  |  |  | False | False | LOW_READ_ONLY | NOT_SNAPSHOT_NATIVE | Feature builder source exists, but snapshot-native wrapper is not certified here. |
| HMM | persisted_daily_posture | persisted posture | reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv | True | 210511 | 1305 | date | 2021-02-01 | 2026-05-15 | date,train_start,train_end,hidden_state,semantic_state,recovery_confirmation_score,recovery_confirmation_strength,allocation_label,allocation_posture,posture_scaler,old_pool_a_allocation,defensive_sleeve_allocation,applied_posture,applied_posture_scaler,applied_old_pool_a_allocation,applied_defensive_sleeve_allocation | False | False | LOW_READ_ONLY | NOT_SNAPSHOT_NATIVE | Current V0.8 consumes persisted posture; this remains a persisted dependency. |
| HMM | persisted_daily_states | persisted states | reports/hmm_regime/hmm_3_train_expanding_daily_states.csv | True | 191407 | 1305 | date | 2021-02-01 | 2026-05-15 | date,train_window_start,train_window_end,model_state_id,semantic_state_label,recovery_confirmation_score,allocation_posture,old_pool_a_weight,defensive_weight,model_type,state_count,train_window_days,hmm_log_likelihood,hmm_converged,hmm_iterations,initialization | False | False | LOW_READ_ONLY | NOT_SNAPSHOT_NATIVE | Persisted state output exists but is not refreshed from snapshot. |
| HMM | current_posture_refresh_script | current posture refresh | research/hmm_current_posture_refresh.py | True | 20992 |  |  |  |  |  | False | False | LOW_READ_ONLY | NOT_SNAPSHOT_NATIVE | Refresh script exists but is not a full train-expanding snapshot rerun wrapper. |
| HMM | hmm_validation_report | validation report | reports/hmm/hmm_regime_detector_validation_report.csv | True | 3600 | 54 |  |  |  | section,metric,value | False | False | LOW_READ_ONLY | NOT_SNAPSHOT_NATIVE | Validation labels HMM shadow-only/hard-gate blocked. |

## Readiness Summary
| old_pool_a_snapshot_rebuilt | old_pool_a_rebuild_decision | hmm_snapshot_refreshed | hmm_refresh_decision | certified_reference_dependency | persisted_hmm_dependency | component_curve_caveat_after_audit | final_component_curve_source_mode | exact_blocker | exact_next_task | tiny_paper_allowed | production_allowed | live_router_allowed | hard_warning | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| False | OLD_POOL_A_REQUIRES_ARCHIVE_CANONICAL_DEPENDENCY | False | HMM_REQUIRES_RETRAIN_WRAPPER | True | True | True | PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE_AND_PERSISTED_HMM | Old Pool A: OLD_POOL_A_REQUIRES_ARCHIVE_CANONICAL_DEPENDENCY; HMM: HMM_REQUIRES_RETRAIN_WRAPPER | BUILD_OLD_POOL_A_SNAPSHOT_SIGNAL_SURFACE | False | False | False | This does not authorize live trading, broker execution, tiny paper, or production routing. | 2026-06-15T02:39:34 |

## What Can Be Safely Rebuilt
Snapshot OHLCV inputs can be used by future wrappers. No Old Pool A snapshot curve or HMM snapshot posture was emitted because the full dependency chain is not snapshot-native yet.

## Remaining Dependencies
- Old Pool A still depends on certified/archive-derived signal surface and exact simulator assumptions.
- HMM still depends on persisted HMM_3_TRAIN_EXPANDING posture.
- V0.8 remains shadow-only with the component-curve caveat.

## Exact Next Task
BUILD_OLD_POOL_A_SNAPSHOT_SIGNAL_SURFACE
