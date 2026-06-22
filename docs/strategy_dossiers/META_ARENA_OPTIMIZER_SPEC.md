# Meta-Arena Optimizer Specification

## Verdict

`META_ARENA_OPTIMIZER_SPEC_READY_LOW_PRIORITY_RETENTION_INCLUDED`

This is a specification, not an optimizer implementation.

## Non-negotiable philosophy

Underperformance is not deletion. A candidate may remain as low-priority
standalone research, a filter, veto, exit, defensive sleeve, diversification
module, regime helper, or diagnostic reference. Only structurally invalid,
leaking, irreproducible, or logically unusable evidence reaches
`REJECTED_INVALID`.

## Lifecycle

| lifecycle_order | state | definition | minimum_entry_evidence | normal_next_state | rank_eligible | search_budget_allowed | current_candidate_count | deletion_allowed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | RAW_IDEA | Idea recorded without a falsifiable adapter contract. | Define causal rules and data contract. | NEEDS_ADAPTER | False | True | 3 | False |
| 2 | NEEDS_ADAPTER | Rules exist but no standard Arena adapter exists. | Build deterministic research adapter. | ADAPTER_BUILT | False | True | 7 | False |
| 3 | ADAPTER_BUILT | Adapter runs but evidence stack is incomplete. | Create ledger, cost, and validation evidence. | NEEDS_LEDGER | False | True | 0 | False |
| 4 | NEEDS_LEDGER | No reproducible symbol/order-level ledger. | Build trade and child-order ledgers. | NEEDS_COST_PROOF | False | True | 1 | False |
| 5 | NEEDS_COST_PROOF | Ledger exists without verified costs/slippage. | Apply universal cost and fill contracts. | NEEDS_OOS_WF | False | True | 0 | False |
| 6 | NEEDS_OOS_WF | Costed result lacks untouched OOS or walk-forward proof. | Freeze configuration and validate. | RANK_READY_SHADOW | False | True | 1 | False |
| 7 | RANK_READY_SHADOW | Minimum research governance passes; shadow ranking allowed. | Benchmark and monitor without deployment. | WATCH_ALTERNATE | True | True | 5 | False |
| 8 | WATCH_ALTERNATE | Useful alternate with material caveats. | Accumulate evidence or test a bounded role. | RANK_READY_SHADOW | False | True | 3 | False |
| 9 | LOW_PRIORITY_RETAINED | Below-priority but reproducible/useful candidate. | Retest only under a bounded budget or role hypothesis. | ROLE_CANDIDATE_ONLY | False | True | 2 | False |
| 10 | ROLE_CANDIDATE_ONLY | Standalone case is weak; a causal supporting role is plausible. | Run role-specific incremental-value test. | WATCH_ALTERNATE | False | True | 0 | False |
| 11 | DIAGNOSTIC_REFERENCE | Benchmark, oracle, or diagnostic not eligible to deploy. | Preserve as a comparison reference. | DIAGNOSTIC_REFERENCE | False | False | 2 | False |
| 12 | GOVERNANCE_BLOCKED | Known PIT, leakage, fill, concentration, or validity blocker. | Repair blocker before ranking. | NEEDS_OOS_WF | False | False | 4 | False |
| 13 | ARCHIVE_ONLY | Historical evidence retained without current execution authority. | Preserve reproducibility; no active search budget. | ARCHIVE_ONLY | False | False | 0 | False |
| 14 | REJECTED_INVALID | Structurally invalid, leaking, irreproducible, or logically unusable. | Retain rejection record; no retest without a new contract. | REJECTED_INVALID | False | False | 0 | True |

## Benchmark gates

