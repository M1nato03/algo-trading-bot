# Meta-Arena Tuning Preflight-Only Runner

## Verdict

`META_ARENA_TUNING_PREFLIGHT_ONLY_RUNNER_READY_ZERO_EXECUTION`

This runner reconciles eligible candidates, tuning budgets, freeze IDs, dry-run manifests, parameter-grid lineage, OOS protection, and permission guards before any future tuning run can begin.

## Hard warning

Preflight-only. No optimization, tuning, backtest, parameter search, OOS execution, walk-forward execution, broker call, paper trading, production mutation, runtime mutation, order placement, or live routing is authorized.

## Summary

| preflight_created | future_run_id | candidate_count | allow_count | block_count | watch_count | planned_trial_count | planned_variant_count | budget_ready_count | freeze_covered_count | manifest_covered_count | lineage_valid_count | missing_freeze_total | budget_violation_count | manifest_mismatch_count | lineage_conflict_count | oos_contamination_risk_count | production_allowed | live_router_allowed | broker_allowed | paper_trading_allowed | execution_allowed | tuning_allowed | final_preflight_label | exact_next_task | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| True | PREFLIGHT_ONLY_20260625T014045_93e027f9087c | 9 | 0 | 0 | 9 | 99 | 33 | 9 | 9 | 9 | 9 | 0 | 0 | 0 | 0 | 0 | False | False | False | False | False | False | META_ARENA_TUNING_PREFLIGHT_ONLY_RUNNER_READY_ZERO_EXECUTION | BUILD_META_ARENA_CONTROLLED_TUNING_DRY_RUN_ORCHESTRATOR | 2026-06-25T01:40:45 |

## Candidate decisions

| strategy_id | family | current_status | priority | primary_role | tuning_class | preflight_decision | block_reasons | watch_reasons | variant_count | trial_count | freeze_record_count | manifest_coverage_passed | budget_compliant | freeze_coverage_passed | lineage_validation_passed | same_lineage_oos_retuning_possible | future_run_consumable | production_allowed | live_router_allowed | broker_allowed | paper_trading_allowed | execution_allowed | tuning_allowed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PRICE_ACTION_BREAKOUT_52W | PRICE_ACTION_52W_VARIANTS | RANK_READY_SHADOW | P0 | STANDALONE_ALPHA | P0_MEDIUM_BUDGET | WATCH |  | OOS_status_watch;PIT_status_pending;concentration_status_watch;fill_status_watch;main_blockers_insufficient;main_blockers_pending;main_blockers_watch;overfit_sanity_watch | 9 | 27 | 27 | True | True | True | True | False | True | False | False | False | False | False | False |
| PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF | PRICE_ACTION_52W_VARIANTS | WATCH_ALTERNATE | P0 | REGIME_HELPER | P0_MEDIUM_BUDGET | WATCH |  | OOS_status_insufficient;OOS_status_watch;PIT_status_pending;WF_status_watch;benchmark_underperformer_retained;candidate_status_WATCH_ALTERNATE;concentration_status_watch;governance_review_watch;main_blockers_insufficient | 3 | 9 | 9 | True | True | True | True | False | True | False | False | False | False | False | False |
| PRICE_ACTION_BREAKOUT_52W_ATR2_LOW_DD | PRICE_ACTION_52W_VARIANTS | WATCH_ALTERNATE | P1 | DEFENSIVE_SLEEVE | P1_SMALL_MEDIUM_BUDGET | WATCH |  | PIT_status_pending;benchmark_underperformer_retained;candidate_status_WATCH_ALTERNATE;concentration_status_watch;governance_review_watch;stress_status_watch | 3 | 9 | 9 | True | True | True | True | False | True | False | False | False | False | False | False |
| PRICE_ACTION_BREAKOUT_52W_COMBO_ATR3_PARTIAL25 | PRICE_ACTION_52W_VARIANTS | WATCH_ALTERNATE | P1 | STANDALONE_ALPHA | P1_SMALL_MEDIUM_BUDGET | WATCH |  | PIT_status_pending;benchmark_underperformer_retained;candidate_status_WATCH_ALTERNATE;concentration_status_watch;governance_review_watch;main_blockers_watch;stress_status_watch | 3 | 9 | 9 | True | True | True | True | False | True | False | False | False | False | False | False |
| SUPERTREND_V2_ST14_CAPACITY_UNLEVERED | SUPERTREND_V2 | RANK_READY_SHADOW | P1 | DIVERSIFICATION_SLEEVE | P1_SMALL_MEDIUM_BUDGET | WATCH |  | benchmark_underperformer_retained;concentration_status_watch | 2 | 6 | 6 | True | True | True | True | False | True | False | False | False | False | False | False |
| SUPERTREND_V2_ST7_STANDALONE | SUPERTREND_V2 | LOW_PRIORITY_RETAINED | P2 | DIVERSIFICATION_SLEEVE | P2_SMALL_BUDGET | WATCH |  | OOS_status_watch;WF_status_watch;benchmark_underperformer_retained;concentration_status_watch;low_priority_retained;low_priority_retained_candidate;main_blockers_watch | 2 | 6 | 6 | True | True | True | True | False | True | False | False | False | False | False | False |
| V0_8_SIMPLE_CORE | V0_8_FULL_SYSTEM | RANK_READY_SHADOW | P0 | STANDALONE_ALPHA | P0_MEDIUM_BUDGET | WATCH |  | benchmark_underperformer_retained;concentration_status_watch;governance_review_watch | 1 | 3 | 3 | True | True | True | True | False | True | False | False | False | False | False | False |
| V0_8_CORE_PLUS_LOWVOL_5 | V0_8_FULL_SYSTEM | RANK_READY_SHADOW | P0 | DIVERSIFICATION_SLEEVE | P0_MEDIUM_BUDGET | WATCH |  | benchmark_underperformer_retained;concentration_status_watch;governance_review_watch | 1 | 3 | 3 | True | True | True | True | False | True | False | False | False | False | False | False |
| MACD_SMA200_TREND | MACD_SMA200 | RANK_READY_SHADOW | P1 | STANDALONE_ALPHA | P1_SMALL_MEDIUM_BUDGET | WATCH |  | OOS_status_watch;WF_status_watch;benchmark_underperformer_retained;main_blockers_pending;main_blockers_watch | 9 | 27 | 27 | True | True | True | True | False | True | False | False | False | False | False | False |

