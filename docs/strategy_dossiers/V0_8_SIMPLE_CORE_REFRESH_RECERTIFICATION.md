# V0.8 Simple Core Refresh Recertification

Research-only freshness/data-integrity recertification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, runtime dashboard state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final label: `SHADOW_ONLY_WITH_STALE_WARNING`
- Dashboard shadow allowed: `True`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Hard warning: `This does not authorize live trading, broker execution, tiny paper, or production routing.`

## What Changed Since V0.8 Governance Certification
This recertification narrows the scope to V0.8 Simple Core only. Pool B, Low-Vol, full-system aggregate promotion effects, live router, executor, and tiny paper are explicitly excluded. The prior governance label is refined to a Simple Core shadow-display decision based on the latest local evidence.

## Freshness Status
- Result: `WARN_STALE`
- Warning rows: `24`
- Blocking rows: `0`

| component | simple_core_component | file_path | latest_data_date | expected_latest_market_date | freshness_status | stale_affects_shadow_only_display | stale_blocks_recertification | source_gate | source_reason_codes | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OLD_POOL_A_CHAMPION | OLD_POOL_A_REFERENCE | reports\pool_a_champion_adapter\old_pool_a_champion_replay_equity_curve.csv | 2026-04-30 | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Exact replay exists, but PIT universe/survivorship and corporate-action verification remain promotion blockers. |
| OLD_POOL_A_TRADES | OLD_POOL_A_REFERENCE | reports\pool_a_champion_adapter\old_pool_a_champion_replay_trades.csv | 2026-03-30 | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Useful for audit trace; promotion still needs corporate-action and PIT evidence. |
| HMM_3_TRAIN_EXPANDING | HMM_SCALER | reports\hmm_regime\hmm_3_train_expanding_daily_posture.csv | 2026-05-15 | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Persisted daily posture exists; current HMM posture is RISK_OFF and leakage/freshness must stay monitored. |
| HMM_CURRENT_POSTURE | HMM_SCALER | reports\hmm_regime\hmm_current_posture.csv | 2026-05-27 | 2026-06-03 | FRESH | False | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Latest posture report exists and is used for shadow/recovery context only. |
| DEFENSIVE_SLEEVE_GOLD | DEFENSIVE_SLEEVE | reports\full_system_replay\gold_benchmark_cache.csv | 2026-05-28 | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Report-local cache is present; dividend/corporate-action handling not fully proven. |
| DEFENSIVE_SLEEVE_BHARAT_BOND | DEFENSIVE_SLEEVE | reports\full_system_replay\bharat_bond_benchmark_cache.csv | 2026-05-28 | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Report-local cache is present; dividend/corporate-action handling not fully proven. |
| NIFTY_BENCHMARK | SIMPLE_CORE_COMBINER | reports\full_system_replay\nifty_benchmark_cache.csv | 2026-05-27 | 2026-06-03 | FRESH | False | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Report-local benchmark cache exists and freshness guard is passing. |
| COST_MODEL | SIMPLE_CORE_COMBINER | reports\full_system_replay\full_system_v0_8_cost_adjusted_summary.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Cost model is useful for research but remains approximate rather than broker-ledger exact. |
| old_pool_a_shadow_baseline_certification_summary | OLD_POOL_A_REFERENCE | reports\pit_universe\old_pool_a_shadow_baseline_certification_summary.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| hmm_regime_detector_validation_report | HMM_SCALER | reports\hmm\hmm_regime_detector_validation_report.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| full_system_v0_8_simple_core_hardening_summary | SIMPLE_CORE_COMBINER | reports\full_system_replay\full_system_v0_8_simple_core_hardening_summary.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| full_system_v0_8_simple_core_blockers | SIMPLE_CORE_COMBINER | reports\full_system_replay\full_system_v0_8_simple_core_blockers.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| full_system_v0_8_cost_integrity | SIMPLE_CORE_COMBINER | reports\full_system_replay\full_system_v0_8_cost_integrity.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| research_data_freshness_gate_summary | SIMPLE_CORE_COMBINER | reports\data_freshness\research_data_freshness_gate_summary.csv | 2026-06-03 | 2026-06-03 | FRESHNESS_NOT_APPLICABLE | False | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| v0_8_system_shadow_readiness_summary | SIMPLE_CORE_COMBINER | reports\governance\v0_8_system_shadow_readiness_summary.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| V0_8_SIMPLE_CORE_SHADOW_BASELINE | SIMPLE_CORE_COMBINER | docs\strategy_dossiers\V0_8_SIMPLE_CORE_SHADOW_BASELINE.md |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| V0_8_SIMPLE_CORE_PROMOTION_HARDENING | SIMPLE_CORE_COMBINER | docs\strategy_dossiers\V0_8_SIMPLE_CORE_PROMOTION_HARDENING.md |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| v0_8_simple_core_shadow_allocation | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_allocation.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| v0_8_simple_core_shadow_daily_mtm | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_daily_mtm.csv | 2026-05-28 | 2026-06-03 | FRESHNESS_NOT_APPLICABLE | False | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| v0_8_simple_core_shadow_decision | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_decision.json |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| v0_8_simple_core_shadow_equity_history | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_equity_history.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| v0_8_simple_core_shadow_history | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_history.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| v0_8_simple_core_shadow_history_report | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_history_report.md |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| v0_8_simple_core_shadow_ledger | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_ledger.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| v0_8_simple_core_shadow_positions | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_positions.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| v0_8_simple_core_shadow_report | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_report.md |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| v0_8_simple_core_shadow_vs_actual_history | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_vs_actual_history.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |
| v0_8_simple_core_shadow_vs_actual_paper | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_vs_actual_paper.csv |  | 2026-06-03 | WARN_STALE | True | False | WARN_STALE | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | Additional recertification evidence. |