| candidate_role | benchmark_set | qualification_gate | underperformance_treatment | allowed_outcome | underperformance_deletes_candidate | invalid_or_leaking_override |
| --- | --- | --- | --- | --- | --- | --- |
| STANDALONE_ALPHA | NIFTY;OLD_POOL_A;V0_8_SIMPLE_CORE;V0_8_CORE_PLUS_LOWVOL;CURRENT_ARENA_RANKER | Positive costed edge plus acceptable DD, OOS/WF, stress, concentration, fill, and PIT evidence. | Return/DD efficiency and robustness may qualify even below the champion. | RANK_READY_SHADOW or WATCH_ALTERNATE | False | GOVERNANCE_BLOCKED_OR_REJECTED_INVALID |
| LOW_DD_OR_DEFENSIVE_SLEEVE | CURRENT_CHAMPION_DD;NIFTY_DD;PORTFOLIO_STRESS | Material DD, worst-trade, stress, or capital-efficiency improvement. | Lower return is acceptable when defensive value is measured and repeatable. | WATCH_ALTERNATE or LOW_PRIORITY_RETAINED | False | GOVERNANCE_BLOCKED_OR_REJECTED_INVALID |
| CONFIRMATION_FILTER | BASE_STRATEGY_UNFILTERED | Improves OOS robustness, trade quality, or DD while preserving a predefined return floor. | Suggested return-preservation floor 75%; report sensitivity at 60/75/90%. | ROLE_CANDIDATE_ONLY or WATCH_ALTERNATE | False | GOVERNANCE_BLOCKED_OR_REJECTED_INVALID |
| VETO_FILTER | BASE_STRATEGY_UNFILTERED | Skipped losses exceed skipped winners and OOS/DD improves. | Must report admitted/skipped trades and skipped-trade opportunity cost. | ROLE_CANDIDATE_ONLY or WATCH_ALTERNATE | False | GOVERNANCE_BLOCKED_OR_REJECTED_INVALID |
| EXIT_OVERLAY | BASE_STRATEGY_ORIGINAL_EXIT | Improves DD/worst trade/OOS without excessive return destruction. | Suggested return-preservation floor 75%; harmful overlays remain documented. | ROLE_CANDIDATE_ONLY or LOW_PRIORITY_RETAINED | False | GOVERNANCE_BLOCKED_OR_REJECTED_INVALID |
| REGIME_OR_SIZING_HELPER | BASE_ROUTER_OR_CONSTANT_SIZE | Improves routing precision, exposure efficiency, tail loss, or regime robustness. | No standalone benchmark-beating requirement. | ROLE_CANDIDATE_ONLY | False | GOVERNANCE_BLOCKED_OR_REJECTED_INVALID |
| DIAGNOSTIC_REFERENCE | RELEVANT_ARENA_CANDIDATES | Provides reproducible context, upper/lower bound, or market baseline. | Never rank or deploy hindsight or non-causal diagnostics. | DIAGNOSTIC_REFERENCE | False | GOVERNANCE_BLOCKED_OR_REJECTED_INVALID |

## Tuning discipline

| step_order | protocol_step | rule | required_record | violation_effect | engine_executes_tuning |
| --- | --- | --- | --- | --- | --- |
| 1 | PREDECLARE_GRID | Parameters and bounds fixed before train results. | All tried variants must be registered. | BLOCK if undeclared parameter appears. | False |
| 2 | SEARCH_BUDGET | P0/P1/P2/P3 maximum configurations: 20/12/6/2. | Count configurations, parameters, seeds, and folds. | BLOCK when budget exceeded without new protocol. | False |
| 3 | PARAMETER_COUNT | Target <=3 tuned parameters; hard review at 4; default block above 5. | Apply parameter-count and interaction penalties. | HIGH_OVERFIT_RISK above review threshold. | False |
| 4 | DATA_SPLIT | Separate train, validation, and untouched OOS by time. | No random leakage across dates or symbols. | BLOCK on overlap. | False |
| 5 | WINNER_FREEZE | Freeze rule, parameters, fills, costs, universe, and timestamp before final OOS. | Store immutable research contract hash later. | BLOCK if freeze evidence missing. | False |
| 6 | NO_FULL_SAMPLE_TUNING | Full sample may describe, never select. | Selection must use train/validation only. | BLOCK on full-sample winner selection. | False |
| 7 | NO_OOS_RETUNING | Observed OOS cannot trigger parameter changes in the same certification. | New hypothesis requires new version and new freeze. | RESET evidence lineage. | False |
| 8 | REPORT_ALL_TRIALS | Publish every attempted configuration and failure. | No winner-only reporting. | BLOCK readiness if trial ledger incomplete. | False |
| 9 | FIXED_EXECUTION | Costs, slippage, fill scenarios, and position constraints predeclared. | No winner-specific execution assumptions. | BLOCK on inconsistent execution. | False |
| 10 | FINALIST_PROSPECTIVE_MONITOR | Finalists accumulate post-freeze trades/days/months/regime events. | Champion upgrade requires untouched evidence. | WATCH until threshold met. | False |

## Combination phases

| phase | phase_name | entry_requirements | search_scope | survivor_gate | prohibited_behavior | brute_force_all_candidates | low_priority_budget | engine_implemented |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | PAIRS | Two candidates with compatible contracts/ledgers. | P0/P1 pairs first; bounded P2 role pairs. | Incremental OOS/DD/diversification value. | Do not advance harmful or duplicate-edge pairs. | False | SMALL_ROLE_HYPOTHESIS_BUDGET | False |
| B | TRIPLES | Only survivors from Phase A. | Top pair plus one distinct role candidate. | Adds robust value beyond best pair. | No direct all-candidate triple search. | False | SMALL_ROLE_HYPOTHESIS_BUDGET | False |
| C | ROLE_BASED_ROUTERS | Validated role hypothesis and causal state available at decision time. | Entry/filter/veto/exit/sizing/regime permutations. | Improves routing precision and OOS robustness. | No hindsight oracle routing. | False | SMALL_ROLE_HYPOTHESIS_BUDGET | False |
| D | CAPITAL_ALLOCATION_BLENDS | Common-period returns, ledgers, costs, and exposure contracts. | Coarse predeclared weight grid only. | Portfolio DD/efficiency/diversification improvement. | No continuous optimizer until later governance. | False | SMALL_ROLE_HYPOTHESIS_BUDGET | False |
| E | REGIME_CONDITIONED_ROUTING | Frozen regime model and post-freeze evaluation. | Only prior phase survivors. | Stable regime-specific improvement. | No full-sample regime selection. | False | SMALL_ROLE_HYPOTHESIS_BUDGET | False |

