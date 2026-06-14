# V0.8 Old Pool A Snapshot Signal Surface Audit

Research-only Old Pool A snapshot signal-surface audit. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Signal surface readiness decision: `OLD_POOL_A_ARCHIVE_CANONICAL_ONLY`
- Snapshot-native signal surface built: `False`
- Snapshot-native replay emitted: `False`
- Archive dependency remaining: `True`
- Component-curve caveat cleared: `False`
- Final component curve mode: `PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE_AND_PERSISTED_HMM`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Hard warning: `This does not authorize live trading, broker execution, tiny paper, or production routing.`

No snapshot-native Old Pool A signal surface was emitted. The current repo has snapshot OHLCV, feature-column evidence, and certified archive references, but the signal-generation path is still archive-canonical: the walk-forward engine reads archive parquet, trains with XGBoost, and writes archive parquet if run directly. This runtime also lacks XGBoost, sklearn, and parquet engines. Reusing the certified archive signal surface would not be snapshot-native.

## Exact Missing Or Blocking Dependencies
old_pool_a_feature_builder: archive/walk_forward_engine.py reads archive/nifty50_master_history.parquet and writes archive/walk_forward_oos_signals.parquet; no snapshot data-dir wrapper exists.; feature_column_contract: feature column list; old_pool_a_model_artifact: Archive model JSON exists, but the archived Old Pool A OOS surface is produced by yearly walk-forward retraining, not a certified static snapshot model artifact.; root_model_artifacts: Root pkl/scaler artifacts are not certified as the Old Pool A walk-forward model contract; feature list differs from archive FEATURE_COLUMNS.; xgboost_runtime: xgboost is not installed in this runtime.; sklearn_runtime: sklearn is not installed in this runtime.; parquet_runtime: pyarrow/fastparquet is not installed in this runtime.; entry_exit_rules: archive/walk_forward_portfolio_sim.py writes archive trades/equity if run directly; needs snapshot-safe wrapper before replay.; certified_archive_signal_surface: This is archive-derived evidence, not snapshot-native probability generation.; certified_archive_baseline: Certification permits reference use only; it is not a snapshot-native signal surface.; archive_comparison_trades: Archive comparison baseline only.; archive_comparison_equity: Archive comparison baseline only.

