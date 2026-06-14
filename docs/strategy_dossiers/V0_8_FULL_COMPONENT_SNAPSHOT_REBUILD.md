# V0.8 Full Component Snapshot Rebuild Audit

Research-only snapshot component rebuild. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Component curve source mode: `PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE`
- Full snapshot rebuilt: `False`
- Partial snapshot rebuilt: `True`
- Component-curve caveat: `True`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Hard warning: `This does not authorize live trading, broker execution, tiny paper, or production routing.`

The defensive sleeve, NIFTY, and gold benchmark curves were rebuilt from the research snapshot. The V0.8 Simple Core and Low-Vol variant were recombined in memory using those snapshot curves plus the still-required certified/reference component curves. The caveat is not cleared because Old Pool A, HMM posture, Pool B, and Low-Vol are not all snapshot-native component reruns.

## What Was Rebuilt
DEFENSIVE_SLEEVE, SIMPLE_CORE_COMBINER, FULL_SYSTEM_AGGREGATE, VALIDATION

## What Could Not Be Rebuilt
OLD_POOL_A_REFERENCE, HMM_SCALER, POOL_B, LOW_VOL

## Source Inventory
| component | source_file_or_script | current_curve_source | uses_snapshot_data_directly | can_rebuild_from_snapshot | missing_dependency | mutation_risk | evidence_file | file_exists | row_count | date_column | min_date | max_date | columns |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OLD_POOL_A_REFERENCE | reports/pool_a_champion_adapter/old_pool_a_champion_replay_equity_curve.csv | CERTIFIED_ARCHIVE_REFERENCE | False | False | Snapshot stock OHLCV exists, but exact archived model/signal and PIT-clean child replay is not wired as snapshot-native. | LOW_READ_ONLY_REFERENCE | reports/pit_universe/old_pool_a_shadow_baseline_certification_summary.csv | True | 2304 | Date | 2017-01-02 | 2026-04-30 | Date,Cash,Open_Positions,Open_Market_Value,Total_Equity,Running_Max,Drawdown_Pct |
| HMM_SCALER | reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv | PERSISTED_HMM_TRAIN_EXPANDING_POSTURE | False | False | No snapshot-native HMM retrain/inference wrapper in this task; persisted posture remains shadow-only. | LOW_READ_ONLY_POSTURE | reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv | True | 1305 | date | 2021-02-01 | 2026-05-15 | date,train_start,train_end,hidden_state,semantic_state,recovery_confirmation_score,recovery_confirmation_strength,allocation_label,allocation_posture,posture_scaler,old_pool_a_allocation,defensive_sleeve_allocation,applied_posture,applied_posture_scaler,applied_old_pool_a_allocation,applied_defensive_sleeve_allocation |
| DEFENSIVE_SLEEVE | reports/research_snapshots/v0_8_market_data_refresh/data_cache | SNAPSHOT_GOLDBEES_EBBETF0430_REBUILT | True | True |  | LOW_REPORT_ONLY | reports/full_system_replay_snapshot/full_system_v0_8_snapshot_data_chain.csv | True | 0 |  |  |  |  |
| SIMPLE_CORE_COMBINER | research/full_system_historical_replay_v0.py | IN_MEMORY_RECOMBINE_PARTIAL_SNAPSHOT_COMPONENTS | True | True |  | LOW_REPORT_ONLY | reports/full_system_replay_snapshot/full_system_v0_8_snapshot_summary.csv | True | 0 |  |  |  |  |
| POOL_B | reports/pool_b_production_replay/pool_b_production_equity_curve.csv | DEFAULT_COMPONENT_CURVE_WATCH_STATUS | False | False | Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS and needs snapshot-compatible production replay before promotion. | LOW_READ_ONLY_REFERENCE | reports/pool_b_production_replay/pool_b_production_equity_curve.csv | True | 1337 | Date | 2021-01-01 | 2026-05-29 | Date,exit_variant,cash,vault_balance,invested_value,open_positions,total_equity,realized_pnl,unrealized_pnl,is_bear_regime,nifty_close,nifty_sma200,nifty_gap_pct,candidate_count,buys_today,full_exits_today |
| LOW_VOL | reports/sector_rotation/sector_rotation_equity_curve.csv | DEFAULT_COMPONENT_CURVE_PIT_BLOCKED | False | False | Low-Vol PIT sector membership remains blocking; no snapshot-native sector membership rebuild is certified. | LOW_READ_ONLY_REFERENCE | reports/sector_rotation/sector_rotation_equity_curve.csv | True | 65 | date | 2021-01-01 | 2026-04-30 | date,BASELINE_SECTOR_ROTATION,NIFTY_BUY_HOLD,LOW_VOL_SECTOR_FILTER,DEFENSIVE_BREADTH_FILTER,PERSISTENT_RS_FILTER,BROAD_MARKET_DEFENSIVE_MODE |
| FULL_SYSTEM_AGGREGATE | research/full_system_historical_replay_v0.py | PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE | True | True | Full rebuild remains partial because Old Pool A, HMM, Pool B, and Low-Vol are not all snapshot-native. | LOW_REPORT_ONLY | reports/full_system_replay_snapshot/full_system_v0_8_snapshot_equity_curve.csv | True | 0 |  |  |  |  |

