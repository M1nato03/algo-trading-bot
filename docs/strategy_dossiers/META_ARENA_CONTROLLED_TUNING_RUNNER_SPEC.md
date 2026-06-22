# Meta-Arena Controlled Tuning Runner Specification

## Verdict

`META_ARENA_CONTROLLED_TUNING_RUNNER_SPEC_READY`

This specification defines future controlled tuning; it does not perform it.

## Eligibility

| strategy_id | family | candidate_label | gate_decision | priority | primary_role | tuning_allowed | tuning_mode | budget_class | eligibility_reason | evidence_refresh_required | current_overfit_risk | main_caveats | exact_prerequisite_task | strategy_rules_mutable | promotion_eligible | tiny_paper_allowed | production_allowed | live_router_allowed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PRICE_ACTION_BREAKOUT_52W | PRICE_ACTION_52W_VARIANTS | PRICE_ACTION_52W_POST_SIZING_SHADOW_ARENA_CHAMPION_WATCH | PASS_RANK_READY_SHADOW | P0 | STANDALONE_ALPHA | True | STANDALONE_BOUNDED | P0_MEDIUM | Rank-ready evidence permits bounded train/validation tuning. | False | MEDIUM_HIGH_SANITY_WATCH | PIT_CORPORATE_ACTION_EVIDENCE_PENDING;LIVE_EXECUTION_PROOF_MISSING;HIGH_RETURN_SANITY_WATCH;PROSPECTIVE_SAMPLE_INSUFFICIENT_SAMPLE;POST_FREEZE_SAMPLE_ACCUMULATION_PENDING | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF | PRICE_ACTION_52W_VARIANTS | PRICE_ACTION_52W_ROUTER_C_WATCH_ALTERNATE | PASS_WATCH_ALTERNATE | P0 | REGIME_HELPER | True | STANDALONE_OR_ROLE_BOUNDED | P0_MEDIUM | WATCH/defensive evidence permits bounded tuning with caveat retention. | False | MEDIUM_GOVERNANCE_REVIEW | INSUFFICIENT_POST_FREEZE_MARKET_AND_TRADE_EVIDENCE | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| PRICE_ACTION_BREAKOUT_52W_ROUTER_B_RISK_OFF_SWITCH | PRICE_ACTION_52W_VARIANTS | PRICE_ACTION_52W_ROUTER_B_BLOCKED_CONCENTRATION | GOVERNANCE_BLOCKED | BLOCKED | STANDALONE_ALPHA | False | BLOCKED | BLOCKED_ZERO | Governance/validity blocker must be repaired before tuning. | True | MEDIUM_GOVERNANCE_REVIEW | POSITIVE_PNL_CONCENTRATION_74.1285_PCT | RESEARCH_ROUTER_B_CONCENTRATION_REMEDIATION_ONLY | False | False | False | False | False |
| PRICE_ACTION_BREAKOUT_52W_ATR2_LOW_DD | PRICE_ACTION_52W_VARIANTS | WATCH_ALTERNATE | PASS_LOW_DD_OR_DIVERSIFICATION | P1 | DEFENSIVE_SLEEVE | True | STANDALONE_OR_ROLE_BOUNDED | P1_MEDIUM_SMALL | WATCH/defensive evidence permits bounded tuning with caveat retention. | False | MEDIUM_GOVERNANCE_REVIEW | LOW_RETURN_RELATIVE_TO_PRIMARY;CAPITAL_CONVENTION_NOT_PRIMARY_COMPARABLE | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| PRICE_ACTION_BREAKOUT_52W_COMBO_ATR3_PARTIAL25 | PRICE_ACTION_52W_VARIANTS | WATCH_ALTERNATE | PASS_WATCH_ALTERNATE | P1 | STANDALONE_ALPHA | True | STANDALONE_OR_ROLE_BOUNDED | P1_MEDIUM_SMALL | WATCH/defensive evidence permits bounded tuning with caveat retention. | False | MEDIUM_GOVERNANCE_REVIEW | STRESS_WATCH;CAPITAL_CONVENTION_NOT_PRIMARY_COMPARABLE | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| PRICE_ACTION_BREAKOUT_52W_ORACLE_DIAGNOSTIC | PRICE_ACTION_52W_VARIANTS | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE | ARCHIVE_REFERENCE_ONLY | P3 | DIAGNOSTIC_REFERENCE | False | DIAGNOSTIC_ONLY | P3_DIAGNOSTIC | Reference may be read but not tuned. | False | NOT_APPLICABLE_NON_CAUSAL | HINDSIGHT_YEAR_REGIME_SELECTION;ORACLE_NON_DEPLOYABLE | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| SUPERTREND_V2_ST14_CAPACITY_UNLEVERED | SUPERTREND_V2 | SUPERTREND_RETAINED_STANDALONE_SHADOW_CANDIDATE_NO_PA52_ROLE | PASS_RANK_READY_SHADOW | P1 | DIVERSIFICATION_SLEEVE | True | STANDALONE_BOUNDED | P1_MEDIUM_SMALL | Rank-ready evidence permits bounded train/validation tuning. | False | LOW_FIXED_RULE_GRID | NOT_ADOPTED_IN_BASELINE_RANKER;CURRENT_UNIVERSE_PIT_CAVEAT | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| SUPERTREND_V2_ST7_STANDALONE | SUPERTREND_V2 | SUPERTREND_RETAINED_STANDALONE_SHADOW_CANDIDATE_NO_PA52_ROLE | RETAIN_LOW_PRIORITY_UNDERPERFORMER | P2 | DIVERSIFICATION_SLEEVE | True | LOW_PRIORITY_SMALL_BUDGET | P2_SMALL | Underperformance does not delete; only a small evidence-building budget is allowed. | False | LOW_FIXED_RULE_GRID | OOS_WATCH;WALKFORWARD_WATCH;ROLE_NOT_FINAL | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| SUPERTREND_V2_PA_FILTER_INTERACTION | SUPERTREND_V2 | SUPERTREND_ROLE_TESTS_NO_HELPFUL_ROLE | RETEST_LATER | P2 | EXIT_OVERLAY | False | EVIDENCE_REFRESH_REQUIRED | RETEST_ZERO | No tuning until adapter, ledger, OOS/WF, or role evidence is refreshed. | True | MEDIUM_GOVERNANCE_REVIEW | ROLE_TESTS_NO_HELPFUL_ROLE;EXIT_OVERLAY_HARMFUL;OTHER_ROLES_NO_OP | RETEST_ONLY_IF_NEW_CAUSAL_ROLE_HYPOTHESIS | False | False | False | False | False |
| OLD_POOL_A_CERTIFIED_REFERENCE | OLD_POOL_A_CERTIFIED_REFERENCE | ARCHIVE_REFERENCE_ONLY | ARCHIVE_REFERENCE_ONLY | P3 | DIAGNOSTIC_REFERENCE | False | DIAGNOSTIC_ONLY | P3_DIAGNOSTIC | Reference may be read but not tuned. | False | MEDIUM_GOVERNANCE_REVIEW | ARCHIVE_REFERENCE_NOT_EXECUTION_AUTHORITY;PIT_SURVIVORSHIP_CAVEAT | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| V0_8_SIMPLE_CORE | V0_8_FULL_SYSTEM | RANK_READY_SHADOW | PASS_RANK_READY_SHADOW | P0 | STANDALONE_ALPHA | True | STANDALONE_BOUNDED | P0_MEDIUM | Rank-ready evidence permits bounded train/validation tuning. | False | MEDIUM_GOVERNANCE_REVIEW | PIT_BLOCKER;COMPONENT_DERIVED_COST_PROOF;SHADOW_ONLY | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| V0_8_CORE_PLUS_LOWVOL_5 | V0_8_FULL_SYSTEM | RANK_READY_SHADOW | PASS_RANK_READY_SHADOW | P0 | DIVERSIFICATION_SLEEVE | True | STANDALONE_BOUNDED | P0_MEDIUM | Rank-ready evidence permits bounded train/validation tuning. | False | MEDIUM_GOVERNANCE_REVIEW | LOW_VOL_PIT_SECTOR_BLOCKER;COMPONENT_DERIVED_COST_PROOF;SHADOW_ONLY | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| POOL_B_RECOVERY_TREND | POOL_B_DIP_BUYER | GOVERNANCE_BLOCKED | GOVERNANCE_BLOCKED | BLOCKED | DIVERSIFICATION_SLEEVE | False | BLOCKED | BLOCKED_ZERO | Governance/validity blocker must be repaired before tuning. | True | MEDIUM_GOVERNANCE_REVIEW | CURRENT_UNIVERSE_SURVIVORSHIP;PIT_PARTIAL;CORPORATE_ACTIONS;CLOSE_FILL_REALISM;EXIT_MODE_MISMATCH | BUILD_POOL_B_PIT_UNIVERSE_RECONSTRUCTION | False | False | False | False | False |
| LOWVOL_SECTOR_ROTATION | LOWVOL_SECTOR_ROTATION | GOVERNANCE_BLOCKED | GOVERNANCE_BLOCKED | BLOCKED | DIVERSIFICATION_SLEEVE | False | BLOCKED | BLOCKED_ZERO | Governance/validity blocker must be repaired before tuning. | True | HIGH_MISSING_VALIDATION | POINT_IN_TIME_CONSTITUENTS;CORPORATE_ACTION_CERTIFICATION;CURRENT_UNIVERSE_BIAS | RECONSTRUCT_LOWVOL_POINT_IN_TIME_SECTOR_MEMBERSHIP | False | False | False | False | False |
| HMM_REGIME_ADVISOR | HMM_REGIME_ADVISOR | GOVERNANCE_BLOCKED | GOVERNANCE_BLOCKED | BLOCKED | REGIME_HELPER | False | BLOCKED | BLOCKED_ZERO | Governance/validity blocker must be repaired before tuning. | True | MEDIUM_GOVERNANCE_REVIEW | POSTURE_SWITCHES_202;SHORT_RUNS_LT5D_134;HARD_GATE_AND_SOFT_SCALER_DISABLED | BUILD_HMM_ADVISOR_STABILITY_DEEP_DIVE | False | False | False | False | False |
| MACD_SMA200_TREND | MACD_SMA200 | MACD_SMA200_REGISTERED_STANDALONE_SHADOW_CANDIDATE_WATCH | PASS_RANK_READY_SHADOW | P1 | STANDALONE_ALPHA | True | STANDALONE_BOUNDED | P1_MEDIUM_SMALL | Rank-ready evidence permits bounded train/validation tuning. | False | LOW_FIXED_RULE_GRID | OOS_WATCH;WALKFORWARD_WATCH;CURRENT_UNIVERSE_PIT_CAVEAT;RANKER_REGISTRATION_PENDING;ROLE_INTERACTION_UNPROVEN | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| NR7_BREAKOUT | BAR_PATTERN_BREAKOUTS | MISSING_REPORTS | RETEST_LATER | P2 | STANDALONE_ALPHA | False | EVIDENCE_REFRESH_REQUIRED | RETEST_ZERO | No tuning until adapter, ledger, OOS/WF, or role evidence is refreshed. | True | NOT_ASSESSED | NO_STANDARDIZED_REPORT;EXACT_CAUSAL_RULES_AND_LEDGER_MISSING | BUILD_NR7_PATTERN_RESEARCH_ADAPTER | False | False | False | False | False |
| NR4_BREAKOUT | BAR_PATTERN_BREAKOUTS | MISSING_REPORTS | RETEST_LATER | P2 | STANDALONE_ALPHA | False | EVIDENCE_REFRESH_REQUIRED | RETEST_ZERO | No tuning until adapter, ledger, OOS/WF, or role evidence is refreshed. | True | NOT_ASSESSED | NO_STANDARDIZED_REPORT;EXACT_CAUSAL_RULES_AND_LEDGER_MISSING | BUILD_NR4_PATTERN_RESEARCH_ADAPTER | False | False | False | False | False |
| INSIDE_BAR_BREAKOUT | BAR_PATTERN_BREAKOUTS | MISSING_REPORTS | RETEST_LATER | P2 | STANDALONE_ALPHA | False | EVIDENCE_REFRESH_REQUIRED | RETEST_ZERO | No tuning until adapter, ledger, OOS/WF, or role evidence is refreshed. | True | NOT_ASSESSED | NO_STANDARDIZED_REPORT;EXACT_CAUSAL_RULES_AND_LEDGER_MISSING | BUILD_INSIDE_BAR_PATTERN_RESEARCH_ADAPTER | False | False | False | False | False |
| OUTSIDE_BAR_BREAKOUT | BAR_PATTERN_BREAKOUTS | MISSING_REPORTS | RETEST_LATER | P2 | STANDALONE_ALPHA | False | EVIDENCE_REFRESH_REQUIRED | RETEST_ZERO | No tuning until adapter, ledger, OOS/WF, or role evidence is refreshed. | True | NOT_ASSESSED | NO_STANDARDIZED_REPORT;EXACT_CAUSAL_RULES_AND_LEDGER_MISSING | BUILD_OUTSIDE_BAR_PATTERN_RESEARCH_ADAPTER | False | False | False | False | False |
| RSI_MEAN_REVERSION | MEAN_REVERSION_RSI | NEEDS_LEDGER_ADAPTER | GOVERNANCE_BLOCKED | P1 | STANDALONE_ALPHA | False | BLOCKED | BLOCKED_ZERO | Governance/validity blocker must be repaired before tuning. | True | NOT_ASSESSED | LEGACY_SCRIPTS_WITHOUT_STANDARDIZED_ARENA_REPORT;NO_SYMBOL_LEVEL_COST_PROOF | BUILD_MEAN_REVERSION_RSI_ARENA_ADAPTER | False | False | False | False | False |
| OXFORDSTRAT_GAP | OXFORDSTRAT_PATTERNS | MISSING_REPORTS | RETEST_LATER | P2 | STANDALONE_ALPHA | False | EVIDENCE_REFRESH_REQUIRED | RETEST_ZERO | No tuning until adapter, ledger, OOS/WF, or role evidence is refreshed. | True | NOT_ASSESSED | EXACT_NON_PROPRIETARY_RULES_UNCONFIRMED;NO_FALSIFIABLE_REPORT | DEFINE_AND_TEST_OXFORDSTRAT_GAP | False | False | False | False | False |
| OXFORDSTRAT_ROSS_HOOK | OXFORDSTRAT_PATTERNS | MISSING_REPORTS | RETEST_LATER | P2 | STANDALONE_ALPHA | False | EVIDENCE_REFRESH_REQUIRED | RETEST_ZERO | No tuning until adapter, ledger, OOS/WF, or role evidence is refreshed. | True | NOT_ASSESSED | EXACT_NON_PROPRIETARY_RULES_UNCONFIRMED;NO_FALSIFIABLE_REPORT | DEFINE_AND_TEST_ROSS_HOOK | False | False | False | False | False |
| OXFORDSTRAT_SMASH_DAY | OXFORDSTRAT_PATTERNS | MISSING_REPORTS | RETEST_LATER | P2 | STANDALONE_ALPHA | False | EVIDENCE_REFRESH_REQUIRED | RETEST_ZERO | No tuning until adapter, ledger, OOS/WF, or role evidence is refreshed. | True | NOT_ASSESSED | EXACT_NON_PROPRIETARY_RULES_UNCONFIRMED;NO_FALSIFIABLE_REPORT | DEFINE_AND_TEST_SMASH_DAY | False | False | False | False | False |
| SECTOR_RELATIVE_STRENGTH_MOMENTUM | SECTOR_MOMENTUM | NEEDS_OOS_VALIDATION | ROLE_CANDIDATE_ONLY | P1 | DIVERSIFICATION_SLEEVE | True | ROLE_SPECIFIC_ONLY | ROLE_ONLY_SMALL | Only parameters intrinsic to the predeclared role hypothesis may vary. | False | HIGH_MISSING_VALIDATION | NO_UNTOUCHED_OOS;NO_WALKFORWARD;PIT_SECTOR_MEMBERSHIP_CAVEAT | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| NETWORK_MOMENTUM_MST | NETWORK_MOMENTUM | FUTURE_RESEARCH | ROLE_CANDIDATE_ONLY | P2 | STANDALONE_ALPHA | True | ROLE_SPECIFIC_ONLY | ROLE_ONLY_SMALL | Only parameters intrinsic to the predeclared role hypothesis may vary. | False | NOT_ASSESSED | MST_CONSTRUCTION_UNCONFIRMED;SECTOR_UNIVERSE_AND_CADENCE_UNCONFIRMED | NONE_BEFORE_SPEC_READER | False | False | False | False | False |
| FUTURE_PINESCRIPT_IMPORTS | FUTURE_PINESCRIPT_IMPORTS | FUTURE_RESEARCH | RETEST_LATER | P2 | STANDALONE_ALPHA | False | EVIDENCE_REFRESH_REQUIRED | RETEST_ZERO | No tuning until adapter, ledger, OOS/WF, or role evidence is refreshed. | True | NOT_ASSESSED | NO_IMPORTED_STRATEGY;CAUSALITY_AND_FILL_SEMANTICS_UNDEFINED | BUILD_PINESCRIPT_IMPORT_ADAPTER | False | False | False | False | False |
| FUTURE_PAPER_DERIVED_STRATEGIES | FUTURE_PAPER_DERIVED | FUTURE_RESEARCH | RETEST_LATER | P2 | STANDALONE_ALPHA | False | EVIDENCE_REFRESH_REQUIRED | RETEST_ZERO | No tuning until adapter, ledger, OOS/WF, or role evidence is refreshed. | True | NOT_ASSESSED | NO_SELECTED_PAPER;REPLICATION_CONTRACT_AND_DATA_LICENSE_UNDEFINED | SELECT_NEXT_PAPER_DERIVED_STRATEGY | False | False | False | False | False |

