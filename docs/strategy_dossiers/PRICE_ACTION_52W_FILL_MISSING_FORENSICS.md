# Price Action 52W Fill Missing Forensics

Research-only forensic audit for the `NEXT_CLOSE_DELAYED` fill-realism blocker. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Missing fill count: `52`
- Dominant reason: `END_OF_SAMPLE_BOUNDARY`
- Repair attempted: `True`
- Repaired comparable count: `92`
- Repaired missing count: `52`
- Repaired fill status: `BLOCK`
- Data vendor upgrade needed: `True`
- Script fix needed: `False`
- Fill realism blocker status: `BLOCKER_REQUIRES_DATA_VENDOR_UPGRADE`
- Exact next task: `BUILD_PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE`

## Why Delayed Close Failed
The delayed-close scenario already uses the next available symbol trading row after the original entry and exit dates. Missing rows remain when there is no future symbol bar after the original fill date, most commonly at the end of the available snapshot sample or final symbol history.

## Reason Breakdown
| reason_code | missing_fill_count | share_of_missing |
| --- | --- | --- |
| END_OF_SAMPLE_BOUNDARY | 52 | 1.0 |

## Repair Attempt
| original_comparable_trades | repaired_comparable_trades | original_missing_trades | repaired_missing_trades | repaired_net_return_fees_slippage_pct | repaired_max_drawdown_pct | repair_status | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 92 | 92 | 52 | 52 | -30.1057 | -30.098 | BLOCK | Repair verified next available symbol close lookup; missing rows remain where no future symbol bar exists. |