## Blocked candidates

_No rows._

## WATCH candidates

| strategy_id | family | current_status | priority | primary_role | tuning_class | preflight_decision | block_reasons | watch_reasons | variant_count | trial_count | freeze_record_count | manifest_coverage_passed | budget_compliant | freeze_coverage_passed | lineage_validation_passed | same_lineage_oos_retuning_possible | future_run_consumable | production_allowed | live_router_allowed | broker_allowed | paper_trading_allowed | execution_allowed | tuning_allowed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PRICE_ACTION_BREAKOUT_52W | PRICE_ACTION_52W_VARIANTS | RANK_READY_SHADOW | P0 | STANDALONE_ALPHA | P0_MEDIUM_BUDGET | WATCH |  | OOS_status_watch;PIT_status_pending;concentration_status_watch;fill_status_watch;main_blockers_insufficient;main_blockers_pending;main_blockers_watch;overfit_sanity_watch | 9 | 27 | 27 | True | True | True | True | False | True | False | False | False | False | False | False |
| PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF | PRICE_ACTION_52W_VARIANTS | WATCH_ALTERNATE | P0 | REGIME_HELPER | P0_MEDIUM_BUDGET | WATCH |  | OOS_status_insufficient;OOS_status_watch;PIT_status_pending;WF_status_watch;benchmark_underperformer_retained;candidate_status_WATCH_ALTERNATE;concentration_status_watch;governance_review_watch;main_blockers_insufficient | 3 | 9 | 9 | True | True | True | True | False | True | False | False | False | False | False | False |
| PRICE_ACTION_BREAKOUT_52W_ATR2_LOW_DD | PRICE_ACTION_52W_VARIANTS | WATCH_ALTERNATE | P1 | DEFENSIVE_SLEEVE | P1_SMALL_MEDIUM_BUDGET | WATCH |  | PIT_status_pending;benchmark_underperformer_retained;candidate_status_WATCH_ALTERNATE;concentration_status_watch;governance_review_watch;stress_status_watch | 3 | 9 | 9 | True | True | True | True | False | True | False | False | False | False | False | False |
| PRICE_ACTION_BREAKOUT_52W_COMBO_ATR3_PARTIAL25 | PRICE_ACTION_52W_VARIANTS | WATCH_ALTERNATE | P1 | STANDALONE_ALPHA | P1_SMALL_MEDIUM_BUDGET | WATCH |  | PIT_status_pending;benchmark_underperformer_retained;candidate_status_WATCH_ALTERNATE;concentration_status_watch;governance_review_watch;main_blockers_watch;stress_status_watch | 3 | 9 | 9 | True | True | True | True | False | True | False | False | False | False | False | False |
| SUPERTREND_V2_ST14_CAPACITY_UNLEVERED | SUPERTREND_V2 | RANK_READY_SHADOW | P1 | DIVERSIFICATION_SLEEVE | P1_SMALL_MEDIUM_BUDGET | WATCH |  | benchmark_underperformer_retained;concentration_status_watch | 2 | 6 | 6 | True | True | True | True | False | True | False | False | False | False | False | False |
| SUPERTREND_V2_ST7_STANDALONE | SUPERTREND_V2 | LOW_PRIORITY_RETAINED | P2 | DIVERSIFICATION_SLEEVE | P2_SMALL_BUDGET | WATCH |  | OOS_status_watch;WF_status_watch;benchmark_underperformer_retained;concentration_status_watch;low_priority_retained;low_priority_retained_candidate;main_blockers_watch | 2 | 6 | 6 | True | True | True | True | False | True | False | False | False | False | False | False |
| V0_8_SIMPLE_CORE | V0_8_FULL_SYSTEM | RANK_READY_SHADOW | P0 | STANDALONE_ALPHA | P0_MEDIUM_BUDGET | WATCH |  | benchmark_underperformer_retained;concentration_status_watch;governance_review_watch | 1 | 3 | 3 | True | True | True | True | False | True | False | False | False | False | False | False |
| V0_8_CORE_PLUS_LOWVOL_5 | V0_8_FULL_SYSTEM | RANK_READY_SHADOW | P0 | DIVERSIFICATION_SLEEVE | P0_MEDIUM_BUDGET | WATCH |  | benchmark_underperformer_retained;concentration_status_watch;governance_review_watch | 1 | 3 | 3 | True | True | True | True | False | True | False | False | False | False | False | False |
| MACD_SMA200_TREND | MACD_SMA200 | RANK_READY_SHADOW | P1 | STANDALONE_ALPHA | P1_SMALL_MEDIUM_BUDGET | WATCH |  | OOS_status_watch;WF_status_watch;benchmark_underperformer_retained;main_blockers_pending;main_blockers_watch | 9 | 27 | 27 | True | True | True | True | False | True | False | False | False | False | False | False |

