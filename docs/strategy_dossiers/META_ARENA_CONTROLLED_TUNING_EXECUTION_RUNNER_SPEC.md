# Meta-Arena Controlled Tuning Execution Runner Specification

## Verdict

`META_ARENA_CONTROLLED_TUNING_EXECUTION_RUNNER_SPEC_READY`

This document specifies a future research runner. It does not execute tuning.

## Contract

| contract_id | contract_rule | required | enforcement | current_spec_executes |
| --- | --- | --- | --- | --- |
| RUNNER_MODE | RESEARCH_ONLY_CONTROLLED_TUNING | True | Future runner cannot expose broker/live/runtime capabilities. | False |
| MANIFEST_MEMBERSHIP | Trial must exist exactly in dry-run enumerated ledger. | True | Unknown trial ids abort. | False |
| FREEZE_VALIDATION | Freeze id and canonical identity must pass validator. | True | Invalid freeze aborts. | False |
| BUDGET_COMPLIANCE | Candidate variants/trials remain within eligibility budget. | True | Budget excess aborts before loading strategy. | False |
| DRY_RUN_EXECUTION_FLAG | Dry-run execution_allowed remains False. | True | Future research harness uses a separate internal evaluation permission; source row is never rewritten. | False |
| RESEARCH_EVALUATION_PERMISSION | Future harness may evaluate only after clean preflight and new run_id. | False | Not enabled by this specification. | False |
| PERMISSION_INVARIANT | Promotion/tiny/production/live remain False in every input/result. | True | Any true value aborts. | False |
| NO_RULE_MUTATION | Frozen parameter set may be loaded; strategy semantics cannot change. | True | Rule mutation requires a new adapter/spec lineage. | False |
| NO_CHAMPION_SELECTION | Execution output may flag rank/watch candidates but cannot replace champion. | True | Separate Arena recertification required. | False |
| OUTPUT_ISOLATION | Each future run writes to a new research run_id directory. | True | Existing frozen runs cannot be overwritten. | False |

## Preflight

| check_order | preflight_check | pass_condition | abort_code | mandatory | current_spec_check_only |
| --- | --- | --- | --- | --- | --- |
| 1 | FREEZE_VALIDATOR_PRESENT | Validator readiness exists and label matches. | FREEZE_VALIDATION_FAILED | True | True |
| 2 | ZERO_FREEZE_VIOLATIONS | total_violations_count equals zero. | FREEZE_VALIDATION_FAILED | True | True |
| 3 | GRID_MANIFEST_MEMBERSHIP | Trial/freeze/parameter/window tuple exists in dry-run ledger. | MISSING_DATA | True | True |
| 4 | BUDGET_COMPLIANT | Variant and trial totals remain within assignment. | BUDGET_EXCEEDED | True | True |
| 5 | OOS_MUTATION_GUARDS_FALSE | All OOS-retuning and post-OOS mutation flags are false. | OOS_RETUNING_TRUE | True | True |
| 6 | DEPLOYMENT_PERMISSIONS_FALSE | Promotion/tiny/production/live flags are false. | LIVE_PERMISSION_TRUE_OR_EQUIVALENT | True | True |
| 7 | REQUIRED_SOURCES_PRESENT | Adapter, data, ledger, cost, eligibility, and freeze sources exist. | MISSING_DATA | True | True |
| 8 | ADAPTER_PRESENT | Candidate adapter and causal contract are available. | MISSING_DATA | True | True |
| 9 | LEDGER_PRESENT | Trade/child-order ledger contracts are available. | MISSING_LEDGER | True | True |
| 10 | COST_MODEL_PRESENT | Verified costs and declared slippage are available. | MISSING_COST_MODEL | True | True |
| 11 | RUNTIME_MUTATION_STATIC_SCAN | Planned imports/paths exclude runtime/live/broker/state targets. | RUNTIME_STATE_MUTATION_RISK | True | True |
| 12 | OUTPUT_RUN_ID_UNIQUE | Output directory does not already contain a frozen run. | OUTPUT_OVERWRITE_RISK | True | True |
| 13 | SOURCE_HASHES_STABLE | Input hashes match preflight inventory for entire run. | MISSING_DATA | True | True |
| 14 | NO_SOURCE_REPORT_WRITE | All source report paths remain read-only. | RUNTIME_STATE_MUTATION_RISK | True | True |

## Lifecycle

| lifecycle_order | stage | required_action | allowed_transition | oos_retuning_allowed | grid_replacement_allowed | champion_replacement_allowed |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | PREFLIGHT | Validate run id, manifests, freezes, budgets, sources, permissions, and output isolation. | ABORTED or PREFLIGHT_PASSED | False | False | False |
| 2 | LOAD_CANDIDATE | Load read-only adapter and causal contract. | CANDIDATE_LOADED | False | False | False |
| 3 | LOAD_FROZEN_PARAMETERS | Load exact parameter_json without mutation. | PARAMETERS_FROZEN | False | False | False |
| 4 | VERIFY_WINDOWS | Revalidate train/validation/OOS boundaries. | WINDOWS_VERIFIED | False | False | False |
| 5 | TRAIN_EVALUATION | Evaluate frozen config on train only. | TRAIN_RECORDED | False | False | False |
| 6 | VALIDATION_EVALUATION | Evaluate frozen config on validation only. | VALIDATION_RECORDED | False | False | False |
| 7 | SELECT_FROM_TRAIN_VALIDATION | Apply declared score/penalties using train and validation only. | SELECTED_FOR_OOS or NOT_SELECTED | False | False | False |
| 8 | FINALIST_FREEZE | Persist selected config, benchmark, role, execution, data cutoff, and score. | FINALIST_FROZEN | False | False | False |
| 9 | OOS_EVALUATION | Run untouched OOS exactly once after finalist freeze. | OOS_RECORDED | False | False | False |
| 10 | WF_STRESS_EVALUATION | Run frozen config through WF/stress/cost/fill/concentration checks. | ROBUSTNESS_RECORDED | False | False | False |
| 11 | RECORD_ALL_TRIALS | Publish winners, losers, failures, aborts, and non-selected variants. | TRIAL_LEDGER_COMPLETE | False | False | False |
| 12 | READINESS_REPORT | Emit research-only readiness with all permissions false. | RUN_COMPLETE_RESEARCH_ONLY | False | False | False |

