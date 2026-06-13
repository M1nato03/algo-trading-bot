# V0.8 Stale Input Refresh Recertification

Research-only freshness repair and recertification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Updated V0.8 Simple Core label: `SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_STALE_WARNING`
- Updated Full System label: `RESEARCH_OR_SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_NOT_PROMOTABLE`
- Dashboard shadow allowed: `True`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `MANUAL_EXTERNAL_DATA_REFRESH_REQUIRED`

## What Was Stale
Stale or missing inputs before refresh: `30`.

| file_path | component | latest_data_date | expected_latest_market_date | current_freshness_label | file_kind |
| --- | --- | --- | --- | --- | --- |
| reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv | HMM_SCALER | 2026-05-22 | 2026-06-03 | WARN_STALE | report |
| reports/hmm_regime/hmm_current_posture.csv | HMM_SCALER | 2026-05-22 | 2026-06-03 | WARN_STALE | report |
| reports/hmm/hmm_regime_detector_validation_report.csv | HMM_SCALER | 2026-05-22 | 2026-06-03 | WARN_STALE | report |
| reports/full_system_replay/full_system_v0_8_simple_core_data_chain.csv | V0_8_SIMPLE_CORE | 2026-05-29 | 2026-06-03 | WARN_STALE | report |
| reports/full_system_replay/full_system_v0_8_summary.csv | V0_8_SIMPLE_CORE | 2026-05-29 | 2026-06-03 | WARN_STALE | report |
| reports/governance/v0_8_simple_core_recertification_summary.csv | V0_8_SIMPLE_CORE | 2026-05-29 | 2026-06-03 | WARN_STALE | report |
| reports/governance/v0_8_simple_core_freshness_audit.csv | V0_8_SIMPLE_CORE | 2026-05-29 | 2026-06-03 | WARN_STALE | report |
| reports/full_system_replay/full_system_v0_8_equity_curve.csv | FULL_SYSTEM | 2026-05-29 | 2026-06-03 | WARN_STALE | report |
| reports/full_system_replay/full_system_v0_8_drawdown.csv | FULL_SYSTEM | 2026-05-29 | 2026-06-03 | WARN_STALE | report |
| reports/full_system_replay/gold_benchmark_cache.csv | DEFENSIVE_SLEEVE | 2026-05-29 | 2026-06-03 | WARN_STALE | report |
| reports/full_system_replay/bharat_bond_benchmark_cache.csv | DEFENSIVE_SLEEVE | 2026-05-29 | 2026-06-03 | WARN_STALE | report |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_daily_mtm.csv | DASHBOARD_SHADOW_DISPLAY | 2026-05-29 | 2026-06-03 | WARN_STALE | report |
| reports/pool_a_champion_adapter/old_pool_a_champion_replay_equity_curve.csv | OLD_POOL_A_REFERENCE | 2026-04-30 | 2026-06-03 | WARN_STALE | report |
| reports/pool_a_champion_adapter/old_pool_a_champion_replay_trades.csv | OLD_POOL_A_REFERENCE | 2026-03-30 | 2026-06-03 | WARN_STALE | report |
| reports/full_system_replay/full_system_v0_8_simple_core_hardening_summary.csv | V0_8_SIMPLE_CORE |  | 2026-06-03 | WARN_STALE | report |
| reports/full_system_replay/full_system_v0_8_simple_core_blockers.csv | V0_8_SIMPLE_CORE |  | 2026-06-03 | WARN_STALE | report |
| reports/full_system_replay/full_system_v0_8_cost_integrity.csv | V0_8_SIMPLE_CORE |  | 2026-06-03 | WARN_STALE | report |
| reports/governance/v0_8_system_shadow_readiness_summary.csv | V0_8_SIMPLE_CORE |  | 2026-06-03 | WARN_STALE | report |
| docs/strategy_dossiers/V0_8_SIMPLE_CORE_SHADOW_BASELINE.md | V0_8_SIMPLE_CORE |  | 2026-06-03 | WARN_STALE | documentation |
| docs/strategy_dossiers/V0_8_SIMPLE_CORE_PROMOTION_HARDENING.md | V0_8_SIMPLE_CORE |  | 2026-06-03 | WARN_STALE | documentation |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_allocation.csv | DASHBOARD_SHADOW_DISPLAY |  | 2026-06-03 | WARN_STALE | report |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_decision.json | DASHBOARD_SHADOW_DISPLAY |  | 2026-06-03 | WARN_STALE | report |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_equity_history.csv | DASHBOARD_SHADOW_DISPLAY |  | 2026-06-03 | WARN_STALE | report |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_history.csv | DASHBOARD_SHADOW_DISPLAY |  | 2026-06-03 | WARN_STALE | report |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_history_report.md | DASHBOARD_SHADOW_DISPLAY |  | 2026-06-03 | WARN_STALE | report |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_ledger.csv | DASHBOARD_SHADOW_DISPLAY |  | 2026-06-03 | WARN_STALE | report |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_positions.csv | DASHBOARD_SHADOW_DISPLAY |  | 2026-06-03 | WARN_STALE | report |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_report.md | DASHBOARD_SHADOW_DISPLAY |  | 2026-06-03 | WARN_STALE | report |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_vs_actual_history.csv | DASHBOARD_SHADOW_DISPLAY |  | 2026-06-03 | WARN_STALE | report |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_vs_actual_paper.csv | DASHBOARD_SHADOW_DISPLAY |  | 2026-06-03 | WARN_STALE | report |