## Budget readiness

| strategy_id | tuning_class | max_variants | max_trials | proposed_variant_count | proposed_trial_count | variant_budget_compliant | trial_budget_compliant | dry_run_count_reconciled | all_budget_compliant | budget_violation_reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PRICE_ACTION_BREAKOUT_52W | P0_MEDIUM_BUDGET | 20 | 60 | 9 | 27 | True | True | True | True |  |
| PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF | P0_MEDIUM_BUDGET | 20 | 60 | 3 | 9 | True | True | True | True |  |
| PRICE_ACTION_BREAKOUT_52W_ATR2_LOW_DD | P1_SMALL_MEDIUM_BUDGET | 12 | 36 | 3 | 9 | True | True | True | True |  |
| PRICE_ACTION_BREAKOUT_52W_COMBO_ATR3_PARTIAL25 | P1_SMALL_MEDIUM_BUDGET | 12 | 36 | 3 | 9 | True | True | True | True |  |
| SUPERTREND_V2_ST14_CAPACITY_UNLEVERED | P1_SMALL_MEDIUM_BUDGET | 12 | 36 | 2 | 6 | True | True | True | True |  |
| SUPERTREND_V2_ST7_STANDALONE | P2_SMALL_BUDGET | 6 | 12 | 2 | 6 | True | True | True | True |  |
| V0_8_SIMPLE_CORE | P0_MEDIUM_BUDGET | 20 | 60 | 1 | 3 | True | True | True | True |  |
| V0_8_CORE_PLUS_LOWVOL_5 | P0_MEDIUM_BUDGET | 20 | 60 | 1 | 3 | True | True | True | True |  |
| MACD_SMA200_TREND | P1_SMALL_MEDIUM_BUDGET | 12 | 36 | 9 | 27 | True | True | True | True |  |