## Rebuild Plan
| component | rebuild_decision | reason | input_source | output_scope | allowed_to_mutate_runtime |
| --- | --- | --- | --- | --- | --- |
| OLD_POOL_A_REFERENCE | USE_CERTIFIED_ARCHIVE_REFERENCE_ONLY | Snapshot stock OHLCV exists, but exact archived model/signal and PIT-clean child replay is not wired as snapshot-native. | reports/pool_a_champion_adapter/old_pool_a_champion_replay_equity_curve.csv | reports/full_system_replay_snapshot_components | False |
| HMM_SCALER | BLOCKED_MISSING_SNAPSHOT_COMPATIBLE_SCRIPT | No snapshot-native HMM retrain/inference wrapper in this task; persisted posture remains shadow-only. | reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv | reports/full_system_replay_snapshot_components | False |
| DEFENSIVE_SLEEVE | REBUILD_FROM_SNAPSHOT | Snapshot-compatible report-only rebuild path exists. | reports/research_snapshots/v0_8_market_data_refresh/data_cache | reports/full_system_replay_snapshot_components | False |
| SIMPLE_CORE_COMBINER | REBUILD_FROM_SNAPSHOT | Snapshot-compatible report-only rebuild path exists. | research/full_system_historical_replay_v0.py | reports/full_system_replay_snapshot_components | False |
| POOL_B | BLOCKED_PIT_OR_GOVERNANCE | Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS and needs snapshot-compatible production replay before promotion. | reports/pool_b_production_replay/pool_b_production_equity_curve.csv | reports/full_system_replay_snapshot_components | False |
| LOW_VOL | BLOCKED_PIT_OR_GOVERNANCE | Low-Vol PIT sector membership remains blocking; no snapshot-native sector membership rebuild is certified. | reports/sector_rotation/sector_rotation_equity_curve.csv | reports/full_system_replay_snapshot_components | False |
| FULL_SYSTEM_AGGREGATE | REBUILD_FROM_SNAPSHOT | Full rebuild remains partial because Old Pool A, HMM, Pool B, and Low-Vol are not all snapshot-native. | research/full_system_historical_replay_v0.py | reports/full_system_replay_snapshot_components | False |