## Refresh Plan
| file_path | component | current_freshness_label | planned_action | safe_to_execute_now |
| --- | --- | --- | --- | --- |
| reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv | HMM_SCALER | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/hmm_regime/hmm_current_posture.csv | HMM_SCALER | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/hmm/hmm_regime_detector_validation_report.csv | HMM_SCALER | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/full_system_replay/full_system_v0_8_simple_core_data_chain.csv | V0_8_SIMPLE_CORE | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/full_system_replay/full_system_v0_8_summary.csv | V0_8_SIMPLE_CORE | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/full_system_replay/full_system_v0_8_cost_adjusted_summary.csv | V0_8_SIMPLE_CORE | FRESH | NO_ACTION_NEEDED | False |
| reports/governance/v0_8_simple_core_recertification_summary.csv | V0_8_SIMPLE_CORE | WARN_STALE | REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL | True |
| reports/governance/v0_8_simple_core_freshness_audit.csv | V0_8_SIMPLE_CORE | WARN_STALE | REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL | True |
| reports/full_system_replay/full_system_v0_8_equity_curve.csv | FULL_SYSTEM | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/full_system_replay/full_system_v0_8_drawdown.csv | FULL_SYSTEM | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/pit_universe/old_pool_a_shadow_baseline_certification_summary.csv | OLD_POOL_A_REFERENCE | FRESH | NO_ACTION_NEEDED | False |
| reports/full_system_replay/gold_benchmark_cache.csv | DEFENSIVE_SLEEVE | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/full_system_replay/bharat_bond_benchmark_cache.csv | DEFENSIVE_SLEEVE | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_daily_mtm.csv | DASHBOARD_SHADOW_DISPLAY | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/pool_a_champion_adapter/old_pool_a_champion_replay_equity_curve.csv | OLD_POOL_A_REFERENCE | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/pool_a_champion_adapter/old_pool_a_champion_replay_trades.csv | OLD_POOL_A_REFERENCE | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/full_system_replay/nifty_benchmark_cache.csv | V0_8_SIMPLE_CORE | FRESH | NO_ACTION_NEEDED | False |
| reports/full_system_replay/full_system_v0_8_simple_core_hardening_summary.csv | V0_8_SIMPLE_CORE | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/full_system_replay/full_system_v0_8_simple_core_blockers.csv | V0_8_SIMPLE_CORE | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/full_system_replay/full_system_v0_8_cost_integrity.csv | V0_8_SIMPLE_CORE | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/data_freshness/research_data_freshness_gate_summary.csv | V0_8_SIMPLE_CORE | FRESH | NO_ACTION_NEEDED | False |
| reports/governance/v0_8_system_shadow_readiness_summary.csv | V0_8_SIMPLE_CORE | WARN_STALE | REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL | True |
| docs/strategy_dossiers/V0_8_SIMPLE_CORE_SHADOW_BASELINE.md | V0_8_SIMPLE_CORE | WARN_STALE | REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL | True |
| docs/strategy_dossiers/V0_8_SIMPLE_CORE_PROMOTION_HARDENING.md | V0_8_SIMPLE_CORE | WARN_STALE | REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL | True |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_allocation.csv | DASHBOARD_SHADOW_DISPLAY | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_decision.json | DASHBOARD_SHADOW_DISPLAY | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_equity_history.csv | DASHBOARD_SHADOW_DISPLAY | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_history.csv | DASHBOARD_SHADOW_DISPLAY | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_history_report.md | DASHBOARD_SHADOW_DISPLAY | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_ledger.csv | DASHBOARD_SHADOW_DISPLAY | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_positions.csv | DASHBOARD_SHADOW_DISPLAY | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_report.md | DASHBOARD_SHADOW_DISPLAY | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_vs_actual_history.csv | DASHBOARD_SHADOW_DISPLAY | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_vs_actual_paper.csv | DASHBOARD_SHADOW_DISPLAY | WARN_STALE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | False |

## What Was Refreshed
Research-safe refresh actions executed: `5`. These actions regenerated governance evidence only; they did not advance underlying market/HMM data dates.

