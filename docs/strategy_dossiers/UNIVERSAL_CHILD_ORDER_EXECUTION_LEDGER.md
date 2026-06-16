# Universal Child-Order Execution-Cost Ledger

Research-only cost-ledger infrastructure. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Child-order ledger created: `True`
- Child-order level: `COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION`
- Verified broker fee model applied: `True`
- Slippage model applied: `True`
- Cost reconciliation status: `MATCHES_COMPONENT_COST_MODEL`
- Child-order cost proof status: `PARTIALLY_REDUCED_COMPONENT_LEVEL`
- V0.8 label remains: `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `BUILD_SYMBOL_LEVEL_CHILD_ORDER_ADAPTERS`

## What Source Ledgers Were Used
| source_name | path | exists | row_count | columns | executable_transition_rows | supports_symbol_level_orders | supports_component_level_orders | limitation_caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0.8 Simple Core snapshot order-intent ledger | reports/governance/v0_8_snapshot_simple_core_replay_order_intent_ledger.csv | True | 1100 | strategy_component,variant_name,signal_date,order_date,symbol,side,quantity,price,gross_value,order_type,exit_reason,source_trade_id,source_row_id,source_file,confidence,notes | 1100 | False | True | Component-level derived transitions only; not true symbol-level child orders. |
| V0.8 full-system snapshot order-intent ledger | reports/governance/v0_8_snapshot_full_system_replay_order_intent_ledger.csv | True | 2394 | strategy_component,variant_name,signal_date,order_date,symbol,side,quantity,price,gross_value,order_type,exit_reason,source_trade_id,source_row_id,source_file,confidence,notes | 2394 | False | True | Component-level derived transitions only; not true symbol-level child orders. |
| V0.8 snapshot order-intent metrics | reports/governance/v0_8_snapshot_replay_order_intent_metrics.csv | True | 2 | variant_name,start_date,end_date,rows,return_pct,cagr_pct,max_drawdown_pct,executable_order_rows,buy_rows,sell_rows,turnover_component_gross_value,component_count,component_separation_quality,cost_model_ready,replay_fidelity,prior_return_pct,prior_cagr_pct,prior_max_drawdown_pct,data_source_mode,snapshot_replay_validated,snapshot_latest_data_date,component_curve_source_mode,component_curve_caveat,promotion_status | 0 | False | False |  |
| V0.8 snapshot verified component cost summary | reports/governance/v0_8_snapshot_verified_component_cost_summary.csv | True | 4 | variant_name,scenario,order_rows,buy_rows,sell_rows,gross_turnover_rupees,total_verified_fees,total_slippage,total_cost,effective_cost_bps,assumed_start_capital_rupees,cost_quality_label,net_equity_method,remaining_caveat | 0 | False | False |  |
| V0.8 snapshot cost-adjusted performance | reports/governance/v0_8_snapshot_cost_adjusted_performance_comparison.csv | True | 4 | variant_name,scenario,gross_return_pct,gross_cagr_pct,gross_max_drawdown_pct,total_verified_fees,total_slippage,net_return_pct,net_cagr_pct,net_max_drawdown_pct,cost_drag_pct_points,turnover_rupees,effective_bps_cost,cost_quality_label,net_equity_method,capital_scale_assumption,data_source_mode,snapshot_replay_validated,component_curve_source_mode,component_curve_caveat,promotion_status | 0 | False | False |  |
| V0.8 snapshot summary | reports/full_system_replay_snapshot/full_system_v0_8_snapshot_summary.csv | True | 15 | variant,data_quality,total_return_pct,cagr_pct,max_drawdown_pct,return_drawdown_score,return_2022_pct,return_2023_pct,return_2024_pct,return_2025_pct,years_beating_nifty,years_beating_defensive_sleeve,years_beating_gold,excess_return_vs_nifty_pct,excess_return_vs_defensive_sleeve_pct,excess_return_vs_gold_pct,worst_year_pct,best_year_pct,average_exposure_pct,years_beating_old_pool_a,excess_return_vs_old_pool_a_pct,drawdown_improvement_vs_old_pool_a_pct,years_beating_v0_4,excess_return_vs_v0_4_pct,drawdown_improvement_vs_v0_4_pct,years_beating_v0_7,excess_return_vs_v0_7_pct,drawdown_improvement_vs_v0_7_pct,hmm_posture_switch_count,average_risk_allocation_pct,average_defensive_allocation_pct,average_old_pool_a_allocation_pct,average_pool_b_allocation_pct,average_low_vol_allocation_pct,dominant_hmm_posture,rows,data_source_mode,data_dir_used,latest_data_date_used,missing_symbols,stale_symbols,snapshot_validation_status,prior_total_return_pct,prior_cagr_pct,prior_max_drawdown_pct,return_shift_vs_prior_pct,cagr_shift_vs_prior_pct,max_dd_shift_vs_prior_pct | 0 | False | False |  |
| V0.8 snapshot equity curve | reports/full_system_replay_snapshot/full_system_v0_8_snapshot_equity_curve.csv | True | 1296 | Date,OLD_POOL_A_FREE_RUN,POOL_A_HMM_RECOVERY_SCORE_SOFT,POOL_A_HMM_RECOVERY_SCORE_STRICT,POOL_A_HMM_TRAIN_EXPANDING_SOFT,POOL_A_HMM_TRAIN_EXPANDING_STRICT,V0_8_SIMPLE_CORE,V0_8_CORE_PLUS_POOLB_5,V0_8_CORE_PLUS_POOLB_10,V0_8_CORE_PLUS_LOWVOL_5,V0_8_CORE_PLUS_POOLB_LOWVOL_5_EACH,FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10,FULL_SYSTEM_V0_4_ROUTER,DEFENSIVE_SLEEVE_ONLY,NIFTY_BUY_HOLD,GOLD_BUY_HOLD | 0 | False | False |  |
| V0.8 post-cost governance summary | reports/governance/v0_8_post_cost_governance_summary.csv | True | 1 | recertification_scope,v0_8_simple_core_label,full_system_label,hmm_label,old_pool_a_label,previous_cost_blocker,current_cost_quality,cost_blocker_status,cost_caveat,net_equity_method,dashboard_shadow_comparator_allowed,research_comparison_allowed,tiny_paper_allowed,production_allowed,live_router_allowed,hmm_hard_gate_allowed,freshness_status,snapshot_replay_validated,component_curve_source_mode,component_curve_caveat,simple_core_cost_scenarios,full_system_cost_scenarios,open_blocker_count,simple_previous_label,verified_cost_blocker_evidence,exact_next_task,hard_warning,generated_at | 0 | False | False |  |
| Broker fee config assumptions | reports/turnover_cost/broker_fee_config_assumptions.csv | True | 10 | fee_component,value,unit,applies_to,source_name,source_url_or_reference,source_status,last_verified_date,applies_to_market,applies_to_trade_type,notes | 0 | False | False |  |
| Broker fee config validation | reports/turnover_cost/broker_fee_config_validation.csv | True | 4 | check_name,status,evidence | 0 | False | False |  |
| Existing V0.8 verified fee script | research/v0_8_verified_component_cost_application.py | True | 0 |  | 0 | False | False |  |
| V0.8 final shadow governance lock | docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md | True | 46 | # V0.8 Final Shadow Governance Lock | 0 | False | False |  |

## Ledger Contract
| field_name | type | required | description | future_arena_relevance |
| --- | --- | --- | --- | --- |
| strategy_id | string | True | Strategy or tournament participant id. | Primary join key for future arena candidates. |
| component | string | True | Portfolio component or sleeve. | Supports component-level attribution. |
| source_variant | string | True | Source replay variant. | Allows multiple arena variants in one ledger. |
| trade_id | string | False | Source trade id if available. | Links to trade-level simulators. |
| order_id | string | True | Stable child-order id. | Required for order-level cost reconciliation. |
| date | date | True | Order or rebalance date. | Calendar alignment for cost attribution. |
| symbol_or_asset | string | True | Tradable symbol, asset, or component proxy. | Future symbol-level execution key. |
| side | enum | True | BUY / SELL / REBALANCE_BUY / REBALANCE_SELL. | Separates entry/exit/rebalance costs. |
| quantity_or_units | float | True | Quantity or synthetic component units. | Scales costs and future fills. |
| price | float | True | Execution/reference price. | Allows notional reconstruction. |
| gross_turnover | float | True | Absolute turnover before costs. | Core cost denominator. |
| gross_notional_before | float | True | Component notional before order. | Transition audit. |
| gross_notional_after | float | True | Component notional after order. | Transition audit. |
| brokerage | float | True | Brokerage fee. | Broker-specific fee hook. |
| stt | float | True | Securities transaction tax. | India equity delivery statutory cost. |
| exchange_transaction_charges | float | True | Exchange transaction charges. | Broker/exchange cost hook. |
| sebi_charges | float | True | SEBI turnover charges. | India statutory cost. |
| stamp_duty | float | True | Buy-side stamp duty. | India statutory cost. |
| gst | float | True | GST on eligible charges. | Tax model hook. |
| total_fees | float | True | Verified fees excluding slippage. | Fees-only performance scenario. |
| slippage_bps | float | True | Slippage assumption in bps. | Arena execution-quality scenario input. |
| slippage_cost | float | True | Assumption-only slippage cost. | Separates verified vs assumption-only cost. |
| total_execution_cost | float | True | Fees plus slippage. | Net performance adjustment. |
| net_turnover | float | True | Turnover after execution cost. | Cash-impact approximation. |
| data_source_mode | string | True | Research snapshot/default/source mode. | Freshness/governance label propagation. |
| cost_model_version | string | True | Broker fee model version. | Reproducible fee-model contract. |
| caveat | string | True | Known limitation. | Prevents arena overclaiming. |

## V0.8 Build Plan
| source_variant | source_file | source_rows | required_columns_present | supports_symbol_level_orders | supports_component_level_orders | planned_action | child_order_level | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0_8_SIMPLE_CORE | reports/governance/v0_8_snapshot_simple_core_replay_order_intent_ledger.csv | 1100 | True | False | True | BUILD_COMPONENT_LEVEL_DERIVED_CHILD_ORDERS | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | Do not fake symbol-level execution; V0.8 source rows are component proxy transitions. |
| V0_8_CORE_PLUS_LOWVOL_5 | reports/governance/v0_8_snapshot_full_system_replay_order_intent_ledger.csv | 2394 | True | False | True | BUILD_COMPONENT_LEVEL_DERIVED_CHILD_ORDERS | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | Do not fake symbol-level execution; V0.8 source rows are component proxy transitions. |

## Fee Model Used
The ledger mirrors the source-labeled Zerodha/Kite equity-delivery fee model already used by V0.8 component-cost certification: delivery brokerage Rs 0, STT on buy/sell turnover, NSE transaction charges, SEBI charges, GST, buy-side stamp duty, and DP charges on sell-side component exits. Slippage is kept separate as an assumption-only 10 bps scenario.

## Cost-Adjusted Results
| source_variant | scenario | gross_return_pct | gross_cagr_pct | gross_max_drawdown_pct | child_order_net_return_pct | child_order_net_cagr_pct | child_order_net_max_drawdown_pct | previous_component_cost_net_return_pct | difference_vs_previous_component_cost_return_pct | cost_reconciliation_status | reason_for_drift | promotion_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0_8_CORE_PLUS_LOWVOL_5 | VERIFIED_FEES_ONLY | 357.1407 | 33.6466 | -23.0643 | 315.7534 | 31.2481 | -25.1123 | 315.7534 | 2.7e-05 | MATCHES_COMPONENT_COST_MODEL |  | RESEARCH_ONLY_NOT_PROMOTABLE |
| V0_8_CORE_PLUS_LOWVOL_5 | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | 357.1407 | 33.6466 | -23.0643 | 280.0632 | 29.0192 | -27.1707 | 280.0632 | 1.5e-05 | MATCHES_COMPONENT_COST_MODEL |  | RESEARCH_ONLY_NOT_PROMOTABLE |
| V0_8_SIMPLE_CORE | VERIFIED_FEES_ONLY | 346.9321 | 33.0718 | -23.0639 | 306.9768 | 30.7148 | -25.0852 | 306.9768 | -3.3e-05 | MATCHES_COMPONENT_COST_MODEL |  | RESEARCH_ONLY_NOT_PROMOTABLE |
| V0_8_SIMPLE_CORE | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | 346.9321 | 33.0718 | -23.0639 | 271.719 | 28.4738 | -27.1612 | 271.719 | -1.4e-05 | MATCHES_COMPONENT_COST_MODEL |  | RESEARCH_ONLY_NOT_PROMOTABLE |

## Cost Summary
| source_variant | scenario | child_order_level | order_rows | gross_turnover | total_verified_fees | total_slippage | total_execution_cost | effective_cost_bps | fee_model_applied | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0_8_CORE_PLUS_LOWVOL_5 | VERIFIED_FEES_ONLY | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 2394 | 360278965.59 | 418808.99 | 0.0 | 418808.99 | 11.6246 | ZERODHA_EQUITY_DELIVERY_VERIFIED_FEES_2026_06_04 | Component-level derived, not symbol execution proof. |
| V0_8_CORE_PLUS_LOWVOL_5 | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 2394 | 360278965.59 | 418808.99 | 360278.97 | 779087.95 | 21.6246 | ZERODHA_EQUITY_DELIVERY_VERIFIED_FEES_2026_06_04 | Component-level derived, not symbol execution proof. |
| V0_8_SIMPLE_CORE | VERIFIED_FEES_ONLY | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 1100 | 355876343.54 | 404385.31 | 0.0 | 404385.31 | 11.3631 | ZERODHA_EQUITY_DELIVERY_VERIFIED_FEES_2026_06_04 | Component-level derived, not symbol execution proof. |
| V0_8_SIMPLE_CORE | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 1100 | 355876343.54 | 404385.31 | 355876.34 | 760261.65 | 21.3631 | ZERODHA_EQUITY_DELIVERY_VERIFIED_FEES_2026_06_04 | Component-level derived, not symbol execution proof. |

## Component Cost Summary
| source_variant | component | scenario | child_order_level | order_rows | buy_or_rebalance_buy_rows | sell_or_rebalance_sell_rows | gross_turnover | total_verified_fees | total_slippage | total_execution_cost | effective_cost_bps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0_8_CORE_PLUS_LOWVOL_5 | DEFENSIVE_SLEEVE | VERIFIED_FEES_ONLY | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 550 | 274 | 276 | 179939344.74 | 204574.54 | 0.0 | 204574.54 | 11.3691 |
| V0_8_CORE_PLUS_LOWVOL_5 | DEFENSIVE_SLEEVE | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 550 | 274 | 276 | 179939344.74 | 204574.54 | 179939.35 | 384513.88 | 21.3691 |
| V0_8_CORE_PLUS_LOWVOL_5 | LOW_VOL | VERIFIED_FEES_ONLY | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 922 | 506 | 416 | 9356158.08 | 16780.43 | 0.0 | 16780.43 | 17.9352 |
| V0_8_CORE_PLUS_LOWVOL_5 | LOW_VOL | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 922 | 506 | 416 | 9356158.08 | 16780.43 | 9356.16 | 26136.59 | 27.9352 |
| V0_8_CORE_PLUS_LOWVOL_5 | OLD_POOL_A_REFERENCE | VERIFIED_FEES_ONLY | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 922 | 444 | 478 | 170983462.77 | 197454.02 | 0.0 | 197454.02 | 11.5481 |
| V0_8_CORE_PLUS_LOWVOL_5 | OLD_POOL_A_REFERENCE | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 922 | 444 | 478 | 170983462.77 | 197454.02 | 170983.46 | 368437.48 | 21.5481 |
| V0_8_SIMPLE_CORE | DEFENSIVE_SLEEVE | VERIFIED_FEES_ONLY | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 550 | 277 | 273 | 178161564.71 | 202545.86 | 0.0 | 202545.86 | 11.3687 |
| V0_8_SIMPLE_CORE | DEFENSIVE_SLEEVE | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 550 | 277 | 273 | 178161564.71 | 202545.86 | 178161.56 | 380707.42 | 21.3687 |
| V0_8_SIMPLE_CORE | OLD_POOL_A_REFERENCE | VERIFIED_FEES_ONLY | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 550 | 274 | 276 | 177714778.83 | 201839.45 | 0.0 | 201839.45 | 11.3575 |
| V0_8_SIMPLE_CORE | OLD_POOL_A_REFERENCE | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | 550 | 274 | 276 | 177714778.83 | 201839.45 | 177714.78 | 379554.23 | 21.3575 |

## Reconciliation Vs Previous Component-Level Cost
V0.8 source ledgers are component-level derived transitions, not true symbol child orders. The new universal ledger therefore matches the existing component-cost model when the same assumptions are applied, but it only partially reduces the blocker. It does not prove symbol-level child execution inside Old Pool A, Defensive Sleeve, Low-Vol, or Pool B.

## V0.8 Simple Core Snapshot Figures
| source_variant | scenario | gross_return_pct | gross_cagr_pct | gross_max_drawdown_pct | child_order_net_return_pct | child_order_net_cagr_pct | child_order_net_max_drawdown_pct | previous_component_cost_net_return_pct | difference_vs_previous_component_cost_return_pct | cost_reconciliation_status | reason_for_drift | promotion_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0_8_SIMPLE_CORE | VERIFIED_FEES_ONLY | 346.9321 | 33.0718 | -23.0639 | 306.9768 | 30.7148 | -25.0852 | 306.9768 | -3.3e-05 | MATCHES_COMPONENT_COST_MODEL |  | RESEARCH_ONLY_NOT_PROMOTABLE |
| V0_8_SIMPLE_CORE | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | 346.9321 | 33.0718 | -23.0639 | 271.719 | 28.4738 | -27.1612 | 271.719 | -1.4e-05 | MATCHES_COMPONENT_COST_MODEL |  | RESEARCH_ONLY_NOT_PROMOTABLE |

## Governance Readiness
| child_order_ledger_created | child_order_level | verified_broker_fee_model_applied | slippage_model_applied | cost_reconciliation_status | child_order_execution_cost_proof_status | tiny_paper_allowed | production_allowed | live_router_allowed | v0_8_final_label | remaining_blockers | exact_next_task | hard_warning | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| True | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | True | True | MATCHES_COMPONENT_COST_MODEL | PARTIALLY_REDUCED_COMPONENT_LEVEL | False | False | False | V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT | OLD_POOL_A_CERTIFIED_REFERENCE_NOT_SNAPSHOT_NATIVE;HMM_REQUIRES_RETRAIN_WRAPPER;LOW_VOL_PIT_SECTOR_BLOCKER;POOL_B_WATCH_OR_GOVERNANCE_BLOCKER | BUILD_SYMBOL_LEVEL_CHILD_ORDER_ADAPTERS | This does not authorize live trading, broker execution, tiny paper, or production routing. | 2026-06-17T02:17:50 |

## Arena-Readiness Note
The schema in `child_order_schema_contract.csv` is the future cost interface for a strategy arena/tournament lab. Arena candidates should emit this contract directly. Component-level proxy rows are accepted for research comparison, but only symbol-level rows can clear execution-cost proof.

## Symbol-Level Recertification Update
Follow-up recertification is recorded in `docs/strategy_dossiers/V0_8_EXECUTION_COST_BLOCKER_RECERTIFICATION.md`.

The universal ledger remains valid as the component-level V0.8 cost framework. Symbol-level adapters now add proof for Old Pool A certified replay trades and limited Pool B history, reducing the blocker to `CHILD_ORDER_COST_PROOF_PARTIALLY_REDUCED_SYMBOL_LEVEL_FOR_SOME_COMPONENTS`. V0.8 itself remains `COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION`.

## Remaining Blockers
- `OLD_POOL_A_CERTIFIED_REFERENCE_NOT_SNAPSHOT_NATIVE`
- `HMM_REQUIRES_RETRAIN_WRAPPER`
- `LOW_VOL_PIT_SECTOR_BLOCKER`
- `POOL_B_WATCH_OR_GOVERNANCE_BLOCKER`
- Symbol-level child-order adapters are still needed before cost proof can be fully cleared.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-17T02:17:51