## Missing Delayed-Close Trades
| strategy_id | variant_id | trade_id | symbol | original_entry_date | original_exit_date | attempted_delayed_entry_date | attempted_delayed_exit_date | missing_side | expected_next_trading_date | symbol_has_data_after_signal | market_has_data_after_signal | symbol_first_available_date | symbol_last_available_date | snapshot_latest_date | reason_code | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000014 | DIXON | 2020-06-04 | 2026-06-12 | 2020-06-05 |  | EXIT |  | True | True | 2017-09-18 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000015 | RELIANCE | 2020-06-22 | 2026-06-12 | 2020-06-23 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000017 | INFY | 2020-07-17 | 2026-06-12 | 2020-07-20 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000019 | PIIND | 2020-07-24 | 2026-06-12 | 2020-07-27 |  | EXIT |  | True | True | 2011-06-15 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000020 | CIPLA | 2020-08-03 | 2026-06-12 | 2020-08-04 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000022 | TATACONSUM | 2020-08-05 | 2026-06-12 | 2020-08-06 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000024 | ASIANPAINT | 2020-08-24 | 2026-06-12 | 2020-08-25 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000025 | ADANIENT | 2020-08-26 | 2026-06-12 | 2020-08-27 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000027 | WIPRO | 2020-09-14 | 2026-06-12 | 2020-09-15 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000028 | HCLTECH | 2020-09-15 | 2026-06-12 | 2020-09-16 |  | EXIT |  | True | True | 2002-08-12 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000029 | APOLLOHOSP | 2020-09-21 | 2026-06-12 | 2020-09-22 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000031 | JSWSTEEL | 2020-10-19 | 2026-06-12 | 2020-10-20 |  | EXIT |  | True | True | 2003-05-08 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000032 | INDIGO | 2020-11-11 | 2026-06-12 | 2020-11-12 |  | EXIT |  | True | True | 2015-11-10 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000034 | GRASIM | 2020-11-14 | 2026-06-12 | 2020-11-17 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000035 | TATASTEEL | 2020-11-18 | 2026-06-12 | 2020-11-19 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000036 | M&M | 2020-11-19 | 2026-06-12 | 2020-11-20 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000037 | TITAN | 2020-11-23 | 2026-06-12 | 2020-11-24 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000040 | ULTRACEMCO | 2020-12-07 | 2026-06-12 | 2020-12-08 |  | EXIT |  | True | True | 2002-08-12 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000045 | POLYCAB | 2021-01-08 | 2026-06-12 | 2021-01-11 |  | EXIT |  | True | True | 2019-04-16 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000048 | UNOMINDA | 2021-01-21 | 2026-06-12 | 2021-01-22 |  | EXIT |  | True | True | 2007-02-02 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000051 | HINDALCO | 2021-02-12 | 2026-06-12 | 2021-02-15 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000053 | APARINDS | 2021-02-15 | 2026-06-12 | 2021-02-16 |  | EXIT |  | True | True | 2004-07-12 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000055 | ONGC | 2021-02-19 | 2026-06-12 | 2021-02-22 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000059 | BAJAJFINSV | 2021-04-30 | 2026-06-12 | 2021-05-03 |  | EXIT |  | True | True | 2002-08-12 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000060 | NATIONALUM | 2021-04-30 | 2026-06-12 | 2021-05-03 |  | EXIT |  | True | True | 1999-04-28 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000062 | SUNPHARMA | 2021-05-06 | 2026-06-12 | 2021-05-07 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000063 | BSE | 2021-05-07 | 2026-06-12 | 2021-05-10 |  | EXIT |  | True | True | 2017-02-03 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000064 | INDHOTEL | 2021-06-01 | 2026-06-12 | 2021-06-02 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000065 | OBEROIRLTY | 2021-06-04 | 2026-06-12 | 2021-06-07 |  | EXIT |  | True | True | 2010-10-20 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000068 | BEL | 2021-06-24 | 2026-06-12 | 2021-06-25 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000077 | BHARTIARTL | 2021-09-01 | 2026-06-12 | 2021-09-02 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000079 | NTPC | 2021-09-16 | 2026-06-12 | 2021-09-17 |  | EXIT |  | True | True | 2004-11-05 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000082 | POWERGRID | 2021-09-30 | 2026-06-12 | 2021-10-01 |  | EXIT |  | True | True | 2007-10-05 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000092 | ITC | 2022-07-04 | 2026-06-12 | 2022-07-05 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000094 | MAZDOCK | 2022-08-29 | 2026-06-12 | 2022-08-30 |  | EXIT |  | True | True | 2020-10-12 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000095 | GODFRYPHLP | 2022-10-18 | 2026-06-12 | 2022-10-19 |  | EXIT |  | True | True | 1999-01-04 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000103 | BLUESTARCO | 2023-02-03 | 2026-06-12 | 2023-02-06 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000104 | BAJAJ-AUTO | 2023-04-13 | 2026-06-12 | 2023-04-17 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000105 | MAXHEALTH | 2023-05-15 | 2026-06-12 | 2023-05-16 |  | EXIT |  | True | True | 2020-08-21 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000107 | SUZLON | 2023-06-07 | 2026-06-12 | 2023-06-08 |  | EXIT |  | True | True | 2005-10-19 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000108 | TRENT | 2023-06-14 | 2026-06-12 | 2023-06-15 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000110 | SHRIRAMFIN | 2023-06-21 | 2026-06-12 | 2023-06-22 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000111 | LUPIN | 2023-06-22 | 2026-06-12 | 2023-06-23 |  | EXIT |  | True | True | 2001-09-10 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000116 | LT | 2023-07-24 | 2026-06-12 | 2023-07-25 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000122 | MCX | 2023-09-26 | 2026-06-12 | 2023-09-27 |  | EXIT |  | True | True | 2012-03-09 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000124 | COALINDIA | 2023-10-11 | 2026-06-12 | 2023-10-12 |  | EXIT |  | True | True | 2010-11-04 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000127 | HEROMOTOCO | 2023-11-24 | 2026-06-12 | 2023-11-28 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000129 | ADANIPORTS | 2023-12-06 | 2026-06-12 | 2023-12-07 |  | EXIT |  | True | True | 2007-11-27 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000130 | ICICIBANK | 2023-12-06 | 2026-06-12 | 2023-12-07 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000132 | MEDANTA | 2024-01-12 | 2026-06-12 | 2024-01-15 |  | EXIT |  | True | True | 2022-11-18 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000135 | EICHERMOT | 2024-04-09 | 2026-06-12 | 2024-04-10 |  | EXIT |  | True | True | 1996-01-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |
| PRICE_ACTION_BREAKOUT_52W_OVERLAY | VOL_TOP25_SKIP | VOL_TOP25_SKIP-000138 | BAJFINANCE | 2025-01-31 | 2026-06-12 | 2025-02-01 |  | EXIT |  | True | True | 2002-07-01 | 2026-06-12 | 2026-06-12 | END_OF_SAMPLE_BOUNDARY | Delayed close requires a future symbol bar after original entry and exit dates. |

