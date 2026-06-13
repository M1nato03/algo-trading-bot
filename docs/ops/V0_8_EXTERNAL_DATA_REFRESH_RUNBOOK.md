# V0.8 External Data Refresh Runbook

Planning/runbook only. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- External/source-stale inputs requiring manual refresh: `25`
- Inputs blocking V0.8 Simple Core/dashboard freshness: `23`
- Inputs blocking Full System only: `2`
- Safe research/report commands identified: `3`
- Commands with runtime/network/broker/manual-review risk are listed under commands to avoid.

## Simple Core Freshness Blockers
| component | file_path | current_latest_data_date | expected_latest_date | source_type | stale_severity |
| --- | --- | --- | --- | --- | --- |
| HMM_SCALER | reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv | 2026-05-22 | 2026-06-03 | HMM_INPUT | WATCH |
| HMM_SCALER | reports/hmm_regime/hmm_current_posture.csv | 2026-05-22 | 2026-06-03 | HMM_INPUT | WATCH |
| HMM_SCALER | reports/hmm/hmm_regime_detector_validation_report.csv | 2026-05-22 | 2026-06-03 | HMM_INPUT | WATCH |
| V0_8_SIMPLE_CORE | reports/full_system_replay/full_system_v0_8_simple_core_data_chain.csv | 2026-05-29 | 2026-06-03 | OHLCV_CACHE | WATCH |
| V0_8_SIMPLE_CORE | reports/full_system_replay/full_system_v0_8_summary.csv | 2026-05-29 | 2026-06-03 | OHLCV_CACHE | WATCH |
| DEFENSIVE_SLEEVE | reports/full_system_replay/gold_benchmark_cache.csv | 2026-05-29 | 2026-06-03 | DEFENSIVE_SLEEVE_INPUT | WATCH |
| DEFENSIVE_SLEEVE | reports/full_system_replay/bharat_bond_benchmark_cache.csv | 2026-05-29 | 2026-06-03 | DEFENSIVE_SLEEVE_INPUT | WATCH |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_daily_mtm.csv | 2026-05-29 | 2026-06-03 | REPORT_ONLY | INFO |
| OLD_POOL_A_REFERENCE | reports/pool_a_champion_adapter/old_pool_a_champion_replay_equity_curve.csv | 2026-04-30 | 2026-06-03 | OHLCV_CACHE | WATCH |
| OLD_POOL_A_REFERENCE | reports/pool_a_champion_adapter/old_pool_a_champion_replay_trades.csv | 2026-03-30 | 2026-06-03 | OHLCV_CACHE | WATCH |
| V0_8_SIMPLE_CORE | reports/full_system_replay/full_system_v0_8_simple_core_hardening_summary.csv |  | 2026-06-03 | OHLCV_CACHE | WATCH |
| V0_8_SIMPLE_CORE | reports/full_system_replay/full_system_v0_8_simple_core_blockers.csv |  | 2026-06-03 | OHLCV_CACHE | WATCH |
| V0_8_SIMPLE_CORE | reports/full_system_replay/full_system_v0_8_cost_integrity.csv |  | 2026-06-03 | OHLCV_CACHE | WATCH |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_allocation.csv |  | 2026-06-03 | REPORT_ONLY | INFO |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_decision.json |  | 2026-06-03 | REPORT_ONLY | INFO |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_equity_history.csv |  | 2026-06-03 | REPORT_ONLY | INFO |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_history.csv |  | 2026-06-03 | REPORT_ONLY | INFO |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_history_report.md |  | 2026-06-03 | REPORT_ONLY | INFO |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_ledger.csv |  | 2026-06-03 | REPORT_ONLY | INFO |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_positions.csv |  | 2026-06-03 | REPORT_ONLY | INFO |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_report.md |  | 2026-06-03 | REPORT_ONLY | INFO |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_vs_actual_history.csv |  | 2026-06-03 | REPORT_ONLY | INFO |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_vs_actual_paper.csv |  | 2026-06-03 | REPORT_ONLY | INFO |

## Full System Only Blockers
| component | file_path | current_latest_data_date | expected_latest_date | source_type | stale_severity |
| --- | --- | --- | --- | --- | --- |
| FULL_SYSTEM | reports/full_system_replay/full_system_v0_8_equity_curve.csv | 2026-05-29 | 2026-06-03 | OHLCV_CACHE | WATCH |
| FULL_SYSTEM | reports/full_system_replay/full_system_v0_8_drawdown.csv | 2026-05-29 | 2026-06-03 | OHLCV_CACHE | WATCH |

