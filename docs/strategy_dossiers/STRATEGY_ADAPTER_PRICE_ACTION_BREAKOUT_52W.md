# Strategy Adapter: Price Action Breakout 52W

Research-only Strategy Arena adapter. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Adapter created: `True`
- Source mode: `SNAPSHOT_REBUILT_FIXED_RULES`
- Trade ledger created: `True`
- Child-order ledger created: `True`
- Cost model applied: `True`
- Leakage check status: `PASS`
- Arena rank eligible: `True`
- Promotion eligible: `False`
- Exact next task: `RERUN_ARENA_BASELINE_RANKER_WITH_PRICE_ACTION`

## Source Mode
The prior breakout robustness trade ledger was inspected, but it lacks entry and exit prices. The adapter therefore rebuilt the fixed prior-best 52-week breakout baseline from the validated V0.8 research snapshot OHLCV cache.

## Fixed Signal, Entry, And Exit Assumptions
- Universe: available equity CSVs under `reports/research_snapshots/v0_8_market_data_refresh/data_cache`.
- Research window: entries from `2020-01-01` onward; older snapshot rows are used only to warm up 252-day highs and moving averages.
- Signal: close above prior 252-trading-day high, where the high uses `High.shift(1).rolling(252).max()`.
- Filters: volume at least `2.0x` 20-day average; close above SMA50 and SMA200; no RSI filter.
- Entry: next available close after signal.
- Exit: 2x ATR global hard stop, or 30 bars without +1 ATR progress, or force-close at final snapshot bar.
- Sizing: fixed 5% of Rs 1,000,000 start capital per trade.

## Leakage Controls
The breakout threshold excludes the current day, entry occurs on the next row, and this adapter does not optimize or tune parameters. The source still remains research-only because PIT/corporate-action evidence for this standalone adapter is not promotion-grade.

## Cost Model Used
The child-order ledger applies the same source-labeled Zerodha/Kite equity-delivery fee model used by the universal child-order ledger: delivery brokerage Rs 0, STT, NSE transaction charges, SEBI charges, GST, buy-side stamp duty, DP charges on sell exits, and separate assumption-only 10 bps slippage.

## Gross / Net Performance Summary
| strategy_id | source_variant | candidate_status | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | turnover | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | start_date | end_date | data_source_mode | cost_proof_level | leakage_check_status | arena_rank_eligible | promotion_eligible | pit_status | governance_status | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PRICE_ACTION_BREAKOUT_52W | BREAKOUT_52W_FIXED_CONFIG_514 | READY_FOR_ARENA_BASELINE_RANKING | 993.9229 | 990.7906 | 988.1367 | 44.9425 | -37.9308 | 166 | 332 | 26539228.97 | 34.9398 | 119.7498 | -26.3321 | 5.7863 | 2020-01-06 | 2026-06-12 | SNAPSHOT_REBUILT_FIXED_RULES | SYMBOL_LEVEL_PROOF_AVAILABLE | PASS | True | False | RESEARCH_ONLY_PIT_NOT_PROVEN | RESEARCH_ONLY_ARENA_BASELINE | Fixed-rule research adapter; snapshot data/corporate-action/PIT evidence not promotion-grade. |

## Cost Summary
| strategy_id | source_variant | order_count | gross_turnover | total_verified_fees | total_slippage | total_execution_cost | effective_cost_bps | fee_model_applied | slippage_status | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PRICE_ACTION_BREAKOUT_52W | BREAKOUT_52W_FIXED_CONFIG_514 | 332 | 26539228.97 | 31323.39 | 26539.23 | 57862.62 | 21.8027 | ZERODHA_EQUITY_DELIVERY_VERIFIED_FEES_2026_06_04 | ASSUMPTION_ONLY_10BPS | Symbol-level research orders; not production execution proof. |