## Component Gate Status
| component | status | reason | blocks_dashboard_shadow | blocks_tiny_paper | blocks_production | related_blocker_count |
| --- | --- | --- | --- | --- | --- | --- |
| OLD_POOL_A_REFERENCE | WATCH | Old Pool A is certified as ACCEPT_AS_SHADOW_BASELINE_ONLY; trusted reference only, not execution authority. | False | True | True | 5 |
| HMM_SCALER | WATCH | HMM remains SHADOW_ONLY / HARD_GATE_BLOCKED; stale/leakage warnings keep it advisory only. | False | True | True | 1 |
| DEFENSIVE_SLEEVE | WATCH | Defensive Sleeve files exist, but adjusted-price/dividend handling remains a warning. | False | True | True | 3 |
| SIMPLE_CORE_COMBINER | WATCH | Simple Core can combine research inputs for shadow display only; costs and PIT remain restricted. | False | True | True | 1 |
| DASHBOARD_SHADOW_DISPLAY | WATCH | Dashboard shadow display evidence exists; keep warning labels visible. | False | True | True | 0 |

## Cost Quality
| variant | cost_quality | cost_model | cost_bps | raw_return_pct | cost_adjusted_return_pct | raw_max_drawdown_pct | cost_adjusted_max_drawdown_pct | integrity_check_rows | tiny_paper_blocked_by_cost_quality | production_blocked_by_cost_quality | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0_8_SIMPLE_CORE | APPROXIMATE_COST_MODEL | CONSERVATIVE_HALF_TURNOVER_25BPS_APPROX_COMPONENT_PLUS_ALLOCATION | 25 | 304.4 | 234.32 | -20.82 | -20.89 | 5 | True | True | V0.8 Simple Core cost model remains approximate; do not fabricate verified costs. |