## Dependency Inventory
| dependency | path | role | exists | read_only | snapshot_compatible | archive_canonical_dependency | runtime_mutation_risk | blocker_reason | row_count | date_column | min_date | max_date | columns | missing_close_files |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| snapshot_ohlcv_files | reports/research_snapshots/v0_8_market_data_refresh/data_cache | OHLCV snapshot files | True | True | True | False | False |  | 72 | Date |  | 2026-06-12 | snapshot_csv_files | 0.0 |
| old_pool_a_feature_builder | archive/walk_forward_engine.py | feature builder and walk-forward trainer | True | True | False | True | True | archive/walk_forward_engine.py reads archive/nifty50_master_history.parquet and writes archive/walk_forward_oos_signals.parquet; no snapshot data-dir wrapper exists. | 437 |  |  |  | FEATURE_COLUMNS=16 |  |
| feature_column_contract | archive/xgboost_best_params.json | feature column list | True | True | True | True | False |  | 16 |  |  |  | RSI_14,MACD_Hist,HV_20,Dist_SMA_200,india_vix,brent_crude_pct,usdinr_change,volume_ratio_20d,price_to_52w_high,sector_relative_strength,Sector,Log_Market_Cap,Sector_Relative_RSI,BBW_20,OBV_ROC_5D,Sentiment_Score_Lag1 |  |
| old_pool_a_model_artifact | archive/xgboost_meta_classifier.json | model artifact / trained classifier evidence | True | True | False | True | False | Archive model JSON exists, but the archived Old Pool A OOS surface is produced by yearly walk-forward retraining, not a certified static snapshot model artifact. |  |  |  |  | xgboost_json |  |
| root_model_artifacts | xgb_model.pkl | root model/scaler artifacts | True | True | False | False | False | Root pkl/scaler artifacts are not certified as the Old Pool A walk-forward model contract; feature list differs from archive FEATURE_COLUMNS. | 19 |  |  |  | RSI_14,MACD_Hist,HV_20,Dist_SMA_200,volume_ratio_20d,price_to_52w_high,india_vix,usdinr,brent_crude_pct_chg,sector_Basic Materials,sector_Communication Services,sector_Consumer Cyclical,sector_Consumer Defensive,sector_Energy,sector_Financial Services,sector_Healthcare,sector_Industrials,sector_Technology,sector_Utilities |  |
| xgboost_runtime | python_environment | XGBoost package needed for walk-forward probability generation | False | True | False | False | False | xgboost is not installed in this runtime. |  |  |  |  | xgboost |  |
| sklearn_runtime | python_environment | scikit-learn support if needed by model artifacts | False | True | False | False | False | sklearn is not installed in this runtime. |  |  |  |  | sklearn |  |
| parquet_runtime | python_environment | parquet support for archive canonical files | False | True | False | False | False | pyarrow/fastparquet is not installed in this runtime. |  |  |  |  | pyarrow_or_fastparquet |  |
| pit_universe_membership | reports/pit_universe/pit_index_membership.csv | PIT index membership guard | True | True | True | False | False |  | 3005 |  |  |  | symbol,company_name_raw,index_name,inclusion_date,exclusion_date,membership_start,membership_end,source_id,source_sheet_or_file,source_confidence,symbol_resolution_status,symbol_resolution_candidates,notes |  |
| entry_exit_rules | archive/walk_forward_portfolio_sim.py | old Pool A simulator settings and exits | True | True | False | True | True | archive/walk_forward_portfolio_sim.py writes archive trades/equity if run directly; needs snapshot-safe wrapper before replay. | 532 |  |  |  | thresholds_and_replay_settings |  |
| certified_archive_signal_surface | reports/pit_universe/old_pool_a_archived_oos_signals_export.csv | archive-derived authoritative OOS signal surface | True | True | False | True | False | This is archive-derived evidence, not snapshot-native probability generation. | 152573 | Date | 2017-01-02 | 2026-03-30 | archived_signal_row_id,Date,Ticker,Close,ATR_14,Probability,Fold,Train_Start_Year,Train_End_Year,Test_Year |  |
| certified_archive_baseline | reports/pit_universe/old_pool_a_shadow_baseline_certification_summary.csv | shadow baseline certification | True | True | False | False | False | Certification permits reference use only; it is not a snapshot-native signal surface. | 1 |  |  |  | archive_replay_match_status,archived_return,archived_final_equity,archived_max_dd,archived_trade_count,exact_trade_matches,trace_conclusion,late_drift_status,pit_safe_return,pit_safe_cagr,pit_safe_max_dd,pit_safe_trade_count,pit_safe_rejected_signals,unresolved_symbol_count,known_violation_count,review_required_violation_count,medanta_status,strict_pit_coverage_after_manual_pct |  |
| archive_comparison_trades | archive/walk_forward_trades.csv | certified trade comparison baseline | True | True | False | True | False | Archive comparison baseline only. | 965 | entry_date | 2017-01-02 | 2026-03-30 | entry_date,exit_date,ticker,entry_probability,entry_threshold,entry_regime,dist_sma_200,entry_volume,risk_amount,risk_per_share,capital_cap,shares,entry_price,exit_price,exit_reason,atr_14,initial_stop_loss_price,stop_loss_price |  |
| archive_comparison_equity | archive/walk_forward_equity.csv | certified equity comparison baseline | True | True | False | True | False | Archive comparison baseline only. | 2304 | Date | 2017-01-02 | 2026-04-30 | Date,Cash,Open_Positions,Open_Market_Value,Total_Equity,Running_Max,Drawdown_Pct |  |