## Source Inventory
| path | exists | source_type | row_count | has_trade_ledger | has_equity_curve | has_symbol | has_entry_date | has_exit_date | has_entry_price | has_exit_price | adapter_usable | blocker_or_caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| research/breakout_robustness_experiment.py | True | script | 0 | False | False | False | False | False | False | False | False |  |
| reports/breakout_robustness_experiments/breakout_robustness_summary.csv | True | csv | 540 | False | False | False | False | False | False | False | False |  |
| reports/breakout_robustness_experiments/breakout_robustness_trades.csv | True | csv | 651000 | True | False | True | True | True | False | False | False | PRIOR_LEDGER_HAS_DATES_AND_RETURNS_BUT_NO_PRICES; SNAPSHOT_REBUILD_REQUIRED |
| reports/breakout_robustness_experiments/breakout_robustness_report.md | True | markdown | 0 | False | False | False | False | False | False | False | False |  |
| reports/strategy_arena/strategy_arena_input_contract.csv | True | csv | 18 | False | False | False | False | False | False | False | False |  |
| reports/strategy_arena/strategy_arena_output_contract.csv | True | csv | 23 | False | False | False | False | False | False | False | False |  |
| reports/strategy_arena/strategy_arena_candidate_registry.csv | True | csv | 8 | False | False | False | False | False | False | False | False |  |
| reports/strategy_arena/strategy_arena_cost_interface_mapping.csv | True | csv | 10 | False | False | False | False | False | False | False | False |  |
| reports/execution_cost_ledger/child_order_schema_contract.csv | True | csv | 27 | False | False | False | False | False | False | False | False |  |
| reports/turnover_cost/broker_fee_config_assumptions.csv | True | csv | 10 | False | False | False | False | False | False | False | False |  |
| reports/turnover_cost/broker_fee_config_validation.csv | True | csv | 4 | False | False | False | False | False | False | False | False |  |
| reports/research_snapshots/v0_8_market_data_refresh/data_cache | True | folder | 72 | False | False | False | False | False | False | False | False | VALIDATED_RESEARCH_SNAPSHOT_USED_FOR_FIXED_RULE_REBUILD |

## Why It Is Not Promotion Eligible
The adapter makes Price Action Breakout 52W comparable inside the research arena, but it does not clear production governance. The data source is a research snapshot, PIT/corporate-action promotion evidence is not complete, and this task does not authorize tiny paper, production routing, broker execution, or live trading.

## Recommended Next Task
`RERUN_ARENA_BASELINE_RANKER_WITH_PRICE_ACTION`

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-17T20:32:57

## Price Action 52W OOS / Walk-Forward Validation Update
- Final validation label: `PRICE_ACTION_52W_OOS_WATCH_SHADOW_RESEARCH`
- OOS status: `PASS`
- Walk-forward status: `PASS`
- Arena rank eligible after validation: `True`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_ROBUSTNESS_STRESS_TESTS`

## Price Action 52W Robustness Stress Update
- Final stress label: `PRICE_ACTION_52W_STRESS_BLOCKED`
- Arena rank eligible after stress: `False`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_RISK_OVERLAY_EXPERIMENT`

## Price Action 52W Risk Overlay Update
- Final overlay label: `PRICE_ACTION_52W_VALIDATION_FIRST_FRONTIER_SHADOW_CANDIDATE`
- Previous conservative selected candidate: `COMBO_ATR3_PARTIAL25`
- Selected frontier candidate variant: `VOL_TOP25_SKIP`
- Selected frontier return/DD: `976.632%` / `-31.7092%`
- Selected frontier OOS/WF status: `PASS`
- Arena rank eligible: `True`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE`

## Price Action 52W Fill Realism Update
- Fill realism label: `PRICE_ACTION_52W_FILL_REALISM_BLOCKED`
- Fill realism status: `BLOCK`
- Selected candidate: `VOL_TOP25_SKIP`
- Next-open return/DD: `969.6843%` / `-32.219%`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE`

## Price Action 52W Arena Status Recertification
- Final label: `PRICE_ACTION_52W_SHADOW_ARENA_CHAMPION_CANDIDATE_FILL_REALISM_WATCH`
- Arena rank eligible: `True`
- Shadow champion candidate: `True`
- Promotion eligible: `False`
- Main shadow-only reason: `Research-only candidate: worse-of open/close drawdown WATCH, PIT/corporate-action/live execution proof not promotion-grade.`
- Next task: `UPDATE_ARENA_RANKER_WITH_RECERTIFIED_PRICE_ACTION`

## Post-Sizing Arena Recertification
- Main shadow candidate: `PRICE_ACTION_BREAKOUT_52W / VOL_TOP25_SKIP / NEXT_CLOSE_DELAYED / D_NIFTY_HALF_BELOW200`
- Return / max DD: `975.1628%` / `-30.4032%`
- OOS / WF / stress / concentration: `WATCH / PASS / PASS / WATCH`
- Final label: `PRICE_ACTION_52W_POST_SIZING_SHADOW_ARENA_CHAMPION_WATCH`
- Promotion, tiny paper, production, and live routing remain blocked.
- Next task: `UPDATE_ARENA_RANKER_WITH_POST_SIZING_PRICE_ACTION`

## Supertrend Adapter v2
- Best standalone: `ST_7_3 / NEXT_CLOSE` at `187.7167%` net / `-8.6276%` DD
- OOS / WF / stress / fill: `WATCH / WATCH / PASS / PASS`
- Best role hypothesis: `EXIT_OVERLAY` (`PROMISING`)
- Final label: `SUPERTREND_V2_STANDALONE_SHADOW_CANDIDATE`
- Promotion, tiny paper, production, and live routing remain blocked.
- Next task: `BUILD_STRATEGY_INTERACTION_ARENA_V0_1`