## Rebuild Actions
| component | action_taken | action_status | output_file | mutation_performed | notes |
| --- | --- | --- | --- | --- | --- |
| OLD_POOL_A_REFERENCE | USE_CERTIFIED_ARCHIVE_REFERENCE_ONLY | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_component_snapshot_component_curves.csv | False | Snapshot stock OHLCV exists, but exact archived model/signal and PIT-clean child replay is not wired as snapshot-native. |
| HMM_SCALER | BLOCKED_MISSING_SNAPSHOT_COMPATIBLE_SCRIPT | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_component_snapshot_component_curves.csv | False | No snapshot-native HMM retrain/inference wrapper in this task; persisted posture remains shadow-only. |
| DEFENSIVE_SLEEVE | REBUILD_FROM_SNAPSHOT | COMPLETED | reports/full_system_replay_snapshot_components/v0_8_component_snapshot_component_curves.csv | False | Snapshot-compatible report-only rebuild path exists. |
| SIMPLE_CORE_COMBINER | REBUILD_FROM_SNAPSHOT | COMPLETED | reports/full_system_replay_snapshot_components/v0_8_component_snapshot_simple_core_equity_curve.csv | False | Snapshot-compatible report-only rebuild path exists. |
| POOL_B | BLOCKED_PIT_OR_GOVERNANCE | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_component_snapshot_component_curves.csv | False | Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS and needs snapshot-compatible production replay before promotion. |
| LOW_VOL | BLOCKED_PIT_OR_GOVERNANCE | NOT_REBUILT | reports/full_system_replay_snapshot_components/v0_8_component_snapshot_component_curves.csv | False | Low-Vol PIT sector membership remains blocking; no snapshot-native sector membership rebuild is certified. |
| FULL_SYSTEM_AGGREGATE | REBUILD_FROM_SNAPSHOT | PARTIAL_COMPLETED | reports/full_system_replay_snapshot_components/v0_8_component_snapshot_component_curves.csv | False | Full rebuild remains partial because Old Pool A, HMM, Pool B, and Low-Vol are not all snapshot-native. |
| VALIDATION | WRITE_LOCAL_REPORTS_ONLY | COMPLETED | reports/full_system_replay_snapshot_components/v0_8_component_snapshot_metrics.csv | False | Wrote 8 metric rows under ignored/local reports path. |

## Metrics
| curve_name | start_date | end_date | rows | return_pct | cagr_pct | max_drawdown_pct | latest_data_date | data_source_mode | component_curve_source_mode | component_curve_caveat | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OLD_POOL_A_CHAMPION_ONLY | 2021-02-01 | 2026-04-30 | 1296 | 166.8891 | 20.6027 | -25.6246 | 2026-06-12 | RESEARCH_SNAPSHOT | CERTIFIED_ARCHIVE_REFERENCE_ONLY | True | Old Pool A exact archive reference; not snapshot-native. |
| POOL_B_RECOVERY_ONLY | 2021-02-01 | 2026-04-30 | 1296 | 134.5306 | 17.6645 | -15.0347 | 2026-06-12 | RESEARCH_SNAPSHOT | DEFAULT_COMPONENT_CURVE_WATCH_STATUS | True | Pool B remains watch/non-promotable; not snapshot-native. |
| LOW_VOL_SECTOR_ONLY | 2021-02-01 | 2026-04-30 | 1296 | 144.3078 | 18.5852 | -22.5865 | 2026-06-12 | RESEARCH_SNAPSHOT | DEFAULT_COMPONENT_CURVE_PIT_BLOCKED | True | Low-Vol PIT sector blocker remains. |
| DEFENSIVE_SLEEVE_ONLY | 2021-02-01 | 2026-04-30 | 1296 | 171.1183 | 20.9651 | -23.0407 | 2026-06-12 | RESEARCH_SNAPSHOT | FULL_SNAPSHOT_REBUILT | False | Rebuilt from snapshot GOLDBEES and EBBETF0430 close curves. |
| NIFTY_BUY_HOLD | 2021-02-01 | 2026-04-30 | 1296 | 68.036 | 10.4113 | -17.2298 | 2026-06-12 | RESEARCH_SNAPSHOT | FULL_SNAPSHOT_REBUILT | False | Rebuilt from snapshot NIFTY close curve. |
| GOLD_BUY_HOLD | 2021-02-01 | 2026-04-30 | 1296 | 191.521 | 22.6516 | -24.4387 | 2026-06-12 | RESEARCH_SNAPSHOT | FULL_SNAPSHOT_REBUILT | False | Rebuilt from snapshot GOLDBEES close curve. |
| V0_8_SIMPLE_CORE | 2021-02-01 | 2026-04-30 | 1296 | 346.9321 | 33.0718 | -23.0639 | 2026-06-12 | RESEARCH_SNAPSHOT | PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE | True | Recombined from snapshot defensive/benchmark curves plus certified/reference or governed component curves. |
| V0_8_CORE_PLUS_LOWVOL_5 | 2021-02-01 | 2026-04-30 | 1296 | 357.1407 | 33.6466 | -23.0643 | 2026-06-12 | RESEARCH_SNAPSHOT | PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE | True | Recombined from snapshot defensive/benchmark curves plus certified/reference or governed component curves. |