## Build Plan
| dependency | role | path | planned_action | exists | snapshot_compatible | archive_canonical_dependency | runtime_mutation_risk | blocker_reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| snapshot_ohlcv_files | OHLCV snapshot files | reports/research_snapshots/v0_8_market_data_refresh/data_cache | AVAILABLE_SNAPSHOT_INPUT | True | True | False | False |  |
| old_pool_a_feature_builder | feature builder and walk-forward trainer | archive/walk_forward_engine.py | BLOCKED_ARCHIVE_CANONICAL_ONLY | True | False | True | True | archive/walk_forward_engine.py reads archive/nifty50_master_history.parquet and writes archive/walk_forward_oos_signals.parquet; no snapshot data-dir wrapper exists. |
| feature_column_contract | feature column list | archive/xgboost_best_params.json | BLOCKED_ARCHIVE_CANONICAL_ONLY | True | True | True | False |  |
| old_pool_a_model_artifact | model artifact / trained classifier evidence | archive/xgboost_meta_classifier.json | BLOCKED_ARCHIVE_CANONICAL_ONLY | True | False | True | False | Archive model JSON exists, but the archived Old Pool A OOS surface is produced by yearly walk-forward retraining, not a certified static snapshot model artifact. |
| root_model_artifacts | root model/scaler artifacts | xgb_model.pkl | BLOCKED_NOT_SNAPSHOT_NATIVE | True | False | False | False | Root pkl/scaler artifacts are not certified as the Old Pool A walk-forward model contract; feature list differs from archive FEATURE_COLUMNS. |
| xgboost_runtime | XGBoost package needed for walk-forward probability generation | python_environment | BLOCKED_MISSING_DEPENDENCY | False | False | False | False | xgboost is not installed in this runtime. |
| sklearn_runtime | scikit-learn support if needed by model artifacts | python_environment | BLOCKED_MISSING_DEPENDENCY | False | False | False | False | sklearn is not installed in this runtime. |
| parquet_runtime | parquet support for archive canonical files | python_environment | BLOCKED_MISSING_DEPENDENCY | False | False | False | False | pyarrow/fastparquet is not installed in this runtime. |
| pit_universe_membership | PIT index membership guard | reports/pit_universe/pit_index_membership.csv | AVAILABLE_SNAPSHOT_INPUT | True | True | False | False |  |
| entry_exit_rules | old Pool A simulator settings and exits | archive/walk_forward_portfolio_sim.py | BLOCKED_ARCHIVE_CANONICAL_ONLY | True | False | True | True | archive/walk_forward_portfolio_sim.py writes archive trades/equity if run directly; needs snapshot-safe wrapper before replay. |
| certified_archive_signal_surface | archive-derived authoritative OOS signal surface | reports/pit_universe/old_pool_a_archived_oos_signals_export.csv | BLOCKED_ARCHIVE_CANONICAL_ONLY | True | False | True | False | This is archive-derived evidence, not snapshot-native probability generation. |
| certified_archive_baseline | shadow baseline certification | reports/pit_universe/old_pool_a_shadow_baseline_certification_summary.csv | BLOCKED_NOT_SNAPSHOT_NATIVE | True | False | False | False | Certification permits reference use only; it is not a snapshot-native signal surface. |
| archive_comparison_trades | certified trade comparison baseline | archive/walk_forward_trades.csv | BLOCKED_ARCHIVE_CANONICAL_ONLY | True | False | True | False | Archive comparison baseline only. |
| archive_comparison_equity | certified equity comparison baseline | archive/walk_forward_equity.csv | BLOCKED_ARCHIVE_CANONICAL_ONLY | True | False | True | False | Archive comparison baseline only. |

## Actions
| dependency | action_taken | action_status | signal_surface_output_written | trade_replay_output_written | mutation_performed | notes |
| --- | --- | --- | --- | --- | --- | --- |
| snapshot_ohlcv_files | AVAILABLE_SNAPSHOT_INPUT | INPUT_AVAILABLE | False | False | False | Input is available for a future safe wrapper. |
| old_pool_a_feature_builder | BLOCKED_ARCHIVE_CANONICAL_ONLY | NOT_EMITTED | False | False | False | archive/walk_forward_engine.py reads archive/nifty50_master_history.parquet and writes archive/walk_forward_oos_signals.parquet; no snapshot data-dir wrapper exists. |
| feature_column_contract | BLOCKED_ARCHIVE_CANONICAL_ONLY | NOT_EMITTED | False | False | False | Input is available for a future safe wrapper. |
| old_pool_a_model_artifact | BLOCKED_ARCHIVE_CANONICAL_ONLY | NOT_EMITTED | False | False | False | Archive model JSON exists, but the archived Old Pool A OOS surface is produced by yearly walk-forward retraining, not a certified static snapshot model artifact. |
| root_model_artifacts | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_EMITTED | False | False | False | Root pkl/scaler artifacts are not certified as the Old Pool A walk-forward model contract; feature list differs from archive FEATURE_COLUMNS. |
| xgboost_runtime | BLOCKED_MISSING_DEPENDENCY | NOT_EMITTED | False | False | False | xgboost is not installed in this runtime. |
| sklearn_runtime | BLOCKED_MISSING_DEPENDENCY | NOT_EMITTED | False | False | False | sklearn is not installed in this runtime. |
| parquet_runtime | BLOCKED_MISSING_DEPENDENCY | NOT_EMITTED | False | False | False | pyarrow/fastparquet is not installed in this runtime. |
| pit_universe_membership | AVAILABLE_SNAPSHOT_INPUT | INPUT_AVAILABLE | False | False | False | Input is available for a future safe wrapper. |
| entry_exit_rules | BLOCKED_ARCHIVE_CANONICAL_ONLY | NOT_EMITTED | False | False | False | archive/walk_forward_portfolio_sim.py writes archive trades/equity if run directly; needs snapshot-safe wrapper before replay. |
| certified_archive_signal_surface | BLOCKED_ARCHIVE_CANONICAL_ONLY | NOT_EMITTED | False | False | False | This is archive-derived evidence, not snapshot-native probability generation. |
| certified_archive_baseline | BLOCKED_NOT_SNAPSHOT_NATIVE | NOT_EMITTED | False | False | False | Certification permits reference use only; it is not a snapshot-native signal surface. |
| archive_comparison_trades | BLOCKED_ARCHIVE_CANONICAL_ONLY | NOT_EMITTED | False | False | False | Archive comparison baseline only. |
| archive_comparison_equity | BLOCKED_ARCHIVE_CANONICAL_ONLY | NOT_EMITTED | False | False | False | Archive comparison baseline only. |

