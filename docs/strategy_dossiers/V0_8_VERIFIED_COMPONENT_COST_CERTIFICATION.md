# V0.8 Verified Component Cost Certification

Research-only cost application and governance recertification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Cost quality label: `VERIFIED_COMPONENT_LEVEL_COST_MODEL`
- Net equity method: `NET_EQUITY_APPROX_COMPONENT_LEVEL`
- Capital scale assumption: `ASSUMED_START_CAPITAL_RS_1000000`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `REFRESH_STALE_INPUTS`

## Verified Cost Summary
| variant_name | scenario | order_rows | buy_rows | sell_rows | gross_turnover_rupees | total_verified_fees | total_slippage | total_cost | effective_cost_bps | assumed_start_capital_rupees | cost_quality_label | net_equity_method | remaining_caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0_8_SIMPLE_CORE | VERIFIED_FEES_ONLY | 1100 | 551 | 549 | 340314353.58 | 387073.69 | 0.0 | 387073.69 | 11.374 | 1000000.0 | VERIFIED_COMPONENT_LEVEL_COST_MODEL | NET_EQUITY_APPROX_COMPONENT_LEVEL | CHILD_ORDER_EXECUTION_COST_PROOF_MISSING |
| V0_8_SIMPLE_CORE | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | 1100 | 551 | 549 | 340314353.58 | 387073.69 | 340314.35 | 727388.04 | 21.374 | 1000000.0 | VERIFIED_COMPONENT_LEVEL_COST_MODEL | NET_EQUITY_APPROX_COMPONENT_LEVEL | CHILD_ORDER_EXECUTION_COST_PROOF_MISSING |
| V0_8_CORE_PLUS_LOWVOL_5 | VERIFIED_FEES_ONLY | 2394 | 1228 | 1166 | 344448194.35 | 401137.01 | 0.0 | 401137.01 | 11.6458 | 1000000.0 | VERIFIED_COMPONENT_LEVEL_COST_MODEL | NET_EQUITY_APPROX_COMPONENT_LEVEL | CHILD_ORDER_EXECUTION_COST_PROOF_MISSING |
| V0_8_CORE_PLUS_LOWVOL_5 | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | 2394 | 1228 | 1166 | 344448194.35 | 401137.01 | 344448.19 | 745585.2 | 21.6458 | 1000000.0 | VERIFIED_COMPONENT_LEVEL_COST_MODEL | NET_EQUITY_APPROX_COMPONENT_LEVEL | CHILD_ORDER_EXECUTION_COST_PROOF_MISSING |

## Gross Vs Net Performance
| variant_name | scenario | gross_return_pct | gross_cagr_pct | gross_max_drawdown_pct | total_verified_fees | total_slippage | net_return_pct | net_cagr_pct | net_max_drawdown_pct | cost_drag_pct_points | turnover_rupees | effective_bps_cost | cost_quality_label | net_equity_method | capital_scale_assumption | promotion_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0_8_SIMPLE_CORE | VERIFIED_FEES_ONLY | 304.3966 | 30.5562 | -20.8212 | 387073.69 | 0.0 | 266.124 | 28.1025 | -22.8053 | 38.2726 | 340314353.58 | 11.374 | VERIFIED_COMPONENT_LEVEL_COST_MODEL | NET_EQUITY_APPROX_COMPONENT_LEVEL | ASSUMED_START_CAPITAL_RS_1000000 | RESEARCH_ONLY_NOT_PROMOTABLE |
| V0_8_SIMPLE_CORE | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | 304.3966 | 30.5562 | -20.8212 | 387073.69 | 340314.35 | 232.3849 | 25.7608 | -24.8677 | 72.0117 | 340314353.58 | 21.374 | VERIFIED_COMPONENT_LEVEL_COST_MODEL | NET_EQUITY_APPROX_COMPONENT_LEVEL | ASSUMED_START_CAPITAL_RS_1000000 | RESEARCH_ONLY_NOT_PROMOTABLE |
| V0_8_CORE_PLUS_LOWVOL_5 | VERIFIED_FEES_ONLY | 313.6343 | 31.1201 | -20.8215 | 401137.01 | 0.0 | 273.9647 | 28.6215 | -22.8334 | 39.6696 | 344448194.35 | 11.6458 | VERIFIED_COMPONENT_LEVEL_COST_MODEL | NET_EQUITY_APPROX_COMPONENT_LEVEL | ASSUMED_START_CAPITAL_RS_1000000 | RESEARCH_ONLY_NOT_PROMOTABLE |
| V0_8_CORE_PLUS_LOWVOL_5 | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | 313.6343 | 31.1201 | -20.8215 | 401137.01 | 344448.19 | 239.8191 | 26.2927 | -24.8784 | 73.8152 | 344448194.35 | 21.6458 | VERIFIED_COMPONENT_LEVEL_COST_MODEL | NET_EQUITY_APPROX_COMPONENT_LEVEL | ASSUMED_START_CAPITAL_RS_1000000 | RESEARCH_ONLY_NOT_PROMOTABLE |