## Freeze coverage

| strategy_id | manifest_trial_count | freeze_record_count | manifest_freeze_ids | validated_freeze_ids | missing_freeze_count | extra_freeze_count | all_freeze_ids_present | all_freeze_ids_deterministic | all_freeze_ids_unique | all_identity_fields_complete | execution_guard_passed | oos_guard_passed | freeze_coverage_passed | missing_freeze_ids |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PRICE_ACTION_BREAKOUT_52W | 27 | 27 | 27 | 27 | 0 | 0 | True | True | True | True | True | True | True |  |
| PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF | 9 | 9 | 9 | 9 | 0 | 0 | True | True | True | True | True | True | True |  |
| PRICE_ACTION_BREAKOUT_52W_ATR2_LOW_DD | 9 | 9 | 9 | 9 | 0 | 0 | True | True | True | True | True | True | True |  |
| PRICE_ACTION_BREAKOUT_52W_COMBO_ATR3_PARTIAL25 | 9 | 9 | 9 | 9 | 0 | 0 | True | True | True | True | True | True | True |  |
| SUPERTREND_V2_ST14_CAPACITY_UNLEVERED | 6 | 6 | 6 | 6 | 0 | 0 | True | True | True | True | True | True | True |  |
| SUPERTREND_V2_ST7_STANDALONE | 6 | 6 | 6 | 6 | 0 | 0 | True | True | True | True | True | True | True |  |
| V0_8_SIMPLE_CORE | 3 | 3 | 3 | 3 | 0 | 0 | True | True | True | True | True | True | True |  |
| V0_8_CORE_PLUS_LOWVOL_5 | 3 | 3 | 3 | 3 | 0 | 0 | True | True | True | True | True | True | True |  |
| MACD_SMA200_TREND | 27 | 27 | 27 | 27 | 0 | 0 | True | True | True | True | True | True | True |  |

## Manifest coverage

| strategy_id | manifest_trial_count | manifest_variant_count | fold_count | budget_compliant_rows | execution_allowed_rows | metrics_computed_rows | winner_selected_rows | grid_mutation_allowed_rows | manifest_coverage_passed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PRICE_ACTION_BREAKOUT_52W | 27 | 9 | 3 | 27 | 0 | 0 | 0 | 0 | True |
| PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF | 9 | 3 | 3 | 9 | 0 | 0 | 0 | 0 | True |
| PRICE_ACTION_BREAKOUT_52W_ATR2_LOW_DD | 9 | 3 | 3 | 9 | 0 | 0 | 0 | 0 | True |
| PRICE_ACTION_BREAKOUT_52W_COMBO_ATR3_PARTIAL25 | 9 | 3 | 3 | 9 | 0 | 0 | 0 | 0 | True |
| SUPERTREND_V2_ST14_CAPACITY_UNLEVERED | 6 | 2 | 3 | 6 | 0 | 0 | 0 | 0 | True |
| SUPERTREND_V2_ST7_STANDALONE | 6 | 2 | 3 | 6 | 0 | 0 | 0 | 0 | True |
| V0_8_SIMPLE_CORE | 3 | 1 | 3 | 3 | 0 | 0 | 0 | 0 | True |
| V0_8_CORE_PLUS_LOWVOL_5 | 3 | 1 | 3 | 3 | 0 | 0 | 0 | 0 | True |
| MACD_SMA200_TREND | 27 | 9 | 3 | 27 | 0 | 0 | 0 | 0 | True |

## Lineage validation

| strategy_id | lineage_trial_count | identity_mismatch_count | missing_fingerprint_count | duplicate_fingerprint_count | unique_fingerprint_count | oos_retuning_allowed_rows | post_oos_grid_mutation_allowed_rows | same_lineage_oos_retuning_possible | lineage_validation_passed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PRICE_ACTION_BREAKOUT_52W | 27 | 0 | 0 | 0 | 27 | 0 | 0 | False | True |
| PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF | 9 | 0 | 0 | 0 | 9 | 0 | 0 | False | True |
| PRICE_ACTION_BREAKOUT_52W_ATR2_LOW_DD | 9 | 0 | 0 | 0 | 9 | 0 | 0 | False | True |
| PRICE_ACTION_BREAKOUT_52W_COMBO_ATR3_PARTIAL25 | 9 | 0 | 0 | 0 | 9 | 0 | 0 | False | True |
| SUPERTREND_V2_ST14_CAPACITY_UNLEVERED | 6 | 0 | 0 | 0 | 6 | 0 | 0 | False | True |
| SUPERTREND_V2_ST7_STANDALONE | 6 | 0 | 0 | 0 | 6 | 0 | 0 | False | True |
| V0_8_SIMPLE_CORE | 3 | 0 | 0 | 0 | 3 | 0 | 0 | False | True |
| V0_8_CORE_PLUS_LOWVOL_5 | 3 | 0 | 0 | 0 | 3 | 0 | 0 | False | True |
| MACD_SMA200_TREND | 27 | 0 | 0 | 0 | 27 | 0 | 0 | False | True |

