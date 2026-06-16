# HMM / V0.8 Freshness And Verified-Cost Recertification

Research-only freshness and cost-quality audit. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, runtime dashboard state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final label: `SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_SNAPSHOT_VALIDATED_COMPONENT_CURVE_CAVEAT`
- Freshness status: `SNAPSHOT_VALIDATED_WITH_COMPONENT_CAVEAT`
- Verified cost status: `SNAPSHOT_VERIFIED_COMPONENT_COST_MODEL_APPLICABLE`
- Snapshot replay validated: `True`
- Component curve source mode: `DEFAULT_COMPONENT_CURVES_WITH_SNAPSHOT_BENCHMARKS`
- Component curve caveat: `True`
- HMM shadow allowed: `True`
- HMM hard gate allowed: `False`
- V0.8 dashboard shadow allowed: `False`
- V0.8 tiny paper allowed: `False`
- Full-system tiny paper allowed: `False`
- Production allowed: `False`
- Hard warning: `This does not authorize live trading, broker execution, tiny paper, or production routing.`

## Freshness Results
| component | gate_status | reason | shadow_allowed | tiny_paper_allowed | production_allowed |
| --- | --- | --- | --- | --- | --- |
| HMM_SCALER | WATCH | Freshness gate WARN_STALE; STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE HMM remains shadow/advisor only and cannot become a hard gate. | True | False | False |
| V0_8_SIMPLE_CORE | WATCH | Freshness gate WARN_STALE; STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | True | False | False |
| FULL_SYSTEM | WATCH | Freshness gate WARN_STALE; STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | True | False | False |
| OLD_POOL_A_REFERENCE | PASS | Freshness gate PASS; REQUIRED_FILES_FOUND;DATA_FRESH Old Pool A is reference-only despite exact archive replay. | True | False | False |
| DEFENSIVE_SLEEVE | WATCH | Freshness gate WARN_STALE; STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | True | False | False |
| DASHBOARD_SHADOW_DISPLAY | WATCH | Freshness gate WARN_STALE; STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE | True | False | False |

## Cost Verification Status
| target | variant_or_engine | current_cost_quality | verified_cost_model_available | can_apply_without_mutation | required_input_ledger | missing_fields | expected_output_if_applied | order_intent_reference_label | verified_fee_cost_reference | assumption_only_slippage_reference |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0.8 Simple Core | V0_8_SIMPLE_CORE | VERIFIED_COMPONENT_LEVEL_COST_MODEL | True | True | reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_ledger.csv |  | SNAPSHOT_VERIFIED_COMPONENT_COST_APPLIED_WITH_COMPONENT_CURVE_CAVEAT | VERIFIED_ZERODHA_DELIVERY_FEES_PLUS_ASSUMPTION_ONLY_SLIPPAGE | 545841.57 | 478060.75 |
| Current Full-System Baseline | V0_8_CORE_PLUS_LOWVOL_5 | VERIFIED_COMPONENT_LEVEL_COST_MODEL | True | True | reports/full_system_replay/full_system_v0_8_cost_adjusted_summary.csv |  | SNAPSHOT_VERIFIED_COMPONENT_COST_APPLIED_WITH_COMPONENT_CURVE_CAVEAT | VERIFIED_ZERODHA_DELIVERY_FEES_PLUS_ASSUMPTION_ONLY_SLIPPAGE | 545841.57 | 478060.75 |
| Old Pool A Reference | OLD_POOL_A_FREE_RUN | VERIFIED_MODEL_AVAILABLE_NOT_REAPPLIED_HERE | True | True | reports/pool_a_champion_adapter/old_pool_a_champion_replay_trades.csv |  | CAN_APPLY_VERIFIED_FEES_WITH_ASSUMPTION_ONLY_SLIPPAGE | VERIFIED_ZERODHA_DELIVERY_FEES_PLUS_ASSUMPTION_ONLY_SLIPPAGE | 545841.57 | 478060.75 |
| Pool B Canonical | B_RECOVERY_TREND | VERIFIED | True | True | reports/pool_b_certification/pool_b_fee_adjusted_canonical_summary.csv |  | ALREADY_APPLIED_IN_POOL_B_FEE_ADJUSTED_CANONICAL | VERIFIED_ZERODHA_DELIVERY_FEES_PLUS_ASSUMPTION_ONLY_SLIPPAGE | 545841.57 | 478060.75 |
| Low-Vol Diagnostic | LOW_VOL_SECTOR_ROTATION | APPROXIMATE | True | False | reports/sector_rotation_rebalance/low_vol_rebalance_turnover.csv | verified trade-level order-intent fields | COST_VERIFICATION_BLOCKED_MISSING_FIELDS | VERIFIED_ZERODHA_DELIVERY_FEES_PLUS_ASSUMPTION_ONLY_SLIPPAGE | 545841.57 | 478060.75 |