## OOS discipline

| policy_id | policy_rule | mandatory | oos_retuning_allowed |
| --- | --- | --- | --- |
| OOS_ROLE | Untouched final evaluation after finalist freeze. | True | False |
| OOS_RUN_COUNT | At most one OOS evaluation per freeze lineage. | True | False |
| OOS_RETURN | Report costed oos_return. | True | False |
| OOS_DD | Report oos_dd. | True | False |
| OOS_STATUS | Report PASS/WATCH/BLOCK using predeclared thresholds. | True | False |
| OOS_FAILURE_REASON | Required when status is WATCH/BLOCK or run aborts. | True | False |
| NO_OOS_RETUNING_ASSERTION | Must be True for every result. | True | False |
| OOS_FAILURE_EFFECT | No same-lineage repair; create new hypothesis/version/grid/freeze. | True | False |
| POST_OOS_GRID_MUTATION | Always prohibited. | True | False |
| CHAMPION_UPGRADE | Never authorized by execution runner output. | True | False |

## Abort rules

| abort_code | trigger | severity | required_action | must_block_future_execution |
| --- | --- | --- | --- | --- |
| LIVE_PERMISSION_TRUE | Any live_router_allowed flag is true. | CRITICAL | Abort before candidate load. | True |
| PRODUCTION_PERMISSION_TRUE | Any production_allowed flag is true. | CRITICAL | Abort before candidate load. | True |
| TINY_PAPER_PERMISSION_TRUE | Any tiny_paper_allowed flag is true. | CRITICAL | Abort before candidate load. | True |
| OOS_RETUNING_TRUE | OOS retuning or post-OOS mutation is allowed. | CRITICAL | Abort run and invalidate lineage. | True |
| FREEZE_VALIDATION_FAILED | Freeze readiness missing, violated, or identity mismatch. | CRITICAL | Abort affected run. | True |
| BUDGET_EXCEEDED | Variants/trials exceed assigned hard budget. | CRITICAL | Abort before evaluation. | True |
| MISSING_LEDGER | Required trade/child-order ledger missing. | CRITICAL | Abort candidate. | True |
| MISSING_COST_MODEL | Verified cost/slippage contract missing. | CRITICAL | Abort candidate. | True |
| MISSING_DATA | Required data/source/hash missing or changed. | CRITICAL | Abort candidate or run. | True |
| RUNTIME_STATE_MUTATION_RISK | Import/path/static scan indicates runtime/live/state write risk. | CRITICAL | Abort entire run. | True |
| OUTPUT_OVERWRITE_RISK | run_id output folder already exists or contains frozen artifacts. | CRITICAL | Require new run_id. | True |
| GRID_MANIFEST_MISMATCH | Trial is not exactly in dry-run manifest. | CRITICAL | Abort trial. | True |
| INCOMPLETE_TRIAL_LEDGER | Any attempted trial is omitted from report. | BLOCK | Readiness false; preserve outputs. | True |
| SOURCE_HASH_DRIFT | Input changes after preflight. | CRITICAL | Abort and create new run. | True |

## Permission guards

| permission | required_value | violation_effect | mutable_by_execution_runner |
| --- | --- | --- | --- |
| promotion_eligible | False | CRITICAL_ABORT | False |
| tiny_paper_allowed | False | CRITICAL_ABORT | False |
| production_allowed | False | CRITICAL_ABORT | False |
| live_router_allowed | False | CRITICAL_ABORT | False |
| orders_allowed | False | CRITICAL_ABORT | False |
| broker_calls_allowed | False | CRITICAL_ABORT | False |
| runtime_mutation_allowed | False | CRITICAL_ABORT | False |
| source_report_mutation_allowed | False | CRITICAL_ABORT | False |
| champion_replacement_allowed | False | CRITICAL_ABORT | False |
| oos_retuning_allowed | False | CRITICAL_ABORT | False |

## Readiness

| spec_created | freeze_validator_pass_required | dry_run_grid_required | preflight_abort_conditions_defined | trial_lifecycle_defined | train_validation_policy_defined | oos_policy_defined | result_schema_defined | audit_trail_defined | permission_guards_defined | promotion_eligible | tiny_paper_allowed | production_allowed | live_router_allowed | orders_allowed | broker_calls_allowed | runtime_mutation_allowed | final_execution_spec_label | exact_next_task | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| True | True | True | True | True | True | True | True | True | True | False | False | False | False | False | False | False | META_ARENA_CONTROLLED_TUNING_EXECUTION_RUNNER_SPEC_READY | BUILD_META_ARENA_TUNING_PREFLIGHT_ONLY_RUNNER | 2026-06-23T01:25:13 |

## Exact next task

`BUILD_META_ARENA_TUNING_PREFLIGHT_ONLY_RUNNER`

## Hard warning

**Specification only. No tuning, backtest, optimizer trial, OOS evaluation, strategy-rule mutation, champion selection, order placement, broker call, runtime mutation, tiny paper, production routing, or live trading is authorized.**