## Budgets

| budget_class | priority | eligible_state | max_variants | max_parameters | max_total_trials | max_runtime_warning | parameter_count_penalty_points_each_above_two | multiple_comparison_penalty_points_per_budget_multiple | hard_budget | override_requires_new_governance_spec | runner_implemented |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0_MEDIUM | P0 | RANK_READY_OR_WATCH | 20 | 3 | 60 | WARN_AT_30_MIN_PER_CANDIDATE | 2.0 | 4.0 | True | True | False |
| P1_MEDIUM_SMALL | P1 | RANK_READY_OR_WATCH | 12 | 3 | 36 | WARN_AT_20_MIN_PER_CANDIDATE | 2.5 | 4.5 | True | True | False |
| P2_SMALL | P2 | LOW_PRIORITY_RETAINED | 6 | 2 | 12 | WARN_AT_10_MIN_PER_CANDIDATE | 3.0 | 5.0 | True | True | False |
| ROLE_ONLY_SMALL | ANY | ROLE_CANDIDATE_ONLY | 4 | 2 | 8 | WARN_AT_10_MIN_PER_ROLE | 3.0 | 5.0 | True | True | False |
| RETEST_ZERO | ANY | RETEST_LATER | 0 | 0 | 0 | NO_RUN_ALLOWED | 0.0 | 0.0 | True | True | False |
| P3_DIAGNOSTIC | P3 | ARCHIVE_OR_REFERENCE | 0 | 0 | 0 | DIAGNOSTIC_ONLY | 0.0 | 0.0 | True | True | False |
| BLOCKED_ZERO | BLOCKED | GOVERNANCE_BLOCKED_OR_INVALID | 0 | 0 | 0 | NO_RUN_ALLOWED | 0.0 | 0.0 | True | True | False |