## Source inventory

| source_name | source_path | exists | row_count | usable | read_only | mutated |
| --- | --- | --- | --- | --- | --- | --- |
| execution_spec_readiness | reports/strategy_arena/meta_arena_controlled_tuning_execution_runner_spec/meta_arena_execution_spec_readiness.csv | True | 1 | True | True | False |
| execution_permission_guards | reports/strategy_arena/meta_arena_controlled_tuning_execution_runner_spec/meta_arena_execution_permission_guards.csv | True | 10 | True | True | False |
| execution_preflight_checks | reports/strategy_arena/meta_arena_controlled_tuning_execution_runner_spec/meta_arena_execution_preflight_checks.csv | True | 14 | True | True | False |
| freeze_readiness | reports/strategy_arena/meta_arena_freeze_protocol_validator/meta_arena_freeze_readiness.csv | True | 1 | True | True | False |
| freeze_id_registry | reports/strategy_arena/meta_arena_freeze_protocol_validator/meta_arena_freeze_id_registry.csv | True | 99 | True | True | False |
| freeze_budget_validation | reports/strategy_arena/meta_arena_freeze_protocol_validator/meta_arena_freeze_budget_validation.csv | True | 28 | True | True | False |
| freeze_execution_guard | reports/strategy_arena/meta_arena_freeze_protocol_validator/meta_arena_freeze_execution_guard.csv | True | 99 | True | True | False |
| freeze_oos_retuning_guard | reports/strategy_arena/meta_arena_freeze_protocol_validator/meta_arena_freeze_oos_retuning_guard.csv | True | 99 | True | True | False |
| freeze_violations | reports/strategy_arena/meta_arena_freeze_protocol_validator/meta_arena_freeze_protocol_violations.csv | True | 0 | True | True | False |
| grid_readiness | reports/strategy_arena/meta_arena_dry_run_grid_enumerator/meta_arena_grid_readiness.csv | True | 1 | True | True | False |
| grid_enumerated_trials | reports/strategy_arena/meta_arena_dry_run_grid_enumerator/meta_arena_grid_enumerated_trials.csv | True | 99 | True | True | False |
| grid_parameter_catalog | reports/strategy_arena/meta_arena_dry_run_grid_enumerator/meta_arena_grid_parameter_catalog.csv | True | 27 | True | True | False |
| grid_budget_compliance | reports/strategy_arena/meta_arena_dry_run_grid_enumerator/meta_arena_grid_budget_compliance.csv | True | 28 | True | True | False |
| eligible_candidates | reports/strategy_arena/meta_arena_controlled_tuning_eligibility_reader/meta_arena_tuning_eligible_candidates.csv | True | 9 | True | True | False |
| budget_assignments | reports/strategy_arena/meta_arena_controlled_tuning_eligibility_reader/meta_arena_tuning_budget_assignments.csv | True | 28 | True | True | False |
| eligibility_readiness | reports/strategy_arena/meta_arena_controlled_tuning_eligibility_reader/meta_arena_tuning_eligibility_readiness.csv | True | 1 | True | True | False |
| refreshed_registry | reports/strategy_arena/candidate_registry_refresh/arena_candidate_registry_refreshed.csv | True | 28 | True | True | False |

## Future-run manifest snapshot

The generated `future_run_manifest_snapshot.csv` is consumable by a later dry-run orchestrator, but it remains inert: `execution_allowed`, `tuning_allowed`, `paper_trading_allowed`, `broker_allowed`, `production_allowed`, and `live_router_allowed` are all false.

## Exact next task

`BUILD_META_ARENA_CONTROLLED_TUNING_DRY_RUN_ORCHESTRATOR`