## Comparison Vs Prior Snapshot-Aware Replay
| variant | rebuilt_return_pct | prior_snapshot_return_pct | return_delta_pct | rebuilt_cagr_pct | prior_snapshot_cagr_pct | cagr_delta_pct | rebuilt_max_drawdown_pct | prior_snapshot_max_drawdown_pct | max_drawdown_delta_pct | comparison_status | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0_8_SIMPLE_CORE | 346.9321 | 346.93 | 0.0021 | 33.0718 | 33.07 | 0.0018 | -23.0639 | -23.06 | -0.0039 | MATCHES_PRIOR_SNAPSHOT_REPLAY | Expected to match because this rebuild uses the same safe in-memory combiner and component source constraints. |
| V0_8_CORE_PLUS_LOWVOL_5 | 357.1407 | 357.14 | 0.0007 | 33.6466 | 33.65 | -0.0034 | -23.0643 | -23.06 | -0.0043 | MATCHES_PRIOR_SNAPSHOT_REPLAY | Expected to match because this rebuild uses the same safe in-memory combiner and component source constraints. |

## Governance Readiness
| full_snapshot_rebuilt | partial_snapshot_rebuilt | certified_reference_dependency | component_curve_caveat | component_curve_source_mode | exact_blocker | recommended_next_task | tiny_paper_allowed | production_allowed | live_router_allowed | hard_warning | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| False | True | True | True | PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE | OLD_POOL_A_REFERENCE: Snapshot stock OHLCV exists, but exact archived model/signal and PIT-clean child replay is not wired as snapshot-native.; HMM_SCALER: No snapshot-native HMM retrain/inference wrapper in this task; persisted posture remains shadow-only.; POOL_B: Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS and needs snapshot-compatible production replay before promotion.; LOW_VOL: Low-Vol PIT sector membership remains blocking; no snapshot-native sector membership rebuild is certified. | BUILD_SNAPSHOT_COMPATIBLE_OLD_POOL_A_REPLAY_AND_HMM_REFRESH | False | False | False | This does not authorize live trading, broker execution, tiny paper, or production routing. | 2026-06-15T02:27:35 |

## Remaining Blockers
OLD_POOL_A_REFERENCE: Snapshot stock OHLCV exists, but exact archived model/signal and PIT-clean child replay is not wired as snapshot-native.; HMM_SCALER: No snapshot-native HMM retrain/inference wrapper in this task; persisted posture remains shadow-only.; POOL_B: Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS and needs snapshot-compatible production replay before promotion.; LOW_VOL: Low-Vol PIT sector membership remains blocking; no snapshot-native sector membership rebuild is certified.

## Exact Next Task
BUILD_SNAPSHOT_COMPATIBLE_OLD_POOL_A_REPLAY_AND_HMM_REFRESH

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