## Freeze discipline

| freeze_order | freeze_field | required_content | required | mutable_after_freeze |
| --- | --- | --- | --- | --- |
| 1 | FREEZE_CONFIG_ID | Stable id linking candidate, role, grid manifest, and selected trial. | True | False |
| 2 | FREEZE_PARAMETER_SET | Exact parameter names, values, count, and defaults. | True | False |
| 3 | FREEZE_DATA_CUTOFF | Last date visible during train/validation selection. | True | False |
| 4 | FREEZE_BENCHMARK_REFERENCES | Benchmark ids, versions, periods, and capital conventions. | True | False |
| 5 | FREEZE_ROLE_HYPOTHESIS | Standalone/filter/veto/exit/sizing/regime/sleeve role and causal contract. | True | False |
| 6 | FREEZE_EXECUTION_CONTRACT | Fill, costs, slippage, sizing, capital, exposure, and capacity. | True | False |
| 7 | FREEZE_UNIVERSE_AND_PIT | Universe snapshot, PIT status, corporate-action status, and source lineage. | True | False |
| 8 | FREEZE_SELECTION_SCORE | Validation score, penalties, tie-breaks, and runner version. | True | False |
| 9 | OOS_RUN_ONCE | Evaluate untouched OOS without changing the frozen record. | True | False |
| 10 | OOS_FAILURE_NEW_LINEAGE | Failure cannot be fixed in the same run; new hypothesis/version/freeze required. | True | False |