## Blocker Update
| variant_name | previous_cost_blocker | updated_cost_quality | cost_blocker_status | child_order_blocker | freshness_blocker | hmm_blocker | pool_b_blocker | low_vol_blocker | tiny_paper_allowed | production_allowed | live_router_allowed | final_governance_label |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0_8_SIMPLE_CORE | APPROXIMATE_COST_MODEL | VERIFIED_COMPONENT_LEVEL_COST_MODEL | REDUCED_TO_CHILD_ORDER_CAVEAT | CHILD_ORDER_EXECUTION_COST_PROOF_MISSING | WARN_STALE | HMM_HARD_GATE_BLOCKED | NOT_APPLICABLE_ZERO_WEIGHT | NOT_APPLICABLE | False | False | False | RESEARCH_ONLY_NOT_PROMOTABLE |
| V0_8_CORE_PLUS_LOWVOL_5 | APPROXIMATE_COST_MODEL | VERIFIED_COMPONENT_LEVEL_COST_MODEL | REDUCED_TO_CHILD_ORDER_CAVEAT | CHILD_ORDER_EXECUTION_COST_PROOF_MISSING | WARN_STALE | HMM_HARD_GATE_BLOCKED | POOL_B_GLOBAL_WATCH_STATUS_ZERO_WEIGHT_IN_THIS_VARIANT | LOW_VOL_PIT_SECTOR_BLOCKER | False | False | False | RESEARCH_ONLY_NOT_PROMOTABLE |