## Input Inventory
| component | simple_core_component | file_path | input_role | artifact_type | file_status | date_column | min_date | max_date | row_count | guard_status | blocker_status | notes | should_commit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OLD_POOL_A_CHAMPION | OLD_POOL_A_REFERENCE | reports\pool_a_champion_adapter\old_pool_a_champion_replay_equity_curve.csv | signal/equity/trade input | csv | FOUND | Date | 2017-01-02 | 2026-04-30 | 2304 | WARN | PARTIAL | Exact replay exists, but PIT universe/survivorship and corporate-action verification remain promotion blockers. | no |
| OLD_POOL_A_TRADES | OLD_POOL_A_REFERENCE | reports\pool_a_champion_adapter\old_pool_a_champion_replay_trades.csv | signal/equity/trade input | csv | FOUND | entry_date | 2017-01-02 | 2026-03-30 | 965 | WARN | PARTIAL | Useful for audit trace; promotion still needs corporate-action and PIT evidence. | no |
| HMM_3_TRAIN_EXPANDING | HMM_SCALER | reports\hmm_regime\hmm_3_train_expanding_daily_posture.csv | regime/HMM input | csv | FOUND | date | 2021-02-01 | 2026-05-15 | 1305 | WARN | PARTIAL | Persisted daily posture exists; current HMM posture is RISK_OFF and leakage/freshness must stay monitored. | no |
| HMM_CURRENT_POSTURE | HMM_SCALER | reports\hmm_regime\hmm_current_posture.csv | regime/HMM input | csv | FOUND | date | 2026-05-27 | 2026-05-27 | 1 | PASS | CLEARED | Latest posture report exists and is used for shadow/recovery context only. | no |
| DEFENSIVE_SLEEVE_GOLD | DEFENSIVE_SLEEVE | reports\full_system_replay\gold_benchmark_cache.csv | defensive sleeve input | csv | FOUND | Date | 2009-01-02 | 2026-05-28 | 4288 | WARN | PARTIAL | Report-local cache is present; dividend/corporate-action handling not fully proven. | no |
| DEFENSIVE_SLEEVE_BHARAT_BOND | DEFENSIVE_SLEEVE | reports\full_system_replay\bharat_bond_benchmark_cache.csv | defensive sleeve input | csv | FOUND | Date | 2019-12-30 | 2026-05-28 | 1587 | WARN | PARTIAL | Report-local cache is present; dividend/corporate-action handling not fully proven. | no |
| NIFTY_BENCHMARK | SIMPLE_CORE_COMBINER | reports\full_system_replay\nifty_benchmark_cache.csv | benchmark input | csv | FOUND | Date | 2007-09-17 | 2026-05-27 | 4584 | PASS | CLEARED | Report-local benchmark cache exists and freshness guard is passing. | no |
| COST_MODEL | SIMPLE_CORE_COMBINER | reports\full_system_replay\full_system_v0_8_cost_adjusted_summary.csv | cost model input | csv | FOUND |  |  |  | 15 | WARN | PARTIAL | Cost model is useful for research but remains approximate rather than broker-ledger exact. | no |
| old_pool_a_shadow_baseline_certification_summary | OLD_POOL_A_REFERENCE | reports\pit_universe\old_pool_a_shadow_baseline_certification_summary.csv | governance evidence file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| hmm_regime_detector_validation_report | HMM_SCALER | reports\hmm\hmm_regime_detector_validation_report.csv | governance evidence file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| full_system_v0_8_simple_core_hardening_summary | SIMPLE_CORE_COMBINER | reports\full_system_replay\full_system_v0_8_simple_core_hardening_summary.csv | governance evidence file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| full_system_v0_8_simple_core_blockers | SIMPLE_CORE_COMBINER | reports\full_system_replay\full_system_v0_8_simple_core_blockers.csv | governance evidence file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| full_system_v0_8_cost_integrity | SIMPLE_CORE_COMBINER | reports\full_system_replay\full_system_v0_8_cost_integrity.csv | governance evidence file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| research_data_freshness_gate_summary | SIMPLE_CORE_COMBINER | reports\data_freshness\research_data_freshness_gate_summary.csv | governance evidence file | csv | FOUND |  |  | 2026-06-03 |  |  |  | Additional recertification evidence. | no |
| v0_8_system_shadow_readiness_summary | SIMPLE_CORE_COMBINER | reports\governance\v0_8_system_shadow_readiness_summary.csv | governance evidence file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| V0_8_SIMPLE_CORE_SHADOW_BASELINE | SIMPLE_CORE_COMBINER | docs\strategy_dossiers\V0_8_SIMPLE_CORE_SHADOW_BASELINE.md | governance evidence file | markdown_report | FOUND |  |  |  |  |  |  | Additional recertification evidence. | yes |
| V0_8_SIMPLE_CORE_PROMOTION_HARDENING | SIMPLE_CORE_COMBINER | docs\strategy_dossiers\V0_8_SIMPLE_CORE_PROMOTION_HARDENING.md | governance evidence file | markdown_report | FOUND |  |  |  |  |  |  | Additional recertification evidence. | yes |
| v0_8_simple_core_shadow_allocation | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_allocation.csv | shadow baseline state/report file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| v0_8_simple_core_shadow_daily_mtm | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_daily_mtm.csv | shadow baseline state/report file | csv | FOUND |  |  | 2026-05-28 |  |  |  | Additional recertification evidence. | no |
| v0_8_simple_core_shadow_decision | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_decision.json | shadow baseline state/report file | json | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| v0_8_simple_core_shadow_equity_history | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_equity_history.csv | shadow baseline state/report file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| v0_8_simple_core_shadow_history | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_history.csv | shadow baseline state/report file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| v0_8_simple_core_shadow_history_report | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_history_report.md | shadow baseline state/report file | markdown_report | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| v0_8_simple_core_shadow_ledger | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_ledger.csv | shadow baseline state/report file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| v0_8_simple_core_shadow_positions | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_positions.csv | shadow baseline state/report file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| v0_8_simple_core_shadow_report | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_report.md | shadow baseline state/report file | markdown_report | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| v0_8_simple_core_shadow_vs_actual_history | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_vs_actual_history.csv | shadow baseline state/report file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |
| v0_8_simple_core_shadow_vs_actual_paper | DASHBOARD_SHADOW_DISPLAY | reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_vs_actual_paper.csv | shadow baseline state/report file | csv | FOUND |  |  |  |  |  |  | Additional recertification evidence. | no |

## What Is Allowed Now
- V0.8 Simple Core may remain a dashboard shadow comparator if all warning labels are shown.
- Old Pool A may be used as a certified historical shadow/reference baseline.
- HMM may be used only as shadow/advisor context, not as a hard gate.

## What Remains Blocked
- Tiny paper remains blocked.
- Production remains blocked.
- Live router and broker/execution use remain blocked.
- Pool B and Low-Vol promotion effects remain excluded from this recertification.
- Approximate V0.8 costs block any tiny-paper discussion.

## Exact Next Task
Refresh HMM/full-system input freshness and replace approximate V0.8 costs with verified broker-fee/order-intent model before any tiny-paper discussion.

Generated: 2026-06-12T03:38:45