## Overfit controls

| penalty_id | penalty_rule | risk_dimension | penalty_applied_before_finalist_selection | missing_evidence_treatment |
| --- | --- | --- | --- | --- |
| PARAMETER_COUNT | 0 for <=2; 2.5 points per parameter above 2; hard review at 4; default block above 5. | Complexity | True | MAX_RELEVANT_PENALTY |
| GRID_SIZE | 0 within half-budget; 3 points above half; 8 points at full budget. | Search breadth | True | MAX_RELEVANT_PENALTY |
| TOTAL_TRIALS | 2 points per complete budget multiple including folds/seeds/roles. | Multiple comparisons | True | MAX_RELEVANT_PENALTY |
| NARROW_WINNING_MARGIN | 5 points when finalist beats runner-up by <5% of score scale. | Selection fragility | True | MAX_RELEVANT_PENALTY |
| UNSTABLE_OOS_WF | 5 WATCH; 15 BLOCK; no champion upgrade on BLOCK. | Temporal instability | True | MAX_RELEVANT_PENALTY |
| CONCENTRATION | 5 WATCH; 15 BLOCK based on predeclared symbol/trade/year thresholds. | Dependency risk | True | MAX_RELEVANT_PENALTY |
| FILL_COST_SENSITIVITY | 5 WATCH; 15 BLOCK when edge fails realistic alternate fill/cost. | Execution fragility | True | MAX_RELEVANT_PENALTY |
| SINGLE_WINDOW_SURVIVAL | 10 points when winner is profitable in only one validation/OOS window. | Window dependence | True | MAX_RELEVANT_PENALTY |
| TOP_TRADE_DEPENDENCY | 5 WATCH; 15 BLOCK when top-trade removal destroys edge. | Tail dependency | True | MAX_RELEVANT_PENALTY |
| PIT_OR_DATA_CAVEAT | 5 partial; 15 blocking PIT/corporate-action gap. | Data governance | True | MAX_RELEVANT_PENALTY |

