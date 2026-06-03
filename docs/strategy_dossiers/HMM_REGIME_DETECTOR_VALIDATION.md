# HMM Regime Detector Validation

Report/audit only. No live trading, order placement, broker/execution calls, production JSON mutation, `paper_trades.json`, `master_regime.json`, or `approved_universe.json` mutation was performed.

## Executive Verdict
- Final HMM role decision: **SHADOW_ONLY**
- Hard gate status: **HARD_GATE_BLOCKED**
- Reason: Freshness or central data-integrity gate is not promotable.
- Freshness: `STALE` / `WARN_STALE` / promotable `False`
- Integrity: `FAIL` / promotable `False`
- Leakage: `LEAKAGE_WARN`
- Switching stability: `STABILITY_WARN`

## Benchmark Impact Under Current Governance
- HMM return: `306.5961`%
- HMM max drawdown: `-20.8283`%
- NIFTY reference: `193.39`%
- Raw Old Pool A reference: `251.4`%
- Old Pool A 20% haircut reference: `201.12`%
- Old Pool A 25% haircut reference: `188.55`%
- Old Pool A top-10 removal reference: `82.0`%

The HMM result is strong versus the required benchmark set, but it is not promotion evidence while HMM freshness and central data integrity are non-promotable.

## Switching / Stability
- Allocation posture switches: `202`
- Average posture duration: `6.4286` trading days
- Short posture runs under 5D: `134`
- Whipsaw proxy rate: `10.27`%

## Current HMM Posture
- Date: `2026-05-27`
- Semantic label: `HIGH_VOL_STRESS`
- Posture: `RISK_OFF`
- Recommended status: `RISK_OFF_CONFIRMED`
- Recovery probation supported: `False`

## Allowed HMM Permissions
- `annotate_regime_only`
- `dashboard_warning_only`
- `shadow_router_simulation_only`

## Forbidden HMM Permissions
- `no_direct_buy_sell`
- `no_broker_call`
- `no_hard_gate`
- `no_production_mutation`
- `no_paper_trades_mutation`
- `no_master_regime_mutation`
- `no_approved_universe_mutation`
- `no_override_pre_execution_stale_validator`
- `no_override_central_data_integrity_checklist`

## Full Metric Table
| section | metric | value |
| --- | --- | --- |
| freshness | freshness_status | STALE |
| freshness | freshness_gate | WARN_STALE |
| freshness | latest_data_date | 2026-05-22 |
| freshness | as_of_date | 2026-06-03 |
| freshness | promotable | False |
| freshness | promotion_status | NOT_PROMOTABLE_DUE_TO_STALE_DATA |
| freshness | reason_codes | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| integrity | integrity_status | FAIL |
| integrity | promotable | False |
| integrity | module_status_label | DATA_INTEGRITY_FAIL \| RESEARCH_ONLY_NOT_PROMOTABLE |
| integrity | reason_codes | PROMOTION_BLOCKED_DATA_INTEGRITY\|SPLIT_RISK\|ADJUSTED_OHLCV_ASSUMPTION\|DIVIDEND_NOT_REPLAYED\|SYMBOL_CHANGE_RISK\|DELISTED_SYMBOL_RISK\|SURVIVORSHIP_BIAS_RISK\|POINT_IN_TIME_UNSAFE\|CLOSE_EXECUTION_NOT_PROVEN\|COST_MODEL_INCOMPLETE\|RESEARCH_ONLY_NOT_PROMOTABLE |
| integrity | unresolved_blockers | freshness_gate=WARN_STALE; freshness_status=STALE; promotion_status=NOT_PROMOTABLE_DUE_TO_STALE_DATA; latest=2026-05-22. \| overall_guard_status=WARN; critical_blockers=nan. \| dividend_treatment=INHERITS_OLD_POOL_A_AND_DEFENSIVE_ASSUMPTIONS; promotion_impact=PARTIAL_INHERITED_ASSUMPTION. \| HMM inherits Old Pool A/Defensive Sleeve assumptions and its persisted posture chain is stale. |
| integrity | benchmark_policy_version | BENCHMARK_GOVERNANCE_2026_06_03 |
| integrity | old_pool_a_status | PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS |
| integrity | old_pool_a_haircut_reference | REQUIRED_20-25%_UNTIL_PIT_EVIDENCE_CLEARS |
| leakage | leakage_status | LEAKAGE_WARN |
| leakage | leakage_source_statuses | PASS_BY_CODE_INSPECTION\|PASS_BY_CODE_INSPECTION\|PASS_BY_CODE_INSPECTION\|PASS_BY_CODE_INSPECTION\|UNKNOWN_NEEDS_PERSISTED_CURVE |
| leakage | evidence | Persistence report confirms train-only, train-scaler, no future-return state naming, and no future recovery confirmation. |
| switching_stability | stability_status | STABILITY_WARN |
| switching_stability | daily_rows | 1305 |
| switching_stability | allocation_posture_switches | 202 |
| switching_stability | short_posture_runs_lt5d | 134 |
| switching_stability | average_posture_duration_days | 6.4286 |
| switching_stability | whipsaw_rate_pct | 10.27 |
| switching_stability | posture_counts | {"FULL_RISK": 416, "RISK_OFF": 410, "DEFENSIVE_TILT": 301, "PARTIAL_RISK": 178} |
| switching_stability | first_persisted_date | 2021-02-01 |
| switching_stability | last_persisted_date | 2026-05-15 |
| benchmark_impact | hmm_total_return_pct | 306.5961 |
| benchmark_impact | hmm_max_drawdown_pct | -20.8283 |
| benchmark_impact | nifty_return_pct | 193.39 |
| benchmark_impact | raw_old_pool_a_return_pct | 251.4 |
| benchmark_impact | old_pool_a_20pct_haircut_return_pct | 201.12 |
| benchmark_impact | old_pool_a_25pct_haircut_return_pct | 188.55 |
| benchmark_impact | old_pool_a_top10_removed_return_pct | 82.0 |
| benchmark_impact | beats_nifty | True |
| benchmark_impact | beats_raw_old_pool_a | True |
| benchmark_impact | beats_old_pool_a_20pct_haircut | True |
| benchmark_impact | beats_old_pool_a_25pct_haircut | True |
| benchmark_impact | beats_top_winner_stress | True |
| benchmark_impact | benchmark_policy_version | BENCHMARK_GOVERNANCE_2026_06_03 |
| current_posture | latest_hmm_date | 2026-05-27 |
| current_posture | semantic_label | HIGH_VOL_STRESS |
| current_posture | posture | RISK_OFF |
| current_posture | posture_scaler | 0.0 |
| current_posture | recovery_score | 1.0 |
| current_posture | current_posture_freshness | FRESH |
| current_posture | posture_stale | True |
| current_posture | recommended_status | RISK_OFF_CONFIRMED |
| current_posture | recovery_probation_supported | False |
| current_posture | pool_a_shadow_only | True |
| decision | final_role_decision | SHADOW_ONLY |
| decision | hard_gate_status | HARD_GATE_BLOCKED |
| decision | reason | Freshness or central data-integrity gate is not promotable. |
| decision | hard_gate_allowed | False |

## Next Required Fix
Refresh the HMM chain through current data, rerun central freshness/data-integrity checks, and rerun this validation. Only then reconsider advisor/scaler status. HMM must still remain blocked from hard-gate authority.