## Scoring

| score_component | max_points | direction | measurement | role_aware | missing_evidence_default | rank_from_in_sample_only |
| --- | --- | --- | --- | --- | --- | --- |
| NET_RETURN | 10 | BONUS | Costed return normalized to role-aware benchmark. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| CAGR | 5 | BONUS | Annualized costed growth. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| DRAWDOWN | 12 | BONUS | Lower absolute DD scores higher. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| RETURN_DD_EFFICIENCY | 10 | BONUS | Net return divided by absolute DD. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| OOS_STABILITY | 12 | BONUS | Profitable/stable untouched windows. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| WF_STABILITY | 10 | BONUS | Profitable/stable fixed-rule WF windows. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| STRESS_SURVIVAL | 10 | BONUS | Preservation under predeclared stresses. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| CONCENTRATION_PENALTY | 6 | PENALTY | Symbol/trade/year/sector/regime dependence. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| COST_DRAG_PENALTY | 5 | PENALTY | Turnover and execution-cost burden. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| FILL_REALISM_PENALTY | 5 | PENALTY | Open/close sensitivity and impossible fills. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| PIT_PENALTY | 7 | PENALTY | Universe/corporate-action evidence gaps. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| OVERFIT_PENALTY | 10 | PENALTY | Search size, parameter count, and multiple comparisons. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| ROLE_USEFULNESS_BONUS | 8 | BONUS | Measured incremental role value. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| DIVERSIFICATION_BONUS | 8 | BONUS | Marginal portfolio efficiency and low correlation. | True | ZERO_BONUS_OR_MAX_PENALTY | False |
| LOW_PRIORITY_RETENTION_SCORE | 4 | BONUS | Reproducibility plus plausible future value. | True | ZERO_BONUS_OR_MAX_PENALTY | False |

## Roadmap

| version | phase | scope | status | exit_next_task | live_trading_allowed |
| --- | --- | --- | --- | --- | --- |
| v0.1 | SPEC_ONLY | Current lifecycle, gates, protocols, scoring, and controls. | READY | BUILD_META_ARENA_STANDALONE_BENCHMARK_GATE_RUNNER | False |
| v0.2 | STANDALONE_BENCHMARK_GATE_RUNNER | Read-only role-aware standalone benchmark evaluation. | NEXT | BUILD_META_ARENA_CONTROLLED_TUNING_RUNNER | False |
| v0.3 | CONTROLLED_TUNING_RUNNER | Bounded grids, split discipline, freeze, and trial ledger. | FUTURE | BUILD_META_ARENA_PAIRWISE_COMBINATION_RUNNER | False |
| v0.4 | PAIRWISE_COMBINATION_RUNNER | Priority-aware pairs with survivor gating. | FUTURE | BUILD_META_ARENA_ROLE_PERMUTATION_RUNNER | False |
| v0.5 | ROLE_PERMUTATION_RUNNER | Causal filter/veto/exit/sizing/regime tests. | FUTURE | BUILD_META_ARENA_META_RANKER_DASHBOARD | False |
| v0.6 | META_RANKER_AND_DASHBOARD | Role-aware scores, audit trail, and read-only panel. | FUTURE | BUILD_META_ARENA_PROSPECTIVE_MONITOR_INTEGRATION | False |
| v0.7 | PROSPECTIVE_MONITOR_INTEGRATION | Finalist freezes and post-freeze evidence tracking. | FUTURE | RECERTIFY_META_ARENA_ENGINE | False |

## Readiness

| spec_created | candidate_count | low_priority_retention_supported | benchmark_underperformance_deletes_candidate | tuning_protocol_defined | combination_protocol_defined | role_protocol_defined | overfit_controls_defined | promotion_eligible | tiny_paper_allowed | production_allowed | live_router_allowed | final_meta_arena_spec_label | exact_next_task | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| True | 28 | True | False | True | True | True | True | False | False | False | False | META_ARENA_OPTIMIZER_SPEC_READY_LOW_PRIORITY_RETENTION_INCLUDED | BUILD_META_ARENA_STANDALONE_BENCHMARK_GATE_RUNNER | 2026-06-23T00:15:15 |

## Exact next task

`BUILD_META_ARENA_STANDALONE_BENCHMARK_GATE_RUNNER`

## Hard warning

**Specification only. This does not authorize live trading, broker execution, tiny paper, production routing, tuning runs, combination searches, or runtime mutation.**
