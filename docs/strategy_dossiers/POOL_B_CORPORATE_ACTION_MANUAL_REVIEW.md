# Pool B Corporate-Action Manual Review

## Executive Verdict

Pool B health recommendation: **WATCH_CONTINUE**.
Corporate-action blocker status: **CLEARED**.
Canonical B_RECOVERY_TREND material blockers found: **0**.

This audit did not promote Pool B. Pool B remains WATCH with `shadow_or_tiny_paper_only` router permission.

## Flagged Symbol List

| symbol | reason_flagged | canonical_trade_count | first_trade_date | last_trade_date | local_price_chain_exists | yfinance_fetch_status | suspicious_jump_dates | jump_trade_date_overlap_count | jump_holding_window_overlap_count | corporate_action_classification |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 532714.BO | FAILED_SYMBOL_MAPPING | 0 |  |  | False | SYMBOL_MAPPING_MISSING |  | 0 | 0 | CLEARED_NO_TRADE_OVERLAP |
| 532714.NS | FAILED_SYMBOL_MAPPING | 0 |  |  | False | SYMBOL_MAPPING_MISSING |  | 0 | 0 | CLEARED_NO_TRADE_OVERLAP |
| ADANIENT.NS | MANUAL_REVIEW_REQUIRED | 107 | 2023-02-28 | 2026-04-24 | True | FETCH_OK | 2015-06-03;2019-05-20;2023-02-01;2023-02-02 | 0 | 0 | REDUCED_TO_WARN_ADJUSTED_PRICE_OK |
| APARINDS.NS | MANUAL_REVIEW_REQUIRED | 58 | 2022-02-24 | 2026-01-23 | True | FETCH_OK |  | 0 | 0 | REDUCED_TO_WARN_ADJUSTED_PRICE_OK |
| AXISBANK.NS | MANUAL_REVIEW_REQUIRED | 124 | 2022-03-07 | 2025-04-11 | True | FETCH_OK | 2020-03-23 | 0 | 0 | CLEARED_NO_TRADE_OVERLAP |
| BAJAJFINSV.NS | MANUAL_REVIEW_REQUIRED | 155 | 2022-03-07 | 2026-05-29 | True | FETCH_OK | 2020-03-23 | 0 | 0 | CLEARED_NO_TRADE_OVERLAP |
| BSE.NS | MANUAL_REVIEW_REQUIRED | 21 | 2022-06-17 | 2023-12-29 | True | FETCH_OK |  | 0 | 0 | REDUCED_TO_WARN_ADJUSTED_PRICE_OK |
| ETERNAL.NS | MANUAL_REVIEW_REQUIRED | 164 | 2022-05-17 | 2026-05-29 | True | FETCH_OK |  | 0 | 0 | REDUCED_TO_WARN_ADJUSTED_PRICE_OK |
| FORCEMOT.NS | MANUAL_REVIEW_REQUIRED | 67 | 2022-02-24 | 2025-03-03 | True | FETCH_OK | 2024-02-14 | 0 | 0 | CLEARED_NO_TRADE_OVERLAP |
| HEXATRADEX.NS | UNKNOWN_NO_PRICE_CHAIN | 0 |  |  | True | FETCH_OK |  | 0 | 0 | REDUCED_TO_WARN_ADJUSTED_PRICE_OK |
| JIOFIN.NS | MANUAL_REVIEW_REQUIRED | 110 | 2024-11-21 | 2026-05-29 | True | FETCH_OK |  | 0 | 0 | REDUCED_TO_WARN_ADJUSTED_PRICE_OK |
| LODHA.NS | MANUAL_REVIEW_REQUIRED | 135 | 2022-04-19 | 2026-04-07 | True | FETCH_OK |  | 0 | 0 | REDUCED_TO_WARN_ADJUSTED_PRICE_OK |
| LUPIN.NS | MANUAL_REVIEW_REQUIRED | 22 | 2022-02-24 | 2025-04-17 | True | FETCH_OK |  | 0 | 0 | REDUCED_TO_WARN_ADJUSTED_PRICE_OK |
| PREMIERENE.NS | MANUAL_REVIEW_REQUIRED | 2 | 2026-01-23 | 2026-03-02 | True | FETCH_OK |  | 0 | 0 | REDUCED_TO_WARN_ADJUSTED_PRICE_OK |

## Price-Window Findings