## Manual Refresh Command Plan
| component | file_path | source_system | recommended_command | expected_generated_or_updated_file | mutation_risk | validation_command |
| --- | --- | --- | --- | --- | --- | --- |
| HMM_SCALER | reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv | HMM regime research reports | python research/hmm_train_expanding_persistence.py | reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv and related HMM diagnostics | RESEARCH_SAFE | python research/hmm_current_posture_refresh.py |
| HMM_SCALER | reports/hmm_regime/hmm_current_posture.csv | HMM regime research reports | python research/hmm_train_expanding_persistence.py | reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv and related HMM diagnostics | RESEARCH_SAFE | python research/hmm_current_posture_refresh.py |
| HMM_SCALER | reports/hmm/hmm_regime_detector_validation_report.csv | HMM regime research reports | python research/hmm_train_expanding_persistence.py | reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv and related HMM diagnostics | RESEARCH_SAFE | python research/hmm_current_posture_refresh.py |
| V0_8_SIMPLE_CORE | reports/full_system_replay/full_system_v0_8_simple_core_data_chain.csv | V0.8 Simple Core replay/governance reports | python research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026 | reports/full_system_replay/full_system_v0_8_simple_core_data_chain.csv | RESEARCH_SAFE | python research/v0_8_simple_core_refresh_recertification.py |
| V0_8_SIMPLE_CORE | reports/full_system_replay/full_system_v0_8_summary.csv | V0.8 Simple Core replay/governance reports | python research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026 | reports/full_system_replay/full_system_v0_8_summary.csv | RESEARCH_SAFE | python research/v0_8_simple_core_refresh_recertification.py |
| FULL_SYSTEM | reports/full_system_replay/full_system_v0_8_equity_curve.csv | Full-system v0.8 replay | python research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026 | reports/full_system_replay/full_system_v0_8_equity_curve.csv and full_system_v0_8_drawdown.csv | RESEARCH_SAFE | python research/v0_8_post_cost_governance_recertification.py |
| FULL_SYSTEM | reports/full_system_replay/full_system_v0_8_drawdown.csv | Full-system v0.8 replay | python research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026 | reports/full_system_replay/full_system_v0_8_equity_curve.csv and full_system_v0_8_drawdown.csv | RESEARCH_SAFE | python research/v0_8_post_cost_governance_recertification.py |
| DEFENSIVE_SLEEVE | reports/full_system_replay/gold_benchmark_cache.csv | Defensive sleeve benchmark caches | python research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026 | reports/full_system_replay/gold_benchmark_cache.csv and bharat_bond_benchmark_cache.csv | RESEARCH_SAFE | python research/v0_8_stale_input_refresh_and_recertification.py |
| DEFENSIVE_SLEEVE | reports/full_system_replay/bharat_bond_benchmark_cache.csv | Defensive sleeve benchmark caches | python research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026 | reports/full_system_replay/gold_benchmark_cache.csv and bharat_bond_benchmark_cache.csv | RESEARCH_SAFE | python research/v0_8_stale_input_refresh_and_recertification.py |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_daily_mtm.csv | V0.8 Simple Core dashboard shadow reports | python research/v0_8_simple_core_shadow_baseline.py | reports/v0_8_simple_core_shadow/* | WRITES_RUNTIME_STATE | python research/v0_8_stale_input_refresh_and_recertification.py |
| OLD_POOL_A_REFERENCE | reports/pool_a_champion_adapter/old_pool_a_champion_replay_equity_curve.csv | Old Pool A shadow/reference reports | python research/old_pool_a_shadow_baseline_certification.py | reports/pit_universe/old_pool_a_shadow_baseline_certification_summary.csv | RESEARCH_SAFE | python research/v0_8_stale_input_refresh_and_recertification.py |
| OLD_POOL_A_REFERENCE | reports/pool_a_champion_adapter/old_pool_a_champion_replay_trades.csv | Old Pool A shadow/reference reports | python research/old_pool_a_shadow_baseline_certification.py | reports/pit_universe/old_pool_a_shadow_baseline_certification_summary.csv | RESEARCH_SAFE | python research/v0_8_stale_input_refresh_and_recertification.py |
| V0_8_SIMPLE_CORE | reports/full_system_replay/full_system_v0_8_simple_core_hardening_summary.csv | V0.8 Simple Core replay/governance reports | python research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026 | reports/full_system_replay/full_system_v0_8_simple_core_hardening_summary.csv | RESEARCH_SAFE | python research/v0_8_simple_core_refresh_recertification.py |
| V0_8_SIMPLE_CORE | reports/full_system_replay/full_system_v0_8_simple_core_blockers.csv | V0.8 Simple Core replay/governance reports | python research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026 | reports/full_system_replay/full_system_v0_8_simple_core_blockers.csv | RESEARCH_SAFE | python research/v0_8_simple_core_refresh_recertification.py |
| V0_8_SIMPLE_CORE | reports/full_system_replay/full_system_v0_8_cost_integrity.csv | V0.8 Simple Core replay/governance reports | python research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026 | reports/full_system_replay/full_system_v0_8_cost_integrity.csv | RESEARCH_SAFE | python research/v0_8_simple_core_refresh_recertification.py |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_allocation.csv | V0.8 Simple Core dashboard shadow reports | python research/v0_8_simple_core_shadow_baseline.py | reports/v0_8_simple_core_shadow/* | WRITES_RUNTIME_STATE | python research/v0_8_stale_input_refresh_and_recertification.py |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_decision.json | V0.8 Simple Core dashboard shadow reports | python research/v0_8_simple_core_shadow_baseline.py | reports/v0_8_simple_core_shadow/* | WRITES_RUNTIME_STATE | python research/v0_8_stale_input_refresh_and_recertification.py |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_equity_history.csv | V0.8 Simple Core dashboard shadow reports | python research/v0_8_simple_core_shadow_baseline.py | reports/v0_8_simple_core_shadow/* | WRITES_RUNTIME_STATE | python research/v0_8_stale_input_refresh_and_recertification.py |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_history.csv | V0.8 Simple Core dashboard shadow reports | python research/v0_8_simple_core_shadow_baseline.py | reports/v0_8_simple_core_shadow/* | WRITES_RUNTIME_STATE | python research/v0_8_stale_input_refresh_and_recertification.py |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_history_report.md | V0.8 Simple Core dashboard shadow reports | python research/v0_8_simple_core_shadow_baseline.py | reports/v0_8_simple_core_shadow/* | WRITES_RUNTIME_STATE | python research/v0_8_stale_input_refresh_and_recertification.py |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_ledger.csv | V0.8 Simple Core dashboard shadow reports | python research/v0_8_simple_core_shadow_baseline.py | reports/v0_8_simple_core_shadow/* | WRITES_RUNTIME_STATE | python research/v0_8_stale_input_refresh_and_recertification.py |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_positions.csv | V0.8 Simple Core dashboard shadow reports | python research/v0_8_simple_core_shadow_baseline.py | reports/v0_8_simple_core_shadow/* | WRITES_RUNTIME_STATE | python research/v0_8_stale_input_refresh_and_recertification.py |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_report.md | V0.8 Simple Core dashboard shadow reports | python research/v0_8_simple_core_shadow_baseline.py | reports/v0_8_simple_core_shadow/* | WRITES_RUNTIME_STATE | python research/v0_8_stale_input_refresh_and_recertification.py |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_vs_actual_history.csv | V0.8 Simple Core dashboard shadow reports | python research/v0_8_simple_core_shadow_baseline.py | reports/v0_8_simple_core_shadow/* | WRITES_RUNTIME_STATE | python research/v0_8_stale_input_refresh_and_recertification.py |
| DASHBOARD_SHADOW_DISPLAY | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_vs_actual_paper.csv | V0.8 Simple Core dashboard shadow reports | python research/v0_8_simple_core_shadow_baseline.py | reports/v0_8_simple_core_shadow/* | WRITES_RUNTIME_STATE | python research/v0_8_stale_input_refresh_and_recertification.py |

## Commands To Avoid Or Review
| command | mutation_risk | risk_reason |
| --- | --- | --- |
| python scripts/refresh_runtime_prices.py --dry-run | EXTERNAL_NETWORK_REQUIRED | Dry-run only; --write mutates runtime JSON and is not part of this runbook. |
| python scripts/refresh_runtime_prices.py --write | WRITES_RUNTIME_STATE | Avoid for V0.8 recertification unless explicitly approved. |
| python pool_b_scanner.py | MAY_CALL_BROKER | Avoid; Pool B scanner can update state and has execution-router integration. |
| python daily_updater.py | MANUAL_REVIEW_REQUIRED | Broad updater; not classified as safe for this task. |
| python download_nifty500_cache.py | EXTERNAL_NETWORK_REQUIRED | May fetch/update local cache; manual review before use. |
| python research/v0_8_simple_core_shadow_baseline.py | WRITES_RUNTIME_STATE | Command appears in stale-input command plan. |

## Post-Refresh Recertification Sequence
| step_order | phase | command | expected_result |
| --- | --- | --- | --- |
| 1 | manual_source_refresh | Run only selected research-safe/manual-reviewed refresh commands from v0_8_external_refresh_command_plan.csv. | Underlying HMM/full-system/defensive/source report dates advance if data is available. |
| 2 | freshness_guard | python research/research_data_freshness_rollout.py | Freshness reports clearly show FRESH or remaining WARN_STALE/BLOCK_STALE. |
| 3 | stale_input_rerun | python research/v0_8_stale_input_refresh_and_recertification.py | Updated stale-input inventory and recertification labels. |
| 4 | hmm_v0_8_cost_recertification | python research/hmm_v0_8_freshness_cost_recertification.py | HMM/V0.8 freshness and verified-cost recertification refreshed. |
| 5 | post_cost_governance | python research/v0_8_post_cost_governance_recertification.py | Governance labels remain shadow/research unless all blockers clear. |
| 6 | diff_check | git diff --check | No whitespace errors. Generated reports remain local unless explicitly approved. |

## Hard Warning
This runbook does not authorize live trading, broker execution, tiny paper, or production routing. Do not run commands marked `WRITES_RUNTIME_STATE`, `MAY_CALL_BROKER`, `WRITES_ARCHIVE_CANONICAL`, or `MANUAL_REVIEW_REQUIRED` without a separate explicit approval and safety review.

Generated: 2026-06-12T22:14:00