## Comparison Vs Certified Archive
| variant | return_pct | cagr_pct | max_drawdown_pct | trades | signal_count | missing_symbols | pit_rejected_signals | drift_vs_certified_archive_return_pct | exact_replay_expected | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CERTIFIED_ARCHIVE_BASELINE | 251.4024 | 14.4321 | -25.6246 | 965 |  |  |  | 0.0 | True | Certified shadow/reference baseline only. |
| PIT_SAFE_REFERENCE | 286.983 | 15.6221 | -25.9079 | 886 |  |  | 783 | 35.5806 | False | PIT-clean diagnostic reference, not production proof. |
| SNAPSHOT_NATIVE_OLD_POOL_A |  |  |  |  | NOT_EMITTED |  |  |  | False | No snapshot-native signal surface emitted because readiness is blocked. |

## Readiness
| signal_surface_ready | readiness_decision | snapshot_native_replay_emitted | archive_dependency_remaining | missing_dependency_count | blocking_dependency_count | blocking_dependencies | final_old_pool_a_status | final_component_curve_source_mode_after_old_pool_a | component_curve_caveat_cleared | tiny_paper_allowed | production_allowed | live_router_allowed | exact_next_task | hard_warning | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| False | OLD_POOL_A_ARCHIVE_CANONICAL_ONLY | False | True | 3 | 12 | old_pool_a_feature_builder: archive/walk_forward_engine.py reads archive/nifty50_master_history.parquet and writes archive/walk_forward_oos_signals.parquet; no snapshot data-dir wrapper exists.; feature_column_contract: feature column list; old_pool_a_model_artifact: Archive model JSON exists, but the archived Old Pool A OOS surface is produced by yearly walk-forward retraining, not a certified static snapshot model artifact.; root_model_artifacts: Root pkl/scaler artifacts are not certified as the Old Pool A walk-forward model contract; feature list differs from archive FEATURE_COLUMNS.; xgboost_runtime: xgboost is not installed in this runtime.; sklearn_runtime: sklearn is not installed in this runtime.; parquet_runtime: pyarrow/fastparquet is not installed in this runtime.; entry_exit_rules: archive/walk_forward_portfolio_sim.py writes archive trades/equity if run directly; needs snapshot-safe wrapper before replay.; certified_archive_signal_surface: This is archive-derived evidence, not snapshot-native probability generation.; certified_archive_baseline: Certification permits reference use only; it is not a snapshot-native signal surface.; archive_comparison_trades: Archive comparison baseline only.; archive_comparison_equity: Archive comparison baseline only. | ARCHIVE_CANONICAL_ONLY_CAVEAT_REMAINS | PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE_AND_PERSISTED_HMM | False | False | False | False | BUILD_OLD_POOL_A_FEATURE_BUILDER_FROM_ARCHIVE | This does not authorize live trading, broker execution, tiny paper, or production routing. | 2026-06-15T02:48:11 |

## Performance Metrics
`NO_SNAPSHOT_METRICS_EMITTED` because no snapshot-native signal surface/replay was safely buildable.

## Exact Next Task
BUILD_OLD_POOL_A_FEATURE_BUILDER_FROM_ARCHIVE

<!-- V0_8_FINAL_SHADOW_GOVERNANCE_LOCK_START -->
## Final Shadow Governance Lock
- Final label: `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`
- Old Pool A status: `CERTIFIED_ARCHIVE_REFERENCE_ONLY`
- Old Pool A snapshot-native: `False`
- Dashboard shadow allowed: `True`
- Research comparison allowed: `True`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `MOVE_TO_NEXT_PROJECT_MODULE_OR_BUILD_HMM_RETRAIN_WRAPPER`

This dossier is superseded by `docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md` for V0.8 governance. Stop chasing Old Pool A snapshot-native status unless a future explicit task provides a certified scaler/model contract and a side-effect-free simulator wrapper.
<!-- V0_8_FINAL_SHADOW_GOVERNANCE_LOCK_END -->