## Symbol Calendar Audit
| symbol | first_date | last_date | total_rows | missing_calendar_gaps_count | has_open_high_low_close_volume | delayed_fill_fail_count | delayed_fill_fail_rate | likely_issue |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ADANIENT | 2002-07-01 | 2026-06-12 | 5948 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| ADANIPORTS | 2007-11-27 | 2026-06-12 | 4572 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| APARINDS | 2004-07-12 | 2026-06-12 | 5418 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| APOLLOHOSP | 2002-07-01 | 2026-06-12 | 5946 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| ASIANPAINT | 2002-07-01 | 2026-06-12 | 5946 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| AXISBANK | 1998-11-27 | 2026-06-12 | 6882 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| BAJAJ-AUTO | 2002-07-01 | 2026-06-12 | 5949 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| BAJAJFINSV | 2002-08-12 | 2026-06-12 | 5915 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| BAJFINANCE | 2002-07-01 | 2026-06-12 | 5946 | 0 | True | 1 | 0.1667 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| BEL | 2002-07-01 | 2026-06-12 | 5946 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| BHARTIARTL | 2002-07-01 | 2026-06-12 | 5946 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| BLUESTARCO | 2002-07-01 | 2026-06-12 | 5946 | 0 | True | 1 | 0.3333 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| BSE | 2017-02-03 | 2026-06-12 | 2312 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| CIPLA | 1996-01-01 | 2026-06-12 | 7643 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| COALINDIA | 2010-11-04 | 2026-06-12 | 3849 | 0 | True | 1 | 0.2 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| DIXON | 2017-09-18 | 2026-06-12 | 2159 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| DRREDDY | 1996-01-01 | 2026-06-12 | 7641 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| EICHERMOT | 1996-01-01 | 2026-06-12 | 7641 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| ETERNAL | 2021-07-23 | 2026-06-12 | 1210 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| GODFRYPHLP | 1999-01-04 | 2026-06-12 | 6856 | 0 | True | 1 | 0.3333 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| GRASIM | 2002-07-01 | 2026-06-12 | 5946 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| HCLTECH | 2002-08-12 | 2026-06-12 | 5920 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| HDFCBANK | 1996-01-01 | 2026-06-12 | 7644 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| HDFCLIFE | 2017-11-17 | 2026-06-12 | 2117 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| HEROMOTOCO | 2002-07-01 | 2026-06-12 | 5946 | 0 | True | 1 | 0.25 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| HINDALCO | 1996-01-01 | 2026-06-12 | 7644 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| HINDUNILVR | 1996-01-01 | 2026-06-12 | 7644 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| ICICIBANK | 2002-07-01 | 2026-06-12 | 5946 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| ICICIGI | 2017-09-27 | 2026-06-12 | 2152 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| INDHOTEL | 2002-07-01 | 2026-06-12 | 5949 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| INDIGO | 2015-11-10 | 2026-06-12 | 2614 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| INFY | 1996-01-01 | 2026-06-12 | 7644 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| IRCTC | 2019-10-14 | 2026-06-12 | 1652 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| ITC | 1996-01-01 | 2026-06-12 | 7641 | 0 | True | 1 | 0.3333 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| JSWSTEEL | 2003-05-08 | 2026-06-12 | 5726 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| KOTAKBANK | 2001-07-02 | 2026-06-12 | 6208 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| LT | 2002-07-01 | 2026-06-12 | 5949 | 0 | True | 1 | 0.25 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| LUPIN | 2001-09-10 | 2026-06-12 | 6157 | 0 | True | 1 | 0.3333 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| M&M | 1996-01-01 | 2026-06-12 | 7642 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| MARUTI | 2003-07-09 | 2026-06-12 | 5682 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| MAXHEALTH | 2020-08-21 | 2026-06-12 | 1439 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| MAZDOCK | 2020-10-12 | 2026-06-12 | 1404 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| MCX | 2012-03-09 | 2026-06-12 | 3518 | 0 | True | 1 | 0.25 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| MEDANTA | 2022-11-18 | 2026-06-12 | 881 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| NATIONALUM | 1999-04-28 | 2026-06-12 | 6774 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| NESTLEIND | 2002-08-12 | 2026-06-12 | 5919 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| NTPC | 2004-11-05 | 2026-06-12 | 5335 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| OBEROIRLTY | 2010-10-20 | 2026-06-12 | 3859 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| ONGC | 1996-01-01 | 2026-06-12 | 7641 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| PIIND | 2011-06-15 | 2026-06-12 | 3698 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| POLYCAB | 2019-04-16 | 2026-06-12 | 1770 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| POWERGRID | 2007-10-05 | 2026-06-12 | 4608 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| RELIANCE | 1996-01-01 | 2026-06-12 | 7641 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| SHRIRAMFIN | 2002-07-01 | 2026-06-12 | 5949 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| SUNPHARMA | 1996-01-01 | 2026-06-12 | 7644 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| SUZLON | 2005-10-19 | 2026-06-12 | 5094 | 0 | True | 1 | 0.3333 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| TATACONSUM | 1996-01-01 | 2026-06-12 | 7641 | 0 | True | 1 | 0.3333 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| TATASTEEL | 1996-01-01 | 2026-06-12 | 7644 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| TCS | 2002-08-12 | 2026-06-12 | 5917 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| TECHM | 2006-08-28 | 2026-06-12 | 4883 | 0 | True | 0 | 0.0 | NO_DELAYED_FILL_FAILURE |
| TITAN | 1996-01-01 | 2026-06-12 | 7644 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| TRENT | 2002-07-01 | 2026-06-12 | 5946 | 0 | True | 1 | 0.1667 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| ULTRACEMCO | 2002-08-12 | 2026-06-12 | 5916 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| UNOMINDA | 2007-02-02 | 2026-06-12 | 4776 | 0 | True | 1 | 0.5 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |
| WIPRO | 1996-01-01 | 2026-06-12 | 7644 | 0 | True | 1 | 1.0 | END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT |

## Source Inventory
| source_name | path | exists | row_count | symbol_count | latest_data_date | required_columns_present | usable | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fill_realism_script | research/price_action_52w_fill_realism_data_upgrade.py | True | 0 | 0 |  | False | True |  |
| fill_realism_trade_ledger | reports/strategy_arena/price_action_breakout_52w_fill_realism/price_action_52w_fill_realism_trade_ledger.csv | True | 812 | 65 | 2026-01-07 | True | True |  |
| fill_timing_comparison | reports/strategy_arena/price_action_breakout_52w_fill_realism/price_action_52w_fill_timing_comparison.csv | True | 6 | 0 |  | True | True |  |
| fill_realism_readiness | reports/strategy_arena/price_action_breakout_52w_fill_realism/price_action_52w_fill_realism_readiness.csv | True | 1 | 0 |  | True | True |  |
| overlay_trade_ledger | reports/strategy_arena/price_action_breakout_52w_risk_overlay/price_action_52w_overlay_trade_ledger.csv | True | 3246 | 69 | 2026-04-22 | True | True |  |
| overlay_readiness | reports/strategy_arena/price_action_breakout_52w_risk_overlay/price_action_52w_overlay_readiness.csv | True | 1 | 0 |  | True | True |  |
| snapshot_data_cache | reports/research_snapshots/v0_8_market_data_refresh/data_cache | True | 72 | 72 |  | True | True | Validated snapshot OHLCV; root data_cache not used. |

## Interpretation
The forensic result determines whether the blocker is a data problem or a script alignment problem. If the dominant reason is an end-of-sample boundary and the repair does not increase comparable count, the missing delayed-close issue is not fixed by a local script change and should remain blocked pending richer OHLCV/vendor data or a revised, explicitly approved fill-test definition.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-18T02:22:21

## Price Action 52W Data Vendor OHLC Upgrade
- Data upgrade label: `PRICE_ACTION_52W_FILL_REALISM_DATA_EXTENSION_BLOCKED`
- External fetch available: `False`
- Required/successful symbols: `52` / `0`
- Delayed-close missing before/after: `52` / `52`
- Arena rank eligible after data upgrade: `False`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_VENDOR_COMPARISON`

## Price Action 52W Vendor Comparison
- External fetch source available: `False`
- Required/successful symbols: `52` / `0`
- Symbols with next close after snapshot: `0`
- Manual import template created: `True`
- Recommended path: `INSTALL_YFINANCE_IN_BUNDLED_RUNTIME_OR_USE_MANUAL_OHLC_IMPORT`
- Fill-realism blocker status: `WAITING_FOR_MANUAL_OHLC_IMPORT`
- Next task: `INSTALL_YFINANCE_AND_RERUN_OR_IMPORT_MANUAL_PRICE_ACTION_52W_OHLC`