## Low-priority treatment

| candidate_condition | allowed_budget | allowed_scope | governance_rule | candidate_deleted | large_budget_allowed | promotion_from_tuning_allowed |
| --- | --- | --- | --- | --- | --- | --- |
| UNDERPERFORMER_RETAINED | P2_SMALL | Standalone or role-specific bounded grid. | Never delete for benchmark underperformance. | False | False | False |
| ROLE_ONLY | ROLE_ONLY_SMALL | Tune only predeclared causal role settings. | No standalone-rule expansion. | False | False | False |
| WATCH_WITH_WEAK_OOS_WF | P2_SMALL | Evidence-building search only after freezeable contract. | Cannot receive P0/P1 budget. | False | False | False |
| GRADUATION | NEXT_PRIORITY_AFTER_RECERTIFICATION | Improve OOS/WF/stress without leakage or budget breach. | Separate registry/gate recertification required. | False | False | False |
| FAILED_SMALL_BUDGET | ZERO_UNTIL_NEW_HYPOTHESIS | Retain result and failure reason. | No immediate larger budget. | False | False | False |
| BENCHMARK_UNDERPERFORMANCE | NO_DELETION | Priority demotion or role reassignment. | Candidate identity and trials remain stored. | False | False | False |

Benchmark underperformance never deletes a reproducible candidate. Search
budget remains deliberately small until evidence improves.

## Readiness

| spec_created | candidate_count | tuning_eligibility_defined | priority_budget_policy_defined | parameter_grid_policy_defined | train_validation_oos_defined | freeze_protocol_defined | overfit_penalty_defined | low_priority_retention_supported | full_trial_reporting_required | promotion_eligible | tiny_paper_allowed | production_allowed | live_router_allowed | final_tuning_spec_label | exact_next_task | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| True | 28 | True | True | True | True | True | True | True | True | False | False | False | False | META_ARENA_CONTROLLED_TUNING_RUNNER_SPEC_READY | BUILD_META_ARENA_CONTROLLED_TUNING_ELIGIBILITY_READER | 2026-06-23T00:44:23 |

## Exact next task

`BUILD_META_ARENA_CONTROLLED_TUNING_ELIGIBILITY_READER`

## Hard warning

**Specification only. No tuning, grid enumeration, candidate-rule mutation, tiny paper, production routing, live trading, broker execution, or runtime mutation is authorized.**