## Blocker Ledger
| blocker_id | affected_component | severity | current_evidence | required_resolution | shadow_allowed | tiny_paper_allowed | production_allowed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| WARN_STALE_FRESHNESS | HMM;V0_8_SIMPLE_CORE;FULL_SYSTEM | BLOCKING_FOR_TINY_PAPER | HMM and FULL_SYSTEM_V0_8 remain WARN_STALE. | Refresh stale inputs and rerun freshness guard. | True | False | False |
| APPROXIMATE_V0_8_COSTS | V0_8_SIMPLE_CORE;FULL_SYSTEM | BLOCKING_FOR_TINY_PAPER | V0.8 costs are approximate allocation/shadow-state costs. | Build verified trade-level order-intent ledger for V0.8 variants. | True | False | False |
| HMM_HARD_GATE_BLOCKED | HMM | BLOCKING | HMM validation keeps HMM shadow/advisor only. | Do not hard-gate until freshness/leakage/stability are cleared. | True | False | False |
| POOL_B_SURVIVORSHIP_WARNING | POOL_B | WATCH | Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS. | Resolve PIT/current-universe/default-variant blockers. | True | False | False |
| LOW_VOL_PIT_SECTOR_BLOCKER | LOW_VOL | BLOCKING | Low-Vol PIT sector blocker remains. | Build PIT sector membership evidence. | True | False | False |
| OLD_POOL_A_REFERENCE_ONLY | OLD_POOL_A | BLOCKING_FOR_PROMOTION | Old Pool A is ACCEPT_AS_SHADOW_BASELINE_ONLY. | Use as reference only unless PIT/data-integrity blockers clear. | True | False | False |
| LIVE_BROKER_ROUTING_BLOCKED | FULL_SYSTEM | BLOCKING | Research-only audit; no live authorization. | Separate explicit approval and safety design required. | True | False | False |
| MISSING_ORDER_INTENT_FIELDS | V0_8_SIMPLE_CORE;FULL_SYSTEM;LOW_VOL | BLOCKING_FOR_TINY_PAPER | At least one target lacks trade-level order-intent fields. | Create date/symbol/side/quantity/price/notional order-intent ledger. | True | False | False |