## Source Inventory
| source_name | source_file | exists | row_count | columns | role | has_required_order_fields |
| --- | --- | --- | --- | --- | --- | --- |
| V0.8 Simple Core component order ledger | reports/governance/v0_8_simple_core_replay_order_intent_ledger.csv | True | 1100 | strategy_component/variant_name/signal_date/order_date/symbol/side/quantity/price/gross_value/order_type/exit_reason/source_trade_id/source_row_id/source_file/confidence/notes | required order-intent input | True |
| V0.8 full-system component order ledger | reports/governance/v0_8_full_system_replay_order_intent_ledger.csv | True | 2394 | strategy_component/variant_name/signal_date/order_date/symbol/side/quantity/price/gross_value/order_type/exit_reason/source_trade_id/source_row_id/source_file/confidence/notes | required order-intent input | True |
| V0.8 replay metrics | reports/governance/v0_8_replay_order_intent_metrics.csv | True | 2 | variant_name/start_date/end_date/rows/return_pct/cagr_pct/max_drawdown_pct/executable_order_rows/buy_rows/sell_rows/turnover_component_gross_value/component_count/component_separation_quality/cost_model_ready/replay_fidelity/prior_return_pct/prior_cagr_pct/prior_max_drawdown_pct/promotion_status | gross performance input | False |
| V0.8 component summary | reports/governance/v0_8_replay_order_intent_component_summary.csv | True | 8 | variant_name/strategy_component/executable_rows/buy_rows/sell_rows/gross_turnover/average_weight_pct/approx_component_contribution_pct/component_separation_status/confidence | component separation evidence | False |
| Prior order-intent readiness | reports/governance/v0_8_order_intent_cost_application_readiness.csv | True | 5 | target/variant_or_engine/verified_cost_model_available/verified_cost_model_status/order_intent_ledger/order_intent_ledger_available/executable_order_intent_rows/can_apply_verified_costs/cost_verification_status/missing_fields_or_blocker/next_required_input/verified_fee_cost_reference/assumption_only_slippage_reference/total_estimated_cost_reference/effective_cost_bps_reference | before blocker evidence | False |
| HMM/V0.8 freshness-cost recertification | reports/governance/hmm_v0_8_freshness_cost_recertification_summary.csv | True | 1 | final_label/freshness_status/verified_cost_status/hmm_shadow_allowed/hmm_hard_gate_allowed/v0_8_dashboard_shadow_allowed/v0_8_tiny_paper_allowed/full_system_tiny_paper_allowed/production_allowed/blocking_or_tiny_paper_blocker_count/watch_blocker_count/exact_next_task/hard_warning/generated_at | freshness/governance evidence | False |
| Simple Core recertification | reports/governance/v0_8_simple_core_recertification_summary.csv | True | 1 | scope/final_label/dashboard_shadow_allowed/tiny_paper_allowed/production_allowed/live_router_allowed/freshness_result/freshness_warning_count/freshness_block_count/component_pass_count/component_watch_count/component_block_count/cost_quality/exact_next_task/hard_warning/generated_at | shadow/tiny paper governance evidence | False |
| V0.8 equity curve | reports/governance/v0_8_replay_order_intent_equity_curve.csv | True | 1296 | Date/V0_8_SIMPLE_CORE/V0_8_CORE_PLUS_LOWVOL_5/OLD_POOL_A_FREE_RUN/DEFENSIVE_SLEEVE_ONLY/NIFTY_BUY_HOLD/GOLD_BUY_HOLD | gross equity curve input | False |
| Broker fee config assumptions | reports/turnover_cost/broker_fee_config_assumptions.csv | True | 10 | fee_component/value/unit/applies_to/source_name/source_url_or_reference/source_status/last_verified_date/applies_to_market/applies_to_trade_type/notes | verified fee schedule | False |
| Broker fee config validation | reports/turnover_cost/broker_fee_config_validation.csv | True | 4 | check_name/status/evidence | source validation | False |
| Broker fee script | research/broker_fee_config_order_intent_ledger.py | True | 0 |  | existing model reference | False |

## Interpretation
- The verified broker-fee schedule was applied to the new V0.8 component-level order-intent ledgers.
- Two scenarios were produced: `VERIFIED_FEES_ONLY` and `VERIFIED_FEES_PLUS_10BPS_SLIPPAGE`.
- Costs are applied to synthetic component allocation transitions, not final child orders inside Old Pool A, Defensive Sleeve, Pool B, or Low-Vol.
- Fixed DP charges require an assumed capital scale because the V0.8 replay curves are normalized; this report uses Rs 1,000,000 and labels the approximation.
- This reduces the V0.8 cost blocker from approximate/missing to component-level verified cost, but it does not clear production, tiny paper, or live router governance.

## Remaining Blockers
- `WARN_STALE` freshness remains.
- `CHILD_ORDER_EXECUTION_COST_PROOF_MISSING` remains.
- `HMM_HARD_GATE_BLOCKED` remains.
- `POOL_B_WATCH_WITH_SURVIVORSHIP_WARNINGS` remains.
- `LOW_VOL_PIT_SECTOR_BLOCKER` remains for `V0_8_CORE_PLUS_LOWVOL_5`.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing. Do not route capital from this report. Treat this as component-level research cost certification only.

Generated: 2026-06-12T17:06:30