| symbol | local_price_chain_exists | price_source | price_min_date | price_max_date | max_one_day_jump_pct | min_one_day_jump_pct | suspicious_jump_dates | suspicious_jump_count | jump_trade_date_overlap_count | jump_holding_window_overlap_count | overlap_detail |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 532714.BO | False |  |  |  |  |  |  | 0 | 0 | 0 | NO_LOCAL_PRICE_CHAIN |
| 532714.NS | False |  |  |  |  |  |  | 0 | 0 | 0 | NO_LOCAL_PRICE_CHAIN |
| ADANIENT.NS | True | data_cache\ADANIENT.csv | 2014-01-01 | 2023-12-29 | 27.368 | -38.7492 | 2015-06-03;2019-05-20;2023-02-01;2023-02-02 | 4 | 0 | 0 | NO_JUMP_TRADE_OR_HOLDING_OVERLAP |
| APARINDS.NS | True | data_cache\APARINDS.csv | 2014-01-01 | 2023-12-29 | 20.0 | -14.8425 |  | 0 | 0 | 0 | NO_JUMP_TRADE_OR_HOLDING_OVERLAP |
| AXISBANK.NS | True | data_cache\AXISBANK.csv | 2014-01-01 | 2023-12-29 | 19.4807 | -27.9108 | 2020-03-23 | 1 | 0 | 0 | NO_JUMP_TRADE_OR_HOLDING_OVERLAP |
| BAJAJFINSV.NS | True | data_cache\BAJAJFINSV.csv | 2014-01-01 | 2023-12-29 | 11.4534 | -25.8621 | 2020-03-23 | 1 | 0 | 0 | NO_JUMP_TRADE_OR_HOLDING_OVERLAP |
| BSE.NS | True | data_cache\BSE.csv | 2017-02-03 | 2023-12-29 | 18.5969 | -9.7675 |  | 0 | 0 | 0 | NO_JUMP_TRADE_OR_HOLDING_OVERLAP |
| ETERNAL.NS | True | data_cache\ETERNAL.csv | 2021-07-23 | 2023-12-29 | 19.9784 | -19.6216 |  | 0 | 0 | 0 | NO_JUMP_TRADE_OR_HOLDING_OVERLAP |
| FORCEMOT.NS | True | data_cache\FORCEMOT.csv | 2019-08-19 | 2023-12-06 | 20.0 | -17.197 | 2024-02-14 | 1 | 0 | 0 | NO_JUMP_TRADE_OR_HOLDING_OVERLAP |
| HEXATRADEX.NS | True | reports\pool_b_certification\pool_b_ohlcv_refreshed_prices.csv | 2026-04-01 | 2026-05-29 | 2.6743 | -2.076 |  | 0 | 0 | 0 | NO_JUMP_TRADE_OR_HOLDING_OVERLAP |
| JIOFIN.NS | True | data_cache\JIOFIN.csv | 2023-08-21 | 2023-12-29 | 5.389 | -5.002 |  | 0 | 0 | 0 | NO_JUMP_TRADE_OR_HOLDING_OVERLAP |
| LODHA.NS | True | data_cache\LODHA.csv | 2021-04-19 | 2023-12-29 | 18.0645 | -11.5947 |  | 0 | 0 | 0 | NO_JUMP_TRADE_OR_HOLDING_OVERLAP |
| LUPIN.NS | True | data_cache\LUPIN.csv | 2014-01-01 | 2023-12-29 | 13.4742 | -16.8817 |  | 0 | 0 | 0 | NO_JUMP_TRADE_OR_HOLDING_OVERLAP |
| PREMIERENE.NS | True | reports\pool_b_certification\pool_b_ohlcv_refreshed_prices.csv | 2026-04-01 | 2026-05-29 | 3.2284 | -3.686 |  | 0 | 0 | 0 | NO_JUMP_TRADE_OR_HOLDING_OVERLAP |

## Failed Mapping Findings

| symbol | mapping_type | fetch_status | error | in_current_approved_universe | canonical_trade_count | assumption_replay_trade_count | material_to_canonical_b_recovery_trend | classification | recommended_action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 532714.BO | BSE_ONLY_OR_NUMERIC_BSE_TICKER | SYMBOL_MAPPING_MISSING | No safe NSE yfinance mapping. | True | 0 | 0 | False | NON_MATERIAL_WARN | Keep as warning; clean symbol mapping/universe source later. |
| 532714.NS | NUMERIC_SYMBOL_UNSAFE_FOR_NSE_YFINANCE | SYMBOL_MAPPING_MISSING | No safe NSE yfinance mapping. | False | 0 | 18 | False | NON_MATERIAL_WARN | Keep as warning; clean symbol mapping/universe source later. |

## Materiality To Canonical B_RECOVERY_TREND

No failed mapping was material to canonical B_RECOVERY_TREND if `canonical_trade_count` is zero. Price-window events are classified as material only when they overlap canonical trade dates or holding windows.

## Blockers Cleared / Reduced / Remaining

| blocker | status | evidence | promotion_impact |
| --- | --- | --- | --- |
| corporate_action_data_guard | CLEARED | material_symbols=0; manual_review_symbols=0; reviewed_symbols=14 | Pool B remains WATCH; do not promote ACTIVE. |
| failed_symbol_mappings | REDUCED_TO_WARN | 532714.BO:NON_MATERIAL_WARN; 532714.NS:NON_MATERIAL_WARN | Non-material to canonical replay if no canonical trades use failed symbols. |
| survivorship_current_universe | WATCH_BLOCKER | This audit does not establish delisted/symbol-changed representation. | Still blocks ACTIVE promotion. |
| PIT_universe | WATCH_BLOCKER | This audit does not prove point-in-time universe membership. | Still blocks ACTIVE promotion. |
| close_based_replay_assumption | WATCH_BLOCKER | This audit does not change close-based replay assumptions. | Still blocks ACTIVE promotion. |

## Updated Pool B Health Recommendation

`WATCH_CONTINUE`. Corporate-action evidence improved but does not clear survivorship/current-universe, PIT universe, or close-based replay blockers.

## Exact Next Task

Pool B PIT universe and survivorship evidence audit / remediation: prove whether the Pool B universe is point-in-time or explicitly scope the WATCH status to current-universe research only.

## No-Production-Mutation Disclaimer

No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no `paper_trades.json`, `master_regime.json`, live Pool A/Pool B execution logic, or `approved_universe.json` was modified.