## Input Inventory
| file_path | component | role | latest_data_date | file_modified_date | expected_latest_market_date | freshness_status | affects_shadow_only_display | blocks_tiny_paper | source_area | reason_codes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reports\hmm_regime\hmm_3_train_expanding_daily_posture.csv | HMM_SCALER | Persisted HMM train-expanding posture. | 2026-05-22 | 2026-06-13T16:46:29 | 2026-06-13 | WARN_STALE | True | True | HMM_REGIME_DETECTOR | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| reports\hmm_regime\hmm_current_posture.csv | HMM_SCALER | Current HMM posture report. | 2026-05-22 | 2026-06-06T17:39:57 | 2026-06-13 | WARN_STALE | True | True | HMM_REGIME_DETECTOR | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| reports\hmm\hmm_regime_detector_validation_report.csv | HMM_SCALER | HMM validation report. | 2026-05-22 | 2026-06-03T13:41:22 | 2026-06-13 | WARN_STALE | True | True | HMM_REGIME_DETECTOR | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| reports\full_system_replay\full_system_v0_8_simple_core_data_chain.csv | V0_8_SIMPLE_CORE | V0.8 Simple Core input chain. | 2026-06-13 | 2026-05-29T13:43:16 | 2026-06-13 | WARN_STALE | True | True | FULL_SYSTEM_V0_8 | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| reports\full_system_replay\full_system_v0_8_summary.csv | V0_8_SIMPLE_CORE | V0.8 research summary. | 2026-06-13 | 2026-06-13T16:46:33 | 2026-06-13 | WARN_STALE | True | True | FULL_SYSTEM_V0_8 | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| reports\full_system_replay\full_system_v0_8_cost_adjusted_summary.csv | V0_8_SIMPLE_CORE | V0.8 approximate cost summary. | 2026-05-22 | 2026-06-13T16:46:34 | 2026-06-13 | WARN_STALE | True | True | TURNOVER_COST_REPORT | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| reports\governance\v0_8_simple_core_recertification_summary.csv | V0_8_SIMPLE_CORE | Simple Core recertification summary. | 2026-06-13 | 2026-06-14T16:32:46 | 2026-06-13 | WARN_STALE | True | True | FULL_SYSTEM_V0_8 | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| reports\governance\v0_8_simple_core_freshness_audit.csv | V0_8_SIMPLE_CORE | Simple Core recertification freshness detail. | 2026-06-13 | 2026-06-14T16:32:46 | 2026-06-13 | WARN_STALE | True | True | FULL_SYSTEM_V0_8 | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| reports\full_system_replay\full_system_v0_8_equity_curve.csv | FULL_SYSTEM | Full-system V0.8 equity curve. | 2026-06-13 | 2026-06-13T16:46:33 | 2026-06-13 | WARN_STALE | True | True | FULL_SYSTEM_V0_8 | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| reports\full_system_replay\full_system_v0_8_drawdown.csv | FULL_SYSTEM | Full-system V0.8 drawdown curve. | 2026-06-13 | 2026-06-13T16:46:34 | 2026-06-13 | WARN_STALE | True | True | FULL_SYSTEM_V0_8 | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| reports\pit_universe\old_pool_a_shadow_baseline_certification_summary.csv | OLD_POOL_A_REFERENCE | Certified Old Pool A shadow baseline. | 2026-04-30 | 2026-06-13T16:46:37 | 2026-06-13 | PASS | False | False | OLD_POOL_A_CHAMPION | REQUIRED_FILES_FOUND;DATA_FRESH |
| reports\full_system_replay\gold_benchmark_cache.csv | DEFENSIVE_SLEEVE | Defensive sleeve gold cache. | 2026-06-13 | 2026-05-29T00:14:56 | 2026-06-13 | WARN_STALE | True | True | FULL_SYSTEM_V0_8 | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| reports\full_system_replay\bharat_bond_benchmark_cache.csv | DEFENSIVE_SLEEVE | Defensive sleeve Bharat Bond cache. | 2026-06-13 | 2026-05-29T00:14:57 | 2026-06-13 | WARN_STALE | True | True | FULL_SYSTEM_V0_8 | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |
| reports\v0_8_simple_core_shadow\v0_8_simple_core_shadow_daily_mtm.csv | DASHBOARD_SHADOW_DISPLAY | V0.8 shadow display MTM report. | 2026-06-13 | 2026-05-29T17:07:36 | 2026-06-13 | WARN_STALE | True | True | FULL_SYSTEM_V0_8 | STALE_FILES_PRESENT;DATA_STALE;PROMOTION_BLOCKED_STALE_DATA;REPORT_ONLY_NOT_PROMOTABLE |

## What Moved
- Verified Zerodha/Kite equity-delivery fee config exists and is source-labeled.
- Pool B canonical already has a verified-fee adjusted replay.
- Old Pool A has enough trade-level cost inputs to apply verified fees in research.

## What Remains Blocked
- HMM/full-system freshness remains `WARN_STALE`.
- V0.8 Simple Core and current full-system costs remain approximate because verified trade-level order-intent ledgers are missing or not separable.
- HMM remains shadow/advisor only and cannot become a hard gate.
- Tiny paper, production, live router, and broker execution remain blocked.

## HMM Snapshot Retrain Update
This dossier is superseded for the HMM retrain-wrapper blocker by `docs/strategy_dossiers/V0_8_HMM_SNAPSHOT_RETRAIN_RECERTIFICATION.md`.

The HMM snapshot retrain wrapper now exists and emitted fresh posture through `2026-06-12`; the HMM label is `SHADOW_ADVISOR_ONLY_STABILITY_WATCH`. HMM hard gate and soft-scaler authority remain blocked because stability is still `WATCH`.

## Exact Next Task
Build full component-snapshot rebuild or child-order execution ledger; keep HMM shadow-only and rerun recertification.

Generated: 2026-06-14T17:02:55