| file_path | component | planned_action | action_status |
| --- | --- | --- | --- |
| reports/governance/v0_8_simple_core_recertification_summary.csv | V0_8_SIMPLE_CORE | REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL | RECERTIFICATION_REPORT_REGENERATED |
| reports/governance/v0_8_simple_core_freshness_audit.csv | V0_8_SIMPLE_CORE | REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL | RECERTIFICATION_REPORT_REGENERATED |
| reports/governance/v0_8_system_shadow_readiness_summary.csv | V0_8_SIMPLE_CORE | REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL | RECERTIFICATION_REPORT_REGENERATED |
| docs/strategy_dossiers/V0_8_SIMPLE_CORE_SHADOW_BASELINE.md | V0_8_SIMPLE_CORE | REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL | RECERTIFICATION_REPORT_REGENERATED |
| docs/strategy_dossiers/V0_8_SIMPLE_CORE_PROMOTION_HARDENING.md | V0_8_SIMPLE_CORE | REGENERATE_GOVERNANCE_REPORT_WITH_STALE_LABEL | RECERTIFICATION_REPORT_REGENERATED |

## What Could Not Be Refreshed Safely
Inputs requiring external/source data refresh: `25`.

| file_path | component | planned_action | action_status |
| --- | --- | --- | --- |
| reports/hmm_regime/hmm_3_train_expanding_daily_posture.csv | HMM_SCALER | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/hmm_regime/hmm_current_posture.csv | HMM_SCALER | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/hmm/hmm_regime_detector_validation_report.csv | HMM_SCALER | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/full_system_replay/full_system_v0_8_simple_core_data_chain.csv | V0_8_SIMPLE_CORE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/full_system_replay/full_system_v0_8_summary.csv | V0_8_SIMPLE_CORE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/full_system_replay/full_system_v0_8_equity_curve.csv | FULL_SYSTEM | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/full_system_replay/full_system_v0_8_drawdown.csv | FULL_SYSTEM | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/full_system_replay/gold_benchmark_cache.csv | DEFENSIVE_SLEEVE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/full_system_replay/bharat_bond_benchmark_cache.csv | DEFENSIVE_SLEEVE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_daily_mtm.csv | DASHBOARD_SHADOW_DISPLAY | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/pool_a_champion_adapter/old_pool_a_champion_replay_equity_curve.csv | OLD_POOL_A_REFERENCE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/pool_a_champion_adapter/old_pool_a_champion_replay_trades.csv | OLD_POOL_A_REFERENCE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/full_system_replay/full_system_v0_8_simple_core_hardening_summary.csv | V0_8_SIMPLE_CORE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/full_system_replay/full_system_v0_8_simple_core_blockers.csv | V0_8_SIMPLE_CORE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/full_system_replay/full_system_v0_8_cost_integrity.csv | V0_8_SIMPLE_CORE | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_allocation.csv | DASHBOARD_SHADOW_DISPLAY | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_decision.json | DASHBOARD_SHADOW_DISPLAY | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_equity_history.csv | DASHBOARD_SHADOW_DISPLAY | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_history.csv | DASHBOARD_SHADOW_DISPLAY | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_history_report.md | DASHBOARD_SHADOW_DISPLAY | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_ledger.csv | DASHBOARD_SHADOW_DISPLAY | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_positions.csv | DASHBOARD_SHADOW_DISPLAY | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_report.md | DASHBOARD_SHADOW_DISPLAY | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_vs_actual_history.csv | DASHBOARD_SHADOW_DISPLAY | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |
| reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_vs_actual_paper.csv | DASHBOARD_SHADOW_DISPLAY | SOURCE_STALE_REQUIRES_EXTERNAL_DATA | SKIPPED_EXTERNAL_DATA_REQUIRED |

## Post-Refresh Gate Audit
| component | gate_status | reason | shadow_allowed | tiny_paper_allowed | production_allowed |
| --- | --- | --- | --- | --- | --- |
| HMM_SCALER | WATCH | WARN_STALE remains; dashboard shadow may continue with warning, tiny paper remains blocked. | True | False | False |
| V0_8_SIMPLE_CORE | WATCH | WARN_STALE remains; dashboard shadow may continue with warning, tiny paper remains blocked. | True | False | False |
| FULL_SYSTEM | WATCH | WARN_STALE remains; dashboard shadow may continue with warning, tiny paper remains blocked. | True | False | False |
| OLD_POOL_A_REFERENCE | WATCH | WARN_STALE remains; dashboard shadow may continue with warning, tiny paper remains blocked. | True | False | False |
| DEFENSIVE_SLEEVE | WATCH | WARN_STALE remains; dashboard shadow may continue with warning, tiny paper remains blocked. | True | False | False |
| DASHBOARD_SHADOW_DISPLAY | WATCH | WARN_STALE remains; dashboard shadow may continue with warning, tiny paper remains blocked. | True | False | False |

## Post-Refresh Result
Stale or missing inputs after refresh: `30`. The cost blocker remains reduced to `VERIFIED_COMPONENT_LEVEL_COST_MODEL`, but freshness is still not clean.

## Remaining Blockers
- `WARN_STALE` freshness remains for HMM/V0.8/defensive/dashboard inputs.
- `CHILD_ORDER_EXECUTION_COST_PROOF_MISSING` remains.
- `HMM_HARD_GATE_BLOCKED` remains.
- `LOW_VOL_PIT_SECTOR_BLOCKER` remains for full-system Low-Vol.
- Tiny paper, production, and live router remain blocked.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-13T16:47:09
