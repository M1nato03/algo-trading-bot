# Symbol-Level Child-Order Adapters

Research-only symbol-level child-order adapter work. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Symbol-level adapters created: `True`
- Old Pool A symbol-level ready: `True`
- Pool B symbol-level ready: `True`
- Combined symbol-level ledger created: `True`
- Verified fee model applied: `True`
- Child-order execution-cost proof status: `SYMBOL_LEVEL_PROOF_AVAILABLE_FOR_SOME_COMPONENTS`
- V0.8 blocker status: `NOT_CLEARED_SYMBOL_LEVEL_MISSING`
- V0.8 child-order level remains: `COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `RECERTIFY_COST_BLOCKER_WITH_SYMBOL_LEVEL_COMPONENTS`

## Sources
| source_name | path | exists | row_count | columns | has_symbol | has_entry_date | has_exit_date | has_entry_price | has_exit_price | has_quantity_or_shares | supports_symbol_level_child_orders | caveat_blocker |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Old Pool A certified replay trades | reports/pool_a_champion_adapter/old_pool_a_champion_replay_trades.csv | True | 965 | entry_date,exit_date,ticker,entry_probability,entry_threshold,entry_regime,dist_sma_200,entry_volume,risk_amount,risk_per_share,capital_cap,shares,entry_price,exit_price,exit_reason,atr_14,initial_stop_loss_price,stop_loss_price,take_profit_price,trail_state,holding_days,entry_value,exit_value,gross_pnl,friction_cost,net_pnl,cash_after_exit,fold,test_year,replay_exit_mode,source | True | True | True | True | True | True | True | Certified archive reference only; symbol-level cost proof does not authorize execution. |
| Pool B dip_buyer_trades trade_history | dip_buyer_trades.json | True | 24 | action,avg_entry,capital_source,cost_incl_comm,date,dist_sma_pct,entry_price,exit_price,pnl,pnl_pct,reason,rsi,shares,sma200,strategy,symbol,ticker,tranche | True | False | False | True | True | True | False | Missing symbol/date/price/share fields for true child orders. |
| Pool B history trades | pool_b_history.json | True | 19 | capital_deployed,entry_date,entry_price,exit_date,exit_price,exit_reason,holding_days,pnl,pnl_pct,shares,status,symbol,ticker,trade_id,tranche | True | True | True | True | True | True | True | Runtime-derived Pool B history read-only; Pool B remains WATCH. |
| Pool B production replay trades | reports/pool_b_production_replay/pool_b_production_trades.csv | True | 6745 | date,action,ticker,tranche,shares,entry_price,signal_close,avg_entry,sma200,rsi,dist_sma_pct,trade_value,cost_incl_comm,vault_used,capital_source,reason,exit_price,proceeds,pnl,pnl_pct,vault_recharged | True | False | False | True | True | True | False |  |
| V0.8 Simple Core component order-intent ledger | reports/governance/v0_8_snapshot_simple_core_replay_order_intent_ledger.csv | True | 1100 | strategy_component,variant_name,signal_date,order_date,symbol,side,quantity,price,gross_value,order_type,exit_reason,source_trade_id,source_row_id,source_file,confidence,notes | True | False | False | False | False | True | False | V0.8 remains component-level derived, not symbol execution. |
| V0.8 full-system component order-intent ledger | reports/governance/v0_8_snapshot_full_system_replay_order_intent_ledger.csv | True | 2394 | strategy_component,variant_name,signal_date,order_date,symbol,side,quantity,price,gross_value,order_type,exit_reason,source_trade_id,source_row_id,source_file,confidence,notes | True | False | False | False | False | True | False | V0.8 remains component-level derived, not symbol execution. |
| Universal child-order schema contract | reports/execution_cost_ledger/child_order_schema_contract.csv | True | 27 | field_name,type,required,description,future_arena_relevance | False | False | False | False | False | False | False |  |
| V0.8 component-level child-order ledger | reports/execution_cost_ledger/v0_8_child_order_execution_ledger.csv | True | 6988 | strategy_id,component,source_variant,trade_id,order_id,source_row_order,date,symbol_or_asset,side,quantity_or_units,price,gross_turnover,gross_notional_before,gross_notional_after,data_source_mode,source_order_type,source_file,source_confidence,child_order_level,caveat,scenario,brokerage,stt,exchange_transaction_charges,sebi_charges,stamp_duty,dp_charges,gst,total_fees,slippage_bps,slippage_cost,total_execution_cost,net_turnover,cost_model_version | False | False | False | False | False | False | False | V0.8 remains component-level derived, not symbol execution. |

## Schema Mapping
| adapter | universal_field | source_field_or_value | mapping_type |
| --- | --- | --- | --- |
| Old Pool A | strategy_id | OLD_POOL_A | constant |
| Old Pool A | component | OLD_POOL_A_REFERENCE | constant |
| Old Pool A | source_variant | OLD_POOL_A_SYMBOL_LEVEL_FROM_CERTIFIED_TRADE_LEDGER | constant |
| Old Pool A | trade_id | row index / ticker dates | derived |
| Old Pool A | date | entry_date for BUY; exit_date for SELL | source |
| Old Pool A | symbol_or_asset | ticker | source |
| Old Pool A | quantity_or_units | shares | source |
| Old Pool A | price | entry_price or exit_price | source |
| Pool B | strategy_id | POOL_B | constant |
| Pool B | component | POOL_B_RECOVERY | constant |
| Pool B | source_variant | POOL_B_SYMBOL_LEVEL_FROM_HISTORY_LEDGER | constant |
| Pool B | trade_id | trade_id | source |
| Pool B | date | entry_date for BUY; exit_date for SELL | source |
| Pool B | symbol_or_asset | ticker or symbol | source |
| Pool B | quantity_or_units | shares | source |
| Pool B | price | entry_price or exit_price | source |

## True Symbol-Level Ledgers Created
- Old Pool A rows: `3860`
- Pool B rows: `48`
- Combined rows: `3908`

## Blocked Or Non-Symbol Sources
| source_name | path | exists | row_count | columns | has_symbol | has_entry_date | has_exit_date | has_entry_price | has_exit_price | has_quantity_or_shares | supports_symbol_level_child_orders | caveat_blocker |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Pool B dip_buyer_trades trade_history | dip_buyer_trades.json | True | 24 | action,avg_entry,capital_source,cost_incl_comm,date,dist_sma_pct,entry_price,exit_price,pnl,pnl_pct,reason,rsi,shares,sma200,strategy,symbol,ticker,tranche | True | False | False | True | True | True | False | Missing symbol/date/price/share fields for true child orders. |
| Pool B production replay trades | reports/pool_b_production_replay/pool_b_production_trades.csv | True | 6745 | date,action,ticker,tranche,shares,entry_price,signal_close,avg_entry,sma200,rsi,dist_sma_pct,trade_value,cost_incl_comm,vault_used,capital_source,reason,exit_price,proceeds,pnl,pnl_pct,vault_recharged | True | False | False | True | True | True | False |  |
| V0.8 Simple Core component order-intent ledger | reports/governance/v0_8_snapshot_simple_core_replay_order_intent_ledger.csv | True | 1100 | strategy_component,variant_name,signal_date,order_date,symbol,side,quantity,price,gross_value,order_type,exit_reason,source_trade_id,source_row_id,source_file,confidence,notes | True | False | False | False | False | True | False | V0.8 remains component-level derived, not symbol execution. |
| V0.8 full-system component order-intent ledger | reports/governance/v0_8_snapshot_full_system_replay_order_intent_ledger.csv | True | 2394 | strategy_component,variant_name,signal_date,order_date,symbol,side,quantity,price,gross_value,order_type,exit_reason,source_trade_id,source_row_id,source_file,confidence,notes | True | False | False | False | False | True | False | V0.8 remains component-level derived, not symbol execution. |
| Universal child-order schema contract | reports/execution_cost_ledger/child_order_schema_contract.csv | True | 27 | field_name,type,required,description,future_arena_relevance | False | False | False | False | False | False | False |  |
| V0.8 component-level child-order ledger | reports/execution_cost_ledger/v0_8_child_order_execution_ledger.csv | True | 6988 | strategy_id,component,source_variant,trade_id,order_id,source_row_order,date,symbol_or_asset,side,quantity_or_units,price,gross_turnover,gross_notional_before,gross_notional_after,data_source_mode,source_order_type,source_file,source_confidence,child_order_level,caveat,scenario,brokerage,stt,exchange_transaction_charges,sebi_charges,stamp_duty,dp_charges,gst,total_fees,slippage_bps,slippage_cost,total_execution_cost,net_turnover,cost_model_version | False | False | False | False | False | False | False | V0.8 remains component-level derived, not symbol execution. |

## Cost Summary
| source_variant | component | scenario | order_rows | gross_turnover | total_verified_fees | total_slippage | total_execution_cost | effective_cost_bps | child_order_level |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OLD_POOL_A_SYMBOL_LEVEL_FROM_CERTIFIED_TRADE_LEDGER | OLD_POOL_A_REFERENCE | VERIFIED_FEES_ONLY | 1930 | 584658851.48 | 664959.84 | 0.0 | 664959.84 | 11.3735 | SYMBOL_LEVEL |
| OLD_POOL_A_SYMBOL_LEVEL_FROM_CERTIFIED_TRADE_LEDGER | OLD_POOL_A_REFERENCE | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | 1930 | 584658851.48 | 664959.84 | 584658.85 | 1249618.69 | 21.3735 | SYMBOL_LEVEL |
| POOL_B_SYMBOL_LEVEL_FROM_HISTORY_LEDGER | POOL_B_RECOVERY | VERIFIED_FEES_ONLY | 24 | 689197.1 | 878.72 | 0.0 | 878.72 | 12.75 | SYMBOL_LEVEL |
| POOL_B_SYMBOL_LEVEL_FROM_HISTORY_LEDGER | POOL_B_RECOVERY | VERIFIED_FEES_PLUS_10BPS_SLIPPAGE | 24 | 689197.1 | 878.72 | 689.2 | 1567.92 | 22.75 | SYMBOL_LEVEL |

## Governance Readiness
| symbol_level_adapters_created | old_pool_a_symbol_level_ready | pool_b_symbol_level_ready | combined_symbol_level_ledger_created | verified_fee_model_applied | child_order_execution_cost_proof_status | v0_8_blocker_status | v0_8_child_order_level | tiny_paper_allowed | production_allowed | live_router_allowed | exact_next_task | hard_warning | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| True | True | True | True | True | SYMBOL_LEVEL_PROOF_AVAILABLE_FOR_SOME_COMPONENTS | NOT_CLEARED_SYMBOL_LEVEL_MISSING | COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION | False | False | False | RECERTIFY_COST_BLOCKER_WITH_SYMBOL_LEVEL_COMPONENTS | This does not authorize live trading, broker execution, tiny paper, or production routing. | 2026-06-17T02:34:36 |

## V0.8 Interpretation
V0.8 remains `COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION`. The symbol-level adapters prove that some component source ledgers can emit true symbol-level orders, but they do not make V0.8 itself symbol-level because V0.8 still consumes component proxy transitions.

## Governance Recertification
The follow-up V0.8 blocker recertification is recorded in `docs/strategy_dossiers/V0_8_EXECUTION_COST_BLOCKER_RECERTIFICATION.md`.

Final execution-cost blocker status after this adapter work: `CHILD_ORDER_COST_PROOF_PARTIALLY_REDUCED_SYMBOL_LEVEL_FOR_SOME_COMPONENTS`. This reduces but does not clear the V0.8 cost blocker.

## Arena Readiness
Future strategy arena candidates can now be required to export symbol-level child-order rows in the universal contract. Component-level rows remain acceptable for rough research comparison, but they cannot clear execution-cost proof.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-17T02:34:36
